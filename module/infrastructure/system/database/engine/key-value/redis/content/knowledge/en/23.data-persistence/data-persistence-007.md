# Data Loading Order on Redis Restart

Redis is primarily an in-memory data store. Once the Redis process stops, String, Hash, Set, Sorted Set, List, Streams keys, and related metadata **do not automatically persist in RAM for the next run**. To restore them, Redis must read data from configured persistence mechanisms, typically **RDB snapshots**, **AOF (Append Only File)**, or both.

A common point of confusion is the **loading order**. When both RDB and AOF exist, does Redis load RDB first and then "append" AOF? In Redis 7 and later, why are there multiple AOF files instead of a single file? If the snapshot is older than AOF, which data does Redis pick? Is a command ACKed prior to a power loss guaranteed to reappear after restart?

This lesson belongs to the **Data Persistence** chapter in the `DATABASE_ENGINE_KEY_VALUE_REDIS` module. Its focus is the decision sequence for choosing the recovery source and loading the dataset when Redis restarts, connecting to TTL, replication, Redis Cluster, Redis Streams, Java clients, and performance monitoring. Practice exercises use an isolated test environment; **never touch production persistence files directly**.

**After this lesson, you will be able to:**

1. Describe the steps from reading Redis config to selecting and loading the data source, then transitioning to serving requests.
2. Explain why **AOF is prioritized** when Redis is configured with both AOF and RDB, while never assuming Redis auto-falls back from a corrupted AOF to RDB.
3. Analyze the load order **AOF base → incremental AOFs** per the manifest in Redis 7+, and distinguish AOF rewrite from startup loading.
4. Explain recovery outcomes for TTL data, deleted keys, un-fsynced commands, and data type metadata.
5. Diagnose slow startups, corrupted RDB/AOF files, Redis in `LOADING` state, and unsynced replicas.
6. Practice verification using Docker/`redis-cli` and design safe readiness/retry logic in Java.

## 1. Distinguishing Redis Memory from Persisted Data

Redis executes most read/write operations on the dataset in RAM. Persistence mechanisms store **state usable to reconstruct the dataset** when the process starts:

| Component | What Does It Contain? | Role on Restart |
| --- | --- | --- |
| **Redis RAM** | Live dataset being served, metadata, internal index structures | Lost when process terminates; must be rebuilt from recovery source |
| **RDB** | Point-in-time dataset snapshot | Loads snapshot into dataset in RAM |
| **AOF** | Baseline data and/or sequence of write operations to replay | Reconstructs state via AOF contents |
| **AOF manifest (Redis 7+)** | List of AOF files belonging to the active generation | Identifies base and incremental files to load in exact order |
| **Replication stream** | Changes streamed from primary to replicas | Syncs nodes; does not replace local durable persistence |
| **External backup** | Copies saved/managed per policy | Recovers when node files/data are lost or corrupted |

RDB and AOF can **both be enabled**. Under normal conditions, Redis **selects the appropriate recovery source per persistence configuration**, rather than applying an arbitrary "old RDB + new AOF" rule guessed by operators.

### 1.1. Three-Timestamp Example

```text
T0: SET order:42 new
T1: Create RDB snapshot (holds order:42=new)
T2: SET order:42 paid
T3: Redis stops abruptly
T4: Redis startup
```

If the system has only **RDB from T1**, the recovered value may be `new`. If **AOF** durably recorded the command at T2 and is selected for loading, the result may be `paid`. If the command at T2 was not yet durably persisted or source files were corrupted, the outcome can differ. Therefore evaluate both **the chosen source** and **the actual durability point**, not just when `OK` was returned to the client.

## 2. General Startup Sequence

A starting Redis process completes several stages before serving the dataset normally. Conceptual sequence:

1. **Read startup config**: data directory, RDB/AOF modes, filenames, RAM limits, modules, and related options.
2. **Initialize internal structures** required, module/feature runtime, and server components.
3. **Determine persistence source to load** based on config and file state for the running version.
4. **Read data source**: RDB or valid AOF sequence; reconstruct keys/values, data types, and metadata.
5. **Verify/finalize loading**, restore supported state, process expired data, and record outcomes/errors.
6. **Transition to serving requests** per node role; if a replica, also handle synchronization with primary.
7. **Application verifies readiness** and starts data-dependent workloads only once business criteria are truly met.

```mermaid
flowchart TD
    A["Redis startup + read config"] --> B["Initialize server / runtime"]
    B --> C{"Is AOF enabled?"}
    C -->|Yes| D["Read active AOF set"]
    C -->|No| E{"Suitable RDB exists?"}
    E -->|Yes| F["Load RDB snapshot"]
    E -->|No| G["Empty dataset or handle per config"]
    D --> H["Process replay, metadata, expiration"]
    F --> H
    G --> H
    H --> I{"Load succeeded?"}
    I -->|No| J["Report error / halt or configured recovery policy"]
    I -->|Yes| K["Ready per node role and topology"]
    K --> L["Java readiness / resume workload"]
```

This diagram is a **mental model**: Redis need not expose identical discrete steps across every version. Specifically, the AOF branch must separate AOF **being configured on** from whether **AOF files exist and are valid**; never invent unverified automatic fallback rules.

## 3. When Both RDB and AOF Are Enabled, Which Source Does Redis Prioritize?

**Standard Redis rule:** when AOF persistence is enabled and valid AOF data is loadable, Redis **prioritizes restoring from AOF** over the standalone RDB snapshot. Why: AOF typically captures fresher changes than the snapshot, recovering state closer to shutdown time.

**It is NOT:** "load `dump.rdb` first, then replay arbitrary AOF files regardless of lineage". In Redis 7+, the *AOF base* itself can hold RDB-encoded data. In that case, Redis **reads the RDB portion inside the selected AOF chain**, which does not mean it loads the standalone `dump.rdb`.

### 3.1. Basic Selection Matrix

| Configuration and State | Typical Load Source | Key Reminders |
| --- | --- | --- |
| RDB on, AOF off | Suitable RDB snapshot (if present) | May lose writes after latest snapshot |
| RDB off, AOF on | AOF per supported format/manifest | Depends on fsync level, AOF integrity, and rewrites |
| RDB on, AOF on | **Prioritizes valid AOF** | Do not arbitrarily pair `dump.rdb` with AOF |
| Both off | No dataset recovery source via RDB/AOF | Restart can begin with an empty dataset |
| AOF enabled yet files/manifest missing or corrupt | **Check exact version behavior and logs** | Do not assume Redis silently reads old RDB as a "rescue copy" |
| Old files exist but config points to different `dir` | Expected data may not appear | Verify paths, file permissions, volume mounts |

