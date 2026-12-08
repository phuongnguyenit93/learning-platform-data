# Measuring Recovery Time and Choosing Redis Persistence Policies Based on Business Requirements

## 1. When Redis Comes Back Up, Has the Business Recovered?

Redis can act as a cache, session store, counter store, Sorted Set, Stream store, and job state store in Java systems. A Redis outage impacts each data type differently: a catalog cache can be rebuilt from the database; losing sessions forces users to log in again; losing paid events or unfinished jobs can cause severe business damage.

Redis provides **RDB snapshots**, **AOF (Append Only File)**, replication, and high-availability models. These mechanisms serve different purposes. A restarted node replying `PONG` does not mean data recovered accurately, Java reconnected, Stream workers resumed, or API p99 latency returned to acceptable thresholds.

**Learning objectives:** define RPO/RTO; choose RDB/AOF policies per business data; design independent-evidence measurements for write loss and recovery duration; monitor snapshots, fsync, rewrites, and failovers; verify restores, TTLs, Streams, and Java readiness; make decisions by SLO instead of assuming "enabling AOF equals safety".

## 2. RPO and RTO: Two Distinct Objectives

**RPO (Recovery Point Objective)** is the recent time span of data the business **tolerates potentially losing** during an incident. For example, "target RPO 5 seconds" is a business decision, **not** a promise that Redis always loses exactly 5 seconds or never exceeds 5 seconds.

**RTO (Recovery Time Objective)** is the maximum acceptable service outage duration from failure until defined operational capability is restored.

```text
Incident T0
  |
  +-- Detect failure
  +-- Promote replica or restart/rebuild node
  +-- Load RDB / replay AOF / resync
  +-- Java reconnects, refreshes topology
  +-- Verify data, consumer groups, key TTLs
  +-- Warm cache, check error rate/latency
  |
  v
BUSINESS_READY at T1

Observed RTO = T1 - T0
```

| Metric | Definition | Evidence Required |
| --- | --- | --- |
| **Target** RPO | Acceptable time window of data loss | Product/risk sign-off |
| **Target** RTO | Maximum acceptable outage duration | SLAs/SLOs and workflow tiers |
| **Measured** RPO | Window of ACKed data lost after recovery | Independent ACK ledger and per-write reconciliation |
| **Measured** RTO | Elapsed time until workflows are usable | Timelines from fault controller and application probes |
| Replica lag | Sync delay primary → replica | Replication metrics, offsets, write probes |
| Backup age | Age of restorable backup | Backup metadata + restore tests |

**Good RPO does not imply good RTO.** A fresh backup needing 2 hours to restore still misses a 60-second RTO. **Good RTO does not imply good RPO.** A 10-second failover to a stale replica can lose recently primary-ACKed writes.

Do not equate lost write counts with time-based RPO: losing 100 writes in 1 peak second differs vastly from losing 100 writes over 20 minutes.

## 3. Defining "Ready" Across Three Levels

A measurement drill should log at least three milestones:

1. **Redis availability:** reachable and answering `PING`.
2. **Data readiness:** marker keys, representative reads/writes, and data/TTLs verified accurate; Streams and required structures ready.
3. **Business readiness:** Java APIs and workers complete real workflows within error-rate, throughput, and p95/p99 thresholds over a stable window.

```text
T0 failure                         0 s
Redis answers PING                 17 s
GET/SET and verification data ok   28 s
Java API reconnects                40 s
API p95 + workers stabilize        58 s

Observed business RTO = 58 s (example)
```

Numbers in this example are **timestamps relative to the same T0**. Do not sum 17+28+40+58 into recovery time. Startup, data loading, and warm-up phases can overlap.

If Redis serves purely as a cache, and Redis boots while thousands of JVMs simultaneously cache-miss and crush the primary database, **business RTO is not over**. Include warm-up/load stabilization time rather than timing only port 6379 opening.

## 4. Persistence Models and Their Limits

| Policy | Mechanism | Data Loss Risk | Notable Cost |
| --- | --- | --- | --- |
| No persistence | Live RAM; possibly replicas/other sources | Restart without durable copy loses local data | Lightweight Redis startup, yet app rebuild can be expensive |
| RDB | Full dataset snapshot at checkpoints | Can lose changes after latest snapshot | Fork/copy-on-write, snapshot I/O; snapshot loads fairly cleanly |
| AOF everysec | Append log + periodic ~1s fsync | Recent writes can be lost on OS/power failure; **no hard 1s RPO guarantee** | Disk writes/fsync, rewrites, and replay |
| AOF always | Requests more frequent fsync | Shrinks un-flushed window; **does not** guarantee zero loss across all infra layers | Write latency and disk IOPS can rise |
| AOF no | Lets OS decide flush timing | Harder to bound data-loss window | Fewer Redis-forced fsyncs |
| RDB + AOF | Maintains both mechanisms per policy | Depends on fsync/replication/backups; not automatically 0 | Must provision resources for both snapshots and AOF |

