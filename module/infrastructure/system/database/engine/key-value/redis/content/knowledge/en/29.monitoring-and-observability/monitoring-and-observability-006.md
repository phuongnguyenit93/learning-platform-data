# Monitoring Persistence, Replication, Sentinel, and Cluster in Redis

## 1. Problem: Redis Replies PONG, Yet the System Is Still Unsafe

An online learning platform runs a Java API serving course details, sessions, progress Strings/Hashes, permission Sets, leaderboard Sorted Sets, event Streams, and TTL caches. It uses Redis primary–replica, Sentinel, or Redis Cluster for high availability. Dashboards show only `PING PONG` and Redis CPU. During an incident, any of the following can still happen while an endpoint answers `PONG`:

- AOF is returning write errors or the last RDB snapshot is stale; writes lack expected durability.
- A replica is running yet disconnected from the primary, serving stale reads.
- Sentinel answers queries yet lacks quorum/majority to coordinate a failover.
- Redis Cluster has healthy primaries yet lost slot coverage, or a shard has no remaining backup replica.
- Java clients hold connections to the old primary and receive `READONLY` or `MOVED`, causing user-facing errors even after Redis elected a new primary.

Therefore, **observability** is not merely collecting lots of metrics. It is the ability to reason accurately about **what is happening, who is affected, how severe it is, and what to do next** from metrics, logs, events, traces, and topology state.

This lesson belongs to the **Monitoring and Observability** chapter of the `DATABASE_ENGINE_KEY_VALUE_REDIS` module, covering Redis key–value and String, Hash, Set, Sorted Set, Streams, TTL, persistence, replication, clustering, Java clients, and performance diagnostics. The direct topic is **monitoring persistence, replication, Sentinel, and Cluster**. No additional special notes apply.

### Learning Outcomes

After completing this lesson, you can:

1. Interpret RDB/AOF signals accurately, detect snapshot/rewrite failures, and recognize the gap between runtime state and genuinely durable data.
2. Monitor replication from **both primary and replica sides**, distinguishing link state, offsets, lag, backlog, and full/partial resyncs.
3. Distinguish Sentinel reachability, `sdown`/`odown` states, quorum, majority, failover, and client discovery.
4. Inspect Cluster slot coverage, membership, `PFAIL`/`FAIL`, node/replica mapping, redirects, and per-shard serving health.
5. Design dashboards and alerts that minimize false positives with clear severity, duration, owners, and runbooks.
6. Correlate Redis metrics with HTTP p95/p99, error rates, cache hits/misses, business data correctness, and RPO/RTO.
7. Practice observability using **read-only status commands**; inject faults only in isolated labs.
8. Avoid falsely claiming that `PING`, `INFO`, or a successful `WAIT` guarantees zero data loss.

## 2. Observability Map: Data, Coordination, and User Experience

An HA Redis deployment spans multiple layers with distinct responsibilities:

```text
                       Users / HTTP API
                                 |
                  Java service, Lettuce/Jedis, tracing
                                 |
                     Redis data connections
                +----------------+----------------+
                |                |                |
          Primary Redis    Replica Redis     Redis Cluster shards
          INFO persistence  INFO replication  CLUSTER INFO/NODES
                |                |                |
             RDB/AOF       replication stream   cluster bus/gossip
                |
              Disk / filesystem / storage service

   Sentinel processes (if Sentinel is deployed)
         | monitor, quorum, failover, discovery |
         +-----------> Redis primary/replicas   |

Exporter/collector ---> time-series metrics + logs + traces
                                    |
                       dashboards / alerts / on-call runbooks
```

Not every deployment runs both Sentinel **and** Cluster. Sentinel typically manages primary–replica groups without Cluster; Redis Cluster handles membership and failover internally. This lesson compares both models so you pick the right observability methods for your topology.

### 2.1. Five Signal Types

| Signal | Examples | Question Answered |
|---|---|---|
| **Metrics** | Memory, offsets, cache miss/s, AOF errors, slots fail | Is health degrading over time? |
| **Logs** | Full resync, AOF write error, promotion | Why and when did state change? |
| **Events** | Sentinel `+switch-master`, Cluster role/epoch changes | Did a coordination event happen? |
| **Traces** | HTTP span -> Redis `GET` -> DB fallback | Which step impacted the user? |
| **Synthetic probes** | Test key read/write with TTL in a lab/dedicated namespace | Is the client-to-data-node path actually usable? |

Never rely on a single signal. For instance, logs may show a replica reconnected while app traces still report `READONLY` because the connection pool has not refreshed: the fault lies in **client routing**, not replication itself.

### 2.2. Separate Control Plane and Data Plane

- **Data plane:** Redis primaries/replicas handling `GET`/`SET`/`HSET`/`XADD` and serving data.
- **Sentinel control plane:** tracks primary groups, monitors health, coordinates failovers, and answers discovery queries for the active primary.
- **Cluster control plane:** gossip, slot ownership, configuration epochs, and replica elections.
- **Application/client:** handles errors/redirects, updates connections, and executes business retries.

**A healthy control plane does not mean the data plane is writable.** Conversely, a primary answering `PING` does not prove HA still has quorum or healthy replicas.

### 2.3. Label Within Safe Cardinality Bounds

Metrics should distinguish:

```text
environment: staging | production
service: learning-api
redis_deployment: learning-cache
redis_instance: stable node identity
role: primary | replica | sentinel
shard: slot group / bounded identifier
availability_zone: zone-a | zone-b | zone-c
```

Never attach raw Redis keys, tokens, session IDs, student IDs, or URLs containing sensitive data as time-series labels: doing so leaks data and causes unbounded cardinality growth. Since `role` can change **after failover**, keep a stable `instance`/`node-id` label to compare history accurately.

## 3. Reading INFO persistence: Server-Side Durability Status

On a Redis data node with observation permissions, run:

```bash
redis-cli -h 127.0.0.1 -p 6379 INFO persistence
```

**This command is read-only**; the host/port shown is for a local lab and must be replaced with an authorized endpoint in real systems. In Cluster mode, query **each relevant primary and replica**, not just one node.

### 3.1. Key Fields to Monitor

| Field (version-dependent) | Description | Interpretation |
|---|---|---|
| `rdb_bgsave_in_progress` | Is a background RDB save running? | `1` during a scheduled snapshot is not an error by itself |
| `rdb_last_bgsave_status` | Outcome of the last background RDB save | `err` requires investigation if RDB is part of durability policy |
| `rdb_last_save_time` | Unix timestamp of the last successful snapshot | Compare against current time and expected snapshot cadence |
| `rdb_last_bgsave_time_sec` | Duration of the last save | Unusual spikes suggest contention or resource limits |
| `rdb_changes_since_last_save` | Changes since the last qualifying save per Redis | Not an exact count of "at-risk business transactions" |
| `rdb_current_bgsave_time_sec` | Duration of an active save, if present | Detects stalled or long-running saves |
| `latest_fork_usec` | Latest fork latency (microseconds) | Can impact tail latency |
| `aof_enabled` | Is AOF enabled? | Does not mean AOF is healthy or fsynced |
| `aof_rewrite_in_progress` | Is an AOF rewrite running? | Monitor CPU, disk, and memory |
| `aof_last_bgrewrite_status` | Outcome of the last AOF rewrite | `err` requires checking logs and storage |
| `aof_last_write_status` | Status of recent AOF writes, when provided | `err` must be handled according to severity |
| `aof_delayed_fsync` | Count of delayed fsyncs recorded by Redis | Track deltas over time and correlate with latency/disk |
| `aof_pending_bio_fsync` | Pending background fsync jobs | Sustained growth suggests storage bottlenecks |
| `aof_current_size` | Current AOF size (per version accounting) | Storage usage, growth, rewrite planning |
| `aof_base_size` | Base size referenced for rewrites | Not "unpersisted bytes" |

**Not every Redis version exposes every field**, and Redis 7.x introduces multi-part AOF with different file layouts than older versions. Verify `INFO persistence` against your target version before writing exporters or parsers.

### 3.2. INFO persistence Is a Status Snapshot

`rdb_last_bgsave_status:ok` reflects **the last completed snapshot**, not writes arriving afterward. `aof_enabled:1` only means AOF is enabled, not that every write is fsynced or safe from disk failure.

Example:

```text
rdb_last_bgsave_status:ok
rdb_last_save_time:1730000000
rdb_changes_since_last_save:150000
```

These values are **illustrative**; never treat that static Unix timestamp as "current time." Ask: How old is the snapshot, what is the target cadence, how many mutations occurred since, and where do primary data and backups live?

## 4. Monitoring RDB Against Data Policy

An RDB snapshot is a point-in-time image of the dataset. It aids restarts and recovery, but **does not record writes after the snapshot timestamp**.

### 4.1. Three RDB Check Areas

1. **Running on schedule?** Track `rdb_last_save_time` and intervals between successful snapshots.
2. **Completing cleanly?** Inspect `rdb_last_bgsave_status` and logs for filesystem/fork errors.
3. **Impacting operations?** Watch duration, `latest_fork_usec`, CPU, RSS, disk I/O, copy-on-write, and HTTP p99.

Do not alert immediately on `rdb_bgsave_in_progress=1`, as it is expected behavior. Alert when **duration exceeds target, saves fail repeatedly, resources saturate, or service quality drops**.

### 4.2. RDB Freshness Is Defined by Policy

Suppose policy expects a successful snapshot at least every 15 minutes (example only):

\[
\mathrm{RdbAgeSeconds}=t_{\mathrm{now}}-t_{\mathrm{lastSuccess}}
\]

Alert if `RdbAgeSeconds` exceeds 15 minutes plus operational tolerance. However, if the workload has zero writes and snapshots only trigger after change thresholds, an older RDB is not an error without checking save rules.

**RDB age is not actual achieved RPO.** RPO depends on persistence mode, replication, backups, failure timing, disk health, and application semantics. When AOF is enabled, RDB metrics alone do not reflect overall durability.

### 4.3. When RDB Fails

Possible causes:

- Full disk or read-only filesystem.
- Insufficient memory for fork/copy-on-write.
- Directory permission issues or snapshot size limits.
- High storage latency or I/O errors.
- Container memory/disk limits causing OOM kills.

Correlate logs, system metrics, and `INFO persistence`. With `stop-writes-on-bgsave-error yes`, RDB errors cause Redis to reject writes—a **write-availability outage**, not merely a "backup warning."

### 4.4. Test Data and Production Data Differ

Never extrapolate a "1-second RDB save" from a 100 MiB lab to a write-heavy 60 GiB production server. Dataset size, write rate, filesystem performance, fork/CoW overhead, and memory headroom must match production before capacity planning.

## 5. Monitoring AOF: Enabling AOF Does Not Guarantee Safe Data

The Append Only File logs mutations to support dataset recovery per policy. Fsync modes trade performance against durability; not every write hits physical disk the instant the app gets `OK`.

### 5.1. Different Configuration Profiles

```conf
appendonly yes
appendfsync everysec
```

This is an **example** periodic fsync policy, not a mandatory rule. `always`, `everysec`, and `no` carry distinct semantics, and disk caches, OS layers, infrastructure, and failovers all affect actual recoverability.

Monitor together:

- `aof_enabled` matching desired policy.
- `aof_last_write_status` (if present) and `aof_last_bgrewrite_status`.
- **Delta/rate** of `aof_delayed_fsync`, not just cumulative total.
- `aof_pending_bio_fsync` and `aof_pending_rewrite` when provided.
- Disk utilization, free space, fsync latency, and filesystem errors.
- Rewrite progress, duration, and pre/post-rewrite states.

### 5.2. Why AOF Rewrites Require Dedicated Observation

Redis rewrites the AOF to compact history while preserving the dataset. During rewrite, the server uses extra CPU, memory, and I/O, which can hurt tail latency. A successful rewrite **does not mean** external business transactions are consistent, and a failed rewrite does not automatically mean immediate data loss.

