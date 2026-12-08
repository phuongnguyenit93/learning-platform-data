# Defining RPO, RTO, and Recovery Data Scope in Redis

## 1. Why Define These Before Designing Backups?

Redis is a key-value data system with multiple data structures: `String`, `Hash`, `Set`, `Sorted Set`, and `Streams`. The same Redis cluster can hold rebuildable cache data, login sessions with TTL, deduplication keys, counters, leaderboards, and event queues. **Not all data needs to be recovered in the same way.**

When Redis fails, three questions must be answered using business requirements and test evidence:

1. **How much data loss is acceptable?** This is the Recovery Point Objective, or **RPO**.
2. **How long can the service be disrupted?** This is the Recovery Time Objective, or **RTO**.
3. **What exactly needs to be recovered?** This is the **recovery data scope**, including data, related state, configuration, and dependencies required for the application to function properly.

A `dump.rdb` copy or set of AOF files only has operational value when you can specify **which data it recovers, to what point in time, and within how long**. This is especially critical when taking backups before a Redis upgrade, changing persistence configuration, migrating infrastructure, or preparing a disaster recovery plan.

After this lesson, learners can build a Redis data classification table, set RPO/RTO for each data loss scenario, define recovery scope at the instance/cluster level, and design tests that prove objectives are achievable.

## 2. RPO and RTO: Definitions, Calculation, and Interpretation

### 2.1. Recovery Point Objective (RPO)

**RPO** is the maximum time offset backward from the incident time to the recoverable data point that the business accepts. For example, RPO = 5 minutes means the solution must be able to restore data to a recovery point no older than 5 minutes before the incident, within the committed scope.

In a drill, you can measure:

`Observed RPO = incident timestamp − last timestamp with verified recoverable evidence`

The recovery point must be verified from the backup content or the application's transaction/reconciliation logs. Looking only at the filename or backup start time is not enough. **RPO is not the number of lost records**: there might be no new writes during that interval, yet the system's recovery capability still only reaches the older data point.

RPO = 0 is the requirement for **zero loss of changes acknowledged as successful by the application**. This is a very strong commitment that requires examining the entire write path and durability mechanism. You cannot infer RPO = 0 merely from enabling AOF or having a Redis replica.

### 2.2. Recovery Time Objective (RTO)

**RTO** is the maximum acceptable disruption duration from the start of the incident until the service is restored to a **defined and verified operational level**.

`Observed RTO = timestamp when service meets recovery criteria − incident start timestamp`

This duration typically includes incident detection, root cause triage, coordination, infrastructure provisioning, retrieving the backup, starting Redis, loading data, correctness validation, reconnecting the application, and routing traffic back. The moment the Redis process reports `ready to accept connections` is not necessarily when the application has truly recovered: if critical keys are missing, Streams cannot be processed yet, or the system faces heavy load from cache warming, the business RTO has not ended.

### 2.3. Timeline Calculation Example

~~~text
09:00                  09:14                     09:33
  |                      |                         |
  |-- backup point ----->|-- Redis incident ------>|-- service recovered
  |<--- 14 minutes ----->|<-------- 19 minutes --->|
       Observed RPO               Observed RTO
~~~

Suppose the 09:00 backup is the latest data point that is *actually recoverable*, Redis fails at 09:14, and the application meets operational standards at 09:33. Then the recovery point offset is **14 minutes**, and the recovery time is **19 minutes**. The system **fails** the RPO ≤ 5 minutes target but **meets** the RTO ≤ 30 minutes target.

The two targets can be independent: restoring very fast from an old backup still fails RPO; restoring all data but taking two hours still fails a 30-minute RTO.

## 3. Classifying Redis Data Before Locking Targets

First, determine whether Redis is acting as an **authoritative data source** or a **derived copy** from another system. That role determines whether data loss can be compensated by reloading, recomputing, or reconciling.

