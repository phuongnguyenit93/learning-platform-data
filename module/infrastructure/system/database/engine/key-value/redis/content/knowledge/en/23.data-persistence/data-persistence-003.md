# RDB Save Schedule and Write-Error Conditions in Redis

## 1. Objectives and Context

Redis is primarily an in-memory data store, yet RAM data can be lost when the process stops, the server fails, or power drops. **RDB (Redis Database snapshot)** is one mechanism Redis uses to persist data state to disk. Redis can create RDB snapshots manually or automatically based on **elapsed time and number of data changes**.

A critical operational question is: **if Redis is configured to create RDB snapshots but the latest save fails, what happens to write commands?** With the common default safeguard `stop-writes-on-bgsave-error yes`, Redis may **reject commands capable of modifying data** and return a `MISCONF` error to alert that durable saving is broken.

This lesson belongs to the **Data Persistence** chapter of the `DATABASE_ENGINE_KEY_VALUE_REDIS` module. It connects RDB to cache operations, transactions, replication, clustering, Java clients, and performance diagnostics.

After this lesson, you will be able to:

1. Explain what an RDB snapshot is, when a snapshot starts, and which data ends up inside it.
2. Write and interpret `save <seconds> <changes>` rules, including multiple rules and `save ""`.
3. Distinguish `SAVE`, `BGSAVE`, `BGSAVE SCHEDULE`, `LASTSAVE`, and `INFO persistence`.
4. Identify causes of RDB save failures: full disk, bad permissions, `fork()` errors, insufficient memory, or filesystem errors.
5. Understand when Redis returns `MISCONF` and why you **should not hastily disable `stop-writes-on-bgsave-error`** to "fix" production.
6. Read metrics and logs to determine whether a snapshot succeeded, is running, is scheduled, or failed.
7. Build incident runbooks and safe Java monitoring.
8. Distinguish RDB from AOF, replication, and backups, while stating RPO/RTO limits.

> **Safety rule:** any `CONFIG SET`, `CONFIG REWRITE`, `SAVE`, `BGSAVE`, or permission/disk changes in this lesson must be evaluated against operational authority. Never run commands that break persistence, disable write protection, or delete RDB files on production Redis just to reproduce errors.

## 2. Where Does Redis Store Data and What Role Does RDB Play?

To answer queries rapidly, Redis operates primarily on data in RAM. Persistence mechanisms allow a data state to be saved on disk for recovery on restart.

```text
                     Java Application
                          |
                      SET / HSET /
                    ZADD / XADD ...
                          |
                          v
                  +----------------+
                  | Redis in-memory|
                  | current dataset|
                  +----------------+
                          |
         save rules or manual BGSAVE
                          |
                          v
                  Fork child process
                          |
                Snapshot state at
                    fork time
                          |
                          v
               Temporary RDB on disk
                          |
                   Write completes
                          |
                          v
            Replace old RDB with new RDB
```

An RDB file is usually named like `dump.rdb`, depending on `dbfilename` and `dir` settings. It represents **a point-in-time snapshot of data**. It is not a log recording every individual change written after the snapshot.

### 2.1. Do Writes After BGSAVE Starts Enter the Newly Created File?

Fundamentally, **no**: RDB is built from the dataset state when the snapshot begins, relying on `fork()` and copy-on-write. The Redis parent continues accepting commands and may mutate data, while the child writes the snapshot state it sees.

Example:

```text
10:00:00  SET account:balance 100
10:00:05  BGSAVE starts, child holds snapshot balance=100
10:00:06  SET account:balance 150  (parent updated RAM)
10:00:11  BGSAVE succeeds

RDB file from this BGSAVE:
   account:balance = 100

Live Redis in RAM:
   account:balance = 150
```

If Redis crashes right after 10:00:11 and recovers solely from the newly created RDB, the update `150` can be lost. **A `SET` returning OK does not mean that data is inside the RDB.**

### 2.2. A Snapshot Does Not Mean Data Cannot Be Lost

RDB enables recovering to a successfully saved state. However, it does not persist every mutation instantaneously, so changes **after the latest snapshot** can be lost when an incident happens.

In business requirements, distinguish:

- **RPO (Recovery Point Objective):** maximum time/amount of data loss acceptable.
- **RTO (Recovery Time Objective):** how long service restoration is allowed to take.
- **Persistence:** the mechanism by which data is written to storage media.
- **Backup:** a recoverable copy in an appropriate location/format, isolated from source system risks.
- **Replication:** data copies across Redis instances; does not guarantee zero loss of ACKed writes during asynchronous failover.

RDB is part of a durability strategy; it **does not automatically replace** AOF, backups, replication, or rehearsed recovery procedures.

## 3. Configuring Automatic Schedules with save

In `redis.conf`, RDB configuration syntax is typically:

```conf
save <seconds> <changes>
```

Each rule has two conditions that must be met **simultaneously**:

1. At least `seconds` seconds have elapsed since the relevant save checkpoint.
2. At least `changes` data modifications tracked by Redis have occurred.

When **multiple rules exist**, only **one rule** needs to satisfy both conditions for Redis to attempt starting an automatic save, if the environment and process state allow.

### 3.1. Example of Three Common Rules

Common illustrative configuration in modern Redis versions:

```conf
save 3600 1
save 300 100
save 60 10000
```

This can be read as:

| Rule | Minimum Time | Minimum Changes | Meaning |
| --- | ---: | ---: | --- |
| `save 3600 1` | 3,600 seconds (1 hour) | 1 | After about one hour, if data changed, eligible to save |
| `save 300 100` | 300 seconds (5 minutes) | 100 | After about five minutes, if at least 100 changes occurred |
| `save 60 10000` | 60 seconds (1 minute) | 10,000 | After about one minute, if change volume is very high |

These rules have an **OR** relationship:

```text
Auto-save if:
    (elapsed >= 3600  AND changes >= 1)
 OR (elapsed >= 300   AND changes >= 100)
 OR (elapsed >= 60    AND changes >= 10000)

and Redis can start BGSAVE
in its current operational state.
```

This is an **example configuration**, not an assertion that every Redis build, container image, and managed service shares identical defaults. Always read effective values from the live instance.

### 3.2. "Changes" Does Not Mean Distinct Keys