```text
Normal state:
  aof_rewrite_in_progress:0
  aof_last_bgrewrite_status:ok

During rewrite:
  aof_rewrite_in_progress:1
  disk/write load rises

After rewrite:
  aof_rewrite_in_progress:0
  inspect last status, size and logs
```

### 5.3. Distinguishing Three Alert Tiers

| Signal | Suggested Severity | Rationale |
|---|---|---|
| AOF disabled when policy requires it | **Configuration/durability Critical** | Policy compliance violated |
| AOF write status error | **Critical** if Redis holds non-reconstructible state | Risk of write failures or lost durability |
| Single AOF rewrite error | **Warning/Critical depending on consequence** | Investigate promptly, distinct from immediate write-path failure |
| Sustained rising delayed fsync with disk latency | **Warning**, escalate if SLO/RPO impacted | Storage pressure or slow fsyncs |
| Fast AOF growth nearing free disk exhaustion | **Early Warning**, Critical well before 100% | Prevent outage from full disk |

These severities are a **design framework**, not Redis defaults. Rebuildable caches make different trade-offs than critical state stores.

### 5.4. Never Infer RPO from an Fsync Counter Alone

Rising `aof_delayed_fsync` shows Redis encountered delayed fsyncs, **not how many business records are guaranteed lost**. Correlate write timestamps, client ACK semantics, fsync policy, persistence status, backups/replication, and restore tests.

## 6. Persistence: Designing SLIs and Alert Conditions

An operations team should write a **persistence policy** before writing alerts. Example:

```text
Dataset learning-cache:
  Source of truth = PostgreSQL
  Redis = rebuildable cache
  Persistence = best effort for faster warm restarts

Dataset learning-session:
  Redis = session state with short RTO
  Persistence/replication policy = aligned with accepted risk
  RPO = product-defined target

Dataset payments-ledger:
  Source of truth = transactional database/ledger
  Redis = read acceleration, does not guarantee exactly-once alone
```

These policies illustrate varying priorities, not a recommendation to keep critical sessions solely in Redis. **Never treat Redis replication or AOF as an automatic substitute for backups and transactional ledgers.**

### 6.1. Recommended Persistence SLIs

| SLI | Calculation / Source | When Meaningful |
|---|---|---|
| RDB last-success age | `now` − `rdb_last_save_time` | When policy mandates periodic snapshots |
| RDB failed save count | Event logs / save status over interval | Detects repeated failures alongside `rdb_last_bgsave_status` |
| RDB save duration | `rdb_last_bgsave_time_sec`, logs/timers | Tracks write bursts, fork, storage contention |
| AOF enabled compliance | `aof_enabled` vs. desired state | Detects configuration drift |
| AOF write health | `aof_last_write_status` if available | Tracks write-path durability |
| AOF delayed fsync rate | Δ`aof_delayed_fsync` / Δt | Detects sustained storage lag |
| Disk-free headroom | Free bytes, AOF/RDB growth rate | Prevents disk exhaustion |
| Fork stall | `latest_fork_usec`, Redis/HTTP latency | Connects persistence to p99 spikes |
| Restore exercise success | Recorded restore drill outcomes | Real recovery proof beyond metrics |

**If policy disables RDB**, alerting on "snapshot too old" is a false positive. If AOF is intentionally off on a rebuildable cache, `aof_enabled:0` is not an incident. Alerts must reference desired configuration.

### 6.2. Align Thresholds to Targets Rather Than Generic Numbers

For an RDB policy requiring "a successful snapshot at least every 15 minutes when changes exceed threshold":

- **Informational:** snapshot running within normal duration.
- **Warning:** gap since expected snapshot widens, or latest save failed.
- **Critical:** write failures caused by persistence errors, no recovery path within RPO, or disk nearing exhaustion within incident response time.

Apply hold durations (e.g., 2–5 minutes), hysteresis, and maintenance suppressions—yet **never over-delay** clear write-path failures.

### 6.3. An Alert Does Not Equal Confirmed Data Loss

An "AOF write error" event signals **risk or failure on the persistence path**, not proof that specific business transactions were lost. Conversely, clean metrics do not make data loss impossible. Durability is proven by snapshot/AOF restore drills, backups, and authoritative source reconciliation.

## 7. INFO replication: Observing Primary and Replica from Both Sides

On each Redis data node:

```bash
redis-cli -h 127.0.0.1 -p 16379 INFO replication
redis-cli -h 127.0.0.1 -p 16380 INFO replication
```

In a lab, assume port 16379 is primary and 16380 is replica. In production, **never assume role from a static hostname/port**: Sentinel or Cluster failover may have swapped roles.

### 7.1. Sample INFO on a Primary

```text
# Replication
role:master
connected_slaves:1
slave0:ip=127.0.0.1,port=16380,state=online,offset=1800000,lag=1
master_failover_state:no-failover
master_replid:abcdef...
master_repl_offset:1810000
repl_backlog_active:1
repl_backlog_size:1048576
repl_backlog_first_byte_offset:760000
repl_backlog_histlen:1048576
```

This is an **illustrative sample**, not output from a live server. Exact fields vary with Redis version and config.

| Field | How to Read | Common Mistake |
|---|---|---|
| `role:master` | Queried node is primary | Assuming the whole cluster has only one primary |
| `connected_slaves` | Connected replicas known to primary | Treating 1 replica as sufficient cross-AZ HA |
| `slave0:...state=online` | Primary sees replica as online | Assuming online means 0 lag or fsynced |
| `slave0:...offset=...` | Replica offset acknowledged per protocol | Treating offset as record count |
| `slave0:...lag=...` | Seconds since last qualifying ACK | Treating it as per-write replication latency |
| `master_repl_offset` | Primary's current replication stream offset | Subtracting offsets across different histories |
| `master_replid` | Replication history identifier | Ignoring history changes across failover |
| `repl_backlog_size` | Configured backlog capacity | Assuming the entire size is currently populated |
| `repl_backlog_histlen` | Actual buffered history currently held | Treating it as durable disk storage |

### 7.2. Sample INFO on a Replica

```text
# Replication
role:slave
master_host:127.0.0.1
master_port:16379
master_link_status:up
master_last_io_seconds_ago:0
master_sync_in_progress:0
slave_repl_offset:1800000
slave_read_only:1
connected_slaves:0
```

Reading:

- `master_link_status:up`: replica sees an active link to upstream.
- `master_last_io_seconds_ago`: seconds since last I/O with primary, **not absolute data staleness**.
- `master_sync_in_progress:1`: initial/full synchronization is running; the replica may not be ready for reads.
- `slave_repl_offset`: replica stream position; only comparable within the same replication history.
- `slave_read_only:1`: replica is read-only and rejects normal application writes.

The names `master`/`slave` appear in the Redis wire protocol and legacy fields; conceptual explanations use **primary/replica**. Do not misinterpret legacy field names as different roles.

### 7.3. Combine with ROLE Instead of Trusting Hostnames

```bash
redis-cli -p 16379 ROLE
redis-cli -p 16380 ROLE
```

`ROLE` reports role and progress fields. It is great for incident checks yet still a **point-in-time snapshot** that can change between two commands during failover. Applications must never treat a single `ROLE master` response as a permanent guarantee that the endpoint stays writable.

## 8. Measuring Replication Lag Accurately: Bytes, Seconds, and Freshness

"Replica lag" needs precise definition. At least three non-equivalent views exist:

1. **Replication offset distance:** how far behind the primary the replica is in the same stream history.
2. **ACK age:** how long since the last replica ACK per INFO `lag` or I/O timestamp.
3. **Business data freshness:** how long until a specific write becomes readable on a replica, or how stale a read is relative to a version.

### 8.1. Offset Distance Is Replication Stream Bytes

Suppose a primary reports:

```text
master_repl_offset = 8,500,000
replica offset     = 8,100,000
```

When both offsets belong to the **same valid replication history/ID**:

\[
\text{offsetGap}=8,500,000-8,100,000=400,000
\]

The gap is **400,000 bytes of replication stream progress** per Redis offset accounting—**not 400,000 writes**, and not "400,000 ms behind."

### 8.2. Why You Cannot Arbitrarily Convert Bytes to Seconds

Over short intervals, one can approximate:

\[
\text{estimatedCatchupSeconds}
\approx
\frac{\text{offsetGapBytes}}{\text{effectiveReplicationRateBytesPerSecond}}
\]

This is an **approximation**, not a direct Redis metric, and only makes sense when comparing stream apply rate against ongoing primary write rate. If new writes equal or exceed the replica's apply speed, **the gap may never close** even while the link stays up.

### 8.3. ACK Lag Does Not Fully Measure Consistency

`lag=1` on a primary's replica line does not prove `GET` on the replica sees every write from the past second. It reflects heartbeat/ACK intervals, not per-write replication percentiles. To measure business freshness:

1. Write a synthetic version/sequence to the primary in an **authorized namespace** with a TTL.
2. Read that version from the replica per read policy within timeout budgets.
3. Record observed time or sequence gap.
4. Separate replication lag from Java client routing bugs.

**Never write brand-new keys every second without TTL** in production: that leaks keys and creates synthetic load. Production probes require system-owner approval, dedicated namespaces, and expirations.

### 8.4. Compare Within the Same History After Failover

A new primary can start a different replication ID/offset history from the old primary. Subtracting offsets from mismatched histories produces nonsense. Metrics pipelines should attach stable node IDs, roles, upstreams, and replication IDs/epochs, and **reset lag calculations across topology changes**.

### 8.5. Never Test a Replica by Reading a Random Unchanging Key

If a key has not changed in hours, a replica disconnected 10 minutes ago still returns the exact same value. Use controlled sequence/version updates or check offsets and link state. `PING` and `GET` on a static key only prove the process is alive with old state.

## 9. Backlog, Partial Resync, and Full Sync: Tracking Catch-Up Ability

Redis replication uses a backlog and replication IDs/offsets to perform **partial resynchronization (PSYNC)** after brief link drops. If required history was overwritten or histories diverge, the replica must run a **full synchronization** via snapshot transfer.

### 9.1. Signals to Combine

```text
Primary:
  repl_backlog_active
  repl_backlog_size
  repl_backlog_histlen
  repl_backlog_first_byte_offset
  master_replid / master_repl_offset
  connected_slaves, replica states

Replica:
  master_link_status
  master_sync_in_progress
  master_last_io_seconds_ago
  slave_repl_offset
  sync remaining progress fields, when provided

Logs/events:
  partial resynchronization accepted
  full resynchronization / RDB transfer
  replication connection lost and restored
```

### 9.2. Backlog Window Is Capacity, Not a Fixed TTL

Example: 64 MiB backlog with an average replication stream of 8 MiB/s:

\[
T_{\text{window}}\approx\frac{64}{8}=8\ \text{seconds}
\]

If a replica disconnects longer than the retained history window, full sync risk rises. Remember this is an estimate based on **average write stream rate**; traffic bursts, backlog lifecycle, and replication IDs determine actual eligibility.

### 9.3. Full Sync Can Be a Severe Performance Event

A 50 GiB replica triggering a full sync can cause:

- Snapshot/fork or diskless sync overhead on the primary.
- Heavy network transfer, CPU, TLS, and serialization load.
- Disk/RAM overhead on the replica loading the snapshot.
- Growing replication output buffers while the primary continues serving writes.
- Delayed read readiness on the replica.

If multiple replicas full-sync simultaneously after an AZ outage, primary performance can degrade even though Redis processes stay reachable. Alert on **full-sync frequency/duration**, memory headroom, disk/network saturation, and catch-up time—not merely "link up."

### 9.4. Do Not Tune Backlog Based on One Disconnect

When full syncs repeat:

1. Identify root causes: network flaps, OOM, restarts, primary restarts, or history mismatches.
2. Measure peak replication byte rate and disconnect durations.
3. Size the backlog with reasonable headroom.
4. Validate memory budgets and resync behavior in production-like staging.
5. Verify partial vs. full sync rates, RTO, and RAM after tuning.

