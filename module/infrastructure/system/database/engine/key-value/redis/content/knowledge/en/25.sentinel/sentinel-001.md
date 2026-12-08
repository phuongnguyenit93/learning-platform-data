# Sentinel's Role and High Availability Architecture in Redis

## 1. What Problem Does Redis Sentinel Solve?

In the learning platform and Java services, Redis commonly stores caches, sessions, counters, Sorted Sets, keys with TTL, and Streams for event processing. If an application connects only to **a single Redis primary**, when the primary or its host fails, even healthy services may be unable to read from or write to Redis.

**Redis Sentinel** is a mechanism for **monitoring, failure detection, automatic primary role switching** (*automatic failover*), and **providing the current primary address** to applications in a primary–replica Redis setup. Sentinel helps reduce downtime when the primary can no longer serve traffic, but it **does not guarantee that every acknowledged write will survive a failover**.

Example before and after a failure:

```text
Before failure:
Java services ----> Redis primary A:6379
                         |          |
                         v          v
                   Replica B     Replica C
                         ^          ^
                         |          |
                   Sentinel monitors

When primary A is lost:
Sentinels detect, reach quorum, elect leader
                  |
                  v
             Promote B
                  |
                  v
Java (Sentinel-aware client) ---> Primary B
                                      |
                                      v
                                  Replica C
```

**Learning objectives:** explain the four roles of Sentinel; understand multi-Sentinel and replica deployment diagrams; distinguish `SDOWN`, `ODOWN`, quorum, and majority; describe leader election and failover; configure and inspect using Redis CLI; use Java Lettuce through Sentinel; understand impacts on RTO, RPO, split-brain, ACLs, and operations.

**Context:** this document belongs to the `DATABASE_ENGINE_KEY_VALUE_REDIS` module, supporting the design of Redis systems with cache, Streams, TTL, persistence, replication, clustering, and Java clients. Fault injection exercises are only performed in authorized test environments.

## 2. Distinguishing Redis Primary–Replica, Sentinel, Cluster, and Persistence

| Component | Main function | Does not guarantee on its own |
| --- | --- | --- |
| **Redis primary–replica replication** | Replicates data from primary to replicas, supporting read scaling and primary replacement. | Automatic election of a new primary when the primary fails; that writes ACKed on the primary always exist on replicas. |
| **Redis Sentinel** | Monitors nodes, detects failures, coordinates failover, announces the new primary. | Data sharding, exactly-once, zero data loss, backup restoration. |
| **Redis Cluster** | Distributes keys across hash slots, with its own replication/failover model. | Automatic use of Sentinel; ability to write across every network partition. |
| **RDB/AOF persistence** | Saves Redis state on disk for recovery after restarts or crashes. | Automatic primary role switching; DR when all storage is lost without backups. |
| **Backup/restore** | Recovers from accidental deletions, storage corruption, or host/zone loss depending on design. | Low RTO if unrehearsed, or always having the latest data. |

**Do not attach Sentinel to Redis Cluster as a required component.** Redis Cluster has its own failure detection and failover mechanisms; Sentinel is typically used when data is managed by **an unsharded primary–replica group**, or multiple independent groups monitored separately by Sentinel.

For example, two services both use Redis: one Redis Sentinel group for sessions, one Redis Cluster for distributed keys. They are **two different architectures**, not two modes of a single Sentinel command.

## 3. The Four Roles of Sentinel

### 3.1. Monitoring

Sentinel actively checks whether Redis primaries and replicas are responding properly. Sentinels also exchange state information with one another. Connections and check intervals are managed internally by Redis, not by a Java cron job that the application has to write itself.

### 3.2. Notification

Sentinel emits events describing state changes such as a server suspected of losing connectivity, a master evaluated as down, a failover starting, or a master being switched. Clients and ops can observe these events, logs, or integrate scripts according to configured mechanisms.

**Notifications are not a durable event log:** if an application misses a Sentinel event, it still needs to query the current state from Sentinel/Redis itself. Do not use Sentinel Pub/Sub as a queue requiring replay.

### 3.3. Automatic failover

When multiple Sentinels agree that the primary is down and a leader is elected, Sentinel coordinates selecting a suitable replica to promote to the new primary, then instructs the remaining replicas to follow the new primary.

### 3.4. Configuration provider — primary address discovery source

Applications can ask Sentinel for the current host/port of the monitored group's primary. During a failover, a **Sentinel-aware client** can rediscover the new primary and reconnect.

```redis
SENTINEL GET-MASTER-ADDR-BY-NAME mymaster
```

The command above is sent to **Sentinel** (default port `26379`), not to the Redis data node `6379`. It typically returns two components—the address and port of the primary known to Sentinel.

Sentinel **is not a proxy that forwards GET/SET**: Java uses the address provided by Sentinel to connect directly to the **Redis data node**.

## 4. Minimum High Availability Architecture

A typical model: one primary, at least one replica, and **three independent Sentinel processes** placed in appropriate failure domains. Illustrative example:

```text
                  Java Service A / Java Service B
                       |             |
                       | Query sentinels
                       v             v
       +----------------+-------------+----------------+
       |                |                              |
  Sentinel S1       Sentinel S2                  Sentinel S3
  host A:26379      host B:26379                 host C:26379
       \                |                           /
        \               | Quorum / election        /
         +--------------+--------------------------+
                        |
             Monitored group: mymaster
                        |
                     Primary A
                  10.0.10.11:6379
                        |
               asynchronous replication
                    /           \
                   v             v
              Replica B      Replica C
           10.0.10.12:6379 10.0.10.13:6379
```

