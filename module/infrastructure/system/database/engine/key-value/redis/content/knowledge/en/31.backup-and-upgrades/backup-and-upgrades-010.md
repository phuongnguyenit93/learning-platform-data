# Data Reconciliation, Traffic Cutover, and Rollback Planning for Redis Backups and Upgrades

## 1. Context and Objectives

During a Redis upgrade, host migration, transition from standalone Redis to Sentinel/Cluster, or restore from backup, successfully starting the new target instance only proves Redis can run. The system is truly ready to serve traffic only when **data that must be kept has been reconciled**, **the application has been switched to the new target in the proper order**, and **a recovery plan exists if errors occur**.

Redis is a key-value database, yet each data type carries distinct semantics: Strings may hold login sessions or counters, Hashes hold shopping cart attributes, Sets store memberships, Sorted Sets maintain leaderboards, and Streams store events and consumer group states. Alongside these are TTLs, eviction, RDB/AOF persistence, replication, Redis Cluster, and how Java clients maintain connections. Comparing key counts alone cannot prove all of these components transferred accurately.

After this lesson, learners will be able to:

1. Distinguish data that must be preserved verbatim from rebuildable data, and set corresponding RPO/RTO targets.
2. Design reconciliation checks capable of explaining discrepancies from TTLs, concurrent writes, large keys, and Streams state.
3. Build a phased Redis traffic cutover procedure with stop triggers, named owners, and acceptance criteria.
4. Distinguish rollback before opening writes on the new target from rollback after new data exists; select safeguards against losing writes.
5. Execute drills, post-cutover monitoring, and retain evidence sufficient for operations or audits.

## 2. Know Exactly What Data Must Be Preserved

Before choosing a copying technique, answer: is Redis acting as a **rebuildable cache**, a **critical operational data store**, or an **event-streaming backbone**? Assurance levels differ for each role.

| Data type | Examples | Verification level and recovery requirements |
|---|---|---|
| Read-through cache | Product details whose source of truth is the primary database | Acceptable to rebuild from source; measure cache misses, post-cutover DB load, and TTLs |
| Login sessions, tokens | Strings holding sessions, revocation tokens | Verify existence, values, and expiration timestamps; either losing or extending TTLs can cause errors or security issues |
| Counters, quotas | Strings using `INCR`, rate limits | Verify values, TTLs, update ordering, and duplicate/dropped write scenarios |
| Business data | Cart Hashes, permission Sets, priority Sorted Sets | Reconcile thoroughly across critical keys and logical contents; define source of truth on conflicts |
| Queues/streams | Order Streams, consumer groups, and Pending Entries Lists (PEL) | Check entry IDs, payloads, groups, pending consumers, and processing progress; prevent lost or uncontrolled duplicate events |
| Distributed locks | Keys with `SET NX PX` and ownership tokens | TTL and ownership are highly sensitive; prefer controlled expiration/re-initialization or pausing dependent workers during cutover |

For instance, `cache:product:42` can be deleted and reloaded from the primary database. In contrast, `order:sequence` used for sequence generation or the `orders:events` Stream cannot be arbitrarily regenerated if it is the sole record of unprocessed events or state.

Common metrics:

- **RPO (Recovery Point Objective)**: maximum acceptable data loss, measured in time or operations. If the business requires RPO = 0 for acknowledged writes, the plan must prove no writes are missed across the cutover boundary; asynchronous Redis replication alone does not guarantee RPO = 0.
- **RTO (Recovery Time Objective)**: maximum acceptable disruption duration from incident start until the service returns to required operating levels.
- **Rollback window**: the timeframe during which reverting remains feasible and all new writes can still be reconciled. This window can close before old infrastructure is decommissioned because data on the two sides has diverged.

Create an inventory of prefixes/keyspaces, data types, purposes, owners, TTL policies, sources of truth, concurrent write behavior, and priority tiers. For Redis Cluster, the inventory must include hash slots across all primaries; for standalone Redis, account for every logical database in use.

## 3. What a Backup or Replica Alone Does Not Prove