Raising `repl-backlog-size` endlessly can cause memory pressure. Never assume "bigger backlog is always better."

## 10. Replication Alerting: Monitor Redundancy, Not Just Link Drops

| Condition | Meaning | Suggested Alert |
|---|---|---|
| Prolonged replica link down | Replica not receiving updates | Warning/Critical depending on read SLA and RPO |
| Primary has 0 live replicas | No online copy remaining | **Redundancy Critical** if policy requires HA |
| Replica `master_sync_in_progress:1` prolonged | Slow full/initial sync | Warning; escalate if past budget |
| Offset gap growing continuously | Replica falling behind write rate | Warning before breaching RPO |
| Rising ACK age with unhealthy link | Network or replica bottleneck | Investigate network/CPU |
| Repeated full resyncs | Unstable backlog/network/restarts | Warning/Critical per impact |
| All replicas in same AZ as primary | Correlated-failure risk | Configuration alert—don't wait for an outage |
| Replica read p99 spikes | Read clients impacted | SLO alert correlated with lag/CPU |
| Unexpected primary role change | Failover or admin action occurred | Record event, audit RPO/RTO |

**"0 replicas" alerts must reference desired replica count.** Intentional standalone nodes expect 0 replicas, whereas an HA service expecting two replicas should warn as soon as the first replica drops.

### 10.1. Never Collapse All Replicas' Lag into One Average

An "average replica lag of 2 seconds" hides one replica lagging 30 seconds while others are at 0. Dashboards should show the **worst replica**, per-primary mappings, zone/role, last link change, and which replicas serve app reads.

### 10.2. What Signals Matter for Failover Readiness?

A replica with link `up` that lags heavily, is ineligible for promotion, or sits in the same AZ as the primary provides no real HA. Evaluate:

- Is a live candidate in another failure domain?
- Is the replica fresh enough under failover policy?
- Does the control plane (Sentinel/Cluster) have authority to elect it?
- Can applications reach the promoted primary from every zone?
- Do surviving zones have enough CPU/RAM/network capacity post-promotion?

**Replication health + failover authority + client reachability** are three independent layers that must all be monitored.

## 11. Sentinel: Monitoring the Control Plane of Primary–Replica Groups

Redis Sentinel monitors Redis primaries and replicas, detects failures, coordinates eligible failovers, and answers client discovery queries for the current primary of a **logical master group**.

```text
               Sentinel S1 :26379
              /        |         \
        Sentinel S2   monitor    Sentinel S3
          :26380        |           :26381
                        |
              logical name "mymaster"
                        |
         Primary Redis A :16379
             |             |
         Replica B      Replica C
           :16380        :16381

Java client:
  queries Sentinel for "mymaster" -> discovers current Redis primary
  sends GET/SET/HSET directly to Redis data node, NOT to Sentinel
```

Sentinel can answer `PING` even when too few Sentinels remain to execute failover; or Sentinel may announce a new primary while a Java connection pool still points to the old primary. Thus, a Sentinel dashboard can never replace a client dashboard.

### 11.1. Key Observation Commands

Run **on the Sentinel process** (e.g., port 26379), not on the Redis primary port 16379:

```bash
redis-cli -p 26379 PING
redis-cli -p 26379 SENTINEL masters
redis-cli -p 26379 SENTINEL master mymaster
redis-cli -p 26379 SENTINEL replicas mymaster
redis-cli -p 26379 SENTINEL sentinels mymaster
redis-cli -p 26379 SENTINEL get-master-addr-by-name mymaster
redis-cli -p 26379 SENTINEL ckquorum mymaster
```

| Command | Meaning | What Not to Infer |
|---|---|---|
| `PING` | Sentinel process responds | That failover has quorum/majority |
| `SENTINEL masters` | Primary groups known to Sentinel | That Java accesses each group properly |
| `SENTINEL master mymaster` | Group state/flags/epoch | That the group is healthy on every Sentinel |
| `SENTINEL replicas mymaster` | Replicas visible to Sentinel | That replicas received every write |
| `SENTINEL sentinels mymaster` | Sentinel peers known | That every peer is alive and able to vote |
| `get-master-addr-by-name` | Primary endpoint currently seen by this Sentinel | That it is reachable from Java or won't change immediately |
| `SENTINEL ckquorum` | Checks quorum/majority conditions from current view | Guarantees failover across all network partitions |

Never hardcode positional array indices from `SENTINEL master` across Redis versions/RESP implementations. Use a structured client or exporter preserving field names.

### 11.2. Quorum Is Not Just How Many Sentinels Answer PONG

Suppose three Sentinels S1/S2/S3 monitor `mymaster` with quorum=2:

- S1 answering `PONG` to a monitor does not prove S1 can reach S2 or S3.
- Having **quorum** to mark *objective down* (`ODOWN`) does not automatically give a partitioned side **majority** to elect a failover leader.
- With three authorized Sentinels, majority is **two**; if one Sentinel is isolated on a partition, clients might still query it for an old address while the cluster cannot perform normal failover.
- Three Sentinel processes on the same VM do not create three failure domains.

Run `SENTINEL ckquorum mymaster` across multiple Sentinels and monitor peer network reachability. Never treat one static pass as proof quorum will survive an AZ outage.

### 11.3. Status Flags and Timers

When reading `SENTINEL master mymaster` or logs, note:

- `flags` can include `s_down`, `o_down`, and master/replica context.
- `down-after-milliseconds` is the baseline failure-detection threshold, **not final RTO**.
- `failover-timeout` governs failover phases/cooldowns, not a promise that applications recover by that deadline.
- `config-epoch` distinguishes configuration generations and primary transitions.
- `num-slaves`/`num-other-sentinels` reflect Sentinel's topology view, not guaranteed health of every peer.

To measure outage duration accurately, combine event timestamps with Java application metrics rather than a single snapshot command.

## 12. Sentinel Events: Recording the Primary Transition Chain

Sentinel publishes events to Pub/Sub channels such as:

```text
+sdown
-sdown
+odown
-odown
+try-failover
+elected-leader
+selected-slave
+promoted-slave
+switch-master
+failover-end
```

Exact event names and occurrence depend on version and scenario. Not every failover emits every line in the exact same order to every observer.

### 12.1. Manual Observation in a Lab

```bash
redis-cli -h 127.0.0.1 -p 26379 SUBSCRIBE +switch-master
```

Use `PSUBSCRIBE *` on Sentinel **only** in an isolated lab when truly needed; in production, scope subscriptions and logging tightly to avoid overhead and topology leaks. Press Ctrl+C to exit the CLI.

Conceptual payload of `+switch-master`:

```text
mymaster 127.0.0.1 16379 127.0.0.1 16380
```

Meaning logical name, old host/port, new host/port. The new address is the **Redis data node**, not Sentinel acting as a traffic proxy.

### 12.2. Building a Failover Timeline

```text
t0  Primary A stops serving writes
t1  S1 logs +sdown
t2  Sentinels reach +odown under conditions
t3  Replica B is promoted
t4  +switch-master A -> B
t5  Java Sentinel-aware client discovers new topology
t6  Java SET/HSET succeeds on B
```

Separate:

\[
\mathrm{ControlPlaneFailover}=t_4-t_0
\]

\[
\mathrm{ClientWriteRecovery}=t_6-t_0
\]

The `t6 - t4` gap reveals client pools stuck on the old primary, firewalls blocking B, or unready TLS/ACLs. Ensure cross-host clock sync (prefer trace/run IDs and measure clock skew).

### 12.3. Pub/Sub Events Are Not Durable

If monitoring disconnects right when `+switch-master` fires, it **misses the event**. Redis Pub/Sub offers no durable replay. Therefore:

- Event listeners provide fast triggers for topology refresh/auditing.
- **Polling Sentinel state and client connections** remains essential for correctness.
- Persist events to an external durable log/store if post-incident auditing is required.
- Never rely exclusively on `+switch-master` for Java reconnects.

### 12.4. Sentinel Alerts Must Reflect Impact

| State | What to Record | Suggested Severity |
|---|---|---|
| One Sentinel process dies; HA conditions still met | Lost control-plane redundancy | Warning |
| `ckquorum` reports missing quorum/majority | Cannot auto-failover safely | Critical if HA is required |
| `+sdown` on primary | Suspected failure by one Sentinel | Alert with verification window |
| `+odown` without primary promoted within RTO | Failover stalled or blocked | Critical |
| `+switch-master` | Primary changed | Event; escalate to incident if app writes fail |
| Java still writing to old primary | Data plane unrecovered | Critical per write SLO |
| Sentinel returns IP unreachable from app | Wrong announced address / NAT / TLS | Critical for application |

**Do not page critically on every brief `+sdown`** during transient network jitter if the control plane recovers within error budget—yet never stay silent on prolonged quorum loss simply because the current Redis primary looks healthy, as the next primary failure will not fail over.

## 13. Alerting Sentinel Against Desired Topology and Failure Domains

Track:

1. Desired vs. reachable Sentinel process counts.
2. AZ/host placement of every Sentinel, not just count.
3. Peer discovery and Sentinel-to-Sentinel reachability.
4. `ckquorum` from multiple vantage points.
5. Replica candidates: count, freshness, and configured `replica-priority`.
6. Reachability of the returned primary address from Java in every AZ.
7. Time from primary failure to Java's first successful write.
8. Whether the old primary reconfigures cleanly as a replica upon rejoin.
9. Whether timed-out/unknown writes are reconciled.

### 13.1. Quorum Can Be Lost While the Data Path Is Green

```text
Redis A primary: PONG, SET OK
Sentinel S1: PONG
Sentinel S2: DOWN
Sentinel S3: DOWN
```

A system relying solely on HTTP health checks stays green, yet **self-healing against the next primary failure is severely degraded**. Separate "active outage" alerts from "lost fault tolerance" alerts.

### 13.2. Watch Announced Addresses and ACLs

Sentinel returning `127.0.0.1` works in a single-host lab yet breaks when Java runs in another container. Monitors should test **discovery followed by connecting to the data endpoint from the app network**, not just querying from the Sentinel host. If Sentinel and Redis use separate ACLs/TLS, track auth failures on both hops without logging secrets.

### 13.3. Never Use Admin Commands as Observation Steps

Commands like `SENTINEL FAILOVER`, `SENTINEL RESET`, or `REPLICAOF NO ONE` mutate topology. They are **not** health checks. In runbooks, inspect state and verify data first; only authorized operators following fencing/recovery procedures should intervene.

## 14. Short Runbook: Sentinel Detects Failure, Yet App Has Not Recovered

Scenario: Sentinel emitted `+switch-master`, yet Java gets `READONLY` or timeouts.

1. Query `get-master-addr-by-name` on at least two healthy Sentinels.
2. Verify `ROLE`/`INFO replication` at the **new endpoint** from the Java network.
3. Check DNS/announced hosts, routing, firewalls, TLS certificates, and data-node credentials.
4. Verify Lettuce/Jedis/Spring connection factories are **Sentinel-aware** rather than using a hardcoded primary.
5. Check whether the pool drops stale sockets and refreshes topology upon `READONLY`.
6. Track first successful write and error rates over time, not just Sentinel events.
7. Classify timed-out `INCR`/`XADD` requests: outcomes may be unknown—**never replay blindly**.
8. Once recovered, record actual RTO, audit potential write loss against source of truth, and add tests.

Never conclude "failover succeeded, so zero data was lost." Redis replication is asynchronous by default; an ACKed write on the old primary might not exist on the promoted replica.

## 15. Redis Cluster: Monitoring Slots and Cluster-Wide Health

Redis Cluster partitions the keyspace into **16,384 hash slots**, numbered 0–16383. Each primary owns a subset of slots and may have one or more replicas. A Cluster is not a single primary receiving every `GET`/`SET`.