`changes` is the count of data modifications tracked by Redis, **not necessarily the count of distinct keys**.

Example:

```redis
INCR demo:rdb:counter
INCR demo:rdb:counter
INCR demo:rdb:counter
```

These commands increment the change count even though they affect only **one key**. Thus, do not interpret `save 300 100` as "if 100 distinct keys are modified".

Nor should you assume 100 requests sent to Redis create 100 changes: read-only commands or operations that do not alter the dataset are not counted equivalently to mutations.

### 3.3. Conditional Schedule Is Not an Exact-Time Snapshot Clock

`save 300 100` **does not** mean Redis takes a snapshot right at 00:00, 00:05, 00:10; much less does it guarantee a snapshot finishes within 300 seconds of the last write.

Redis evaluates conditions in its server event loop. Actual timing can be affected by:

- Insufficient change count.
- Redis already running an RDB save or another persistence task.
- Inability to `fork()` due to resource shortages.
- Slow disk, congested I/O, or slow snapshot creation.
- Previous RDB save errors and retry scheduling.
- Redis version and persistence management settings.

**Save rules establish eligibility to attempt a snapshot**, not a save latency SLA or an absolute RPO cap.

## 4. Schedule Exercise: Calculating When BGSAVE Can Run

Suppose a successful snapshot just completed at 12:00:00, and the config has only:

```conf
save 300 100
```

Across illustrative events:

| Time | Changes Since Tracking Point | 300 Seconds Elapsed? | Both Conditions Met? |
| --- | ---: | --- | --- |
| 12:02:00 | 500 | Not yet | No |
| 12:04:59 | 600 | Not yet | No |
| 12:05:01 | 50 | Yes | No |
| 12:05:10 | 120 | Yes | Yes; Redis can start BGSAVE |

The table shows **independent observation scenarios**, not a monotonically increasing counter sequence simulating exact runtime behavior. The goal is separating the two conditions.

### 4.1. With Multiple Rules, Whichever Triggers First Applies

If config also includes:

```conf
save 60 10000
save 300 100
```

and the application performs 20,000 changes in 30 seconds, `save 60 10000` has **not yet met its time condition**. Once past 60 seconds with enough changes, Redis can launch a snapshot without waiting for the 300-second mark.

Conversely, a low-write application might miss the larger thresholds and only become eligible under `save 3600 1` at the 1-hour mark.

### 4.2. Do Not Deduce RPO Directly from the Shortest Rule

If `save 60 10000` is configured, there is no basis to claim "at most 60 seconds of data lost". Under light traffic, Redis may stay under 10,000 changes and not create a snapshot for hours, unless another rule fires or manual BGSAVE runs.

Furthermore, a snapshot can take seconds/minutes and can still fail. RPO must be defined and measured using **successful snapshot timestamps, AOF schedules, and real crash scenarios**.

## 5. Checking Effective RDB Configuration

Do not guess which `redis.conf` Redis uses, especially with containers, Kubernetes, or managed Redis. Read live state via:

```redis
CONFIG GET save
CONFIG GET stop-writes-on-bgsave-error
CONFIG GET dir
CONFIG GET dbfilename
CONFIG GET appendonly
```

These commands may require admin Redis ACLs; some managed services restrict viewing or editing configuration.

### 5.1. Interpreting CONFIG GET save

Example configuration output:

```text
save
3600 1 300 100 60 10000
```

This means three condition pairs. The return format may be a flat name/string pair in RESP2 or a map structure in RESP3.

If an empty string returns for `save`, there are no **automatic time/change-based** RDB snapshot rules. This **does not mean** manual `BGSAVE` is forbidden, nor does it mean Redis lacks AOF.

### 5.2. Runtime Config Changes vs. Persisting to File

On an instance you are authorized to administer, runtime config can be changed via:

```redis
CONFIG SET save "300 100 60 10000"
```

This is a syntax example, **not a required step** in this lesson, and must never be run on production without planning and authorization.

`CONFIG SET` changes the **running** config, but does not necessarily update the config file used after a restart. Redis provides:

```redis
CONFIG REWRITE
```

to rewrite the active configuration file when the server started from a suitable file. In orchestrated environments, source config may live in Helm/ConfigMaps/manifests rather than a local file; do not rely on `CONFIG REWRITE` to bypass standard configuration management.

### 5.3. Disabling the RDB Schedule with save ""

Configuration:

```conf
save ""
```

disables the **automatic RDB snapshot schedule** based on change thresholds. This may fit if AOF or another persistence mechanism is chosen and risks are understood.

**Warning:** do not use `save ""` as a quick "fix" when disk fails without another durable strategy. Without AOF or other persistence, Redis continues accepting writes yet **creates no new recovery points** via RDB schedules.

## 6. How Do SAVE, BGSAVE, and BGSAVE SCHEDULE Differ?

Redis provides distinct commands to request snapshots.

| Command | Execution | Typical Scenario | Risks / Notes |
| --- | --- | --- | --- |
| `SAVE` | **Synchronous** save; Redis blocks serving other commands during write | Small labs or tightly controlled maintenance | Can cause major service disruption |
| `BGSAVE` | Spawns child to write RDB; parent keeps accepting commands | Manual snapshots, post-fix verification | Needs `fork()`, RAM/COW, I/O; "started" reply is not success |
| `BGSAVE SCHEDULE` | Requests queuing BGSAVE when an AOF rewrite is active | When BGSAVE cannot start immediately due to AOF rewrite | "Scheduled" is not completed; monitor status |
| `LASTSAVE` | Returns timestamp of latest **successful** DB save | Comparing before/after BGSAVE | Does not show how many writes occurred afterward |
| `INFO persistence` | Returns detailed persistence status | Monitoring and diagnostics | Single metrics do not replace logs and disk checks |

### 6.1. What Does BGSAVE Return?

```redis
BGSAVE
```

If launched successfully, Redis typically replies with something like:

```text
Background saving started
```

That is **started**, not confirmation that RDB finished writing cleanly.

If another background save is running, the command may return an error. If an AOF rewrite is running, `BGSAVE` may be rejected because Redis avoids concurrent heavy persistence tasks.

### 6.2. BGSAVE SCHEDULE

```redis
BGSAVE SCHEDULE
```

When an AOF rewrite is underway, Redis can accept the request and reply:

```text
Background saving scheduled
```

You must then monitor `INFO persistence` to see when the snapshot actually starts and finishes. `SCHEDULE` does not guarantee BGSAVE will succeed and is not a way around `fork()` errors, full disks, or bad permissions.

### 6.3. Should SAVE Be Used in Production?

Normally **do not** run `SAVE` directly on Redis serving live traffic, as it blocks all other commands throughout the write duration. On large datasets, it can trigger widespread timeouts.

Prefer `BGSAVE` inside controlled workflows, while still checking resources, latency, and AOF rewrite status. Do not mistake "background" for "zero cost": `fork()`, copy-on-write, and file writes still consume CPU/RAM/I/O.

## 7. How Does BGSAVE Work Internally?

Simplified workflow:

```text
                 Redis parent (serving clients)
                           |
                    starts BGSAVE
                           |
                         fork()
                      /          \
                     v            v
                Parent          Child
            continues writes     sees data at
                to RAM            fork time
                     |            |
                Page COW      writes temp RDB file
                     |            |
                     |          fsync/close file
                     |            |
                     |         replaces old RDB
                     |            |
                     +------<- child result
                           |
                  updates INFO persistence
```

The child writes snapshot contents to a temporary file and, upon success, replaces the old RDB safely per Redis mechanics. The parent keeps updating the dataset in RAM.

### 7.1. Copy-on-Write and Memory

On OSes supporting `fork()`, parent and child initially share memory pages; when the parent modifies data while the child writes, the OS may copy modified pages (**copy-on-write — COW**).

Consequences:

- Large datasets can make `fork()` slow and cause brief latency spikes.
- High write rates during BGSAVE can increase COW memory usage.
- Servers near RAM limits may lack sufficient resources.
- Linux kernel overcommit and container environments can affect fork capability.
- RDB succeeding does not mean it should run overly frequently.

`INFO persistence` exposes `rdb_last_cow_size` to inspect COW memory from the prior BGSAVE, depending on version support.

### 7.2. Where Is the RDB File Located?

Check:

```redis
CONFIG GET dir
CONFIG GET dbfilename
```

For instance, if:

```text
dir        = /var/lib/redis
dbfilename = dump.rdb
```

then the target file is typically `/var/lib/redis/dump.rdb`. Always verify the actual path against config, permissions, and volume mounts. Container paths can differ from host paths.

**Do not delete or move production RDB files while Redis is running** without a backup/restore workflow and data protection plan.

### 7.3. BGSAVE Does Not Inherently Halt All of Redis

The parent keeps serving clients, yet there remain:
- Delay at `fork()` time.
- Memory pressure from COW.
- Elevated disk I/O impacting other services sharing the volume.
- CPU cost for compression/serialization.
- Contention when AOF rewrites or backups run concurrently.

Therefore, RDB schedules should be designed alongside capacity planning rather than just lowering `seconds`.

## 8. Confirming That a BGSAVE Finished Successfully

Three key signals:

```redis
LASTSAVE
INFO persistence
CONFIG GET save
```

### 8.1. LASTSAVE

`LASTSAVE` returns the **Unix timestamp** when Redis last saved the DB successfully. Use it to track:

1. Record the initial timestamp.
2. Invoke `BGSAVE`.
3. Monitor BGSAVE status.
4. Re-read `LASTSAVE` after `rdb_bgsave_in_progress = 0`.
5. Verify `rdb_last_bgsave_status = ok` and a matching timestamp.

Note `LASTSAVE` has **one-second** resolution. If two snapshots finish within the same second, the timestamp may not visibly advance; **never** rely on a single timestamp comparison as absolute proof in tests.

### 8.2. INFO persistence Fields

```redis
INFO persistence
```

Useful fields:

| Field | Meaning | Interpretation |
| --- | --- | --- |
| `rdb_bgsave_in_progress` | Is BGSAVE running | `1` running, `0` idle |
| `rdb_last_bgsave_status` | Status of latest BGSAVE | `ok` or `err` |
| `rdb_last_save_time` | Last successful save time (epoch) | Gauge snapshot age |
| `rdb_changes_since_last_save` | Dataset changes tracked since last save point | Used with `save` schedule, not distinct key count |
| `rdb_last_bgsave_time_sec` | Duration of prior BGSAVE, seconds | Assess performance |
| `rdb_current_bgsave_time_sec` | Duration of active BGSAVE, if running | Detect long-running BGSAVE |
| `rdb_last_cow_size` | COW memory of prior save, bytes | RAM pressure during snapshots |
| `aof_enabled` | Is AOF enabled | No AOF if `0`; check other settings too |
| `aof_rewrite_in_progress` | Is AOF rewrite running | Explains some waiting BGSAVE states |
| `aof_last_write_status` | Any error on latest AOF write | Separate AOF errors from RDB errors |

Field names or presence may vary by version; only use fields the server actually returns, and inspect logs if status is abnormal.

### 8.3. "Not Running" Does Not Mean "Succeeded"

`rdb_bgsave_in_progress:0` merely means **no BGSAVE is running at the instant observed**. This could be because:

- Trigger conditions were not yet met.
- A snapshot just succeeded.
- A snapshot just failed.
- Automatic schedule is disabled.
- The command was rejected before spawning a child.

Combine `rdb_last_bgsave_status`, `rdb_last_save_time`, `save` configuration, and logs to draw accurate conclusions.

### 8.4. Do Not Look Only at ok

`rdb_last_bgsave_status:ok` might reflect a save from **long ago**. If the latest snapshot is too stale relative to RPO requirements, risk remains even though status is not `err`.

Monitor:
- `age_seconds = now - rdb_last_save_time`.
- Last change time/dirty state.
- `save` and AOF configuration.
- Consecutive error count.
- Data volume and change rate.

## 9. When RDB Saving Fails: What Happens to Write Commands?

This is the second core focus of the lesson.

If Redis is configured to save RDBs and has `stop-writes-on-bgsave-error yes`, when a background snapshot fails under the corresponding protection rules, Redis can **reject commands that may modify the dataset**.

Common error message:

```text
MISCONF Redis is configured to save RDB snapshots,
but it's currently unable to persist to disk.
Commands that may modify the data set are disabled,
because this instance is configured to report errors
during writes if RDB snapshotting fails
(stop-writes-on-bgsave-error option).
```