| Component | Where does it run? | Responsibility |
| --- | --- | --- |
| Redis primary | Node A | Receives writes, supplies data to replicas. |
| Redis replica B/C | Node B/C | Receives data copies, serves as promotion candidates. |
| Sentinel S1/S2/S3 | Three independent environments | Monitors, exchanges assessments, elects leader, coordinates failover. |
| Java clients | Application nodes | Discovers primary from Sentinel, auto-reconnects, and handles errors/timeouts. |

**Sentinel is a separate process** (listening on port `26379` by default); it does not store the entire dataset on behalf of Redis. The Redis primary/replicas hold the data. A Sentinel can be colocated with each Redis node in small setups, **but** failure domains must be evaluated: three Sentinels on the same VM/physical host provide zero survivability against losing that host.

Three Sentinels is a **common deployment recommendation**, not a mandatory syntax requirement; one or two Sentinels can still start, but will not meet the desired fault-tolerance/election guarantees during partitions or node loss. Using an **odd number, usually three or more**, makes quorum/majority operations clear. Across multiple sites or network zones, placement and latency must be designed based on actual failure domains.

## 5. How Does Quorum Differ from Majority?

This is one of the most commonly misunderstood aspects of Sentinel.

- **Quorum**: the minimum number of Sentinels that must agree the primary is no longer operating to mark the primary **Objectively Down (ODOWN)**.
- **Majority**: a majority of known Sentinels in the monitoring set must vote to authorize a Sentinel leader to proceed with failover; a small quorum **does not on its own authorize** switching the primary if a majority of votes is lacking.

Example:

```conf
sentinel monitor mymaster 10.0.10.11 6379 2
```

The trailing `2` is the **ODOWN quorum**, not the number of replicas or total Sentinels. With 3 Sentinels, the majority is 2. With 5 Sentinels, the majority is 3.

| Known Sentinels | Configured quorum | To mark ODOWN | To elect failover leader |
| ---: | ---: | --- | --- |
| 3 | 2 | At least 2 Sentinels agree it is down | Requires majority of 2 votes and quorum requirement |
| 5 | 2 | At least 2 Sentinels agree it is down | Still requires majority of 3 votes, not just 2 |
| 5 | 3 | At least 3 Sentinels agree it is down | Requires majority of 3 votes and quorum |
| 5 | 4 | At least 4 Sentinels agree it is down | Must satisfy quorum condition of 4, even though majority is 3 |

In principle, executing a failover must satisfy **both quorum and majority** (for the set of Sentinels known at that time). A quorum that is too low can increase false ODOWN judgments during network flaps; a quorum that is too high can prevent a disconnected group from confirming ODOWN.

### Network loss example

There are 5 Sentinels, quorum = 2. One partition leaves 2 Sentinels seeing the primary down: they can reach an ODOWN assessment, **but cannot elect a leader with 3 votes on their own**, so they will not switch the primary without the required consensus.

Conversely, with 3 Sentinels and quorum 2, when only one Sentinel remains alive, it can continue monitoring/logging but **must not unilaterally trigger a failover**.

## 6. SDOWN and ODOWN: Two Levels of Failure Detection

### SDOWN — Subjectively Down

An independent Sentinel evaluates a Redis instance as not responding appropriately within its configured `down-after-milliseconds` window. This is a **local judgment**; it may be caused by a Redis crash, CPU/IO overload, a network interruption between Sentinel and Redis, or a timeout that is too short.

```conf
sentinel down-after-milliseconds mymaster 10000
```

For example, `10000` corresponds to 10 seconds. Do not assume a master will always be detected dead at exactly 10,000 ms; the outcome also depends on check schedules, timeouts, network, and load. This value may be too sensitive for environments with long pauses/latency; testing and runbooks are needed to define policy.

### ODOWN — Objectively Down

A Sentinel collects enough assessments from peer Sentinels to meet the **quorum** for the **monitored primary**, thereby marking it ODOWN. This state is used to proceed toward leader election and failover.

```text
Primary times out
    |
    v
S1 -> SDOWN (local judgment)
S2 -> SDOWN (local judgment)
S3 -> still sees primary normally
    |
    v
If quorum=2: S1/S2 can evaluate ODOWN
    |
    v
Elect leader, requiring valid majority/quorum
    |
    v
Failover or stop if conditions are not met
```

**Do not confuse ODOWN with "all Redis data nodes are lost."** A primary may be judged down while replicas remain healthy. Sentinel's job is to select an eligible replica to replace the primary. Conversely, if all replicas are dead or too far behind, Sentinel may detect down but have no promotion candidate.

**SDOWN/ODOWN is not proof of data loss** and is not a signal to unconditionally retry non-idempotent writes.

## 7. Leader Election and Failover Step by Step

Sentinels exchange state information, monitoring configuration, and epochs. When the primary is evaluated as ODOWN and failover is possible, Sentinels attempt to elect a **Sentinel leader for the corresponding epoch**. The leader coordinates the role transition.

Typical flow:

```text
1. One/some Sentinels mark primary SDOWN
                     |
2. Quorum reached -> ODOWN
                     |
3. Sentinel requests votes in an epoch
                     |
4. Majority + quorum reached -> leader elected
                     |
5. Leader selects an eligible replica
                     |
6. Sends promotion request to replica (REPLICAOF NO ONE)
                     |
7. Confirms replica has become primary
                     |
8. Instructs other replicas to follow new primary
                     |
9. Publishes new primary configuration (+switch-master)
                     |
10. When old primary returns: reconfigures it as a replica
```