**Beware empty/newly created AOF cases:** having AOF enabled does not prove the machine holds an AOF set containing all prior data. Changing config, altering paths, or deleting AOF files alters recovery behavior. Always inspect actual files, startup config, and Redis logs; never build runbooks on assumed fallbacks.

### 3.2. Why Can AOF Be Newer Than RDB?

Suppose RDB was saved when a counter was 10; afterward three `INCR` commands were written to AOF:

```text
RDB snapshot: counter = 10
AOF (illustrative): INCR counter; INCR counter; INCR counter
State after changes: counter = 13
```

This is purely a conceptual illustration. **A real AOF does not necessarily contain only those three incremental commands**: it must carry a matching baseline state or full required history. Redis 7+ typically uses an AOF base and incremental parts to restore the complete dataset.

Never append three `INCR` commands onto a standalone `dump.rdb` if they do not belong to a properly tracked Redis persistence chain.

## 4. RDB: Redis Loads a Snapshot of Saved State

**RDB (Redis Database file)** is a point-in-time binary snapshot of the dataset. RDB can be created via `save` policies in config or `BGSAVE`. When AOF is not used for recovery, Redis loads the corresponding RDB snapshot from the configured path.

### 4.1. Related RDB Configuration

```text
dir /var/lib/redis
dbfilename dump.rdb
save 900 1
save 300 10
save 60 10000
```

Those `save` lines are **example** RDB snapshot triggers, not mandatory defaults across all Redis deployments. They describe saving if modification thresholds are met within intervals, and can be altered or disabled.

`dir` is the working directory for persistence data and `dbfilename` is the snapshot filename. In Docker, the path must correspond to the volume mounted inside the container.

### 4.2. What Does RDB Restore?

A snapshot can store:

- Key names and values for Redis Strings, Lists, Hashes, Sets, Sorted Sets, Streams...
- Data types and metadata needed for Redis to rebuild structures.
- Key expiration metadata.
- Persistence-supported metadata of structures, such as consumer group state in Redis Streams.

It does **not** preserve live TCP connections or active Pub/Sub subscriber sessions. After restart, clients must reconnect and re-subscribe; data can be loaded, yet **prior network connection state is not resurrected**.

### 4.3. Why Can RDB Be Fast to Load?

RDB records a relatively compact binary snapshot representation. Redis can read and rebuild state without replaying every historical write command from the distant past. Actual duration still depends on:

- RDB file size, disk speed, and memory bandwidth.
- Key count, cardinality of large structures, object count.
- RDB/Redis version, modules, and data encodings.
- CPU, free RAM, container environment, and resource limits.

**Never conclude RDB always boots faster than every AOF.** A rewritten AOF with an RDB base has loading characteristics close to RDB plus the incremental tail.

## 5. What Is AOF and Why Does "Order" Matter?

**AOF (Append Only File)** records mutating operations required to reconstruct state. Compared to periodic RDB snapshots, AOF can retain more updates between snapshots.

A simplified historical illustration:

```text
SET inventory:sku1 8
DECRBY inventory:sku1 2
HSET order:42 status paid
DEL cache:order:42
```

When loading command-style AOF, Redis replays recorded operations to rebuild the dataset. Actual AOFs use a format Redis parses (typically protocol-based), not a shell script runnable via `source`.

### 5.1. Three Common appendfsync Policies

```text
appendonly yes
appendfsync always
appendfsync everysec
appendfsync no
```

**These are three mutually exclusive choices for `appendfsync`, not a valid config placing all three lines together.**

| Policy | General Meaning | Trade-Off |
| --- | --- | --- |
| `always` | Requests fsync very frequently per relevant write/batch | More durable in suitable conditions, higher I/O cost |
| `everysec` | Periodic fsync roughly every second | Balances performance and potential data loss window |
| `no` | Lets OS decide flush timing | Higher throughput in some workloads, wider/unpredictable risk window |

`everysec` is commonly described as risking roughly one second of changes in ordinary failure modes, **not a hard guarantee that every incident loses at most exactly 1 second**. Delayed fsyncs, drive failures, failovers, and other faults can alter outcomes.

### 5.2. OK Reply and fsync Are Two Separate Milestones

```text
Client sends SET k v
    -> Redis processes and returns OK
    -> Related data may remain in buffers
    -> Fsync occurs per config/OS
```

Therefore, reading back a key right after a successful command **does not prove** data will survive sudden power loss. Assessing durability requires understanding fsync config, replication, storage hardware, and restore test results.

## 6. Redis 7+: Multi-Part AOF

Since **Redis 7.0**, the multi-part AOF model helps manage rewrites and startups. Rather than imagining one monolithic `appendonly.aof`, understand three concepts:

1. **Base AOF file**: holds complete baseline state at an appropriate checkpoint. Its content may be in **RDB format** or **AOF format** per config and version.
2. **Incremental AOF file(s)**: hold subsequent updates to replay after the base.
3. **AOF manifest**: lists files belonging to the **active** AOF set, along with type and order managed by Redis.

Illustrative filename example:

```text
/var/lib/redis/
  appendonlydir/
    appendonly.aof.manifest
    appendonly.aof.1.base.rdb
    appendonly.aof.1.incr.aof
    appendonly.aof.2.incr.aof
```

**Do not treat that listing as a fixed layout for every Redis build.** File counts, sequence numbers, extensions, and naming vary by rewrite history, version, and config.

### 6.1. Purpose of the Manifest

A Redis-managed manifest might list entries like:

```text
file appendonly.aof.1.base.rdb seq 1 type b
file appendonly.aof.1.incr.aof seq 1 type i
file appendonly.aof.2.incr.aof seq 2 type i
```

This is a **reading comprehension example**, not an instruction to hand-craft or edit manifests in production.

- `type b`: **base** file.
- `type i`: **incremental** file.
- `seq`: sequence used by Redis to manage parts.
- Older historical generation files, or artifacts from interrupted rewrites, are **not necessarily** part of the active AOF set selected for loading.

