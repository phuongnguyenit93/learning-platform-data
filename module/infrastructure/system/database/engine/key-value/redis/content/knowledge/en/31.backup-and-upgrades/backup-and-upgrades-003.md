# Backing Up RDB, AOF, and Required Configurations

## 1. Why Are Backups Still Needed Even With Redis Replication?

A Java application using Redis for shopping carts, sessions, caches, counters, Sorted Set leaderboards, or Redis Streams often needs to recover after an incident. When a primary loses power, a **replica** can assume the new role, yet is not guaranteed to hold every unsynchronized write. If the application accidentally runs **FLUSHDB**, sets a bad TTL, or deletes keys, the erroneous command can immediately propagate to replicas. Replication increases **availability**, rather than preserving an independent historical copy to roll back before logic bugs.

To recover, you need a backup set comprising **data**, **reproducible configurations**, **securely stored administrative identities and secrets**, and a **tested restore procedure**.

~~~mermaid
flowchart LR
    A["Java / Lettuce"] --> B["Redis primary"]
    B -->|"Asynchronous replication"| C["Redis replica"]
    B -->|"RDB snapshot or consistent AOF set"| D["Backup staging"]
    D -->|"Encrypt, checksum, upload"| E["Offsite/immutable storage"]
    F["redis.conf + ACL + TLS + modules + manifests"] --> E
    E -->|"Restore drill"| G["Redis isolated recovery"]
    G -->|"Check keys, TTL, business data"| H["Go/No-go"]
~~~

For example, when a Redis upgrade is rolled back due to client errors, a backed-up **dump.rdb** file can restore data to the snapshot point, yet without ACL users, TLS certificates, modules, topology, and persistence config, the application may still **fail to connect or read keys**. Conversely, backing up **redis.conf** completely without RDB/AOF cannot recover data either.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish **RDB, AOF, RDB+AOF, replication, and offsite backups** by RPO/RTO.
2. Create and verify an **RDB snapshot** using `BGSAVE`, `INFO persistence`, and `LASTSAVE`; store a stable snapshot copy outside the data directory.
3. Identify **multi-part AOF from Redis 7.0** consisting of BASE, INCR, and manifest; take consistent backups while controlling AOF rewrites.
4. Understand the **BACKUP START, STATUS, LIST, SEAL, CLEANUP** workflow supported from Redis Open Source 8.10.
5. Identify config files, ACLs, TLS, modules, Sentinel/Cluster metadata, and infrastructure settings that must be restored alongside data.
6. Build backup schedules, checksums, encryption, retention/immutability, monitoring, and recovery drills.
7. Practice RDB and AOF on an **isolated lab Redis**, never overwriting live Redis instances.
8. Recognize the risks of **per-shard** backups in Redis Cluster and limits of cross-system Redis/SQL recovery.

## 2. RPO, RTO, and Map of Data Protection Approaches

### 2.1. Two Objectives That Must Not Be Conflated

- **RPO (Recovery Point Objective):** the maximum acceptable data loss interval expressed in time. For instance, a 5-minute RPO means needing a recovery path close enough to an incident to avoid losing more than the target data window—it does **not** guarantee actual achievement in practice.
- **RTO (Recovery Time Objective):** the target maximum duration for the service to return to a usable state after an incident.

Suppose:

~~~text
12:00  RDB completes
12:04  Application SET order:42 paid
12:07  Redis loses entire host and disk
12:10  Restore using 12:00 RDB
~~~

The 12:00 RDB holds only the state at snapshot time; the 12:04 change may be absent from the restored state. If a **complete, consistent AOF set** or newer backup exists, actual RPO can be better.

**You cannot simply infer RPO from "Redis uses appendfsync everysec"** if AOF backups are transferred offsite only once a day: the fsync policy governs durability **on the live Redis disk**, whereas backup/offsite transfer timing determines what copy survives total host or region loss.

### 2.2. Comparison Table

| Control | What does it retain? | Value | Cannot replace |
| --- | --- | --- | --- |
| **RDB** | Dataset at a snapshot point in time | Compact, suited for backups and checkpoint recovery | Writes after snapshot time |
| **AOF** | Write log to reconstruct dataset; Redis 7+ uses multiple parts | Local RPO can be shorter depending on fsync/backup | Offsite backups, logic bug fixes, external transactions |
| **RDB + AOF** | Both persistence mechanisms | Recovery flexibility, RDB file for backups | Actual backup/restore procedures |
| **Replica** | Asynchronously replicated state | Availability/failover, can act as snapshot source | Independent history when DEL/FLUSH propagates |
| **Offsite backup** | Copy isolated from primary/failure domain | Recovery on node/volume/region loss | Lowering app latency, guaranteeing RPO automatically |
| **Immutable backup** | Backup protected against alteration/deletion per retention | Reduces ransomware/accidental deletion risk | Access governance, encryption, and restore drills |
| **Transactional outbox in SQL** | Writes and events inside SQL transaction | Cross-system reconciliation | Backing up unrebuildable Redis state itself |

### 2.3. Strategy by Workload Characteristics

| Redis workload | Considerations |
| --- | --- |
| Cache-aside rebuilt from PostgreSQL | Per-key cache backups may be unnecessary; prioritize protecting SQL source and warmup flows |
| Sessions whose loss disrupts users | Snapshot/AOF per RPO; controlled re-login may be acceptable within defined bounds |
| Analytics counters/leaderboards | Evaluate whether recomputable from event logs before investing in continuous backups |
| Redis Streams as critical event queue | AOF + snapshots/offsite, verify consumer groups/PEL, idempotency, and recovery |
| Redis holding hard-to-rebuild business data | Strict RPO/RTO, verified backups, HA, and DR plan; consider a transactional source with fitting durability |

**Questions before writing backup scripts:** which data can be rebuilt, which cannot, how much time loss is tolerable, and how fast must service return?

### 2.4. A Valid Backup Requires Multiple Conditions

A file named **backup.rdb** is not automatically a usable backup. Minimum standards:

~~~text
Backup artifact exists
  AND contains expected data
  AND all files in the set are consistent
  AND file is uncorrupted / checksum matches
  AND decryption keys/certs are available
  AND readable by matching Redis version/modules
  AND stored in an independent failure domain
  AND passed a restore drill
~~~

A backup status of "uploaded successfully" without restore testing only proves **bytes were transferred**, not that the system can recover.

## 3. RDB: Snapshots, BGSAVE, and Safe File State for Copying

### 3.1. RDB Is a Point-in-Time Snapshot

Redis can generate RDB snapshots automatically via **save** rules or via command:

~~~text
BGSAVE
~~~

Normally Redis calls **fork()** to spawn a child process that writes the snapshot while the parent continues serving clients. The child writes a temporary file, finishes, and Redis swaps it to the target RDB filename via atomic rename. Therefore, a **completed dump.rdb** is a stable file safe to copy while Redis continues handling requests.

~~~mermaid
sequenceDiagram
    participant O as Backup operator
    participant P as Redis parent
    participant C as Redis child
    participant F as RDB file
    O->>P: BGSAVE
    P-->>O: Background saving started
    P->>C: fork()
    C->>F: Write temp RDB from snapshot
    Note over P: Parent continues processing writes
    C->>F: Finish and atomic rename
    O->>P: INFO persistence / LASTSAVE
    P-->>O: BGSAVE complete, status ok
    O->>F: Copy completed RDB to backup storage
~~~

**RDB does not include "writes occurring after snapshot time"** merely because the parent stayed running. It is a point-in-time capture, not a continuous log.

### 3.2. Key Configuration Parameters

~~~conf
# Illustrative self-hosted Redis Open Source config
dir /var/lib/redis
dbfilename dump.rdb

# Sample snapshot triggers; choose per actual load/RPO
save 900 1
save 300 10
save 60 10000

rdbcompression yes
rdbchecksum yes
stop-writes-on-bgsave-error yes
~~~

| Setting | Effect |
| --- | --- |
| **dir** | Working directory / data dir of the instance |
| **dbfilename** | RDB filename, typically **dump.rdb** |
| **save seconds changes** | Snapshot condition when enough changes occur within timeframe |
| **rdbcompression** | Compression applied when writing RDB |
| **rdbchecksum** | Verifies RDB checksum |
| **stop-writes-on-bgsave-error** | Can halt writes if background snapshotting fails per policy |

The **save** lines above are common example settings, **not an offsite backup schedule**. Redis writes snapshots onto the same data volume; if the volume is deleted or lost, the RDB can be lost too. You must **copy it to separate storage**.

### 3.3. Verify Actual File Location Before Copying

~~~bash
# Run only on an admin-authorized endpoint for the right node.
redis-cli -h 127.0.0.1 -p 6379 CONFIG GET dir
redis-cli -h 127.0.0.1 -p 6379 CONFIG GET dbfilename
redis-cli -h 127.0.0.1 -p 6379 INFO persistence
redis-cli -h 127.0.0.1 -p 6379 LASTSAVE
~~~

From **dir** and **dbfilename**, derive the exact RDB path Redis uses. Never guess **/var/lib/redis/dump.rdb** on Docker, Kubernetes, Redis Cloud, or custom setups.

With Redis Cloud / managed Redis, many `CONFIG`/`BGSAVE` commands and filesystem paths are restricted; use the **provider's official snapshot/backup API**, never attempting to read underlying volumes outside service terms.

### 3.4. BGSAVE Does Not Finish When It Replies

~~~bash
redis-cli -p 6379 BGSAVE
redis-cli -p 6379 INFO persistence
redis-cli -p 6379 LASTSAVE
~~~

`BGSAVE` replies that the child process started or saving was scheduled; **it does not mean the new dump.rdb is finished**. Check:

- **rdb_bgsave_in_progress=0** after the child exits.
- **rdb_last_bgsave_status=ok**.
- **rdb_last_save_time** / `LASTSAVE` updates to match the job run.
- RDB file exists and is readable when copied/checked.

**`LASTSAVE` has one-second resolution**, so two snapshots finishing within the same second may not change the displayed value; do not rely solely on `LASTSAVE` incrementing to prove a new snapshot completed. Combine `INFO persistence`, job logs, and artifact verification.

If an AOF rewrite is active, `BGSAVE` may be rejected; **BGSAVE SCHEDULE** queues it to run when possible on supported versions. Do not treat a "scheduled" reply as an existing artifact.

### 3.5. Synchronous SAVE Differs From BGSAVE

~~~text
SAVE   -> synchronous, blocks server while saving
BGSAVE -> creates background snapshot via fork where supported
~~~

On a busy production Redis, **never use synchronous SAVE for scheduled backups** because it stalls all clients. `BGSAVE` is preferred in most cases, though fork/CoW still incurs RAM and latency costs.

### 3.6. Why Can a Completed RDB Usually Be Copied Online?

Redis writes RDB to a temporary file then **atomically renames** it to the stable filename upon completion. While an older `dump.rdb` is being copied, a new snapshot can complete and replace the path entry. The backup job must ensure it **opened/pinned the exact intended file content** (or use filesystem snapshots/backup mechanisms) and record matching timestamps, avoiding treating the current `BGSAVE` output as a guarantee about a file written concurrently by another job.