This is a **protective error**, not Redis suddenly "forgetting passwords" or key type mismatches.

### 9.1. Why Does Redis Choose to Block Writes?

If Redis continued accepting millions of in-RAM writes despite being unable to save RDBs, organizations could falsely believe data was protected. Redis chooses to **fail closed on write operations** per configured policy so operators quickly notice persistence failures.

This trades off:
- Increasing visibility of data loss risk.
- Potentially causing write APIs to return errors, reducing availability.

Deciding whether to enable/disable this mechanism must rest on **data criticality and operational plans**, not simply wanting dashboards to "stop showing red".

### 9.2. Operations Affected

When the RDB write-blocking condition is active:

| Command/Operation | Expectation |
| --- | --- |
| `SET cache:key value` | Can be rejected with `MISCONF` |
| `HSET order:42 status PAID` | Can be rejected |
| `INCR counters:views` | Can be rejected |
| `XADD stream:* ...` | Can be rejected |
| `ZADD ranking ...` | Can be rejected |
| `GET cache:key` | Usually remains readable |
| `HGET order:42 status` | Usually remains readable |
| `PING` | Usually still served for connection checks |
| `INFO persistence` | Used for diagnostics, if ACLs permit |

Redis protects by whether commands may mutate the dataset; do not test just `SET` and assume every command behaves identically, especially complex commands, modules, or Lua scripts. Verify against your version and business commands.

### 9.3. RDB Errors Differ from AOF Errors

Redis can also return `MISCONF` if **AOF writing** fails. However:

- `rdb_last_bgsave_status:err` suggests an RDB snapshot failure.
- `aof_last_write_status:err` suggests an append-only file write error.
- `stop-writes-on-bgsave-error` applies specifically to **RDB snapshot errors**, not directly disabling/altering AOF write error behavior.

Do not classify every `MISCONF` as "RDB disk full"; read the full message, `INFO persistence`, and logs.

## 10. Typical Causes of BGSAVE Failures

| Cause | Symptoms | How to Check |
| --- | --- | --- |
| Disk full | `No space left on device`, temp file creation fails | Filesystem space where Redis writes RDB |
| Wrong permissions | `Permission denied` | Redis user permissions on directory and target file |
| Read-only filesystem | `Read-only file system` error | Mount options, volume state, storage incidents |
| `fork()` failure | `Can't save in background: fork...` or low-RAM logs | RAM, swap, process limits, overcommit |
| OOM due to COW | Heavy BGSAVE, OOM killer/process terminated | Memory RSS, COW, container limits, OOM events |
| Disk or I/O error | `Input/output error`, write/rename fails | Kernel/storage logs, volume health |
| Directory missing | Cannot create temp RDB | `CONFIG GET dir`, mount paths |
| Persistence contention | AOF rewrite active, BGSAVE not yet started | `aof_rewrite_in_progress`, logs |
| Container write permission mismatch | Process UID/GID cannot write to volume | Mount ownership, security context |

Do not hastily raise memory or re-run BGSAVE repeatedly before confirming the cause. Repeated forks can starve Redis of RAM, spike latency, and prolong incidents.

### 10.1. Full Disk and Directory Permissions

Redis needs to create a temporary RDB file in the save directory, then replace the target file. Thus, not just `dump.rdb` must be valid; the **containing directory** also needs write permissions, disk space, and rename ability.

Read configuration:

```redis
CONFIG GET dir
CONFIG GET dbfilename
```

Authorized OS operators should then inspect the filesystem. Never delete files or adjust permissions arbitrarily from a Java application.

### 10.2. fork, Linux Memory Overcommit, and Containers

BGSAVE requires creating a child process. A Linux system low on memory or with strict memory overcommit settings can fail `fork()`. Redis documentation recommends `vm.overcommit_memory = 1` in suitable Linux environments.

However, this is a **system-wide kernel configuration**. Do not treat enabling overcommit as fixing everything; check container/cgroup RAM limits, Redis data volume, COW pages, and actual OOM behavior. Kernel changes require infrastructure team approval and processes.

### 10.3. AOF Rewrite Is Not an RDB Error

If Redis reports an active AOF rewrite, BGSAVE may simply be **deferred because background persistence resources are busy**, rather than having an RDB disk write failure.

Check:

```redis
INFO persistence
```

Observe `aof_rewrite_in_progress` and `rdb_bgsave_in_progress`. When appropriate, `BGSAVE SCHEDULE` queues saving after the rewrite. **Distinguish "busy" errors from "save ran and failed" errors.**

## 11. Explaining stop-writes-on-bgsave-error

Configuration:

```conf
stop-writes-on-bgsave-error yes
```

puts Redis into protective mode when the RDB mechanism encounters save errors. In common Redis OSS configs, `yes` is default; verify on your live instance via:

```redis
CONFIG GET stop-writes-on-bgsave-error
```

### 11.1. Step-by-Step Failure Scenario

```text
1. Redis is configured for scheduled RDB snapshots.
2. Dataset changes satisfy a save condition.
3. Redis attempts to run BGSAVE.
4. BGSAVE fails (e.g., disk full).
5. INFO persistence:
      rdb_last_bgsave_status:err
6. stop-writes-on-bgsave-error = yes
7. Clients calling SET/HSET/INCR... receive MISCONF.
8. Clients calling GET/INFO can still read for diagnostics.
```

Once the root error is resolved, run a successful snapshot under controlled procedures. Redis can **automatically re-allow writes** once it observes RDB saving has recovered.

### 11.2. Can It Be Changed to no?

The option exists:

```conf
stop-writes-on-bgsave-error no
```

and can be toggled at runtime by authorized personnel when supported by the version/deployment. However, this is a **risk decision**, not a root-cause fix:

- Redis continues accepting writes into RAM.
- RDB may still **fail to save**.
- New changes can be **completely lost** if the machine fails before a valid snapshot occurs.
- Applications no longer receive the `MISCONF` alert signal for that RDB failure.
- If AOF is broken, this switch does not fix AOF.

**Disabling protection just to stop API errors is not recommended.** Only consider it with solid observability, reliable backup/AOF/data-recreation sources, and data owners accepting the risk.

### 11.3. Nature of Temporary Changes