| Data group | Key examples and types | Consequence if lost | Recovery direction |
|---|---|---|---|
| Rebuildable cache | `product:123` as `String`, `catalog:*` as `Hash` | Cache miss, increased load on primary DB, increased latency | Usually prioritize RTO and cache warmup speed; cache content RPO may not apply if the source of truth is intact |
| Session / login state | `session:{id}` as `Hash` with TTL | Users are logged out; risk of restoring stale session state | Determine whether re-issuing sessions is allowed; verify token revocation policy and TTL |
| Idempotency / deduplication | `idempotency:payment:{id}` as `String` with TTL | Transactions could be executed multiple times | If related to money or orders, must have durable proof in the source of truth; do not rely solely on Redis copies |
| Streams and consumer groups | `orders:events` of type `Stream` | Lost events, duplicate processing, or missed pending work | Identify event IDs, consumer groups, pending state, replay mechanism, and authoritative event storage |
| Transient state / coordination | `lock:job:123`, rate limit counters | Stuck or expired locks; altered rate-limiting behavior | Usually requires **controlled expiration or reset**, avoiding blind restoration of old locks |
| Aggregated data | `Sorted Set` leaderboards, `Set` collections, `String` counters | Incorrect display or analytics results | Check if recomputable from events or source database; set recovery window by business impact |

These are **guidelines**, not default SLA commitments. For example, a product catalog cache can usually be rebuilt; however, Redis holding a customer's sole balance requires a much stricter policy and an appropriate durability/reconciliation architecture.

### 3.1. Minimum Profile for Each Key Group

Collect the following fields in an inventory table:

| Field | Questions to answer |
|---|---|
| Owner and business function | Which service reads/writes the keys? Who is impacted if keys are lost? |
| Namespace, data type | Key pattern, `String`/`Hash`/`Set`/`Sorted Set`/`Stream`, and location in which instance/cluster? |
| Source of truth | Is Redis the source of truth, cache copy, or transient state store? If rebuildable, from which source? |
| Lifecycle and TTL | How long does the data live? On restore, must the original expiration timestamp be preserved? |
| Consistency | Which keys must be recovered together? Are there relationships with PostgreSQL, Kafka, object storage, or other systems? |
| Consequence of loss / wrong restore | Lost transactions, duplicate processing, logouts, security bugs, wrong results, increased load? |
| Failure scenarios | Single process/node loss, AZ loss, region loss, accidental deletion, corrupted data, failed upgrade? |
| Targets and evidence | RPO, RTO, acceptance criteria, measurement method, and business approver? |

Document both **tolerance for data loss** and **tolerance for bringing stale data back**. For example, restoring a session that a user logged out of before the incident can be more dangerous than requiring them to log in again.

## 4. What Does Recovery Scope Include?

### 4.1. Business Data Scope

Clearly describe whether you need to recover an entire instance, a logical database, all cluster shards, a set of namespaces, or simply rebuild data from another source.

A Redis backup contains data structured according to Redis internals; wanting to restore **only one key pattern** does not mean RDB has a built-in, safe selective restore operation. The usual approach is to restore the backup into an isolated environment, inspect the data, and then transfer only the required keys using a tested procedure—or design instance/cluster separation from the start for groups with different recovery policies.

For **Redis Cluster**, keys are distributed by hash slot across multiple primaries. You must identify all involved primaries/shards, their corresponding backups, slot mappings, and how to reconstruct the topology. Backing up a single node does not represent the entire cluster. If shards are backed up at different times, successfully restoring each shard does not mean you have a transactionally consistent snapshot of the whole system; the application needs reconciliation mechanisms or a coordinated backup checkpoint procedure.

In a single-instance Redis with multiple logical databases, specify the database index. Redis Cluster only supports database 0, so do not use database indices to describe data partitioning in a Cluster.

### 4.2. Data-Related State

For each key group, specify which elements must exist or be reconstructed after recovery:

- **TTL and expiration timestamps:** Redis stores expiration information as absolute timestamps. A key with 10 minutes of TTL remaining at backup time may already be expired when restored 20 minutes later; do not assume TTL duration resets from scratch.
- **Streams:** beyond entries and IDs, verify consumer groups, last-delivered IDs, and pending entries in the restored copy; design retry/ack rules to avoid dropping or executing tasks twice.
- **Cross-key consistency:** for example, `cart:{id}` and `cart_items:{id}`, counters with source records, idempotency keys with payment state; restoring only one side can cause data drift.
- **Security-sensitive state:** revoked tokens, blocklists, distributed locks, quotas; in some cases, old state **must not** be brought back.

