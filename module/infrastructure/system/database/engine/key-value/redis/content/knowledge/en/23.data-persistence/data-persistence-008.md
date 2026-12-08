# Detecting Corrupted Files and Using Inspection Tools in Redis

## 1. Context: Redis Runs in RAM, Yet Durable Data Lives on Disk

Redis serves data structures such as Strings, Hashes, Sets, Sorted Sets, and Streams primarily from memory. To recover data after a process stops, Redis provides common **persistence** mechanisms:

- **RDB** (*Redis Database snapshot*): captures data state at a point in time and saves it as a snapshot file.
- **AOF** (*Append Only File*): records mutating operations in a log format to restore state on restart.
- **Combined RDB + AOF**: some deployments use both to balance recovery speed and data-loss targets.
- **Persistence disabled**: typically suits rebuildable caches, and should never be treated as durable storage.

Suppose a course-registration system uses Redis to store:

~~~text
app:course:redis101:remaining       -> String: 12
app:course:redis101:participants    -> Set of user IDs
app:stream:course-events            -> Redis Stream
app:cache:lesson:101                -> JSON String with TTL
~~~

After a power failure or drive error, Redis may **fail to start**, start with less data than expected, or raise persistence warnings. Causes include corrupted RDB/AOF files, truncated files, missing segments in multi-part AOF, access permission errors, or inconsistent backup/restore states.

During an incident, the deadliest mistake is **immediately editing or deleting original files just to make Redis start**. That destroys forensic evidence, sacrifices recoverable writes, and complicates business reconciliation.

This lesson belongs to the **Data Persistence** chapter of the `DATABASE_ENGINE_KEY_VALUE_REDIS` module, linking persistence to Redis structures, TTL, replication, Redis Cluster, Java clients, and system operations.

**After this lesson, you will be able to:**

1. Distinguish RDB files, legacy AOF, and multi-part AOF in modern Redis.
2. Spot signs of file corruption and separate them from permission, disk-space, config, or version errors.
3. Gather logs, metadata, `INFO persistence`, timestamps, and checksums **without worsening the incident**.
4. Run `redis-check-rdb` and `redis-check-aof` in appropriate inspection modes on **offline copies**.
5. Understand the risk of `redis-check-aof --fix`: repairing structure by discarding unrecoverable parts can **lose write commands**.
6. Handle truncated AOF tails, mid-file corruption, manifests missing segments, or invalid RDB checksums.
7. Plan recovery from backups, replicas, or authoritative sources aligned to RPO/RTO.
8. Design incident runbooks, restore testing, post-recovery verification, and recurrence prevention.

## 2. Defining "Corrupted File" Must Be Backed by Evidence

A persistence file is considered compromised when Redis or a checker tool **cannot validly read/decode it**, or recovered data fails recovery requirements. However, **not every Redis startup failure means a corrupted file**.

| Symptom | Possible Causes | Do Not Prematurely Conclude |
|---|---|---|
| Redis reports RDB checksum mismatch | Snapshot bytes do not match checksum | Cause unknown yet (disk, bad copy, tampering) |
| Redis reports unexpected EOF in AOF | AOF truncated, possibly at tail after crash | Do not assume all data is lost |
| Redis reports cannot open dump file | Permissions, path, mount, missing file | Does not prove file contents are corrupt |
| Redis cannot write new AOF | Disk full, read-only filesystem, permissions | Does not imply old AOF is corrupt |
| Redis starts with stale data | Old snapshot/AOF, different config, replica lag | May be unrelated to corruption |
| Redis 7+ reports missing AOF manifest/segment | Multi-part AOF missing files or wrong path | Not fixed by "editing one appendonly.aof" |
| `redis-check-rdb` errors opening file | Incompatible tool version, wrong file, or bad bytes | Cross-check headers/version/logs |
| Keys missing after restart | TTL expired, eviction, wrong DB, failover loss | Cannot automatically assert RDB/AOF corruption |
| `BGSAVE` fails | Fork/memory/disk/permissions/IO | Not proof the existing loaded RDB is corrupt |
| Replica differs from primary | Replication lag/failover/different config | Cannot explain via checksums alone |

**Diagnostic principle:** capture **exact error messages**, filenames, timestamps, versions, config, and filesystem state first. Only then pick inspection tools.

### 2.1. RDB and AOF Have Different Failure Characteristics

RDB is a point-in-time snapshot: if the sole snapshot is corrupted, you may need another snapshot/backup or a sufficiently recent external source.

AOF is a sequence of changes: a truncated tail from a crash may be handled per AOF load policies and checker tools, yet **mid-file gaps, missing segments, or severe byte corruption** can break many subsequent commands. There is zero guarantee `--fix` recovers all writes.

### 2.2. Recovery Assurance Differs from Write Acknowledgement

A successful `SET`, `EXEC`, or `EVAL` confirms Redis processed the operation at that moment; it **does not automatically** indicate the write fsynced to disk or applied to every replica.

- RDB depends on snapshot schedules.
- AOF depends on `appendfsync` and buffering/fdatasync mechanics.
- Replication is typically async; primary failover carries a write-loss window.
- Backups have capture times and retention, potentially older than recent traffic.

Hence before "fixing" files, establish **RPO** (*Recovery Point Objective*: acceptable time window of data loss) and **RTO** (*Recovery Time Objective*: acceptable recovery time). A file readable after repair might still violate RPO or business invariants.

## 3. Identifying Persistence File Types

### 3.1. RDB Snapshot

Typical configuration:

~~~text
dir /var/lib/redis
dbfilename dump.rdb
save 900 1
rdbchecksum yes
~~~

These lines are **example configs**; never edit production Redis without a plan. `dir` sets the storage directory, `dbfilename` names the snapshot file, and `rdbchecksum` enables checksum validation when turned on.

RDB carries versioned headers/metadata, data contents, and optional checksums. `redis-check-rdb` can parse the format to flag many errors, yet **it is not a magic repair tool for corrupted RDBs**.

### 3.2. Legacy AOF: Single Append-Only File

In older AOF layouts, you typically find:

~~~text
/var/lib/redis/appendonly.aof
~~~

AOF encodes mutating commands in a protocol-compatible format. When a crash hits mid-record, an **incomplete tail** can remain. Depending on config and version, Redis may truncate/ignore the tail during load or refuse startup.

Never open and edit AOF in a text editor to "delete the last line", because the format embeds **byte lengths for arguments**, not plain line-per-command text.

### 3.3. Multi-Part AOF (Redis 7+ and Supporting Distributions)

In Redis 7 and later, AOF can span multiple files inside a directory set by `appenddirname`. Common structure:

