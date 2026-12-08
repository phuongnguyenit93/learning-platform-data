# Rolling Node Upgrades and Client Behavior Verification

## Objectives and Scope

In the `DATABASE_ENGINE_KEY_VALUE_REDIS` module, Redis is used as a key-value data system with String, Hash, Set, Sorted Set, Streams, TTL, and RDB/AOF persistence mechanisms. A successful Redis upgrade must preserve system availability and prove that **the application still reads, writes, reconnects, and handles errors properly** across topology changes.

After this lesson, learners will be able to:

1. Distinguish upgrade plans for Redis Cluster, Redis with Sentinel, and standalone Redis.
2. Organize **node-by-node (rolling)** upgrades, upgrading replicas first and failing over primaries only when a replica is ready.
3. Measure changes in version, replication, hash slots, data, TTL, and service quality.
4. Test Redis clients in Java before, during, and after role transitions; identify cases where commands may execute twice.
5. Define stop conditions, recovery plans, and evidence required to close out an upgrade.

> **Scope:** The examples below primarily apply to **self-managed Redis Open Source**. Redis Cloud/Redis Software, provider-managed Redis services, and Redis running in Kubernetes have their own upgrade procedures; follow the documentation for those platforms. Hostnames, ports, and metric thresholds are illustrative only.

## 1. Why Upgrade Sequentially?

Upgrading Redis usually requires replacing binaries, restarting processes, and sometimes switching primary/replica roles. When a process stops, existing TCP connections drop; in-flight requests may time out. If you stop a primary while its replica is out of sync, the application risks write disruption and losing unreplicated changes.

A **rolling upgrade** upgrades and verifies one node before moving to the next. This limits blast radius, gives an opportunity to halt early when anomalies appear, and leverages replicas to maintain service. It **does not automatically guarantee zero downtime or zero data loss**: outcomes depend on topology, cross-version compatibility, replication, clients, and operation types.

Example of a Redis Cluster with three shards, each having one primary and one replica:

```mermaid
flowchart LR
    APP["Java Application<br/>Redis Cluster client"]
    APP --> A["P-A<br/>slots 0–5460"]
    APP --> B["P-B<br/>slots 5461–10922"]
    APP --> C["P-C<br/>slots 10923–16383"]
    A -->|replication| AR["R-A"]
    B -->|replication| BR["R-B"]
    C -->|replication| CR["R-C"]
```

Once R-A is running the new version and has caught up with P-A, a controlled role switch from P-A to R-A can be performed. After R-A becomes primary, P-A becomes a replica and is upgraded afterward. Repeat for each shard.

Three deployment models to distinguish:

| Deployment | Maintenance path | What to verify in the client |
| --- | --- | --- |
| **Redis Cluster** | Upgrade replica → `CLUSTER FAILOVER` on replica to switch primary → upgrade demoted node | Client understands hash slots, handles `MOVED`/`ASK`, refreshes topology, reconnects to new primary |
| **Primary–replica with Sentinel** | Upgrade replica → switch primary per Sentinel/`FAILOVER` runbook → upgrade old primary | Client queries Sentinel to discover the new primary; check Sentinel quorum and reconnects |
| **Single standalone node** | Back up → schedule service stop → swap version → start and verify | Client faces full disruption during restart; no automatic failover |

Never use `CLUSTER FAILOVER` on a Sentinel-only deployment. Conversely, do not treat Sentinel as a router for Redis Cluster.

## 2. Preconditions Before Touching the First Node

### 2.1. Confirm Upgrade Path and Recovery Capability

Before opening the maintenance window, clearly answer:

