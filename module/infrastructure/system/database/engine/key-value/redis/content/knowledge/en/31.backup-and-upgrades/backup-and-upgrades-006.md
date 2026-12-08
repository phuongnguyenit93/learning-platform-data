# Isolated Redis Restore Drill

## 1. Context and Objectives

Redis can serve caches, sessions, distributed locks, business state, Streams-based queues, or low-latency data. The mere existence of `dump.rdb` or an AOF directory in backup storage only proves a copy was made; it **does not prove** Redis can start from that copy, required keys are still usable, or the service will recover on time.

An **isolated restore drill** means taking an existing backup, standing up Redis in an environment unreachable from production, loading the data, verifying correctness, and measuring recovery time. This serves as evidence-based testing for disaster recovery (DR) procedures.

After this lesson, learners will be able to:

1. Identify the backup to test along with the Redis configuration and dependencies that must be restored alongside the data.
2. Design a drill zone isolated across network, access control, data, and control planes.
3. Restore from RDB or AOF using matching configuration, including Redis 7+ multi-part AOF.
4. Verify data loading status, key structures, TTLs, Streams, and application behavior without writing to production.
5. Calculate RTO, estimate or measure RPO from evidence, produce a `PASS/FAIL` report, and define remediation actions.

The primary lab scope is Redis Open Source in **standalone** mode. The final section covers extending to replicas, Sentinel, and Redis Cluster. For managed Redis services, use provider-supported restore mechanisms while maintaining the same isolation, verification, and evidence standards.

## 2. Distinguishing Backup, Restore, and Recovery

| Concept | Question to answer | Suitable evidence |
|---|---|---|
| Backup | At what point in time do we have a complete data copy? | Backup ID, timestamp, size, checksum, job status |
| Restore | Can Redis read that copy and load the data successfully? | Startup logs, `PING`, `INFO persistence`, `INFO keyspace` |
| Data validation | Are values, data types, expirations, and business relationships correct? | Standardized key/value samples, hashes, statistics, app queries |
| Service recovery | Can the application use the newly restored Redis instance? | Drill-environment smoke tests and error/latency metrics |
| Disaster recovery | Can the committed service level be restored within data-loss limits? | Measured RTO/RPO, decisions, and recorded timeline |

Two metrics must be defined **before** running the drill:

- **RTO (Recovery Time Objective)**: maximum acceptable disruption time. To measure a full-process drill, use the simulated incident detection or declaration time as the start mark, and the time when the application is confirmed operational as the end mark. If measuring only RDB/AOF load time, explicitly label it as one component of RTO.
- **RPO (Recovery Point Objective)**: maximum allowable data loss if an incident occurs. This depends on the timestamp of the last data actually retained in the restored copy, not merely the timestamp in the backup filename.

Example: suppose the incident is set at 10:30, the restored copy holds its last change at 10:25, and service validation finishes at 10:48. Then **measured RPO is about 5 minutes** if the 10:25 marker reflects the last durable change; **measured RTO is 18 minutes** if measurement starts at 10:30 and ends once the application is ready. You cannot compute RPO accurately from `DBSIZE` or file modification times alone.

```mermaid
flowchart TD
    A["Production Redis"] --> B["Consistent backup workflow"]
    B --> C["Backup storage with ID, checksum, timestamp"]
    C --> D["Copy selected backup into drill zone"]
    D --> E["Isolated Redis: use copy only"]
    E --> F["Verify data load and correctness"]
    F --> G["App smoke test and measure RTO/RPO"]
    G --> H["Report, evidence, remediate, and re-drill"]
```

The first arrow depicts the existing backup pipeline. **During a restore drill, the drill Redis must never connect back to production Redis.**

## 3. Input Requirements and Isolation Criteria

### 3.1. Backup Profile

Before restoring, record at minimum:

| Group | Required info | Why needed |
|---|---|---|
| Identity | `backup_id`, source system, environment, capture/seal time, creator | Trace the exact copy |
| Type | RDB, single-file AOF, multi-part AOF, or managed service backup | Choose the right loading path |
| Version | Source Redis version, target restore version, modules, data format | Avoid unsupported downgrades or missing modules |
| Config | `dir`, `dbfilename`, `appendonly`, `appenddirname`, `appendfilename`, DB count, cluster mode, `maxmemory`, policy | Restore with matching semantics |
| Integrity | File list, sizes, SHA-256 or trusted checksum, job status | Detect missing or altered files |
| Dependencies | TLS, ACL/`aclfile`, encryption keys, custom modules, app config, shard map | Data snapshots do not automatically carry full infrastructure |
| Data checkpoint | Last confirmed change timestamp or business canary/sequence | Evaluate against RPO |

For RDB, take only a **completed snapshot file**; Redis writes to a temporary file and renames it upon snapshot success. For multi-part AOF (Redis 7+), you need a consistent set of **base + incremental files + manifest**. Copying only `*.base.rdb` or only `*.incr.aof` will not form a valid recovery set. If collecting AOF during a rewrite, use a consistent backup mechanism supported by your version; an arbitrary directory copy may miss files or mismatch the manifest.

Some Redis versions or products provide dedicated backup commands. Do not assume newer backup commands exist on all older Redis releases. Check documentation and actual configuration before selecting a collection method.

### 3.2. Guardrails for the Drill Environment

An environment is considered isolated when it satisfies all four layers below:

1. **Network:** no routes to production Redis, production Sentinel, cluster bus, production app network, or control planes that could alter them. Never expose Redis ports to the Internet; for standalone drills, Docker `--network none` with `docker exec` for internal queries can be used.
2. **Identity/permissions:** use drill-specific accounts, secrets, and roles; allow only reading from backup storage and writing to the sandbox directory. Do not reuse production write credentials or automatic failover hooks.
3. **Data/storage:** original backups are read-only; mount only a **copy** into the restore Redis so Redis can write temp files and update AOF. Real data must remain encrypted, access-restricted, and subject to retention limits.
4. **Control/application:** disable scheduled jobs with side effects (consumers, emails, payments, webhooks, job schedulers) and point test applications exclusively to the internal drill endpoint.

A separate namespace or container name is **not enough** to prove isolation if production remains reachable. When multi-node connectivity is required for Redis Cluster drills, use a private network dedicated to drill nodes with policies blocking all egress to production; `--network none` is only suitable for single-instance tests.

**Immediate stop conditions:** detecting `replicaof`, Sentinel, app endpoints, or credentials pointing to production; network routes reachable from drill to production; or backups containing sensitive data without approved safeguards. Fix the environment and re-verify boundaries before loading data.

## 4. Scenarios and Acceptance Criteria

Do not drill only the "happy path". Include at least one controlled failure case to prove the procedure halts safely.

| Scenario | Purpose | PASS indicator |
|---|---|---|
| Valid RDB | Test snapshot restore path | Redis loads RDB, sample data is correct, app can read |
| Valid AOF | Test write-log replay and manifest (if used) | Final data matches AOF checkpoint, no missing components |
| Stale backup | Check actual RPO | Data gap is measured, within limits or clearly marked FAIL |
| Expired TTL keys | Check post-restore expiration behavior | Naturally expired keys are not misreported as restore errors |
| Missing AOF/manifest file | Test error handling | Restore fails clearly rather than reporting a false success |
| Mismatched version/module | Test compatibility | Discrepancy is detected, halted or switched to a valid version |
| Redis Cluster | Test all shards and slots | All required masters restored; slots and keys distributed properly |
| Application recovery | Test real access path | Read/write smoke tests pass in sandbox with no external side effects |

Acceptance conditions must be quantitative: e.g., RTO ≤ 20 minutes, RPO ≤ 5 minutes, 100% of critical data checks PASS, zero traffic touching production, matching SHA-256, and zero data-load errors. These are **example targets**; each system must define objectives from its own business requirements.

## 5. Practical Runbook: Restoring RDB on a Standalone Redis