This diagram is a conceptual sequence. Event timings, replica synchronization, and configuration updates may overlap; a failed attempt may be retried in a subsequent epoch per Sentinel's mechanism.

Common operational events include `+sdown`, `+odown`, `+try-failover`, `+elected-leader`, `+selected-slave`, `+promoted-slave`, and `+switch-master`. Event names and log details may vary by version; read by state semantics rather than relying solely on a single message string.

### Why elect a leader?

If multiple Sentinels simultaneously promoted different replicas, conflicting coordination would risk creating two independent primaries. Epoch-based leader election aims to **coordinate a single failover direction** among authorized Sentinels. However, the possibility that the **old primary still accepts writes in a network partition** is a separate risk to manage; do not assume Sentinel eliminates every form of split-brain.

## 8. Which Replica Does Sentinel Choose to Promote?

Not every replica is valid. Sentinel examines connection status, how up to date it is, configured priority, and suitability of data when making a selection.

Key principles:

1. The replica must be healthy enough, have an appropriate connection/state, and not be disqualified as stale.
2. `replica-priority 0` makes a replica **ineligible** to be chosen as primary by Sentinel.
3. Among eligible candidates, priority is given based on configuration (lower positive priority values are preferred).
4. Replication offset and tie-breaker criteria compare the amount of data received if prior factors are equal.
5. If **no replica is eligible**, automatic failover may not complete.

Example in replica configuration:

```conf
replicaof 10.0.10.11 6379
replica-priority 100
```

A DR replica in a remote location that should not be promoted can be configured with `replica-priority 0` per operational policy, but **doing so reduces the number of failover candidates**. Do not set every replica's priority to 0 and still expect Sentinel to automatically switch primaries.

**Priority does not mean complete data:** a replica with good priority that has replication lag, is overdue, or is ineligible can still be disqualified. Observe `INFO replication` and check the risk of lost writes on the promoted replica.

## 9. Asynchronous Replication and Write-Loss Risk During Failover

Standard Redis replication is **asynchronous**. The primary may send a success reply to Java before the replica receives the write.

```text
T1 Java -> primary A: INCR event:count
T2 primary A increments counter and ACKs to Java
T3 primary A crashes before propagating change to B
T4 Sentinel promotes B
T5 B does not contain the INCR ACKed at T2
```

This is a form of **data loss window** that can occur even when Sentinel failover succeeds. **Low RTO does not prove RPO is 0.**

### Split-brain in a network partition

Suppose primary A is network-partitioned from the majority of Sentinels, while an old Java client remains connected and writes to A. The Sentinel majority may promote B and new clients write to B. For a brief window, both sides may accept writes from the clients' perspective if safeguards are missing.

When A reconnects, Sentinel typically reconfigures A to become a replica of B; writes that existed only on A may not be preserved as users expect.

### Reducing risk with replica controls

Redis provides configurations on the primary, for example:

```conf
min-replicas-to-write 1
min-replicas-max-lag 10
```

In certain network states, this configuration causes the primary to reject writes if not enough replicas have responded within the required lag condition. It **reduces the chance of an isolated primary continuing to accept writes**, but **does not make replication synchronous** and does not guarantee zero data loss.

The `WAIT` command can wait for replication acknowledgments from a number of replicas; since Redis 7.2 some deployments have `WAITAOF` to wait for AOF fsync acknowledgments per command semantics. You must check the actual reply, topology, and timeout; they do not replace a business data source with proper durability or guarantee no data loss across all failures.

### Application retries after failover

If Java sends `INCR`, receives a timeout, and automatically retries on the new primary, it **may increment twice or not at all** depending on the pre-failure write state. For billing, sending email, granting permissions, or deducting inventory, you need `operationId`, idempotency, state checks, or a transactional source of truth.

## 10. HA Architecture Depends on Failure Domains and Placement

A system with three Sentinels **does not automatically become HA** if they all sit on the same host, power source, storage volume, or availability zone that can fail together.

| Scenario | Poor placement | Recommended placement |
| --- | --- | --- |
| Loss of a physical machine | 3 Sentinels + all Redis on the same host | Sentinels and replicas across multiple independent hosts |
| Loss of an availability zone | 3 Sentinels + all Redis in the same zone | Distribute Sentinels/replicas across zones suitable for latency |
| Network partition | Two Sentinels cannot reach the rest of the group | Ensure the side allowed to fail over retains majority and healthy replicas |
| Primary storage loss | No off-host replica/backup | Replicas + tested backups on failure-domain-isolated storage |
| Loss of an entire region | Only intra-region HA | Cross-region DR design matching RPO/RTO is required |

With **3 Sentinels**, at least **2 Sentinels must be able to coordinate** to achieve a leader election majority. When placed across three zones, evaluate the case where one zone fails and a replica in the remaining zones can be promoted. Do not "solve" this by deploying hundreds of Sentinels: increasing voters also increases coordination and operational overhead.

**Choose placement based on the faults you want to tolerate**, not just process count. Java clients must be able to reach both Sentinel and the **Redis primary/replica addresses advertised by Sentinel**, even when nodes change.

## 11. sentinel.conf: Minimum Configuration to Understand the Mechanism

A separate Sentinel configuration file on each host typically looks like:

```conf
# Sentinel instance (e.g., on host S1)
port 26379
dir /var/lib/redis/sentinel

# Group name is "mymaster"; initial primary 10.0.10.11:6379
# ODOWN judgment quorum = 2 Sentinels
sentinel monitor mymaster 10.0.10.11 6379 2

# Use realistic values based on network/latency and testing
sentinel down-after-milliseconds mymaster 10000
sentinel failover-timeout mymaster 180000
sentinel parallel-syncs mymaster 1
```