~~~text
/var/lib/redis/
└── appendonlydir/
    ├── appendonly.aof.manifest
    ├── appendonly.aof.1.base.rdb
    ├── appendonly.aof.1.incr.aof
    └── ... Redis-managed segments
~~~

Exact names depend on config, version, and rewrite history. **Do not assume live files always match the exact example names.**

- **Manifest** lists AOF files belonging to the current dataset along with roles and order.
- **Base file** may be an RDB preamble or AOF format depending on rewrite/config.
- **Incremental file** records mutations since the base checkpoint, potentially across multiple segments.
- AOF rewrite can create fresh files, swap the manifest, and prune old files upon completion.

With multi-part AOF, **never copy one isolated segment and treat it as a full backup**, never rename/delete files by sequence number, and never run `redis-check-aof --fix` on originals without checking how that version's tool handles manifests/segments.

### 3.4. When Both RDB and AOF Are Enabled

If Redis is configured to use AOF, on startup Redis typically prioritizes loading recovery data from AOF per version rules, rather than defaulting to `dump.rdb` merely because it exists.

Crucially: **a healthy `dump.rdb` does not guarantee the server starts if AOF is enabled and corrupt**. Conversely, an AOF file sitting in the directory might not be the source currently configured on the server.

Never "band-aid" by disabling AOF (`appendonly no`) to boot old data without quantifying **how many writes are lost** and checking invariant impacts.

## 4. Gathering Evidence Before Modifying Any File

### 4.1. Baseline Details to Record

An incident ticket should capture:

| Field | Example / Collection Method | Purpose |
|---|---|---|
| Incident ID | `redis-persist-incident-2026-001` | Link logs, decisions, copies |
| Redis version/build | `INFO server` or verified binary/version | Use compatible tooling |
| Mode/topology | Standalone/primary/replica/Cluster | Pick restore source, avoid touching wrong node |
| Config paths | `dir`, `dbfilename`, `appendfilename`, `appenddirname` | Locate exact live files |
| Persistence mode | RDB, AOF, or both | Choose inspection method |
| First error log | Message, timestamp, file/offset if shown | Pinpoint corruption location |
| File metadata | Size, modified time, owner, mount | Separate truncation vs. permissions |
| Filesystem health | Free space, read-only, I/O errors | Avoid fixing files atop failing hardware |
| Latest backup | Timestamp, integrity, restore tests | Safe recovery option |
| Replica state | Lag, whether data is intact | Potential alternative source |
| RPO/RTO | Ops/business targets | Decide backup restore vs. repair |
| Investigation copy | Location, SHA-256, access rights | Preserve evidence |

Never paste secrets, private user data, or credentialed URLs into public tickets or chats.

### 4.2. If Redis Is Still Running

With authorized credentials and ensuring reads won't overload the server, gather:

~~~redis
INFO server
INFO persistence
INFO replication
INFO memory
CONFIG GET dir
CONFIG GET dbfilename
CONFIG GET appendonly
CONFIG GET appendfilename
CONFIG GET appenddirname
CONFIG GET appendfsync
CONFIG GET aof-load-truncated
CONFIG GET rdbchecksum
LASTSAVE
~~~

Interpretation notes:

- `INFO persistence` reports fields like `rdb_last_bgsave_status`, `rdb_last_save_time`, `aof_enabled`, `aof_last_write_status`, `aof_last_bgrewrite_status`, or version equivalents.
- `INFO replication` shows primary/replica roles and link health—**not file integrity**.
- `LASTSAVE` shows when Redis last completed a snapshot—**not that independent backups are readable**.
- `CONFIG GET` may be restricted by ACLs; `NOPERM` does not mean Redis is broken.
- Options like `appenddirname` or newer persistence fields may be absent on older Redis; do not mistake absence for corruption.
- `INFO persistence` showing `ok` once does not guarantee every byte on disk stays readable forever; verify backups separately.

**Never run `CONFIG SET`, `BGSAVE`, or `BGREWRITEAOF` speculatively to probe** when disks are full, I/O is failing, or evidence must be frozen. Those commands generate I/O and alter files on disk.

### 4.3. If Redis Fails to Start

When the instance is down, `INFO` cannot be queried directly from it. Collect via:

- Redis logs from the failed startup.
- Managed process config files/CLI arguments.
- Volume/container metadata and mount paths.
- Binary/version info from deployment manifests.
- Backup/monitoring records prior to the incident.
- Peer replica/primary **if authorized**, never confusing them with the failing node.

Never start a second Redis instance against **the exact same data directory still used by another process**. Concurrent processes can overwrite, rewrite, or corrupt file state during investigation.

### 4.4. Investigation Workflow

~~~mermaid
flowchart TD
    A["Detect startup/persistence error"] --> B["Block operations that could alter original files"]
    B --> C["Preserve logs, config, metadata, and impact scope"]
    C --> D["Identify node, RDB/AOF, file set"]
    D --> E["Copy entire dataset/manifest/segments"]
    E --> F["Verify checksums and copies"]
    F --> G["Run checker tools on offline copy"]
    G --> H{"Good backup/replica meets RPO?"}
    H -- "Yes" --> I["Restore to isolated environment and validate"]
    H -- "No" --> J["Consider conditional AOF copy repair and reconciliation"]
    I --> K["Run data/application acceptance criteria"]
    J --> K
    K --> L["Decide cutover per runbook"]
~~~

The goal is **never modifying original files before knowing the root cause** while preserving rollback options. If a disk shows hardware I/O errors, perform block imaging/copying with appropriate infrastructure tools, minimizing reads on failing media.

## 5. Procedure for Creating Offline Inspection Copies

### 5.1. Invariant Principles

**Step 1 — Identify sources:** actual RDB/AOF paths, including the manifest and all related segments for multi-part AOF.

**Step 2 — Stop writers on the copy source:** shut down the Redis process after assessing impact, or take a consistent storage snapshot using infrastructure tools. Never copy individual multi-part AOF files piecemeal while Redis rewrites and treat the result as an atomic snapshot.

**Step 3 — Copy to a dedicated investigation directory:** name by incident ID and capture timestamp. Preserve directory structure, filenames/manifests, and metadata.

**Step 4 — Record checksums:** SHA-256 of the copy and, if possible, the source right at snapshot time. Hashes detect later alterations to the copy; **a fresh checksum does not prove Redis can load the file**.

**Step 5 — Split into 2 working copies:** one read-only **evidence copy**, and one **repair test copy** for controlled checking/repair experiments.

**Step 6 — Keep working copies out of live data paths:** store them in separate lab directories/hosts; never let production Redis mount and rewrite them.

### 5.2. Examples Recording Hashes on Linux and Windows

Linux example once files are copied and accessible:

~~~bash
sha256sum /safe/redis-incident/evidence/dump.rdb
sha256sum /safe/redis-incident/evidence/appendonlydir/appendonly.aof.manifest
~~~