The example below uses Docker on a Linux drill host. Assume a valid backup has been exported to `/mnt/backup-set-01/dump.rdb` and the source Redis used a version compatible with the `redis:7.2` image. In real projects, **pick the exact validated version/image and pin the image digest**—never assume Redis 7.2 is compatible with every backup. Paths are illustrative; adjust for your drill machine.

### Step 1: Create Staging Copy and Verify File

```bash
# Run on the drill machine, never on a production host.
DRILL_DIR=/srv/redis-drills/run-001
mkdir -p "$DRILL_DIR"

# Copy only from an approved backup source.
cp -- /mnt/backup-set-01/dump.rdb "$DRILL_DIR/dump.rdb"

# Record output and compare checksum with the backup manifest.
sha256sum /mnt/backup-set-01/dump.rdb "$DRILL_DIR/dump.rdb"
ls -lh "$DRILL_DIR/dump.rdb"
```

Both SHA-256 hashes must match; if the manifest includes a checksum recorded by the backup system, verify against that value too. Matching hashes prove the staging copy matches the selected source, **not** that the source is from the right point in time or readable by Redis.

Validate RDB structure with the tool from the matching Redis version family:

```bash
docker run --rm --network none \
  --mount type=bind,src="$DRILL_DIR",dst=/data,readonly \
  redis:7.2 redis-check-rdb /data/dump.rdb
```

Format-checking tools help catch some corruption, but the final check must still be **starting Redis and inspecting the data**.

### Step 2: Start Redis Using Only the Staging Copy

```bash
docker run -d --name redis-drill-rdb --network none \
  --mount type=bind,src="$DRILL_DIR",dst=/data \
  redis:7.2 redis-server \
  --dir /data --dbfilename dump.rdb \
  --appendonly no --save "" --protected-mode yes
```

In this example:

- `--network none` blocks container networking; there is no `-p` or `--publish`.
- `--dir /data --dbfilename dump.rdb` specifies the snapshot to load.
- `--appendonly no` ensures the **RDB path** is tested without an existing AOF altering the load source.
- `--save ""` disables automatic snapshot scheduling during the drill; do not treat staging data as a new backup.
- The staging volume is writable so Redis can handle temp files; **never mount the original backup repository directly**.

Ensure the UID running Redis has read/write permissions on the staging directory. Never work around permission errors by loosening permissions on the entire backup repository.

### Step 3: Confirm Redis Loaded the Data

```bash
docker logs redis-drill-rdb
docker exec redis-drill-rdb redis-cli PING
docker exec redis-drill-rdb redis-cli INFO server
docker exec redis-drill-rdb redis-cli INFO persistence
docker exec redis-drill-rdb redis-cli INFO keyspace
docker exec redis-drill-rdb redis-cli -n 0 DBSIZE
```

Expect `PING` to return `PONG` and logs to confirm snapshot loading succeeded. Check `loading`, `rdb_last_load_keys_loaded`, and `rdb_last_load_keys_expired` (if provided by the version) in `INFO persistence`; inspect `dbN:keys=...,expires=...` in `INFO keyspace`. `DBSIZE` counts only the single database selected via `-n`, not the sum across all DBs.

**Do not treat `PING` or `DBSIZE > 0` as sufficient to PASS.** An empty Redis also answers `PING`; a matching total key count can still hide wrong values or an outdated backup timestamp.

If Redis fails to start, collect logs and container state for analysis. Never run `FLUSHALL`, `CONFIG SET replicaof`, `REPLICAOF`, or any troubleshooting commands on production.

## 6. AOF Recovery Branch: Config Must Match Format

Distinguish two AOF format generations:

- **Single-file AOF in older generations:** e.g., `appendonly.aof`; layout depends on version and config.
- **Multi-part AOF from Redis 7.0:** includes a base file, one or more incremental files, and a manifest inside the directory configured by `appenddirname`. In some setups, the base may be in RDB format, yet it remains **part of the AOF set**, not a standalone RDB to restore arbitrarily.