Crucial point: **Redis determines the load chain from the active manifest**, rather than operators sorting filenames alphabetically and replaying everything.

### 6.2. Multi-Part AOF Load Sequence

```mermaid
flowchart TD
    M["Read active AOF manifest"] --> B{"What type is active base?"}
    B -->|RDB Base| R["Load RDB snapshot in AOF base"]
    B -->|AOF Base| A["Replay AOF-format base"]
    R --> I1["Replay incremental AOF #1"]
    A --> I1
    I1 --> I2["Replay incremental AOF #2"]
    I2 --> IN["Continue in manifest order"]
    IN --> D["Final dataset after replay"]
```

If the manifest lists only certain parts, Redis loads those exact parts. The diagram shows two incrementals purely as an example; servers need not always have exactly two incrementals.

**Ordering is mandatory**: mutations on the same key are non-commutative. If the base has `counter=10` and two incrementals execute `SET counter 20` then `INCR counter`, loading in order gives `21`; reversing order yields a different result.

### 6.3. What Does an RDB-Formatted Base Mean?

When options like `aof-use-rdb-preamble yes` are enabled (where supported), Redis can write the base portion as an RDB-formatted image. Hence at startup:

```text
AOF base (RDB content) -> incremental AOF 1 -> incremental AOF 2 -> ...
```

Here, Redis **performs an RDB loading step**, yet it is the **RDB base inside the AOF chain**, not loading the separate standalone `dump.rdb`.

## 7. AOF Rewrite and Its Relationship to Startup

As AOF grows over time, Redis can rewrite AOF to produce a shorter representation of the **current dataset**, dropping obsolete historical operations.

Command history example:

```text
SET cache:x old
SET cache:x new
SET cache:x newest
```

You do not need all three `SET` commands to rebuild the final state of `cache:x`; a new base can represent the current value directly. Still, real rewrites must ensure key/metadata states and writes arriving mid-rewrite remain accurate.

### 7.1. What Happens While Rewrite Is Running?

Redis 7+ conceptual model:

1. Redis serves write commands with an active AOF set.
2. Background rewrite begins to generate a **new base**.
3. New mutations during rewrite continue writing to the **appropriate incremental AOF**.
4. Once rewrite succeeds, Redis switches the **active manifest** to the new base/incremental set via version-safe mechanics.
5. Old inactive parts can be cleaned up per Redis policy/workflow.

```mermaid
sequenceDiagram
    participant C as Client
    participant R as Redis primary
    participant D as Disk / AOF files
    R->>D: Base rewrite starts
    C->>R: SET order:42 paid
    R->>D: Append change to incremental AOF
    R->>D: Finish new base
    R->>D: Safely switch active manifest
    Note over R,D: Future startups load active file set per manifest
```

**Do not hand-edit the manifest or delete active incrementals.** A file looking "old" by timestamp may still be required for recovery, especially after an interrupted rewrite.

### 7.2. BGREWRITEAOF Is Not Equivalent to BGSAVE

| Command | Purpose | Relation to Startup |
| --- | --- | --- |
| `BGSAVE` | Creates RDB snapshot | RDB file may be loaded on startup in RDB mode |
| `BGREWRITEAOF` | Rewrites a compact AOF representation | Updates active base/incremental structure of AOF |
| `CONFIG SET appendonly yes` | Toggles running persistence mode where supported | Must consider AOF bootstrap and persistent post-restart config |
| `SAVE` | Synchronous snapshot; can block Redis | Never run casually in production |

Do not assume that merely because `BGREWRITEAOF` succeeded, data is backed up elsewhere. Rewrite is a **node-local AOF maintenance mechanism**, not an independent backup/DR strategy.

## 8. Why Must AOF Replay Preserve Exact Order?

AOF can contain multiple operations targeting the **same key**, including conditional operations depending on prior state.

Example:

```text
1. SET stock:sku1 10
2. DECRBY stock:sku1 3
3. INCRBY stock:sku1 1
4. EXPIRE stock:sku1 3600
```

Proper persisted content must let Redis restore the corresponding value and deadline at load time. Changing order:

- `DECRBY` before `SET` produces different intermediate values.
- `SET` after `EXPIRE` alters TTL.
- `DEL` before vs. after `HSET` yields different results.
- `XADD` into Redis Streams depends on entry IDs and append order.

Hence **never** load incremental AOFs ordered by file modification timestamps in a file browser, or grab an arbitrary incremental from a different rewrite cycle.

### 8.1. Does AOF Always Record Exact Client Syntax?

Do not treat AOF as a verbatim per-request audit log. Redis may store commands in transformed representations to guarantee accurate replay; for instance, expirations must preserve **absolute expiration timestamps** rather than relative durations, and rewrites can directly encode final states.

Thus:

- AOF serves **data recovery**, not business audit logging.
- Never assume a rewritten AOF preserves every historical command.
- Never use command names spotted inside AOF as sole evidence of who modified data.

## 9. TTL and Wall-Clock Time: What Happens After Extended Downtime?

Redis records expiration using an **actual point-in-time timestamp**, not a countdown timer that "pauses" while the process is down. On restart, keys whose deadline has already passed can be discarded during loading or Redis's expiration mechanism, rather than reappearing with their original TTL.

Example:

```text
09:00:00  SET session:42 token EX 60
09:00:10  Redis stops
09:02:00  Redis restarts
```

The key's expiration deadline was `09:01:00`. At `09:02:00`, do not expect the key to get "a fresh 60-second TTL" simply because it appeared in the snapshot or AOF.

### 9.1. TTL in RDB

RDB can store each key's expiration timestamp. On reload, Redis checks that timestamp against system clock and node state, handling expiration accordingly. Keys expiring while Redis was offline **are not necessarily restored as live keys**.

### 9.2. TTL in AOF

To reproduce expiration times, Redis encodes deadlines appropriately inside AOF rather than replaying `EXPIRE 60` on startup and inadvertently extending lifetimes by another 60 seconds.

Do not inspect an isolated AOF snippet and deduce a key's lifetime without accounting for base, incrementals, and reload timestamp.

### 9.3. OS Clock Is a Constraint

If the server clock is wrong or jumps sharply:

- Keys may be considered expired prematurely.
- Keys may linger longer than expected.
- Differences across primary/replica and recovery runs become hard to diagnose.