**Replication is not persistence.** Replication is normally async, serving high availability and read scaling; primary ACKing a write does not prove a new replica received or fsynced it.

**Persistence is not offsite backup.** On-disk RDB/AOF does not protect against disk/host/zone loss, accidental deletion, or pre-existing logical corruption.

**AOF is not a SQL transaction log:** replaying commands rebuilds Redis state, not covering PostgreSQL, Kafka, or email service commits.

## 5. From Business Requirements to Recommended Configurations

| Data Type | Source of Truth | Example Requirement | Starting Point to Evaluate |
| --- | --- | --- | --- |
| Learning material cache | SQL/object store | Tolerates losing full cache; API recovers in minutes | RDB or no persistence; test cache stampedes |
| Sessions | Redis/identity store | Avoid mass logouts; fast recovery | AOF/replicas per RPO, TTL, and session consistency |
| View counters with raw event log | Event store | Can replay if a few minutes are lost | RDB or AOF + replay, depending on volume |
| Redis Stream job queue | Possibly Redis-only pending state | Losing jobs is unacceptable | AOF, replicas, idempotency, backups, recovery checks; may need dedicated broker |
| Balances/payments | Reliable transactional database | Near-zero RPO required | Never rely solely on Redis persistence; anchor at source of truth |

These are **illustrative scenarios**, not default SLOs. Ask:

- Where can data be rebuilt from, in how long, and down to exact records?
- How many critical writes/transactions occur in the busiest second?
- Are there legal/compliance rules on data loss, backups, or retention?
- Is read-after-write consistency required across failovers or replica reads?
- Are whole-node, whole-disk, and availability-zone losses in RTO/RPO scope?
- For Streams, how strictly must pending entries, consumer groups, TTLs, and replayability survive?
- What are disk IOPS/latency, RAM, downtime windows, recovery budget, and ops costs?

## 6. Designing Controlled Drills

**Execute fault injection strictly on authorized staging/lab setups.** Never shutdown/kill Redis, delete RDB/AOF, flip `appendfsync`, `FLUSHALL`, or induce disk pressure on production/shared nodes. Observation commands here are examples; any fault action requires dedicated runbooks, approvals, and recovery plans.

Fix baseline variables before comparing:

1. Redis version/edition, standalone/Sentinel/Cluster topology.
2. RAM, CPU, storage, filesystem, disk IOPS, and network RTT.
3. Representative dataset: key counts, value sizes, String/Hash/Set/Sorted Set/Streams mix, TTLs, and expirations.
4. Read/write patterns over time, concurrency, update rates, blocking jobs.
5. RDB rules, `appendonly`, `appendfsync`, AOF rewrite schedule, replica count.
6. Java client, retry/timeouts, connection pools, DNS/topology refresh, warm-up.
7. Fault triggers, test duration, measurement points, and recovery acceptance rules.

| Scenario | What It Verifies |
| --- | --- |
| Clean restart | Normal load and recovery time; **not representative** of power loss |
| Unclean process termination | Data/ACKs after process crash, file recovery |
| Lab OS/power/disk failure | Impact on un-fsynced writes and storage |
| Primary failover | Detection, promotion, replica lag, Java reconnect |
| Restore to another host | Real backup restore, secrets/config/ACLs/indexes, post-restore throughput |
| Large dataset mid-rewrite | RTO/RPO under copy-on-write and heavy I/O strain |

Run multiple trials, measuring p50/p95/p99 and worst cases—never cherry-pick one "fastest restart" result.

## 7. Measuring RPO with an Independent ACKed Write Ledger

**Common pitfall:** storing a "last write ID" inside the same Redis being tested, then reading that ID after restart. If that marker record vanishes too, the measurement hides lost writes.

Use a generator saving **client-acknowledged writes** into storage **independent of Redis** (e.g., separate storage/test DB with verified fsync or durability).

```text
runId = redis-recovery-20261129-a
writeId = runId + ":" + sequence
key = lab:recovery:<runId>:<sequence>
value = checksum / deterministic payload

WriteRecord:
  sequence, sentAt, ackAt, key, expectedChecksum,
  attemptId, result=ACKED / UNKNOWN / FAILED
```

Example commands on **test** Redis:

```redis
SET lab:recovery:runa:000001 "checksum-1"
SET lab:recovery:runa:000002 "checksum-2"
SET lab:recovery:runa:000003 "checksum-3"
```

In this measurement, **do not attach TTLs** to markers until reconciliation completes. If keys expire by policy, missing keys do not prove persistence dropped data.

After incident and recovery:

1. Read writes **ACKed prior to T_failure** from the external log.
2. Read back **every key and checksum**; never check just the final ID or `DBSIZE`.
3. Count missing writes, mismatched payloads, sequence "holes"; classify `UNKNOWN` writes separately.
4. Identify the latest ACKed write timestamp recovered; report loss windows in time and count.
5. Record test conditions, failure type, replication lag, and persistence/rewrite state at failure time.