In production, backup schedules should be **coordinated so only one process owns snapshot creation/capture**; replicas can offload primary impact when topology and replication lag permit.

### 3.7. Backing Up From a Replica Carries Its Own Trade-Offs

Taking RDBs from a replica reduces primary load, yet:

- The replica may **lag behind the primary**, making actual snapshot RPO older than call time.
- The replica may be in full sync, busy snapshotting, or hitting disk errors.
- Roles can change during failover; a "replica" endpoint is not immutable.
- Even when RDB succeeds, the application may still lack unreplicated records.

Record **source node ID, role, replication offset, snapshot completion time, and lag**. Never claim a replica backup holds the newest data merely because `redis-cli PING` returns `PONG`.

## 4. AOF: Reconstructing Data and Version-Specific Backup Rules

### 4.1. AOF Logs Changes Processed by Redis

When enabled:

~~~conf
appendonly yes
appendfsync everysec
~~~

Redis logs dataset-modifying operations to rebuild state on restart. The **appendfsync** policy governs how often AOF data flushes to storage:

| Policy | General meaning | Trade-off |
| --- | --- | --- |
| **always** | Very frequent fsync per write batch | Higher local durability, higher disk/latency cost |
| **everysec** | Periodic fsync roughly every second | Balances performance and recent data-loss risk |
| **no** | Redis lets OS decide when to flush | Unsuitable when high local durability is required |

The fsync policy **does not mean offsite backups run every second**. AOF can also record accidental deletes: if backups contain only post-delete state, historical recovery requires older backups and a dedicated point-in-time procedure.

### 4.2. From Redis 7.0: Multi-Part AOF

Redis 7.0+ moved from single-file AOF to **multi-part AOF (MP-AOF)**. A set typically includes:

~~~text
/var/lib/redis/
└── appendonlydir/                    <- appenddirname
    ├── appendonly.aof.5.base.rdb     <- BASE (can also be .base.aof)
    ├── appendonly.aof.5.incr.aof     <- INCR (may have multiple files)
    ├── appendonly.aof.6.incr.aof
    └── appendonly.aof.manifest       <- manifest referencing active files
~~~

Names and sequences are **examples only**. Real sets may have a base AOF instead of base RDB and multiple incremental files. The manifest is the source of truth for **which files are currently active**; do not infer solely from highest sequence numbers or extensions.

~~~mermaid
flowchart LR
    M["Manifest"] --> B["BASE snapshot"]
    M --> I1["INCR segment 1"]
    M --> I2["INCR segment 2"]
    B --> R["Replay in order -> Dataset"]
    I1 --> R
    I2 --> R
~~~

**Critical mistake:** backing up only the **`.base.rdb`** file and calling it the latest AOF backup. It can omit every write recorded in INCR segments. Nor can you take only INCR files while dropping BASE or the manifest.

### 4.3. AOF Settings to Record

~~~conf
dir /var/lib/redis
appendonly yes
appendfilename "appendonly.aof"
appenddirname "appendonlydir"
appendfsync everysec
auto-aof-rewrite-percentage 100
auto-aof-rewrite-min-size 64mb
aof-use-rdb-preamble yes
~~~

Values above are **Redis 7.x illustrative examples**; defaults and behaviors vary by version/managed provider. AOF rewrite can emit a base file in RDB format when **aof-use-rdb-preamble yes** is set. That **does not turn the MP-AOF set into a standalone `dump.rdb`**.

### 4.4. AOF Rewrite Is Not an Independent Backup

The command:

~~~text
BGREWRITEAOF
~~~

compacts log size by generating a new base representation of current state, then switching the manifest/segments once done. It **does not** retain old history indefinitely to revert past an accidental `DEL`, nor does it transfer files offsite.

From Redis 7.0, during a rewrite Redis may be creating **a new base, a new incremental, and a temporary manifest**. Copying half an old set and half a new set can yield a **manifest referencing nonexistent files or mismatched data**.

### 4.5. Never Arbitrarily Copy MP-AOF During a Rewrite

The traditional procedure recommended by Redis for backing up MP-AOF on a **Redis 7.x** instance:

1. **Save** the initial **auto-aof-rewrite-percentage** setting.
2. Within a coordinated backup window, temporarily **disable auto-rewrites** and ensure no manual `BGREWRITEAOF` starts.
3. Confirm **aof_rewrite_in_progress=0** via `INFO persistence`; also check scheduled flags.
4. Copy **every file in appenddirname** (manifest, BASE, all referenced INCR files) as a consistent backup.
5. **Restore the original auto-aof-rewrite-percentage value** immediately after backup, even if the job fails.
6. Transfer the backup outside the failure domain, verify manifest/files/checksums, and run a restore drill.

~~~text
CONFIG GET auto-aof-rewrite-percentage
CONFIG SET auto-aof-rewrite-percentage 0
INFO persistence
-- Copy entire appenddirname via approved OS/backup tool --
CONFIG SET auto-aof-rewrite-percentage <old value>
~~~

This is a **reference workflow**, not a script to run verbatim with `<...>`. Use a controller with error handling/`finally` and admin privileges, recording before/after states. Never leave auto-rewrite disabled indefinitely due to missed cleanup or node restarts.

Another option described in Redis documentation is creating **hard links** for the file set while rewrites are controlled, quickly re-enabling rewrites and copying from stable links. This requires understanding filesystems, disk quotas, INCR lifetimes, and consistency; never blindly hard-link across filesystems (usually unsupported) or assume an actively appended INCR turns immutable just because a hard link exists.

### 4.6. If Both AOF and RDB Are Enabled, What Does Redis Load?

Normally, when Redis restarts with **appendonly yes**, it prioritizes reconstructing the dataset from **AOF** because AOF is designed to hold newer writes than periodic RDB snapshots. Consequently:

~~~text
Restored RDB backup at /data/dump.rdb
Yet /data/appendonlydir still holds an existing AOF
Redis starts with appendonly yes
-> Redis may load AOF instead of the dump.rdb you meant to restore.
~~~

When drilling an **RDB-only restore**, use a **clean separate data directory**, **appendonly no**, or a version-supported preload mechanism—never leave another AOF set in the working directory causing you to verify the wrong state.

### 4.7. Switching From RDB to AOF on a Live Instance Needs Its Own Runbook

Do not just edit:

~~~conf
appendonly yes
~~~

into the config file, restart, and assume prior in-memory data automatically converts into a durable log. Redis documentation recommends **enabling AOF at runtime in a controlled manner**, waiting for the background rewrite to finish, verifying `INFO persistence`, and then persisting the config change. Skipping the conversion step or colliding with an old directory risks loading wrong data or losing data.

This is a **persistence policy change**, not a minor backup script step; require pre-change backups, preflight checks, maintenance/rollback plans, and restore tests.

## 5. Redis 8.10+: The BACKUP Command Family for Online Backups

### 5.1. Distinguishing the New Feature From Redis 7 AOF Copying

Starting with **Redis Open Source 8.10.0**, Redis supports the **BACKUP** command family dedicated to producing a consistent backup set built on the MP-AOF format. These work on instances with either **appendonly yes or appendonly no**.

| Command | Meaning |
| --- | --- |
| **BACKUP START** | Starts backup session, creates BASE snapshot and INCR write window |
| **BACKUP STATUS** | Inspects backup status of the current node |
| **BACKUP LIST** | Lists paths of pinned backup files |
| **BACKUP SEAL** | Freezes backup into a consistent BASE + INCR + manifest set |
| **BACKUP CLEANUP** | Cleans up sealed set after copying/verification succeeds |
| **BACKUP ABORT** | Aborts an unsealed backup if needed |
| **BACKUP HELP** | Checks server command syntax |

**Version note:** Redis 7.0–8.8 do not have this command family merely because they support MP-AOF. On older Redis, `BACKUP START` typically returns unknown command. Managed/cloud Redis may disallow these commands even on newer backend versions; verify endpoint capabilities and permissions.

### 5.2. BACKUP START and State Machine

~~~mermaid
stateDiagram-v2
    [*] --> idle
    idle --> snapshotting: BACKUP START
    snapshotting --> incrementing: BASE completes
    incrementing --> sealed: BACKUP SEAL
    sealed --> idle: BACKUP CLEANUP
    snapshotting --> idle: BACKUP ABORT
    incrementing --> idle: BACKUP ABORT
~~~

If another child process is running on Redis, the backup may stay in **pending** before snapshotting. In practice, rely on **BACKUP STATUS**—never assume `START` returning `OK` means BASE is done. A node can run only one Redis-managed backup session at a time.

### 5.3. Standard Lifecycle on One Node

~~~text
BACKUP START
BACKUP STATUS
# Wait until state reaches incrementing / BASE ready
BACKUP LIST
# Pinned BASE can now be copied
BACKUP SEAL
BACKUP STATUS
BACKUP LIST
# Obtain full BASE + INCR + manifest
# Copy listed files, verify checksums/sizes
BACKUP CLEANUP
~~~

On **SEAL**, Redis fsyncs INCR and writes a dedicated manifest referencing only that backup set. The sealed set is **immutable** and safer to transfer to long-term storage. Never call `CLEANUP` before confirming offsite copies are complete.

With **BACKUP LIST**, file paths returned by the server are **paths on the Redis host**, not local to the `redis-cli` machine. If orchestration runs from another container/VM, ensure read access and a data plane capable of copying from the appropriate host/volume.

### 5.4. backupdirname and Access Permissions

~~~conf
# Redis >= 8.10, size per real storage design
dir /var/lib/redis
backupdirname backupdir
backup-sealed-ttl 0
~~~

**backupdirname** is a startup-only setting creating the backup directory inside Redis's working directory. Documentation requires **the target directory to be empty at BACKUP START**; never reuse the same path as live Redis data or a backup you still need to keep.

**backup-sealed-ttl** controls how long a sealed set stays before Redis may auto-clean it; **0** disables TTL-based auto-cleanup. If orchestration stops after `BACKUP SEAL` without `CLEANUP`, pinned files can consume disk long-term. Monitor disk usage and backup session duration.

### 5.5. Restoring Redis 8.10 Backups With preload-file

From Redis 8.10, Redis provides the startup option **preload-file**. To restore a sealed `BACKUP` set:

~~~conf
# Redis 8.10+ template in an isolated recovery instance.
# Path must point to copied manifest with all referenced BASE/INCR files.
preload-file aof:/tmp/restore-backup/appendonly.aof.manifest
~~~

Or load an RDB snapshot directly:

~~~conf
preload-file rdb:/tmp/backup-to-recover.rdb
~~~

With `preload-file`, Redis reads the **specified target** instead of the default RDB/AOF loading path in the data directory. If files are missing or corrupted, Redis does not silently start with an alternative dataset; investigate. After loading, Redis continues using its configured persistence policy.

**Do not use `preload-file` in Redis 7.x** if that version lacks the parameter. Never leave `preload-file` in long-term production configs without a runbook to remove/adjust it post-restore; a subsequent restart could reload the stale copy unexpectedly.