Redis offers several paths to move data to a target, each with different consistency boundaries:

| Approach | What is preserved | Limits requiring verification |
|---|---|---|
| RDB/`BGSAVE` | Point-in-time snapshot at the logical time of fork | Writes occurring after snapshot time are absent from the RDB; must verify save completion and RDB compatibility with target Redis |
| AOF | Sequence of write operations restoring state per append/fsync policy | Still has a data-loss window depending on fsync config; backup operations must account for current AOF layout and rewrites |
| Replica of source | Can continuously receive changes from primary and catch up before cutover | Replication is asynchronous by default; lag and write-loss risks remain; applies only where version and topology support it |
| Logical per-key copy | Can selectively transfer by prefix or data type | `SCAN` does not create a snapshot; concurrent writes, TTLs, large payloads, and auxiliary state easily cause drift |
| Cache rebuild | Boot an empty target and let the app warm it | Can trigger cache stampedes, spike primary DB load, or alter timeout behavior |

**Do not equate a "valid backup" with a "complete migration."** A successfully loaded RDB does not prove writes occurring during restore reached the target, nor does it prove ACLs, `maxmemory` settings, TLS, modules, scripts/functions, topology, or Java connection settings match. Non-data components must be verified and deployed separately.

In version upgrades, check RDB/AOF read compatibility, config syntax, modules, ACLs, clients, and behavioral changes on the target version. Never assume you can downgrade Redis merely by reopening data files written by the newer version. Practical rollback usually relies on a **pre-upgrade backup** and compatible old infrastructure.

## 4. Pre-Cutover Checks

A pre-flight document should cover at least these areas:

| Area | Questions to answer | Evidence |
|---|---|---|
| Data | Which prefixes, data types, DBs, and slots will move? Are there non-TTL keys or large keys? | Classification table, per-primary/DB stats, list of critical keys |
| Persistence | How are RDB/AOF configured? Which backup passed restore testing? | Backup timestamp and outcome, artifact ID, restore drill results |
| Compatibility | Are source/target versions, modules, ACLs, Lua scripts, Redis Functions, and Redis clients compatible? | Compatibility matrix and application test results |
| Topology | Standalone, Sentinel, or Cluster? Enough slots/replicas, stable cluster state? | `INFO replication`, `CLUSTER INFO`, `CLUSTER SLOTS`, and connection diagram |
| Resources | Do target CPU, RAM, disk, persistence I/O, bandwidth, `maxmemory`, and eviction policy meet requirements? | Real load measurements and stress test results |
| Application | How are Java client pools, DNS caching, topology refresh, retries, timeouts, and connection draining configured? | Test configurations and endpoint cutover results |
| Operations | Who authorizes cutover, who signs off on data, who owns the app, and who decides rollback? | Runbook with owners, alert thresholds, communication channels |
| Security | Are auth, TLS, access control, and backup storage protecting sensitive data? | ACL/permission audit and secrets management workflow |

Use the following read-only commands to collect source and target state. Illustrative examples use internal hostnames; run with environment-appropriate auth/TLS and avoid putting passwords in shell history or logs.

~~~bash
# Run against each endpoint (source, target) and record collection timestamps.
redis-cli -h redis-source.internal -p 6379 INFO server
redis-cli -h redis-source.internal -p 6379 INFO persistence
redis-cli -h redis-source.internal -p 6379 INFO replication
redis-cli -h redis-source.internal -p 6379 INFO keyspace
redis-cli -h redis-source.internal -p 6379 INFO stats

redis-cli -h redis-target.internal -p 6379 INFO server
redis-cli -h redis-target.internal -p 6379 INFO persistence
redis-cli -h redis-target.internal -p 6379 INFO replication
redis-cli -h redis-target.internal -p 6379 INFO keyspace
redis-cli -h redis-target.internal -p 6379 INFO stats
~~~

For Redis Cluster, add **CLUSTER INFO** and **CLUSTER SLOTS** on appropriate nodes; verify all 16,384 slots are assigned and the cluster reports healthy status. Running `SCAN` from one Cluster node does not scan the entire cluster: collect across every slot-owning primary or use a Cluster-aware tool. Avoid running full scans with uncontrolled concurrency during peak hours.