**Understand each parameter:**

| Configuration | Purpose | Notes |
| --- | --- | --- |
| `port 26379` | Sentinel protocol port | Different from the standard Redis data port 6379 |
| `sentinel monitor mymaster IP PORT 2` | Monitors a primary group, quorum = 2 | The name `mymaster` must match what clients use |
| `down-after-milliseconds` | Time threshold for SDOWN | Too short risks false positives during network flaps |
| `failover-timeout` | Failover/retry timing coordination parameter | **Not** a maximum RTO guarantee |
| `parallel-syncs` | Number of replicas reconfigured to sync in parallel during failover | Trade-off between faster recovery and load on the new primary |
| `dir` | Sentinel working directory | Must be writable and securely managed |

In a real deployment, the file may contain additional sections **rewritten by Sentinel itself** (known replicas, known sentinels, epoch, leader/config state). **Sentinel must be able to write to its configuration file** to persist state and topology updates. Do not run it with a read-only file if failover and durable state are needed, and do not overwrite the runtime file with an old template on every restart.

The IP examples are internal illustrative addresses; do not put this configuration into production without adapting ACLs, TLS, firewalls, and the actual architecture.

### Starting Sentinel

Common options on a Sentinel-capable Redis distribution:

```bash
redis-sentinel /path/to/sentinel.conf
# Or server form:
redis-server /path/to/sentinel.conf --sentinel
```

In containers/systemd/Kubernetes, process management, volumes, and advertised network addresses will differ. **Do not** treat a Redis data-server process as if it were Sentinel; they have distinct roles and ports.

## 12. Configuring the Redis Primary and Replicas

Sentinel **does not create data copies out of thin air**. First there must be a primary and replicas capable of replication.

On replicas B and C, for example:

```conf
replicaof 10.0.10.11 6379
replica-read-only yes
replica-priority 100
```

Inspect the data nodes:

```redis
ROLE
INFO replication
```

- The primary must have `role:master` and see the corresponding replicas in `INFO replication`.
- Replicas must have `role:slave` per Redis's traditional field naming and appropriate link/master status; the `ROLE` command shows the role and replication metadata.
- Sentinel needs appropriate authentication credentials to read state and configure Redis nodes.
- Choose RDB/AOF suitable for business data; **HA does not replace backup/persistence**.

When Sentinel promotes a replica, roles change and other replicas are reconfigured to follow the new primary. Do not keep an external cron job running `REPLICAOF old-primary` every few minutes, because it can **override Sentinel's failover decision**.

## 13. Inspecting Sentinel with Redis CLI

Connect to **Sentinel port 26379** to view group status:

```bash
redis-cli -h 10.0.10.11 -p 26379 SENTINEL MASTERS
redis-cli -h 10.0.10.11 -p 26379 SENTINEL MASTER mymaster
redis-cli -h 10.0.10.11 -p 26379 SENTINEL REPLICAS mymaster
redis-cli -h 10.0.10.11 -p 26379 SENTINEL SENTINELS mymaster
redis-cli -h 10.0.10.11 -p 26379 SENTINEL GET-MASTER-ADDR-BY-NAME mymaster
redis-cli -h 10.0.10.11 -p 26379 SENTINEL CKQUORUM mymaster
redis-cli -h 10.0.10.11 -p 26379 INFO sentinel
```

| Command | Question answered |
| --- | --- |
| `SENTINEL MASTERS` | Which primary groups is this Sentinel monitoring? |
| `SENTINEL MASTER mymaster` | Known primary, status/flags, replica count, and group info? |
| `SENTINEL REPLICAS mymaster` | Which replicas are known to Sentinel, their status and addresses? |
| `SENTINEL SENTINELS mymaster` | Which peer Sentinels have been discovered for the group? |
| `SENTINEL GET-MASTER-ADDR-BY-NAME mymaster` | Current primary address according to this Sentinel? |
| `SENTINEL CKQUORUM mymaster` | Are quorum and election authorization conditions satisfied for failover? |
| `INFO sentinel` | Info about Sentinel mode, number of monitored primaries, and basic status. |

A successful `CKQUORUM` command is an **indication that current quorum/authorization is sufficient**, not proof that replicas are healthy, no data will be lost, the network from Java to the primary is clear, or a failover will certainly hit target RTO.

### Cross-checking both Sentinel and data nodes

```bash
# Primary or replica data node, NOT Sentinel port:
redis-cli -h 10.0.10.11 -p 6379 ROLE
redis-cli -h 10.0.10.12 -p 6379 INFO replication
redis-cli -h 10.0.10.13 -p 6379 INFO replication
```

**Do not rely on a single network-partitioned Sentinel** to conclude system-wide topology. Query the remaining Sentinels and cross-check data nodes, especially while election/failover is still in progress.

### When ACL/TLS is configured

The `redis-cli` lines above use a lab Redis example without auth. In secure environments, pass TLS, username/password, or credential store via organization-approved methods, avoiding passwords in shell history. Do not include real passwords in lesson documentation or logs.

## 14. Sentinel Does Not Automatically Redirect Every Java Client

After failover, the primary address may change from `10.0.10.11:6379` to `10.0.10.12:6379`. If the Java application hardcodes:

```text
redis://10.0.10.11:6379
```

it may keep connecting to the old node, time out, or try writing to a replica when A returns. Sentinel **does not sit in the middle** to automatically forward every `GET`/`SET`.

A **Sentinel-aware Redis client** is responsible for:

1. Knowing the group name `mymaster` and multiple Sentinel endpoints.
2. Discovering the current primary via Sentinel.
3. Connecting directly to the appropriate Redis primary.
4. Rediscovering the primary when nodes change roles or connections fail; avoiding stale fixed-IP configs.
5. Classifying writes with unknown outcomes before retrying.
6. Monitoring reconnects/topology changes and verifying post-failover performance.

**Do not configure only a single Sentinel endpoint** if you want the application to still discover the primary when that Sentinel dies. Provide multiple Sentinel endpoints across different failure domains.

## 15. Java Lettuce: Connecting Through Sentinel

Illustrative example for a Lettuce client supporting Redis Sentinel:

```java
import io.lettuce.core.RedisClient;
import io.lettuce.core.RedisURI;
import io.lettuce.core.api.StatefulRedisConnection;
import java.util.List;

public class SentinelConnectionExample {
    public static void main(String[] args) {
        RedisURI uri = RedisURI.Builder
                .sentinel("10.0.10.11", 26379, "mymaster")
                .withSentinel("10.0.10.12", 26379)
                .withSentinel("10.0.10.13", 26379)
                .build();

        RedisClient client = RedisClient.create(uri);
        try (StatefulRedisConnection<String, String> connection =
                     client.connect()) {
            var commands = connection.sync();
            System.out.println("Redis ping: " + commands.ping());

            // Only write a test key if this is an authorized Redis lab.
            commands.set("lab:sentinel:health", "ok");
            System.out.println(
                    "Read back: " + commands.get("lab:sentinel:health"));
        } finally {
            client.shutdown();
        }
    }
}
```

**Key points:**

- `sentinel(host, port, masterId)` declares the first Sentinel and the **primary group name** registered in `sentinel monitor`.
- `withSentinel` adds endpoints so the client can discover even if one Sentinel fails.
- Use `RedisClient` in Sentinel mode, **not** `RedisClusterClient` unless the real architecture is Redis Cluster.
- After discovering the primary, `connection.sync()` sends commands to the Redis data server; do not send `SET` to Sentinel.
- When the primary changes, reconnection/topology refresh behavior depends on the Lettuce version and configuration. **Do not conclude every in-flight command will execute exactly once.**
- The example omits auth/TLS because it is only for test environments; production requires complete security parameters for both Sentinel and data nodes.

Exact API builders, timeouts, read-from-replica, retries, and Sentinel authentication should be verified against your project's pinned Lettuce dependency. Do not assume method names or credential-passing mechanisms across all versions.

### Using pools and reconnecting properly

In a real Java service, manage the Redis client/connection according to the application lifecycle. Set connect timeout, command timeout, and **business deadlines**. Around failover:

- A connection error before writing does not prove Redis did not receive the write.
- A timeout after sending `INCR` or `XADD` creates an **unknown outcome**; unconditional retries can cause double counts or duplicate events.
- Critical state operations require `operationId`/dedup/idempotency wherever side effects occur.
- Use metrics/traces to record when the primary was lost, reconnects, `READONLY` rates, and real app latency.
- Connection pools may retain sockets connected to the old node; check how your library handles invalidation/refresh for its exact version.

### If the application needs to read from replicas

Replica reads can help scale reads, but results can be **stale** due to replication lag. During failover and role switches, replica connections must also be updated properly. For business operations requiring read-your-writes or exact quota checks, do not read from a lagging replica merely to reduce latency.

## 16. Sentinel Events and How Applications Receive Changes

Sentinel publishes operational events via Sentinel's own Pub/Sub mechanism. Important events include:

| Common event | Approximate meaning |
| --- | --- |
| `+sdown` | Sentinel sees an instance as subjectively down |
| `-sdown` | The sdown judgment is cleared |
| `+odown` | Primary is evaluated as objectively down |
| `+try-failover` | Attempting to coordinate a failover |
| `+elected-leader` | A Sentinel won the leader role in the election round |
| `+selected-slave` | Candidate replica selected |
| `+promoted-slave` | Replica confirmed as promoted |
| `+switch-master` | Monitored master updated to a new address |
| `+failover-end` | A failover phase finished per event |

On a test Sentinel, you can observe:

```bash
redis-cli -h 10.0.10.11 -p 26379 PSUBSCRIBE '*'
```

**Use only for debugging/lab.** Do not rely on Pub/Sub events to guarantee an application will always receive every change while offline: Pub/Sub has no persistence/replay. After reconnecting, the application must **re-query the current master address** rather than keeping only the last `+switch-master` event it saw.

Options like `sentinel notification-script` and `sentinel client-reconfig-script` can integrate operational tasks in some environments, but that is **code executed by Sentinel**, carrying its own security and timeout implications. You must control script permissions, idempotency, retry counts, and logs, and never put untrusted scripts into shared production.

## 17. Sentinel Security, ACLs, and TLS

An HA topology with multiple endpoints must be protected on both the **Redis data plane** and the **Sentinel control plane**.

### Sentinel authentication to Redis nodes

Sentinel needs the necessary permissions to read status, coordinate replicas, and fail over. Redis supports configurations such as:

```conf
# Placeholder example; do not store real passwords in documentation.
sentinel auth-user mymaster sentinel-user
sentinel auth-pass mymaster <secret-from-secure-store>
```

The ACL user name and specific permissions must match the commands Sentinel needs to run on Redis data nodes and the corresponding Redis ACL policy. Do not grant only `PING` if Sentinel also needs to configure replication/failover.

### Client authentication to Sentinel