Do not use an RDB example with `--appendonly no` to draw conclusions about AOF. The example below applies only to a **multi-part AOF set** with `appenddirname=appendonlydir`, `appendfilename=appendonly.aof`, copied consistently from a compatible Redis version.

```bash
AOF_DRILL_DIR=/srv/redis-drills/run-002
mkdir -p "$AOF_DRILL_DIR"

# Copy the entire directory backed up at a consistent checkpoint.
cp -a -- /mnt/backup-set-02/appendonlydir "$AOF_DRILL_DIR/"

# Reconcile all files against the backup system's manifest/checksums.
find "$AOF_DRILL_DIR/appendonlydir" -maxdepth 1 -type f -print

docker run -d --name redis-drill-aof --network none \
  --mount type=bind,src="$AOF_DRILL_DIR",dst=/data \
  redis:7.2 redis-server \
  --dir /data --appendonly yes \
  --appenddirname appendonlydir --appendfilename appendonly.aof \
  --save "" --aof-load-truncated no --protected-mode yes

docker logs redis-drill-aof
docker exec redis-drill-aof redis-cli INFO persistence
docker exec redis-drill-aof redis-cli INFO keyspace
```

Here, `--aof-load-truncated no` helps the test detect an AOF truncated at the tail rather than silently accepting and discarding incomplete commands. This may cause Redis to refuse to start; that is a **diagnostically valuable FAIL**, and you should not quietly relax the flag just to get `PONG`.

When `appendonly yes` is set, Redis uses AOF to reconstruct data even if both RDB and AOF are present. A misconfigured AOF or an empty AOF set can result in an unexpected dataset even while a valid `dump.rdb` sits on disk. Therefore, document **which recovery path** is being tested and check logs for the actual load source.

For single-file AOF, use a dedicated procedure matching the original version, filename, and config. Never convert file layouts to multi-part by renaming files. If you must inspect/repair an AOF with `redis-check-aof`, work on a **secondary copy**, verify syntax for your exact version, and assess potential data loss from repairing. Specifically, never run `redis-check-aof --fix` on the original backup just to "turn the test green."

## 7. Data and Functional Verification

### 7.1. Multi-Layer Checks

Use at least four verification layers, ordered from cheapest to most thorough:

| Layer | Examples | Verification condition |
|---|---|---|
| Infrastructure | RDB/AOF load logs, `INFO server`, `INFO persistence` | Correct Redis version, right files loaded, zero errors |
| Statistics | `INFO keyspace`, per-DB `DBSIZE`, TTL counts/ratios | Discrepancies explained by backup timestamp and elapsed time |
| Data | Pre-designated sample keys, `TYPE`, `HLEN`, `SCARD`, `ZCARD`, `XLEN`, normalized checksums | Matches schema, values, and critical data groups |
| Behavior | Test app using the matching Java client, reading sessions, querying leaderboards, reading Streams | Works against sandbox endpoint with no external side effects |

Example read-only commands—replace key names with samples confirmed to exist in the backup set:

```bash
docker exec redis-drill-rdb redis-cli -n 0 TYPE 'user:{42}:profile'
docker exec redis-drill-rdb redis-cli -n 0 HLEN 'user:{42}:profile'
docker exec redis-drill-rdb redis-cli -n 0 SCARD 'users:active'
docker exec redis-drill-rdb redis-cli -n 0 ZCARD 'ranking:weekly'
docker exec redis-drill-rdb redis-cli -n 0 XLEN 'events:orders'
docker exec redis-drill-rdb redis-cli -n 0 XINFO STREAM 'events:orders'
docker exec redis-drill-rdb redis-cli -n 0 XINFO GROUPS 'events:orders'
```

These are **illustrative patterns**, not guaranteed to exist in your backup. If keys contain sensitive data, prefer counts, types, checksums/HMACs of normalized values, and business checks. Never copy personal data, access tokens, or session contents directly into drill reports.

For large datasets, never run `KEYS *` in operational environments. You can use `SCAN` or `redis-cli --scan` on the drill Redis itself, throttling scan rate and inspecting by key type. `SCAN` can return duplicate keys during iteration, so getting exact counts requires deduplication and accounting for changing data.