PowerShell example on Windows:

~~~powershell
Get-FileHash -Algorithm SHA256 -LiteralPath "D:\redis-incident\evidence\dump.rdb"
~~~

Run only after verifying real paths. **Never infer production paths from examples**; never run `rm`, `mv`, or rename original files for a "quick test".

Per-file hashes in multi-part AOF track which files were inspected, yet you must preserve **the entire file set and manifest**. Files taken at two staggered times may mismatch even when each individual file has a clean hash.

### 5.3. Storage Snapshot Does Not Guarantee Application Sync

A filesystem snapshot provides a point-in-time disk image, yet Redis/app consistency still depends on flushed buffers, persistence settings, and how volumes were captured. If a dataset spans multiple volumes, take a consistent snapshot across **all related volumes**.

Never assume a VM snapshot of a busy Redis writing across multiple files is restorable without executing a **restore test**.

## 6. redis-check-rdb: Inspecting RDB Snapshots

### 6.1. Purpose and Usage Conditions

`redis-check-rdb` checks structural integrity/readability of RDB files in Redis distributions supplying the utility. It detects format errors, truncated data, and checksum mismatches when RDB includes checksums.

Use the tool from **the same Redis version or one verified compatible with the file**. Running an overly old checker on a newer RDB format can reject the file even when uncorrupted.

Standard invocation:

~~~bash
redis-check-rdb /safe/redis-incident/evidence/dump.rdb
~~~

This is an **inspection** tool, not a utility guaranteeing repairs for corrupted RDBs. Depending on packaging, `redis-check-rdb` may be a standalone binary or bundled with Redis tools; exact names/paths depend on the package.

### 6.2. Interpreting Results

A clean check result indicates the checker parsed the RDB structure to the end without finding errors within its checks. That **does not guarantee**:

- The snapshot is fresh enough for RPO.
- All business invariants hold.
- Redis applications won't hit schema/data-type issues.
- The live disk/volume is healthy after checking the copy.
- RDB restores cleanly if modules/extensions are absent on the target server.
- Every byte represents "valid business data" rather than bugs persisted prior to snapshot.

If the checker reports errors, capture **full error output and offsets** (if shown)—never hand-edit bytes in an editor. Compare against Redis logs and other backups to separate real file corruption from tool/version mismatches.

### 6.3. How to Recover When RDB Is Corrupt

Standard priority order:

1. Locate a **valid RDB backup/snapshot** and test restoring it in an isolated environment.
2. If an eligible **replica or other source** has fresh data, evaluate taking a safe snapshot from it.
3. If Redis is still running and RAM state is accurate, consider creating a fresh snapshot per approved runbooks after preserving evidence and fixing storage errors.
4. If no good source exists, perform specialized recovery forensics and assess data loss; **do not assume `redis-check-rdb` has a `--fix` option like `redis-check-aof`**.

Never overwrite `dump.rdb` on a failing drive without understanding why the previous write corrupted. Fix or replace hardware/filesystems/permissions before serving restored data.

### 6.4. RDB Checksum and Limits

RDB can include checksums (e.g., via `rdbchecksum yes`) to catch unexpected byte changes. Checksums verify **file-level** integrity, not cryptographic authenticity or tamper resistance.

If checksums are disabled or an older format lacks them, the checker still validates structure yet lacks equal bit-error detection. Never disable production checksums just to bypass a snapshot read failure.

## 7. Inspecting AOF with redis-check-aof

### 7.1. Not a Plain Text Log File

AOF stores write operations in a format Redis can reload; in command sections it uses RESP-like encoding. Readable illustration of one command:

~~~text
*3
$3
SET
$8
demo:key
$5
hello
~~~

Real files use CRLF and byte-length prefixes; never open AOF in a text editor and delete "a line" casually, as that breaks framing. Furthermore, modern Redis AOF bases may use **RDB preambles** and span multiple segments.

### 7.2. Checking Single-File AOF on a Copy

~~~bash
redis-check-aof /safe/redis-incident/evidence/appendonly.aof
~~~

This syntax is standard for legacy single-file AOF. Before running, ensure:

1. The file is an **offline copy** isolated from live Redis writes.
2. The checker binary matches the version/format.
3. Read permissions exist without altering original file permissions.
4. Stdout, stderr, exit code, and file path are saved in the incident report.
5. Never equate "checker found no syntax errors" with "all business data recovered".

For **multi-part AOF**, verify how that version's checker handles manifests and component files. Checking one random incremental segment and concluding the whole dataset is valid is wrong.

### 7.3. Finding Exact Syntax by Version

Inspect usage in an authorized/lab environment:

~~~bash
redis-check-aof --help
redis-check-rdb --help
~~~

If the binary lacks help flags like above, consult documentation for that exact build. Syntax, fix flags, RDB preambles, and multi-part AOF handling vary across versions; never copy an outdated command example straight into production.

### 7.4. Truncated Tail vs. Mid-File Corruption

- **Incomplete AOF tail:** Redis crashed while appending a command. Supported mechanisms can drop the incomplete tail, still losing trailing writes.
- **Mid-file corruption:** byte/format errors appear ahead of many valid writes. Truncating at the error offset can discard **massive amounts of subsequent changes**.
- **Missing segment/manifest:** multi-part AOF cannot be read standalone even if surviving segments parse cleanly.

Distinguish all three cases before intervening, because data-loss exposure differs drastically.

## 8. redis-check-aof --fix: An Operation That Can Lose Writes

### 8.1. --fix Does Not Magically Recover Lost Data

In supported versions, `redis-check-aof --fix` can alter a file to produce a loadable AOF—for instance, truncating a malformed tail. It **does not** reconstruct missing commands.

Risks:

- Discards writes past the error offset.
- Leaves Redis state out of sync with databases, brokers, or replicas.
- Destroys forensic evidence if run on the original file.
- Breaks manifest/segment relationships if misused on multi-part AOF.

**Always retain a read-only evidence copy. Only test repairs on a separate working copy** after RPO review, operational approval, and confirming no better backup/replica exists.

### 8.2. Sample Workflow on Legacy AOF

Commands below illustrate steps on a verified copy path; verify exact syntax against your binary/version:

~~~bash
redis-check-aof /safe/redis-incident/working/appendonly.aof
redis-check-aof --fix /safe/redis-incident/working/appendonly.aof
redis-check-aof /safe/redis-incident/working/appendonly.aof
~~~

Never pipe `yes | redis-check-aof --fix` to auto-confirm data loss. The tool may prompt for confirmation; before answering, know which file changes and what content will be dropped.

Controlled sequence:

1. Collect logs/checksums and freeze evidence.
2. Create a working copy and record initial hash.
3. Run check before fixing; note error offset.
4. Estimate data that will be lost or unrecovered.
5. Approve fix; run strictly on working copy.
6. Re-run checker.
7. Start an **isolated test** Redis with the working copy.
8. Verify keys, key types, TTLs, Streams, and external data.
9. Cut over only when restore tests and RPO/RTO pass.

### 8.3. When File Parses Cleanly After Fix Yet Business State Is Wrong

~~~text
10:00 - SET order:42:status pending
10:01 - DECR product:9:stock
10:02 - SET order:42:status paid
10:03 - XADD stream:order-events ...
10:04 - Host crashes mid-append
~~~

If the tool truncates AOF to an offset before critical writes, Redis boots cleanly yet lacks the order status or event. Even with parser PASS, recovered data **violates** inventory and payment invariants.

Reconcile `orderId`/`transactionId` against authoritative sources. If Redis is a rebuildable cache, prefer rebuilding; if Redis holds unique events/jobs, treat this as severe data loss.

### 8.4. aof-load-truncated

`aof-load-truncated` governs how Redis handles **truncated AOFs** during load in supported cases. Depending on version/config, Redis may accept valid leading AOF and drop the incomplete tail instead of failing startup.

That does not mean "data intact": trailing writes can vanish. Furthermore, never treat mid-file corruption or missing manifest segments as ordinary tail truncation.

Never toggle this option to force production startup before saving copies and scoping data consequences. Even when Redis auto-handles a truncated tail, keep logs and reconcile.

## 9. Multi-Part AOF and Manifests in Redis 7+

### 9.1. Identifying the File Set

~~~text
appendonlydir/
  appendonly.aof.manifest
  appendonly.aof.5.base.rdb
  appendonly.aof.5.incr.aof
  appendonly.aof.6.incr.aof
~~~

Names are examples. The manifest specifies which base/incremental files belong to the dataset and their order. Never pick the "highest-numbered file" and discard the rest.

### 9.2. Common Errors

| Symptom | Possible Cause | First Step |
|---|---|---|
| Manifest references missing file | Incomplete copy/backup or bad cleanup | Locate **the entire consistent set** |
| `.base.rdb` file corrupt | RDB or storage error | Inspect base with matching utility |
| `incr.aof` errors at tail | Crash mid-append | Scope potentially lost data |
| Disk has files absent from manifest | Rewrite, temporary/old files | Do not manually add files to manifest |
| Manifest unreadable | Truncated metadata or copied mid-rewrite | Preserve evidence, locate backup |
| Files and manifest have staggered timestamps | Inconsistent snapshot | Re-capture with writer quiescence |

### 9.3. Do Not Hand-Edit the Manifest

Editing the manifest in an editor to remove a missing segment makes Redis replay an incomplete history. Adding extra files omitted from the manifest is also unsafe; write ordering can break.

Do not delete files suffixed `old`, `tmp`, or having lower generation numbers assuming they are unused. During AOF rewrites, Redis may need both old and new files across the transition cycle.

### 9.4. When Inspecting Multi-Part AOF

Document clearly:

- Redis and checker versions.
- `appenddirname`, `appendfilename`, and manifest path.
- The set of segments/base from the same snapshot.
- Inspection results per file/set per utility capabilities.
- Verification that an isolated Redis loaded the full set via manifest.
- Missing/unverified segments and RPO consequences.

Never treat checking one segment as proof the **entire** multi-part AOF is healthy.

## 10. Backup, Replica, or Copy Repair: Choosing Recovery Paths

| Scenario | Priority | Critical Checks |
|---|---|---|
| Fresh restore-tested backup exists | Restore backup into test instance | RPO, integrity, business invariants |
| Replica holds data near failure time | Evaluate replica as recovery source | Replication lag, consistency |
| Redis is purely rebuildable cache | Controlled rebuild | Confirm zero unique data resides there |
| Legacy AOF errors at file tail | Repair **working copy** if approved | Write loss scope and restore test |
| AOF errors mid-file | Search backups/replicas first | Truncation can drop massive writes |
| Multi-part AOF missing segment | Restore full set matching manifest | Never mix files from two timestamps |
| Sole RDB is corrupt | Backups/external sources; specialized forensics | `redis-check-rdb` does not auto-fix |
| No good source and critical data | Escalate data-loss/recovery decision | Preserve evidence, never overwrite |

### 10.1. Replicas Do Not Replace Backups

A replica may hold fresher updates than an RDB backup, yet can also:

- Lack newest writes due to async replication.
- Replicate logic bugs or accidental deletes from primary.
- Share the same disk/network failure domain.
- Lack point-in-time history prior to a bad deployment.

Hence maintain isolated, versioned backups tested periodically; never impulsively promote replicas or run `REPLICAOF NO ONE` in production to test without a runbook.

### 10.2. Rebuildable Caches Still Need Scope Checks

Before discarding broken persistence on a "Redis cache", verify Redis does not also store **sessions, counters, Streams, locks, requestIds, or data unpersisted elsewhere**. Confirm authoritative sources are intact, the system tolerates cold starts, and cache warming/rate limits are ready.

Never run `FLUSHDB` or `FLUSHALL` merely because the service name includes "cache".

## 11. Restore Testing on an Isolated Redis

### 11.1. Why Check OK Is Not the Finish Line

Checkers validate file syntax within their scope. Restore testing proves Redis can **load** the dataset and applications can **read/interpret** critical keys.

Build a test environment with compatible Redis version/modules, sufficient RAM/disk, isolated ports and volumes, proper ACL/TLS, disconnected from live clusters and suppressing external side effects (emails/payments) during smoke tests.

### 11.2. Acceptance Flow

~~~mermaid
flowchart TD
    A["Select checked backup/AOF copy"] --> B["Start isolated Redis"]
    B --> C{"Load succeeded?"}
    C -- "No" --> D["Keep logs, pick alternative path"]
    C -- "Yes" --> E["Smoke test INFO persistence and keys"]
    E --> F["Verify TTLs, Hash/Set/Streams"]
    F --> G["Reconcile invariants with source of truth"]
    G --> H{"Meets RPO, RTO, and business correctness?"}
    H -- "No" --> D
    H -- "Yes" --> I["Approve cutover per runbook"]
~~~

### 11.3. Sample Data Verification Commands

Run strictly on an **isolated test instance** holding matching keys:

~~~redis
PING
INFO server
INFO persistence
DBSIZE
TYPE app:course:redis101:remaining
GET app:course:redis101:remaining
SCARD app:course:redis101:participants
XLEN app:stream:course-events
TTL app:cache:lesson:101
~~~

`DBSIZE` does not prove key values are accurate. In Redis Cluster, verify every shard/slot rather than extrapolating from a single node.

### 11.4. Example Invariant