Redis does not solve reliable timekeeping for applications. Operate clock synchronization, monitor clock drift, and enforce explicit business deadlines where TTL carries security meaning.

## 10. Common Recovery Scenarios

| Scenario | What Redis May Do on Restart | Points to Verify |
| --- | --- | --- |
| RDB only, latest snapshot at T1 | Loads T1 state | Writes from T2..crash may be lost |
| AOF only with fsync everysec | Loads current valid AOF set | Un-flushed writes may be lost |
| Both RDB and AOF enabled | Prioritizes valid AOF | Do not treat standalone RDB as primary load source |
| Redis 7+ multi-part AOF | Reads manifest, base, and incrementals in active order | Never sort files by name manually |
| AOF base contains RDB preamble | Reads RDB in base then replays incrementals | Distinct from standalone `dump.rdb` |
| AOF rewrite interrupted by crash | Recovers via valid metadata/file set and version rules | Never delete/move files manually |
| Key TTL expired while Redis offline | May be absent after load | Absolute deadline, server clock |
| AOF truncated at tail | Depends on `aof-load-truncated` and file state | Check logs, assess lost trailing commands |
| Severe RDB/AOF corruption | Redis may refuse normal startup | Never assume fallback/auto-repair |
| Replica just started | May load local persistence then sync with primary | Final data governed by replication |
| Redis Cluster failover | New primary may lack newest unreplicated tail | RPO, replication lag, client resync |

**Never conflate two types of data loss:** losing **un-fsynced** writes and losing **unreplicated** writes are distinct risk windows. A healthy RDB/AOF on a primary does not guarantee a promoted replica holds all those writes.

## 11. When AOF Fails: Do Not Rely on Imaginary Fallbacks

Startup failures frequently stem from AOF files that are missing, truncated, corrupted, lack read permissions, or have manifests mismatched against component files.

### 11.1. AOF Truncated at the Tail

When a system crashes mid-append, the end of the AOF may hold an incomplete command. Redis provides:

```text
aof-load-truncated yes
```

In supported versions, this setting can allow Redis to handle an AOF truncated **at the tail** in certain scenarios, recovering valid preceding data and starting up. That **may lose the incomplete trailing operations**, which must be logged in incident reports.

**Do not assume all AOF corruption is auto-repaired.** Mid-file errors, invalid manifests, disk I/O errors, or missing base files differ fundamentally from a truncated trailing command.

### 11.2. Invalid RDB Checksum/Version

If an RDB snapshot is corrupted or uses a format unsupported by the current Redis build, Redis can refuse to load. Downgrading Redis to an older version after writing data with a newer version also requires checking format compatibility.

### 11.3. Offline Diagnostic Tools

Redis utilities may include:

```text
redis-check-rdb <rdb-file>
redis-check-aof <aof-file-or-manifest-as-supported>
```

Exact argument syntax of `redis-check-aof` for **multi-part AOF** depends on tool version. Read help output for the **exact matching Redis version** and identify the right manifest/file; never run commands against live production files being written by Redis.

**Extremely important:** repair flags like `redis-check-aof --fix` can **truncate corrupted portions**, causing further data loss. Only consider it after **preserving verbatim backups of related files**, verifying procedures, and evaluating RPO/RTO—ideally executed on an offline copy.

### 11.4. Pre-Repair Checklist

1. Stop writes to the file set under analysis per safe operational runbooks.
2. Back up **the entire** AOF manifest, base, incrementals, and related RDB, preserving timestamps/permissions if possible.
3. Collect Redis startup logs and exact version.
4. Check `dir`, `appenddirname`, mount points, file owner/permissions, and drive space.
5. Run **read-only** checker tools on the copy if appropriate.
6. Quantify potentially lost data and recovery options from business sources/backups.
7. Only then evaluate repairing/truncating AOF or switching recovery sources per approved runbook.

Never delete the manifest or rename `appendonly.aof.*` thinking they are "leftover files". One wrong action can turn a recoverable fault into total dataset loss.

## 12. Reading Config to Know Where Redis Looks for Files

On a **running Redis with an authorized account**, inspect:

```bash
redis-cli CONFIG GET dir
redis-cli CONFIG GET dbfilename
redis-cli CONFIG GET save
redis-cli CONFIG GET appendonly
redis-cli CONFIG GET appendfilename
redis-cli CONFIG GET appenddirname
redis-cli CONFIG GET appendfsync
redis-cli CONFIG GET aof-use-rdb-preamble
```

Not every option appears or is readable across every version/managed service. Specifically, `appenddirname` ties to modern Redis's multi-part AOF layout and should not be expected on older Redis versions.

### 12.1. Runtime Config vs. Config Files

`CONFIG SET appendonly yes` (when allowed and supported) alters running state and may kick off persistence setup. However, **runtime changes do not automatically survive restart** unless persisted to durable config/deployment manifests.

To know which source Redis picks on the **next startup**, check:

- The `redis.conf` file or startup command-line arguments.
- ConfigMaps, environment variables, Helm values, or managed service settings.
- Actual `dir`/volume mounts and file state.
- Redis version and its AOF loading behavior.

**Never look only at `CONFIG GET` on a running process and assume a new container will boot with the same settings.**

## 13. Safe Practice: Observing Restarts in Docker

The lab below creates an **isolated container and Docker volume**, never touching production Redis. It requires Docker and a Redis image supporting RDB/AOF. The example uses `redis:7.4` as a Redis 7.x environment; this tag is chosen for the lab, not claimed to be the newest release.

### 13.1. Prepare Volume and Run Redis with Both RDB and AOF

```bash
docker volume create redis-startup-lab

docker run -d --name redis-startup-lab \
  -p 16379:6379 \
  -v redis-startup-lab:/data \
  redis:7.4 redis-server \
    --dir /data \
    --appendonly yes \
    --appendfsync everysec \
    --save 60 1
```

If container or volume names already exist, **inspect and clean up only lab resources you own**, never altering commands to remove Redis volumes used by other services. Port `16379` is an example; publish only in authorized test environments.

### 13.2. Create Data Across Multiple Types

```bash
redis-cli -p 16379 SET lab:persist:007:counter 10
redis-cli -p 16379 INCR lab:persist:007:counter
redis-cli -p 16379 HSET lab:persist:007:user name An level 3
redis-cli -p 16379 SADD lab:persist:007:tags redis java
redis-cli -p 16379 RPUSH lab:persist:007:list a b c
redis-cli -p 16379 XADD lab:persist:007:stream '*' eventId evt-1 type CREATED
redis-cli -p 16379 SET lab:persist:007:temp short EX 15
```