### 5.6. Cluster: Node-by-Node BACKUP START/SEAL Is Still Not a Cluster-Wide Transaction

Redis Cluster primaries manage different slots; sending **BACKUP START** to node A **does not** cause Redis to snapshot B/C simultaneously. Documentation recommends staggering `START` across nodes to avoid simultaneous forks, then sealing as planned.

~~~text
Shard A: START -> BASE A -> SEAL at T1
Shard B: START -> BASE B -> SEAL at T2
Shard C: START -> BASE C -> SEAL at T3
~~~

The result is **three independent backup sets**; Redis Cluster does not provide a **global transaction snapshot timestamp** across all keys in every shard. If a workflow writes across two slots or coordinates Redis with PostgreSQL, you need an **application write barrier, event-log/replay, reconciliation, or separate transactional source of truth** to guarantee needed consistency on recovery.

### 5.7. Steps to Prevent Data Loss From Premature Cleanup

- After `SEAL`, save **BACKUP LIST** alongside version/node ID/timestamp metadata in an independent orchestration manifest.
- Copy all **BASE, INCR, and manifest** files—never BASE alone.
- Compute checksums after transfer, verify file sizes/disk, and confirm readability.
- Test-restore one set in an isolated environment.
- Only then call `BACKUP CLEANUP` per retention/cost policy.
- For failed backups prior to seal, call `BACKUP ABORT` as appropriate; **never** unconditionally call `CLEANUP` and erase failure evidence.

### 5.8. Comparing the New BACKUP Family With BGSAVE

| Feature | **BGSAVE** | **BACKUP START/SEAL (8.10+)** |
| --- | --- | --- |
| Output data | Single point-in-time RDB | MP-AOF set: BASE + INCR + manifest |
| Backup generated while writes continue? | Yes, snapshot reflects one timestamp | Yes, INCR records writes until SEAL |
| Restore | Load `dump.rdb` via standard path or `preload-file` on supported versions | Redis 8.10+ `preload-file` pointing to manifest |
| Manual AOF rewrite management | Not needed just to copy completed RDB | `BACKUP` manages internally |
| Version requirement | `BGSAVE` since very old Redis | Redis Open Source from **8.10.0** |
| Automatically offsite? | No | No, must still copy file set to safe storage |

## 6. Configurations That Must Be Backed Up With RDB/AOF

### 6.1. Minimum Configuration Groups

| Group | Examples | Why needed on restore? |
| --- | --- | --- |
| **Redis config** | `redis.conf` or config management source | Defines ports, bind, persistence, memory, modules |
| **Runtime changes** | Parameters applied via `CONFIG SET` | Not all runtime changes were written back to disk |
| **ACL** | `aclfile`, users/password policies, or Secret Manager source | Java clients/replicas/Sentinels may fail AUTH |
| **TLS identity/trust** | CA chain, server/client certs, private key permissions | TLS connections and replication/Cluster bus fail without them |
| **Persistence layout** | `dir`, `dbfilename`, `appendonly`, `appendfilename`, `appenddirname`, fsync policy | Redis must know how to load the right RDB/MP-AOF |
| **Modules/extensions** | `loadmodule` paths, module versions/configs; matching indexes/schemas | Redis payloads may require compatible modules |
| **HA topology** | Sentinel config, Cluster deployment topology, node ownership metadata | Reconstruct replicas/primaries, failover, and routing |
| **Infrastructure** | Container image digest, Helm/K8s manifests, PVC/storage class, network/TLS, OS tuning | Brings service back with exact version/permissions/network |
| **Credentials** | Storage/KMS access, secret references, recovery permissions | Needed to download/decrypt backups and let apps connect |
| **Jobs/runbooks** | Backup schedule, retention, restore steps, on-call, validations | Makes recovery executable under incident pressure |

**Do not copy plaintext passwords or private keys** into the same data-backup folder with broad permissions just to "have everything together." Back up and restore **secrets via a secrets store/KMS** with independent RBAC and controlled break-glass procedures.

### 6.2. CONFIG GET Differs From Saved redis.conf

Redis provides commands:

~~~text
CONFIG GET save
CONFIG GET appendonly
CONFIG GET appendfsync
CONFIG GET dir
CONFIG GET dbfilename
CONFIG GET appendfilename
CONFIG GET appenddirname
CONFIG GET maxmemory
CONFIG GET maxmemory-policy
~~~

This is Redis's **runtime config state**, which can differ from startup files if an admin ran **CONFIG SET**. Back up original config files plus overrides from systemd/containers/Helm/ENV, and collect runtime inventories to detect drift.

**CONFIG REWRITE** can sync many runtime changes back to `redis.conf` when the server started from a writable config file. However:

- Never run `CONFIG REWRITE` automatically in production solely as a backup step.
- The command can fail if the server did not boot from a config file.
- It does not replace backups of external ACL files or separately managed secrets.
- Config files can contain passwords or tokens; encrypt and restrict access.

### 6.3. ACL SAVE Is Not CONFIG REWRITE

When Redis uses an external **aclfile**:

~~~conf
aclfile /etc/redis/users.acl
~~~

In-memory ACL edits via **ACL SETUSER** must be persisted per policy with **ACL SAVE** to update the ACL file. **CONFIG REWRITE does not automatically call ACL SAVE.**

~~~text
ACL SAVE
~~~

This command applies only when Redis is configured with an **aclfile** and the client holds admin privileges; if no `aclfile` exists or it is unwritable, it returns an error. Never run **ACL LIST/GETUSER** and dump sensitive password hashes/rules into public logs: administrative and backup permissions must be separated and audited.

Managed Redis services use provider-specific IAM/ACL mechanisms; do not assume `ACL SAVE` is supported everywhere.

### 6.4. TLS, ACL, Replica and Sentinel Authentication

If current Redis uses:

~~~conf
port 0
tls-port 6379
tls-replication yes
tls-cluster yes
tls-cert-file /etc/redis/tls/node.crt
tls-key-file /etc/redis/tls/node.key
tls-ca-cert-file /etc/redis/tls/ca.pem
~~~

restoring only the RDB without matching TLS trust/certificates can block Java, replicas, and Cluster nodes from connecting. Yet when restoring into a fresh cluster, **re-issue certificates/identities for the new addresses** if old certs lack matching SANs or were revoked, rather than blindly copying old private keys.

If replication uses **masteruser/masterauth**, Sentinel uses dedicated ACLs, or Java uses Secret Manager, restore **exact secret references and permissions**; keep plaintext secrets out of backup docs and metadata.

### 6.5. Redis Modules, Redis 8, and Format Compatibility

Redis may contain objects created by RedisJSON, Search, Bloom, Vector/TimeSeries, or environment-specific modules. An RDB holding module data may **fail to load if the restore Redis lacks the matching module or runs an incompatible version**. Furthermore, Search indexes may require version/module-specific handling.

Record metadata:

~~~text
Redis version/build/release
Loaded Redis modules + versions + configs
Java client codec/serializer and schema version
Persistence file type (RDB / MP-AOF / BACKUP 8.10)
Architecture/platform and restore compatibility notes
~~~

**Never assume an RDB/AOF from a newer Redis can always be loaded by an older Redis.** Upgrades, restores, and rollbacks must verify the compatibility matrix; often rolling back the Redis binary does not allow reloading a newer persistence format.

### 6.6. Sentinel and Redis Cluster Have Dedicated Runtime Metadata

**Sentinel** typically writes state updates into its own config file, including the current primary address and failover metadata. Back up or automate reconstruction of Sentinel topology so service discovery works.

**Redis Cluster** maintains internal metadata usually named **nodes.conf**, storing node IDs, slot ownership, and epochs. This is **self-managed runtime state**, not a static config template to copy verbatim across multiple fresh nodes. Copying the same `nodes.conf` to multiple instances can cause **duplicate node IDs, wrong ownership, or broken slot coverage**.

Cluster recovery needs a clear plan: when to keep old identities/topology on **existing nodes/volumes**, and when to stand up a **fresh cluster** with new node IDs and slot assignments before loading shard data; verify via `CLUSTER SHARDS`/`NODES`/`INFO`, never blindly cloning old `nodes.conf` files onto every node.

### 6.7. Independent Backup Manifest Created by Operations

Beyond Redis's internal **AOF manifest**, operations should store a separate metadata file or database record, for example:

~~~yaml
backup_id: "redis-prod-2026-11-29T0200Z-shard-a"
source_service: "redis-checkout"
source_node_id: "node-a"
source_role: "primary"
redis_version: "8.10.x"
persistence_format: "backup-mp-aof"
source_region: "example-region-1"
snapshot_started_utc: "2026-11-29T02:00:00Z"
sealed_utc: "2026-11-29T02:02:10Z"
files:
  - "appendonly.aof.manifest"
  - "appendonly.aof.7.base.rdb"
  - "appendonly.aof.7.incr.aof"
sha256_manifest: "<sha256 computed by backup pipeline>"
encryption_key_ref: "kms://example-key-alias"
restore_test_status: "pending"
~~~

All values above are **illustrative only**, not measured results. Keep passwords and decryption secrets out of manifests. For Redis Cluster, add **shard ID, slot ranges, topology generation, and a shared backup-set ID** to tie parts belonging to the same protection run together.

## 7. Lab 1: BGSAVE, Copy RDB, and Restore on a New Redis

### 7.1. Safety Rules and Prerequisites

This lab creates and modifies only **isolated Redis containers**. Requirements:

- Docker and Bash/Linux/WSL with container permissions on a test host.
- No existing containers named **lab-redis-rdb-src** or **lab-redis-rdb-restore**.
- Localhost ports **6395** and **6396** are free.
- Test directory created via **mktemp**, containing no real data.

Use **Redis 7.4** strictly in the lab for reproducibility; never try backing up production Redis files or changing `CONFIG SET` on shared endpoints. Never place secrets/passwords in commands.

### 7.2. Create Directories and Start Source Redis

~~~bash
umask 077
LAB="$(mktemp -d /tmp/redis-backup-003.XXXXXX)"
mkdir -p "$LAB/rdb-source" "$LAB/rdb-restore" "$LAB/archive"
echo "Lab folder: $LAB"

docker run -d --name lab-redis-rdb-src \
  -p 127.0.0.1:6395:6379 \
  -v "$LAB/rdb-source:/data" \
  redis:7.4 redis-server \
  --dir /data \
  --dbfilename dump.rdb \
  --save "" \
  --appendonly no
~~~

Here **save ""** disables automatic RDB snapshots so the lab triggers `BGSAVE` manually; **appendonly no** prevents another AOF from taking priority during RDB restore. Do not apply these two settings to production without an approved persistence strategy.

Verify the lab Redis is ready:

~~~bash
docker exec lab-redis-rdb-src redis-cli PING
docker exec lab-redis-rdb-src redis-cli CONFIG GET dir
docker exec lab-redis-rdb-src redis-cli CONFIG GET dbfilename
docker exec lab-redis-rdb-src redis-cli CONFIG GET appendonly
~~~