Java clients need permission to query topology on Sentinel endpoints. There may be **two separate credential sets**: client → Sentinel and client → Redis data nodes. Do not assume the Redis primary password is also the Sentinel password.

### TLS and networking

- Configure appropriate TLS/certificates for app→Sentinel, Sentinel→Redis, and Redis node links per deployment.
- Firewalls should allow traffic between Sentinels, Redis data nodes, and required Java services; do not expose control-plane ports to the Internet.
- Restrict ACLs by command/key/channel groups by role; restrict `SENTINEL FAILOVER`, `SENTINEL RESET`, `CONFIG`, and administrative operations.
- Encrypt secrets in storage/backups and avoid exposing them in argv/logs/shell history.
- Check read/write permissions on `sentinel.conf` because the runtime file holds topology metadata and may contain sensitive settings.

**Sentinel is not a business authorization layer.** A client accessing the wrong tenant or key must still be blocked by application authz and corresponding ACL/key namespaces, regardless of how well failover works.

## 18. Containers, NAT, Kubernetes, and Advertised Addresses

Sentinels and Redis nodes share information about **each other's addresses**. In Docker/NAT environments, a node may advertise an internal IP that Java or a Sentinel on another network **cannot reach**.

Example:

```text
Sentinel A advertises: 172.18.0.5:6379
Java running outside Docker network: cannot route 172.18.0.5
Result: GET-MASTER-ADDR-BY-NAME returns address, client still times out
```

Items to verify:

1. The Redis node IP/hostname and port discovered by Sentinel are routable from all parties needing access.
2. The address/port Sentinel advertises to other Sentinels works with bridge/NAT.
3. Depending on version and deployment, use announce options like `sentinel announce-ip`/`sentinel announce-port` along with matching Redis node announce settings.
4. Headless services/DNS, host networking, service IPs, and stable endpoints in Kubernetes are not mistaken for a single fixed Redis primary IP.
5. The volume storing `sentinel.conf` is writable and persists across pod lifecycles/restarts if state retention is required.
6. Upon failover, the **new address** must also be reachable from Java, not only the initial primary.

Do not use three containers on one host as proof of surviving host or zone loss. That is only a convenient lab for observing elections and role switches.

## 19. RTO and RPO: Measuring Sentinel Failover with Evidence

### RTO — time until the application resumes serving

```text
T0 primary failure
T1 Sentinel detect SDOWN/ODOWN
T2 leader elected
T3 replica promoted
T4 Java refresh master + reconnect
T5 API/worker running stably
Business RTO = T5 - T0
```

Use timestamps from the fault controller, Sentinel logs, Redis data nodes, and Java telemetry. **Do not** treat `failover-timeout` as guaranteed RTO: it is a coordination parameter for failover cycles and does not include full client reconnect, retries, cache warm-up, and workflow recovery.

A hypothetical table:

| Milestone | Time since failure |
| --- | ---: |
| Primary stops serving | 0 seconds |
| Quorum confirms ODOWN | 12 seconds |
| Replica promotion completes | 19 seconds |
| Java discovers primary and reconnects | 24 seconds |
| API p95 + Stream worker stabilize | 38 seconds |

If target RTO is 30 seconds, this scenario **fails**, even though Redis had a new primary after 19 seconds.

### RPO — how much ACKed data survives?

Create an external ACK ledger in the lab recording `writeId`, timestamp, checksum, and client-acknowledged status, **stored independently from the Redis under test**. After failover, check all ACKed markers instead of just checking `DBSIZE` or the final write.

```text
ACKed before failure: write #1 ... write #1000
Promoted replica has:  #1 ... #997
Observed missing ACKed writes: 3
```

Distinguish ACKed writes, unknown-outcome writes, and business writes with TTL/eviction. When Stream data uses consumer groups, check entries, groups, and PELs after failover; external side effects still require dedup/reconciliation.

**One zero-loss failover does not mean RPO is always 0.** Test multiple times under lag, load, network partitions, restarts, and different dataset sizes in staging.

## 20. Observing Sentinel in Production

| Metric / source | What to know | How to interpret |
| --- | --- | --- |
| `SENTINEL CKQUORUM` | Are quorum and leader election conditions met? | Must check on multiple Sentinels; does not prove replicas are healthy |
| `SENTINEL MASTER/REPLICAS` | Flags, addresses, roles, and health per Sentinel | May temporarily differ across Sentinels during network partitions |
| `INFO sentinel` | Sentinel mode and count of monitored primaries | Not business readiness |
| `INFO replication` | Role, replica links, offsets, lag | Monitor write-loss/failover risk |
| Sentinel logs | SDOWN, ODOWN, leader vote, promote, switch | Track false positives/flapping |
| Java connection metrics | Reconnect count, exceptions, primary URI changes | Measure actual app impact |
| API/worker p95/p99 | Workflow recovery time | Business-ready condition |
| RDB/AOF/backup metrics | Data protection when multiple nodes fail | Sentinel does not replace persistence |
| Disk/network/CPU/memory | Overload, false timeouts, replica lag | Avoid mistaking congestion for crashes |

### Alerts worth having

- `CKQUORUM` fails or insufficient healthy Sentinels.
- Repeated primary SDOWN/ODOWN (*flapping*).
- No replica eligible for promotion, or replica lag exceeding threshold.
- Continuous Java reconnects after `+switch-master`.
- Spike in `READONLY`/connection timeouts or API p99 exceeding SLO.
- Failover taking longer than the approved threshold.
- Backup failures, AOF/RDB errors, or data disk nearly full.

**Tracking failover count alone is insufficient**: a failover that appears successful while losing ACKed writes or causing duplicate retries is still a severe incident for the application.

