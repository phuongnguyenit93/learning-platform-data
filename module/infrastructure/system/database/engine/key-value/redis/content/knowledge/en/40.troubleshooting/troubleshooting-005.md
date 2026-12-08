# MISCONF and RDB or AOF Write Errors

## Objectives and Scope

In the **Troubleshooting** chapter, this lesson explains why Redis still holds data in RAM while the application fails to write due to persistence failures. The focus is distinguishing RDB snapshot errors, active AOF write errors, and AOF rewrite errors; thereby gathering evidence, fixing the root cause, and confirming recovery capability.

After this lesson, you should be able to answer:

- Which condition is causing Redis to block commands?
- Does the error lie in filesystem, permissions, disk space, I/O, or the fork process?
- Which data exists only in RAM, and which data has evidence of being persisted?
- How do you restore writes while upholding the committed data-loss policy?
- How should the Java application react so as not to worsen the incident?

Administrative examples target Redis Open Source on Linux, using Redis 7.2 as the baseline for configuration and multi-part AOF. Other versions, Redis Software, and managed services may differ in field names, command permissions, and recovery procedures. Commands in this lesson are examples for building runbooks; you must pick the exact node, paths, and permissions of the real environment.

## 1. MISCONF Is a Signal from the Persistence Path

A SET operation can be rejected even when TCP connections, authentication, and some read operations still work. MISCONF indicates Redis encountered a data-saving issue and applied the corresponding protection mechanism, not that the key's String, Hash, or JSON is invalid.

Two brief recognition forms:

```text
MISCONF Redis is configured to save RDB snapshots ...
MISCONF Errors writing to the AOF file: No space left on device
```