- **Source and target:** exact Redis version running on each node; target version; documentation on supported upgrade paths, config changes, protocol, commands, ACL, TLS, and modules. Major-version upgrade paths must be checked specifically, including whether old and new versions can temporarily coexist during replication.
- **Application:** Lettuce/Jedis/Spring Data Redis versions; how Redis Cluster/Sentinel discovery works; timeouts, retries, topology refresh; whether clients read from replicas, use Pub/Sub, Streams, Lua scripts, or Redis Functions.
- **Fault tolerance:** whether every primary has a healthy replica, whether Sentinel has quorum, whether failure domains are independent, and whether CPU/RAM/disk/network have headroom if a replica performs a full resync.
- **Data:** active persistence config, where RDB/AOF files live, whether a valid backup was taken and **successfully restore-tested in an isolated environment**; whether there is a plan if reverting to the old binary is not possible after upgrade.
- **Abort capability:** who has authority to halt, which metrics are stop thresholds, and where logs and dashboards will be stored.

For instance, Redis documentation on upgrading to Redis 8 lists specific supported paths from Redis Open Source 7.x and Redis Stack 7.2/7.4. Do not generalize that rule to every version pair. Additionally, features such as Redis Search may be impacted while a cluster runs mixed versions; verify in staging with realistic data and queries.

### 2.2. Capture Baseline State

Example commands in a shell with `redis-cli`. Replace hostnames with the real address of **the right** node and add `--tls`, `--user`, or appropriate authentication flags. Never leave passwords in shell history; use `REDISCLI_AUTH` via your environment's secret manager.

```bash
# On any node of the Redis Cluster
redis-cli -h redis-a.example -p 6379 INFO server
redis-cli -h redis-a.example -p 6379 INFO replication
redis-cli -h redis-a.example -p 6379 INFO persistence
redis-cli -h redis-a.example -p 6379 CLUSTER INFO
redis-cli -h redis-a.example -p 6379 CLUSTER NODES
redis-cli --cluster check redis-a.example:6379

# On each node: record version and data directory location
redis-cli -h redis-a.example -p 6379 INFO server
redis-cli -h redis-a.example -p 6379 CONFIG GET dir dbfilename appendonly appenddirname
```

Capture at minimum these signals:

| Group | What to observe | Meaning |
| --- | --- | --- |
| Version | `redis_version`, binary, and startup config | Track which nodes are upgraded vs. pending |
| Cluster | `cluster_state:ok`, `cluster_slots_assigned:16384`, `cluster_slots_ok:16384`, `fail`/`pfail` slot count = 0, `CLUSTER NODES` | All slots have a serving primary, no abnormal node failures |
| Replication | `role`, `master_link_status:up` on replica, `master_sync_in_progress:0`, replication offset and lag | Replica is ready before switching roles |
| Persistence | `rdb_last_bgsave_status`, `aof_last_write_status` (if used), free disk space | Do not carry persistence errors into the next step |
| Service | throughput, error rate, timeouts, reconnects, p95/p99 latency, queue depth | Measure application impact instead of only checking `PING` |
| Resources | RAM, fork/copy-on-write, CPU, disk I/O, network, rejected connections | Detect impact of snapshots and replica full syncs |

For Redis Cluster, inspect `CLUSTER NODES` across multiple primaries; a single local view can be stale. For Sentinel, also save `SENTINEL CKQUORUM` and the primary address advertised by Sentinel:

```bash
redis-cli -h sentinel-a.example -p 26379 SENTINEL CKQUORUM mymaster
redis-cli -h sentinel-a.example -p 26379 SENTINEL get-master-addr-by-name mymaster
```

### 2.3. Backup and Rehearsal

In live environments, avoid treating `SAVE` as a background task: `SAVE` blocks Redis while writing the snapshot. Use `BGSAVE` per persistence policy, waiting for `rdb_bgsave_in_progress:0` and `rdb_last_bgsave_status:ok` before copying the RDB safely. If using AOF, determine the exact multi-part AOF layout and config directory of the current version; take a consistent filesystem snapshot or use a verified backup procedure.

```bash
redis-cli -h redis-a.example -p 6379 BGSAVE
redis-cli -h redis-a.example -p 6379 INFO persistence
```