## 21. Failure Scenarios and Expected Outcomes

| Scenario | What Sentinel can do | What the application must do |
| --- | --- | --- |
| Primary crashes, replicas healthy, enough votes | Detect, elect leader, promote replica | Reconnect to new primary, check unknown writes |
| Loss of one Sentinel in a group of three | Remaining two Sentinels maintain majority | Continue; restore Sentinel, monitor quorum |
| Only one Sentinel left in a group of three | Insufficient majority for a new failover | Alert; do not expect automatic failover |
| Primary isolated from majority but still receiving old traffic | May promote new primary on majority side | Block/limit old writes, handle split-brain/idempotency |
| No eligible replica | Failover does not complete | Restore replica or follow manual runbook |
| High-lag replica | May be disqualified/unsuitable for promotion | Measure RPO, verify data on new primary |
| Java knows only one failed Sentinel | Cannot discover topology even if cluster is healthy | Configure multiple Sentinel endpoints |
| NAT advertises unroutable IP | Sentinel still reports addresses as it knows them | Fix announce/network and verify from Java |
| Sentinel config read-only | Cannot properly persist topology/epoch changes | Provide writable runtime volume, check logs |
| Redis server answers `PING` but Java errors | Sentinel failover may have completed | Investigate client pool, auth, DNS, TLS, and API readiness |
| Loss of an entire zone containing multiple components | May lack majority or replicas | Design off-zone failure domains/DR |

## 22. Which Problems Does Sentinel Not Solve?

**No sharding:** each Sentinel group manages only one primary and its replicas. If dataset size/keyspace exceeds one machine or write scaling across shards is needed, evaluate Redis Cluster or application-managed partitioning.

**No zero-data-loss guarantee:** asynchronous replication, split-brain, crashes, and lost responses can still cause lost or duplicate effects. RDB/AOF, backups, replication policies, and idempotency are complementary layers.

**Does not replace circuit breakers or retry policies:** Java still needs connection error detection, bounded retries, deadlines, and unknown-outcome handling. Infinite retries during failover can turn a brief outage into a retry storm.

**Does not provide durability across external systems:** `MULTI/EXEC`, Lua/Functions, and Sentinel do not create distributed transactions with PostgreSQL/Kafka/HTTP. Use outbox/saga or appropriate business protocols.

**Does not replace backups:** having three replicas on the same failing storage does not restore data deleted accidentally across all nodes.

## 23. Step-by-Step Deployment Procedure

An initial deployment checklist may look like:

1. **Define requirements:** RTO/RPO, reconstructible data, write volume, acceptable post-failover consistency.
2. **Design topology:** primary + at least one replica, three Sentinels in appropriate failure domains, network open in the right directions.
3. **Set up replication:** verify `ROLE` and `INFO replication` on all data nodes.
4. **Configure Sentinel:** group name, quorum, `down-after-milliseconds`, `failover-timeout`, `parallel-syncs`, writable config.
5. **Configure security:** ACL/TLS and separate credentials for Sentinel/app/data nodes as needed.
6. **Verify discovery:** from multiple Sentinels run `SENTINEL GET-MASTER-ADDR-BY-NAME`, `SENTINEL REPLICAS`, `CKQUORUM`.
7. **Connect Java:** use a Sentinel-aware client, configure multiple endpoints, verify read/write on lab keys.
8. **Test failover in staging:** follow an authorized runbook, record timelines, errors, and duplicates; never break production.
9. **Verify RPO:** reconcile external ACK ledger, TTL/Streams, and side effects.
10. **Verify RTO:** from fault T0 until Java API/workers stabilize within SLO.
11. **Deploy observability:** logs, metrics, alerts for quorum, replica lag, reconnects, backups, and business readiness.
12. **Conduct periodic drills:** primary loss, Sentinel loss, network partition, backup restore, and multi-failure-domain incidents.

### Manual failover operation

Redis provides an administrative command:

```redis
SENTINEL FAILOVER mymaster
```

This command requests a failover attempt **without waiting for the master to be evaluated as objectively down**, commonly used in authorized situations such as drills or controlled role switches. **Execute only on lab Redis or in production with an explicit runbook and approval**; do not run it just to "see if the command works" on a user-facing system.

Commands like `SENTINEL RESET`, `SENTINEL FLUSHCONFIG`, and editing runtime files can also affect topology/epochs; do not use them to "clear alerts" without understanding the state.

## 24. Exercises on Test Redis

### Exercise A — Draw topology and evaluate failure domains

Design a Redis group with one primary, two replicas, and three Sentinels. Place them on three independent machines. Draw connection paths from two Java instances to Sentinels and the primary.

Answer:

- If machine A hosting primary + Sentinel S1 is lost, do two Sentinels remain for majority and is a healthy replica available?
- Does losing network between site 1 and site 2 create two regions writing concurrently?
- Can you deploy three Sentinels on one machine and claim "survives machine loss"? Why or why not?

### Exercise B — Distinguish quorum and majority

A group has 5 Sentinels and `quorum = 2`. A network partition splits 2 Sentinels and 3 Sentinels.

1. The two Sentinels in the smaller partition both see the primary down; can they reach an ODOWN judgment?
2. Do these two Sentinels have enough votes to elect a leader?
3. Under what conditions can the group of three Sentinels proceed with failover?
4. If quorum is configured as 4, what happens when only three Sentinels agree?

**Guiding answer:** quorum is for determining ODOWN, while failover requires election authorization based on majority and quorum. Do not equate 2 with 3 votes.

### Exercise C — Observe state without causing an outage