```text
              Redis Cluster (16384 slots)
               /          |          \
         Primary A     Primary B     Primary C
        slots 0-5460  5461-10922   10923-16383
             |             |             |
          Replica A     Replica B      Replica C
             |             |             |
                Cluster bus / gossip

Java Cluster-aware client:
  key -> slot -> primary owning that slot
  on failover/reshard -> refresh topology + redirect
```

### 15.1. CLUSTER INFO

On a **Redis Cluster data node**:

```bash
redis-cli -h 127.0.0.1 -p 7000 CLUSTER INFO
```

Illustrative output:

```text
cluster_state:ok
cluster_slots_assigned:16384
cluster_slots_ok:16384
cluster_slots_pfail:0
cluster_slots_fail:0
cluster_known_nodes:6
cluster_size:3
cluster_current_epoch:42
cluster_my_epoch:40
```

| Field | Meaning | Observation Trap |
|---|---|---|
| `cluster_state` | Cluster state from the queried node's view | `ok` does not mean every backup replica is healthy |
| `cluster_slots_assigned` | Slots assigned to an owner | 16384 does not prove all are currently serving |
| `cluster_slots_ok` | Healthy slots per this node's view | Verify across multiple nodes |
| `cluster_slots_pfail` | Slots on suspected-failing nodes | `PFAIL` can be a local view |
| `cluster_slots_fail` | Slots on nodes marked `FAIL` | Potential outage or active failover |
| `cluster_known_nodes` | Total nodes known to this node | May include unhealthy nodes |
| `cluster_size` | Number of primary groups holding slots | Not primary + replica total |
| `cluster_current_epoch` | Cluster configuration epoch | Useful for tracking topology changes |
| `cluster_my_epoch` | Epoch of the current node | Not an application transaction version |

During network partitions, two nodes may hold non-converged views. Never rely on a single `CLUSTER INFO` call to declare cluster-wide agreement.

### 15.2. Healthy Cluster Does Not Mean Sufficient HA

Suppose Primary A holds slots and stays up, yet Replica A just died:

```text
cluster_state:ok
cluster_slots_ok:16384
```

The Cluster still serves all slots, yet A **has no backup copy**. If A subsequently dies, that shard cannot auto-failover. Dashboards must track **replica count per primary**, lag, AZ placement, and lost-redundancy alerts.

### 15.3. cluster-require-full-coverage

With `cluster-require-full-coverage yes`, losing coverage of any slots can cause the entire cluster to reject normal commands per policy. With `no`, the Cluster can continue serving **covered slots** despite partial coverage loss.

**Do not confuse with quorum:** `cluster-require-full-coverage no` does not recreate lost slot data, allow a minority partition to accept writes indefinitely, or bypass majority election rules.

Alerts should distinguish:

- **Full outage:** data plane cannot read/write most workloads due to Cluster state/quorum.
- **Partial outage:** only specific slots/shards fail, impacting particular users or key families.
- **Degraded redundancy:** all slots remain served, yet one or more primaries lack replicas.

### 15.4. Per-Shard p99 Indicators

If 80% of traffic hits Primary A, overall average latency hides healthy B/C alongside saturated A. Track p99, errors, CPU, bytes, and client redirects per **bounded shard group**. Never attach per-key or per-user ID labels.

## 16. CLUSTER NODES, SHARDS, and Failover Eligibility

### 16.1. CLUSTER NODES

```bash
redis-cli -p 7000 CLUSTER NODES
```

General line format:

```text
node-id host:port@bus-port flags master-id ping-sent pong-recv epoch link-state slots
```

Never infer role from line order or port numbers. Parse `flags`, `master-id`, assigned slots, and `epoch`.

| Flag | Interpretation | Action Needed |
|---|---|---|
| `master` | Primary in node's view | Identify its slots and replicas |
| `slave` | Replica (legacy protocol name) | Identify upstream master ID and replication health |
| `myself` | The responding node itself | Do not mistake it for the sole primary |
| `fail?` | `PFAIL` (possible failure) | Cross-check multiple nodes, network, and timeouts |
| `fail` | `FAIL` per cluster consensus | Check slot coverage and failover |
| `handshake` | Node being introduced/joining | Monitor join progress |
| `noaddr` | Address not yet resolved | Inspect announce/network/discovery |
| `nofailover` | Replica barred from auto-failover by config | Alert on missing failover candidate if sole replica |

**`PFAIL` differs from `FAIL`**: `PFAIL` is a single node's suspicion, whereas `FAIL` requires failure-report consensus per Cluster protocol. Never manually promote a replica simply because one node shows `fail?`; elections require majority primary agreement.

### 16.2. CLUSTER SHARDS and CLUSTER SLOTS

```bash
redis-cli -p 7000 CLUSTER SHARDS
redis-cli -p 7000 CLUSTER SLOTS
```

`CLUSTER SHARDS` (Redis 7.0+) reports shard groups, slots, nodes/roles, and attributes; `CLUSTER SLOTS` returns topology by slot ranges for routing. On versions lacking `SHARDS`, use `SLOTS`/`NODES`.

Replies are nested RESP structures; **never write brittle parsers assuming "the third line is always primary."** Use vetted exporters or client libraries.

### 16.3. Designing a Slot-Group Ownership Table

| Shard | Primary ID | Slots | Replicas | Primary AZ | Replica AZ | Health |
|---|---|---|---|---|---|---|
| A | `id-A` | 0–5460 | `id-A1` | AZ-1 | AZ-2 | Healthy |
| B | `id-B` | 5461–10922 | `id-B1` | AZ-2 | AZ-3 | Healthy |
| C | `id-C` | 10923–16383 | `id-C1` | AZ-3 | AZ-1 | Healthy |

This is a **sample topology**, not live output. In production, populate it dynamically from discovery and AZ inventory, updating when replicas promote. Never assume `id-A` or a fixed hostname remains primary forever.

### 16.4. Having a Candidate Is Not Enough to Guarantee Failover

Redis Cluster needs majority primary votes to elect an eligible replica during automatic failover. A live replica partitioned from the majority, lagging past policy thresholds, or marked `nofailover` **may fail to be promoted**.

A "primary down" alert runbook should branch across:

1. Is there a healthy eligible replica candidate?
2. Is there a majority of primary votes?
3. Are slots in `PFAIL`, `FAIL`, or reassigned to a new primary?
4. Have clients refreshed topology and resumed successful writes?
5. Do surviving nodes have enough capacity post-failover?

### 16.5. Tracking Configuration Epochs and the Old Primary

After failover, the cluster propagates new slot ownership and a higher config epoch. When the old primary rejoins, it becomes a replica. Verify:

- Java clients do not treat two endpoints simultaneously as writable owners of the same slots.
- Roles and epochs converge once networking heals.
- The old primary is not accepting rogue writes outside topology.
- ACKed writes that did not replicate before failover are reconciled if business rules require.

Cluster replication is primarily asynchronous; it **does not auto-merge** business conflicts like CRDT or multi-primary databases.

## 17. Cluster Bus, Networking, and Failure-Domain Views

Redis Cluster nodes communicate over the cluster bus for gossip, failure reports, and coordination. The default bus port is **data port + 10000** (e.g., 7000 -> 17000) unless configured otherwise.

### 17.1. Redis PING Is Not Enough

A Redis node can answer `PING` on its data port while:

- Unreachable from cluster peers on the cluster bus.
- Stuck in a minority partition.
- Out of sync on slot ownership.
- Advertising `MOVED` host/ports unreachable by clients.
- Lacking required replicas per policy.

Therefore, combine `CLUSTER INFO`, `CLUSTER NODES`, cluster bus TCP health, and application-level requests.

### 17.2. Monitoring AZ Placement

```text
AZ-1: Primary A + Replica C
AZ-2: Primary B + Replica A
AZ-3: Primary C + Replica B
```

This cross-AZ ring arrangement across three shards prevents losing both primary and replica of any shard in a single-AZ failure. Even so, verify:

- CPU, network, and memory headroom on surviving AZs after promotion.
- Whether cross-AZ replicas are fresh enough to win election.
- Whether primary majority remains intact.
- Whether Java apps in each AZ can connect to newly promoted endpoints.
- How many replicas per shard remain **after** losing an AZ.

In Kubernetes, two differently named pods scheduled on the same node/AZ do not give two failure domains. Monitor placement via stable inventory labels rather than pod names.

### 17.3. Split-Brain Alerts Require Corroborating Evidence

Multiple nodes legitimately report role `master` in a healthy Cluster because **each owns distinct slots**. The dangerous state is conflicting ownership, epochs, or client views for the **exact same hash slots**—not "having multiple masters."

Detectors must compare **slot ranges + primary node IDs + epochs across multiple views**, taking care not to false-alarm during planned resharding when slots are migrating/importing.

## 18. Java Applications: MOVED/ASK/READONLY as Observability Signals

Cluster-aware clients like Lettuce `RedisClusterClient` or Jedis Cluster manage slot routing and refresh topology. During resharding or failover, apps may encounter:

```text
MOVED slot host:port       -> current node does not own the slot
ASK slot host:port         -> temporary redirect during resharding; requires ASKING
CLUSTERDOWN               -> cluster not serving per state/policy
TRYAGAIN                  -> transient state during cluster operations
READONLY                  -> write sent to non-writable node
Timeout/connection reset  -> command outcome may be unknown
```

### 18.1. Counting Redirects Alone Is Insufficient

Rising `MOVED` during planned resharding can be harmless if clients refresh fast and HTTP SLOs hold. Conversely, endless `MOVED` loops to stale endpoints with rising p99 indicate broken slot caching or misconfigured announced addresses.

Track at minimum:

| Application Metric | Purpose |
|---|---|
| Redis command latency p50/p95/p99 by command/key family | Identifies impacted requests |
| `MOVED` / `ASK` counts & rates | Measures topology churn / resharding |
| `CLUSTERDOWN` / `TRYAGAIN` / `READONLY` rates | Classifies failures |
| Topology refresh counts and triggers | Confirms client responsiveness |
| Reconnection success/failure & duration | Client-side RTO |
| Request deadlines / timeouts / queue depth | Prevents retry storms |
| Unknown-result writes | Drives reconciliation and deduplication |
| First successful write after failover | Measures real user recovery |

### 18.2. Do Not Retry Every Command Identically

If Java sends `INCR`, the server may execute it before the connection drops ahead of the reply. Retrying on a new primary can double-increment; conversely, an un-replicated old write may be lost across failover. Protect critical mutations with **request IDs, idempotency, or external ledgers**.

`GET` is usually safe to retry within freshness bounds. Even `SET key value EX ttl` is not strictly idempotent when TTL shifts or concurrent writers exist. Distinguish `operation_class=read/idempotent_write/non_idempotent_write` in metrics without placing raw keys in labels.

### 18.3. Per-Shard Synthetic Probes

If a probe checks only one key on Primary A, a failure on Primary B goes unseen. In staging, pick one TTL-backed lab key **per shard**, checking slot mapping via:

```bash
redis-cli -p 7000 CLUSTER KEYSLOT 'lab:observe:{A}:health'
redis-cli -p 7000 CLUSTER KEYSLOT 'lab:observe:{B}:health'
redis-cli -p 7000 CLUSTER KEYSLOT 'lab:observe:{C}:health'
```

**Note:** hash tags `{A}`, `{B}`, `{C}` do not automatically guarantee landing on three distinct shards. Verify actual slot ownership and pick keys accordingly. In production, run write probes only with authorization, short TTLs, low frequency, and zero impact on source-of-truth data.

## 19. Linking Redis Health to Business SLIs/SLOs, RPO, and RTO

No single "100% healthy Redis" metric fits every workload. Lesson caches, login sessions, leaderboards, and event streams face distinct risks when Redis fails.

### 19.1. User-Facing Indicators