## 5. Designing Reliable Data Reconciliation

### 5.1. Establish a Consistent Comparison Point

Common mistake: reading source at 10:00:00 and target at 10:00:10 while source continues receiving writes. Any differing key is not necessarily a copy defect.

There are three ways to establish a reconciliation point, ordered by architectural fit:

1. **Same logical snapshot**: take a snapshot, restore into a test environment, and record the snapshot marker. Suitable for validating backups, though it excludes writes after the snapshot.
2. **Replica caught up to a known source**: compare replication progress only within the same replication lineage; record source/replica offsets, link state, and lag. At cutover, fence source writes, wait for all acknowledged writes to reach target, then run final reconciliation.
3. **Application-level write freeze or fence**: pause relevant write streams, drain in-flight requests, create a cutover mark, and compare while the dataset is quiescent. If using a delta sync mechanism other than replication, maintain a durable, ordered change log with verifiable apply status.

Regardless of method, record the **timestamp, stabilization method, checked scope, and exception list**. `SCAN` over mutating data can return duplicates, skip newly added keys, or reflect no single point in time. Therefore, scanning during active writes works only as a preliminary check; final cutover sign-off requires a consistency barrier.

### 5.2. Layered Comparison, From Cheapest to Deepest

| Verification layer | Method | Valid conclusion |
|---|---|---|
| Topology and health | Check replica links, lag, cluster state, slots, and persistence errors | Target is capable of serving in the planned architecture |
| Aggregate | Key counts per DB/primary, total memory, prefix/type breakdown, count of keys with TTL | Detects missing data blocks or wrong copy scope |
| Targeted sampling | Inspect critical keys, short-TTL keys, large keys, recently written keys, keys near cutover | Catches high-risk discrepancies |
| Full reconciliation | Enumerate keys in a sufficiently stable state; compare key sets and logical values | Proves equivalence within stated scope and checkpoint |
| Application semantics | Test read/write, idempotency ops, event consume and ack, cache-miss paths | Verifies behavior not captured by byte-level data comparison |

**Equal `DBSIZE` does not mean equal data.** Both sides can have 100,000 keys while each misses a different subset. Conversely, differing counts sometimes stem from expiring TTLs or accepted evictions. Never use key count alone as the cutover gate.

### 5.3. Canonicalizing Values by Data Type

To compute per-key checksums, define a **canonical logical representation** and computation partitioning, avoiding reliance on arbitrary return order:

| Redis type | Content to compare | Suggested canonicalization |
|---|---|---|
| String | Raw bytes, potentially binary; counters and text are both Strings | Compare raw bytes; do not coerce automatically to Unicode or numbers |
| Hash | Set of fields and each field's value | Sort by field (byte order), then concatenate length-prefixed field/value pairs |
| Set | All members | Sort members lexicographically by bytes; do not rely on `SMEMBERS`/`SSCAN` order |
| Sorted Set | Members and scores | Sort by member, compare scores using Redis numeric semantics; distinguish missing member from changed score |
| List | Order and all elements | Compare position-by-position, as reordering can alter business meaning |
| Stream | Entry IDs, fields/values, and order; consumer group/PEL state if used | Compare entries and group metadata with dedicated rules |
| Expiring keys | Presence, persistent vs. expiring policy | Compare expected expiration timestamp or `PTTL` adjusted for elapsed time |

You can compute per-key digests and aggregate them by prefix or hash slot to check large datasets without holding all values in RAM. Encoding functions must length-prefix every field to avoid ambiguous concatenation collisions; hash algorithms should be suitably collision-resistant, such as SHA-256. When a digest differs, drill down into the group's key list to report exact discrepancies. Hashing the output of **`DUMP`** is not always suitable as proof of logical equivalence across versions because serialized representations can differ.

Do not overlook data managed by Redis modules; verify whether the module supports backup, restore, replication, and data comparison on the target version.