### 7.2. TTL: Why Key Counts Change After Restore

Redis stores expirations as absolute timestamps. If a backup was taken earlier, keys already expired by restore time may be dropped on load or upon subsequent access. That **does not automatically mean the restore failed**.

For example, a session written in a backup at 09:00 expires at 09:30. If a restore drill runs at 11:00, that session should no longer be present. Comparing `DBSIZE` at 09:00 against key count at 11:00 without accounting for TTL produces false alarms.

On Redis 7.0 and later, `PEXPIRETIME` returns the Unix timestamp in milliseconds, enabling controlled expiration comparisons:

```bash
docker exec redis-drill-rdb redis-cli -n 0 PEXPIRETIME 'session:{abc}'
docker exec redis-drill-rdb redis-cli -n 0 PTTL 'session:{abc}'
```

- `PEXPIRETIME` returns `-1` if the key exists without expiration, `-2` if the key does not exist.
- `PTTL` shows remaining lifetime and decreases over time; comparing two `PTTL` values at different times for exact equality is wrong.
- On older Redis versions without `PEXPIRETIME`, use `TTL`/`PTTL` combined with measurement timestamps, or compare against expiration metadata exported earlier.

For data that **must persist long-term**, missing keys are a critical failure. For cache or session data that expired per rules, missing keys may be acceptable if backed by prior evidence and criteria.

### 7.3. Streams and Business State

For Streams, also inspect `XINFO STREAM`, `XINFO GROUPS`, and when applicable `XPENDING`. Having the right stream entry count while consumer groups, pending entries, or processing offsets are misaligned can still cause duplicate or skipped processing when the application restarts.

Drills should include business-flow smoke tests, such as querying a profile Hash, reading an authorization Set, fetching top-N from a Sorted Set, and reading a Stream in an appropriate mode. Never activate real order/payment workers; if read/write testing is required, use a sandbox app and test keys clearly separated from the initially restored data.

### 7.4. What Snapshots Alone Do Not Solve

An RDB/AOF file **does not replace** a full infrastructure recovery plan. You must independently restore or recreate architectural components:

- `redis.conf`, `maxmemory` / eviction policies, and logical database counts.
- ACLs, users, secrets, TLS certificates, and application network paths; never assume these reside inside data snapshots.
- Redis Modules, module versions, and corresponding module data. Missing modules can prevent Redis from loading data or prevent the app from understanding data types.
- Replica/Sentinel/Cluster topology and service discovery; Java clients must connect to the new endpoints in the right mode.
- Background jobs, connection configs, and application cutover procedures.

## 8. Measuring RTO/RPO and Preserving Evidence

Record timestamps from a single synchronized clock source (e.g., UTC in ISO 8601). Minimum recommended milestones:

| Milestone | Name | Description |
|---|---|---|
| `T0` | Detect/declare | Start of simulated incident or runbook activation |
| `T1` | Select | Eligible backup selected |
| `T2` | Provision | Isolated environment ready |
| `T3` | Load | Redis started and data finished loading |
| `T4` | Validate | Data and application checks PASS |
| `T5` | Service ready | End mark of simulated service recovery |

Calculate `RTO_measured = T5 - T0`. You can also report `load_duration = T3 - load start time` for diagnostics. Do not count `PING` time alone as RTO while omitting infrastructure provisioning, app verification, or cutover tasks.

RPO should be anchored to timestamped data, such as a sequence ID or confirmed business event with a known write time. If the simulated failure occurs at `T_failure` and the restored copy holds its latest change at `T_last_recovered`, then `RPO_measured = T_failure - T_last_recovered`. Distinguish when the application **issued the write** from when persistence durably saved it; AOF `appendfsync everysec` has different loss bounds than periodic RDB snapshots.

If only the backup timestamp is available, record `RPO_estimated` along with the formula and caveats—never label it "measured." AOF generally narrows the data-loss window, but a plain AOF set does not inherently provide recovery to **any arbitrary timestamp**; true point-in-time recovery requires a dedicated design and evidence.