| Need | Appropriate SLI | Why Redis Metrics Alone Fall Short |
|---|---|---|
| Fast course loading | HTTP p95/p99, error rate | Fast Redis `GET` with cache misses still slows DB fallback |
| Saving progress | Write confirmation rate, unknown-result writes | `SET OK` does not prove end-to-end workflow commit |
| Checking permissions | Freshness and authorization correctness | Stale replicas can serve outdated permissions |
| Leaderboards | `ZRANGE` latency and acceptable staleness | Sorted Set replica lag affects scores |
| Learning events | End-to-end event lag, pending, ACK/duplicates | `XADD` success does not prove consumers processed events |
| Post-failover availability | Time-to-first-success, error budget | Redis election success does not ensure Java reconnected |

In reporting, **separate API/UI SLOs** from **Redis dependency health**. Losing a Redis cache leaves the API serving slowly from the database; losing authoritative Redis sessions can break logins even when the database is healthy.

### 19.2. RPO: Measuring Acceptable Data Loss

**Recovery Point Objective (RPO)** is the maximum acceptable data loss during an incident, expressed in time or business events/records.

Never deduce RPO directly from:

- `aof_enabled:1` or `rdb_last_bgsave_status:ok`.
- `master_link_status:up`.
- Redis `WAIT 1 1000` returning `1`.
- Sentinel emitting `+switch-master`.
- Cluster reporting `cluster_state:ok`.

Real proof requires authoritative write event IDs/versions, restore/failover drills, and **reconciling surviving records**. Because Redis replication is asynchronous by default, failover never guarantees RPO=0.

### 19.3. RTO: When Does the Application Actually Recover?

**Recovery Time Objective (RTO)** is the maximum acceptable outage duration. Example:

```text
t0  primary dies
t1  Sentinel/Cluster detects failure
t2  new primary promoted
t3  topology propagated
t4  Java client connects and authenticates
t5  write request to affected shard succeeds
```

User-facing RTO runs to `t5`, not `t2`. If Redis promotes in 8 seconds yet connection pools take another 22 seconds to refresh, user-facing write recovery is ~30 seconds.

### 19.4. Error Budgets and Multi-Window Alerts

HTTP availability SLOs use short and long windows to separate acute outages from chronic burn. Pair those with **infrastructure risk alerts** for issues that have not yet caused user errors—such as a shard losing its replica. Do not page at the same urgency on a brief `PFAIL` blip that never touched SLOs.

Example targets (illustrative only):

```text
API course page:
  p99 < 200ms at peak
  error ratio < 0.1% over evaluation window

Redis topology:
  every shard has >= 1 replica in a different failure domain
  client failover recovery < 30s on single primary loss (staging-tested)

Persistence:
  AOF/RDB policy matches desired state
  backups undergo periodic restore drills
```

Targets must be agreed upon by product and operations; no Redis default dictates "RTO is always 30 seconds."

## 20. From redis-cli to Metrics Collectors: Collecting Without Harming the System

### 20.1. Data Source Priority Order

1. Redis `INFO persistence`, `INFO replication`, `INFO stats`/`commandstats`, and `ROLE` for server states.
2. Sentinel `SENTINEL ...` for Sentinel-managed primary–replica groups.
3. Redis Cluster `CLUSTER INFO`/`NODES`/`SHARDS` for slot ownership and membership.
4. Client library metrics/traces for latency, redirects, timeouts, cache hits, and first-success recovery.
5. System metrics (node/container/disk/network) for underlying resources.
6. Event/log/backup jobs for failure timelines and restore evidence.

Tools like `redis_exporter`, RedisInsight, Prometheus/Grafana, OpenTelemetry, and Micrometer can assist, but **not every INFO field maps to the same Prometheus metric name across exporters**. Confirm your exporter version and mappings.

### 20.2. Avoid Excessive Scrape Frequency or Expensive Commands

Scrape `INFO` and topology at sensible intervals (e.g., 15–60 seconds depending on SLO and scale), while client failure counters emit immediately on the request path. Never run `CLUSTER NODES`, `MONITOR`, `KEYS *`, or deep `SCAN` across all nodes every 100 ms for "real-time monitoring."

**Never use `MONITOR` as a production metrics pipeline**: it creates heavy overhead and leaks keys/payloads. Restrict deep diagnostics by duration, permissions, sampling, and security controls.

### 20.3. Counters, Gauges, and Timestamps Differ

| Type | Examples | Handling |
|---|---|---|
| Counter | `aof_delayed_fsync`, `expired_keys`, `total_commands_processed` | Use Δ/rate; handle resets on restart |
| Gauge | `connected_slaves`, `cluster_slots_ok`, `aof_rewrite_in_progress` | Compare against desired state/threshold |
| Timestamp | `rdb_last_save_time` | Compute `current time − event time`; evaluate against policy |
| String state | `master_link_status:up/down`, `aof_last_write_status` | Normalize to `1`/`0` or stable state labels |
| Event | Sentinel `+switch-master`, failover logs | Record timestamp, correlation ID, node/epoch |
| Histogram | Java Redis client latency, HTTP request latency | Measure percentiles properly, including failures separately |

When counters reset on restart, use reset-aware rate/increase functions rather than blindly subtracting two samples and reporting negative values or phantom spikes.

### 20.4. Collector Disconnect Does Not Mean Redis Is Dead

A scrape returning `up=0` can happen because:

- Redis is genuinely unreachable.
- The collector or Prometheus lost network connectivity.
- ACL/TLS credentials are invalid.
- The collector is overloaded or timed out too early.
- One vantage point lost routing to a specific AZ.

**Maintain a separate "telemetry missing" alert** and verify from multiple vantage points before declaring Redis down. Lost telemetry is an incident to fix, yet never trigger a failover merely because an exporter failed.

### 20.5. Example Custom Metric Schema

```text
learning_redis_node_up{deployment,instance,az,role} 0|1
learning_redis_aof_write_healthy{deployment,instance} 0|1
learning_redis_aof_delayed_fsync_total{deployment,instance}
learning_redis_rdb_last_success_timestamp_seconds{deployment,instance}
learning_redis_replica_link_up{deployment,instance,upstream} 0|1
learning_redis_replication_offset_gap_bytes{deployment,upstream,replica}
learning_redis_sentinel_quorum_healthy{deployment,master_name} 0|1
learning_redis_cluster_slots_ok{deployment,instance}
learning_redis_cluster_slots_fail{deployment,instance}
learning_redis_primary_replicas_online{deployment,primary_id}
learning_redis_client_write_errors_total{service,type}
learning_redis_client_failover_recovery_seconds{service,group}
```

**These are custom proposed metric names**, not official INFO names or guaranteed names emitted by any specific exporter. Map and test them against actual commands/fields and document how labels change after failover.

### 20.6. Illustrative PromQL — Only When Your Collector Emits Matching Series

```promql
# RDB success timestamp older than 20 minutes; use only when RDB policy applies.
(time() - learning_redis_rdb_last_success_timestamp_seconds) > 1200

# Delayed fsyncs within a 5-minute window (collector-exported metric).
increase(learning_redis_aof_delayed_fsync_total[5m]) > 0

# Primary with zero online replicas; alert only if policy requires replicas.
learning_redis_primary_replicas_online == 0

# Cluster has failing slots per at least one node's view.
max by (deployment) (learning_redis_cluster_slots_fail) > 0
```

These expressions illustrate **alert logic on a custom metric namespace**. Add deployment/policy scoping, `for` durations, silences, absence detection, exporter version checks, and false-positive guards before production use.

### 20.7. Why Computing Rates by Node ID Beats Host/Role Alone

Primary and replica roles flip after failover. Recording `redis_latency{role="primary"}` without node identity splices metrics from two different hosts onto one timeline and masks the failover boundary.

Record stable node/instance IDs, process start times, upstreams/master names, AZs, slot owners, and topology config epochs. When a node is replaced, document the mapping so pre/post-failover investigations stay accurate.

## 21. Designing Dashboards to Answer Operational Questions

A good dashboard lets on-call engineers answer within seconds: **What errors are users hitting, which node/shard is involved, is data safe, and can the control plane still self-heal?**

### 21.1. Overview Dashboard

<text>Layout idea (this table is a design, not a live deployed dashboard):</text>

| Row | Panel | Core Contents |
|---|---|---|
| 1 | User impact | HTTP availability, write success rate, p95/p99, Redis dependency errors |
| 1 | Topology status | Primary/replica mapping, Sentinel `masterName` or Cluster shards |
| 2 | Persistence | AOF/RDB health, last successful snapshot/rewrite, disk headroom |
| 2 | Replication | Worst gap, link downs, full sync counts, replicas per primary |
| 3 | Control plane | Sentinel quorum/last switch or Cluster slots ok/pfail/fail |
| 3 | Java clients | `READONLY`/`MOVED`/`ASK`/`CLUSTERDOWN`, reconnects, unknown writes |
| 4 | Resources | Per-node CPU, RSS, disk I/O, network, event-loop/GC if needed |
| 4 | Incident timeline | Alerts, failover events, deploys, backup jobs, recovery times |

Do not mix Sentinel and Cluster panels for a deployment that uses only one mode. Use a dashboard template selector `mode=sentinel|cluster` to display relevant panels.

### 21.2. Persistence Dashboard

Include panels for:

1. Desired persistence policy: RDB/AOF enabled, fsync mode, backup cadence.
2. RDB last-save timestamp and age since last success.
3. RDB/AOF status, save/rewrite durations, and error counts.
4. `aof_delayed_fsync` increments, pending fsync work, and disk latency.
5. Free disk space, byte growth, RSS/fragmentation, and fork latency.
6. Latest restore test: outcome, date executed, and data integrity check.

Never settle for a single green "AOF OK" badge: it hides snapshot age, disk capacity, and actual restoreability.

### 21.3. Replication Dashboard

Include a table structured like:

| Primary | Replica | AZ | Link | Offset gap | ACK age | Sync | Read p99 |
|---|---|---|---|---:|---:|---|---|
| P1 | R1 | B | up | 2 KiB | 1s | steady | 3ms |
| P1 | R2 | C | up | 20 MiB | 3s | catching up | 25ms |
| P2 | R3 | A | down | unknown | unavailable | disconnected | timeout |

**All values are illustrative.** Displaying `unknown` when the link is down beats showing a misleading `0` offset gap that tricks on-call into thinking there is no lag. Pair with sparklines showing whether replicas are catching up or falling further behind.

### 21.4. Sentinel Dashboard

For each master group:

- Current primary host/port and timestamp of last switch.
- `ckquorum` results across observing Sentinels.
- Reachability and AZ of S1/S2/S3.
- `sdown`/`odown` events and `+switch-master` history.
- Replica candidates and sync states.
- Client write readiness after promotion, reconnect duration, and `READONLY` rate.

If the dashboard includes links to topology-changing actions, isolate them behind separate permissions; monitoring views should be read-only by default.

### 21.5. Cluster Dashboard

- `cluster_slots_assigned/ok/pfail/fail` across multiple nodes.
- Primary/replica counts, mappings, and AZ distribution.
- Shards with **0 live replicas**.
- `fail?`/`fail` flags and configuration epochs.
- Per-shard read/write p99, commands/s, bytes, CPU/RSS.
- Client `MOVED`/`ASK`/`CLUSTERDOWN`/`TRYAGAIN`/`READONLY` and refreshes.
- Coverage gaps over time and HTTP requests mapped to affected shards.

Showing 16,384 covered slots can give a false "100% healthy" impression while a shard has zero replicas; keep redundancy in its own dedicated panel.

## 22. Alert Design: Split Severity by Impact and Redundancy

Alerts must go beyond raw threshold expressions. Every alert needs:

1. **What:** exact condition, node/group/shard.
2. **Why it matters:** user impact, lost redundancy, or durability risk.
3. **Evidence:** relevant metrics/events and observation window.
4. **Owner:** responsible team and escalation contact.
5. **Next step:** read-only diagnostic runbook—never embed destructive commands in alert text.
6. **Recovery condition:** explicit evidence required to resolve the alert.