Conversely, open client connections, active Pub/Sub subscriptions, and Pub/Sub messages already published without separate storage should not be treated as data recoverable from RDB/AOF. Ad-hoc scripts loaded via `EVAL`, application runtime state, and client memory must also be reloaded or recreated separately. If using Redis Functions, verify whether they are persisted and restored properly by the chosen persistence version/mechanism.

### 4.3. Operational Scope for the Application to Actually Work

Data backups alone are usually not enough to bring up a Redis deployment. The recovery profile also needs:

- A Redis version compatible with the RDB/AOF format, modules, and data types in use; for upgrades, **test both the restore path and the rollback path** in a separate environment.
- `redis.conf` or managed service configuration, persistence settings, memory limits and `maxmemory-policy`, ACL/access permissions, TLS configuration, and procedures to retrieve secrets/certificates from the secrets manager.
- Sentinel/Cluster topology, replicas, hash slots, endpoints, DNS, or Java client connection settings; traffic cutover sequence after recovery.
- Backup location, access permissions, version, checksum, retention policy, copy outside the failure domain, and decryption procedure if backups are encrypted.
- External dependencies that must be resynchronized: primary database, message broker, object storage, authentication service, and cache rebuild mechanism.

Store both the recovery **runbook** and designated owners; if only one staff member or one credential works during an incident, an RTO written on paper may be impossible to execute.

## 5. Mapping RPO/RTO to Failure Scenarios and Redis Technologies

RPO/RTO must be defined per **(failure type, data group)** pair. A configuration sufficient for a single-node failure may be inadequate for accidental deletion or a full region outage.

| Scenario | Suitable mechanism | RPO checkpoints | RTO measurements |
|---|---|---|---|
| Redis process or primary crash | Restart; Sentinel/Cluster auto-elects new primary if conditions met | Redis replication is **asynchronous**: some ACKed writes may not have reached the replica; do not assume RPO = 0 | Detection, quorum, failover, route update, Java client reconnect, application recovery verification |
| Accidental deletion via `DEL`/`FLUSHALL`, bad application writes | Backup from **before the error**, independent copy, controlled replay | Delete commands may also replicate to replicas and be written to AOF; must select a clean recovery point | Fault isolation, clean checkpoint selection, isolated restore, extraction/reconciliation of valid data |
| Loss of disk/host holding Redis and local backups | Off-host or out-of-domain backup copy | Only the latest backup point **successfully transferred and verified** determines the rollback offset | Resource provisioning, backup download, restore, validation |
| Full AZ/region outage | DR in another region, data and configuration ready per target | Replication/backups must truly reside outside the failure scope; account for transfer lag and shard consistency | DR region activation, network and secret setup, traffic shift, dependency checks |
| Failed upgrade or schema/serialization change | Rehearsed pre-upgrade backup and rollback plan | Pre-upgrade backup preserves the pre-upgrade checkpoint, **not** by default subsequent writes | Downtime/rollback duration and data compatibility across versions |

### 5.1. How Do RDB, AOF, and Replication Affect RPO/RTO?

| Mechanism | Recovery value | Limits to factor into RPO/RTO |
|---|---|---|
| **RDB snapshot** | Point-in-time dataset snapshot; often convenient for reloading large datasets | Writes after the snapshot point can be lost; the interval between **successful snapshots** and transfer delay to safe storage determine the actual recoverable point |
| **AOF** | Logs data-modifying operations to replay on startup; can narrow the recovery gap | `appendfsync everysec` typically bounds write loss to roughly one second in many cases, **not an absolute RPO ≤ 1 second or RPO = 0 SLA**; depends on fsync timing, failure mode, and file integrity |
| **RDB + AOF** | Combines snapshot load speed with operation history and flexible recovery options | Must be rehearsed with the exact config and version; AOF load/replay time, file checks, and dataset size can dominate RTO |
| **Replica / Sentinel / Cluster** | Increases availability and provides automatic failover for certain failures | Replicas can lag and replicate accidental deletes; **replication does not replace backups** and does not inherently provide historical recovery points |