This lets you verify numeric values, Hashes, Sets, Lists, Streams, and TTL after restart.

### 13.3. Trigger Snapshot and Inspect Persistence

```bash
redis-cli -p 16379 BGSAVE
redis-cli -p 16379 INFO persistence
redis-cli -p 16379 CONFIG GET appendonly
redis-cli -p 16379 CONFIG GET dir
redis-cli -p 16379 CONFIG GET appenddirname
```

`BGSAVE` is asynchronous. Redis may still be running the background snapshot when `INFO persistence` runs; verify completion status before assuming a full snapshot exists.

**Note:** because AOF is also enabled, calling `BGSAVE` does not make Redis switch startup priority to `dump.rdb`.

### 13.4. Restart and Verify Data

```bash
docker stop redis-startup-lab
docker start redis-startup-lab

docker logs redis-startup-lab
redis-cli -p 16379 PING
redis-cli -p 16379 INFO persistence
redis-cli -p 16379 GET lab:persist:007:counter
redis-cli -p 16379 HGETALL lab:persist:007:user
redis-cli -p 16379 SMEMBERS lab:persist:007:tags
redis-cli -p 16379 LRANGE lab:persist:007:list 0 -1
redis-cli -p 16379 XRANGE lab:persist:007:stream - +
redis-cli -p 16379 TTL lab:persist:007:temp
```

Unexpired keys are expected to appear if data was written and recovered cleanly. Key `temp` may have expired if over 15 seconds elapsed. Check logs to see which AOF files Redis loaded from; exact log messages depend on version.

**Limitation of this lab:** `docker stop` is a **controlled shutdown**, not a sudden power-loss simulation. It does not prove data loss limits during kernel crashes or drive power loss. Furthermore, Redis may update RDB during shutdown, so comparing final values alone **is insufficient as standalone experimental proof of AOF/RDB load priority**; inspect config and actual load logs.

### 13.5. Observe Multi-Part AOF Without Hand-Editing

Inside the lab container:

```bash
docker exec redis-startup-lab redis-cli CONFIG GET appenddirname
docker exec redis-startup-lab redis-cli INFO persistence
```

To inspect the volume directory, use authorized read/list tools inside the Docker lab. **Never edit `*.manifest`, `*.base.rdb`, or `*.incr.aof` files while Redis runs.**

To try `BGREWRITEAOF` in the lab:

```bash
redis-cli -p 16379 BGREWRITEAOF
redis-cli -p 16379 INFO persistence
```

Wait for rewrite completion. Then inspect file counts/manifest via lab read methods and compare against pre-rewrite state. **Never run repeated rewrites back-to-back on a production cluster** just to watch filenames change.

### 13.6. Clean Up the Lab

```bash
docker stop redis-startup-lab
docker rm redis-startup-lab
```

If you want to delete the **lab volume** and discard all test data:

```bash
docker volume rm redis-startup-lab
```

Execute that last line only after confirming the **exact lab volume name**, never a production volume or one shared with other containers. This lesson does not require running these commands inside your current workspace.

## 14. Additional Lab: RDB-Only and the Meaning of Checkpoints

To separate "loading a snapshot" from "replaying newer writes", create a **second lab Redis with AOF disabled**:

```bash
docker volume create redis-rdb-only-lab

docker run -d --name redis-rdb-only-lab \
  -p 16380:6379 \
  -v redis-rdb-only-lab:/data \
  redis:7.4 redis-server --dir /data --appendonly no --save ""
```

Since `--save ""` disables auto-snapshots in this example, invoke `BGSAVE` manually:

```bash
redis-cli -p 16380 SET lab:persist:007:rdb-point A
redis-cli -p 16380 BGSAVE
redis-cli -p 16380 INFO persistence
```

After confirming `BGSAVE` **completed successfully**, write value B:

```bash
redis-cli -p 16380 SET lab:persist:007:rdb-point B
```

To demonstrate **losing changes not yet in RDB** in an isolated lab, shut down in **no-additional-snapshot** mode:

```bash
redis-cli -p 16380 SHUTDOWN NOSAVE
docker start redis-rdb-only-lab
redis-cli -p 16380 GET lab:persist:007:rdb-point
```

In a quiet lab with no other activity and RDB completed at point A, the loaded value will be **A**, not B. This stems from keeping only the old RDB and explicitly skipping shutdown saving—**it is not a real crash simulation**.

Never run `SHUTDOWN NOSAVE` in production without proper plans and operational authorization; it can lose changes not yet snapshotted.

## 15. When Redis Is LOADING: What Do Applications See?

While loading the dataset, Redis may be unable to serve normal application commands. Clients may receive replies like:

```text
LOADING Redis is loading the dataset in memory
```

Certain admin/diagnostic commands may be allowed while loading depending on version/config, but **never rely on `GET`/`SET` succeeding until Redis is truly ready**.

### 15.1. Observing via INFO persistence

```bash
redis-cli INFO persistence
```

Commonly useful fields (availability depends on version):

| Field | Meaning |
| --- | --- |
| `loading` | Whether Redis is currently in the data-loading phase |
| `rdb_bgsave_in_progress` | Whether a background RDB snapshot is running |
| `aof_rewrite_in_progress` | Whether a background AOF rewrite is running |
| `aof_enabled` | Process AOF enabled state |
| `aof_last_write_status` | Recent AOF write health |
| `rdb_last_bgsave_status` | Recent snapshot outcome |
| `aof_last_bgrewrite_status` | Recent AOF rewrite outcome |

**Do not confuse:** `rdb_bgsave_in_progress=1` is snapshot-writing status **while the server is running**; it does not mean Redis is loading RDB from disk at startup.

### 15.2. Why Can Startup Be Slow?

- Large dataset/append log.
- Too many incremental AOFs to replay or un-rewritten AOF files.
- Slow disk, throttled IOPS, virtualized/container I/O contention.
- Insufficient RAM, overly tight memory cgroup limits, swap, or OS OOM killer.
- Overhead initializing specialized module data or high-cardinality keys.
- Processing metadata and checking expired keys.
- After local loading finishes, replicas still need to sync with primary or cluster topology must stabilize.