~~~text
capacity = 100
remaining >= 0
SCARD(participants) <= capacity
remaining + SCARD(participants) == capacity
~~~

Beyond checking keys/values, verify transaction IDs, Stream events, consumer groups, TTLs, expiration times, and database commits.

An AOF passing syntax checks after `--fix` can still yield `remaining=-1` or missing business entries.

## 12. RPO/RTO and Data at Risk

### 12.1. Timeline

~~~text
10:00:00  RDB backup completes
10:04:00  AOF continues receiving writes
10:05:20  Crash
10:06:00  Startup fails due to AOF
10:12:00  Working copy ready after inspection
~~~

Restoring the 10:00 RDB risks losing writes after 10:00. Restoring a repaired AOF puts the recovery point at whichever writes actually remain **replayable**, not necessarily crash time.

Record in the incident report:

- Backup checkpoint and latest confirmed state.
- Request/transaction IDs potentially lost.
- States committed in external databases or services.
- Reconciliation steps to rebuild or resolve inconsistencies.
- Actual post-recovery RPO and RTO.

### 12.2. File Integrity Differs from Business Correctness

| Verification Layer | How Checked | Valid Conclusion |
|---|---|---|
| Bytes match baseline | SHA-256 | Copy matches original at hash capture time |
| RDB/AOF structurally valid | Version-matching checker | No syntax errors found within checker scope |
| Redis loads dataset | Restore test | Dataset readable in test Redis |
| Key types, TTLs, Streams | Smoke test | Subset of properties intact |
| Business invariants | Compare against DB/event logs | Data satisfies application rules |
| RPO/RTO | Incident metrics | Recovery meets defined SLOs |

Checksums do not prove application-written data is right: a valid AOF can faithfully preserve business bugs introduced before the crash.

### 12.3. Waiting on Replicas/AOF Does Not Eliminate All Risk

Redis offers commands to wait for replica acknowledgements and AOF status tracking in certain versions, yet no single command replaces backups, authoritative transactions, and reconciliation across all crash/failover modes. Never promise "zero data loss" from one successful command call.

## 13. Runbook for Rescuing Corrupted Persistence Files

### 13.1. Phase A — Scope Impact, Preserve Evidence

When Redis reports RDB/AOF load errors or persistence write failures:

1. Identify affected **instance, node, shard, role**, and applications.
2. Gather startup logs, Redis version, failure timestamp, and traffic state.
3. Check for disk full, read-only filesystem, I/O errors, or permissions.
4. Per runbook, prevent writers from mutating files under investigation; never boot a second Redis sharing the volume.
5. Take a consistent snapshot/copy of **all related files**; record checksums.
6. Note RPO/RTO and critical data before deciding on repairs.
7. Never restart in tight loops, rewrite AOF, or run fix tools on originals while root cause is unknown.

A `MISCONF` or background save failure can stem from disk/permissions, **not necessarily a corrupted RDB**. Never delete snapshots just because Redis rejects writes.

### 13.2. Phase B — Classify Root Cause

~~~mermaid
flowchart TD
    A["Persistence/startup failure"] --> B{"File open/write, disk, or ACL error?"}
    B -- "Yes" --> C["Inspect filesystem, preserve evidence"]
    B -- "No" --> D{"RDB read error?"}
    D -- "Yes" --> E["redis-check-rdb on copy"]
    D -- "No" --> F{"AOF/manifest error?"}
    F -- "Yes" --> G["Version-matching checker on AOF copy set"]
    F -- "No" --> H["Cross-check logs, config, version, modules"]
    E --> I["Select backup/replica/repair test"]
    G --> I
    C --> I
    H --> I
    I --> J["Isolated restore test + reconciliation"]
~~~

If a disk has bad blocks/I/O errors, repeatedly reading files can worsen damage. Coordinate with storage teams to image/copy safely rather than running utilities directly on failing hardware.

### 13.3. Phase C — Choose Recovery Source

Prioritize verified backups meeting RPO. If a replica holds fresher valid data, assess replication lag and consistency before sourcing from it. Only consider repairing a **working copy** when no better source exists and the business accepts write-loss risk.

Document every decision: chosen file/copy, rationale, data-loss scope, check/restore results, and rollback plan.

### 13.4. Phase D — Acceptance and Cutover

Before returning restored Redis to service:

- Restored on an isolated instance with zero load errors.
- Critical keys, TTLs, Sets/ZSets/Hashes, Streams, and invariants pass.
- Persistence config, volumes, and permissions verified.
- Lost transactions/events scoped with reconciliation plan ready.
- Zero split-brain risk (two primaries accepting writes).
- Cutover approved, Java clients coordinated, post-cutover monitoring live.
- Actual RPO/RTO and solution limits recorded in incident report.

Never make "Redis PING OK" the sole acceptance criterion.

### 13.5. Phase E — Postmortem

Identify root cause: full disk, power loss, changed permissions, wrong container mount, missing backup segments, mid-rewrite copy, mismatched checker version, app bug, or missing restore drills.

Track concrete prevention action items instead of merely writing "fixed AOF".

## 14. Reading INFO persistence and Separating Infrastructure Faults

### 14.1. Commonly Used Fields

On a live Redis with read privileges:

~~~redis
INFO server
INFO persistence
INFO replication
INFO commandstats
CONFIG GET appendonly
CONFIG GET appenddirname
CONFIG GET dbfilename
~~~

In `INFO persistence`, version-dependent fields include:

| Field | Meaning | Do Not Infer |
|---|---|---|
| `loading` | Redis loading data | Does not imply load failed |
| `rdb_last_save_time` | Last RDB save timestamp | Does not prove backup is readable |
| `rdb_last_bgsave_status` | Latest BGSAVE outcome | Does not prove disk has no errors |
| `rdb_bgsave_in_progress` | Save currently running | Never copy mid-rewrite/snapshot arbitrarily |
| `aof_enabled` | AOF enabled | Does not mean AOF files are error-free |
| `aof_last_write_status` | Recorded AOF write status | Does not guarantee every write fsynced |
| `aof_rewrite_in_progress` | AOF rewrite active | Never delete temp/segment files |
| `aof_last_bgrewrite_status` | Latest rewrite outcome | Still check logs, disk, and manifest |
| `aof_pending_bio_fsync` | Queued background fsyncs (if exposed) | Not itself a corruption error |

Fields may be absent in older Redis or differ by distribution.

### 14.2. Grouping Errors from Logs

Illustrative examples, **not live server logs**:

~~~text
[example] RDB checksum mismatch
[example] Unexpected EOF loading AOF
[example] Cannot open append only file
[example] Background saving error
[example] No space left on device
[example] Permission denied
~~~