### 5.4. Handling TTLs in Real Time

Suppose source reads **PTTL = 120,000 ms**. If target is read 20 seconds later, a TTL around 100,000 ms can be completely accurate. Requiring two `PTTL` readings taken at different times to be identical is wrong.

Interpret `PTTL` values properly:

- **-2**: key does not exist.
- **-1**: key exists without a TTL.
- **0 or greater**: remaining time in milliseconds.

Instead of comparing raw `PTTL` deltas across two independent times, convert to an **expected expiration timestamp** using server time and `PTTL`, accounting for network latency, clock skew, and sampling windows. Keys that expired within the observation window should be classified as "valid TTL churn" if proven from the source checkpoint. Never use that label to excuse abnormally extended TTLs or a previously non-expiring key suddenly acquiring a TTL.

When transferring via logical commands, check TTL preservation carefully: copying Strings via plain **`GET`/`SET`** can drop or reset TTLs if expiration is unhandled. **`DUMP`** carries the serialized value while TTL is a separate argument to **`RESTORE`**; the operation must subtract elapsed transfer time so login sessions or rate limits are not accidentally extended. RDB and replication preserve expiration differently and must be tested on your real deployment.

### 5.5. Checking Streams Beyond Entry Count

For Streams, equal **`XLEN`** does not prove equivalence. Reconcile:

- Entry IDs and all fields/values of retained entries; entry ordering and Stream tail.
- Retention/trimming settings such as `MAXLEN`/`MINID` applied by the application.
- Consumer group list, last-delivered ID, and processing progress.
- Pending Entries List (PEL), consumer ownership of pending items, retry/claim policies, and duplicate-execution risks.
- Relationship between event writes, business side effects, and **`XACK`**.

Example: both Redis instances have 10,000 entries in **`orders:events`**, yet the source group processed up to ID A while the target group only reached ID B. Switching consumers immediately could skip or double-process events. Having identical Stream data does not mean consumer group state automatically aligns across all migration methods; inspect explicitly or use a safe group-reconstruction procedure.

~~~bash
# Illustrative read-only commands; run against existing Stream/consumer group.
redis-cli -h redis-source.internal TYPE orders:events
redis-cli -h redis-source.internal XLEN orders:events
redis-cli -h redis-source.internal XINFO STREAM orders:events
redis-cli -h redis-source.internal XINFO GROUPS orders:events
redis-cli -h redis-source.internal XPENDING orders:events order-workers
redis-cli -h redis-source.internal XRANGE orders:events - + COUNT 10
~~~

### 5.6. Logging Discrepancies for Decision-Making

Each discrepancy record should include:

| Field | Meaning |
|---|---|
| Key / prefix / hash slot | Where the discrepancy was found |
| Type, timestamp, source/target | Observation context |
| Category | Missing key, extra key, wrong value, wrong TTL, wrong group/PEL, read error |
| Severity | Critical, high, medium, low by business impact |
| Acceptance basis | E.g., cache rebuildable from another source, key expired on schedule |
| Action | Controlled re-copy, fix sync mechanism, rebuild cache, or halt cutover |
| Sign-off owner | Business owner or data steward |

For critical business keys, **an unexplained discrepancy must be treated as a stop condition**. Never assume "a tiny percentage mismatch" is harmless: a single key tied to payments or inventory limits can cause severe impact.

## 6. Technical Preparation for Traffic Cutover

### 6.1. Define the Authoritative Write Source

Throughout cutover, the easiest-to-control rule is **only one environment accepts authoritative business writes at any given time**. Replicas may be read for comparison, but before cutover all primary writes go to the old source; after cutover all primary writes go to the new target.

Dual-writing to two Redis instances may look like redundancy, yet the two writes do not share an atomic transaction. Network errors, timeouts, retries, or reordered execution can cause divergence—especially for `INCR`, distributed locks, `XADD`/`XACK`, and version-dependent updates. Choose dual-write only when the application has proven idempotency, conflict resolution, drift monitoring, and failure handling via tests.

