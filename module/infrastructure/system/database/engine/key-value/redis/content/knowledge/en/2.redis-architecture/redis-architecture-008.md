# Comparing Standalone Mode, Sentinel, and Redis Cluster

## 1. Why Does Redis Have Multiple Deployment Models?

Redis is an in-memory key-value data store supporting String, Hash, Set, Sorted Set, Streams, TTL, persistence, and replication. Redis commonly serves caches, sessions, counters, queues, leaderboards, or data requiring low-latency access. As a Java application grows, the Redis deployment topology determines **where data resides, which node executes commands, how the application discovers Redis addresses, and what happens when a node goes down**.

Three models must be distinguished:

1. **Standalone:** A single Redis server owns the entire keyspace, suitable for simple deployments. Replication can be configured separately, but a single standalone instance has no automatic primary failover mechanism.
2. **Redis with Sentinel:** One primary holds the keyspace while replicas receive copies; multiple Sentinel processes monitor nodes and coordinate promoting a replica to primary if the old primary fails. The primary goal is **high availability** (HA) over *one* keyspace.
3. **Redis Cluster:** The keyspace is partitioned into logical units called **hash slots**, distributed across multiple masters. Cluster includes built-in replication and failover; its goal is **sharding** to scale capacity and throughput while improving availability when individual nodes fail.

**Four distinct capabilities not to conflate:** replication creates copies; failover promotes a replacement node; sharding distributes different keys across multiple masters; RDB/AOF persist data for recovery on restart. Adding more replicas does not increase how much distinct data the system can store. Enabling AOF does not automate failover. Nor does Sentinel split one keyspace into multiple shards.

### Learning Objectives

After this lesson, you will be able to sketch request flows across all three models; distinguish primary/replica/Sentinel/master/slot/quorum; explain `MOVED`/`ASK` and `CROSSSLOT`; configure topology-aware Java clients; identify consistency limits during failover; and run topology inspection commands in a lab environment.

## 2. Node Organization in the Three Models

### 2.1. Standalone: Single Processing Point

~~~mermaid
flowchart LR
    A["Java application"] --> M["Redis standalone<br/>Entire keyspace"]
    M --> D["String / Hash / Set / ZSet / Stream / TTL"]
~~~

Clients send `GET`, `SET`, `INCR`, `XADD`, etc., to one Redis address. Every key is managed on the same instance. When that instance is unavailable, no other node is automatically designated to take over in a basic standalone setup.

### 2.2. Sentinel: Replicas and Monitors

~~~mermaid
flowchart TB
    A["Application / Sentinel-aware client"] -. "Query current primary" .-> S["Sentinel group S1 / S2 / S3"]
    A --> M["Redis primary<br/>Entire keyspace"]
    M -- "Replication" --> R1["Redis replica 1"]
    M -- "Replication" --> R2["Redis replica 2"]
    S -. "Monitor and coordinate failover" .-> M
    S -. "Monitor" .-> R1
    S -. "Monitor" .-> R2
~~~

The application queries Sentinel to discover the primary, then sends **data commands** directly to the Redis primary. Sentinel is **not** a proxy forwarding `GET`/`SET` traffic. Data lives on the primary and is replicated to replicas. During failover, the primary role can move to another replica.

### 2.3. Cluster: Multiple Masters Owning Slot Ranges

~~~mermaid
flowchart TB
    A["Application / Cluster-aware client"] --> M1["Master A<br/>Subset of hash slots"]
    A --> M2["Master B<br/>Subset of hash slots"]
    A --> M3["Master C<br/>Subset of hash slots"]
    M1 -- "Replication" --> R1["Replica A"]
    M2 -- "Replication" --> R2["Replica B"]
    M3 -- "Replication" --> R3["Replica C"]
    M1 <-. "Cluster bus" .-> M2
    M2 <-. "Cluster bus" .-> M3
~~~