When using Redis 7 or later with multi-part AOF (base/incremental AOF plus manifest), you must preserve a **consistent file set according to the manifest**, avoiding copying individual files while the system is rewriting or writing. For RDB, ensure the snapshot has completed, verify snapshot status, checksum/hash, and test loading it; merely seeing a `dump.rdb` path does not prove the backup is usable.

Some safe observation commands on a test instance:

~~~bash
# Persistence status and recent snapshot/AOF info.
redis-cli -h redis.internal -p 6379 INFO persistence
redis-cli -h redis.internal -p 6379 LASTSAVE

# Role and replication status; output reflects only a point-in-time observation.
redis-cli -h redis.internal -p 6379 INFO replication

# If using Redis Cluster, inspect nodes and slot distribution.
redis-cli -h redis-node.internal -p 6379 CLUSTER NODES

# After restore, inspect sample TTL and consumer group state.
redis-cli -h redis.internal -p 6379 PTTL session:example
redis-cli -h redis.internal -p 6379 XINFO GROUPS orders:events
~~~

Read fields such as `rdb_last_bgsave_status`, `aof_enabled`, `aof_last_write_status`, `LASTSAVE` timestamp, and replica status to detect risk signs. These commands **do not prove** off-host backups have completed, do not measure cluster-wide RPO, and do not substitute for a restore test. Combine them with logs, manifests, checksums, and business verification tests.

### 5.2. Dataset Size Affects RTO

A feasible RTO must be measured with dataset size, shard count, and load close to production. Loading RDB/AOF, rebuilding indexes/data structures, replaying AOF, verifying data, and warming caches all take time. Growing backup sizes or downloading over slow networks can push recovery time past estimates.

Example breakdown of a **30-minute RTO target** for a test environment restore:

| Phase | Illustrative budget |
|---|---:|
| Detection, scope determination, and restore decision | 4 minutes |
| Instance provisioning, config, and permissions setup | 5 minutes |
| Download, verification, decryption, and backup load | 12 minutes |
| Data verification, Java client connection, and smoke test | 6 minutes |
| Traffic shift and time buffer | 3 minutes |
| **Total** | **30 minutes** |

These are **hypothetical planning numbers**, not default Redis speeds. Measure them during drills; if the actual p95 restore time exceeds budget, change the design (warm standby replica, backups closer to the DR region, higher bandwidth, sharding/splitting data, optimizing restore steps, etc.) or adjust targets with the business owner.

## 6. Example Target Setup for an Ordering System

Suppose a Java service uses PostgreSQL to store orders and uses Redis for product cache, login sessions, idempotency keys, and a task-processing `Stream`. The following matrix is **only an example negotiated with the business**, not a fixed recommendation:

| Scope | Scenario | Target RPO | Target RTO | Assurance / recovery approach |
|---|---|---:|---:|---|
| Cache `catalog:*` | Redis node loss | Not applicable to cache content | 10 minutes | Provision new Redis, cache misses read PostgreSQL; control thundering-herd load |
| Session `session:*` | Redis data loss | Session loss allowed; do not restore revoked sessions | 15 minutes for normal login function | Users log in again; verify token revocation mechanism |
| `idempotency:checkout:*` | Key loss / accidental deletion | Zero duplicate payments accepted | 30 minutes | Unique transaction table in PostgreSQL with unique constraint and idempotency logic; Redis is an acceleration layer |
| `orders:events` Stream | Node loss or backup restore | Zero loss of confirmed business events | 30 minutes | Durable event/outbox in an appropriate database or broker; replay and deduplicate by ID |
| Leaderboard `ranking:*` | Redis region loss | 60 minutes | 2 hours | Recompute from durable transactions/events and verify rankings |

In the idempotency and Streams rows, instead of attaching a small RPO number solely to Redis, the business requirement is stated as an **invariant**: no duplicate payments, no lost confirmed events. If the current design keeps the authoritative data only in Redis with standard asynchronous replication/AOF, there is no basis to commit to those invariants. You must change the write path, durable source, or reconciliation mechanism before accepting the targets.