Never "fix" slow Redis loading by blindly deleting AOFs or setting infinite timeouts. First measure data size, per-stage duration, RAM/IOPS, and desired durability.

## 16. Replicas and Redis Cluster: Local Load Is Not the Whole Story

Redis replication introduces another layer beyond persistence:

```text
Primary holds live dataset
         |
         | Replication / full sync / incremental sync
         v
Replica holds its copy
```

When a replica starts up:

1. It may read local persistence data if config/version allows.
2. It connects to the primary and synchronizes per replication mechanics.
3. When **full resynchronization** is required, the replica may receive the primary's dataset and replace its local state accordingly.
4. After sync, read-serving state depends on read-replica config, replication lag, and sync state.

**Never treat data freshly loaded from a replica's local RDB/AOF as final system state** while replication is underway.

### 16.1. Cluster Failover and Unreplicated Writes

Suppose primary P receives `SET k latest` and replies `OK`. Before replica R receives that update, P dies; R is promoted to primary. Even if P has a pristine AOF on its local drive, the live cluster may serve state from R **missing the newest change**.

Thus:

- **AOF/RDB solve single-node recovery.**
- **Replication/failover solve node-to-node state transfer and availability.**
- Both complement each other yet do not provide absolute strong consistency by default.

Workflows that cannot tolerate losing ACKed writes require appropriate authoritative sources, idempotency, replication verification, and reconciliation.

### 16.2. Redis Cluster and Database Numbers

Redis Cluster normally supports only logical database `0`, unlike standalone Redis which can use multiple logical databases when configured. Restoring a standalone backup into a cluster does not automatically preserve separate logical DB namespaces.

Redis Cluster design must account for slot distribution, key namespaces, replica topology, and restore compatibility. Redis successfully loading persistence files on startup **does not prove** cluster topology is ready to serve all slots.

## 17. Loading Order and Redis Data Types

Redis RDB/AOF restores supported datasets, not just Strings. Each data type has specific verification needs:

| Data Type | Post-Restart State to Verify |
| --- | --- |
| String and counters | Numeric values, TTLs, non-negative invariants |
| Hash | Fields/values, application schema compatibility |
| Set | Membership; never assume ordering |
| Sorted Set | Members and scores, score-range ordering |
| List | Element order, surviving item count |
| Streams | Entry IDs, fields/values, length, retention |
| Streams consumer groups | Cursor, PEL/pending state accuracy, ACKs |
| HyperLogLog/Bitmap/Bitfield | Approximation/bit states, rebuild sources if needed |
| JSON/Search/TimeSeries/Vector extensions | Module/distribution compatibility, indexes, schemas, rebuild times |

### 17.1. Streams After Restart

If Stream and consumer group metadata were durably persisted, Redis recovers them per persistence rules. However:

- Never assume a Stream entry was "processed" merely because Redis loaded cleanly.
- Workers may crash **after DB commit yet before `XACK`**, causing retries and requiring idempotency.
- If retention trimmed payloads before PEL recovery, reconcile against source records.
- `XREADGROUP ... >` does not automatically fetch old pending entries for consumers; use dedicated recovery logic.

This highlights: **recovering Redis data** differs from **recovering Java worker business progress**.

### 17.2. Pub/Sub Subscribers Are Not Reloaded

`SUBSCRIBE`/`SSUBSCRIBE` is connection-level subscription state. Restarting Redis does not "reload subscribers" from RDB/AOF. Java must reconnect and re-subscribe; any messages published while offline are missed.

### 17.3. Search Indexes and Specialized Data

When using Redis Search/JSON/Vector/Time Series:

1. Verify the restarted Redis distribution/version supports those data types/commands.
2. Confirm persistence files were restored into an environment with matching capabilities.
3. Check whether indexes need rebuilding or time to become ready after dataset loading.
4. Run representative client queries, not just `PING`.

Do not try to fix `unknown command FT.SEARCH` by tweaking RDB/AOF load order if the target server genuinely lacks Search capability.

## 18. Java: Readiness After Redis Restart

A Java/Spring Boot app can re-establish TCP connections rapidly while Redis is still loading the dataset, failing over, syncing replicas, or building indexes. A `PING` check is merely a **liveness signal**, not proof all business data has recovered.

### 18.1. Separate Liveness and Readiness

| Check | Question |
| --- | --- |
| TCP/connect | Can we connect to the endpoint? |
| `PING` | Does the server answer basic commands? |
| `INFO persistence` | Is it `loading` or reporting persistence errors? |
| `INFO replication` | Is node role right; is replica sync/lag acceptable? |
| Read representative keys/structures | Is required dataset accessible? |
| Check Search/Functions if required | Are indexes/functions/libraries ready? |
| Business readiness | Is it safe to take traffic/launch workers? |

**A key can be absent due to legitimate TTL expiration.** Therefore never rely solely on `GET key == null` as proof "Redis recovery failed"; define non-expiring readiness markers or representative baseline checks tailored to the architecture.

### 18.2. Java Example with Lettuce

The code below illustrates **reading status**, without mutating data or Redis files:

```java
import io.lettuce.core.RedisClient;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;

public final class RedisStartupInspection {
    public static void main(String[] args) {
        RedisClient client =
            RedisClient.create("redis://127.0.0.1:16379");
        try (StatefulRedisConnection<String, String> connection =
                 client.connect()) {
            RedisCommands<String, String> commands = connection.sync();

            String pong = commands.ping();
            String persistence = commands.info("persistence");
            String replication = commands.info("replication");

            System.out.println("PING=" + pong);
            System.out.println(persistence);
            System.out.println(replication);
        } finally {
            client.shutdown();
        }
    }
}
```

**Notes:**

- This assumes a Lettuce version exposing these APIs; verify against your actual dependencies.
- Reading `INFO` may require ACL permissions, and managed services may restrict it.
- Never parse `INFO` by substring-matching one line as an immutable contract; inspect key/value pairs per version.
- **Do not log entire config dumps containing sensitive info** in production.
- This snippet is not a production `HealthIndicator`; add timeouts, exception handling, TLS/ACL, topology awareness, and role semantics.

### 18.3. Illustrative Readiness Logic