A single file copy from one shard **does not represent a transactionally consistent snapshot of the entire Redis Cluster**. If the application performs cross-shard updates, backup/restore procedures must account for business consistency. Also back up binaries, configuration files, ACLs, certificates, and required topology details separately. Do not assume RDB/AOF files written by the new version are always readable by the old binary.

## 3. Rolling Upgrade Procedure for Redis Cluster

Schedule an upgrade window, open monitoring dashboards, and run a continuous client probe. Perform **only one topology change or one restart at a time**, waiting until all "proceed" criteria are satisfied before moving on. If a shard has only one replica, stopping that replica for upgrade leaves the shard temporarily without primary failover redundancy; consider adding a replica or using an approved risk window.

### Step 1: Upgrade the Replica of the First Shard

1. Select replica R-A, confirm exactly which primary P-A it follows, verify the replication link is healthy, and ensure no other topology changes are occurring in the cluster.
2. Stop R-A using your deployment method (systemd/container/orchestrator). Install the **exact** target binary or image, preserving required configs, data dir, file permissions, and volumes.
3. Start R-A; wait for it to reconnect, finish syncing, and exit initial/full sync.
4. Check R-A's `redis_version` and confirm it **remains a replica**. Verify logs, `INFO replication`, and `CLUSTER NODES`.
5. Run application smoke tests; if passing, proceed similarly with remaining replicas one node at a time.

Stop/install/start commands depend on infrastructure, so do not substitute a single generic shell command for every platform. Illustrative verification commands:

```bash
redis-cli -h redis-ra.example -p 6379 INFO server
redis-cli -h redis-ra.example -p 6379 INFO replication
redis-cli -h redis-ra.example -p 6379 CLUSTER NODES
redis-cli -h redis-a.example  -p 6379 CLUSTER REPLICAS <PRIMARY_A_NODE_ID>
```

After restart, `master_link_status:up` is necessary but not sufficient; confirm the replica has caught up or lag is within acceptable bounds. If the replica is still downloading a full snapshot or reporting I/O errors, **do not fail over the primary yet**.

### Step 2: Controlled Primary Failover

Once replica R-A (upgraded) is ready, run the command **on R-A itself**:

```bash
redis-cli -h redis-ra.example -p 6379 CLUSTER FAILOVER
```

With standard `CLUSTER FAILOVER`, Redis coordinates primary and replica, waiting for the replica to catch up to the required replication offset before switching roles. During the handoff, some writes may pause, time out, or lose connections. Receiving `OK` only confirms **the failover request was accepted**, not that the role switch has finished.

Wait and verify:

```bash
# Former replica R-A should now be primary
redis-cli -h redis-ra.example -p 6379 INFO replication

# Former primary P-A should now be replica
redis-cli -h redis-a.example -p 6379 INFO replication

redis-cli -h redis-ra.example -p 6379 CLUSTER INFO
redis-cli -h redis-ra.example -p 6379 CLUSTER NODES
redis-cli --cluster check redis-ra.example:6379
```

Consider this step successful only once roles, slot ownership, and cluster health stabilize, and clients discover the new primary. **Never use `CLUSTER FAILOVER FORCE` or `TAKEOVER` as a normal upgrade path**: those options bypass safety coordination and are meant for special failure situations. If failover times out, pause the plan to investigate instead of blindly repeating the command.

### Step 3: Upgrade the Demoted Old Primary

P-A is now a replica. Upgrade and restart P-A as in Step 1; wait for it to resync with primary R-A and confirm both nodes run the target version. Usually there is no need to fail back solely to keep the old hostname as primary; if returning to the prior topology is required, schedule a separate verified failover.

### Step 4: Repeat Per Shard and Final Verification

Repeat the same process for shards B and C. After **each** restart/failover:

- All primaries remain up, all slots are owned, and cluster state reports `ok`.
- No prolonged replication syncs, persistent disconnects, or new error logs occur.
- Upgraded node count increases as planned; each node's role matches current topology.
- Clients resume reading/writing, and latency and error rates return to defined thresholds.