If a system holds only **fully rebuildable caches** from a database, you might prioritize availability over cache durability. Conversely, if Redis holds order state, transactions, or critical queues, disabling protection when RDB fails can increase loss.

Even with identical Redis commands, the **business value of the data** can lead two services to pick different policies.

### 11.4. What If save "" Is Set?

With no automatic RDB schedule and data protected by AOF or other means, write blocking triggered by **scheduled `save` RDB snapshot failures** may not apply as when RDB is enabled. Do not use this as a trick to bypass incidents: fully verify AOF settings and persistence objectives.

## 12. Runbook: Handling MISCONF Caused by RDB Errors

**Goal:** restore snapshot capability and write availability without destroying recoverable data.

### Step 1. Determine Scope and Impact

- Which instance reports `MISCONF`? Standalone, primary, replica, which Redis Cluster shard?
- How many APIs are receiving write errors?
- Do `GET`/`INFO` still respond?
- Is in-RAM data still serving reads?
- Does Redis have AOF or only RDB?
- Are suitable backups/replicas available?
- Since when has no snapshot succeeded?

Do not rush to restart Redis: if recent data exists only in RAM while snapshot/AOF is broken, restarting can wipe unpersisted data.

### Step 2. Collect **Read-Only** Evidence

```redis
INFO persistence
LASTSAVE
CONFIG GET save
CONFIG GET stop-writes-on-bgsave-error
CONFIG GET dir
CONFIG GET dbfilename
CONFIG GET appendonly
```

Record `rdb_last_bgsave_status`, `rdb_last_save_time`, `rdb_bgsave_in_progress`, and `aof_last_write_status`. These facts separate RDB corruption, AOF failures, or other faults.

### Step 3. Inspect Redis Logs and OS State

Look for messages such as:

```text
Failed opening the temp RDB file ...
Permission denied
No space left on device
Can't save in background: fork ...
Read-only file system
Background saving terminated with error
```

Logs are **investigative evidence**, not commands to copy-paste and run. Check filesystem, volume capacity, UID/GID permissions, kernel/OOM state, and containers. Never delete old RDB, AOF, or unverified backups.

### Step 4. Fix the **Root Cause**

Examples:

- Expand or resolve disk full on the exact volume.
- Fix directory write permissions per operational processes.
- Fix read-only mount or storage I/O faults.
- Allocate sufficient memory; check overcommit/cgroup and COW pressure.
- Wait for/resolve valid AOF rewrites before requesting snapshots.
- Adjust snapshot schedules/load if `fork` and COW continually strain resources.

No single Redis command cures all OS-level failure causes.

### Step 5. Request a Controlled Snapshot

If the environment allows and no conflicting persistence task blocks it:

```redis
BGSAVE
```

If AOF rewrite is active and queuing is allowed:

```redis
BGSAVE SCHEDULE
```

**Do not loop indefinitely.** BGSAVE returning "started" or "scheduled" does not mean data saved successfully.

### Step 6. Verify Results and Write Recovery

```redis
INFO persistence
LASTSAVE
```

Check:

- `rdb_bgsave_in_progress:0` once finished.
- `rdb_last_bgsave_status:ok`.
- `rdb_last_save_time` matches the recent save.
- Logs show no more RDB write errors.
- Storage space/permissions are resolved.
- Test a write **on an authorized test key**, avoiding sensitive business data.
- Write APIs resume normally without `MISCONF`.

If errors remain, continue investigating or escalate per incident process; never declare success just because `BGSAVE` returned started.

### Step 7. Reconcile and Prevent Recurrence

After recovery, reconcile rejected requests, timed-out transactions, or uncertain writes. When clients retry, ensure idempotency to avoid duplicate writes.

Configure alerts for snapshot age, `rdb_last_bgsave_status`, COW RAM, disk space, BGSAVE duration, and write errors. Update runbooks aligned with your organization's AOF/replication/backup setup.

## 13. Do Not Use Dangerous Actions to Test Errors in Production

Practices **never to perform** on shared Redis:

- Deliberately filling volumes to make BGSAVE fail.
- Running `chmod` or `chown` wrongly on data directories to trigger permission denied.
- Disabling `stop-writes-on-bgsave-error` just to see if Redis keeps accepting writes.
- Running `CONFIG SET save ""` and restarting to "prove" data loss.
- Running `SAVE` on large live datasets.
- Deleting live `dump.rdb` or active AOF files.
- Invoking `DEBUG SEGFAULT`/killing production processes.
- Running resharding/failover just to test a small scenario.

**Safe alternative:** use an isolated lab Redis or infra-controlled fault-injection tests; unit test `MISCONF`-handling logic with stubs, then run read-only status integration tests on valid instances.

## 14. RDB Schedules in Redis Cluster and Replication

### 14.1. Each Node Has Independent Persistence State

In Redis Cluster, data is partitioned across multiple primaries and replicas. No single RDB file represents an atomic state of the **entire cluster**.

Example:

```text
Redis Cluster:
   Primary A (partial slots) -> RDB A, lastsave A
   Primary B (partial slots) -> RDB B, lastsave B
   Primary C (partial slots) -> RDB C, lastsave C

   Replica A -> RDB/persistence per replica config
   Replica B -> RDB/persistence per replica config
   Replica C -> RDB/persistence per replica config
```

If `INFO persistence` on A reports `ok`, that does not prove B and C saved cleanly.

### 14.2. Replication Does Not Replace Snapshots

Redis replication is normally **asynchronous**. If a primary accepts a write, replies success, and dies before the replica receives/stores it, failover can lose the newest writes.

`WAIT` can wait for replicas to acknowledge receiving data under set conditions, yet **does not turn Redis into a fully synchronous system**. Evaluate durability and consistency per application, not just replica count.

### 14.3. BGSAVE and Full Synchronization

In certain replication workflows, Redis may need an RDB snapshot or related mechanism to ship data during replica full syncs. `fork()`, memory, or disk errors can disrupt replica synchronization as well, not only RDB backups.

### 14.4. Cluster Backups Need Orchestration

If you want to restore an entire cluster at a consistent point, randomly collecting RDB files from nodes at staggered times can leave cross-shard inconsistencies. You need a backup strategy tailored to topology, data, and application, backed by restore drills.

## 15. RDB vs. AOF: Choosing by RPO/RTO