```text
function redisApplicationReady():
    if cannotConnect:
        return NOT_READY

    info = readPersistenceInfoIfAuthorized()
    if info.loading == 1:
        return NOT_READY

    role = inspectRoleAndReplicationHealth()
    if roleNotAcceptableForWorkload:
        return NOT_READY

    if requiredIndexOrFunctionNotAvailable:
        return NOT_READY

    if requiredDataInvariantNotSatisfied:
        return NOT_READY

    return READY
```

If `INFO` is restricted, do not automatically declare the server READY. Use approved least-privilege health checks or real workload checks. With multiple Redis nodes, define readiness across the **endpoints/roles and shards the service needs**, not one arbitrary node.

### 18.4. Retries and Idempotency After Disconnection

Suppose Java calls:

```text
INCR order:counter
```

yet disconnects before receiving the reply. Redis may have processed `INCR` then crashed/restarted. When Java reconnects, it cannot be sure the command "didn't run" just because no `OK`/integer reply arrived. Blind retries risk double-incrementing.

Remediation:

1. Separate **UNKNOWN outcomes** from confirmed Redis error replies.
2. Use operation IDs and idempotency mechanisms for critical writes.
3. Reconcile post-restart state against authoritative business sources.
4. Cap retries with backoff and jitter to avoid piling load while Redis is `LOADING`.
5. For Redis Streams workers, inspect pending entries, consumer names/claims, and DB commits before `XACK`.

## 19. Monitoring: Proving Redis Finished Loading

Useful observability sources:

### 19.1. Redis Startup Logs

Logs can reveal:

- Persistence source paths/filenames used.
- Start and completion of RDB/AOF loading, plus load duration.
- Reading base/incremental AOFs or detecting manifests.
- Checksum, format, I/O, permission, or truncated AOF errors.
- Replication/sync steps when acting as a replica.

Exact log formats vary by version and deployment method. **Do not build brittle log-parsing scripts anchored to a single exact phrase without testing.**

### 19.2. INFO persistence

```bash
redis-cli INFO persistence
```

During or after startup, `INFO persistence` reflects `loading` and RDB/AOF status. If Redis is not yet accepting commands or limits commands while LOADING, rely on logs/service monitors.

### 19.3. INFO replication and Cluster

```bash
redis-cli INFO replication
redis-cli INFO server
redis-cli INFO memory
```

In Redis Cluster when permitted:

```bash
redis-cli CLUSTER INFO
redis-cli CLUSTER SHARDS
```

Older Redis versions may lack `CLUSTER SHARDS`. Managed services may return `NOPERM` or hide topology; that reflects endpoint privileges, not persistence corruption.

### 19.4. Metrics to Have

| Metric | Meaning |
| --- | --- |
| Startup load duration | Time from load start until ready to serve |
| Dataset keys and memory footprint | Scale of loaded data |
| RDB/AOF last status | Whether recent snapshot/rewrite/writes failed |
| AOF size and rewrite frequency | Signals bloated AOF causing I/O drag |
| Loading progress / errors | Slow loading vs. blocked by file errors |
| Redis restart count | Frequency of server restarts |
| Replica sync health/lag | How far local loaded data has synced |
| Java reconnect/readiness latency | When apps actually become READY |
| Data invariants drift | Keys/counts/Stream entries diverging from source |
| RPO verification | Expected-durable writes missing after recovery |

These metric names are **operational suggestions**, not guaranteed identical names in default Redis exporters.

## 20. Runbook When Restart Makes Data "Disappear"

Suppose Redis just started and Java APIs report a critical key missing. **Do not immediately "fix" Redis by overwriting new keys or wiping persistence.** Follow this workflow:

1. **Verify exact endpoint and logical DB**: dev/staging/prod, host/port, Cluster slot, credentials, DB number.
2. **Check role**: are you reading from a lagging replica or a newly promoted primary?
3. **Read startup config**: `appendonly`, `dir`, `dbfilename`, `appenddirname`, config files/volumes.
4. **Inspect logs**: which RDB/AOF source did Redis load, any errors/truncation/recovery messages?
5. **Check `INFO persistence` and memory**: has loading finished, any I/O or OOM errors?
6. **Check TTLs**: did the key expire while offline? Is the server clock accurate?
7. **Inspect AOF/RDB backups** on offline copies per runbook: when was snapshot taken, is AOF complete?
8. **Reconcile authoritative sources**: do DB/outbox/transaction logs hold newer records than recovered data?
9. **Scope data loss** and execute approved rebuild/replay strategies.
10. **Fix root causes**: fsync, volumes, backups, replication/failover, readiness, monitoring.

### 20.1. Incident: "AOF Enabled Yet Server Booted Empty"

Top suspects:

- AOF was enabled **after** data existed, yet initial AOF creation/write did not complete as expected.
- Redis booted with a different `dir`/`appenddirname`, or container lacked a volume mount.
- AOF/manifest files lacked expected active data.
- Files were deleted, renamed, or hit bad permissions.
- Wrong environment's volume was attached.
- Redis booted cleanly yet serves a different logical DB/slot/role than the app expects.

Never assume "Redis automatically falls back to RDB if AOF is insufficient". Check logs and data of the live version.

### 20.2. Incident: "Key Exists in RDB Yet Absent After Startup"

Ask:

1. Is AOF enabled and prioritized on load?
2. Did the key's TTL expire before startup?
3. Is the RDB you inspected the exact file/path Redis uses?
4. Did replica sync or key eviction/updates occur right after loading?
5. Does the key belong to a different logical DB/slot?

A manual RDB containing a key **does not prove** Redis loaded that RDB on startup.

## 21. Backup/Restore and Version Upgrades

**Persistence does not equal backup.** Redis can overwrite RDB snapshots or rewrite AOF on the same node; drive failures, human errors, or volume deletion wipe both live data and local persistence files.

A backup strategy requires:

- Consistent copies of snapshots/AOFs per supported procedures.
- Storage isolated from live nodes/volumes.
- Retention rules and readability verification.
- Periodic restore tests in an isolated environment.
- Documented version/module compatibility and RPO/RTO.
- Access controls, encryption, and backup file auditing.

### 21.1. Multi-Part AOF Needs Consistent Copies

Never copy only the newest `*.incr.aof` file and call it a full backup. An AOF set may need:

```text
active manifest
active base
active incremental file(s) per manifest
```