Expect `PONG`, **dir=/data**, **dbfilename=dump.rdb**, **appendonly=no**. If outputs mismatch, stop the lab and verify you are hitting the right container before writing data.

### 7.3. Create Reconcilable Sample Data

~~~bash
docker exec lab-redis-rdb-src redis-cli SET lab:backup:order:42 paid
docker exec lab-redis-rdb-src redis-cli HSET \
  lab:backup:user:42 name An city Hue
docker exec lab-redis-rdb-src redis-cli SADD \
  lab:backup:roles:42 reader editor
docker exec lab-redis-rdb-src redis-cli ZADD \
  lab:backup:ranking 100 user42 80 user43
docker exec lab-redis-rdb-src redis-cli EXPIRE \
  lab:backup:order:42 3600
~~~

String, Hash, Set, Sorted Set, and TTL types make restore testing richer than a single key. For TTL, at restore time compare **absolute expiration / remaining TTL adjusted for elapsed time**—never expect `EXPIRE 3600` to reset back to 3600 after 10 minutes.

### 7.4. Trigger BGSAVE and Confirm Completion

~~~bash
docker exec lab-redis-rdb-src redis-cli LASTSAVE
docker exec lab-redis-rdb-src redis-cli BGSAVE
docker exec lab-redis-rdb-src redis-cli INFO persistence
docker exec lab-redis-rdb-src redis-cli LASTSAVE
~~~

**Do not copy immediately just because BGSAVE replied that it started.** Poll `INFO persistence` until **rdb_bgsave_in_progress:0** and **rdb_last_bgsave_status:ok**; verify **rdb_last_save_time** matches. Once complete, **$LAB/rdb-source/dump.rdb** is written to the volume by Redis.

Because backup jobs normally have deadlines, if the child takes too long **fail and alert** instead of waiting forever. Failures can stem from fork/OOM, full disk, permissions, or a concurrent AOF rewrite.

### 7.5. Copy the Completed Snapshot File

~~~bash
# Run ONLY AFTER BGSAVE finishes and confirms success.
test -s "$LAB/rdb-source/dump.rdb"
cp "$LAB/rdb-source/dump.rdb" \
   "$LAB/archive/rdb-point-in-time.rdb"

sha256sum "$LAB/archive/rdb-point-in-time.rdb"
ls -lh "$LAB/archive/rdb-point-in-time.rdb"
~~~

Save the hash/checksum, size, and timestamp in the backup manifest; for real offsite backups, upload over an encrypted channel to independent storage and verify the checksum of **the uploaded copy**, not just the local file.

In the lab, cloud upload is unnecessary. In a production pipeline, never overwrite an existing filename; name by backup ID/timestamp and publish atomically after copy and verification pass.

### 7.6. Verify RDB Integrity

If the image provides `redis-check-rdb`:

~~~bash
docker run --rm \
  -v "$LAB/archive:/archive:ro" \
  redis:7.4 redis-check-rdb /archive/rdb-point-in-time.rdb
~~~

**redis-check-rdb** catches format/checksum issues, yet does not prove all business writes made the snapshot or that connection configs suffice. Therefore, continue to **restore and read back data**.

### 7.7. Start an Isolated Restore Redis

~~~bash
# Restore into a NEW data directory; never overwrite source server.
cp "$LAB/archive/rdb-point-in-time.rdb" \
   "$LAB/rdb-restore/dump.rdb"

docker run -d --name lab-redis-rdb-restore \
  -p 127.0.0.1:6396:6379 \
  -v "$LAB/rdb-restore:/data" \
  redis:7.4 redis-server \
  --dir /data \
  --dbfilename dump.rdb \
  --save "" \
  --appendonly no
~~~

Target Redis uses its own port **6396**. When Redis starts cleanly, it loads the copied **dump.rdb** file. If startup fails, check container logs and file format/version; never point production Redis at an unverified file.

### 7.8. Read Data From Restored Redis

~~~bash
docker exec lab-redis-rdb-restore redis-cli PING
docker exec lab-redis-rdb-restore redis-cli GET lab:backup:order:42
docker exec lab-redis-rdb-restore redis-cli HGETALL lab:backup:user:42
docker exec lab-redis-rdb-restore redis-cli SMEMBERS lab:backup:roles:42
docker exec lab-redis-rdb-restore redis-cli ZRANGE \
  lab:backup:ranking 0 -1 WITHSCORES
docker exec lab-redis-rdb-restore redis-cli TTL lab:backup:order:42
~~~

Expect `GET` to return **paid**, Hash to hold **name=An/city=Hue**, Set to contain **reader/editor**, Sorted Set ordered by score, and TTL consistent with elapsed time. If the TTL key expired because the lab sat idle too long, that does not automatically indicate backup corruption—evaluate timestamps and expiration policy.

You can also compare **DBSIZE** between source and restore in the lab, though matching key counts are **insufficient** to verify fields, values, TTLs, consumer groups, or module contents.

### 7.9. Clean Up Within Scope

~~~bash
docker rm -f lab-redis-rdb-restore lab-redis-rdb-src
~~~

Afterward, remove **$LAB** only after confirming it is the `mktemp` directory you created and holds nothing you still need. Never run recursive deletes on unverified variables or production Redis paths. If continuing to the AOF lab next, **keep `$LAB/archive`** and remove only the two RDB containers.

## 8. Lab 2: Backing Up and Restoring a Redis 7.4 MP-AOF Set

### 8.1. Create a Separate AOF Instance to Avoid Affecting the RDB Lab

This lab reuses **$LAB** created in Section 7. If opening a new terminal, set it to the exact path printed in Section 7, never a real Redis data directory.

~~~bash
mkdir -p "$LAB/aof-source" "$LAB/aof-restore"

docker run -d --name lab-redis-aof-src \
  -p 127.0.0.1:6397:6379 \
  -v "$LAB/aof-source:/data" \
  redis:7.4 redis-server \
  --dir /data \
  --appendonly yes \
  --appenddirname appendonlydir \
  --appendfilename appendonly.aof \
  --appendfsync everysec \
  --save ""
~~~

Redis 7.4 with AOF enabled creates the file set in **/data/appendonlydir**. Never assume a single **/data/appendonly.aof** file is the whole backup; check exact configs and the manifest.

### 8.2. Generate Data Changing Over Time

~~~bash
docker exec lab-redis-aof-src redis-cli PING
docker exec lab-redis-aof-src redis-cli SET lab:backup:aof:order:7 pending
docker exec lab-redis-aof-src redis-cli HSET \
  lab:backup:aof:user:7 name Binh state active
docker exec lab-redis-aof-src redis-cli XADD \
  lab:backup:aof:events '*' order 7 event created
docker exec lab-redis-aof-src redis-cli SET lab:backup:aof:order:7 paid

docker exec lab-redis-aof-src redis-cli INFO persistence
docker exec lab-redis-aof-src redis-cli CONFIG GET appenddirname
~~~

These commands create a modified String, a Hash, and a Stream. Even with **appendfsync everysec**, never assume a command that just returned `OK` is already fsynced instantaneously.

### 8.3. Fetch Rewrite Setting and Check Status

~~~bash
docker exec lab-redis-aof-src redis-cli CONFIG GET \
  auto-aof-rewrite-percentage
docker exec lab-redis-aof-src redis-cli INFO persistence
~~~

On the fresh lab instance, note the initial rewrite value (typically **100** in example configs). In production pipelines, the controller must store the **actual value** per node and restore it even upon failure.

### 8.4. Temporarily Pause Rewrites While Copying

~~~bash
# Only on container lab-redis-aof-src.
docker exec lab-redis-aof-src redis-cli CONFIG SET \
  auto-aof-rewrite-percentage 0

docker exec lab-redis-aof-src redis-cli INFO persistence
~~~

Before copying, verify:

~~~text
aof_rewrite_in_progress:0
aof_rewrite_scheduled:0  (if reported by Redis version)
aof_last_write_status:ok
~~~

Never invoke **BGREWRITEAOF** during backup. If a rewrite is still running, wait for it to finish or mark the backup job for retry; never "fix" it by deleting live AOF files.

### 8.5. Copy the Entire appendonlydir Directory

~~~bash
# Only when no AOF rewrite is active and data volume belongs to lab.
cp -a "$LAB/aof-source/appendonlydir" \
      "$LAB/archive/appendonlydir"

ls -lh "$LAB/archive/appendonlydir"
sha256sum "$LAB/archive/appendonlydir/"*
~~~

Because the lab has no other writers beyond Step 8.2, files are effectively quiescent once fsynced. In live systems with active writers, copying an INCR being appended may capture only a **prefix** as of copy time; use a runbook guaranteeing file/manifest consistency, matching RPO, post-copy checks, and prefer **BACKUP 8.10+** or filesystem snapshots when available.

**Never copy only the `.base.rdb` file.** **appendonly.aof.manifest** and every file it references must stay together in the artifact and be protected as a unit.

### 8.6. Restore the Rewrite Policy to Its Previous Value

~~~bash
# 100 is correct only if Step 8.3 showed LAB started at 100.
docker exec lab-redis-aof-src redis-cli CONFIG SET \
  auto-aof-rewrite-percentage 100
docker exec lab-redis-aof-src redis-cli CONFIG GET \
  auto-aof-rewrite-percentage
~~~

Never leave auto-rewrite disabled long-term because a backup pipeline errored or timed out. Production jobs should use **finally/defer** to restore config, plus alerts if restoring config fails.

### 8.7. Start a Fresh AOF Redis From the Backed-Up Set

~~~bash
# Target Redis is a separate instance with a completely empty volume.
cp -a "$LAB/archive/appendonlydir" \
      "$LAB/aof-restore/appendonlydir"

docker run -d --name lab-redis-aof-restore \
  -p 127.0.0.1:6398:6379 \
  -v "$LAB/aof-restore:/data" \
  redis:7.4 redis-server \
  --dir /data \
  --appendonly yes \
  --appenddirname appendonlydir \
  --appendfilename appendonly.aof \
  --appendfsync everysec \
  --save ""
~~~

Here, the restored Redis reads the **AOF set per manifest**. Never place another AOF set into the restore data directory expecting Redis to guess the right one. Inspect startup logs if Redis reports a corrupt manifest, missing segments, or incompatible format.

### 8.8. Reconcile AOF Restored Data

~~~bash
docker exec lab-redis-aof-restore redis-cli PING
docker exec lab-redis-aof-restore redis-cli GET lab:backup:aof:order:7
docker exec lab-redis-aof-restore redis-cli HGETALL lab:backup:aof:user:7
docker exec lab-redis-aof-restore redis-cli XRANGE \
  lab:backup:aof:events - +
docker exec lab-redis-aof-restore redis-cli INFO persistence
~~~

Expect `order:7` to be **paid**, Hash to contain `name`/`state`, and Stream to hold the `created` event. On mismatch, investigate the **AOF manifest, file sequences, fsync status, timeline, and restore steps**; never manually edit keys in the restored Redis to match source and mark the backup PASS.

### 8.9. Clean Up AOF Lab Containers

~~~bash
docker rm -f lab-redis-aof-restore lab-redis-aof-src
~~~