Masters A/B/C store **different keys** based on hash slots. Each replica replicates data from its corresponding master. Cluster-aware clients learn slot ownership and route commands accordingly. Cluster nodes exchange state and coordinate failover internally; Sentinel is not needed to manage a Redis Cluster.

## 3. Comparing Architecture and Capabilities

| Criterion | Standalone | Redis + Sentinel | Redis Cluster |
| --- | --- | --- | --- |
| Primary Goal | Simplicity, single instance | Automatic primary switchover on failure | Data sharding with built-in failover |
| Keyspace | Single instance holds everything | Single primary holds everything; replicas hold copies | 16,384 hash slots distributed across multiple masters |
| Data capacity scaling | Bounded by one instance's RAM | Still bounded by one primary | Can add masters and rebalance slots |
| Write throughput | Concentrated on one primary | Concentrated on one primary | Distributed across multiple masters |
| Replication | Optional configuration | Typically used to provide failover candidates | Per-shard/master replicas |
| Automatic failover | No in a single-server setup | Coordinated by Sentinel | Coordinated by Cluster nodes |
| Client connection | Single endpoint | Discovers primary via Sentinel | Locates slot-owning node and handles redirections |
| Transactions and multi-key commands | Within one instance | Within one primary | Usually must reside in the same hash slot |
| Logical databases | `SELECT` available if configured | Follows Redis primary | Cluster typically supports only database 0 |
| Operational overhead | Low | Medium | Higher, includes shard management and resharding |
| Losing one node | Application disrupted until restored | Can promote a replica to primary | Can promote a replica of the failed shard |
| Zero data loss on failover | Not guaranteed | Not guaranteed | Not guaranteed |

**Decision point:** Sentinel preserves availability while data still fits on one primary; Cluster helps when data volume or write load exceeds a single instance. If the workload relies heavily on atomic multi-key operations across keys that cannot be grouped into the same slot, evaluate Cluster constraints before choosing it.

## 4. Standalone: Simple but Tied to One Instance

Example of Redis running on a learning workstation:

~~~bash
redis-cli -h 127.0.0.1 -p 6379 PING
redis-cli -h 127.0.0.1 -p 6379 SET cart:42 active EX 300
redis-cli -h 127.0.0.1 -p 6379 GET cart:42
~~~

`SET` with `EX 300` assigns a 300-second TTL. All commands execute on one instance, including reads/writes, TTLs, `MULTI/EXEC` transactions, and compatible Lua scripts. RDB/AOF persistence can restore state on restart. If the machine fails, RDB/AOF files on that same disk may also become inaccessible; therefore maintain an independent backup strategy matching data criticality.

Standalone Redis **can still use a replica** without Sentinel:

~~~text
Application --> Primary P
                   |
                   +-----> Replica R
~~~

The replica receives copies from P, yet replication alone does not mean R will automatically be elected primary if P loses connectivity. Operators must manually promote R and update client endpoints, or add Sentinel to automate transition.

**Good fit:** local development, testing, reconstructible caches, small systems, or environments with recovery procedures that tolerate downtime. **Limitation:** memory and write capacity are bound to a single primary; higher availability requires additional infrastructure and client handling.

## 5. Redis Sentinel: HA Over a Single Keyspace

### 5.1. Role of Each Component

A typical Sentinel deployment has primary M, replicas R1/R2, and three Sentinels S1/S2/S3. Sentinel processes monitor the primary and replicas and exchange health assessments. Applications use a **Sentinel-aware client** to look up the primary by **master name**, such as `mymaster`. Clients still send read/write commands directly to the Redis instance, not through Sentinel.

In common setups, Redis listens on port **6379** and Sentinel on port **26379**. These are conventional defaults, not mandatory ports.

### 5.2. Illustrative Configuration

Each Sentinel process in the group might have a configuration similar to the following, assuming the initial primary is `10.0.0.10:6379`:

~~~conf
port 26379
sentinel monitor mymaster 10.0.0.10 6379 2
sentinel down-after-milliseconds mymaster 5000
sentinel failover-timeout mymaster 60000
sentinel parallel-syncs mymaster 1
~~~

| Parameter | Meaning |
| --- | --- |
| `sentinel monitor mymaster ... 2` | Monitors primary named `mymaster`; at least **2 Sentinels** must agree the node is down to reach objective down state |
| `down-after-milliseconds` | Threshold for detecting an unresponsive node (`SDOWN`), not a guaranteed failover time |
| `failover-timeout` | Governs failover timers and retry windows, not a fixed SLA |
| `parallel-syncs` | Caps how many replicas can resynchronize simultaneously during the applicable phase |

**Quorum in Sentinel counts Sentinel processes**, not Redis replicas. Distinguish two thresholds:

1. **Quorum to declare ODOWN:** enough Sentinels agree the primary is objectively down.
2. **Majority to authorize failover:** electing a leader Sentinel requires authorization from a majority of known Sentinels in addition to meeting quorum.

With three independent Sentinels and quorum 2, at least two reachable Sentinels are normally required to succeed in an election. A lone surviving Sentinel cut off from the other two cannot unilaterally promote a replica. Placing all three Sentinels on the same host or failure domain undermines the HA goal itself.

### 5.3. How Failover Proceeds

~~~mermaid
sequenceDiagram
    participant A as Application
    participant S as Sentinel group
    participant M as Old Primary M
    participant R as Replica R1
    A->>M: SET order:9 paid
    M-->>A: OK
    Note over M: M stops responding normally
    S->>M: Health check
    Note over S: SDOWN, ODOWN, leader election
    S->>R: Coordinate promotion of R1
    A->>S: Ask for primary of mymaster
    S-->>A: Address of R1
    A->>R: Subsequent GET / SET
~~~

Main phases:

1. **SDOWN (subjectively down):** individual Sentinels suspect the primary is down due to missing expected responses.
2. **ODOWN (objectively down):** Sentinels reach quorum agreeing the primary is objectively unreachable.
3. **Leader election:** a Sentinel authorized by a majority coordinates the failover.
4. **Replica selection:** based on promotion eligibility, priority, replication state, and data freshness.
5. **Promotion and replication switch:** one replica becomes primary; remaining replicas are reconfigured to follow the new primary. When the old primary recovers, it can be reconfigured as a replica.
6. **Client reconnection:** clients discover the new primary via Sentinel; in-flight commands during cutover may error or time out.

Because detection, consensus, election, and reconnection take time, **failover is not instantaneous and involves a brief service interruption**. Actual duration depends on load, networking, replica state, and configuration; never treat `down-after-milliseconds` as an RTO guarantee.

### 5.4. Sentinel Inspection Commands

~~~bash
# Send these commands to the Sentinel port, not the Redis data port.
redis-cli -h 10.0.0.21 -p 26379 SENTINEL get-master-addr-by-name mymaster
redis-cli -h 10.0.0.21 -p 26379 SENTINEL master mymaster
redis-cli -h 10.0.0.21 -p 26379 SENTINEL replicas mymaster
redis-cli -h 10.0.0.21 -p 26379 SENTINEL sentinels mymaster
~~~

The output of `get-master-addr-by-name` reflects the Redis primary address as observed by that Sentinel. After a failover, that address can change. Production applications should use a Sentinel-aware client capable of reconnecting rather than hardcoding the old primary address.

Sentinel also needs network connectivity and credentials to reach Redis nodes, and applications must be able to reach the Redis address Sentinel advertises. Configure ACLs/authentication, TLS, and address announcement according to your Redis version, network layout, and security policy. Sentinel rewrites its own configuration file as topology changes: ensure appropriate write permissions and manage its config lifecycle accordingly.

### 5.5. What Sentinel Solves—and What It Does Not