### 22.1. Suggested Alert Matrix

| Condition | Illustrative Severity | Secondary Signals to Inspect |
|---|---|---|
| AOF write error on durable dataset | Critical | Redis write errors, storage logs, disk space |
| Last snapshot too old per RDB policy | Warning/Critical per RPO | Change count, snapshot schedule, AOF state |
| Disk forecast to fill before action lead time | Warning -> Critical | Growth rate, headroom for rewrite/snapshot |
| Primary loses all replicas when HA required | Redundancy Critical | AZ, replica health, lag |
| Prolonged replica link down | Warning -> Critical | Read SLA, backlog window, last ACK |
| Repeated full resyncs raising p99 | Warning | Network/RAM/RDB/CPU |
| Sentinel `ckquorum` fails | HA Critical | Peer network, AZ |
| Sentinel failover occurred yet Java writes still fail | Availability Critical | `READONLY`/timeouts, endpoint/auth |
| Cluster slots fail/uncovered | Critical or partial outage | Full-coverage policy and business impact |
| Brief Cluster `fail?` blip | Info/Warning | Peer views, network flaps |
| Java `CLUSTERDOWN` rate rises | Critical if SLO breached | `CLUSTER INFO`, majority, slots |
| Single shard high CPU, p99 rising | Warning/Critical per SLO | Hot keys, payloads, `commandstats` |
| Exporter scrape failed | Telemetry warning | Collector/network/auth before assuming Redis died |

Severity must match **deployment policy**. A disposable cache does not require immediate paging for `AOF disabled`, whereas a non-rebuildable state store violating AOF policy is severe.

### 22.2. Hold Durations and Preventing Alert Flapping

- Use `for` durations to filter brief blips in link-down, `PFAIL`, or delayed fsync signals.
- Use multi-window logic to catch both acute outages and slow degradation.
- For write-path errors or critical disk exhaustion, do not delay past the window needed to intervene.
- For planned maintenance, attach change windows/owners and **time-boxed** silences so unrelated incidents are not masked.
- Group child alerts under one topology incident instead of paging on-call dozens of times for a single failover.

### 22.3. Avoid Alerting on Non-Equivalent Metrics

**Wrong:** "replica lag 1s = at most 1s of stale data" based solely on ACK age.

**Wrong:** "`cluster_state:ok` = every shard has replicas."

**Wrong:** "AOF enabled = zero RPO."

**Wrong:** "Sentinel `PONG` = quorum sufficient to promote."

**Wrong:** "Exporter up = Java can `SET`."

**Right:** pair these metrics with **specific failure models and synthetic/application evidence**.

### 22.4. Alert Messages Must Give Clear Guidance

Example alert text:

> Redis Cluster deployment learning-cache: shard B has had no online replica for 6 minutes; primary still serves slots 5461–10922. Current impact: no HTTP 5xx increase yet, but redundancy is lost. Inspect CLUSTER NODES, INFO replication, AZ placement, and replica rebuild plan; do not force failover.

Unlike "Redis unhealthy!", this steers operators away from dangerous commands before root cause is known.

## 23. Safe Read-Only Command Kit for On-Call

The commands below are **templates for labs or authorized observer endpoints**. Before running in real environments, verify deployment, ports, TLS/ACL, and security rules. Never paste passwords into shell history or screenshots.

### 23.1. Redis Data Node (e.g., localhost:16379)

```bash
redis-cli -h 127.0.0.1 -p 16379 PING
redis-cli -h 127.0.0.1 -p 16379 ROLE
redis-cli -h 127.0.0.1 -p 16379 INFO persistence
redis-cli -h 127.0.0.1 -p 16379 INFO replication
redis-cli -h 127.0.0.1 -p 16379 INFO memory
redis-cli -h 127.0.0.1 -p 16379 INFO stats
redis-cli -h 127.0.0.1 -p 16379 SLOWLOG LEN
redis-cli -h 127.0.0.1 -p 16379 LATENCY LATEST
```

Never stop at `PING PONG`. If `INFO` flags anomalies, cross-check logs, host storage metrics, and application command p99.

### 23.2. Replica (e.g., localhost:16380)

```bash
redis-cli -h 127.0.0.1 -p 16380 ROLE
redis-cli -h 127.0.0.1 -p 16380 INFO replication
redis-cli -h 127.0.0.1 -p 16380 INFO persistence
```

If the replica link is down, verify `master_host`/`master_port`, sync status, upstream credentials/TLS, and networking from **the replica host itself**, not just your laptop.

### 23.3. Sentinel (e.g., localhost:26379)

```bash
redis-cli -h 127.0.0.1 -p 26379 SENTINEL get-master-addr-by-name mymaster
redis-cli -h 127.0.0.1 -p 26379 SENTINEL master mymaster
redis-cli -h 127.0.0.1 -p 26379 SENTINEL replicas mymaster
redis-cli -h 127.0.0.1 -p 26379 SENTINEL sentinels mymaster
redis-cli -h 127.0.0.1 -p 26379 SENTINEL ckquorum mymaster
```

If Sentinels disagree on the primary endpoint, they may be converging post-failover or hitting network/config drift. Never "pick the highest vote" and force a node into primary manually.

### 23.4. Redis Cluster (e.g., localhost:7000)

```bash
redis-cli -h 127.0.0.1 -p 7000 CLUSTER INFO
redis-cli -h 127.0.0.1 -p 7000 CLUSTER NODES
redis-cli -h 127.0.0.1 -p 7000 CLUSTER SHARDS
redis-cli -h 127.0.0.1 -p 7000 CLUSTER SLOTS
```

`CLUSTER SHARDS` requires Redis 7.0+; use the appropriate command for your version. During failures or partitions, query **more than one healthy seed** to compare views. Never use `CLUSTER FAILOVER`, `CLUSTER RESET`, or `CLUSTER MEET` as inspection commands.

### 23.5. Centralized Logs

From your authorized log/event platform, query:

```text
timestamp, deployment, node_id, role, AZ
RDB save/rewrite succeeded or failed
AOF write error / delayed fsync / disk full
replica link lost/recovered, full or partial resync
Sentinel sdown/odown/switch-master
Cluster PFAIL/FAIL and epoch changes
Java READONLY/CLUSTERDOWN/timeout and reconnect
```

You rarely need raw Redis commands/keys/values to diagnose incidents. Raw payloads can contain tokens, user IDs, or learning progress; rely on protected metadata and request IDs.

## 24. Case Study: Redis Replies PONG While AOF Fails

### 24.1. Scenario

Redis stores short-lived progress state. Operators see:

```text
PING -> PONG
aof_enabled:1
aof_last_write_status:err
aof_delayed_fsync: increasing
disk_free: very low
HTTP progress-write error rate: rising
```

This is an illustrative scenario, not real logs. If your exporter lacks `aof_last_write_status` on the running Redis version, use equivalent evidence; **never default missing status to healthy**.

### 24.2. Reading Signals in Order

1. `PING` proves the server responds, **not that persistence or the write path is healthy**.
2. `aof_enabled:1` proves AOF is turned on, not that AOF writes are succeeding.
3. `aof_last_write_status:err` confirms AOF write trouble—inspect logs and disk immediately.
4. Rising `aof_delayed_fsync` shows fsync stalls per Redis accounting; combined with low disk, it supports an I/O bottleneck hypothesis.
5. Rising HTTP write errors confirm real user impact, not just latent risk.

### 24.3. Safe Runbook

1. Confirm you are inspecting the right Redis instance and identify which data requires durability.
2. Read `INFO persistence`, `INFO memory`, storage metrics, and error logs.
3. Identify disk full, read-only filesystem, I/O faults, permissions, or OOM.
4. Check backup/restore points and whether the app can enter degraded mode or fail closed.
5. Avoid changing configs or resetting AOF without a runbook; engage authorized owners to remediate storage/persistence.
6. After recovery, verify the write path, AOF status, disk headroom, and an appropriate restore test.
7. Reconcile writes with uncertain outcomes against business sources.

**Do not:** run `FLUSHALL`, manually delete AOF/RDB files, or disable persistence just to "turn alerts green." Those actions risk losing data and destroying forensic evidence.

### 24.4. When Is the Incident Closed?

Not merely when `PING` returns `PONG`. Closure criteria should include:

- Disk/write-path root cause fixed; AOF status healthy per policy.
- Redis write and API SLOs restored.
- Sufficient disk and memory headroom verified for future rewrites/snapshots.
- Uncertain-outcome events flagged for reconciliation.
- Root cause and preventive action items documented.

## 25. Case Study: Replicas Down While Sentinel Still Finds Primary

### 25.1. Scenario

Suppose `mymaster` has one primary and two replicas. Both replicas lose connectivity due to a faulty network policy, while:

```text
Primary:
  PING -> PONG
  connected_slaves:0

Replica 1:
  master_link_status:down

Sentinel:
  get-master-addr-by-name mymaster -> old primary
  ckquorum mymaster -> OK (enough Sentinels remain)
```

**Applications may still write successfully** if the primary lacks replica-count write guards, yet the system **has lost data redundancy**. Sentinel having quorum does not mean a suitable replica exists to promote if the primary fails right now.

### 25.2. Three-Layer Breakdown

- **Data plane:** primary still serves commands with no immediate outage.
- **Replication plane:** zero live up-to-date copies; data-loss/failover risk is elevated.
- **Control plane:** Sentinels hold quorum, yet **cannot conjure a synced replica out of thin air**.

If `min-replicas-to-write` enforces a minimum replica count, the primary will reject writes once replicas drop below threshold. Check policy before assuming writes still succeed.

### 25.3. Investigation Steps

1. Verify `INFO replication` on primary and every replica; confirm roles and upstreams.
2. Pinpoint when links dropped and review recent network/config changes.
3. Check DNS, firewalls, ACL `masteruser`/`masterauth`, and TLS from replicas to primary.
4. Check replication IDs, offsets, and backlog to anticipate partial vs. full resync.
5. Monitor any full sync; ensure replicas catch up with adequate resources.
6. Verify replicas live in different AZs from the primary, avoiding shared failure domains.
7. Confirm read clients are not reading stale data outside policy.

### 25.4. How to Write the Alert

An effective alert:

> `learning-session` lost 2/2 online replicas for 3 minutes; primary still accepts TCP yet has zero failover candidates. Check INFO replication on all three nodes and replication networking. Risk: write availability/durability if primary fails. Do not manually promote unsynced replicas.

### 25.5. If Sentinel Emits +switch-master Yet Java Still Fails

Switch to the Section 14 runbook: check whether the new endpoint is announced/reachable, data-node ACL/TLS, `READONLY`, and stale connection pools. Also measure event RPO against the source of truth: **promoting a replica does not prove all prior writes survived**.

## 26. Case Study: Cluster Partially Healthy Yet Users Experience Errors

### 26.1. Scenario: Losing One Primary That Has a Replica

A Cluster has three primaries and three replicas. Primary B loses connectivity; after a delay, Replica B is promoted. Requests targeting B's slots hit `CLUSTERDOWN`/timeouts during transition while A/C requests stay normal.

Illustrative telemetry:

```text
At T0: CLUSTER NODES flags for B become fail?
At T1: B reaches FAIL; client errors on B slots rise
At T2: Replica B becomes primary (new node ID/epoch)
At T3: CLUSTER INFO returns state ok / slots ok
At T4: Java first write for B slots succeeds
```

**T3 differs from T4.** Good monitoring logs both cluster recovery and when user traffic actually recovers.

### 26.2. What If cluster_state Is ok Yet a Shard Lost Its Replica?

This is **degraded redundancy**, not an immediate slot outage. Trigger replica-coverage and placement alerts rather than filing a "Cluster down" ticket while every slot still has a serving primary.

### 26.3. What If Some Slots Have No Owner?