Save verbatim messages, pathnames, and offsets if shown. `Permission denied` involves filesystem rights solvable without touching file bytes. `No space left on device` blocks new AOF/RDB writes without proving prior written files are corrupt.

### 14.3. Storage Errors Often Mistaken for File Corruption

| Category | What to Verify | Avoid |
|---|---|---|
| Disk full | Free bytes, inodes, quotas | Deleting segments used by manifest |
| Read-only volume | Kernel/storage events | Repeatedly writing/fixing on failing volume |
| Permissions | UID/GID, filesystem ACLs | Broadly granting `chmod 777` |
| Container mount | Exact PersistentVolume/path | Booting Redis with empty dir and calling files lost |
| I/O errors | Drive, controller, filesystem health | Truncating original data to test |
| Version mismatch | Redis build, modules, RDB/AOF format | Using old checker to "fix" newer format |

In Redis Cluster, record **node identity and hash slots** of affected data; never mix files across different shards.

### 14.4. Replication Data and File Health Are Two Separate Axes

~~~text
File integrity:   valid / invalid / unknown
Replica lag:      low / high / unknown
Data role:        authoritative / cache / mixed
RPO:              acceptable / violated / unknown
~~~

A healthy replica does not prove the primary's file is valid. A valid RDB file does not prove replicas received every write. Observe both dimensions independently.

## 15. Prevention via Backups, Monitoring, and Drills

### 15.1. Backup Policies Must Preserve Consistent File Sets

A mature backup workflow answers:

1. Which data resides in Redis and whether it is rebuildable?
2. What RPO/RTO govern caches, sessions, Streams, and critical data?
3. Is RDB, AOF, or both enabled; which file loads on restart?
4. How do snapshots capture **the manifest and all AOF segments at one consistent point**?
5. Do backups sit **outside the live Redis volume's failure domain**?
6. Are encryption, least-privilege access, audit logs, and retention enforced?
7. Are file hashes/checksums and copied file lists recorded?
8. Are Redis version, module, and ACL metadata saved for restores?
9. Are backups automatically checked with Redis checkers and periodic restore tests?
10. Are key types, TTLs, and business invariants verified post-restore?

Copying files in `appendonlydir` one-by-one **while Redis rewrites** risks grabbing segments from staggered moments. Never treat that as consistent without proper snapshot/coordination mechanisms.

### 15.2. Proactive Monitoring

| Monitoring Group | Example Alert | Purpose |
|---|---|---|
| RDB save | `rdb_last_bgsave_status != ok` | Catch background save failures |
| AOF write | `aof_last_write_status != ok` | Catch append errors |
| AOF rewrite | Rewrite fails/stalls | Spot load/disk bottlenecks |
| Storage | Low free space/inodes, I/O errors | Prevent disk full/damage |
| Mount/permissions | Remount read-only, unexpected volume | Avoid writing to wrong path |
| Replication | Replica lag/disconnects | Bound write-loss window |
| Backups | Latest successful backup too stale | Protect RPO |
| Restore drills | Restore test missed or FAILED | Avoid illusory backups |
| Business | Invariant mismatch or event gap | Catch state loss/reversal |
| Java clients | Timeouts, retry storms | Separate client/server issues |

`INFO persistence` supplies server metrics yet never proves backups are verified. Treat **backup and restore health** as a separate observability layer.

### 15.3. Practicing Intentional Faults in the Lab

To protect real data, populate a small dataset in test Redis and copy it. Simulate:

- Truncated RDB copy vs. valid RDB.
- AOF copy missing trailing bytes.
- AOF copy corrupted mid-body.
- Multi-part AOF copy missing one segment.
- Manifest copy and segment captured from two different timestamps.
- Permission denied on a copy.
- Insufficient disk space when creating a test backup.
- Redis loading OK yet business invariants failing due to dropped data.

For each test, record expected checker output, logs, surviving/missing data, recovery time, and the gap between **file valid** and **business valid**. Never test `--fix` on live traffic-serving files.

### 15.4. Redis Upgrades Must Check Persistence Formats

When upgrading servers, snapshots/AOFs written by newer builds may become unreadable by older checkers/servers. Record the Redis version tied to each backup and verify restore compatibility in the desired direction.

Never assume "downgrade Redis binary and reopen the volume" is a safe rollback. Before major upgrades, prepare tested backups, compatibility docs, and matching data-recovery paths.

## 16. Java Side: Separating Connection Failures from Data Correctness Loss

### 16.1. What Errors Do Clients See?

When Redis cannot boot due to persistence errors, Java clients hit connection refused or timeouts. While Redis loads huge files, clients hit loading errors/timeouts. If an app accidentally hits a replica, writes fail with read-only errors.

**Never conclude RDB/AOF files are corrupt solely from a Java exception.** Require server logs and checker evidence on file copies.

Applications should implement:

- Bounded retries/backoff to prevent connection storms.
- Graceful degradation for rebuildable caches.
- Never auto-retrying non-idempotent writes when commit status is unknown.
- Dependency circuit breakers/readiness gates.
- Alerts with correlation IDs and zero leaked secrets.
- Cache/state resync post-restore if Redis mirrors an authoritative store.

### 16.2. Data Types Affected After Restoration

| Data | Symptom | Additional Recovery |
|---|---|---|
| String cache | Missing keys, stale values | Rebuild from DB per TTL policy |
| Hash profiles | Outdated/missing fields | Sync from authoritative source |
| Set membership | Missing new members | Reconcile user IDs |
| Sorted Set rankings | Scores reverted to backup checkpoint | Recompute from events/DB |
| Stream | Missing entries, outdated pending state | Verify consumer groups/checkpoints |
| Sessions | Users logged out or stale sessions | Verify session security |
| Locks/leases | Keys alive/expired unexpectedly | Never assume post-restore locks hold |
| Counters | Lower counts than pre-crash | Dedupe/replay events if sourced |
| TTLs | Different `TTL` values than pre-incident | Ensure expiration aligns with business rules |

### 16.3. Read-Only Java/Jedis Smoke Test Example

Example targeting an isolated restore test Redis on lab port `6389`, never production:

~~~java
import redis.clients.jedis.Jedis;

public final class RedisRestoreSmokeTest {
    public static void main(String[] args) {
        String key = "app:course:redis101:remaining";

        try (Jedis jedis = new Jedis("127.0.0.1", 6389)) {
            String type = jedis.type(key);
            if (!"string".equals(type)) {
                throw new IllegalStateException("Wrong key type: " + type);
            }

            String value = jedis.get(key);
            if (value == null) {
                throw new IllegalStateException("Key missing after restore");
            }

            long remaining = Long.parseLong(value);
            if (remaining < 0) {
                throw new IllegalStateException("Invalid remaining");
            }

            System.out.println("Basic restore invariant PASS");
        }
    }
}
~~~