Sentinel solves **automatic primary discovery and failover** for a single keyspace, reducing manual intervention on primary outages. However, the primary still holds the entire keyset and handles writes; if data outgrows one server's RAM, adding replicas plus Sentinel does not shard the keyspace to solve it. Reading from replicas can offload some read traffic, provided the application tolerates potentially stale reads due to replication lag.

## 6. Redis Cluster: Sharding via 16,384 Hash Slots

### 6.1. Hash Slots Determine Key Placement

Redis Cluster partitions the keyspace into **16,384 slots** numbered `0` through `16383`. Conceptually:

~~~text
slot = CRC16(key or valid hash tag) mod 16384
~~~

For instance, three masters might own the following ranges:

| Master | Illustrative Slots | Stored Data |
| --- | --- | --- |
| A | 0–5460 | Keys hashing into this slot group |
| B | 5461–10922 | Keys hashing into this slot group |
| C | 10923–16383 | Keys hashing into this slot group |

A single master can own multiple non-contiguous slot ranges. **16,384 is a fixed logical slot count**, not a key count limit and not equal to the number of Redis processes. When adding masters, slots and their keys must be migrated accordingly—a process called resharding or rebalancing.

### 6.2. Hash Tags to Co-Locate Related Keys in One Slot

~~~text
user:{42}:profile
user:{42}:cart
user:{42}:session
~~~

These three keys share the hash tag **42**, so they map to the same hash slot and reside on the same shard. Keys `user:42:profile` and `user:42:cart` without braces have no guarantee of sharing a slot despite sharing a similar prefix.

Hash tags are useful when atomic operations are required across a small group of keys for the same user or order. Conversely, applying a tag like `{all}` to every key forces everything into a single slot, defeating load distribution. Tag design must balance multi-key operation needs against even distribution across shards.

### 6.3. How Clients Locate the Master Owning a Slot

A Cluster-aware client connects to one or more initial seed nodes to discover the topology and slot table. When issuing a command, the client computes the key's slot and routes it to the corresponding node. If the client hits the wrong node or a slot has moved, Redis can return a redirection:

~~~text
-MOVED 1234 10.0.0.32:7002
~~~

**MOVED** indicates the current permanent owner of slot `1234` is another node. The client should send the command to that address and refresh its topology table.

During live slot migration between nodes, Redis may return:

~~~text
-ASK 1234 10.0.0.33:7003
~~~

**ASK** is a temporary redirection for that specific request; the client sends `ASKING` to the target node right before the redirected command and must not treat the slot as permanently moved yet. Standard Redis Cluster client libraries handle these redirections and update topology automatically.

~~~mermaid
flowchart LR
    A["Client computes hash slot"] --> B["Send command to cached node"]
    B --> C{"Correct node?"}
    C -- "Yes" --> D["Execute and return result"]
    C -- "MOVED" --> E["Update slot map and resend"]
    C -- "ASK" --> F["Send ASKING and command to temporary target"]
    E --> D
    F --> D
~~~

### 6.4. Cluster Topology and Networking

Cluster nodes exchange membership, slot ownership, failure state, and failover coordination over the **cluster bus**. Besides the Redis client port (for example, **7000**), the bus port defaults to the client port plus **10000** (for example, **17000**) unless configured otherwise. Network rules must allow nodes to communicate over both data and bus ports.

In Docker, Kubernetes, NAT, or multi-network environments, pay careful attention to the addresses/ports nodes announce versus what clients can actually reach. Reaching one seed node does not prove the client can reach all nodes advertised in the cluster topology. Also account for ACLs, TLS, and network policies.

A Cluster with three masters and **no replicas** shards data, yet lacks standby failover capacity per shard if a master dies. A common baseline topology illustrating both sharding and HA is **three masters + three replicas**, spread across independent failure domains.

### 6.5. Failover and Slot Coverage

Redis Cluster detects failed nodes and promotes an eligible replica to master when conditions are met. Failover depends on state propagation and authorization from a **majority of voting masters**. During network partitions or when no suitable replica remains, service for some slots may become unavailable.