```text
acknowledged = writes with successful reply recorded in external log
lostAcked = ACKED writes missing or checksum-mismatched after restore
lossRatio = lostAcked / acknowledged
observedLossTime = T_latestAckedBeforeFault - T_lastRecoveredAcked
```

If the external log lagged or dropped ACK records when the test harness crashed, results give only a lower bound on ACKs; **never claim zero data loss** with incomplete evidence.

**Unknown outcome:** a client dropping connection after sending `SET` may not know whether the command committed. Do not count this as "Redis lost an ACKed write"; track separately to evaluate retries/idempotency.

## 8. Measuring RTO by Business Workflow

Place probes outside Redis and the faulted system, timestamped against a reliable shared clock:

```text
T0 failure injected/detected
T1 Redis port/PING available
T2 key marker + test write/read verified
T3 Java reconnect & pool/topology healthy
T4 Stream consumer can read/ACK test message
T5 API p95/error rate stable over defined window

Observed business RTO = T5 - T0
```

Never stop at `PING`. **Readiness** should verify critical data, write capability, an end-to-end workflow (e.g., course read API + processing a test job), and p95/p99 under representative load. T1..T5 overlap; never add durations sequentially.

When testing Redis as a cache, measure post-restart database load surges too—do not mark RTO met if Redis is up while SQL collapses under stampedes and breaks APIs.

## 9. Safe Observation Commands

On an authorized Redis:

```redis
INFO server
INFO persistence
INFO replication
INFO memory
INFO stats
LATENCY LATEST
LASTSAVE
```

| Common Indicator | Interpretation to Verify |
| --- | --- |
| `rdb_bgsave_in_progress`, `rdb_last_bgsave_status` | Snapshot running/succeeded or errored |
| `rdb_last_save_time` / `LASTSAVE` | Last successful RDB save time, **not** last AOF fsync |
| `aof_enabled`, `aof_rewrite_in_progress` | AOF enabled / rewrite status |
| `aof_current_size`, `aof_base_size` | AOF size per version |
| `aof_pending_bio_fsync`, `aof_delayed_fsync` | Signs of slow/queued fsyncs |
| `used_memory`, `used_memory_rss` | Redis RAM data/overhead, not file size |
| Replica state/offset/lag | How far replicas have received changes |
| `LATENCY LATEST` | Redis-observed latency events |

Metric names vary by version/edition; never write parsers assuming all fields always exist. Correlate Redis metrics with disk IOPS/latency, filesystem logs, OS, containers, Sentinel/Cluster logs, and app timestamps.

## 10. RDB Snapshots: Images and Gaps Between Saves

Example policy in `redis.conf` **for reading comprehension only**:

```conf
save 900 1
save 300 10
save 60 10000
dbfilename dump.rdb
```

`save 900 1` does not mean "snapshot strictly every 900 seconds"; it checks modification thresholds over intervals. RDB typically runs via background saves, incurring fork/copy-on-write and disk I/O costs.

On test Redis:

```redis
BGSAVE
INFO persistence
LASTSAVE
```

**RDB RPO:** suppose a snapshot finishes at 10:00 and the machine dies at 10:04:30; restoring **solely from the 10:00 snapshot** loses 4 minutes 30 seconds of changes. Replicas/AOF/other backups can shrink loss, so always specify the exact recovery source in measurements.

**RDB RTO:** load speed varies with file size, I/O speed, RAM, modules/indexes, and app warm-up. Snapshots can raise copy-on-write memory during heavy writes, pressuring RAM and write latency. When `BGSAVE` fails, policies like `stop-writes-on-bgsave-error` can make Redis reject writes; never retry endlessly while ignoring the root cause.

A freshly written RDB **is not a verified backup** until restore-tested in isolation.

## 11. AOF and Durability by fsync Policy

Example:

```conf
appendonly yes
appendfsync everysec
```

| Mode | Behavior | Trade-Off |
| --- | --- | --- |
| `always` | Requests tighter fsync per AOF mechanics | Shrinks write-loss window; can spike write p99 |
| `everysec` | Fsync roughly every second | Recent writes can be lost on OS/power failure; **not a strict 1-second cap** |
| `no` | Lets OS flush per its policy | Harder to bound un-flushed data |

`appendfsync always` **does not guarantee zero data loss** in every scenario: storage/OS/hypervisors can fail, entire hosts/disks can die, and promoted replicas can miss primary-ACKed writes.

### AOF Rewrite and Startup Time

```conf
auto-aof-rewrite-percentage 100
auto-aof-rewrite-min-size 64mb
```

Redis can rewrite AOF into a compact state representation. Redis 7+ typically uses **multi-part AOF**: base file, incremental file(s), and manifest. Never manually delete files looking "old", as that can corrupt the load chain.

```redis
INFO persistence
BGREWRITEAOF
```

Run `BGREWRITEAOF` only on test Redis. Rewrite consumes I/O, CPU, and memory; benchmark with realistic write loads, AOF sizes, and active rewrites. Load time depends on version, data size, and base/incremental formats; never assume AOF always boots slower than RDB by a fixed ratio.