For a drill to hold audit value, retain evidence including at least: Redis image version, `backup_id`, manifest and checksums (redacted of secrets), sanitized restore commands/configs, data load logs, test results, RTO/RPO, defects, and approver.

Example summary in a drill report (illustrative values):

```yaml
drill_id: redis-restore-2026-11-29-001
backup_id: rdb-2026-11-29T10-25Z
source_mode: standalone
restore_mode: rdb
redis_version: "7.2.x"
network_isolated: true
checksum_matches_manifest: true
load_success: true
critical_checks_passed: 18
critical_checks_total: 18
rto_target_minutes: 20
rto_measured_minutes: 18
rpo_target_minutes: 5
rpo_measured_minutes: 5
result: PASS
evidence_location: "restricted://drills/redis/2026-11-29-001"
```

In practice, mark `PASS` only when **all** mandatory verification gates succeed. If 17/18 critical data checks pass, do not use a high pass rate to overlook the remaining failure. The report must specify the FAILED item, owner, remediation deadline, and re-drill date.

## 9. Common Failures and Troubleshooting

| Symptom | Possible cause | Verification/handling in sandbox |
|---|---|---|
| Redis returns `PONG` but has no data | Loaded an empty AOF, wrong `dir`/`dbfilename`, or queried wrong DB | Check startup logs, persistence config, `INFO keyspace`, and `SELECT`/`-n` |
| Redis fails to load AOF | Missing manifest/incremental, file set captured mid-rewrite, truncated log | Compare file list and checksums, test another consistent backup; preserve faulty sample |
| Redis fails to load RDB | Corrupted file, incompatible version, or missing module | Run `redis-check-rdb` on a copy, inspect logs and version/module list |
| TTL keys missing | Keys legitimately expired by restore time | Compare absolute expiration times against backup timestamp |
| Key count matches, but app fails | Wrong schema, namespace, ACL, module, encoding, or endpoint | Inspect samples per data type and run app smoke tests |
| Redis loses restored data while running | Replica auto-resynced from upstream; test scripts overwrote it | Check `ROLE`, `replicaof` config, app connections, and network isolation |
| Restore very slow / OOM | Insufficient RAM/disk, huge AOF, heavy module load | Measure RAM, I/O, load time; separate provisioning time from data load time |
| Cluster starts but keys are missing | Only one shard backed up or invalid slot map | Verify backups for every master, slot map, and inspect each shard |

Especially dangerous is the "get Redis up at any cost" mindset: deleting a corrupted AOF, enabling flags to ignore load errors, or disabling auth without recording data loss. During a drill, errors must be preserved as **evidence** before testing fixes on a **fresh copy** to quantify lost data.

## 10. With Replication, Sentinel, or Redis Cluster

### Replication and Sentinel

A replica may hold a data copy, but must never be allowed to automatically resync from the production primary during a drill: syncing will alter the newly restored data. Boot the restored node in standalone config, removing production replication and Sentinel routes inside the sandbox. If the goal is a failover drill, provision **the full set** of isolated primary, replica, and Sentinels using internal endpoints, then verify promotion, replication lag, and client reconnection behavior.

### Redis Cluster

Redis Cluster divides **16,384 hash slots** across multiple masters. A backup of one master reflects only keys on that shard; it is insufficient to prove **cluster-wide** recoverability.

The extended procedure requires:

1. Collecting matching backups **for every master shard** at an acceptable recovery point, along with topology/slot metadata and cross-shard consistency notes.
2. Provisioning nodes on a private network isolated from production, with sufficient RAM/disk and required modules.
3. Restoring the right data to each shard and building or re-establishing cluster config strictly inside the sandbox; never blindly reuse `nodes.conf` or node addresses still pointing to production.
4. Checking `CLUSTER INFO`, `CLUSTER SLOTS`/`CLUSTER SHARDS`, and `redis-cli --cluster check` against internal endpoints; confirming all required slots are served and sample keys on each master exist.
5. Testing a **cluster-aware Java client** (e.g., Lettuce or Jedis configured for Cluster), measuring `MOVED`/`ASK` redirects, and checking reconnects if the scenario includes failover.