The **cluster-require-full-coverage** setting controls how the cluster responds when any slot lacks an available owner. Under full-coverage requirements, missing even a few slots can cause the entire cluster to reject operations; relaxing the setting allows surviving slots to keep serving, though it does not restore reads/writes for lost slots and must be evaluated carefully per version. Redis Cluster does not guarantee every key remains accessible after arbitrary node failures.

## 7. Multi-Key Commands, Transactions, and Scripts in Cluster

In Standalone and Sentinel, commands on one primary see a unified keyspace, so multi-key `MGET`/`MSET` works freely. In Cluster, **commands touching multiple keys must satisfy Redis Cluster's same-hash-slot rules**; otherwise a **CROSSSLOT** error typically occurs.

~~~bash
# redis-cli -c automatically follows standard cluster redirections.
redis-cli -c -h 127.0.0.1 -p 7000 MGET user:{42}:name user:{42}:cart

# Different hash tags can trigger CROSSSLOT.
redis-cli -c -h 127.0.0.1 -p 7000 MGET user:{42}:name user:{43}:name
~~~

To check which slot two keys map to:

~~~bash
redis-cli -c -p 7000 CLUSTER KEYSLOT user:{42}:name
redis-cli -c -p 7000 CLUSTER KEYSLOT user:{42}:cart
redis-cli -c -p 7000 CLUSTER KEYSLOT user:{43}:name
~~~

Keys sharing tag `42` always map to the same slot; keys with tag `43` usually map to a different slot, though distinct tags can mathematically collide in a finite hash space.

| Technique | Standalone / Sentinel | Redis Cluster |
| --- | --- | --- |
| Single-key GET/SET | Sent to the appropriate primary | Compute slot, route to slot-owning master |
| Multi-key MGET/MSET | Supported across any keys in the instance | Must obey same-slot rules; some libraries scatter/gather into multiple commands, without cross-shard atomicity |
| MULTI/EXEC | Transactions execute sequentially on one primary | Keys in the transaction must satisfy slot and client routing constraints |
| Lua scripts / Redis Functions | Execute atomically within the Redis instance | Cannot span shard boundaries; accessed keys must satisfy Cluster constraints |
| SCAN / KEYS | Traverses the instance's keyspace | Inspects only the queried node; scanning the whole cluster requires querying all relevant masters |
| XREAD across multiple Streams | Can read multiple Streams in one instance | Must satisfy slot constraints for the Stream keys in a single command |

**Key design example for Java apps:** if an order flow updates a shopping cart and checkout session for user `42` in one transaction, name them `cart:{42}` and `checkout:{42}`. Other users get their own tags to spread load. Using `cart:{all}` and `checkout:{all}` across the entire app funnels nearly all commands into one slot, creating a hot shard.

Note that **a single command** on one key remains atomic in Redis, but Redis Cluster provides no atomic distributed transactions across multiple masters. If a workflow must update data spanning different shards, either adjust key partitioning or implement application-level coordination.

## 8. Can Failover Lose Data?

**Yes.** Standard Redis replication is **asynchronous**. A primary can return `OK` to a client before replicas have received and applied the write. If the primary crashes at that moment, the promoted replica may be missing those latest writes.

~~~text
T0  Client -> Primary M: SET payment:9 completed
T1  Primary M -> Client: OK
T2  M fails before Replica R receives all updates
T3  R is promoted
T4  Client -> R: GET payment:9
    Result may lack the newly SET value
~~~

This applies to both Sentinel and Cluster. Quorum in both systems primarily governs **topology/failover decisions**, rather than making every write a synchronous majority commit. During a network partition, an isolated old primary may also briefly accept writes from partitioned clients before being demoted; this risk must be factored into consistency and retry designs.