This is only an illustrative check. Production tests must fetch `capacity` from an appropriate source and verify `remaining + SCARD(participants) == capacity`, alongside Streams, TTLs, and transaction IDs. Never run a write-capable Java client against a restore test Redis unless isolated from live business systems.

### 16.4. Retries, Idempotency, and External Systems

Suppose an `INCR` or Lua script wrote to Redis before crashing prior to fsync or before Java received the reply. After restore, Redis may hold old state while the DB/email already executed side effects. Blind retries cause duplicates.

Use `requestId`/`transactionId`, outbox/inbox tables, unique constraints, or durable event logs at the **authoritative source**, then reconcile. A pass from `redis-check-aof` cannot replace application-level exactly-once semantics.

### 16.5. Application Behavior When Restore Rolls Back State

When recovering from an older snapshot:

1. Put the service in traffic-controlled mode while verifying data.
2. Separate rebuildable keys from keys needing reconciliation.
3. Halt transactional decisions relying on unreconciled counters/inventories.
4. Reload or recreate data from authoritative sources.
5. Ramp traffic gradually with metrics/feature flags and rollback readiness.
6. Log the snapshot timestamp and API requests needing notification/reconciliation.

Never assume every key loaded cleanly is immediately safe for business reads/writes.

## 17. Real-World Scenarios and Reasoning

### 17.1. Redis Reports RDB Checksum Mismatch on Startup

**Symptom:** service fails to start; logs cite RDB checksum or dump format error.

**Do not:** delete `dump.rdb`, let Redis overwrite the file, or disable `rdbchecksum` to bypass checks.

**Handling:**

1. Verify server version and exact RDB path being loaded.
2. Check disk/permissions and save full logs.
3. Take an offline evidence copy and hash.
4. Run matching `redis-check-rdb` on the copy.
5. Test alternative RDB backups or a healthy replica source in isolation.
6. Reconcile data/invariants before approving cutover.

**Lesson:** a bad checksum proves file trouble or checker mismatch, not an invitation to hand-edit bytes. RDB checker is primarily an inspection utility, not a full data-rescue tool.

### 17.2. Redis 6 AOF Missing Only Part of Trailing Command

**Symptom:** legacy AOF from a sudden crash fails checker at an incomplete tail.

**Workflow:** keep original, make working copy, check with `redis-check-aof`, consider authorized `--fix` on copy. Then load into test Redis and reconcile writes near crash time.

**Risk:** un-fsynced or truncated trailing writes can be lost. If financial/order data sat in those writes, a syntactically valid repaired file still breaches RPO.

### 17.3. Redis 7+ Missing One Incremental AOF File

**Symptom:** manifest references a segment absent from the volume.

**Do not:** delete that manifest line, rename remaining segments, or splice in a segment from a different replica untested.

**Workflow:** keep manifest and file set intact, inspect backup/volume snapshot history, locate a **consistent multi-part AOF** set, and run restore tests. If backup copied mid-rewrite, fix the backup mechanism rather than patching one file.

### 17.4. Redis Cannot Write RDB Due to Disk Full

**Symptom:** `BGSAVE` fails, disk hits capacity, apps may get write errors per `stop-writes-on-bgsave-error` and config.

**Do not:** assume `dump.rdb` is corrupt, wipe all AOF files to free space, or disable safeguards before assessing impact.

**Workflow:** inspect disk/quotas/mounts, safely reclaim space per policy (leaving unknown data files alone), fix root cause, then verify save and restore capability.

**Lesson:** persistence *write* errors and persistence *load* errors are two different problems.

### 17.5. Valid RDB Backup Restored, Yet Orders Missing

**Symptom:** checker PASSES, test Redis boots, yet orders created after snapshot time are missing.

**Cause:** RDB snapshots capture one moment and omit subsequent writes.

**Handling:** compare timelines, event logs/DB, compute actual RPO, replay/reconcile by request ID. Never label the RDB "corrupt" when snapshotting behaved as designed.

### 17.6. Newly Promoted Replica Missing Latest Writes

**Symptom:** old primary returned success, failover happened, new primary holds older data.

**Possible cause:** async replication and an un-synced window at failover.

**Handling:** inspect replication lag, persistence on both nodes, and requests needing reconciliation. Repairing AOF on the new node cannot conjure writes that never arrived there.

### 17.7. New Checker Reports PASS, Yet Java Client Fails Parsing

**Symptom:** RDB/AOF loads cleanly; Java reads a JSON String failing schema parsing.

**Possibility:** Java code changed schemas, keys hold an older version, or restore reverted prior to a migration. File integrity and app compatibility are separate validation layers.

**Handling:** verify schema versions, migrations/fallbacks, and source data; never manually patch Redis file bytes.

### 17.8. Copying One AOF File Mid-Rewrite

**Symptom:** backup contains `base.rdb` and incremental files, yet manifest and segments disagree.

**Cause:** copying files one-by-one at staggered timestamps while rewrite ran.

**Handling:** switch to consistent snapshot/coordinated backups capturing files from the same instant, then verify restoration. Never assume the file with the latest modification time is complete.

## 18. Practice Exercises and Verification Scenarios

**Safety principle:** all data-mutating exercises must run in isolated lab/staging Redis. Never deliberately corrupt production Redis files, edit live files, or run `--fix` on your sole evidence copy.

### Exercise 1 — Identify Persistence Mode

With an authorized lab Redis:

~~~redis
INFO server
INFO persistence
CONFIG GET dir
CONFIG GET dbfilename
CONFIG GET appendonly
CONFIG GET appendfilename
CONFIG GET appenddirname
LASTSAVE
~~~

**Task:** identify whether the server uses RDB, AOF, or both. Explain why `dump.rdb` being present does not prove startup selects it when `appendonly yes`.

### Exercise 2 — Check a Valid RDB Copy

From a consistently captured lab RDB backup, place a copy in an investigation folder and run:

~~~bash
redis-check-rdb /safe/redis-incident/evidence/dump.rdb
~~~

**Task:** record checker version, output, file path, and SHA-256. Why doesn't PASS prove the snapshot is fresh enough for RPO?

### Exercise 3 — Simulate RDB Corruption on a Working Copy

Create a second working copy of the lab RDB, then use a dedicated tool in a **test environment** to simulate missing bytes.

**Task:** run `redis-check-rdb` and compare error output against the valid copy. Never delete or alter the evidence copy. Explain why no universal `redis-check-rdb --fix` can guarantee rescuing every RDB.

### Exercise 4 — Check a Tail-Truncated AOF

Use a **legacy/test** AOF and truncate a copy in the lab; never truncate live Redis files.

**Task:** inspect with `redis-check-aof`; if running `--fix`, alter only the working copy using version-matching syntax. Restore into test Redis and report missing writes.