At completion, verify **every** node runs the target version, both replicas and primaries; `redis-cli --cluster check` passes; and post-upgrade backups and restore tests are clearly scheduled.

## 4. Sentinel and Standalone Redis Cases

With **Sentinel**, upgrade replicas first just like Redis Cluster, while also verifying quorum. Applications must query Sentinel for the current primary; hardcoding the old primary address breaks on role change. Coordinated primary switching must follow the runbook matching your version and Sentinel setup; Redis 6.2+ provides `FAILOVER` to coordinate primary-to-replica switching, while Sentinel handles automatic election on failures. After a role switch, verify both `INFO replication` and `SENTINEL get-master-addr-by-name` across multiple Sentinels before restarting the demoted node.

With **standalone**, there is no replica to serve traffic and no cluster to shift roles. Prepare backups, test-restore, schedule a write pause or maintenance mode in the application, and allow traffic back only after startup verification passes. Never call this a zero-downtime rolling upgrade.

## 5. Client Testing: Focus on Business Outcomes

A Redis cluster can return `cluster_state:ok` while the application still fails due to stale topology caches, bad retries, or unrecovered connection pools. Therefore, run a **continuous canary before, during, and after each step**, using the exact network path, TLS, ACLs, and client configuration of the real application.

### 5.1. Test Matrix

| Scenario | Expected behavior | Evidence to retain |
| --- | --- | --- |
| Read/write String, Hash, Set, Sorted Set | Writes succeed and data reads back accurately before/after primary switch | Success rate, value discrepancies, latency |
| `SET key value EX seconds`, `TTL`/`PTTL` | TTL remains meaningful, not inadvertently cleared or turned persistent | TTL before/after, confirm key expires at expected deadline |
| Cluster failover | Cluster-aware client refreshes topology, follows `MOVED` to new primary, restores connections | Reconnect count, `MOVED` count, recovery time, timeouts |
| Slot shifts / separate resharding if any | Client handles `ASK` per migration protocol | Redirect counts and final client errors |
| `INCR`, `LPUSH`, `XADD` writes during TCP drop | Strategy exists to prevent duplicate execution or deduplicate in business logic | Request ID, actual net effect after retries |
| `MULTI/EXEC`, pipeline | Client handles uncertain server execution progress; never assumes rollback | Transaction logs, final data verification |
| Streams + consumer groups | Consumer reconnects; handles pending entries and acks as designed | `XPENDING`, duplicate/missed rate, consumer lag |
| Pub/Sub | Client resubscribes; accepts messages published while disconnected may be missed | Subscription/reconnect events; message loss count in test |
| Lua scripts / functions | If script cache is absent on new node, client handles `NOSCRIPT` via proper load/retry; check function deployment | `NOSCRIPT` errors, script/function inventory |
| Reading from replicas | Accepts eventual consistency; does not flag errors merely for stale reads within allowed bounds | Replica lag, read-time discrepancy |

**Note on retries:** When a client times out or a socket closes after sending a command, it may **not know** whether Redis applied the command. Resending `INCR`/`XADD`/`LPUSH` can apply the effect twice. Many clients, including Lettuce in its default configuration, automatically reconnect and replay queued commands; applications must distinguish idempotent from non-idempotent operations. Best practice is using unique request IDs with business-layer deduplication or carefully designed atomic scripts/transactions.

`SET`ting the same value again often works for smoke tests, yet overwriting a shared key can still clobber another writer's update. Use a dedicated namespace such as `upgrade:{smoke}:...`; the `{smoke}` syntax is a hash tag ensuring related keys route to the same slot when testing multi-key commands.

### 5.2. Manual Verification with redis-cli

`redis-cli -c` follows Redis Cluster redirects. Run these operations **during** each node restart/failover, not only after completion:

```bash
redis-cli -c -h redis-a.example -p 6379 \
  SET 'upgrade:{smoke}:string' 'ok' EX 120

redis-cli -c -h redis-b.example -p 6379 \
  GET 'upgrade:{smoke}:string'

redis-cli -c -h redis-c.example -p 6379 \
  TTL 'upgrade:{smoke}:string'

redis-cli -c -h redis-a.example -p 6379 \
  HSET 'upgrade:{smoke}:hash' field value
redis-cli -c -h redis-b.example -p 6379 \
  HGET 'upgrade:{smoke}:hash' field
```

Target different entry points to confirm the client locates the slot owner. `TTL` should fall within a reasonable range while unexpired; `-1` means the key exists without expiration, `-2` means the key does not exist. If the canary uses a 120-second TTL and sits idle past 120 seconds, `-2` is normal behavior, not data loss.

Also test long-lived connections, concurrent connections, and in-flight operations during failover. Verify recovery duration, timeout rates, and restored read/write capability; `PING` succeeding is insufficient to conclude readiness.

### 5.3. Java Example with Lettuce Cluster

Illustrative code for a **Redis Cluster-aware** client (Java 17+, Lettuce version matching your project). Applications must supply seed hosts, TLS, ACLs, and timeouts via real configuration. Declaring multiple seeds avoids single-entry-point dependency; periodic topology refresh helps detect changes after failover.

```java
import io.lettuce.core.RedisURI;
import io.lettuce.core.cluster.ClusterClientOptions;
import io.lettuce.core.cluster.ClusterTopologyRefreshOptions;
import io.lettuce.core.cluster.RedisClusterClient;
import io.lettuce.core.cluster.api.StatefulRedisClusterConnection;
import io.lettuce.core.cluster.api.sync.RedisAdvancedClusterCommands;

import java.time.Duration;
import java.util.List;
import java.util.UUID;

public class RedisUpgradeSmokeTest {
    public static void main(String[] args) throws InterruptedException {
        List<RedisURI> seeds = List.of(
            RedisURI.create("redis://redis-a.example:6379"),
            RedisURI.create("redis://redis-b.example:6379"),
            RedisURI.create("redis://redis-c.example:6379")
        );

        RedisClusterClient client = RedisClusterClient.create(seeds);
        ClusterTopologyRefreshOptions refresh =
            ClusterTopologyRefreshOptions.builder()
                .enablePeriodicRefresh(Duration.ofSeconds(30))
                .enableAllAdaptiveRefreshTriggers()
                .build();

        client.setOptions(
            ClusterClientOptions.builder()
                .autoReconnect(true)
                .topologyRefreshOptions(refresh)
                .build()
        );
        client.setDefaultTimeout(Duration.ofSeconds(3));

        try (StatefulRedisClusterConnection<String, String> connection =
                 client.connect()) {
            RedisAdvancedClusterCommands<String, String> redis = connection.sync();

            for (int i = 0; i < 300; i++) {
                String key = "upgrade:{smoke}:probe";
                String expected = UUID.randomUUID().toString();
                long start = System.nanoTime();

                try {
                    redis.setex(key, 120, expected);
                    String actual = redis.get(key);
                    Long ttl = redis.ttl(key);
                    if (!expected.equals(actual) || ttl == null || ttl <= 0) {
                        throw new IllegalStateException(
                            "Data or TTL mismatch: actual=" + actual + ", ttl=" + ttl
                        );
                    }
                    long millis = (System.nanoTime() - start) / 1_000_000L;
                    System.out.printf("OK latency_ms=%d ttl=%d%n", millis, ttl);
                } catch (Exception error) {
                    System.err.println("ERROR " + error.getClass().getSimpleName()
                        + ": " + error.getMessage());
                    // Log metrics and correlation IDs in real applications.
                    // Never blindly retry commands with non-idempotent effects.
                }

                Thread.sleep(1000);
            }
        } finally {
            client.shutdown();
        }
    }
}
```