| Measure | Primary Purpose | Limitation |
| --- | --- | --- |
| **RDB snapshot** | Restores data from a saved point-in-time image | Changes after the snapshot can be lost |
| **AOF** | Logs operations to rebuild data with configurable fsync policies | Does not guarantee every `OK` write is durable when fsync is asynchronous |
| **Replication** | Provides copies and failover candidates | Replicas can lag behind the primary |
| **WAIT** | Waits for a requested number of replicas to acknowledge up to a replication offset | Does not turn Redis into a strongly consistent system or guarantee fsync durability on replicas |
| **min-replicas-to-write / min-replicas-max-lag** | Refuses writes when too few healthy replicas meet lag bounds | A window for losing writes during crashes still remains |
| **Backups and restore drills** | Recovers from data loss, accidental deletes, or disasters | Does not automatically shift traffic to another node |

Reading from replicas can return stale data due to replication lag. If a workflow requires **read-your-writes**, read from the primary and use suitable confirmation mechanisms. For financial transactions, orders, or critical state that must never be lost, designate an authoritative system of record, define RPO/RTO, validate state, and design idempotency; never assume Redis Cluster alone guarantees strong consistency.

### Comparing RPO and RTO

- **RPO (Recovery Point Objective):** how much recently written data can be lost during an incident? Depends on replication, persistence, and application strategy.
- **RTO (Recovery Time Objective):** how long at most can the service take to restore functionality? Depends on failure detection, election, client reconnection time, network latency, and deployment setup.

Standalone recovery via restart or manual restore has an operationally dependent RTO; Sentinel and Cluster automate failover to shorten outages, yet **neither guarantees RPO = 0 or RTO = 0**.

## 9. Java Clients: Configuring the Right Topology

For a Java application to route commands properly and recover after outages, choose a driver mode matching your Redis deployment. The examples below use **Lettuce** to illustrate basic connectivity; configure compatible dependencies, TLS, credentials, timeouts, retries, and real addresses in production.

### 9.1. Connecting to Standalone

~~~java
import io.lettuce.core.RedisClient;
import io.lettuce.core.api.StatefulRedisConnection;

RedisClient client = RedisClient.create("redis://127.0.0.1:6379");
try (StatefulRedisConnection<String, String> connection = client.connect()) {
    connection.sync().set("app:ready", "yes");
    System.out.println(connection.sync().get("app:ready"));
} finally {
    client.shutdown();
}
~~~

The client talks to a single known endpoint. If the primary goes down, the application must wait until that endpoint recovers or is reconfigured per plan.

### 9.2. Connecting via Sentinel

~~~java
import io.lettuce.core.RedisClient;
import io.lettuce.core.RedisURI;
import io.lettuce.core.api.StatefulRedisConnection;

RedisURI uri = RedisURI.Builder
        .sentinel("sentinel-a.example", 26379, "mymaster")
        .withSentinel("sentinel-b.example", 26379)
        .withSentinel("sentinel-c.example", 26379)
        .build();

RedisClient client = RedisClient.create(uri);
try (StatefulRedisConnection<String, String> connection = client.connect()) {
    connection.sync().set("order:9", "new");
} finally {
    client.shutdown();
}
~~~

`mymaster` is the monitored group name in Sentinel, not a hostname. Multiple Sentinel endpoints provide redundant discovery points—**not three endpoints accepting parallel writes**. After failover, the driver handles discovering and reconnecting to the new primary.

### 9.3. Connecting to Redis Cluster

~~~java
import io.lettuce.core.cluster.RedisClusterClient;
import io.lettuce.core.cluster.api.StatefulRedisClusterConnection;

RedisClusterClient client =
        RedisClusterClient.create("redis://cluster-seed.example:7000");
try (StatefulRedisClusterConnection<String, String> connection = client.connect()) {
    connection.sync().set("cart:{42}", "active");
    System.out.println(connection.sync().get("cart:{42}"));
} finally {
    client.shutdown();
}
~~~

In production, configure multiple seed nodes and appropriate topology-refresh options so the driver discovers updated nodes and slots after changes. Seed nodes are not proxies forwarding all traffic; the Java host must be able to reach the node addresses advertised by the cluster. Always use a truly Cluster-aware client that handles `MOVED`/`ASK` and slot errors.