Redis's two primary persistence mechanisms:

| Characteristic | RDB | AOF |
| --- | --- | --- |
| Data format | Binary snapshot of dataset | Log of mutating operations, rewritable |
| Frequency | Per `save` rules or manual BGSAVE/SAVE | Per append/fsync policy |
| Crash loss scope | Potentially since latest snapshot | Depends on `appendfsync` and system state |
| Restart | Often fast snapshot load with compact file | Replays log; newer Redis supports multi-part AOF/RDB preamble |
| Size | Point-in-time state snapshot | Log can grow large before rewrite |
| Runtime cost | `fork()`, COW, snapshot I/O | Continuous writes, fsync, rewrites |
| Failure signal | `rdb_last_bgsave_status`, `MISCONF` via RDB guard | `aof_last_write_status` and AOF write errors |
| Guarantees exactly-once? | No | No |

### 15.1. appendfsync everysec Is Not an "Absolute Zero-Loss Guarantee"

If AOF is enabled with `appendfsync everysec`, Redis attempts to sync to disk periodically. Power/process crashes can still lose un-fsynced changes. Never equate "written to AOF buffer" with "durably stored on media".

### 15.2. When Both RDB and AOF Are Enabled

Redis can use AOF to recover on restart because it usually holds fresher data than RDB, per version/deployment rules. Still, monitor **both** mechanisms instead of treating `rdb_last_bgsave_status:ok` alone as safety proof.

### 15.3. An Old Snapshot Is Not Necessarily an Incident If RDB Isn't Primary

If an instance uses AOF-only or acts as a rebuildable cache, "no new RDB every minute" may match design. Monitoring systems must understand each node's persistence policy to avoid false alarms.

### 15.4. RDB Does Not Replace Offsite Backups

If the disk/volume holding Redis fails, the RDB file on that same volume can be lost. If an operator accidentally deletes keys and BGSAVE captures the post-deletion state, the new RDB reflects the deleted data.

Maintain controlled copies, retention, and independent restore capabilities. Protect backups with permissions, appropriate encryption, and recoverability tests.

## 16. Monitoring RDB Health via Java/Jedis

Java applications should **observe** persistence, not alter RDB settings or invoke `BGSAVE` inside every HTTP request.

Jedis example, assuming the project has the dependency and connects to a lab Redis allowing `INFO persistence`:

```java
import redis.clients.jedis.Jedis;

import java.time.Instant;
import java.util.HashMap;
import java.util.Map;

public final class RedisRdbHealthProbe {
    private static Map<String, String> parseInfo(String text) {
        Map<String, String> metrics = new HashMap<>();
        for (String line : text.split("\\r?\\n")) {
            if (line.isEmpty() || line.startsWith("#")) {
                continue;
            }
            int sep = line.indexOf(':');
            if (sep > 0) {
                metrics.put(line.substring(0, sep), line.substring(sep + 1));
            }
        }
        return metrics;
    }

    private static long parseLong(
            Map<String, String> info, String key, long fallback) {
        try {
            return Long.parseLong(info.get(key));
        } catch (RuntimeException error) {
            return fallback;
        }
    }

    public static void main(String[] args) {
        try (Jedis jedis = new Jedis("localhost", 6379)) {
            Map<String, String> p = parseInfo(jedis.info("persistence"));

            String status = p.getOrDefault("rdb_last_bgsave_status", "unknown");
            long lastSave = parseLong(p, "rdb_last_save_time", -1);
            long ageSeconds = lastSave >= 0
                ? Math.max(0, Instant.now().getEpochSecond() - lastSave)
                : -1;

            System.out.println("RDB status      = " + status);
            System.out.println("Last save age   = " + ageSeconds);
            System.out.println(
                "BGSAVE active   = " + p.getOrDefault(
                    "rdb_bgsave_in_progress", "unknown"));
            System.out.println(
                "Changes pending = " + p.getOrDefault(
                    "rdb_changes_since_last_save", "unknown"));
            System.out.println(
                "AOF write       = " + p.getOrDefault(
                    "aof_last_write_status", "unknown"));
        }
    }
}
```

### 16.1. Why Does the Probe Need Configuration Context?

If `save ""` and AOF is enabled, an old snapshot age is not necessarily an incident. Observability layers should read `CONFIG GET save` when permitted, or read deployment config metadata, to set sensible alert thresholds.

A context-blind probe setting "RDB age > 60 seconds is DOWN" can flood **false positives**.

### 16.2. Do Not Run INFO on Every HTTP Request

In production, collect metrics at sensible intervals, e.g., an exporter/agent every few dozen seconds, feeding dashboards. `INFO` is lightweight compared to writing RDBs, yet calling it on every request is unnecessary.

### 16.3. Distinguish Status from Business Outcome

If a service writing `SET` receives `MISCONF`, return an appropriate error—do not translate it to `200 OK`. If a request may have been sent yet lost its reply, address idempotency and reconciliation on retry. RDB metrics help diagnose causes; they do not prove each write committed to data sources outside Redis.

### 16.4. Redis Cluster Requires Inspecting Every Primary

The snippet above connects one `Jedis` to one instance, reflecting only **that node**. In Cluster mode, monitoring must collect `INFO persistence` from all observed primaries/replicas rather than treating the first node as representative of the entire cluster.

## 17. Designing Multi-Condition Alerting

A persistence dashboard should track:

- `rdb_last_bgsave_status`: err/ok.
- `rdb_bgsave_in_progress`: running state.
- `rdb_last_save_time` and snapshot age.
- `rdb_last_bgsave_time_sec`: save duration.
- `rdb_last_cow_size`: copy-on-write RAM usage.
- `rdb_changes_since_last_save`: changes not yet captured in a save point.
- `aof_enabled` and `aof_last_write_status` if AOF is active.
- Free disk space and I/O latency.
- Client `MISCONF`/write failures.
- Memory RSS, fork latency, container OOM events.

### 17.1. Reference Alert Matrix