This is a **simple canary**, not a load test suite or proof every write is preserved. The loop reuses one dedicated canary key, keeps the client alive across multiple role changes, logs latency/errors, and does not swallow exceptions. The sample intentionally omits passwords. With Lettuce 7, several adaptive triggers are enabled by default; always verify the exact API and defaults for your project's library version.

In production systems, expand this to two independent test threads: one writing `requestId`/payload and another reading back to reconcile on Redis, while recording per-operation metrics. Use a workload reflecting real proportions of GET/SET, Hash, Set, Sorted Set, Streams, and TTLs, including p99 and in-flight requests during primary switches.

## 6. Observation Plan and Stop Triggers

Define thresholds based on SLOs prior to upgrading. The numbers below are **illustrative check examples** and must be replaced with your system's baseline:

| Stage | Proceed condition | Stop and investigate condition |
| --- | --- | --- |
| Pre-change | Cluster `ok`, full slots, replica caught up, backup/restore tested, canary at baseline | Any shard lacks a healthy replica or backup is unverified |
| Post-replica restart | New version verified, replica sync finished, client continues operating normally | Prolonged full sync, persistence errors, CPU/disk saturation, rising timeouts |
| Post `CLUSTER FAILOVER` | Roles switched properly, zero slots lost, application recovers within SLO | Ambiguous roles, cluster `fail`, sustained `MOVED`/timeouts, errors exceed threshold |
| After each shard | Errors drop to baseline, p95/p99 stabilize, zero abnormal duplicate writes | Data corruption, abnormal TTLs, Streams backlog failing to recover |
| Completion | All nodes at target version; data, metrics, logs, and client checks PASS | Nodes still on old version for unclear reasons or unverified recovery |

For example, operations might set a stop threshold if the canary reports continuous errors for over 30 seconds, if `cluster_state` switches to `fail`, or if p99 exceeds 2x baseline across consecutive observation windows. These thresholds are **not universal Redis guarantees**; handoff times and availability needs must be measured in your real environment.

Keep a timeline table like the following:

| Time | Node / action | Version, role before → after | Cluster / replica | p99, timeouts, retries | Decision |
| --- | --- | --- | --- | --- | --- |
| T0 | Capture baseline | P-A v1, R-A v1 | ok / sync | p99=4 ms, 0 timeouts | Start |
| T1 | Restart R-A | R-A v1 → v2 (replica) | ok / sync | p99=5 ms | Proceed |
| T2 | Failover R-A | R-A replica → primary | ok / sync | brief timeout, recovered | Proceed |
| T3 | Restart P-A | P-A v1 → v2 (replica) | ok / sync | p99=4 ms | Shard A complete |

Table values are illustrative; real logs must include timestamps, `INFO`/`CLUSTER NODES` snapshots, Redis logs, and client logs for post-incident traceability.

## 7. Common Incidents and Recovery Options

**1. Replica fails to resync after restart.** Check `INFO replication`, replication handshake logs, credentials/ACLs, primary–replica network, disk, and new configuration. Never fail over to a replica showing `master_sync_in_progress:1` or unassessed lag.

**2. `CLUSTER FAILOVER` returns `OK` but role does not change.** `OK` is not the final result; inspect replica logs for election timeouts or errors, verify the replica is known to primaries, and ensure enough primaries exist to approve failover. Never use `FORCE`/`TAKEOVER` to bypass verification.

**3. Cluster is healthy, yet Java client still errors.** Check whether the driver is cluster-aware or standalone, seed addresses, DNS/TLS, connectivity to node addresses advertised in topology, periodic/adaptive refresh, timeouts, queue size, and error classification. Clients must have network reachability to all cluster data nodes; reaching only the first seed is insufficient.

**4. Duplicate writes after reconnect.** Reconcile request IDs and data state, and review driver replay settings and application retries. A timeout does not prove a command did not run. Move non-idempotent actions to deduplication protocols or handle outcomes in business logic.