Agree on **fencing / write barriers**: once authority switches, the old environment must not silently receive leftover writes from stale pools, workers, or background jobs. You can coordinate versioned routing state (epoch), stop workers, block writes via proxies, or adjust access permissions. Updating DNS alone without managing connection pools is insufficient to prevent split-brain.

### 6.2. Inventory Every Application Path That Writes

HTTP requests are not the only writers to Redis. Inventory:

- Java application servers and connection pools;
- background workers, schedulers, and Stream consumers;
- ID allocators, rate limiters, job retries, and session refreshers;
- scripts/functions and dependent services reaching Redis via the old endpoint;
- manual operational scripts capable of direct writes.

When switching endpoints, require all application instances to load the newest configuration, connect to the right topology, and **drain/close old connections**. For Redis Cluster, Java clients must handle **`MOVED`/`ASK`** redirects, refresh topology, and never assume one endpoint represents all hash slots. For Sentinel, test failover detection and primary updates. Short DNS TTLs do not automatically migrate already-open TCP connections to the new host.

### 6.3. Shadow Reads and Canary Phase

A safe workflow can include:

1. **Restore and warm target**: load snapshot, sync subsequent writes, apply config, run health checks.
2. **Shadow reads**: app reads source for real user responses and asynchronously reads target to reconcile; never let target results affect user responses. Rate-limit shadow traffic and avoid leaking sensitive data in logs.
3. **Read-only canary**: selected test requests or read-only endpoints can read target, provided freshness requirements allow any sync lag on target.
4. **Fenced cutover point**: pause source writes, drain in-flight requests/workers, finalize sync and reconciliation; switch both write paths and consistency-sensitive read paths to target.
5. **Open target writes and monitor**: open only once critical clients have picked up the new route or are fenced; confirm zero legitimate writes still hit source.

Never casually split reads 50/50 between old and new once target starts accepting writes, because reading from the old source can return stale data. If complex traffic splitting is needed, enforce read-after-write or sticky routing tested separately.

## 7. Cutover Runbook with Stop Gates

A runbook should be executable and verifiable, not merely aspirational. Adapt the template below to your scale and business needs:

| Milestone | Actions | Gate to proceed |
|---|---|---|
| T-7 to T-1 days | Confirm scope, test restore, verify version/client compatibility, rehearse cutover and rollback | Backup restore-tested; steps and owners assigned |
| T-60 min | Verify source/target health, resources, replication, cluster slots, ACLs, pools; save current routing map | No unresolved persistence/topology errors |
| T-30 min | Run preliminary reconciliation, shadow reads, and discrepancy summary; lock critical key/group list | Zero unexplained critical discrepancies |
| T-10 min | Announce maintenance window, freeze other infra changes, stage write fences and dashboards | Cutover lead and data validator ready |
| T0 | Stop new source writes, drain requests/jobs, lock final offset/delta, run final reconciliation | All acknowledged writes in scope transferred; if lag exceeds limit, abort cutover |
| T0 + a few min | Switch routing atomically by epoch, open target connections/writes, verify valid canary read/write | Zero split-brain, apps and consumers reading/writing right target |
| T+15/T+30 min | Monitor errors, latency, stream backlog, evictions, hit rate, memory, and reconcile new keys | Metrics remain within agreed thresholds |
| Post-observation | Sign off acceptance, retain backups and evidence; decide when to retire rollback path | Data owner and operations approve completion |

Timelines are illustrative, not universal defaults. For zero-write-disruption requirements, a dedicated cutover architecture must prove sync, fencing, and RPO mechanics; never skip consistency locking merely to shorten a pause.

In Java applications, treat routing changes as a **versioned configuration change**, with connection pools pre-initialized for both source and target. A config might look like:

~~~yaml
# Logical coordination config example, not a Redis server file.
redisRouting:
  epoch: 42
  active: target
  sourceEndpoint: redis-source.internal:6379
  targetEndpoint: redis-target.internal:6379
  writeFenceSource: true
~~~