| Condition | Priority | Explanatory Context |
| --- | --- | --- |
| RDB enabled, `rdb_last_bgsave_status=err` | High | Risk of inability to save snapshots |
| APIs start receiving `MISCONF` | High | Write capability already affected |
| Snapshot age exceeds target | Medium/High | Evaluate save schedule, change count, and AOF |
| BGSAVE runs unusually long | Medium | Disk I/O, size, COW, server load |
| Disk nearly full | Medium/High | Likely to fail temp RDB creation |
| RDB intentionally disabled, AOF healthy | Per policy | Do not alert as a default RDB error |
| Each snapshot spikes COW high | Medium/High | OOM and latency risk on future runs |

Actual thresholds must fit SLOs, data volumes, RAM/disk sizing, and snapshot schedules. A single threshold for all clusters is rarely helpful.

### 17.2. Alerting Must Reflect Risk, Not Just Variable Changes

`rdb_last_bgsave_status:ok` with a 10-day-old last save is alarming if Redis needs hourly snapshots, yet completely normal in an AOF-only cache environment.

Similarly, a snapshot failing **once** then succeeding may lift write blocking, yet still warrants a postmortem if the root cause was recurring disk pressure.

## 18. Lab A — Observing Config and Snapshots

All hands-on examples use an **isolated Redis holding no real data**. Never alter `redis.conf` or runtime settings of shared systems just to run exercises.

### 18.1. Prepare Demo Keys

```redis
SET demo:rdb:lesson:counter 0
HSET demo:rdb:lesson:user name "An" city "Da Nang"
INCR demo:rdb:lesson:counter
```

### 18.2. Read Configuration

```redis
CONFIG GET save
CONFIG GET dir
CONFIG GET dbfilename
CONFIG GET stop-writes-on-bgsave-error
CONFIG GET appendonly
```

Note:
- Which `save` rules exist?
- Is `stop-writes-on-bgsave-error` enabled?
- Where is the expected RDB path?
- Is AOF enabled?

### 18.3. Read Metrics Before BGSAVE

```redis
LASTSAVE
INFO persistence
```

Record `rdb_last_save_time`, `rdb_changes_since_last_save`, `rdb_bgsave_in_progress`, and `rdb_last_bgsave_status`.

### 18.4. Request Background Save on Lab Redis

```redis
BGSAVE
```

If permitted and no other background persistence task conflicts, Redis returns a start message. Check again:

```redis
INFO persistence
LASTSAVE
```

Do not conclude success until BGSAVE finishes and status is `ok`.

### 18.5. Verify Data Remains Readable

```redis
GET demo:rdb:lesson:counter
HGETALL demo:rdb:lesson:user
```

BGSAVE normally lets the parent keep accepting commands while the child saves. Note that data can continue mutating past the snapshot point.

## 19. Lab B — Interpreting Save Schedules

Given the rules:

```conf
save 900 1
save 300 10
save 60 10000
```

Evaluate the scenarios:

| Scenario | Elapsed Time | Change Count | Any Rule Satisfied? |
| --- | ---: | ---: | --- |
| A | 30 seconds | 20,000 | No |
| B | 70 seconds | 20,000 | Yes: `save 60 10000` |
| C | 320 seconds | 12 | Yes: `save 300 10` |
| D | 800 seconds | 2 | No |
| E | 920 seconds | 2 | Yes: `save 900 1` |

These outcomes reflect **trigger eligibility**, not a guarantee that snapshots completed cleanly.

### 19.1. Why Can C Save Despite Fewer Than 10,000 Changes?

Because multiple rules combine via **OR**. `save 300 10` qualifies without waiting for `save 60 10000`.

### 19.2. Why Hasn't A Saved Despite 20,000 Changes?

Because no rule's time condition is met yet. `save 60 10000` requires at least 60 seconds **and** at least 10,000 changes.

### 19.3. Does a Rule Create a Fixed Periodic Schedule?

No. If data does not change, Redis does not snapshot simply because time elapsed; if snapshots are busy/failing, actual execution shifts. Never design SLAs by reading a `seconds` number alone.

## 20. Lab C — Distinguishing Three BGSAVE States

Inspect server-reported fields:

```redis
INFO persistence
LASTSAVE
```

Classify:

| Scenario | `rdb_bgsave_in_progress` | `rdb_last_bgsave_status` | Conclusion |
| --- | --- | --- | --- |
| Writing new RDB | `1` | May reflect prior run status | Incomplete; wait |
| Idle, latest succeeded | `0` | `ok` | Latest completed run succeeded; check timestamp |
| Idle, latest failed | `0` | `err` | Inspect logs/cause |
| No scheduled saves | `0` | May be `ok` from an old point | Check `CONFIG GET save` and AOF |

**Question:** if `BGSAVE` returns "Background saving started", can you mark the ticket "backup completed" right away? Why or why not?

## 21. Lab D — Safely Identifying MISCONF

**Never break disks or permissions in production to reproduce this.** Use a simulated error sample:

```text
(error) MISCONF Redis is configured to save RDB snapshots,
but it's currently unable to persist to disk...
(stop-writes-on-bgsave-error option).
```

Suppose inspection shows:

```text
rdb_last_bgsave_status:err
rdb_bgsave_in_progress:0
aof_last_write_status:ok
stop-writes-on-bgsave-error:yes
```

Answer:

1. Does the error point to RDB or AOF?
2. Why might `GET` still work while `SET` returns `MISCONF`?
3. Which logs, filesystems, and permissions must be checked before restarting?
4. Why is `BGSAVE` returning "started" insufficient to reopen write traffic?
5. When might operators consider `stop-writes-on-bgsave-error no`, and what is that choice's risk?
6. If the dataset holds mandatory transactions, why are authoritative sources/backups vital?

This is a **scenario analysis** exercise; no commands breaking persistence are required.

## 22. Design Exercise: Cache, Queue, and Order State

Three services use Redis with distinct requirements:

1. **Image cache:** data can be re-fetched from object storage; cache misses only add latency.
2. **Session store:** losing sessions may force users to log in again.
3. **Order processing:** losing processing state can cause incorrect transactions or dropped jobs.

### 22.1. Choosing Policies by Data Value

| Service | Risk of Losing One Snapshot | Policy to Evaluate |
| --- | --- | --- |
| Cache | Rebuildable, mainly increases backend load | Optional RDB, proper TTLs, rate limits |
| Session | Affects UX/logins | AOF/RDB per SLA, replication, and recovery strategy |
| Order processing | Can lose critical jobs | Durable queue/log, authoritative DB, outbox/idempotency; never rely solely on RDB |