### 9.4. Retrying After Timeouts or Failover

Suppose an application calls `INCR order:counter`, Redis successfully increments it, and the connection drops before the reply reaches Java. If the client unconditionally retries `INCR`, the counter can increment **twice**. A timeout alone does not tell you whether the command executed on the server.

Therefore, classify connection/topology errors separately from data errors; configure bounded timeouts and retries; design critical business operations to handle retries safely; and monitor reconnects, `MOVED`/`ASK`, timeouts, `CROSSSLOT` errors, and p95/p99 latency. Setting a fixed value with `SET` can be idempotent on retry; for `INCR` or payments, build explicit verification and deduplication strategies.

## 10. Hands-On Lab Exercises

The commands below use example addresses. Run failure simulations or cluster setup tests only in controlled test environments you administer; cluster creation assumes Redis instances are freshly prepared and not yet part of another cluster.

### Exercise A — Inspecting Standalone State

~~~bash
redis-cli -h 127.0.0.1 -p 6379 PING
redis-cli -h 127.0.0.1 -p 6379 INFO replication
redis-cli -h 127.0.0.1 -p 6379 INFO persistence
~~~

Observe master/replica role, connected replica count, and RDB/AOF status. Seeing replicas in `INFO replication` does not by itself prove Sentinel exists: replication can be configured standalone.

### Exercise B — Observing Sentinel Primary Discovery

Suppose a primary, one or more replicas, and three independent Sentinels are deployed. Against one Sentinel:

~~~bash
redis-cli -h sentinel-a.example -p 26379 SENTINEL get-master-addr-by-name mymaster
redis-cli -h sentinel-a.example -p 26379 SENTINEL master mymaster
redis-cli -h sentinel-a.example -p 26379 SENTINEL replicas mymaster
~~~

Record the primary address, simulate stopping the primary in a controlled lab, and compare the returned address after failover. Observe how long the Java application takes to discover and reconnect, which commands error or time out, and whether the last writes survived.

### Exercise C — Inspecting Cluster and Hash Slots

Suppose six Redis instances are running with `cluster-enabled yes` on client ports `7000` through `7005`, cluster bus ports open between nodes, and each instance configured with its own address/port, persistence path, and cluster-config file. Create a lab cluster of three masters + three replicas via:

~~~bash
redis-cli --cluster create 127.0.0.1:7000 127.0.0.1:7001 127.0.0.1:7002 127.0.0.1:7003 127.0.0.1:7004 127.0.0.1:7005 --cluster-replicas 1
~~~

Inspect topology and check slots:

~~~bash
redis-cli -c -p 7000 CLUSTER INFO
redis-cli -c -p 7000 CLUSTER NODES
redis-cli -c -p 7000 CLUSTER SLOTS
redis-cli -c -p 7000 CLUSTER KEYSLOT cart:{42}
redis-cli -c -p 7000 CLUSTER KEYSLOT checkout:{42}
~~~

The last two `CLUSTER KEYSLOT` commands must yield the same number. Pass `-c` so `redis-cli` follows `MOVED`/`ASK` redirections:

~~~bash
redis-cli -c -p 7000 SET cart:{42} active
redis-cli -c -p 7000 SET checkout:{42} pending
redis-cli -c -p 7000 MGET cart:{42} checkout:{42}
~~~

Try a multi-key command with different tags and compare their slot numbers to observe `CROSSSLOT`. **Never** put the same tag on every key in a real system just to avoid errors; that forces all load onto one shard.

## 11. Choosing a Model for Your Requirements