### 6.1. Regional Outage Example: Having a Backup Is Not Enough

Suppose an RDB backup is taken every 15 minutes but transferred to the DR region only every 30 minutes. The primary region loses connectivity at **12:22**; the latest verified backup in the DR region has a data point from **12:00**. The service is restored and passes verification at **12:58**.

- Observed RPO in the DR region = 12:22 − 12:00 = **22 minutes**.
- Observed RTO = 12:58 − 12:22 = **36 minutes**.
- If the commitment is RPO ≤ 15 minutes and RTO ≤ 30 minutes, **both targets fail**, even though the local snapshot schedule runs every 15 minutes.

If the figures come from filenames without ever testing a restore, this is only an *estimate*. To conclude, you must confirm the backup is clean, loadable, and reconciled against the last data/transaction ID marker. This example shows why **backup creation schedule**, **arrival time in safe storage**, and **recoverable data point** are three milestones that must be tracked separately.

## 7. Building Recovery Tests and Runbooks

### 7.1. Lock Down Success Criteria Before the Drill

A good test needs controlled inputs. Before taking the backup, record a sample set of keys covering all data types, TTLs, Stream IDs, consumer groups, and transaction IDs in the source system. Pick a few writes as post-snapshot markers. For a Cluster, record a manifest with shards/primaries, versions, backup timestamps, storage locations, and checksums for each part. Synchronize clocks across machines and define a standard time source so RPO/RTO calculations are auditable.

Define **business recovery criteria**: read/write APIs work correctly, customers can log in or receive valid new sessions, no duplicate payments occur, Streams can resume processing with retry/dedup mechanisms, TTLs and security policies are intact, and error rates and latency are within bounds. TCP readiness or a successful `PING` alone is not enough.

### 7.2. Sample Runbook

1. **Detect and timestamp the incident:** record start time, symptoms, affected data groups, traffic routes, and the person authorizing recovery.
2. **Isolate the root cause:** if accidental deletion/bad writes occurred, stop the source from propagating more errors; never restore blindly over an environment actively receiving writes.
3. **Choose the strategy and recovery point:** failover/restart, rebuild from source of truth, or restore from backup; verify the backup is outside the incident scope, along with its timestamp, checksum, retention, and access permissions.
4. **Prepare an isolated environment:** provision Redis with the matching version/config/modules, access secrets, and appropriate topology; test loading the RDB/AOF using the rehearsed method while retaining rollback capability if needed.
5. **Reconcile contents:** verify key counts and sample keys per namespace, data structures, TTLs, Stream IDs/consumer groups/pending entries, consistency with the database, and the blocklist of security keys that must not be resurrected.
6. **Bring the application online:** initialize the Java client, verify retries and connection pool, run smoke tests, perform rate-limited cache warmup, shift traffic gradually, and monitor errors, latency, and replication lag.
7. **Record timestamps and evidence:** latest recoverable data timestamp, timestamp when the application met criteria, observed RPO/RTO, variance against targets, and remediation items.

Do not run recovery tests against production to evaluate a procedure. Use an isolated copy and handle data per security policy; if a live traffic failover drill is required, it needs a separate approved operational plan.

### 7.3. Target and Evidence Template

~~~yaml
# Example policy document for a data group (not redis.conf)
workload: checkout
owner: ordering-team
redis_role: derived-state
key_patterns:
  - "idempotency:checkout:*"
authoritative_source: postgresql-orders
recovery_scope:
  - redis-key-namespace
  - database-transaction-records
  - application-idempotency-logic
incident: regional-outage
rpo_target_seconds: 300
rto_target_seconds: 1800
acceptance:
  - "No duplicate payment processing on replay"
  - "Checkout API operational and latency within threshold"
evidence:
  - "backup manifest, last recoverable checkpoint, checksum"
  - "restore logs and smoke test completion timestamp"
  - "transaction ID reconciliation between application and database"
~~~

In this example, `rpo_target_seconds: 300` is a target to be tested; it does **not** mean a Redis backup alone guarantees 5 minutes. The "no duplicate payment processing" criterion must be proven by the transactional system and application logic, even if Redis loses all idempotency keys.

### 7.4. Post-Drill Report