Delete only **containers named by this lab**. `$LAB/archive` may be kept briefly for additional checksum/restore checks, then removed safely upon completion. Never delete real Redis sources or shared volumes.

### 8.10. What Did the Lab Prove?

| Outcome | What can be claimed | What cannot be inferred |
| --- | --- | --- |
| `BGSAVE` created RDB | Point-in-time snapshot exists | Backed up to another region |
| Redis restored from RDB | Snapshot loads on same-version lab Redis | All production modules/versions are compatible |
| Copied MP-AOF and restored | Lab AOF set had complete manifest/segments | Copying arbitrary AOF during rewrites is always safe |
| Restored Redis has Stream event | Event existed in backup | External consumers processed it exactly once |
| Verified local checksums | Local file wasn't altered unexpectedly | Offsite copy shares checksum without verifying it |
| Both RDB and AOF worked | Two persistence options work | Zero data loss across every failure |

## 9. Restore Runbook: Restoring the Right Data to the Right System

### 9.1. Rule: Never Restore Over a Live Redis Receiving Writes Without a Cutover Plan

Restoring is a **full-state-replacing operation** that can wipe newer data or cause applications to read a stale snapshot. Never overwrite `dump.rdb` or AOF directly onto a running Redis volume and restart blindly.

A production restore should follow these phases:

~~~mermaid
flowchart TD
    A["Incident / restore request"] --> B["Define RPO/RTO and blast radius"]
    B --> C["Select backup version + verify checksum"]
    C --> D["Provision isolated Redis, matching version/modules"]
    D --> E["Load RDB or MP-AOF"]
    E --> F["Verify keys/values/TTLs/Streams/ACL/TLS"]
    F --> G{"Meets business criteria?"}
    G -- "No" --> H["Isolate issue, pick another backup/reconcile"]
    G -- "Yes" --> I["Controlled traffic cutover"]
    I --> J["Monitor and record recovery point"]
~~~

### 9.2. Selecting a Recovery Point Requires Real Timeline Context

Suppose:

~~~text
02:00  RDB Backup #A
02:15  RDB Backup #B
02:24  App accidentally DELs several keys
02:30  RDB Backup #C captures post-error state
02:35  Incident detected
~~~

Picking the newest backup **#C** still carries the deletion error; sometimes you must revert to **#B**, then replay/reconcile valid changes from 02:15 up to just before 02:24.

No "pick the newest timestamp" algorithm can distinguish good writes from bad writes. You need an **incident timeline, business source of truth, backup schedules, and audit logs**.

### 9.3. Restoring From RDB on Redis 7.x

Given a verified RDB:

1. Select a **compatible Redis binary/modules** for the snapshot format.
2. Create a **clean data directory** and place only the target RDB under the configured **dbfilename**.
3. Set **dir**, **dbfilename**, and **appendonly no** for the isolated RDB load so no stray AOF is loaded.
4. Start Redis and inspect startup logs; verify zero RDB checksum/format/module errors.
5. Read representative keys; verify TTLs/expirations, data types, Streams/consumer groups, and business values.
6. Reconcile against SQL/event stores when Redis is not the sole transactional source.
7. Promote the restored system to live primary only through an approved cutover/failover workflow.

To re-enable AOF after loading an RDB, use your **version's proper persistence conversion procedure** rather than simply flipping `appendonly yes` and restarting arbitrarily. Never delete production source AOFs to "force" an RDB load.

### 9.4. Restoring From Redis 7+ MP-AOF

Given an AOF backup:

1. Confirm the backup holds **manifest, BASE, and every INCR** referenced by the manifest.
2. Place **the entire file set** in the matching `appenddirname` under a clean data dir.
3. Configure **appendonly yes**, `appendfilename`/`appenddirname` matching the artifact layout and version.
4. Start Redis and check AOF replay logs; if files are missing, never "plug in" an INCR file from another backup set.
5. Verify data, cardinalities, Stream events/PEL, and TTLs.
6. Record actual recovery timestamp and RPO delta against business activity.

If an AOF is corrupted, **preserve the original backup untouched** and analyze/repair only on a **copy**. `redis-check-aof` can detect/repair certain errors depending on version, yet **`--fix`** may discard everything from the corruption point onward, losing data. Never manually edit manifests or delete INCR files just to make Redis start without understanding what is inside.

### 9.5. TTLs in Restored Data

Redis stores expiration as an absolute timestamp or format-appropriate representation. Therefore:

~~~text
T0: SET session:42 active EX 3600
T1: RDB created minutes later
T2: Restored two days later
~~~

`session:42` **may already be expired and absent** when Redis restores; it does not restart a fresh one-hour countdown just from loading a backup. This honors the TTL contract, not a backup bug.

Conversely, sessions/counters **lacking TTLs that should have expired** can reappear if prior schemas missed setting TTLs. Restoring can resurrect historical data defects, so run separate business cleanup/validation.

### 9.6. Checking Redis Streams and Pending Messages

A Redis Streams restore should check:

~~~text
TYPE events:orders
XLEN events:orders
XINFO STREAM events:orders
XINFO GROUPS events:orders
XPENDING events:orders order-group
~~~

After restore, consumer group state, PEL, last-delivered ID, and entries revert to snapshot time; an external consumer may have **already processed a message after the backup point** whose `XACK` never reached the backup.

**Result:** events may be reprocessed. Consumers must be idempotent by event/operation ID or use a transactional inbox/outbox—never promise system-wide exactly-once purely from RDB/AOF.

### 9.7. Restoring Into Isolated Environments to Prevent Data Leaks

RDB/AOF files can hold tokens, sessions, emails, addresses, and sensitive records. A staging restore Redis must never:

- Expose Redis ports to the Internet or leave default users without ACLs.
- Accidentally connect to production workers/consumers and re-trigger jobs.
- Fire real emails, payments, or callbacks while testing read paths.
- Copy real data into uncontrolled dev environments.

Enforce network isolation, proper redaction/test fixtures, access controls, and data wipe deadlines. Run only approved verification queries.

### 9.8. Criteria for a Restore Drill to PASS

| Check | Pass condition |
| --- | --- |
| File integrity | Checksums, sizes, and complete manifest/segments |
| Redis startup | Server loads data cleanly with zero format/module errors |
| Type correctness | String/Hash/Set/ZSet/Stream types match |
| Value correctness | Sample keys/values match source or snapshot metadata |
| TTL correctness | Expirations align with timestamps, without artificially resetting initial TTLs |
| Authentication | ACLs/TLS/secret refs work properly in restored environment |
| App compatibility | Java client codecs/schemas and API smoke tests pass |
| RPO evidence | Data gap measured between recovery point and incident |
| RTO evidence | Elapsed time measured from incident start to service restoration |
| Isolation | Zero writes leaked to production from test environment |
| Clean-up | Temp artifacts/secrets purged per retention policy |

"`Redis PING returned PONG`" is **not enough** to mark a restore PASS. Redis can start with an empty dataset, wrong version, missing modules, or an unintended AOF.

## 10. Redis Cluster and Sentinel: Backing Up Distributed Keyspaces

### 10.1. Each Primary Owns a Subset of Hash Slots

Redis Cluster spans **16,384 hash slots** distributed across primaries. One **`BGSAVE` on primary A** saves only the keys held by that node; it **does not** snapshot all remaining primaries.

~~~mermaid
flowchart LR
    subgraph CL["Redis Cluster"]
        A["Primary A | slot set A"]
        B["Primary B | slot set B"]
        C["Primary C | slot set C"]
    end
    A --> BA["Backup A + slot map"]
    B --> BB["Backup B + slot map"]
    C --> BC["Backup C + slot map"]
    BA --> Z["Cluster-wide backup set"]
    BB --> Z
    BC --> Z
~~~

You need **backups from every required shard/primary**, or equivalent backups from corresponding replicas with measured lag. Never combine backups of two replicas of the same primary and treat them as two different shards.

### 10.2. Record Slot Ranges, Primary IDs, and Backup Timestamps

For every backup set, store:

~~~text
backup_set_id
cluster_name / environment
node_id, role, shard_owner, replication offset
slot ranges owned by node at backup time
timestamp start / snapshot complete / seal
Redis version, module versions
RDB/AOF format and SHA-256 of each file
~~~

If the Cluster is **resharding**, keys/slots may be in `migrating`/`importing` states. Backing up nodes at different times can observe moving data, causing **duplicate or missing** keys if snapshots are combined improperly. Avoid resharding during backup windows or use a coordinator ensuring clear cutover boundaries.

### 10.3. There Is No Default Atomic Snapshot Across Redis Cluster

Suppose order X is split:

~~~text
stock:{sku9}        -> shard A
order:{order42}     -> shard B
~~~

At T1, shard A decrements stock; at T2, shard B writes the order. If A is backed up before T1 and B after T2, a restore can contain the order without the stock decrement, even though every RDB file is valid.

Ways to prevent misconceptions:

- Keep keys requiring atomic updates in the same **hash slot** by design where possible.
- When truly cross-shard, rely on **a transactional source of truth, outbox/inbox, operation IDs, and reconciliation**.
- Optionally introduce a **write barrier/quiesce** for coordinated snapshots if RPO/RTO and business permit.
- On Redis 8.10, per-shard `BACKUP SEAL` still does not create a simultaneous cross-shard transaction.

### 10.4. Back Up Replica or Primary?

| Criterion | From primary | From replica |
| --- | --- | --- |
| Write freshness | Closest to write path | Can lag due to replication delay |
| Fork/disk overhead | Directly impacts primary | Can offload primary impact |
| Role stability | Primary can fail over | Replica can be promoted to primary |
| Consistency guarantee | Node point-in-time | Replica point-in-time; does not prove latest writes |
| What to monitor | CPU, CoW, AOF/RDB, slot changes | Offsets/lag, resyncs, roles, persistence health |

Choose based on load headroom, failure domains, and **actual RPO**. For critical data, you may combine replica snapshots with primary-offset/reconciliation policies rather than picking one side solely for "lower load."

### 10.5. Sentinel Differs From Redis Cluster

**Sentinel** monitors a primary/replica group and helps clients find the active primary; it **does not shard the keyspace** like Redis Cluster. Usually you back up only **that replication group's** dataset per service, while preserving **Sentinel discovery configs, ACLs/TLS, and failover procedures**.

After a failover:

~~~text
Before: Primary A, Replica B
After:  Primary B, Replica A (once A recovers)
~~~

A backup job hardcoded to "always back up A" might start pulling from **a heavily lagging replica or an isolated node**. Jobs should verify role, source identity, and replication offset before certifying a new backup.

### 10.6. Restoring a Fresh Cluster Requires Data and Slot Coordination

**Never** copy the same RDB/AOF onto all new primaries: that duplicates data and breaks slot partitioning. Never copy the same **`nodes.conf`** onto all new nodes either.

A Cluster restore requires:

1. Restoring or standing up a Cluster topology matching shard counts and slot assignments.
2. Mapping which snapshots correspond to which **shards/slot ranges** at the recovery point.
3. Loading data into matching node/slot ownership or using supported migration tools.
4. Rebuilding replicas, permissions/TLS, and modules matching source.
5. Verifying `CLUSTER INFO`/`SHARDS`/`NODES`, 16,384 slot coverage, and sample keys per shard.
6. Reconciling business events/SQL and client state at cutover.

If changing shard counts during restore, that is a **data and topology migration**, not a simple file copy. Separate initial "restore to exact source state" from scaling/resharding projects when RTO matters.

### 10.7. Restoring Does Not Make Redis Cluster Pick the Most Accurate Business State

When shard A's snapshot is newer than shard B's, Cluster has no mechanism to inspect two timestamps and repair business invariants. Record **backup-set timestamps, inter-shard skew, and externally committed events**, especially for payments, inventory, quotas, and event queues.

**Reminder:** Per-shard Redis backups protect node data. **Application-level consistency** must be engineered beyond filesystem persistence when multiple shards or systems share a transaction.

## 11. Backup Storage Policy: Offsite, Encryption, Retention, and Access Control

### 11.1. Never Keep the Only Copy in the Same Failure Domain

A backup on the **same volume/PVC/disk** as source Redis fails to survive volume loss. A copy in the same availability zone may not survive an AZ outage. Consider the **3-2-1 principle**:

- At least three copies of data counted appropriately: one live copy plus backup copies.
- Two distinct storage media or independent failure domains to eliminate single points of failure.
- At least one copy **offsite / out-of-region** aligned with RPO/RTO and compliance.

This is a design principle, not a Redis command. Some systems also require **immutable/offline copies, multi-region storage, air-gapped workflows, or cross-account vaults**.

### 11.2. Encrypt Backups in Transit and at Rest

Redis RDB/AOF files can hold sessions, tokens, PII, financial states, and Stream payloads. Therefore:

~~~text
Redis data dir
    -> verify artifact
    -> encrypt via KMS/envelope encryption or approved tool
    -> upload over TLS to independent storage
    -> verify checksums/metadata
    -> enforce retention/immutability policies
~~~

Never store **private keys or decryption passwords** in the same bucket with the same permissions as the backups. Losing KMS keys/credentials or unwrap rights leaves backups physically intact yet **unrecoverable**. Test secret access paths during DR, including cross-account/cross-region scenarios.

### 11.3. Checksums, Integrity, and Authenticity