Inspect `CLUSTER INFO`, `CLUSTER NODES`, and full-coverage settings:

- With `cluster-require-full-coverage yes`, partial slot loss can halt the entire cluster.
- With `no`, healthy slots keep serving if majority/cluster state allows.
- Lost slots do not self-heal merely by changing the coverage setting.

Measure application errors by **slot group or user segment**. Overall HTTP success rate can hide a subset of learners failing 100% because their keys live on the broken shard.

### 26.4. Distinguish MOVED/ASK from a Cluster Outage

During planned resharding, `ASK` redirects rise while APIs remain healthy. If `MOVED` repeats heavily alongside rising latency, check client topology refresh, routing, announced IP/port, NAT, and TLS. Never run `CLUSTER FAILOVER` simply because redirects increased.

### 26.5. When an AZ Is Lost

If replicas sit in another AZ and primary majority survives, shards can elect new primaries. However, surviving AZs absorb extra load:

- Monitor CPU, RSS, and network per node post-promotion.
- Count remaining replicas across other shards after the AZ loss.
- Monitor full syncs as replicas are rebuilt.
- Verify Java seed endpoints, announced addresses, and TLS from surviving AZs.
- Record per-shard RTO, error budget burn, and unknown writes/RPO.

Never run `CLUSTER FAILOVER TAKEOVER` or hand-edit `nodes.conf` to force topology without understanding the partition: doing so risks split-brain and painful reconciliation.

## 27. Java: Querying INFO Safely and Recording Metrics

In Java applications, Redis monitoring commands need **bounded timeouts, read-only status privileges, and low polling frequency**. Example using Lettuce to query `INFO` from **a specified node**:

```java
import io.lettuce.core.RedisClient;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;

public class RedisInfoReaderDemo {
    public static void main(String[] args) {
        // Lab endpoint; in prod obtain from managed topology/config.
        RedisClient client = RedisClient.create("redis://127.0.0.1:16379");

        try (StatefulRedisConnection<String, String> connection =
                     client.connect()) {
            RedisCommands<String, String> commands = connection.sync();

            // Text consists of key:value lines and may vary by version.
            String persistence = commands.info("persistence");
            String replication = commands.info("replication");

            System.out.println("Persistence section has "
                    + persistence.length() + " characters");
            System.out.println("Replication section has "
                    + replication.length() + " characters");
        } finally {
            client.shutdown();
        }
    }
}
```

This is a minimal lab demo of Lettuce's `info(String section)`, not a complete production collector. **Never dump full `INFO` routinely into logs**; production should use a standard exporter/pipeline and avoid leaking internal topology publicly.

### 27.1. Why Querying Just One Node Is Insufficient

In Redis Cluster, `info("persistence")` on node 7000 only reports **node 7000**, saying nothing about RDB/AOF on other primaries. Use node discovery, per-node metrics, and stable labels. Under Sentinel, the primary moves on failover, requiring re-discovery so you do not keep monitoring the old primary by mistake.

### 27.2. Converting INFO to Gauges/Counters Must Surface Missing State

Example custom collector mapping:

```text
Input:
  aof_last_write_status:ok
  rdb_last_bgsave_status:err

Output:
  learning_redis_aof_write_healthy = 1
  learning_redis_rdb_last_save_healthy = 0
  learning_redis_exporter_scrape_success = 1
```

If an INFO field is absent due to Redis version differences, **never default it to 0 errors or 1 healthy**. Emit an unavailable/missing-mapping state and trigger a telemetry-mismatch alert.

### 27.3. Using System.nanoTime for Client Call Durations

```java
long startNanos = System.nanoTime();
boolean ok = false;
try {
    // sampleCall.run() is the actual call defined by the application.
    sampleCall.run();
    ok = true;
} finally {
    long elapsedNanos = System.nanoTime() - startNanos;
    // metrics is a custom abstraction; record histogram and status.
    metrics.recordRedisOperation("INFO_REPLICATION", elapsedNanos, ok);
}
```

This is an **illustrative snippet inside a class context**, not an official Lettuce/Micrometer API. For async/future calls, measure at completion rather than submission. Record timeouts and reconnects in appropriate failure categories rather than measuring only successful calls.

### 27.4. Collector Security and Footprint

- Never log INFO outputs containing private addresses/topology to public endpoints.
- Use read-only ACLs; never grant `CONFIG SET` or `CLUSTER FAILOVER` to a metrics collector.
- Avoid polling `INFO` so aggressively that it adds CPU/network load.
- Monitor the collector itself: scrape errors, latency, missed scrapes, and version drift.
- Secure TLS/auth and rotate collector credentials on schedule.
- When the collector fails, **never auto-trigger failover** solely from missing metrics.

## 28. Scenario-Based Exercises (with Guided Answers)

The exercises below use **hypothetical figures** or read-only commands on an isolated lab. Never run fault injection, restarts, deletes, or topology changes in production. The goal is **interpreting signals and choosing the next verification step**, not memorizing rescue commands.

### Exercise 1 — Redis PONG While RDB Fails

```text
PING -> PONG
rdb_last_bgsave_status:err
rdb_bgsave_in_progress:0
HTTP GET p99 remains normal
```

**Prompt:** Can the system be marked completely healthy? What must be checked?

**Answer:** Not if policy requires snapshots. `PING` only shows the process answers. Check `BGSAVE` logs, free disk/RAM, permissions, `stop-writes-on-bgsave-error`, snapshot age, and backups/restores. Normal HTTP `GET`s do not prove the write path or durability are healthy.

### Exercise 2 — AOF Enabled Yet Write Errors Occur

```text
aof_enabled:1
aof_last_write_status:err
disk_free < emergency threshold
```

**Prompt:** When should this page on-call if Redis holds non-reconstructible state?

**Answer:** An AOF write error creates high durability/write-availability risk and may merit immediate Critical paging per policy. Inspect disk logs, filesystem state, and write errors—never disable AOF or delete files as a "quick fix."

### Exercise 3 — Snapshot Age

Last successful snapshot finished at 10:00; current time is 10:26; policy expects snapshots at least every 15 minutes when significant changes occur.

**Prompt:** Compute snapshot age and list what additional data is needed before alerting.

**Answer:** 26 minutes. Check `rdb_changes_since_last_save`, save schedule, RDB status, AOF/backup policy, and configured tolerance. If many writes occurred without a timely snapshot, alert accordingly.

### Exercise 4 — Delayed Fsync Count

`aof_delayed_fsync` increases from 120 to 180 in 60 seconds.

**Prompt:** Calculate the rate and explain whether you can conclude "60 business writes were lost."

**Answer:** 60 increments/min, averaging 1 increment/sec. You cannot deduce how many business writes were lost; inspect disk fsync latency, AOF status, and application errors.

### Exercise 5 — Replica Offset Gap

Within the same replication history, primary offset is 8,000,000 and replica offset is 7,750,000.

**Prompt:** What is the gap and its unit?

**Answer:** 250,000 bytes of replication stream—not 250,000 commands or 250,000 ms.

### Exercise 6 — Offset Change Across Failover

Before failover, primary A had replication ID X and offset 10 million; after failover, B has a new history and offset 9.8 million.

**Prompt:** Can you conclude B "lost exactly 200,000 writes"?

**Answer:** No. Offsets measure byte progress and require matching replication history for meaningful comparison. To measure data loss, reconcile event IDs/ledgers against authoritative sources.

### Exercise 7 — Online Yet Lagging Replica

`master_link_status:up`, `master_sync_in_progress:0`, offset gap climbs steadily, and read p99 increases.

**Prompt:** What is your conclusion?

**Answer:** The link is up, yet the replica may not be keeping up. Inspect write rate, replica CPU/network, read traffic directed to the replica, and offset trend—do not declare "replication healthy" from `up` alone.

### Exercise 8 — Calculating Backlog Window

Backlog is 128 MiB, steady replication stream is 16 MiB/s, and a replica loses connectivity for 15 seconds.

\[
T\approx128/16=8\ \text{seconds}
\]

**Prompt:** Is a full sync likely?

**Answer:** Yes, 15 seconds exceeds the estimated 8-second window, though actual outcome depends on history/backlog lifecycle and bursts. Verify via logs and `INFO replication` rather than assuming certainty.

### Exercise 9 — Zero Replicas

Primary A serves `SET` normally yet `connected_slaves:0`; desired replicas = 2.

**Prompt:** What alert severity applies?

**Answer:** Major redundancy loss alert—typically Critical under HA policy; clients may still write, yet zero live failover candidates remain. Check node status, network, replication, and write guards.

### Exercise 10 — One Sentinel Responds, Two Unreachable

Three Sentinels monitor `mymaster` with quorum=2. S1 answers `PING`; S2/S3 are unreachable.

**Prompt:** Can automatic failover be guaranteed if the primary dies?

**Answer:** No. S1 can still return the old endpoint, yet lacks quorum/majority for normal failover. `SENTINEL ckquorum` and peer network checks are the key signals.

### Exercise 11 — +switch-master Event

Sentinel announces primary switch from A to B at T+9s; Java's first successful `SET` occurs at T+31s.

**Prompt:** Compute client recovery time from failure T0 and post-switch delay.

**Answer:** 31 seconds from T0; 22 seconds after the switch. Investigate stale pool sockets, reconnect policies, endpoint reachability, TLS/auth, and retries.

### Exercise 12 — Missed Pub/Sub Event

A Sentinel listener disconnects for 30 seconds right during failover.

**Prompt:** Can `+switch-master` be replayed from Redis Pub/Sub?

**Answer:** No. Rely on `get-master-addr-by-name` status checks plus error-driven reconnects/topology refreshes; store events in an external durable log if auditing is needed.

### Exercise 13 — Cluster Has 16,384 Slots Yet Lost a Replica

`cluster_slots_ok:16384`, `cluster_state:ok`; one primary has zero live replicas.

**Prompt:** Healthy or degraded?

**Answer:** The data path is currently healthy, yet HA is degraded due to the missing replica. Alert on replica coverage and rebuild the copy; do not declare "the whole system is safe."

### Exercise 14 — PFAIL vs. FAIL

Node A shows `fail?` for B while node C still sees B online.

**Prompt:** Is that enough evidence that B is in cluster-wide `FAIL`?

**Answer:** Not yet. `PFAIL` is a local suspicion; compare views across multiple nodes, failure reports, and quorum/majority conditions.

### Exercise 15 — Partial Slot Loss

Cluster retains majority while 500 slots are unserved. Policy is `cluster-require-full-coverage no`.

**Prompt:** Do those 500 slots self-recover because of this policy?

**Answer:** No. Covered slots can keep serving per Cluster rules, yet uncovered slots keep failing; restore the missing primary/data copy and evaluate blast radius.

### Exercise 16 — MOVED Spikes During Resharding

During planned maintenance, `MOVED` surges while HTTP p99 stays within SLO and clients refresh topology cleanly.

**Prompt:** Should you page and force `CLUSTER FAILOVER`?

**Answer:** Not just from rising redirects. This can be expected churn. Track duration, retries, p99/errors, and maintenance window bounds; never run topology-changing commands just to fix a metric.

### Exercise 17 — Exporter Down While Redis Is Up

Prometheus scrapes fail, yet Java requests succeed and Redis answers `ROLE`/`INFO` from another vantage point.

**Prompt:** What alert is accurate?

**Answer:** Telemetry unavailable / exporter issue to fix; insufficient evidence that Redis itself is down. Check ACL/TLS, exporter process, and network.

### Exercise 18 — Synthetic Probe Keys Target the Wrong Shard

Monitoring creates 3 keys tagged A, B, C, yet `CLUSTER KEYSLOT` reveals all three map to the same slot range.

**Prompt:** Why is this coverage test flawed?

**Answer:** All three probe only one shard despite different names. Map keys to actual slot owners so each shard is covered, with clear TTL, namespace, and permissions.