## 12. When Both RDB and AOF Are Enabled

```conf
save 900 1
save 300 10
appendonly yes
appendfsync everysec
```

Enabling both gives convenient RDB snapshots for backups plus AOF for fresher recovery points. However, provision RAM/copy-on-write, disk headroom, and IOPS for both; account for snapshot/rewrite failures and startup behavior when AOF is present.

When both are enabled, Redis **typically prioritizes AOF** at startup for newer state. Exact loading still depends on version and AOF structure; never pair an arbitrary RDB with an arbitrary AOF assuming they form a valid snapshot.

`aof-use-rdb-preamble yes` (where supported) writes an **RDB preamble for the AOF base** after rewrites; it **differs** from enabling RDB snapshot rules via `save`. Keep three concepts separate: RDB snapshots, AOF logging/fsync, and AOF rewrites with RDB-formatted bases.

**Even with RDB + AOF enabled**, measure real recovery rather than checking two enabled config lines.

## 13. WAIT and WAITAOF: Extra Confirmation, Not Magic

Redis offers commands to strengthen write confirmation on supporting deployments.

### WAIT — Waiting for Replica Write Receipt Confirmation

```redis
SET lab:durability:example "value-1"
WAIT 1 1000
```

`WAIT numreplicas timeout` waits for a minimum count of replicas to **acknowledge receiving** prior writes on **the same connection** within milliseconds. Here it waits up to 1,000 ms for at least one replica to report receiving updates, depending on topology.

**Limits:** `WAIT` **does not prove replicas fsynced writes to disk**, does not guarantee that replica wins promotion, and does not create synchronous transactions. Its return value is the **count of replicas that actually acknowledged**, which must be checked against targets; never assume success just because no exception threw.

### WAITAOF — Waiting for AOF fsync Confirmation Where Supported

Redis 7.2+ provides `WAITAOF` on compatible deployments. Syntax:

```redis
SET lab:durability:aof "value-2"
WAITAOF 1 1 1000
```

Arguments are `numlocal numreplicas timeout`: here requesting local AOF fsync and one replica AOF, waiting up to 1,000 ms. The reply shows local/replica counts meeting the command's criteria; **always check replies and actual support**. If AOF is off or `WAITAOF` is unsupported, you cannot "call the command and assume durability".

**WAITAOF does not replace RPO/RTO design:** zone loss, disk failure, failover topology, or SQL/HTTP side effects still need dedicated recovery. Extra round-trips/I/O waits raise p99, so use only when business requires and after benchmarking.

### Rules When Java Uses Wait Commands

- Issue writes and `WAIT`/`WAITAOF` on **the same connection** in exact order.
- Check the actual replica/durability counts confirmed by the reply.
- Fit timeouts inside the request's **overall deadline**.
- On timeout/lost reply after sending `SET`, write state is **unknown**; avoid blind retries on non-idempotent operations like `INCR`.
- Monitor impact on throughput, p95/p99, and fsync backlogs.

## 14. Replication, Sentinel, and Cluster: Less Downtime, Does Not Automatically Fix RPO

A primary Redis node can replicate to replicas:

```text
Java -> primary: SET key newValue -> ACK
             |
             +-- async replication --> replica A
             +-- async replication --> replica B

primary dies before replica A/B receive write
        |
        v
promotion -> ACKed write may be missing
```

**Sentinel** or **Redis Cluster** automatically detects failures and elects new primaries per their protocols. They improve availability yet **do not guarantee every pre-failure ACKed write survives on the new primary**.

In failover drills, measure:

1. When the primary failed and when the system detected it.
2. When the replica promoted and service discovery/topology refreshed.
3. When Java clients reconnected and handled `READONLY`/`MOVED`/`ASK` or role changes.
4. Which ACKed writes **survived on the new primary** vs. vanished.
5. Latency, errors during transition, and when consumers/services stabilized.

### min-replicas-to-write Is Not a Synchronous Guarantee

Settings like `min-replicas-to-write` and `min-replicas-max-lag` let primaries reject writes if too few healthy replicas are within lag thresholds. This **reduces risk** of writing into isolated primaries, yet does not convert async replication into synchronous commits or close every failover window.

### RTO in Redis Cluster Differs from Standalone

Cluster needs slot rerouting, topology refreshes, connection pool shifts, and state convergence. Non-cluster-aware clients fail with `MOVED`/`ASK` even after a primary is serving. Measure **Java API readiness**, not just Redis returning `PONG`.

## 15. Backups, Recovery, and Disaster Recovery Drills

### Persistence Differs from Backups

On-node RDB/AOF primarily serves **node restarts**. Backups handle disk loss, accidental key deletion, corrupted mutations, ransomware, or region outages.

A minimum backup plan covers:

- Backup schedule; source and artifact type (RDB, AOF, or platform snapshots).
- **Backup consistency:** copies captured with guaranteed file consistency; multi-part AOF needs the manifest and linked files.
- Storage isolated by host/zone or account per risk model; restricted access, encryption, and retention.
- Checksums, timestamps, Redis version, config, module compatibility, encryption keys/secrets, and topology metadata.
- How to locate the newest **verified** backup—never treating "file exists" as proof.
- Isolated restore test procedures and data reconciliation.

**Never** randomly copy live AOF files mid-write or delete incremental files thinking they are stale. On Redis 7+, AOF files and manifest must be handled as **one consistent set** per version/tool. Storage snapshots must also use platform-verified consistency mechanisms.

### What Should a Recovery Drill Verify?

1. Create a backup via standard procedures in a test environment.
2. Transfer the backup to another node/volume.
3. Boot a compatible Redis with matching config, never touching production data paths.
4. Inspect sample keys, value checksums, TTLs, Streams, groups, counters, modules.
5. Run verification APIs/workers and measure time **from restore trigger to BUSINESS_READY**.
6. Log backup timestamp, version, checksum, outcome, discrepancies, and manual steps.
7. Rehearse handling a corrupt/missing latest backup: prior versions, offsite copies, or event replay?

**Never test-restore directly onto production Redis for a "quick check".** Restoring replaces state; use isolated environments or approved cutover/rollback procedures.

## 16. TTL and Eviction: Why Missing Keys Post-Restore May Not Be Persistence Bugs

Redis TTL attaches expiration timestamps to keys. On restore, keys past their deadline disappear on load/access per Redis semantics; that can be **correct expiration behavior**, not persistence write loss.

Lab example:

```redis
SET lab:recovery:ttl "temporary" EX 30
TTL lab:recovery:ttl
PTTL lab:recovery:ttl
```

After a 2-minute outage and restart, the key expiring is expected. Similarly:

- `DEL`/`UNLINK` explicitly removes keys.
- `XTRIM` prunes Stream entries.
- `EXPIRE` applies TTL to the whole key; Streams and consumer groups vanish when the key expires.
- `maxmemory` policies can evict keys per rules.
- Cache rebuilds may actively invalidate namespaces.

**RPO measurements require non-TTL marker keys untouched by business deletes.** Measure TTL/eviction **separately** to verify apps handle transient data properly.

Lists/Hashes/Sorted Sets also need **content** reconciliation, not just key counts—e.g., Sorted Set members/scores, Stream IDs/payloads, and group/pending states.

## 17. Streams and Job Queues After Recovery

When Redis hosts job queues, `GET healthkey` succeeding says nothing about in-flight work.

A Streams test should include:

```redis
XADD lab:recovery:jobs * type encode jobId job-42
XGROUP CREATE lab:recovery:jobs group:worker 0 MKSTREAM
XREADGROUP GROUP group:worker worker-a COUNT 1 STREAMS lab:recovery:jobs >
XPENDING lab:recovery:jobs group:worker
```

**Practical setup note:** creating an existing group errors, so initialize groups once per test namespace. This snippet uses new keys/groups and leaves one entry pending pre-fault to check post-restore recovery.

After Redis recovers:

1. Verify entries, Stream IDs, consumer groups, and PEL exist per retention policy.
2. If `worker-a` died before ACK, let surviving workers inspect `XPENDING` and use `XAUTOCLAIM` per idle time and version.
3. Reconcile whether external side effects already executed.
4. `XACK` only after safely persisting business results; handle duplicates via idempotency.
5. Check whether AOF/RDB/replicas dropped entries due to failover or trimming, instead of merely verifying "Stream key exists".

Example:

```redis
XAUTOCLAIM lab:recovery:jobs group:worker worker-b 60000 0-0 COUNT 10
```

A consumer group tracking pending entries **does not automatically restart workers or guarantee job completion**. You need worker supervisors, dead-letter queues, retry budgets, and business reconciliation.

### Reliable List Queues

With `BLMOVE ready processing RIGHT LEFT timeout`, recovery must inspect **both ready and processing lists**, plus app-managed leases/receipts. Checking only `LLEN ready = 0` can report an empty queue while thousands of jobs sit stranded in `processing`.

## 18. Java: Deadlined Post-Restart Data Probe

The illustrative code below uses Jedis to **observe recovery** on test Redis. A separate drill controller must record T0 when fault occurs; this program measures only from probe start until the marker key is readable, **not full business RTO**.