Make the limitation explicit: shard snapshots taken at different timestamps may not represent a globally consistent cluster transaction. For workloads needing cross-shard consistency, add application-level verification rules and backup mechanisms built to satisfy that requirement.

## 11. Drill Schedule and Evaluation Gates

Drills can be scheduled periodically based on data criticality: for instance, monthly for critical systems, after major changes to Redis version, AOF/RDB, topology, backup jobs, Redis clients, or storage architecture, and before high-risk migrations. Actual cadence depends on RTO/RPO, change velocity, and governance requirements.

Suggested `GO/NO-GO` gates in the runbook:

- **G0 — Verifiable backup:** manifest, timestamps, versions, and checksums present; missing means NO-GO.
- **G1 — Isolation confirmed:** zero production connectivity, original backup read-only; failure means NO-GO.
- **G2 — Redis loads data:** restore completes with zero mandatory load errors; failure means FAIL.
- **G3 — Data/function accurate:** all critical checks and app smoke tests pass; failure means FAIL.
- **G4 — DR targets met:** RTO/RPO within thresholds with evidence; otherwise mark FAIL with exact variance.
- **G5 — Safe teardown:** stop containers, revoke temporary credentials, archive evidence under access control, and wipe staging per data retention policy.

Example container cleanup after logs are collected and no further re-runs are needed:

```bash
docker rm -f redis-drill-rdb
docker rm -f redis-drill-aof
```

These commands apply only to **drill containers** and should run only if they were actually created. Destroying staging/encryption keys/temp records must follow evidence retention policies; never delete the original copy in backup storage.

## 12. Hands-On Exercises and Self-Check Questions

**Exercise 1 — RDB with TTL.** Prepare a sandbox Redis containing String, Hash, Set, Sorted Set, and Stream data; create a session key with a 2-minute expiration. Take a snapshot, wait more than 2 minutes, then restore into a second sandbox Redis. Record `INFO keyspace`, `TYPE`, `DBSIZE`, and `PTTL` results and explain why the session key is gone.

**Exercise 2 — Incomplete AOF.** Using a **test copy** of a multi-part AOF backup, intentionally remove an incremental file or the manifest. Start Redis with strict validation enabled, capture error logs, and verify the runbook reports FAIL. Restore the complete AOF copy, run the same checks, and record results.

**Exercise 3 — Measuring RTO/RPO.** Set target RTO to 15 minutes and target RPO to 3 minutes; identify the incident time, recovered data point, and milestones T0–T5 from logs. Calculate results, determine PASS/FAIL, and propose how to shorten the longest step.

Self-check questions:

1. Why can you not conclude a backup succeeded solely from `dump.rdb` existing?
2. In Redis 7+, why must you preserve both the manifest and the AOF component files?
3. Why might an RDB file not be the source Redis uses on startup when AOF is enabled?
4. Why are `PING`, `DBSIZE`, and checksums three distinct checks that still do not fully validate business data?
5. Why can RPO not be accurately confirmed just from the timestamp in a backup filename?
6. For a three-master Redis Cluster, what minimum evidence is needed to prove the entire keyspace can be recovered?
7. Why is `--network none` suitable for testing a single instance but insufficient for a multi-node cluster drill?

## References

- Redis documentation, *Redis persistence*: https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/
- Redis documentation, *INFO command*: https://redis.io/docs/latest/commands/info/
- Redis documentation, *PEXPIRETIME command*: https://redis.io/docs/latest/commands/pexpiretime/
- Redis documentation, *Redis Cluster*: https://redis.io/docs/latest/operate/oss_and_stack/management/scaling/

> **Key takeaway:** A drill passes only when a specific backup can be restored **in an isolated environment**, passes data and application checks, meets the defined RTO/RPO, and leaves auditable evidence.