### Exercise 19 — Java Timeout After INCR

Java sends `INCR views:{42}`; Redis may have executed it right before the reply was lost during failover.

**Prompt:** Is retrying safe? What should metrics record?

**Answer:** Never retry unconditionally—it could double-increment, or the old write may have been lost across failover. Track unknown-result write counts, request IDs, reconciliation outcomes, and client errors, not just command p99.

### Exercise 20 — Integrated Dashboard Design

A system runs Redis Cluster with three primaries and one replica per primary. Product requires 250 ms API p99, self-healing on single-host loss, and zero lost DB-backed transactions.

**Prompt:** Propose 6 panels, 4 alerts, and 1 runbook.

**Guided Answer:** Panels for user p99/errors, slot coverage, primary–replica/AZ mapping, persistence/backups, replication lag/full sync, and Java routing/redirects; alerts for lost slots, lost replicas, AOF/disk errors per policy, and slow write recovery; runbook reading Cluster/`INFO` from multiple nodes, verifying Java first-success, handling authority, and reconciling against the DB ledger.

## 29. Self-Check Questions

1. Why does Redis `PING PONG` fail to prove data is durable?
2. Which signal types should accompany Redis metrics to measure user impact?
3. How do the data plane and control plane differ?
4. How do Sentinel and Redis Cluster differ in determining the primary?
5. Why should you not use a single identical dashboard for every topology?
6. Which RDB status fields can be found in `INFO persistence`?
7. Does `rdb_last_bgsave_status:ok` prove every write after the snapshot is inside the RDB?
8. Which policy conditions must accompany snapshot-age evaluation?
9. Why is a high RDB age not necessarily an incident if RDB is unused?
10. What are common reasons `BGSAVE` fails?
11. How does `stop-writes-on-bgsave-error` affect write availability?
12. Does `aof_enabled:1` prove fsync succeeded?
13. How should `aof_last_write_status:err` be distinguished from a rewrite error?
14. Is `aof_delayed_fsync` a counter or a gauge? Should you watch absolute values or deltas?
15. Why can you not infer lost business writes from delayed fsync counts?
16. Why monitor free disk space and rewrite I/O even while AOF status reports OK?
17. What different perspectives do `INFO replication` on primary vs. replica provide?
18. Does `connected_slaves:1` prove the primary has cross-AZ redundancy?
19. Does `master_link_status:up` mean every `GET` on a replica sees the newest data?
20. Is replication offset gap measured in bytes or command counts?
21. Why can you not subtract offsets across two different replication histories?
22. How does ACK lag differ from business data freshness?
23. What causes an offset gap to grow even while the replica link stays up?
24. How do backlog size and write rate govern partial resync eligibility?
25. What CPU, RAM, network, and storage costs can a full resync impose?
26. Why might an online replica still be ineligible for promotion?
27. When a live primary loses all replicas, what should the alert focus on?
28. What does `SENTINEL get-master-addr-by-name` return?
29. How do `SENTINEL ckquorum` and Sentinel `PING` answer different questions?
30. Distinguish Sentinel `+sdown`, `+odown`, and `+switch-master`.
31. Why can one Sentinel still respond while the system cannot fail over?
32. Can Sentinel Pub/Sub replay missed events?
33. Why can a Sentinel-aware Java client still fail writes after `+switch-master`?
34. Does measuring RTO to promotion or to Java's first successful write reflect users better?
35. How many hash slots does Redis Cluster have?
36. How do `cluster_slots_assigned` and `cluster_slots_ok` differ?
37. Does `cluster_state:ok` prove every shard still has at least one replica?
38. How does the `fail?`/`PFAIL` flag differ from `fail`/`FAIL`?
39. Why does Cluster majority depend on primary votes rather than total processes?
40. If a shard loses its primary and all replicas, can data be recovered automatically from other shards?
41. Does `cluster-require-full-coverage no` recreate a missing slot owner?
42. Beyond surviving primaries and replicas, what must be measured after losing an AZ?
43. In Cluster mode, how do `MOVED` and `ASK` differ?
44. Why is per-shard p99 more informative than cluster-wide average CPU?
45. How can `READONLY` or timeouts post-failover originate inside a client connection pool?
46. Why should `INCR`/`XADD` never be unconditionally retried after a timeout?
47. If a metrics exporter stops scraping, can you conclude Redis is dead?
48. Why should raw user IDs or Redis keys never be used as time-series labels?
49. Why are the `learning_redis_*` names in this lesson not mandatory Redis exporter metric names?
50. When can a persistence/replication/failover incident be considered **truly** closed?

## 30. Operational Checklists and Conclusion

### 30.1. Pre-Deployment Monitoring Checklist

| Category | What to Confirm |
|---|---|
| **Scope** | Which Redis deployment, standalone/Sentinel/Cluster, owner, and environment |
| **Data criticality** | Rebuildable cache vs. authoritative state/ledger |
| **Policy** | RDB/AOF/backup/RPO/RTO and desired replica counts |
| **Identity** | Stable node ID, primary group, upstream, shard, and AZ |
| **Metrics** | `INFO persistence`/replication; relevant Sentinel/Cluster commands |
| **App telemetry** | HTTP p95/p99/errors, Redis client errors and reconnects |
| **Collector** | Exporter version/field mapping, auth, scrape interval, and timeouts |
| **Dashboards** | User impact, persistence, replication, control plane, topology |
| **Alerts** | Severity, thresholds/durations, owners, suppressions, runbooks |
| **Security** | Read-only privileges, TLS, secret rotation, no raw keys/PII exposed |
| **Resilience** | Whether collectors and monitors span multiple vantage points |
| **Testing** | Failover/restore drills logging timestamps and expected signals |

### 30.2. Incident Response Checklist

```text
[ ] Verify deployment/node IDs and incident timestamps
[ ] Measure user impact, API/write paths, p99, and error rates
[ ] Read INFO persistence on relevant nodes
[ ] Check AOF/RDB errors, disk pressure, and backup status
[ ] Read INFO replication on both primaries and replicas
[ ] Check offsets/history, links, full syncs, and live replica counts
[ ] If Sentinel: check master name, ckquorum, peers, switch-master
[ ] If Cluster: check slots ok/pfail/fail, NODES/SHARDS, majority
[ ] Inspect client signals: READONLY, MOVED, ASK, timeouts/reconnects
[ ] Separate data-plane outages from degraded redundancy
[ ] Never run FLUSHALL, RESET, or FAILOVER TAKEOVER as health checks
[ ] Classify unknown-outcome writes and protect idempotency
[ ] Record incident timeline, node/epoch/role changes, and responders
```

### 30.3. Recovery Verification Checklist

```text
[ ] User-facing API p99 and error rate stay within SLO over a sufficient window
[ ] Java write path succeeds against current primary/shards
[ ] Redis persistence status matches policy with zero write errors
[ ] Disk and RAM headroom suffice for snapshots/rewrites and next failure
[ ] Replica links up, offset gaps/lag within budget, full syncs complete
[ ] Sentinel quorum/majority healthy if Sentinel is used
[ ] Cluster slot coverage/ownership healthy with expected replicas present
[ ] Post-failover nodes have expected roles and AZ/failure-domain placement
[ ] Unknown-result writes reconciled against source of truth
[ ] Restore/backup evidence updated if incident touched data integrity
[ ] Alerts closed based on evidence, not PING alone
[ ] Postmortem captures root cause, detection gaps, and preventive actions
```

### 30.4. Quick Decision Table

| Primary Signal | Initial Interpretation | Next Verification |
|---|---|---|
| `PING` OK, AOF write error | Data node alive yet durability/write path failing | `INFO persistence`, disk, logs, app writes |
| RDB snapshot too old | Policy may be violated | Last save, changes, schedule, AOF/backups |
| Replica link down | Sync/redundancy lost | `INFO` on both sides, network, auth, backlog |
| Offset gap rising | Replica falling behind | Write rate, replica CPU/network, sync state |
| Repeated full syncs | Replication history cannot be reused reliably | Backlog, disconnects, primary restarts |
| Sentinel `PONG`, `ckquorum` fails | Control plane lacks failover authority | Peer connectivity / AZ |
| Sentinel `switch-master`, Java `READONLY` | Clients hold stale endpoint | Primary discovery, pool refresh, TLS |
| Cluster slots fail | Some slots unserved | `NODES`, `SHARDS`, replicas, coverage policy |
| Cluster ok, 0 replicas on a shard | Lost redundancy | Placement, rebuild candidate |
| `MOVED` storm | Topology churn or broken client refresh | Client routing, announced endpoints |
| Exporter down, app healthy | Lost or misconfigured telemetry | Collector/network/credentials |
| High API p99, healthy Redis metrics | Queuing, serialization, DB, or network | Distributed tracing and app metrics |

### 30.5. Summary of Common Pitfalls

- **Persistence:** RDB/AOF status is a necessary signal, yet never replaces restore drills or business RPO.
- **Replication:** `link up`, `online`, offsets, and ACK lag do not guarantee a replica holds every recent write.
- **Sentinel:** a responding control plane does not prove failover quorum/majority or that the Java write path recovered.
- **Redis Cluster:** 16,384 covered slots and `cluster_state:ok` do not prove cross-AZ replica redundancy exists.
- **Application:** Redis-side failover success does not ensure safe retries, zero write loss, or HTTP p99 within SLO.
- **Observability:** numbers matter only when tied to desired topology, thresholds, blast radius, owners, runbooks, and recovery proof.

**Conclusion:** Operational monitoring for Redis must answer three questions simultaneously: **Is the system serving users, is data protected according to policy, and can the system survive and self-heal from the next failure?** By combining `INFO persistence`, `INFO replication`, Sentinel/Cluster commands, logs/events, Java telemetry, and controlled drills, engineering teams detect issues early, isolate failing layers, and act decisively without risking further data loss.

### Official Redis Documentation and References

- [Redis INFO](https://redis.io/docs/latest/commands/info/) — persistence, replication, memory, stats, and commandstats fields.
- [Redis ROLE](https://redis.io/docs/latest/commands/role/) — primary/replica roles and offsets.
- [Redis persistence](https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/) — RDB/AOF, fsync policies, and recovery.
- [Redis replication](https://redis.io/docs/latest/operate/oss_and_stack/management/replication/) — replication IDs, offsets, backlog, and PSYNC.
- [Redis Sentinel](https://redis.io/docs/latest/operate/oss_and_stack/management/sentinel/) — quorum, failover, events, and client discovery.
- [SENTINEL CKQUORUM](https://redis.io/docs/latest/commands/sentinel-ckquorum/) — checking quorum/majority readiness.
- [SENTINEL GET-MASTER-ADDR-BY-NAME](https://redis.io/docs/latest/commands/sentinel-get-master-addr-by-name/) — current primary endpoint recognized by Sentinel.
- [Redis Cluster specification](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/) — failure detection, slot ownership, and failover.
- [CLUSTER INFO](https://redis.io/docs/latest/commands/cluster-info/) — cluster state and slot coverage stats.
- [CLUSTER NODES](https://redis.io/docs/latest/commands/cluster-nodes/) — node IDs, flags, roles, and epochs.
- [CLUSTER SHARDS](https://redis.io/docs/latest/commands/cluster-shards/) and [CLUSTER SLOTS](https://redis.io/docs/latest/commands/cluster-slots/) — routing topology.
- [WAIT](https://redis.io/docs/latest/commands/wait/) and [WAITAOF](https://redis.io/docs/latest/commands/waitaof/) — scope and limits of acknowledgment commands.
- [Redis latency monitoring](https://redis.io/docs/latest/operate/oss_and_stack/management/optimization/latency-monitor/) and [SLOWLOG](https://redis.io/docs/latest/commands/slowlog/) — Redis server latency inspection.
- [Lettuce Java client](https://redis.io/docs/latest/develop/clients/lettuce/) — connections, Redis commands, and client metrics.