```java
import redis.clients.jedis.Jedis;
import redis.clients.jedis.exceptions.JedisConnectionException;

import java.util.concurrent.TimeUnit;

public class RedisRecoveryProbe {
    public static void main(String[] args) throws InterruptedException {
        final String key = "lab:recovery:baseline";
        final String expected = "ready";
        final long start = System.nanoTime();
        final long deadline = start + TimeUnit.MINUTES.toNanos(5);
        final long pollEveryMillis = 250;

        while (System.nanoTime() < deadline) {
            try (Jedis jedis = new Jedis("localhost", 6379)) {
                String ping = jedis.ping();
                if ("PONG".equals(ping)) {
                    String value = jedis.get(key);
                    if (expected.equals(value)) {
                        long elapsedMs = TimeUnit.NANOSECONDS.toMillis(
                                System.nanoTime() - start);
                        System.out.println("DATA_READY after "
                                + elapsedMs + " ms since probe start");
                        return;
                    }
                    // Missing marker may be real data loss: record separately.
                    System.out.println("Redis reachable, marker=" + value);
                }
            } catch (JedisConnectionException ex) {
                System.out.println("Redis not reachable yet");
            }
            Thread.sleep(pollEveryMillis);
        }
        throw new IllegalStateException("DATA_NOT_READY before deadline");
    }
}
```

**Setup:** on lab Redis, run `SET lab:recovery:baseline ready` before the recovery drill **with no TTL**. If restored from a snapshot predating the marker, test failure can reflect real ACKed data loss—log separately rather than assuming the server merely isn't up yet.

**Limitations of this example:**

- Connects only to standalone localhost; production Cluster/Sentinel need topology-aware clients.
- Creates a new connection each poll to stay self-contained; production should use managed pools and metrics without excessive polling.
- Does not verify ACLs/TLS, full datasets, API latency, consumer groups, or workers.
- Checks only one marker so cannot measure exact RPO; use an **external ACK ledger** as in Section 7.
- Measures from probe start, not from the failure controller. Synchronize clocks if computing RTO.

## 19. Benchmarking: Measuring Latency and Costs Beyond RPO/RTO

Stronger durability costs resources. Measure each option under identical load:

| Metric | Method |
| --- | --- |
| Write p50/p95/p99 | Client-side by command/payload; isolate network/Redis/disk |
| Read p95/p99 | Measure GET/MGET/Hash/Sorted Set/Stream on representative dataset |
| Throughput | Successful writes/reads per second at fixed concurrency |
| BGSAVE duration | `INFO persistence` metrics, snapshot logs |
| AOF rewrite duration | Rewrite metrics, pre/post AOF size |
| Disk IOPS/fsync delay | OS metrics, disk latency, `aof_delayed_fsync` |
| RSS, copy-on-write, memory peak | Redis memory + OS metrics; watch snapshots/rewrites |
| Cold start/recovery load | From process launch to DATA_READY |
| Business RTO | From failure T0 to stable app |
| Observed RPO | External ACK ledger reconciled post-restore |
| Error rate / unknown outcomes | Client logs, timeouts/connection failures, failover |

Measure **steady state**, **RDB snapshot**, **AOF rewrite**, **restart/reload**, and **failover** separately. Benchmarking an empty Redis with 100 keys never represents multi-GB datasets, stream backlogs, and dozens of JVMs reconnecting concurrently.

### **Hypothetical** Example Results (Not Official Redis Benchmarks)

| Policy in Same Lab | Write p99 | Business RTO | Observed RPO | Evaluation vs. Target |
| --- | ---: | ---: | ---: | --- |
| RDB per snapshot interval | 5 ms | 42 s | 160 s | Fails RPO ≤ 5 s |
| AOF everysec | 8 ms | 55 s | 2 s | Meets example RPO ≤ 5 s, RTO ≤ 60 s |
| AOF always | 26 ms | 57 s | 0 s in that run | Check p99 budget and run multiple trials |
| Failover to lagging replica | 9 ms pre-fault | 18 s | 4 s | Good RTO, yet must guard write-loss window |

**Never extrapolate a single "observed RPO = 0" into a promise of "always RPO 0".** Repeat trials across varied scenarios with statistical confidence. Choose by **business SLOs**, not simply picking the lowest number in a mock table.

## 20. Decision Tree: Choosing Policies from Concrete Constraints

```text
Does data have a reliable rebuildable source?
   |
   +-- Yes -> Do rebuild time + source load meet RTO?
   |          |
   |          +-- Yes -> Try no persistence or RDB + cache warm plan
   |          +-- No  -> RDB/AOF to speed rebuild; benchmark restore
   |
   +-- No  -> How much RPO loss is permitted?
                |
                +-- Minutes -> RDB may fit if restore meets SLO
                |
                +-- Seconds -> Try AOF everysec + replicas/backups
                |
                +-- Very small -> AOF always/WAITAOF with matching constraints,
                                  consider stronger source-of-truth/broker/DB
   |
   v
Met RPO/RTO across clean + crash + failover + offsite restore?
   |
   +-- No  -> adjust architecture/config or business requirements
   |
   +-- Yes -> verify write p99, CPU, RAM, disk, backups, runbooks
               |
               v
          Deploy with monitoring + periodic drills
```

**Note:** this path is an **initial testing guide**, not an automated decision rule. For instance, with replicas, primary failures resolve quickly yet replicas lag; shrinking RPO requires evaluating replication protocols and primary durability, not merely increasing snapshot frequency.

### Optimizing by Data Value