### 22.2. Architecture Questions

- With `save 300 100`, how long might a service making only 10 writes per hour wait for an automatic snapshot?
- Adding `save 3600 1` addresses which condition, and what remains unguaranteed?
- Why doesn't a Redis replica guarantee every write just ACKed by the primary won't be lost?
- Should Redis Pub/Sub be used to deliver "snapshot succeeded" notifications as a backup mechanism?
- If Redis runs in a container with an ephemeral filesystem, does `dump.rdb` truly survive pod recreation?
- How do you detect when one Cluster node saves cleanly while another fails?
- When should you test actual restoration instead of merely checking the `LASTSAVE` timestamp?

## 23. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Reading `save 60 1000` as "save every 60 seconds" | Misunderstands schedule | Both time **and** change count must be met |
| Reading three `save` rules as AND | Snapshots mispredicted | Rules combine via OR |
| Thinking `changes` = distinct keys | Wrong trigger expectations | Based on mutations Redis tracks |
| Treating BGSAVE started = saved | Prematurely declares backup complete | Check status, duration, file/logs |
| `rdb_bgsave_in_progress=0` means success | Misses failed saves | Inspect `rdb_last_bgsave_status` |
| `rdb_last_bgsave_status=ok` means fresh snapshot | Snapshot may be stale | Check `rdb_last_save_time`/RPO |
| Treating advancing `LASTSAVE` as proof all writes saved | Overlooks post-fork writes | RDB only contains snapshot-time image |
| Running `SAVE` on large instances | Blocks clients, causes timeouts | Use controlled BGSAVE |
| Assuming BGSAVE uses no RAM | OOM/fork failures | Measure COW, RSS, container limits |
| Treating `MISCONF` as auth failure | Fixes wrong component | Read message, INFO, and logs |
| Immediately disabling `stop-writes-on-bgsave-error` | Accepts writes while persistence stays broken | Fix root cause first, evaluate risk |
| Disabling RDB schedule without AOF/backup | Data lives only in RAM | Design complete durability |
| Checking only one primary in Cluster | Misses failures on other shards | Collect INFO from every node |
| Treating replication as backup | Deletions/errors propagate to replicas | Independent backups, restore tests |
| Treating AOF always as 100% safe | Ignores fsync, disk failure, failover | Evaluate real policies |
| Non-idempotent retries after write timeout | Duplicate writes possible | Request IDs, reconciliation, controlled retries |
| Ignoring directory permissions | Temp snapshot file writes fail | Check dir, mounts, and Redis user |
| Keeping RDB solely on same volume | Volume failure destroys data and RDB | Off-node/volume backups |
| Changing `CONFIG SET` and forgetting source config | Restarts revert schedule unexpectedly | Sync config files/manifests via config management |

## 24. Production Checklist for RDB

1. **Data classified?** Rebuildable cache or business state needing durability?
2. **RPO/RTO defined?** Never infer RPO solely from `seconds` in `save`.
3. **Live config inspected?** `CONFIG GET save` and `appendonly` on the exact instance.
4. **Conditions understood?** Each rule is AND; multiple rules are OR.
5. **File path verified?** `dir`, `dbfilename`, permissions, space, volume persistence.
6. **Fork/COW planned?** Enough memory; snapshot latency impact accounted for.
7. **BGSAVE success verified?** Don't stop at start reply; monitor completion status.
8. **Alerting configured?** `rdb_last_bgsave_status`, age, duration, disk, write failures.
9. **MISCONF understood?** Writes can be blocked when RDB saving fails.
10. **Fail-safe left intact?** `stop-writes-on-bgsave-error no` requires risk approval.
11. **AOF errors separated?** `aof_last_write_status`, `aof_enabled`, AOF rewrites.
12. **Every node monitored?** Cluster shards and replicas have separate states.
13. **Independent backups exist?** Stored off-host/volume with proper retention.
14. **Restores tested?** File presence is not enough; restore and check data in lab.
15. **Retries handled safely?** Timeouts/write errors never turned into fake successes.
16. **Operations tested?** Disk pressure, failover, restarts, and Redis version tested in isolation.
17. **Permissions protected?** Admin commands and RDB files locked down from general app users.
18. **Source config managed?** Minimize drift between runtime, `redis.conf`, and orchestration.
19. **Java SLAs aligned?** Persistence metrics are system signals, not business ACKs.
20. **Incidents rehearsed?** Runbooks, owners, and tested recovery procedures ready.

## 25. Official References

- Redis — [Redis persistence](https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/): snapshotting, copy-on-write, AOF, and durability limits.
- Redis — [BGSAVE](https://redis.io/docs/latest/commands/bgsave/): background saving, `SCHEDULE`, and return status.
- Redis — [SAVE](https://redis.io/docs/latest/commands/save/): synchronous saving and blocking limits.
- Redis — [LASTSAVE](https://redis.io/docs/latest/commands/lastsave/): timestamp of most recent successful save.
- Redis — [INFO](https://redis.io/docs/latest/commands/info/): `persistence` observability fields.
- Redis — [CONFIG GET](https://redis.io/docs/latest/commands/config-get/), [CONFIG SET](https://redis.io/docs/latest/commands/config-set/), [CONFIG REWRITE](https://redis.io/docs/latest/commands/config-rewrite/): runtime config and persisting config.
- Redis — [MISCONF error](https://redis.io/docs/latest/develop/reference/errors/common/misconf/): causes of RDB/AOF write errors and diagnostics.
- Redis — [redis.conf](https://github.com/redis/redis/blob/unstable/redis.conf): descriptions of `save` and `stop-writes-on-bgsave-error`; inspect your real Redis version instead of treating `unstable` as absolute defaults.

**Conclusion:** RDB scheduling in Redis is a **combined condition of elapsed time and modification counts**, not a fixed cron or a guarantee limiting data loss to `seconds`. `BGSAVE` enables background snapshotting, yet a "started" reply does not prove completion; verify `INFO persistence`, `LASTSAVE`, and logs. When RDB fails, `stop-writes-on-bgsave-error yes` proactively blocks writes to warn of risk—this is an alert to investigate, **not a reason to blindly disable protection**. Durable architectures combine RDB/AOF, backup/restore, per-node monitoring, resource sizing, and safe error handling in Java applications.