~~~bash
# After obtaining backup artifacts in a lab environment:
sha256sum /path/to/backup/dump.rdb
sha256sum /path/to/backup/appendonlydir/*
~~~

SHA-256 detects unexpected file alterations when comparing against an earlier recording. However, **a checksum file in the same folder can be altered alongside the backup by an attacker**. For critical backups, store checksums/manifests in a control plane with separate write permissions or use digital signatures / immutable metadata.

Verify at minimum:

1. File inventory has zero missing items.
2. Total byte counts and pre/post-upload checksums match.
3. Metadata matches source node, backup time, and version.
4. Actual download and decryption succeed.
5. Readability tested on a compatible Redis version.

### 11.4. Retention Is More Than Just Day Counts

Illustrative policy example:

| Copy tier | Assumed cadence | Illustrative retention | Goal |
| --- | --- | --- | --- |
| Recent RDB snapshots | Hourly | 48 hours | Recover from recent faults |
| Daily RDB | Daily | 30 days | Revert past delayed logic bugs |
| Weekly/monthly RDB | Per policy | Months | Audits / long-term recovery |
| Sealed MP-AOF backup | Per RPO | Based on data value | Closer recovery points |
| Restore drills | Monthly/quarterly | Retain reports/evidence | Prove recovery duration and quality |

These intervals are **not Redis defaults**. Tune by data criticality, storage cost, legal mandates, data churn rate, and bug detection time. If a logic bug surfaces after 40 days while backups expire after 30 days, you may have no clean pre-bug checkpoint left.

### 11.5. Retention and Legal Holds

In object storage, bucket versioning/immutability protects against accidental deletion or ransomware when configured properly. Still:

- Retention must comply with data deletion rights and privacy regulations per company policy.
- Backups can retain records already deleted in production; maintain workflows to honor data subject deletion requests.
- Deleting a key in Redis with `DEL` **does not** remove it from archived RDB objects.
- When restoring an older backup, apps may need to replay a **deletion journal/tombstone log** before reopening public traffic.

### 11.6. Separation of Backup Operator Duties

| Role | Permissions to grant | Permissions to withhold |
| --- | --- | --- |
| Backup job | Create/read artifacts, upload to target bucket, run approved admin commands | `FLUSHALL`, access to unrelated databases |
| Restore operator | Retrieve approved copies, provision restore environments, decrypt via KMS | Deleting all production backups |
| Security/KMS admin | Manage encryption keys and rotation | Arbitrary plaintext reads of Redis datasets |
| Auditor | View manifests/statuses/checksums/restore reports | Reading secrets or Redis payloads |

Avoid a single root/account key able to **read data + delete backups + alter KMS policies** across the pipeline. Audit every delete or retention override.

### 11.7. Cost and Lifecycle

Hourly 50 GiB RDBs can consume tens of TB over 30 days before compression or storage tiering. AOF INCR files grow rapidly under heavy write workloads even if net dataset size stays flat.

Budget roughly:

~~~text
Storage cost ~ size per backup × retained backup count
Data transfer ~ size per backup × backup frequency
Restore throughput ~ download + decrypt + Redis load + warm-up
~~~

These approximations omit incremental/dedup/compression effects and request fees. Never slash retention blindly to cut costs while ignoring RPO, compliance, or recovery from accidental deletes.

## 12. Monitoring Backup Pipelines and Operational Failures

### 12.1. Backup SLOs Must Measure Both Freshness and Restorability

Useful metrics:

| Metric | Meaning |
| --- | --- |
| **last_successful_backup_timestamp** | Timestamp of the last verified completed backup |
| **last_verified_restore_timestamp** | Timestamp of the last successful download/decrypt/restore test |
| **backup_age_seconds** | Age of newest recoverable point vs. RPO |
| **backup_duration_seconds** | Duration of `BGSAVE` / `BACKUP START→SEAL` and upload |
| **backup_artifact_size_bytes** | Size of each RDB/BASE/INCR |
| **backup_checksum_mismatch_total** | Count of file integrity failures |
| **backup_copy_upload_failures_total** | Source, network, object storage, or KMS errors |
| **restore_duration_seconds** | Measured recovery duration vs. RTO |
| **aof_rewrite_disabled_duration** | Catches jobs leaving auto-rewrite disabled too long |
| **backup_sealed_age_seconds** | Catches Redis 8.10 `BACKUP` sets awaiting `CLEANUP` |
| **backup_storage_free_bytes** | Free space on Redis volume/staging/bucket |
| **cluster_backup_set_completeness** | Are all required shards present in the same backup set? |

Metrics should use bounded-cardinality labels such as **service, environment, cluster, shard, backup format, region, outcome**. Never put full keys, tokens, user IDs, or UUIDs into metric labels.

### 12.2. INFO persistence for RDB and AOF

~~~text
INFO persistence
~~~

Key fields depending on version:

| Field | Meaning |
| --- | --- |
| **rdb_bgsave_in_progress** | Whether an RDB child is running |
| **rdb_last_bgsave_status** | Success/error status of last snapshot |
| **rdb_last_save_time** | Timestamp of last successful snapshot |
| **rdb_last_bgsave_time_sec** | Duration of last snapshot |
| **rdb_last_cow_size** | Copy-on-write memory consumed by RDB child |
| **aof_enabled** | Whether AOF is enabled at runtime |
| **aof_rewrite_in_progress** | Whether AOF rewrite is active |
| **aof_rewrite_scheduled** | Whether a rewrite is queued |
| **aof_last_bgrewrite_status** | Status of last AOF rewrite |
| **aof_last_write_status** | Status of AOF writes |
| **aof_delayed_fsync** | Indicator of delayed fsyncs |

Fields may vary or be absent across versions and managed services; handle missing metrics explicitly rather than treating absence as **ok**.

### 12.3. RDB Fork and Copy-on-Write (CoW)

`BGSAVE` can fork a **child** sharing virtual address pages. As the parent continues writing, modified memory pages trigger **copy-on-write**, adding RAM pressure. If Redis sits near cgroup/container memory limits, `BGSAVE` can fail or trigger the OOM killer.

In your backup plan:

- Measure **`used_memory`, RSS, peak, `rdb_last_cow_size`/`aof_last_cow_size`**.
- Leave headroom for write rates and child lifetimes.
- Monitor free disk, IOPS, and CPU during snapshots/uploads.
- In Redis Cluster, avoid forking all primaries simultaneously under high memory pressure.
- Never increase backup frequency without benchmarking at peak load.

### 12.4. Failure Table and Recommended Actions

| Symptom | Common cause | Action |
| --- | --- | --- |
| **rdb_last_bgsave_status:err** | Full disk, permissions, fork failure | Check Redis logs, disk, memory, dir permissions; retry after fixing |
| **MISCONF Redis is configured to save RDB snapshots...** | Redis rejects writes after snapshot failure per policy | Fix root cause; never blindly disable `stop-writes-on-bgsave-error` |
| **aof_last_write_status:err** | AOF/disk write error | Fix storage, verify durability |
| **aof_rewrite_in_progress:1** during AOF backup | Rewrite generating new base/manifest | Wait for finish or retry; never mix generations |
| **AOF manifest missing INCR** | Incomplete copy, rewrite race | Re-take consistent backup; never patch files manually |
| **BACKUP START unknown command** | Redis <8.10 or unsupported provider | Use RDB/MP-AOF procedure matching version |
| **BACKUP START stalled** | Busy child, non-empty `backupdirname`, disk | Check `BACKUP STATUS`, `INFO persistence`, logs |
| **Sealed backups filling disk** | Forgot `BACKUP CLEANUP` or bad retention | Confirm offsite copy, then clean via proper command |
| **ACL SAVE error** | No `aclfile` or unwritable | Check ACL policy and external `aclfile` |
| **Checksum mismatch** | Transfer/file corruption or artifact mismatch | Do not promote; re-download or pick another backup |
| **Restore produces empty dataset** | Wrong `dir`, `appendonly`, or filename | Check startup logs, `CONFIG GET`, exact backup ID |
| **Redis starts, yet Java AUTH fails** | Missing ACLs/secrets/TLS trust | Restore configs/secret references, test client |
| **Restore fails: unknown RDB encoding** | Incompatible Redis/module version | Pick verified compatible Redis/module version |
| **DBSIZE differs from source** | TTLs elapsed, source kept writing, stale snapshot, missing shard | Reconcile timestamps and business data |
| **Redis Cluster missing keys post-restore** | Missing shard backup, reshard race, wrong slot map | Check backup-set manifest, `CLUSTER SHARDS`, reconcile |
| **Cannot decrypt backup** | KMS key/role lost or revoked | Rehearse decryption permissions, rotation, and DR |

### 12.5. Do Not Fix MISCONF by Disabling Durability Policy

If Redis reports:

~~~text
MISCONF Redis is configured to save RDB snapshots, but it is currently unable to persist on disk
~~~

the cause may be full disk, permissions, fork/CoW, or storage faults. Where Redis holds critical data, running **`CONFIG SET stop-writes-on-bgsave-error no`** lets writes continue silently while snapshots keep failing, masking data-loss exposure. Only apply it after assessing impact with a recovery plan—never treat it as the root-cause fix.

### 12.6. Restrict Admin Privileges in Production

`BGSAVE`, `CONFIG SET/REWRITE`, `ACL SAVE`, and `BACKUP` commands are administrative operations with resource impact. Never grant these to general Java application accounts so apps can trigger backups inline during transactions.

Run backups via a **dedicated control-plane job** with scoped RBAC/ACLs, audit logs, maintenance windows/quotas, and explicit command allowlists.

### 12.7. Alert on RPO Rather Than Only "Job Failed"

Example:

~~~text
RPO target: 15 minutes
Backup schedule: every 5 minutes
Two consecutive jobs fail
Time since last verified backup: 17 minutes
=> Alarm: RPO breached
~~~

A case where **the job exited cleanly yet upload/checksum verification failed** must also treat the backup as unusable for DR. Likewise, never claim RTO is met without measuring download/decrypt/restore and app startup times.

## 13. Backups Before and During Redis Upgrades

### 13.1. Upgrades Potentially Change Formats and Topology

Upgrading Redis, Java clients, or modules can alter RDB/AOF versions and encodings, module metadata/indexes, config defaults, replication compatibility, TLS/ACLs, and AOF layout. **Newer Redis reading older RDBs does not mean older Redis can read files written by newer Redis.**

Any downgrade requires **real restore testing** and a clear plan for handling writes committed after the upgrade.

### 13.2. Pre-Maintenance Protection Package

1. Create a **complete, consistent, checksummed** RDB/MP-AOF backup covering all relevant shards.
2. Confirm the copy is off-node/off-volume and test-load it on a compatible Redis version.
3. Back up **`redis.conf`, `aclfile`, certificate/secret references, module versions, deployment manifests, and topology**.
4. Record Redis binary/container image digests, module versions, Java client codecs, and schemas.
5. Capture baseline `INFO persistence`, replication, `CLUSTER INFO/SHARDS`, memory/disk, p95/p99, and error rates.
6. Check any active `BGSAVE`/AOF rewrite/backup jobs and establish a controlled change window.
7. Define RPO/RTO, rollback criteria, and approvers.

A **pre-upgrade backup** is the baseline minimum; it must actually restore cleanly under your rollback plan.

### 13.3. Dry-Run Upgrades Should Exercise Protected Realistic Data

~~~text
Verified backup of representative dataset
 -> Isolated source-version Redis, load and baseline
 -> Smoke test keys/TTL/Streams/ACLs/modules/Java
 -> Upgrade to target-version Redis in staging
 -> Measure startup, latency, disk, replication, compatibility
 -> Take fresh backup from target version
 -> Test rollback using source-version backup
 -> Report for go/no-go decision
~~~

Merely booting the new Redis version **with an empty database** does not prove compatibility with real Stream consumer groups, module RDBs, ACLs, or multi-part AOFs.

### 13.4. Rolling Upgrades With Replication and Sentinel

- Verify the replication compatibility matrix in exact release notes.
- Maintain replica/availability redundancy; never restart the entire fleet simultaneously if RTO forbids downtime.
- Watch replication links, lag, AOF/RDB statuses, node roles, and client reconnects after every step.
- After failover, confirm backup jobs target the **right node by role/shard**, not a stale endpoint.
- Avoid heavy snapshots concurrently with full resyncs when memory headroom is tight.

Primary/replica upgrade ordering depends on topology and version; never apply one rigid script across every Redis release.

### 13.5. Redis Cluster: Avoid Simultaneous Resharding Unless Needed

~~~text
Changing slot ownership
 + node restarts / failovers
 + replication catch-up
 + BGSAVE / AOF rewrites
 + Java MOVED/ASK/reconnects
 = multi-dimensional risk hard to isolate
~~~

Where possible, follow **verified backup → runbook upgrade → verify cluster coverage → reshard separately**. When restoring, know which nodes owned which slots when each backup was taken.

### 13.6. Rolling Back Binaries Differs From Rolling Back Datasets

Suppose target Redis accepted 10 minutes of writes before hitting an incident. Reverting to the old binary is safe only if persistence formats and modules are backward-compatible. Reverting to the pre-upgrade backup can lose those 10 minutes of new writes. Retaining valid writes requires **event replay, an outbox, or reconciliation**.

Never announce a **zero-data-loss** rollback simply because the old container image is still around.

### 13.7. Post-Upgrade Checklist

| Area | Checks |
| --- | --- |
| Persistence | Startup/load, RDB/AOF rewrites/`BGSAVE`, disk growth |
| Data | Keys/TTLs/Hashes/Sets/ZSets/Streams/consumer groups |
| Topology | `INFO replication`, `CLUSTER SHARDS/NODES`, Sentinel failover |
| Java | Lettuce/Jedis codecs, TLS/ACLs, transactions, `MOVED`/`ASK` |
| Modules | Load, versions, Search/JSON/Vector metadata |
| Observability | p99 latency, errors, RSS, QPS, lag |
| Backups | Subsequent jobs succeed and remain restorable |
| Security | Secret/certificate lifecycle, RBAC, network policies |

## 14. Consistency With Java Applications and External Systems

### 14.1. RDB/AOF Do Not Capture All Application State

Java applications commonly pair Redis with PostgreSQL/MySQL for orders, Kafka for events, S3 for documents, and payment/notification services. Restoring Redis to 12:00 while PostgreSQL sits at 12:10 **is not a coordinated transaction rollback**.

Redis keys such as idempotency markers, cached stock, and job states can conflict with the source of truth. Define **post-restore reconciliation mechanisms** before reopening traffic.

### 14.2. Reservation Example With Redis and SQL

~~~mermaid
sequenceDiagram
    participant C as Client
    participant J as Java service
    participant R as Redis
    participant DB as PostgreSQL
    C->>J: POST reservation requestId=abc
    J->>DB: Transaction creates reservation + outbox
    DB-->>J: COMMIT
    J->>R: SET reservation:abc:status confirmed
    R-->>J: OK
    Note over R: After restore from older RDB, marker may be missing
    C->>J: Retry requestId=abc
    J->>DB: Query requestId
    DB-->>J: Existing reservation
    J-->>C: Return previous result, do not process twice
~~~

This pattern relies on request IDs, proper uniqueness/transactions in the source database, and idempotent handling. **AOF fsync or RDB backups do not replace SQL transactions**; they only protect Redis-resident data within defined limits.

### 14.3. Never Run BGSAVE in the HTTP Request Path

Anti-pattern:

~~~java
// Illustrative code; never use in production:
public Receipt checkout(Order order) {
    redis.set("order:" + order.id(), "paid");
    redis.bgsave(); // Requires admin rights, only starts snapshot, doesn't wait.
    return new Receipt(order.id());
}
~~~

This triggers fork/disk I/O per request, grants backup admin rights to the app account, doesn't confirm snapshot completion, and **uploads nothing offsite**. The right design is a **dedicated backup controller/scheduler** with least-privilege ACLs, job coordination, monitoring, and restore drills.

### 14.4. Java Cache-Aside Needs Post-Restore Warmup

If Redis restores empty or from a very old snapshot:

~~~text
Redis restart / restore
 -> thousands of simultaneous cache misses
 -> multiple Java instances query SQL
 -> primary database overloads
 -> cascading timeouts
~~~

Recovery plans need **controlled warmup, rate limiting, request coalescing, TTL jitter, and circuit breakers**, opening full traffic only once capacity holds. `PING` returning `PONG` **does not certify peak-load readiness**.

### 14.5. Redis Backups Do Not Span Multi-Source Transactions

~~~text
Redis key order:42
SQL row orders.id=42
Kafka offset partition=3
S3 object receipt/42.pdf
~~~

An RDB snapshot does not include SQL, Kafka, or S3. Recovering the entire workflow requires coordinating **backup timelines, event offsets, consumer idempotency, and replay**. Without a cross-system consistent snapshot, use a source-of-truth database and rebuild Redis state from a defined event checkpoint.

### 14.6. Java Serialization Also Needs Version Metadata

Redis stores bytes. Java services using JSON, Protobuf, JDK serialization, or custom codecs can change formats across upgrades. Even when Redis loads RDB/AOF cleanly, an older app may fail to deserialize values written by a newer app.

Record in the manifest:

~~~text
Java service version
Serialization codec / schema version
Redis key prefix and hash tag contract
Redis module/index version
Migration status and compatibility range
~~~

Test restores should run **Java smoke tests on the exact app version planned for post-DR operation**, reading representative keys and checking TTLs, data types, Stream consumers, and ACL permissions.

### 14.7. Locks, Rate Limits, and Consumer Groups After Restore

A Redis lock or rate-limit counter from an old snapshot may no longer match current reality; TTLs may have expired or tokens may have been spent. Never restore old locks to "resume" critical sections without fencing tokens or lease logic.

A consumer group PEL after restore may also hold messages already processed by external workers after the backup point. Rely on **idempotency markers in the right source, consumer retry policies, and reconciliation** rather than assuming `XREADGROUP` will never redeliver.

### 14.8. Without Direct Filesystem Access on Redis

One way to pull an RDB snapshot from an admin host in supported Redis Open Source is **`redis-cli --rdb`**:

~~~bash
# Example for lab/admin endpoint; verify ACL/TLS/address first.
redis-cli -h redis.example.internal -p 6379 \
  --rdb /secure/backups/redis-point-in-time.rdb
~~~

This triggers a snapshot via the replication sync protocol and writes the file **on the machine running `redis-cli`**, rather than copying `dump.rdb` from Redis's data dir. It can add load to the primary, requires proper permissions, and does not replace a managed provider's backup policy.

If Redis requires TLS/ACL, supply matching flags/credentials without exposing secrets in shell history. Once received, still run checksums, encryption, offsite storage, and restore tests. Never treat `--rdb` as an atomic multi-shard snapshot of a Redis Cluster.

## 15. Checklists, Self-Check, and References

### 15.1. Pre-Deployment Backup and Recovery Checklist

| Question | Condition to verify |
| --- | --- |
| Are RPO/RTO defined per data class? | SLAs and source of truth / data criticality |
| Exact Redis and module versions known? | `INFO server`, image digest, `MODULE LIST` if applicable |
| Which `dir`/`dbfilename` does RDB use? | `CONFIG GET dir`/`dbfilename` or provider backup API |
| Did `BGSAVE` finish? | `rdb_bgsave_in_progress=0`, `rdb_last_bgsave_status=ok` |
| Exact snapshot data timestamp known? | `LASTSAVE`/`rdb_last_save_time` and pipeline metadata |
| Single-file AOF or MP-AOF? | Redis version, `appenddirname`/`appendfilename`, manifest |
| Does AOF backup hold all BASE/INCR/manifest? | File inventory matches manifest, checksums |
| Avoided copying MP-AOF mid-rewrite? | Auto-rewrite policy, `INFO persistence`, controller locks |
| Re-enabled rewrite after backup? | Config restore/`finally` and alerts |
| Using `BACKUP` 8.10+? | `BACKUP STATUS/LIST/SEAL/CLEANUP`; valid version |
| Correct `backupdirname` for Redis 8.10? | Startup-only dir, disk headroom, empty directory |
| Valid `preload-file` for 8.10 restore? | Manifest/BASE/INCR at path on supported version |
| `redis.conf` and runtime overrides captured? | Config inventory, deployment source of truth |
| ACLs backed up properly? | `aclfile` and `ACL SAVE` where applicable, managed policy |
| TLS/secrets/KMS usable in DR? | CA/cert refs, keystores, IAM/ACL, key recovery |
| Modules and Java codecs recoverable? | Version/schema compatibility tests |
| All Redis Cluster shards covered? | Backup set completeness, slot ranges, topology |
| Any backup taken from lagging replica? | Role, replication offset, lag, and recovery point |
| Backups encrypted and offsite? | Object storage, TLS upload, RBAC/KMS, checksums |
| Sufficient retention/immutability? | Lifecycle, accidental delete/ransomware, legal rules |
| Restore tested with realistic dataset? | Startup, key/TTL/Stream reads, app smoke tests |
| Actual RPO/RTO measured? | Restore report and timestamps |
| Monitoring backup age past threshold? | Last verified backup, age, checksum/restore failures |
| Prevented double processing post-restore? | Idempotency, outbox, consumer recovery |
| Tested upgrade/rollback with backup? | Version compatibility and go/no-go runbook |

### 15.2. Common Misconceptions

| Misconception | Correct understanding |
| --- | --- |
| "Having a replica means having a backup." | Replicas also receive accidental deletes; independent copies are needed. |
| "BGSAVE returning OK means new RDB is ready." | `BGSAVE` runs asynchronously; check status and file. |
| "Copying RDB to the same disk suffices for DR." | Volume/zone loss destroys both Redis and copy. |
| "Unchanged LASTSAVE means backup failed." | `LASTSAVE` has 1-second resolution; combine `INFO` and artifact checks. |
| "Redis 7 AOF is a single file." | Redis 7+ typically uses MP-AOF with BASE/INCR/manifest. |
| "Only .base.rdb is needed to restore AOF." | Usually requires all INCR files referenced by the manifest. |
| "Copying AOF mid-rewrite is always safe." | Produces inconsistent sets; coordinate rewrites. |
| "appendfsync everysec means offsite backup every second." | Local fsync and offsite backup cadence are different concepts. |
| "BGREWRITEAOF creates a historical backup version." | Rewrite compacts logs and can discard older operation history. |
| "With RDB and AOF both on, dump.rdb always loads." | Redis prioritizes AOF on startup when `appendonly yes`. |
| "BACKUP START works since Redis 7." | The `BACKUP` family was introduced in Redis Open Source 8.10. |
| "BACKUP SEAL auto-uploads offsite." | You must still copy, encrypt, verify, and archive files. |
| "Redis 8.10 BACKUP snapshots the whole Cluster atomically." | `BACKUP` operates per node; cross-shard coordination is needed. |
| "CONFIG REWRITE saves external aclfile too." | Call `ACL SAVE` per policy when using an `aclfile`. |
| "Only data matters, not configuration." | Missing ACL/TLS/modules/dirs can block startup or access. |
| "Copying old nodes.conf to every node rebuilds Cluster." | Creates duplicate IDs / wrong slot metadata; needs a topology restore plan. |
| "Passing checksum guarantees restore works." | Still must test Redis loading, app, TTLs, and modules. |
| "Restoring Redis to the past syncs SQL too." | Use reconciliation, event replay, or a transactional source of truth. |
| "One BGSAVE on a Cluster seed backs up the Cluster." | It snapshots only the node receiving the command. |
| "Matching DBSIZE means all data is right." | Must check values, TTLs, Streams/PEL, and business records. |

### 15.3. Self-Check Questions

1. How do RPO and RTO differ? Does an hourly backup always meet a 5-minute RPO?
2. Why does replication not replace backups for a `FLUSHDB` incident?
3. How do `BGSAVE` and `SAVE` differ in their impact on Redis serving traffic?
4. What does Redis do so a completed `dump.rdb` can be copied while the server runs?
5. Which three `INFO persistence` fields are critical to confirm `BGSAVE` succeeded?
6. Why is checking `LASTSAVE` alone insufficient in every case?
7. Since Redis 7.0, what components organize AOF?
8. What is the role of the MP-AOF manifest?
9. What is the risk of copying an AOF file while `BGREWRITEAOF` is running?
10. After disabling auto AOF rewrites for a backup, what must you do?
11. Which Redis Open Source version introduced `BACKUP START/SEAL/CLEANUP`?
12. Does `BACKUP LIST` return paths on the Redis server or the `redis-cli` machine?
13. Does `BACKUP SEAL` automatically upload files to object storage?
14. What is `preload-file` used for in Redis 8.10?
15. Why is `CONFIG REWRITE` insufficient to back up ACLs when using an external `aclfile`?
16. Can Redis Cluster's `nodes.conf` be copied verbatim onto every fresh node?
17. What can happen when restoring RDB while an old AOF sits in the data dir?
18. Does a key's TTL reset to its initial duration when restored two days later?
19. Why can restoring a Stream cause consumers to reprocess events?
20. With three Redis Cluster primaries, does `BGSAVE` on one primary capture all keys?
21. Is an encrypted backup whose KMS key was lost useful in DR?
22. Why must Java serializers/schemas be tested alongside Redis restores?
23. When Redis reports `MISCONF` after a snapshot error, how should you address the root cause?
24. Why does rolling back a binary not guarantee a safe dataset rollback?
25. Which signals prove a backup is usable beyond "upload succeeded"?

### 15.4. Short Answer Hints

1. **RPO:** acceptable data loss; **RTO:** recovery duration. Hourly backups generally cannot guarantee a 5-minute RPO.
2. Accidental deletes replicate; independent backups preserve pre-error state.
3. Synchronous `SAVE` blocks the server; `BGSAVE` forks a background child.
4. Redis writes a temp file and atomically renames it to the stable RDB name.
5. **`rdb_bgsave_in_progress`, `rdb_last_bgsave_status`, `rdb_last_save_time`**.
6. `LASTSAVE` has 1-second resolution and tracks only the last successful save.
7. **BASE, INCR (potentially multiple), manifest**.
8. Identifies the exact file set and order required to rebuild the dataset.
9. Can mix file generations, leaving the manifest missing referenced data.
10. Restore the prior **`auto-aof-rewrite-percentage`**, verify status, and monitor.
11. **Redis Open Source 8.10.0**.
12. Paths **on the Redis server**.
13. No; the data plane must copy/upload and verify.
14. Loads a specified RDB or MP-AOF set on server startup.
15. Redis manages ACL files separately; call `ACL SAVE` when applicable.
16. No; node identities and slot ownership must align with topology.
17. With `appendonly yes`, Redis may load the AOF instead of the intended RDB.
18. No; expiration tracks absolute time, so keys may already be expired.
19. Redis PEL/XACK state reverts to snapshot time while external workers may already have processed items.
20. No; it backs up only the shard held by that node.
21. Without decryption, restore is impossible; ensure KMS key recovery paths.
22. A valid Redis file can hold bytes Java can no longer deserialize.
23. Check disk/permissions/fork/CoW/logs and fix real persistence first.
24. Persistence formats may lack backward compatibility and newer writes may be lost.
25. Checksums, complete files, offsite/secret access, startup, key/value/TTL checks, and measured RPO/RTO.

### 15.5. Design Exercise: Protecting Checkout Redis Data

A system has:

~~~text
Java + Lettuce, PostgreSQL, and Redis Cluster
Redis Cluster: 3 primaries + 3 replicas, AOF everysec
Redis Streams used for order confirmation events
PostgreSQL is the primary transactional source
Desired Redis RPO: 5 minutes
Target RTO: 30 minutes
Some cache keys are rebuildable; some request markers require reconciliation
Redis version: 7.4, planned upgrade to 8.10+
~~~

Design:

1. A schedule for `BGSAVE`/RDB, MP-AOF backups, or `BACKUP` 8.10 once upgraded, with rationale.
2. Coordination across all shards, handling replica lag and resharding states.
3. Backups for configs, ACLs, TLS, Sentinel/Cluster metadata, and module/Java schemas.
4. Encryption/KMS, offsite, retention, immutability, and deletion permissions policies.
5. Steps to select a recovery point prior to an accidental delete.
6. Runbook to download, verify, restore into isolated Redis, and validate TTLs/Streams/PEL.
7. How to resync Redis markers with SQL/outbox post-restore.
8. Testing upgrade/rollback when the target version's persistence format differs.
9. Dashboards/alerts for backup age, AOF rewrite, disk, checksums, and restore duration.
10. Go/no-go criteria before reopening Java traffic post-DR.

**Acceptance criteria:** a complete backup exists across every shard, can be downloaded/decrypted/restored, RPO/RTO are measured, post-restore idempotency is verified, and no production data leaks into uncontrolled labs.

### 15.6. Official References

- [Redis persistence — RDB, AOF, MP-AOF, backup, and DR](https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/)
- [BGSAVE — background snapshots and SCHEDULE](https://redis.io/docs/latest/commands/bgsave/)
- [LASTSAVE — timestamp of last successful save](https://redis.io/docs/latest/commands/lastsave/)
- [INFO — persistence/replication/memory metrics](https://redis.io/docs/latest/commands/info/)
- [CONFIG REWRITE — persist runtime config to redis.conf](https://redis.io/docs/latest/commands/config-rewrite/)
- [ACL SAVE — save ACLs when using an external aclfile](https://redis.io/docs/latest/commands/acl-save/)
- [BACKUP START — Redis Open Source from 8.10](https://redis.io/docs/latest/commands/backup-start/)
- [BACKUP SEAL — freeze BASE, INCR, and manifest](https://redis.io/docs/latest/commands/backup-seal/)
- [BACKUP LIST — inspect all pinned files](https://redis.io/docs/latest/commands/backup-list/)
- [Redis Cluster — hash slots, node topology, and failover](https://redis.io/docs/latest/operate/oss_and_stack/management/scaling/)

**Conclusion:** Redis backup is the process of **creating consistent artifacts, storing them outside the failure domain, protecting them with checksums and encryption, and proving restorability**—not merely enabling `appendonly` or having replicas. **RDB** fits point-in-time snapshots; **Redis 7+ MP-AOF** requires complete BASE/INCR/manifest sets and rewrite control during copying; **Redis 8.10+ BACKUP** provides an online `START`/`SEAL` workflow per node. Recovery also requires **`redis.conf`, ACLs, TLS, modules, topology, deployment configs, and secrets** under proper permissions. Across Redis Cluster and Java/SQL apps, reconcile data across shards, verify Streams/idempotency, measure actual RPO/RTO, and drill before claiming a system is recoverable.