- Easily rebuildable data: prioritize availability, self-healing caches, avoiding SQL overload spikes.
- Critical data with an authoritative event log: prioritize replay, idempotency, checkpoints, and periodic reconciliation.
- Data living solely in Redis: enforce strict backup/restore, multi-failure-domain placement, RPO bounds, and recovery drills.
- Financially/legally binding data: anchor an authoritative transactional system; never assume "Redis replication + AOF = zero loss".

## 21. Incident Response and Return-to-Service Runbook

A runbook should name owners, execution authority, RTO/RPO thresholds, and escalation paths when drills fail.

1. **Detect:** receive alerts, log T0, identify affected nodes/shards/regions.
2. **Contain:** stop harmful actions, throttle retry storms, never arbitrarily delete persistence files.
3. **Choose recovery:** safe failover if replicas exist; otherwise restore from verified files/backups.
4. **Preserve evidence:** retain logs, metrics, snapshots, and timelines to identify lost ACKed writes.
5. **Restore service:** verify topology, ACL/TLS, data readiness, API/worker readiness.
6. **Reconcile:** compare transactions/events/Streams, detect duplicates or gaps, backfill from source of truth if available.
7. **Warm and monitor:** ramp traffic gradually, watch DB overload/cache stampedes, error rates, p95/p99.
8. **Close incident:** publish observed RPO/RTO and anomalies, log action items and re-test plans.

Never declare DONE just because the process is up. State up to which checkpoint data recovered and which requests remain unresolved.

## 22. Common Pitfalls and Fixes

| Symptom | Cause / Misconception | Fix |
| --- | --- | --- |
| Redis answers `PING` yet APIs still time out | Java reconnect/pool/cache warm-up unfinished | Measure BUSINESS_READY, not just port availability |
| Observed RPO always 0 despite sudden crash | Probe log/marker lived inside Redis too | Use external ACK ledger, check every checksum |
| Fresh `LASTSAVE` assumed to mean AOF is safe | LASTSAVE is RDB snapshot time | Check AOF metrics and external recovery tests |
| RDB restore loses latest writes | Snapshot predated failure | Measure backup age; consider AOF/replay |
| AOF everysec loses over 1 second | Slow fsync, OS/storage errors, write rate, crash mode | Never treat 1s as hard SLO; monitor fsync p99 |
| AOF always spikes write p99 too high | Disk sync latency/IOPS | Benchmark; choose matching hardware/policy |
| Startup loading AOF takes very long | Large dataset/log or sluggish disk | Rewrite/restore drills; inspect format/manifest |
| Rewrite causes RAM/latency spikes | Fork, copy-on-write, disk contention | Measure peak memory, schedule, and headroom |
| AOF corrupted after "cleaning old logs" | Arbitrary deletion of incrementals/manifest | Use proper tools/runbooks only |
| Replicas exist yet failover loses ACKed writes | Async replication, lag | Measure lag and ACK loss; evaluate WAIT/WAITAOF |
| TTL keys missing after restart | Deadlines passed, expired/evicted | Separate data loss from normal lifecycle |
| Stream key exists yet workers stall | Group pending/consumer recovery skipped | XPENDING/XAUTOCLAIM, idempotency, worker supervisor |
| `DBSIZE` matches yet data is wrong | Missing/stale values, duplicates, wrong keys | Reconcile per key/checksum, not just counts |
| Backups exist yet DR is slow | Never tested download/restore; missing secrets/config | Offsite restore drills, check version compatibility |
| Java retries execute operation twice | Timeout after write left unknown outcome | Operation IDs, idempotency, reconciliation |
| `WAIT` returns fewer replicas than requested | Replication lagged before timeout | Inspect reply; never assume full guarantee |
| Tested on empty Redis so RTO passed | Lacked real workload/dataset size | Benchmark with real size, write rate, and topology |
| Good RTO yet primary DB overloads | Post-restart cache stampede | Warm-up, single-flight, rate limits, fallbacks |

## 23. Practice Exercises: Evidence-Based Measurement

### Exercise A — Calculating RPO from a Write Ledger

Create a hypothetical external log of 10 writes with `sequence`, `ackAt`, and checksums. Suppose failure hits after write #10; after restore only writes #1–#7 survive cleanly.

1. Calculate lost ACKs: **3 writes**.
2. If ACK #7 was at 12:00:05 and ACK #10 at 12:00:08, observed loss window is roughly **3 seconds** by ACK timestamps.
3. Why can't you deduce lost writes from `DBSIZE` if other apps share keys?
4. If write #9 survived while #8 vanished, how must this be reported?
5. How should writes without pre-failure ACKs be classified?

### Exercise B — Measuring Three-Tier Recovery Time

Suppose T0 = 0, Redis PING at 12s, GET/SET verification at 20s, Java reconnect at 35s, API stable at 65s.

1. Compute Redis availability 12s, data readiness 20s, business RTO 65s.
2. Against a 60s target RTO, conclude **missed** even though Redis started.
3. Propose five metrics pinpointing bottlenecks: AOF load, network reconnect, cache misses, SQL throughput, p99.
4. Why shouldn't you sum 12+20+35+65?