Run on lab Redis:

```bash
redis-cli -h 10.0.10.11 -p 26379 SENTINEL MASTER mymaster
redis-cli -h 10.0.10.11 -p 26379 SENTINEL REPLICAS mymaster
redis-cli -h 10.0.10.11 -p 26379 SENTINEL CKQUORUM mymaster
```

In real practice, **replace the IP with an actual lab address**. Identify the primary, replica count, status flags, and quorum readiness. Compare outputs from S1/S2/S3: does the information match?

### Exercise D — Supervised failover drill

Only in authorized staging/lab:

1. Write marker keys and log ACKs in an independent system.
2. Verify Java Lettuce connects via Sentinel and calls `GET`/`SET` periodically.
3. Follow the runbook to affect the primary or run the appropriate administrative failover command.
4. Observe `+sdown`, `+odown`, `+switch-master` events as applicable.
5. Record T0, promotion time, Java reconnect, and API business-ready time.
6. Reconcile all ACKed writes against the new primary.
7. Bring the old node back and verify role and replication do not recreate an extra old primary.

Do not induce production incidents for this exercise.

### Exercise E — Data risk on retry

Suppose Java sends `INCR payment:attempts` to the primary and gets a timeout; Sentinel then promotes a replica that has not received the write.

- What states can occur for the counter?
- Why does retrying an `INCR` not guarantee an exactly-once result?
- Where are `operationId`/dedup and transactions needed in data sources?
- Why cannot `WAIT 1 1000` be treated as an absolute zero-data-loss guarantee?

### Exercise F — Diagnose failure to reconnect after failover

Redis promoted B, but Java still uses endpoint A. Identify the verification steps:

1. Does the client use Sentinel discovery or a hardcoded IP?
2. Does the group name `mymaster` match `sentinel monitor`?
3. Does Java have enough Sentinel endpoints and can it connect to them?
4. Is the address of B returned by Sentinel routable through Docker/NAT/firewall to Java?
5. Do client/pool have appropriate retry/backoff/topology refresh?
6. Do auth/ACL/TLS on B match app configuration?
7. Does the business-ready API meet p95/p99 targets after fixing?

## 25. Self-Assessment Questions

1. What are the four primary roles of Sentinel?
2. Does Sentinel store application data like a Redis primary?
3. How do Redis Sentinel and Redis Cluster differ in sharding and failover goals?
4. Why must replication exist before Sentinel can promote a replica?
5. At what consensus level do `SDOWN` and `ODOWN` differ?
6. With 5 Sentinels and quorum=2, why are two Sentinels insufficient to fail over on their own?
7. Is `down-after-milliseconds` an upper bound on maximum RTO?
8. What problem is electing a Sentinel leader meant to avoid?
9. How does `replica-priority 0` affect replica selection?
10. What information does replica offset convey when selecting a candidate?
11. Why can a primary ACK a write yet the write is lost after failover?
12. Describe a split-brain caused by a network partition.
13. Does `min-replicas-to-write` make replication synchronous?
14. Why must Java support Sentinel discovery instead of hardcoding the primary IP?
15. Whose address does `SENTINEL GET-MASTER-ADDR-BY-NAME` return?
16. Is Sentinel a proxy forwarding `GET`/`SET` data commands?
17. What must be checked if Sentinel advertises an unroutable Docker IP?
18. Why must Sentinel's config be writable?
19. Does `SENTINEL CKQUORUM` prove replicas contain every write?
20. Which metrics prove business RTO meets requirements?
21. How do you measure lost ACKed writes after failover?
22. Why are `operationId`/idempotency still important with Redis Sentinel?
23. For Redis Streams, what additional states should be checked after failover?
24. When is Redis Cluster needed instead of Sentinel?
25. Why do three Sentinels on the same VM fail to provide HA against VM failure?

## 26. Conclusion

**Redis Sentinel** provides four essential capabilities for primary–replica groups: **monitoring**, **notification**, **automatic failover**, and **configuration discovery**. Multiple Sentinels coordinate failure detection via `SDOWN`/`ODOWN`, reach **quorum** and **majority**, elect a leader, choose an eligible replica, switch roles, and publish the new primary address.

For an architecture to be truly highly available, it needs **independent failure domains**, trackable replicas, durable and writable Sentinel configs, proper network/ACL/TLS, and **Sentinel-aware Java clients**. In particular, Sentinel **does not guarantee zero data loss**, does not shard data, does not replace backups, does not provide cross-service transactions, and does not make non-idempotent retries safe.

Measure success with two sets of evidence: **RTO from incident to stable API/worker service**, and **RPO from an independent ACKed-write ledger reconciled after failover**. Only when both metrics, system load, security, and recovery runbooks meet business requirements does Sentinel truly contribute to Redis reliability in Java systems.

### References

- Redis Docs — [Redis Sentinel](https://redis.io/docs/latest/operate/oss_and_stack/management/sentinel/).
- Redis Docs — [Replication](https://redis.io/docs/latest/operate/oss_and_stack/management/replication/).
- Redis Docs — [High availability](https://redis.io/docs/latest/operate/oss_and_stack/management/sentinel/): quorum, leader election, failover, and network partition cases.
- Redis command reference — [SENTINEL](https://redis.io/docs/latest/commands/sentinel/), [ROLE](https://redis.io/docs/latest/commands/role/), [INFO](https://redis.io/docs/latest/commands/info/).
- Redis Docs — [Redis Cluster specification](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/).
- Redis Docs — [Persistence](https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/), [WAIT](https://redis.io/docs/latest/commands/wait/).