| Metric to record | Evidence |
|---|---|
| Simulated incident and blast radius | Incident ID, failure timestamp, list of namespaces/shards |
| Latest recoverable data point | Reconciled marker write/transaction ID and timestamp; do not rely solely on file mtime |
| Observed RPO | Delta between failure timestamp and recoverable data point, compared against per-group targets |
| Observed RTO | Delta between failure timestamp and time when smoke tests + required traffic/latency are achieved |
| TTL, Streams, cross-system state | Reproducible check results, defects found, and handling steps |
| Backup and restore reliability | Manifest, checksums, versions, decryption capability, and successful load logs |
| Outcome | Pass/fail, root cause, corrective actions, and next drill date |

Measure across multiple relevant scenarios: single-node loss, host data loss, accidental deletion, regional outage, and post-upgrade rollback. These scenarios may require **different recovery points and procedures**, so each must have separate results.

## 8. Common Misconceptions

| Misconception | Correct understanding |
|---|---|
| "Having a replica means no data loss" | Redis replication is asynchronous; recent writes before failure may not have reached the replica, and accidental deletes can propagate to replicas |
| "AOF everysec guarantees RPO = 1 second" | This is an fsync policy, not an absolute guarantee under all failures; must be measured and supplemented when business requirements are stricter |
| "Backing up every 15 minutes means RPO is 15 minutes" | Must account for **successful and usable backups**, safe transfer arrival time, replica lag (if backing up from a replica), and load capability |
| "PING succeeding means RTO is met" | RTO stops only when the service and critical data meet practical usability criteria |
| "Restoring all of Redis is the safest option" | Can resurrect revoked tokens, stale locks, or overwrite newer data; scope must be chosen based on business correctness |
| "Restoring one shard is enough for Cluster" | Data is distributed across primaries; requires a complete manifest, topology, and cross-shard consistency checks |
| "Pre-upgrade backup guarantees rollback" | Must verify version/format compatibility, modules, post-upgrade writes, and the restore path in a test environment |

## 9. Applied Exercise

A system has a Redis Cluster with 3 primaries and 3 replicas. Redis holds `cache:product:*` (derived from PostgreSQL), `session:*` (30-minute TTL), `idempotency:order:*` (24-hour TTL), and `orders:events` (Redis Streams). RDB snapshots are taken every 20 minutes and transferred to another region every 40 minutes; AOF is enabled with `appendfsync everysec`. At 16:30, the primary region goes completely down; the latest loadable off-region backup contains data up to 16:00; the new system starts serving orders at 17:15.

Determine:

1. What are the **observed RPO and RTO in this regional outage**? Can you cite AOF or the replicas located inside the lost region to claim a one-second RPO?
2. Which namespaces can be reloaded from another source? For `idempotency:order:*`, what mechanism is needed to prevent duplicate orders?
3. Backups from which primaries must be taken? What checks are needed to confirm Stream data can continue processing correctly?
4. If targets are set to RPO ≤ 10 minutes and RTO ≤ 30 minutes for a regional outage, what needs to change in the current design and procedures?

**Verification hint:** Observed RPO is **30 minutes** (16:30 − 16:00); observed RTO is **45 minutes** (17:15 − 16:30). Both miss the new targets. The calculation assumes the 16:00 point has been verified recoverable; for a regional outage, data residing only in the primary region does not meet DR requirements. You need to evaluate durable transaction sources, cross-region copies, transfer delay, complete shard backups, replay/dedup mechanisms, and real restore drills.

## 10. Key Takeaways

- **RPO** sets the limit on how far back the recovery data point can be; **RTO** sets the limit on disruption duration until the service is usable.
- Define requirements by **data group and failure scenario**; before that, know whether Redis is the source of truth or a rebuildable copy.
- Recovery scope covers keys/types/TTLs, Streams and related state, all required shards, configuration, access permissions, versions, and application dependencies.
- **Failover, replication, RDB, AOF, and independent backups solve different parts of the problem.** Only a recovery test with business reconciliation proves the commitment.
- Every target must be backed by evidence: recovered data timestamp, smoke test completion time, checksums/manifest, defects found, and pass/fail outcome.