### Exercise C — Comparing Policies in Staging

Use an identical dataset/workload and plan four trials:

- Write/read p99 pre-fault and during snapshots/rewrites.
- External ledger ACK records, count/age of lost data.
- Redis load time, API business RTO, RAM/disk usage.
- Trial count, crash/failover/restore scenarios.
- Cost and rationale for selecting a policy against approved RPO/RTO.

**Never inject faults onto production Redis.**

### Exercise D — Backup Restore and TTL/Streams Verification

Spin up a lab Redis with one durable String, one 30s TTL key, a Sorted Set, and a Stream with a consumer group/pending entry. Back up per lab instructions and restore onto an isolated node.

1. Verify the String and Sorted Set scores.
2. Evaluate the TTL key expiring after a 2-minute outage: is that unintended data loss?
3. Inspect Stream IDs/PEL; explain how another worker resumes.
4. Measure the gap from snapshot/backup time until test app API recovery.
5. List which data must be re-read from source of truth before serving.

### Exercise E — Proposing Policies for a Learning Platform

A platform has 5 million cache entries, 50,000 sessions, and an email-sending Stream queue. The primary DB holds lesson data, while the Stream has no other replay source.

- Split into three groups by data value and rebuildability.
- Propose initial RDB/AOF/replica and backup placement strategies.
- Define separate RPO/RTO per group.
- Sketch losing the primary, restoring from backup, and warming 20 JVMs.
- Explain why email might need an outbox instead of relying solely on the Stream.
- Define a dashboard: snapshot/fsync, lag, lost ACKs, pending entries, API p99.

## 24. Self-Check Questions

1. What distinct things do RPO and RTO measure?
2. Why must RTO include Java reconnects and cache warm-up?
3. Why doesn't an RDB snapshot taken 5 minutes ago guarantee a 5-second RPO?
4. Does AOF `everysec` promise never losing more than 1 second of writes?
5. Which cost types can `appendfsync always` increase?
6. How does async replication differ from offsite backups?
7. Does `WAIT` guarantee replicas fsynced writes?
8. What reply values does `WAITAOF` require checking?
9. Does RDB + AOF mean Redis automatically merges any two arbitrary backup files?
10. Why shouldn't Redis 7 multi-part AOF files be manually pruned?
11. Can clean restart tests substitute for power-failure tests?
12. Why keep the ACKed write ledger independent of the tested Redis?
13. If write #100 survived while #99 vanished, why is checking only the final write insufficient?
14. Should losing expired TTL keys count as RPO loss?
15. Why must pending worker state still be recovered even when the Stream key survives?
16. Why can business RTO be many times longer than Redis startup time?
17. Which workloads need p99 measurement during BGSAVE/rewrites?
18. When losing an entire node/zone, is AOF on the same host sufficient?
19. Why do external side effects still need idempotency post-recovery?
20. When should you pick another database/queue as the authoritative primary store?

## 25. Summary

**Measuring Redis recovery must start from business requirements.** RPO defines acceptable data loss; RTO defines maximum outage time. To know whether targets pass, combine an **external ACK ledger** reconciling writes, fault controllers logging incident timestamps, and application probes measuring up to **BUSINESS_READY**—never just `PING`.

**RDB** suits periodic snapshots and checkpoint backups, trading off data gaps between snapshots. **AOF** logs changes per fsync policy for fresher recovery, yet incurs I/O, requires rewrites, and is not immune to disk/replication failures. **Replication/Sentinel/Cluster** boost availability without guaranteeing ACKed writes survive on new primaries. **Independent backups and restore drills** remain essential against major outages or accidental deletions.

For Redis/Java systems, jointly measure **write latency**, snapshot/rewrite impact, network/failovers, cache stampedes, sessions/TTLs, and **Stream consumer group/pending state**. Select policies after rehearsing on representative data, validating against approved RPO/RTO, and maintaining tested recovery runbooks.

### References

- Redis Docs — [Persistence](https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/): RDB, AOF, rewrites, and selection.
- Redis command reference — [BGSAVE](https://redis.io/docs/latest/commands/bgsave/), [BGREWRITEAOF](https://redis.io/docs/latest/commands/bgrewriteaof/), [LASTSAVE](https://redis.io/docs/latest/commands/lastsave/).
- Redis command reference — [INFO](https://redis.io/docs/latest/commands/info/), [WAIT](https://redis.io/docs/latest/commands/wait/), [WAITAOF](https://redis.io/docs/latest/commands/waitaof/).
- Redis Docs — [Replication](https://redis.io/docs/latest/operate/oss_and_stack/management/replication/), [High availability with Sentinel](https://redis.io/docs/latest/operate/oss_and_stack/management/sentinel/).
- Redis Docs — [Redis Cluster specification](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/), [Streams](https://redis.io/docs/latest/develop/data-types/streams/).