The rest of the error and Redis logs indicate the specific condition. Do not assume every MISCONF is a full disk, nor assume only RDB errors produce MISCONF. See [MISCONF in the Redis documentation](https://redis.io/docs/latest/develop/reference/errors/common/misconf/).

### 1.1. Four States to Separate

```mermaid
flowchart TD
    A[Application reports write error] --> B[Preserve error code and root cause]
    B --> C{Evidence branch}
    C --> D[RDB snapshot failed]
    C --> E[AOF append or sync errored]
    C --> F[AOF rewrite failed]
    C --> G[Other error: OOM, READONLY, ACL, network]
    D --> H[Logs + config + persistence status]
    E --> H
    F --> H
    H --> I[Fix storage, permissions, or resources]
    I --> J[Verify persistence and write capability]
```

| Observation | Initial meaning | Cannot yet conclude |
|---|---|---|
| MISCONF mentions RDB | Write-blocking condition tied to snapshot | Old RDB file is corrupted |
| MISCONF mentions AOF | AOF write path has errored | All writes in RAM rolled back |
| Only AOF rewrite reports error | Job creating new compact file failed | Active appending AOF is also broken |
| Timeout or connection reset | Command outcome may be uncertain | Redis rejected the command with MISCONF |

An RDB error does not automatically erase data in RAM. The risk lies in the window of data lacking a valid saved copy and in subsequent actions such as restarts, failovers, or improper file modifications.

### 1.2. PING Is Insufficient for Evaluation

Do not design logic concluding "if PING succeeds, persistence is healthy". Conversely, during persistence protection states, PING may also be rejected; this is not necessarily a network error. Server error documentation describes blocking both write commands and PING in corresponding MISCONF branches. See [Redis server errors](https://redis.io/docs/latest/develop/reference/errors/all/redis/).

Distinguish process liveness, read serving capability, write acceptance, and persistence health. A single health check does not prove all four.

## 2. RDB and AOF Fail at Different Stages

### 2.1. RDB Snapshot Path

Simplified model:

```text
dataset in RAM
    -> create child process via fork
    -> child writes temporary snapshot
    -> finalize file and relevant filesystem steps
    -> publish new snapshot successfully
```

Errors can occur before creating the file, while writing, or while finalizing the file. For example: fork rejected, unable to create temp file, quota exceeded, volume turned read-only, device error, or child process killed by the OS.

With Redis 7.2, the sample configuration describes blocking writes when at least one save point exists, the latest background save failed, and `stop-writes-on-bgsave-error` is enabled. Do not look at only one flag while ignoring the effective `save` configuration. See [snapshotting in redis.conf 7.2](https://github.com/redis/redis/blob/7.2/redis.conf).

### 2.2. Active AOF Path

Separate the milestones:

```text
changes in RAM
    -> AOF buffer
    -> OS write to file
    -> fsync/fdatasync per policy
    -> data traverses storage layers
```

"Command returned OK", "write to page cache succeeded", and "data durable per policy" are different milestones. Under policies that do not sync every write, you cannot assume all recent ACKs are safe before a machine failure.

Reaction behavior also depends on version and policy. For example, Redis 7.2 source code has a branch exiting the process when AOF write or fsync fails under `appendfsync always`; other branches may keep an error state to reject new writes and retry flushing. Thus, storage incidents can also surface in the application as disconnects or restart loops. See [error handling in aof.c 7.2](https://github.com/redis/redis/blob/7.2/src/aof.c).

### 2.3. AOF Rewrite Is a Separate Job

BGREWRITEAOF creates a more compact representation of current data. A rewrite failure does not automatically mean the active AOF stopped writing: the old AOF set can still be retained for recovery.

If `aof_last_bgrewrite_status:err` while `aof_last_write_status:ok`, investigate rewrite and capacity trends; do not merge both fields into one error type. The [BGREWRITEAOF](https://redis.io/docs/latest/commands/bgrewriteaof/) documentation outlines handling when rewrite cannot start or another background job is running.

This remains an incident requiring resolution: prolonged rewrite failures can let logs keep growing, driving the system to out-of-space errors next time.

## 3. Collect Evidence Before Making Changes

### 3.1. Identify the Exact Node and Timestamp

Record a small profile:

```text
incident ID and timestamp with timezone
endpoint actually used by the application
node/shard, primary/replica role, server version
command category and original error code
latest deployment, volume/permission/config change
known timestamp of last successful snapshot/backup
impact: cache, session, counter, queue, Streams, or business data
```

In a Cluster, each node has its own RAM, filesystem, and persistence. One failing node does not make another node's INFO reflect that condition. In Sentinel or topology-discovering clients, the bootstrap endpoint is not always the node receiving the command.

Do not place credentials, full sensitive keys, or business payloads into the investigation log. A persistence error typically requires node and filesystem state rather than dumping application data.

### 3.2. Redis State Inspection Commands

Example in a CLI session connected to the right environment:

```text
INFO server
INFO persistence
INFO memory
INFO replication
```

If granted administrative permissions, read the necessary settings individually:

```text
CONFIG GET dir
CONFIG GET dbfilename
CONFIG GET save
CONFIG GET stop-writes-on-bgsave-error
CONFIG GET appendonly
CONFIG GET appenddirname
CONFIG GET appendfilename
CONFIG GET appendfsync
```

Reading individual parameters keeps examples portable across versions with differing syntax. CONFIG GET returns the effective configuration, which matters more than reading a config file that the process might not even use. There is no need to run `CONFIG GET *` to inspect a few known values. See [CONFIG GET](https://redis.io/docs/latest/commands/config-get/).

If a managed service disallows CONFIG or filesystem access, use the provider's dashboard, logs, and support workflow. Do not treat a `NOPERM` error on diagnostic commands as proof Redis has not configured persistence.

### 3.3. Read Logs in the Right Window

Collect logs before and after the first error, including messages about:

- Child process creation, snapshot or rewrite start/finish.
- Filenames/paths and OS error codes.
- Short writes, syncs, renames, or file open failures.
- Child process killed by signal.
- Disk/mount, quota, permissions, or OOM in the host/container layer.

Keywords like `Permission denied`, `Read-only file system`, `No space left on device`, `Input/output error`, and `Cannot allocate memory` guide different branches. Preserve the root cause in controlled log storage; do not replace everything with "Redis unavailable".

## 4. Read INFO persistence by Evidence

The following names are common around Redis 7.x; fields may differ or be absent if a feature is disabled:

| Field | What to read |
|---|---|
| `rdb_bgsave_in_progress` | Whether a background snapshot is still running |
| `rdb_last_bgsave_status` | Whether the latest background save was ok or err |
| `rdb_last_save_time` | Timestamp of latest successful snapshot |
| `rdb_changes_since_last_save` | Change volume since last save; not key count |
| `rdb_last_cow_size` | Copy-on-write during the save |
| `aof_enabled` | Whether AOF is enabled on this node |
| `aof_last_write_status` | Latest AOF write status |
| `aof_last_bgrewrite_status` | Latest rewrite status |
| `aof_rewrite_in_progress` | Whether rewrite is running |
| `aof_rewrite_scheduled` | Whether a rewrite is queued |
| `aof_current_size` | Current AOF size |
| `aof_pending_bio_fsync` | Pending background sync jobs |
| `aof_delayed_fsync` | Delayed sync counter |

Field meanings are defined in [INFO](https://redis.io/docs/latest/commands/info/). Size, COW, and queues should be read as time series, not just a single sample.

### 4.1. Last Status Alone Does Not State the Cause

Abbreviated example:

```text
rdb_bgsave_in_progress:0
rdb_last_bgsave_status:err
aof_enabled:0
```

Valid deduction: no background snapshot is currently running and the latest one errored; cross-check write-blocking settings and logs from that run.

Do not assume the old file is lost, the disk is full, or a restart is required. Those three conclusions require separate evidence.

### 4.2. Delayed Sync Differs from Append Error

A system with slow sync can suffer latency spikes or expand its risk window before explicit write errors appear. Rising `aof_delayed_fsync` does not automatically mean the AOF is corrupted.

Correlate metrics with I/O latency, throughput/IOPS caps, device queues, and concurrent backup/rewrite jobs. Slowness errors and inability-to-write errors are both important, yet verification differs.

### 4.3. Snapshot Age Ties to Business Requirements

Suppose the requirement is state recovery at most 10 minutes old. The latest successful snapshot being 40 minutes old is a violation needing attention even if GET remains fast.

If the dataset has not changed, an older snapshot may still represent the same data; snapshot age alerts should combine write activity and policy. Do not equate `rdb_changes_since_last_save` to the exact number of records guaranteed to be lost: one key can change multiple times, and actual loss depends on which saved copy/backup gets restored.

## 5. Find Root Causes in Storage and Permissions

### 5.1. Check the Exact Filesystem

Suppose the data directory is `/var/lib/redis`. On the actual Linux host or namespace containing that mount, reference read-only commands:

```bash
df -h /var/lib/redis
df -i /var/lib/redis
findmnt -T /var/lib/redis
ls -ld /var/lib/redis
```

`df -h` and `df -i` provide block capacity and inode views respectively. A filesystem can have gigabytes free yet be out of inodes to create new files. See [GNU df](https://www.gnu.org/software/coreutils/manual/html_node/df-invocation.html).

Substitute the verified path. Checking the host's root drive is insufficient if Redis writes to a separate volume.

Beyond blocks/inodes, check user/project/volume quotas, space available to the Redis user, and storage service limits. Root being able to write does not prove the Redis user can write.

### 5.2. Do Not Arbitrarily Delete Persistence Files to Free Space

You may expand the volume or clean up objects verified safe under policy, such as logs/backups outside the active dataset that have their own retention plans.

Do not delete `dump.rdb`, incremental AOFs, manifests, or files currently used by Redis merely because they are large. Files with unclear ownership must be verified first.

Deleting an open file may not reclaim space immediately. `df` and `du` also measure from different perspectives; discrepancies do not prove the tools are wrong. See [GNU Coreutils FAQ on df and du](https://www.gnu.org/software/coreutils/faq/coreutils-faq.html).

### 5.3. Permissions of Both the Directory and Finalization Step

If Redis must create temporary files and publish new files, permissions on the old file alone are insufficient. Check:

- Effective UID/GID of the process and container mapping.
- Traversal permissions on parent directories.
- Ownership, mode, ACLs, and create/rename permissions in the target directory.
- SELinux/AppArmor or service sandboxing.
- Whether the mount is read-only or flipped read-only after a device error.

Do not fix broadly with `chmod -R 777` or switching Redis to root. That opens permissions beyond necessity while potentially still failing to resolve quotas, read-only mounts, or mandatory policies.

Fix permissions according to the service identity and verified path; record them in deployment configuration so they are not lost on the next container recreation.

### 5.4. Containers Easily Mislead Path Inspection

Bind mounts may be configured read-only; a directory inside the container maps to a location on the machine running the Docker daemon. The corresponding path on a personal laptop running CLI is not necessarily where server data lives. See [Docker bind mounts](https://docs.docker.com/engine/storage/bind-mounts/).

In Kubernetes, inspect volume mounts, PVC/PV, storage events, and securityContext. A Pod being "Running" does not confirm the volume is writable. In managed services, equivalent checks usually live in provider metrics/logs rather than node shells.

### 5.5. I/O Errors Are Storage Incidents

If logs report I/O errors or the filesystem turns read-only, freeing a few GB does not prove a fix. Cross-check devices, kernel logs, storage backends, and saved file integrity.

Do not repeatedly remount or restart to force continued writes without understanding the cause. The goal is a reliable storage path and recovery plan, not merely making one SET return OK again.

## 6. Fork, Memory, and Copy-on-Write

### 6.1. BGSAVE Can Fail Even with Healthy Disks

Fork creates a child process with an address space based on the parent process. Copy-on-write allows initial page sharing; pages modified while the job runs may require copies.

Thus, `used_memory` being below maxmemory is insufficient to conclude there is headroom for persistence. There are also RSS, page tables, fragmentation, buffers, other processes, and page modifications during the snapshot.

The Redis FAQ explains why Linux overcommit policies can cause fork to fail even when "RAM looks free"; see [Background saving and fork](https://redis.io/docs/latest/develop/get-started/faq/).

### 6.2. Overcommit Does Not Create More RAM

Redis recommends `vm.overcommit_memory = 1` on Linux to avoid certain fork rejections caused by commit accounting. This is a host setting that must be managed properly for the environment; it is not a cure-all for memory errors.

Even after fork succeeds, copy-on-write pressure can still exceed physical limits and trigger OOM. If the child process dies, inspect the signal/exit status and OS logs instead of just resetting Redis flags.

Refer to [Redis administration](https://redis.io/docs/latest/operate/oss_and_stack/management/admin/) when capacity planning. Measure COW, snapshot/rewrite duration, and write rate under representative load.

### 6.3. Container Limits Differ from Host RAM

The host may have RAM available while the Redis cgroup hits its limit. With cgroup v2, `memory.current`, `memory.max`, and `memory.events` help verify pressure and OOM events on the exact resource group. See [Linux cgroup v2 memory controller](https://www.kernel.org/doc/html/latest/admin-guide/cgroup-v2.html).

The cgroup path must be determined from the actual process/container; do not copy an arbitrary host path and treat it as Redis's metrics.

If a snapshot takes a long time due to slow storage, writers have more time to dirty pages and increase COW demand. View I/O and memory together.

### 6.4. Repeatedly Calling BGSAVE Can Slow Recovery

Fork carries overhead and background jobs consume I/O. When the root cause remains unfixed, sending BGSAVE every second only generates extra errors and log noise.

After fixing resources, trigger one appropriate job, wait for the final status, and evaluate. See [Redis latency and fork](https://redis.io/docs/latest/operate/oss_and_stack/management/optimization/latency/).

## 7. Recovering the RDB Branch

Evidence-based runbook:

1. Confirm the RDB branch, save configuration, and error on the exact node.
2. Preserve logs, latest successful snapshot timestamp, and existing backup info.
3. Fix the specific cause: space/quota, permissions/mount, I/O, or fork.
4. Check for running persistence jobs needing completion.
5. Request one BGSAVE per operational procedure.
6. Monitor until the job finishes and the new snapshot succeeds.
7. Confirm application writes recover, and verify backup paths and alerts.

Example:

```text
BGSAVE
INFO persistence
```

A response saying started or scheduled does not mean the snapshot has finished writing. Track `rdb_bgsave_in_progress`, last save result, and new success timestamp, correlating logs for that job. See [BGSAVE](https://redis.io/docs/latest/commands/bgsave/).

### 7.1. Wait for Background Jobs Properly

A regular BGSAVE can be rejected when an incompatible background job is already running. Schedule using version-dependent options; do not loop commands blindly or ignore responses.

`in_progress:0` only states the job is no longer running, not that it succeeded. Always read the final result.

### 7.2. SAVE Is Not a Harmless Shortcut

SAVE persists synchronously and can block client processing for significant durations on large datasets. Do not run SAVE just to avoid waiting for BGSAVE. It does not fix a full disk or wrong permissions. See [SAVE](https://redis.io/docs/latest/commands/save/).

If a special recovery procedure requires SAVE, evaluate blocking time, load, and data state according to that system's runbook.

### 7.3. A Successful Snapshot Does Not Replace a Restore Test

A new file and status ok are evidence that the save job succeeded according to Redis. To prove service recoverability, you still need backups with retention stored outside the failure domain and restore drills on an isolated environment.

Do not restart production merely to check if the file loads cleanly. Doing so can turn a controlled incident into data loss or prolonged downtime.

## 8. Recovering the AOF Branch

### 8.1. Fix Writability First

For an AOF error branch where the process is alive, fix filesystem/quota/permissions/I/O first, then observe Redis retrying writes. There is no need to toggle `appendonly` off/on as an error-resetting trick.

Cross-check `aof_last_write_status`, recovery logs, buffers/sync, and storage metrics per policy. If Redis exited or was restarted by a supervisor, preserve prior logs and safeguard the file set before proceeding.

A successful GET does not validate the append or sync path. A successful SET also does not prove ability to restore total state within the allowed data-loss objective, commonly called RPO.

### 8.2. Rewrite Fails While Append Still Works

Do not use BGREWRITEAOF as a default fix for write errors to the active file. Rewrite also needs resources and space for new files; it can worsen current pressure.

Only once the rewrite cause is fixed and headroom is sufficient should you trigger it or let the automatic mechanism run. Track completion, not just the started/scheduled response. If another job is running, rewrite may be scheduled per command semantics.

### 8.3. Redis 7+ Uses Multi-Part AOF Sets

An AOF set can consist of:

```text
manifest
base file: baseline representation, may use RDB format
one or more incremental AOFs in order
```

Actual names depend on configuration and rewrite generation. Do not assume there is only a single `appendonly.aof` to copy or edit.

The mechanism is implemented in [Redis 7.2 AOF manifest](https://github.com/redis/redis/blob/7.2/src/aof.c). Keep the relationship between the manifest and referenced files intact; a base file with an RDB suffix inside the AOF set is not equivalent to a standalone default RDB snapshot.

### 8.4. Runtime Write Errors Differ from Startup Load Errors

At startup you may encounter:

- AOF missing its tail due to an incomplete write.
- Corrupted data mid-file.
- Manifest referencing missing or unreadable files.
- Files/formats incompatible with the starting version/module.

These forms require corresponding offline/restore procedures, not simply unblocking commands. The [Redis persistence](https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/) documentation distinguishes tail-truncated AOFs from mid-file corruption and explains the risk of losing data past the repair point.

`aof-load-truncated` is not a mechanism to ignore arbitrary corruption. Do not enable a flag and consider the data fully validated.

### 8.5. Inspection Tools Are for Preserved Recovery Copies

Before repair:

1. Preserve a consistent copy of the persistence set and related configuration.
2. Confirm no process is writing to the files being inspected/repaired.
3. Use a binary compatible with the version and format.
4. Run check-only first, understand the error location and scope of data that might be truncated.
5. Agree on the plan per RPO and reconcile business state before modifying the recovery copy.

**Check-only** example when the file set is offline in a recovery environment:

```bash
redis-check-aof /srv/redis-recovery/appendonly.aof.manifest
```

Manifest syntax depends on the version-matched tool. The [redis-check-aof 7.2](https://github.com/redis/redis/blob/7.2/src/redis-check-aof.c) source supports the corresponding AOF types; follow the guidance for the deployed binary.

Do not run `--fix` automatically against a live serving volume. Repair can discard data and cannot recover anything never written to storage. After repair/restore, reconcile critical keys, schemas, TTLs, queues/Streams, and business invariants.

## 9. Disabling Write Blocking Is a Risk-Altering Decision

### 9.1. The Blocking Flag Does Not Fix Persistence

A commonly seen command:

```text
CONFIG SET stop-writes-on-bgsave-error no
```

It alters the reaction to snapshot errors; it does not add disk space, fix permissions, or create a valid snapshot. It is not a switch to bypass AOF errors.

If writes continue while snapshots are broken, new data may exist only in RAM and the gap to the recoverable copy can widen. MISCONF disappearing after flipping the flag is not a criterion for closing the incident.

### 9.2. When to Evaluate This Option?

A caching system with a source of truth, rebuild mechanisms, and full monitoring might choose to prioritize serving cache writes when persistence fails. Systems holding critical sessions, queues, or non-regenerable state have different requirements.

The decision requires scope, an accountable owner, acceptable RPO, duration limit, alerts, and conditions to restore the policy. Do not let a workaround turn into a permanent configuration nobody tracks.

Choosing a non-persistent cache architecture must be designed intentionally; it should not emerge accidentally from removing a protection flag during an incident.

### 9.3. Runtime vs. Deployment Configuration Sources

CONFIG SET alters the running configuration; a restart may pull values from files/operators elsewhere. See [CONFIG SET](https://redis.io/docs/latest/commands/config-set/).

CONFIG REWRITE attempts to save effective settings to the active config file, yet may fail or be inappropriate when files are read-only, operator-generated, or managed as code. It is also a filesystem write and does not guarantee runtime changes become deployment config. See [CONFIG REWRITE](https://redis.io/docs/latest/commands/config-rewrite/).

If a temporary exception is made, restore policy consistency after recovery and sync the managed configuration source. Verify across an appropriate deployment cycle, not only within the current CLI session.

## 10. How Should the Java Application React?

### 10.1. Preserve Server Error Codes and Causes

Direct Lettuce usually surfaces server command errors via `RedisCommandExecutionException`; Jedis has its own classes; Spring Data may translate into Spring exception hierarchies. Async/reactive adds different wrappers or emission timing.

Do not log only the outermost exception like `ExecutionException` and conclude Redis lost network connectivity. Preserve cause, command category, node, and correlation ID, with sensitive data masked.

### 10.2. Translate Errors to Application Semantics

Abbreviated example with Spring Data Redis 3.5, Java 17; this String writer assumes connection and serializers are configured properly:

```java
import java.time.Duration;

import org.springframework.dao.DataAccessException;
import org.springframework.data.redis.core.StringRedisTemplate;

public final class PersistenceAwareWriter {
    private final StringRedisTemplate redis;

    public PersistenceAwareWriter(StringRedisTemplate redis) {
        this.redis = redis;
    }

    public void write(String key, String value) {
        try {
            redis.opsForValue().set(key, value, Duration.ofMinutes(2));
        } catch (DataAccessException ex) {
            if (containsMisconf(ex)) {
                throw new PersistenceUnavailableException(
                    "Redis persistence requires operator attention", ex);
            }
            throw ex;
        }
    }

    private static boolean containsMisconf(Throwable failure) {
        Throwable current = failure;
        for (int depth = 0; current != null && depth < 16; depth++) {
            String message = current.getMessage();
            if (message != null && message.startsWith("MISCONF ")) {
                return true;
            }
            current = current.getCause();
        }
        return false;
    }

    public static final class PersistenceUnavailableException
            extends RuntimeException {
        public PersistenceUnavailableException(
                String message, Throwable cause) {
            super(message, cause);
        }
    }
}
```

The helper illustrates checking the server error prefix along the cause chain; actual adapters must be verified against the driver/version in use. It does not replace classification of timeouts, uncertain outcomes, or other errors. Refer to the abstraction at [Spring RedisTemplate](https://docs.spring.io/spring-data/redis/reference/3.5/redis/template.html).

Do not turn this error into a cache miss or a successful write response. The business layer decides whether to return an error, defer work, or fall back according to the data contract.

### 10.3. Retries Depend on Conditions and Idempotency

If storage is not yet fixed, thousands of rapid retries only inflate load and backlog. Apply load shedding/circuit breakers per policy while alerting operations.

| Situation | Handling direction |
|---|---|
| Single command receives MISCONF before execution | Wait for recovery condition; controlled retry if business logic permits |
| Timeout/disconnect during storage error | Outcome may be uncertain; use idempotency/reconciliation |
| Pipeline with some commands succeeding | Read individual results, do not blindly replay the entire batch |
| Script/transaction errored | Review semantics and pre-error side effects |
| Work blocked for a long time | Manage backlog, deadlines, and pressure on other sources |

INCR/XADD or side-effecting business operations should not be replayed merely because a generic exception mentions Redis. When errors occur during flush/ACK or mid-sequence, reconcile outcomes.

### 10.4. Readiness Should Not Trigger a Restart Loop

If persistence probes fail and liveness immediately kills the process, the system can enter a restart loop while RAM holds newer data than disk. Design probes by purpose: process liveness differs from a node being eligible for write traffic.

Removing a node from the write path, failing over, or restarting belongs to topology runbooks; do not deduce them automatically from one GET or PING.

## 11. Replication and Restarts Do Not Substitute for Root-Cause Fixes

Replicas may hold RAM copies of varying freshness compared to the primary and have persistence on separate storage. Verify replication lag, target node, and persistence capability before treating failover as an option.

Redis replication is asynchronous in typical setups; not every ACKed write on the primary is guaranteed to exist on the chosen replica. The [Redis replication](https://redis.io/docs/latest/operate/oss_and_stack/management/replication/) documentation also highlights the risk of a non-persistent primary restarting with an empty dataset and replicating that empty state to replicas.

Therefore:

- Do not restart to clear MISCONF without knowing which data source will be loaded.
- Do not treat replicas as historical backups; logical errors can be replicated.
- Do not force-promote a replica merely because it answers PING.
- Do not change AOF/RDB during an incident without a post-restart data loading plan.
- Do not copy files that are actively changing and assume the copy is consistent just because the copy command succeeded.

If both AOF and RDB are enabled, understand the version's loading policy and actual file set. Picking the newest file by modification time is insufficient to decide the recovery source.

## 12. Recovery Verification Criteria

Technical and service evidence are required:

| Layer | Reference criteria |
|---|---|
| Root cause | Storage/quota/permissions/fork/I/O fixed with evidence |
| RDB | New job succeeded, new save timestamp valid if RDB is required |
| AOF | Append/sync per policy; rewrite completed if that was the failing branch |
| Application | Controlled writes/reads via client in designated namespace |
| Data | No unassessed/unreconciled data-loss window remains |
| Deployment | Runtime and configuration source consistent |
| Recovery | Backup/restore verified in an isolated environment |
| Monitoring | No recurring errors across save cycles and representative load |

A canary SET with a short TTL in an isolated namespace can verify the application write path without touching business data. It does not replace persistence checks. Do not place canaries in live locks, counters, or Streams.

### 12.1. Alert on Meaningful Conditions

Monitor:

- RDB/AOF failures and time since last successful save per policy.
- Disk space, inodes, quotas, and persistence growth trends.
- I/O latency, delayed syncs, and sync backlog.
- Snapshot/rewrite duration, failure counts, and memory/COW headroom.
- Application MISCONF by node/command category.
- Missing backups, failed restore drills, and unplanned config changes.

Avoid alerting only at 100% disk. Forecasts must account for volume expansion lead time, new snapshot/rewrite size, growth rate during background jobs, and retention.

### 12.2. Capacity Budget Example

Suppose 18 GiB remains free; creating a new save copy typically needs an extra 12 GiB; data generated during 20 minutes of processing can add 5 GiB. Only 1 GiB remains before unaccounted overhead.

This is a planning example, not a sizing formula for every Redis setup. Measure actual dataset, compression, rewrite, and storage. Fixed heuristics like "double free space is enough" can fail when write rates, incremental file counts, or retention change.

## 13. Practice and Incident Records

### 13.1. Lab on an Isolated Instance

Use a test Redis sharing no volume, namespace, replica, or credentials with real environments. Write disposable sample data and preserve original lab settings.

RDB branch exercise:

1. Enable snapshots and the lab's write-blocking policy; confirm a snapshot succeeds.
2. Isolate permissions/mounts in the lab so the snapshot directory cannot be written; never alter production directory permissions.
3. Trigger BGSAVE; read logs and final status.
4. Attempt a sample write; classify MISCONF against network errors.
5. Restore filesystem conditions; run BGSAVE once and wait for completion.
6. Confirm writes recover; explain why merely flipping the blocking flag is not equivalent.

The AOF branch should use fault injection or an isolated test volume/quota. Do not fill shared drives with junk files. Observe append errors and rewrite errors separately; record before/after states and multi-part file sets.

At the end of the lab, explain regenerable data, potentially non-durable data, and how to run an isolated restore test.

### 13.2. Three Scenarios to Diagnose

**A:** After changing `securityContext`, snapshots fail with permission errors while plenty of disk remains. Verify UID/GID, mounts, and effective path permissions. Do not expand the volume solely upon seeing MISCONF.

**B:** AOF write ok, rewrite err repeatedly, disk space shrinking steadily. Inspect rewrite logs, headroom, and background jobs. Do not assume all data is lost; nor should you ignore the trend that can lead to exhaustion.

**C:** Node repeatedly restarts with AOF `always` policy and storage errors. Inspect logs from the previous run and the persistence file set, not just the final Java connection exception.

### 13.3. Investigation Conclusion Template

```text
Failing branch and first timestamp:
Node/role/version and persistence policy:
Affected commands, clear or uncertain outcomes:
INFO + log + storage/cgroup evidence:
Verified root cause:
Recovery source and at-risk data window:
Remediation actions and temporary settings if any:
Evidence of snapshot/append/sync/rewrite recovery:
Data reconciliation and restore test:
Post-fix monitoring and recurrence prevention:
```

A strong conclusion links the application error to a specific persistence stage, root-cause evidence, and recovery conditions. "SET works again" or "restarted" alone is insufficient to affirm data can be recovered as committed.