**5. Abnormal TTL, Streams, or Pub/Sub behavior.** Inspect expiry with `PTTL`, Stream pending lists with `XPENDING`, and ack/redelivery flows; Pub/Sub clients must resubscribe and accept message loss during disconnects. Never use Pub/Sub as a durable, replayable event channel.

**6. New version causes severe errors.** Halt before upgrading the next node, keep the current cluster stable, gather evidence, and follow the approved recovery plan. If reverting to the old binary is needed, **first** verify RDB/AOF format and module compatibility; never downgrade in-place simply because old binaries exist. Often, restoring from a verified pre-upgrade backup or routing traffic back to an old cluster is safer.

Rollback is not necessarily symmetric with upgrade. Specifically, once new writes occur on the new version, restoring an old backup can lose changes made after the backup timestamp. Quantify RPO/RTO and have a business data reconciliation plan.

## 8. Hands-On Exercise: Upgrading One Shard in a Six-Node Cluster

**Context:** Redis Cluster P-A/R-A, P-B/R-B, P-C/R-C; Java application using Lettuce; caches using String/Hash with TTL, plus a Redis Stream with a consumer group. Assume all nodes run a source version compatible with the target version and restore tests have passed.

Tasks in a test environment:

1. Capture baseline `INFO`, `CLUSTER NODES`, `redis-cli --cluster check`, and Java client error/latency graphs.
2. Run a continuous `SET EX`/`GET`/`TTL` canary; start a Stream consumer and measure pending count and lag.
3. Upgrade **only R-A**, wait for sync, and prove P-A remains primary while R-A runs the new version.
4. Send `CLUSTER FAILOVER` on R-A; log start time, role-switch duration, all timeouts, and canary results.
5. Upgrade P-A after it becomes a replica; re-verify data and sync status.
6. Intentionally let the canary hold its existing connection throughout the process; analyze `MOVED`, reconnects, transient errors, and command replay behavior. Never inject faults in production.
7. Compare p95/p99, error rates, and Stream pending counts before/after; explain whether the upgrade qualifies to proceed to shard B or must halt.

**Acceptance criteria:** both shard A nodes run the target version; expected roles are active; cluster covers all 16,384 slots and reports `ok`; replica is healthy; canary recovers within predefined bounds; no corrupted data/TTLs; Stream consumer handles pending entries per policy; and logs exist for every role change.

**Self-check questions:**

- Why must you upgrade and wait for the replica to sync before switching the primary?
- Why is `CLUSTER FAILOVER` returning `OK` insufficient to confirm the operation completed?
- If a client times out right after `INCR`, can it retry unconditionally? Why or why not?
- Why are `PING` and `cluster_state:ok` checks insufficient to approve an upgrade?
- How do role switches and restarts differently affect Strings with TTL, Streams consumer groups, and Pub/Sub?

## References

- [Redis — Scale with Redis Cluster](https://redis.io/docs/latest/operate/oss_and_stack/management/scaling/): cluster fundamentals, manual failover, and rolling node upgrades.
- [Redis — CLUSTER FAILOVER](https://redis.io/docs/latest/commands/cluster-failover/): coordinated failover, meaning of `OK`, notes on `FORCE` and `TAKEOVER`.
- [Redis — Upgrade a Redis cluster to Redis 8](https://redis.io/docs/latest/operate/oss_and_stack/install/upgrade/cluster/): upgrade conditions and post-upgrade verification for a specific version path.
- [Redis — High availability with Sentinel](https://redis.io/docs/latest/operate/oss_and_stack/management/sentinel/): quorum, primary discovery, and failover behavior.
- [Redis — FAILOVER](https://redis.io/docs/latest/commands/failover/): coordinated failover command for non-Cluster deployments, version dependent.
- [Redis — Lettuce production usage](https://redis.io/docs/latest/develop/clients/lettuce/produsage/): reconnects and command replay during network interruptions.