A Java instance may switch to epoch 42 only after authenticating to target, building target pools, and enforcing the source write fence. Routing shifts across multiple instances must be coordinated; flipping a local variable on one instance does not create an atomic system-wide cutover. If automatic retries are enabled, audit commands that could execute twice (e.g., `INCR`, `LPUSH`, `XADD`) when connections drop after server execution but before the client receives a reply.

~~~mermaid
flowchart TD
    A[Backup and test restore] --> B[Target ready, preliminary reconciliation]
    B --> C{Critical discrepancies?}
    C -- Yes --> D[Stop, fix sync]
    D --> B
    C -- No --> E[Shadow reads and client tests]
    E --> F[Fence source writes, drain]
    F --> G{Final sync and reconciliation pass?}
    G -- No --> H[Reopen source, abort cutover]
    G -- Yes --> I[Switch route and fence old source]
    I --> J[Open target writes, observe]
    J --> K{Meets acceptance thresholds?}
    K -- No --> M[Evaluate rollback path based on new writes]
    K -- Yes --> L[Confirm completion]
~~~

## 8. Post-Cutover Monitoring

Compare matched time windows between pre-cutover baseline and post-cutover telemetry. Tie metrics to go/no-go criteria, for example:

| Group | Signals to monitor | Meaning |
|---|---|---|
| Application | Error rate, timeouts, p95/p99 latency, retries, and pool saturation | User impact and Java client health |
| Redis | `connected_clients`, `blocked_clients`, `rejected_connections`, CPU, memory, `evicted_keys`, `expired_keys` | Target has capacity and applies equivalent policies |
| Persistence | `rdb_last_bgsave_status`, `aof_last_write_status` (if used), I/O, and free disk | Durability and post-incident recoverability |
| Replication/Cluster | Link status, offset gap within lineage, slot status, `cluster_state` | Distributed data health |
| Data | Mismatch rate by prefix, wrong critical keys, wrong TTLs, sudden key drops | Detects data loss or value drift |
| Streams | Lag, PEL, redelivery count, unacked events, dead-letter queues if used | Detects skipped or duplicate processing |
| Downstream infra | Primary DB load, cache-miss volume, DNS, and lingering old pools | Detects cascading load and leftover connections |

Thresholds must derive from your system's SLOs and baselines. Illustrative example: "Halt on **any** unexplained mismatch on critical keys; consider rollback if application errors exceed 1% continuously for 5 minutes or p99 rises >30% over baseline." These numbers only illustrate how triggers are set; calibrate before drills.

Monitor **whether the old source still receives writes**. If writes appear on both sides after cutover, a split-brain risk exists; prioritize stopping misrouted writes and identifying the authoritative record.

## 9. Data-State-Driven Rollback Plan

### 9.1. Define Rollback Checkpoints

Rollback is not simply flipping the hostname back. Distinguish three states:

| State at failure time | Rollback feasibility | Decision process |
|---|---|---|
| Before cutover; source remains sole writer | Usually safe to stay on/revert to source | Keep source route, lift write fence, investigate target, reschedule |
| After route switch, but target received zero business writes | Can revert if source is proven unchanged | Block new route, confirm zero writes, revert route to source, reopen source writes |
| Target already acknowledged new writes | Old source may now be stale | Fence writes, gather logs/offsets, reconcile reverse deltas; roll back only if all required writes can be safely applied or business accepts the RPO |

Once new writes exist on target that source lacks, pointing the app back to the old source can **lose transactions already confirmed to users**. When those writes cannot be reliably replayed or reconciled, the safer path may be **roll-forward**: fix issues directly on target, add capacity, patch clients, fail over to a healthy target replica, or recover target via appropriate mechanisms.

Any rollback decision must specify **the source of truth for post-cutover writes**, status of in-flight requests, and impact on non-idempotent operations.

### 9.2. Activation Triggers and Decision Authority

Define triggers beforehand rather than improvising under incident stress:

- Missing critical keys, wrong values, business-impacting TTL errors, or unhandled consumer group drift.
- Misrouting causing concurrent writes to both environments.
- Connection errors, timeouts, or latency breaching SLO even after fast load-shedding mitigations fail.
- Persistence/replication/slot issues on target threatening RPO compliance.
- Java clients unable to maintain connections or track target topology, causing widespread outage.

The incident commander must have authority to **halt traffic expansion** immediately. The data validator decides data-preservation conditions; the application owner handles routing, pools, and workers. Record timestamps, approver, evidence, and data state for every decision.

### 9.3. Illustrative Rollback Runbook

**Branch A — Zero Writes on Target**

1. Block further traffic shifts to target and confirm accepted writes on target equal 0 since cutover.
2. Restore/keep the old route in coordination config, bumping the epoch so instances drop stale configs.
3. Reconnect to the old source and verify business read/write commands and consumers.
4. Resume monitored traffic, verify zero invalid write connections reach target, and document root cause.

**Branch B — Target Already Received Writes**

1. Pause write streams on both sides at the fence, drain in-flight jobs, and preserve logs/backups as evidence.
2. Identify operations acknowledged by target after cutover, including uncertain retries and side effects in external systems.
3. Check whether a durable change log or ordered, idempotent replay mechanism exists; reconcile deltas across critical keys and Streams/PEL.
4. Reopen the old source route only after all required writes are verifiably transferred back. Audit counter increments, stream appends, TTLs, and idempotency to avoid double application.
5. If conditions are not met, maintain write fences or controlled degradation to repair target / roll forward; communicate actual RPO if write loss is possible.

Never wipe one side to "sync cleanly" without a verified recovery plan. Avoid overwriting verified old snapshots with data from a failing target; independent forensic backups aid investigation and recovery.

### 9.4. Conditions to Retire the Rollback Path

Retire old infrastructure and rollback backups only when:

- Target passes functional, load, data, and persistence checks over the agreed observation window.
- Clients, background jobs, and consumers have migrated routes, with zero valid writes hitting the old source.
- New writes have accumulated long enough that reverting is no longer the default option; roll-forward recovery plans exist instead.
- Fresh backups on target have been created, verified, and restore-tested in a suitable environment.
- Business and operations owners sign off, with incident notes and drill lessons documented.

## 10. Practical Case: Redis Upgrade for a Java Ordering App

Suppose a system runs an older Redis and prepares to migrate to a newer Redis. Key groups:

| Key / structure | Purpose | Migration policy |
|---|---|---|
| `session:{userId}`, String with TTL | User login session | Preserve value and expiration; wrong TTL causes mass logouts or overly long sessions |
| `cart:{userId}`, Hash | Shopping cart | Compare all fields/values for active users |
| `cart:active`, Set | Open carts list | Compare member set, ignore order |
| `promotion:rank`, Sorted Set | Promotion priority ranking | Compare both members and scores |
| `orders:events`, Stream | Order events | Preserve entry IDs, payloads, and consumer group state; coordinate with order processor |
| `cache:catalog:*`, String | Product cache | Allowed to re-warm from database with load limits and matching TTL |

**Operational assumptions:** orders and Streams require RPO = 0 for acknowledged operations; product cache may be lost. Old source receives writes until T0; target is preloaded and continuously synced via a rehearsed technical plan.

Before T0, operations runs rate-limited 1% shadow reads, reconciling Hashes/Sets/ZSets/Streams and session expirations. Fifty cache keys differ due to fresh source updates, while zero discrepancies exist in critical groups; cache differences are logged, fixed before lock or accepted under the rebuild policy.

At T0, the system pauses new event generation, lets in-flight checkout requests and consumers finish per policy, locks the source write fence, waits for final delta sync, and runs final reconciliation. After confirming Stream entry IDs and processing state match, the coordinator publishes the new routing epoch, Java clients refresh connections, and the old source is fenced.

Ten minutes later, p99 spikes and consumer lag grows. To decide on rollback, the team must ask: **How many orders were successfully written to target since T0?** If 120 new orders exist that the old source lacks, switching routes straight back will lose acknowledged data. The team must resolve target performance or guarantee full replay of those 120 orders from business logs with idempotency and Streams verification. If zero writes happened after T0, reverting is far simpler.