### Exercise 5 — Compare Tail Error vs. Mid-Body Error

Prepare two working AOF copies: one missing trailing bytes and one corrupted mid-file.

**Task:** compare error offsets, data volume risked if truncated, and restore capability from backup. Explain why not every error suits truncation.

### Exercise 6 — Multi-Part AOF Manifest

Observe a Redis 7+ AOF set in a test environment:

~~~text
appendonlydir/
  appendonly.aof.manifest
  appendonly.aof.N.base.rdb
  appendonly.aof.N.incr.aof
~~~

**Task:** tabulate each file and role, verifying the snapshot contains every file referenced by the manifest. Why doesn't copying one incremental segment constitute a backup?

### Exercise 7 — Restore Backup into Isolated Redis

Pick a checked backup and load it into a compatible-version test Redis. Prevent production apps from connecting.

**Task:** verify `INFO persistence`, `TYPE`, `GET`, `TTL`, `SCARD`, and `XLEN` on lab keys; reconcile a business invariant. Record RTO and recovery data source.

### Exercise 8 — Compare Two Recovery Options

A project has:

~~~text
RDB backup: 10:00
AOF latest: 10:05, but tail-corrupted
Replica:    last confirmed offset unknown
Crash:      10:06
RPO:        2 minutes
~~~

**Task:** create a pre-selection checklist for RDB vs. repaired AOF vs. replica. Never assume from AOF timestamps that all writes up to 10:05 are durable; demand offset, checker, lag, and reconciliation evidence.

### Exercise 9 — Permission Errors vs. File Corruption

On a test directory, simulate the Redis service account lacking file read permissions; capture the message.

**Task:** explain why `Permission denied` is not corruption and how to fix it via least privilege. Never grant world-readable permissions to backups holding sensitive data.

### Exercise 10 — DR Model for Redis Streams

Redis holds `app:stream:course-events` and a consumer group issuing certificates. Restoring an older snapshot may drop entries or revert pending/consumer progress.

**Task:** build a reconciliation workflow matching course completion sources and issued certificates using idempotency IDs and consumer group checks. Why isn't `XLEN` matching an expected number sufficient proof all events are right?

### Exercise 11 — Write a Rollbackable Runbook

Write a rescue runbook from Redis failing startup through cutover:

~~~text
Detect → Preserve → Classify → Copy → Check
       → Choose backup/replica/fix copy
       → Isolated restore → Reconcile → Approve
       → Cutover → Monitor → Postmortem
~~~

**Task:** specify authorization gates, untouchable files, stop criteria when invariants FAIL, and fallback recovery steps.

### Exercise 12 — Design Proactive Monitoring

Define alerts for: BGSAVE errors, AOF write errors, stale backups, low disk/inodes, replication lag, failed restore drills, and Java retry storms.

**Task:** distinguish alerts covering **persistence write capability**, **file health**, **recoverability**, and **business correctness**.

## 19. Self-Check Questions

1. How do Redis RDB and AOF differ in contents, timing, and recovery?
2. Why can't you assume file corruption solely because Redis fails to start?
3. When Redis reports `Permission denied`, what must you check before running a fixer?
4. What evidence do `INFO persistence` and `LASTSAVE` provide, and what do they omit?
5. Why can a Redis instance with both RDB and AOF still fail startup when AOF is corrupt?
6. What is `redis-check-rdb` for? Does it auto-repair all corrupted RDBs?
7. Does a valid RDB checksum prove business data is accurate?
8. Why must checker tools match file version/format?
9. How does `redis-check-aof` differ from `redis-check-aof --fix`?
10. When running `--fix` on a corrupted AOF, which operations can be lost?
11. Why separate an evidence copy from a working copy?
12. Why must you never run a fixer on an AOF being actively appended/rewritten by Redis?
13. How do trailing AOF errors differ from mid-file errors?
14. How can `aof-load-truncated` impact startup and write loss?
15. What purpose does the manifest serve in Redis 7+ multi-part AOF?
16. Why can't you back up only the newest `incr.aof` file?
17. If the manifest lacks a segment, should you delete that line in a text editor?
18. Why are consistent snapshots necessary while Redis performs an AOF rewrite?
19. How does an RDB base file in multi-part AOF differ from incremental AOF?
20. Can replicas replace versioned, off-failure-domain backups?
21. Why can a file matching its baseline SHA-256 still fail business rules?
22. How does a successful yet overly old RDB backup impact RPO?
23. Does a test Redis booting cleanly suffice to approve cutover?
24. What failure modes does the invariant `remaining + participants = capacity` catch?
25. When Redis acts only as a cache, what must be checked before wiping and rebuilding?
26. How should Redis Streams/consumer groups be reconciled after restore?
27. Why doesn't a Java client timeout prove AOF corruption?
28. A primary ACKed a write before failover; why might the replica miss it?
29. What preventive changes follow a disk-full incident to avoid recurrence?
30. Why run periodic restore drills instead of just monitoring backup file existence?

## 20. Summary and Pre-Recovery Checklist

| Question | Prerequisite Before Deciding |
|---|---|
| Exact live node/volume/files identified? | Logs, config, metadata align |
| File read errors separated from permissions/disk/version? | Evidence fully captured |
| Unmodified copy preserved? | Evidence copy + SHA-256 + manifest/segments |
| Version/format-matching checker used? | `redis-check-rdb` or `redis-check-aof` matching version |
| Is `--fix` truly needed? | Only after approval, on working copy, knowing write-loss risk |
| Multi-part AOF complete? | Manifest and all segments from same snapshot |
| Backup/replica better than repaired copy? | RPO and correctness evaluated |
| Isolated restore test boots cleanly? | Isolated Redis, logs and INFO saved |
| Keys/TTLs/Streams accurate? | Smoke tests and reconciliation |
| Business invariants pass? | Checked against independent data sources |
| RPO/RTO met? | Actual timeline and numbers recorded |
| Rollback ready? | Evidence untouched, fallback path preserved |
| Root cause resolved? | Storage, backup, config, or bug assigned an owner |
| Post-cutover monitoring live? | Persistence, clients, latency, data correctness |

**Key takeaway:** detecting corrupted Redis files requires distinguishing **RDB, AOF, multi-part AOF, filesystem errors, and config issues**. `redis-check-rdb`/`redis-check-aof` validate format; `redis-check-aof --fix` can **lose writes** and should only be attempted on controlled copies. With Redis 7+, the manifest and AOF segments form an atomic set. Never replace the discipline of **preserving evidence → checking with matching versions → selecting recovery source → isolated restore → reconciling data → approving cutover** with a blind repair command. A checker reporting PASS does not guarantee data completeness or compliance with business rules, RPO, or SLAs.