Copying files at staggered times during a rewrite and manifest switch produces an **inconsistent** file set. Use snapshot/backup mechanisms supported by Redis or your provider, then **restore-test**.

### 21.2. Cross-Version Compatibility

When upgrading/downgrading Redis:

- Check RDB/AOF format compatibility.
- Account for Redis 7+ multi-part AOF vs. older formats.
- Verify specialized modules/data types installed on target instances.
- Never downgrade and assume older builds read newer files without testing.
- Ensure rollback plans keep **pre-upgrade** backups and tested restore paths.

With managed Redis services, never manipulate persistence files on the host unless supported by the provider. Instead, use official snapshot/export/import mechanisms and verify with real workloads.

## 22. Common Misconceptions

| Misconception | Accurate Understanding |
| --- | --- |
| "Redis only runs in RAM so restarts always lose everything." | Redis can recover from RDB/AOF if configured and files are valid |
| "With RDB and AOF, Redis always loads `dump.rdb` then adds AOF." | When AOF is enabled, **valid AOF is usually prioritized** |
| "Base AOF `.rdb` is standalone `dump.rdb`." | It can be an **RDB preamble inside the AOF set** |
| "Manifest is just informational; load whatever file is newest." | Manifest dictates **active files and load order** |
| "You can delete old AOF files by timestamp." | Some files may still be needed for replay or rewrite recovery |
| "`BGREWRITEAOF` clears bad history and acts as a backup." | It compacts AOF representation, never replacing backups/DR |
| "`appendfsync everysec` guarantees losing at most 1 second." | Approximate practical behavior, not a hard SLA |
| "Client getting OK means data fsynced everywhere." | Reply, fsync, and replication are distinct milestones |
| "TTL pauses counting while server is off." | Deadlines continue advancing in real wall-clock time |
| "If a key is in RDB, it must appear after restart." | It may have expired or AOF may have been prioritized |
| "If AOF is corrupt, Redis auto-falls back to RDB." | Never assume; check version, logs, and recovery policies |
| "`redis-check-aof --fix` is always safe." | May truncate data; run only on approved copies |
| "`loading=1` means `BGSAVE` is running." | `loading` is **loading dataset**; `BGSAVE` is **writing snapshot** |
| "`PING` succeeding proves Redis is business-recovered." | Verify dataset, role, replication, indexes/readiness |
| "Replica has full local AOF so failover loses zero writes." | Replica may lack recent writes from primary |
| "Once Redis Streams load, all events are processed." | PEL/ACK and DB commits are application concerns |
| "Pub/Sub subscribers are saved in RDB." | Connections/subscriptions are not replayed |
| "`CONFIG SET` always survives restarts." | Verify live deployment config/files |
| "Large AOF files only consume disk space." | Replay, I/O, startup time, and RAM are affected too |
| "Successful Redis restart means no restore test needed." | Evidence-based data verification and RPO/RTO checks are required |

## 23. Self-Check Questions and Design Scenarios

1. Where does Redis store the live dataset serving requests? What roles do RDB and AOF play?
2. Which source does Redis choose when both RDB and AOF are enabled? Why?
3. How does "loading an RDB base inside AOF" differ from "loading standalone `dump.rdb`"?
4. What components make up Redis 7+ multi-part AOF? What is the manifest for?
5. In multi-part AOF, what is the base vs. incremental ordering?
6. Why must you not grab every `*.incr.aof` sorted by timestamp and replay them?
7. What does `BGREWRITEAOF` do? How are writes arriving during rewrite preserved?
8. Does `BGSAVE` make Redis switch startup priority to `dump.rdb` while AOF remains enabled?
9. Compare pros/cons of RDB-only, AOF-only, and both across recovery time, RPO, and disk I/O.
10. How do `appendfsync always`, `everysec`, and `no` differ? Why isn't `everysec` a hard SLA?
11. A key has `SET EX 60` at 09:00, and Redis restarts at 09:02. Should it reappear with a new 60s TTL?
12. An RDB holds a key, yet it's absent after restart. Name three causes besides "file corruption".
13. AOF is truncated at the tail during a power loss. What is `aof-load-truncated`'s role and data loss risk?
14. Why must `redis-check-aof --fix` be executed carefully on an offline copy?
15. While Redis reports `LOADING`, how should Java handle business requests?
16. How does `loading` differ from `rdb_bgsave_in_progress`?
17. If Redis has a valid AOF yet the application connects to the wrong node/DB, what symptoms appear?
18. A replica just restarted and is running a full sync. Does data loaded from its local file represent final primary state?
19. Why does a primary returning `OK` for `SET` not guarantee a promoted replica holds that write?
20. A Redis Streams consumer group recovers, yet a worker crashed after DB commit and before `XACK`. What mechanism does the worker need?
21. Why aren't Pub/Sub subscribers restored solely by RDB/AOF?
22. What should Java readiness verify beyond `PING`?
23. Design a safe RDB-only test demonstrating post-snapshot writes can be lost.
24. Design a multi-part AOF Docker test: measure before/after rewrite and verify load logs without editing files directly.
25. If a new container accidentally mounts an empty volume, in what order would you diagnose it?
26. A Redis Cluster has a large Search/Vector index: startup succeeds yet queries fail. What checks are needed?
27. Why is copying just one incremental AOF file insufficient as a backup?
28. When upgrading Redis, why test restore and rollback paths beforehand?
29. Draft a "slow Redis restart" runbook covering metrics, logs, IOPS, memory, AOF size, incremental counts, and replication.
30. Design RPO/RTO requirements for an order system, stating what Redis persistence covers vs. what needs a database/outbox.

**Key takeaway:** Redis startup data loading order begins from **actual persistence configuration and file state**, not an assumption that Redis reads every file on disk. When AOF is enabled and valid, Redis **prioritizes AOF** over standalone RDB; with **Redis 7+ multi-part AOF**, Redis follows the **manifest** to load **base first, then incrementals in exact order**. The base may be RDB-formatted yet still belongs to the AOF chain. TTLs are evaluated against real wall-clock deadlines; un-fsynced or unreplicated writes may not recover as apps expect. On failure, preserve files intact, inspect logs, verify config/volumes, reconcile data sources, and recover only via backed-up workflows. In Java, distinguish `LOADING`, role/replication, dataset readiness, and uncertain write outcomes; **never treat `PING` or a single `OK` reply as proof data is durable across all nodes**.