This scenario shows that reconciliation, traffic cutover, and rollback are three parts of **one data-integrity problem**. Every part must share one definition of "which writes completed" and "which record is authoritative."

## 11. Common Mistakes

1. **Counting keys and declaring success.** Reconcile key sets, values, TTLs, and related metadata instead of relying solely on `DBSIZE`.
2. **Comparing `SCAN` on a mutating source as a snapshot.** Use write fences or delta tracking and consistent checkpoints.
3. **Using `DUMP`/`RESTORE` while accidentally refreshing TTLs.** Preserve absolute deadlines and bound drift for near-expiry keys.
4. **Updating DNS while forgetting Java pools/workers.** Existing TCP connections keep writing to the old environment; manage pools, topology, and fencing.
5. **Enabling dual-write without idempotency or conflict resolution.** One side can succeed while the other times out.
6. **Comparing only `XLEN` without checking consumer groups/PEL.** Stream entries may match while event processing still skips or duplicates.
7. **Treating replicas as a zero-data-loss guarantee.** Account for replication lag, cutover boundaries, failover windows, and durability policies.
8. **Rolling back by flipping endpoints after target took writes.** Must replay/reconcile acknowledged writes or choose roll-forward.
9. **Forgetting to test restoring backups before upgrading.** A backup file on disk does not prove it is restorable.
10. **Decommissioning the source too early.** Removes the rollback path and forensic reference if discrepancies surface late.

## 12. Acceptance Report Template

A post-cutover sign-off report can follow this template:

| Item | Recorded details |
|---|---|
| Change | Request ID, source/target Redis versions, topology |
| Data checkpoint | Snapshot time, offset or write fence, delta sync method |
| Scope | DBs, primaries, slots, prefixes/key types, and exceptions |
| Backup | Secure storage path, checksum, creation time, restore-test outcome |
| Reconciliation | Keys checked, matched digests, open critical/high discrepancies, TTL explanations |
| Streams | Checked entry ID range, groups/PEL, pending counts, and handling decision |
| Application | Java client version, routing epoch, pool and worker checks |
| Monitoring | Baseline/cutover/post-cutover: error rate, p99, cache misses, memory, lag |
| Rollback | Triggers, old source state, post-cutover write count, rollback vs. roll-forward choice |
| Approvals | Data, application, and infrastructure owners; sign-off timestamps |

The report must state **what was checked**, **as of what timestamp**, **by which method**, and **what limitations remain**. A "PASS" lacking reconciliation scope is weak evidence.

## 13. Self-Check Questions

1. Why can two Redis instances with identical `DBSIZE` still be non-equivalent? Describe how to prove it across a key set.
2. When source shows `PTTL = 30` seconds and 5 seconds later target shows `PTTL = 25` seconds, what can and cannot be concluded?
3. Why are `XLEN` and `XRANGE` insufficient to validate a Stream when consumer groups exist?
4. In Redis Cluster, why does running `SCAN` on one node fail to verify the entire dataset?
5. If the new Redis has accepted 200 successful writes that the old Redis lacks, what conditions are required before rolling back to the old Redis?
6. A Java application updated its Redis hostname yet still writes to the old source: name at least three places to investigate.
7. Between a rebuildable cache and non-rebuildable payment counters, how must RPO and acceptance criteria differ?

**Applied exercise:** Write a runbook for a Java service using TTL Strings, Hashes, Sorted Sets, and Streams. Select a consistent checkpoint method; design reconciliation checks, a monitoring table, two cutover abort triggers, and a rollback branch after new writes exist. Rehearse a scenario where target disconnects right after Redis processed an `INCR` while the client timed out: explain how to prevent retries from incrementing the counter twice and prove RPO per business requirements.

**Key takeaway:** Success in a Redis backup or upgrade is measured by data accuracy and application behavior at a consistent checkpoint. Cutover and rollback plans are meaningful only when they specify who may write, which operations were confirmed, and how writes occurring after authority transfer are preserved.