| Situation | Model to Consider | Reasoning |
| --- | --- | --- |
| Learning Redis, dev/test, rebuildable cache | **Standalone** | Simple setup, few nodes, easy to observe TTLs and commands |
| Data fits one primary, needs automatic failover on primary outage | **Sentinel + replicas** | HA without redesigning the keyspace for sharding |
| Data size or write throughput exceeds one machine | **Cluster** | Distributes hash slots across multiple masters |
| Heavy use of multi-key transactions hard to group into one slot | **Standalone/Sentinel** or redesign data boundaries | Avoids `CROSSSLOT` limits and distributed transaction needs |
| Need both HA and sharding | **Cluster with replicas** | Shards have failover candidates; ensure proper topology and quorum |
| Financial data demanding durable confirmation with zero lost writes | **Add an authoritative store and consistency controls** | None of the three Redis modes independently guarantee those properties |

### Example Application Evolution Path

**Stage 1 — API response caching:** a Java application caches responses with a 120-second TTL and falls back to the source database on failure. Standalone can be sufficient and cost-effective.

**Stage 2 — Higher availability needs:** the dataset still fits on one Redis primary, but downtime when a machine dies is unacceptable. Add replicas and Sentinel; use a Sentinel-aware client, configure timeouts, and test failover.

**Stage 3 — Outgrowing capacity or write throughput:** design keys by user/order with sensible hash tags, move to Cluster, switch to a Cluster-aware client, and verify transactions, scripts, multi-key operations, topology refresh, rebalancing, and failover.

Not every system needs to pass through all three stages. Scale and business requirements dictate the right architecture.

## 12. Production Readiness Checklist

1. **RPO/RTO:** What data-loss window and downtime are truly acceptable? Verify through drills.
2. **Failure domains:** Are primary/replicas/Sentinels or Cluster masters/replicas placed across genuinely independent hosts/availability zones?
3. **Networking and announced addresses:** Can clients reach the primary returned by Sentinel and all nodes advertised by Cluster? Can Cluster nodes reach each other over the cluster bus?
4. **Java driver:** Does it support topology discovery, `MOVED`/`ASK`, reconnects, timeouts, idempotency, and `CROSSSLOT` error handling?
5. **Key design:** Do keys sharing transactions, Lua scripts, or multi-key commands map to compatible slots? Do hash tags create hot shards?
6. **Persistence/backups:** Are RDB/AOF policies, backups, and restore procedures verified?
7. **Observability:** Are you tracking replication lag, Sentinel/Cluster status, slot coverage, CPU/RAM, network, persistence, and p95/p99 latency?
8. **Failure testing:** Have you rehearsed primary disconnects, replica failures, network partitions, node recovery, and resharding?

### Misconception Correction Table

| Misconception | Accurate Understanding |
| --- | --- |
| "Three Redis servers make a Cluster." | Cluster requires cluster-mode config, hash slots, inter-node bus communication, and a Cluster-aware client. |
| "Sentinel distributes keys across multiple servers." | Sentinel coordinates failover; replicas copy the same keyspace. |
| "Redis Cluster needs Sentinel to fail over." | Redis Cluster has its own built-in failover mechanism. |
| "Quorum 2 means you only need two Redis replicas." | Sentinel quorum counts Sentinels agreeing on failure; failover also requires majority Sentinel authorization. |
| "Replication guarantees every OK write is on replicas." | Replication is typically asynchronous and recent writes can be lost on failover. |
| "Cluster allows transactions across any masters." | Hash slot boundaries constrain atomic multi-key operations. |
| "Passing a seed node is all Java needs." | A Cluster-aware client is needed for slot routing, redirections, and topology refresh. |
| "Putting every key under `{all}` optimizes Cluster." | Every key lands in one slot, turning one shard into a CPU/RAM bottleneck. |

When choosing a Redis architecture, ask three questions: **Which node executes commands? Are keys co-located or split across multiple masters? If a node fails, what detects it and picks a replacement?** Standalone uses one server for one keyspace; Sentinel adds monitoring and failover for that keyspace; Cluster shards the keyspace by hash slots and performs per-shard failover. These differences shape how Java applications organize keys, connections, retries, and latency monitoring as systems scale.
