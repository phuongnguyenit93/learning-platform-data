# Role of Redis Sentinel in Failure Detection and Failover

## 1. What Problem Does Redis Sentinel Solve in a Cache System?

In the **DATA_CACHING** module, under the **Distributed Redis** chapter, the goal is not merely using a cache to reduce latency and origin load, but also controlling correctness, freshness, capacity, and operability. When a Redis cache is shared by multiple **Spring Boot**, **Spring Cache**, and **Caffeine L1** applications, an outage on the Redis primary (master) can cause thousands of requests to simultaneously miss, time out, or flood down to the database.

Suppose a catalog service has **8 application replicas** and a single Redis primary. Every application connects to a fixed primary address. If this machine loses power or the Redis process stops, the centralized cache copy stops serving. Even if a Redis replica holds the data, applications will not automatically know which replica should assume write authority or where to redirect connections.

**Redis Sentinel** is designed to support **monitoring Redis primary/replicas, detecting failures, coordinating primary promotion (automatic failover), and helping clients discover the current primary address** in a non-sharded Redis replication topology.

Sentinel is **not**:

- A replacement copy for the database or authoritative source.
- A proxy through which all GET/SET commands must pass.
- Redis Cluster automatically sharding cache keys into 16,384 hash slots to scale write capacity.
- A mechanism guaranteeing synchronous replication, zero write loss, or distributed transactions.
- A tool that automatically invalidates Caffeine inside each JVM when origin data changes.

A sound architecture must identify **which components Sentinel protects, to what degree it provides guarantees, and what the application still has to handle itself**.

## 2. Minimal Architecture: One Primary, Replicas, and Multiple Sentinels

~~~mermaid
flowchart TD
    A["Spring Boot A / Redis client"] --> S1["Sentinel S1 :26379"]
    B["Spring Boot B / Redis client"] --> S2["Sentinel S2 :26379"]
    C["Spring Boot C / Redis client"] --> S3["Sentinel S3 :26379"]
    S1 <--> S2
    S2 <--> S3
    S3 <--> S1
    S1 -. "Monitor, exchange state" .-> M[("Redis primary :6379")]
    S2 -. "Monitor, exchange state" .-> R1[("Redis replica R1")]
    S3 -. "Monitor, exchange state" .-> R2[("Redis replica R2")]
    M -->|"Asynchronous replication"| R1
    M -->|"Asynchronous replication"| R2
    A -->|"GET/SET to discovered address"| M
    B -->|"GET/SET to discovered address"| M
    C -->|"GET/SET to discovered address"| M
~~~

Roles of the components:

| Component | Primary Function | What It Does Not Automatically Guarantee |
| --- | --- | --- |
| **Redis primary** | Accepts appropriate write/read commands and emits replication stream | Every ACKed write is already on every replica |
| **Redis replica** | Replicates data from primary, acts as promotion candidate | Data is always caught up with primary or eligible for election |
| **Sentinel instance** | Pings/monitors, shares assessments, participates in quorum and leader election | Stores cache data itself or handles GET/SET commands in place of Redis |
| **Sentinel-aware Redis client** | Queries Sentinel for primary, connects/reconnects when topology changes | Zero timeouts, retries, request failures, or stale data |
| **Source database/service** | Business source of truth when cache is unavailable | Automatically absorbs full cache misses during an outage |

A familiar setup is **three Sentinels across separate failure domains** monitoring **one primary and at least one replica**. The exact node count depends on fault-tolerance goals; one primary with one replica can also fail over if Sentinels have enough authority to decide, though no standby copy remains after the first switch.

**The number of Sentinels does not equal the number of Redis data nodes.** Three Sentinels can monitor a Redis group consisting of a primary and two replicas; they can also monitor multiple distinct Redis groups if configured accordingly.

## 3. Sentinel Is Not Redis Cluster

These two models both support forms of failover, but solve different problems:

| Criterion | Redis + Sentinel | Redis Cluster |
| --- | --- | --- |
| Core objective | High availability for **one dataset group** (primary/replicas) | Key sharding and HA across multiple masters |
| Data | Replicas hold copies of the primary's dataset | Keys distributed across hash slots among multiple masters |
| Who monitors/elects on node loss? | Sentinels | Redis Cluster nodes per cluster protocol |
| Client must understand | Sentinel service name, Sentinel addresses, primary discovery | Slot routing, MOVED/ASK, cluster topology |
| Scale total write capacity via multiple primaries | Not merely by adding Sentinels | Possible by partitioning keys across multiple masters |
| A very hot key | Still resides on one primary for writes | Still belongs to one slot/master; cluster does not split one key |
| Multi-key atomicity | Follows single Redis server semantics | Subject to same-hash-slot constraint |
| Caffeine across JVMs | Remains separate local caches | Remains separate local caches |

**Do not enable Sentinel and assume Redis is now sharded.** Conversely, when using Redis Cluster, do not attach a Sentinel system to "orchestrate all Cluster masters" as if it were required; Cluster has its own failover/topology mechanisms. Multi-key commands in Cluster can hit **`CROSSSLOT`** when keys map to different hash slots; Sentinel imposes no such slot boundary because its replication group does not shard keys by Redis Cluster slots.

If the bottleneck is **one primary node unable to handle QPS/bytes**, Sentinel only replaces the node on failure—it does not turn a Redis replication group into multiple write partitions. If the goal is throughput/scaling by key, evaluate Cluster, application-level sharding, or appropriate multi-tier caching.

## 4. Four Core Responsibilities of Sentinel

Redis Sentinel is commonly described through four functions:

1. **Monitoring:** continuously checks primary, replicas, and other Sentinels; exchanges topology state.
2. **Notification:** emits events/status helping operators and observability systems detect node failures and role transitions.
3. **Automatic failover:** when conditions are met, Sentinel coordinates promoting a replica to primary and reconfiguring remaining replicas.
4. **Configuration provider:** supplies clients with the current primary address by **group name** via Sentinel discovery commands.

Point 4 is critical. Sentinel is not a load balancer proxying every Redis query. Clients must **support Sentinel** to learn the current primary, connect directly to the Redis data node, and update connections upon failover.

~~~mermaid
sequenceDiagram
    participant App as Sentinel-aware client
    participant S as Redis Sentinel
    participant M as Current Redis primary
    App->>S: SENTINEL get-master-addr-by-name catalog-cache
    S-->>App: Host and port of primary
    App->>M: GET/SET directly to Redis
    M-->>App: Value / response
    Note over App,S: When topology changes, client must rediscover and reconnect
~~~

Having Sentinel "provide the address" does not cause an existing socket connected to the old primary to forward commands to the new primary. **Reconnect behavior, timeout settings, and retries are the responsibility of the client/driver and application configuration.**

## 5. Failure Detection: SDOWN Is a Local Assessment

Each Sentinel monitors Redis data nodes via connections and ping/health checks. If one Sentinel does not receive a valid response from the primary within the configured **`down-after-milliseconds`**, it may mark the primary as **SDOWN — Subjectively Down**.

Example:

~~~text
Sentinel S1 in AZ-A:
    No valid response from primary long enough
    -> marks SDOWN

Sentinel S2 in AZ-B:
    Still communicates with primary
    -> does not mark SDOWN

Sentinel S3 in AZ-C:
    Not enough elapsed time or condition unmet
    -> does not mark SDOWN
~~~

**SDOWN is each individual Sentinel's assessment** based on its own network/timing view, not a conclusion that the Redis primary is definitely dead across all network paths. A network partition, process pause, overload, or link issue solely between one Sentinel and the primary can trigger SDOWN even while some applications are still reading/writing the primary.

Do not read an `+sdown` event and declare failover is guaranteed to happen or has happened. Sentinel still must pass **ODOWN**, leader election, replica selection, and reconfiguration.

### Down-After Is Sensitivity, Not a Fixed Recovery Time

Setting `down-after-milliseconds = 10,000` does not mean failover always finishes in 10 seconds. It is a parameter for local failure detection; actual recovery time also includes:

- Observation cycles and network latency.
- Sentinel consensus on the primary's state.
- Leader election for a configuration/epoch.
- Verifying a replica is eligible for promotion.
- Promoting the replica, reconfiguring peers, and client reconnection.
- Restarting or retrying interrupted commands.

Lowering down-after can detect some failures faster, but also **increases false positives during network jitter or pauses**. Test in the actual deployment environment rather than taking an example value as an SLA.

## 6. ODOWN: Enough Quorum Sentinels Agree the Primary Is Down

When a Sentinel observes the primary as SDOWN, it queries/collects assessments from other Sentinels monitoring the same primary. If enough Sentinels agree per the **quorum** value of the monitored group, the primary state may transition to **ODOWN — Objectively Down**.

Example configuration with three Sentinels, quorum = 2:

~~~text
Sentinel S1: primary SDOWN
Sentinel S2: primary SDOWN
Sentinel S3: primary still reachable

S1 + S2 reach quorum 2
    -> primary can be marked ODOWN per protocol conditions
    -> proceeds to authorization/leader election for failover
~~~

**Quorum does not mean the number of surviving replicas.** Quorum is the threshold of Sentinels agreeing on the primary's failure. A healthy Redis replica **is not** a Sentinel vote in determining ODOWN.

Separate clearly:

| Mechanism | Question It Answers |
| --- | --- |
| **SDOWN** | Does this Sentinel see the primary unresponsive long enough? |
| **Quorum / ODOWN** | Do enough Sentinels agree the primary is down? |
| **Leader election / authorization** | Is a Sentinel authorized by a majority to coordinate a failover in this epoch? |
| **Replica selection** | Is there an eligible/sufficiently fresh replica to promote? |
| **Client discovery** | After the switch, which primary will applications send commands to? |

Sentinel uses quorum to decide ODOWN; **executing failover additionally requires electing a leader authorized by a majority of known Sentinels**, not just a single Sentinel acting unilaterally.

## 7. Quorum and Majority Are Not Two Names for One Number

An example helps avoid misconfiguration:

| Sentinels Monitoring Group | Configured Quorum | Minimum for ODOWN | Majority Required to Authorize Failover |
| --- | ---: | ---: | ---: |
| 3 | 2 | 2 | 2 votes |
| 5 | 2 | 2 | 3 votes |
| 5 | 4 | 4 | 3 votes, while also needing quorum 4 for ODOWN |

With **5 Sentinels and quorum = 2**, two Sentinels can agree the primary failed, **but with only two Sentinels alive they cannot elect a leader with a majority of 3** to execute failover.

With **5 Sentinels and quorum = 4**, even though election only needs a majority of 3, **failing to reach quorum 4** leaves ODOWN unsatisfied and failover does not proceed under normal protocol.

Thus, real automatic failover capability is governed by **both quorum to declare failure and majority to grant authority**. Choose Sentinel count/quorum based on actual failure domains and node-loss tolerance, not just because "having three Sentinel processes means HA."

### Two Sentinels Are Usually Not Ideal Against Split-Brain

With only two Sentinels, losing one Sentinel can prevent the cluster from achieving majority/failover conditions. Some teams try lowering quorum to 1 thinking they will get HA in every failure, yet **quorum 1 does not eliminate the majority requirement**.

A commonly chosen layout is **3 or 5 Sentinels**, distributed across independent hosts/AZs, sharing consistent monitoring config for the same group name. Sentinels must be able to communicate with one another; placing three Sentinels on a single machine still leaves a **physical single point of failure**.

## 8. Leader Election: Preventing Multiple Sentinels from Promoting Simultaneously

Once the primary is confirmed ODOWN and conditions hold, a Sentinel can initiate failover. Sentinels participate in **leader election for a configuration epoch**; one leader approved by a majority takes responsibility for coordinating the switchover for that epoch.

~~~mermaid
flowchart TD
    P["Primary suspected down"] --> S["Sentinels mark SDOWN"]
    S --> Q{"Reached quorum for ODOWN?"}
    Q -->|"No"| M["Continue monitoring, no failover yet"]
    Q -->|"Yes"| E{"Leader authorized by majority?"}
    E -->|"No"| W["No failover yet; may retry per protocol"]
    E -->|"Yes"| R["Leader evaluates candidate replicas"]
    R --> N["Promote eligible replica"]
    N --> C["Update topology and reconfigure"]
    C --> D["Clients discover new primary / reconnect"]
~~~

The leader election process aims to prevent multiple Sentinels from independently promoting **two different replicas** in the same epoch under normal protocol operation.

However, election **does not create a distributed transaction across Redis data nodes**. If the old primary is partitioned from the majority while still serving some clients, a window can exist where old clients write to the old primary while the rest of the cluster has already chosen a new primary. This is a **split-brain risk from the client perspective**, requiring application policies to prevent data loss/regression.

Do not take Sentinel's epoch and assume it is a monotonically increasing version of each cached business value.

## 9. Which Replica Does Sentinel Choose to Promote?

When the leader needs to pick a new primary, not every reachable replica is a good candidate. Redis/Sentinel evaluates signals such as:

- **Connection state to the old primary** and lag/reliability thresholds.
- **Replica priority** (historically often called slave-priority): priority 0 excludes a replica from promotion candidacy.
- **Replication offset**: prefers replicas whose data is closer to the primary's state among candidates of the same priority class, per Sentinel's algorithm.
- Tie-breaking criteria when candidates share similar priority/offset.

~~~text
Primary P receives writes:
    P: offset 13,000

Replica R1:
    priority 100
    offset 12,990

Replica R2:
    priority 100
    offset 12,940

Replica R3:
    priority 0
    offset 12,999   # excluded from promotion by config
~~~

In a scenario like the above, R1 may be a better candidate than R2 all else being equal; R3 is not chosen if priority 0 applies. **This is a conceptual example**, not a simulation of the full selection algorithm or a promise that R1 always wins.

**Even the freshest replica may lack some writes recently ACKed on the old primary**, because Redis replication in this model is usually asynchronous. Sentinel aims to find the best reachable candidate, not prove **zero data loss**.

## 10. How Does Failover Proceed After Selecting a Replica?

Suppose P is the old primary, R1/R2 are replicas, and S1 is the Sentinel leader:

~~~mermaid
sequenceDiagram
    autonumber
    participant S as Sentinel leader
    participant P as Old primary P
    participant R1 as Replica R1
    participant R2 as Replica R2
    participant App as Redis client
    Note over S: ODOWN + leader authorization achieved
    S->>R1: Instruct to become primary
    R1-->>S: Primary role confirmed
    S->>R2: Switch to replicate from R1
    S-->>App: Topology/master service changed
    App->>R1: Reconnect, GET/SET
    R1-->>App: Response
    Note over P: If P returns, reconfigured as replica of new primary
~~~

Exact sequencing and timing of completion/events can differ from the diagram. Essential points:

1. One replica is instructed to **stop replicating and become primary**.
2. Remaining replicas are **reconfigured** to follow the new primary.
3. Sentinels update and exchange topology/epoch.
4. Sentinel-aware clients must discover the primary and **reconnect**.
5. When the old primary returns and is properly managed by Sentinel, it is normally converted into a **replica of the new primary**.

**Warning:** step (5) can overwrite data that the old primary accepted but never replicated. If those writes are irreplaceable business data, Redis Sentinel + async replication is **not** a strong commit manager replacing a database.

### Two Different Operational States

- **Promotion complete** is the Redis-side state where a new primary exists.
- **Application recovered** is when clients learn topology, sockets/pools connect to the right node, timeouts/retries settle, and traffic returns to normal.

Do not equate promotion time with API recovery time.

## 11. Redis Sentinel Is a Configuration Provider, Not a Proxy

A client receives configuration:

~~~text
Sentinel service name: catalog-cache
Sentinel nodes:
    10.0.1.11:26379
    10.0.2.12:26379
    10.0.3.13:26379
Redis data nodes:
    primary/replicas via Sentinel discovery
~~~

At startup, the driver connects to an available Sentinel, queries the **master address** for group `catalog-cache`, and opens connections **directly to the Redis data node**. On failover, the driver must receive or refresh the new address, renew connection pools, and retry per policy.

**Common mistake:** configuring Spring Boot to point directly at `redis-primary.internal:6379` while merely spinning up three Sentinels alongside it. If the client does not enable Sentinel mode, Sentinel electing a new primary **will not fix a static socket address** the application is using.

Clients must also handle cases where a Sentinel returns unconverged info, a Sentinel endpoint is temporarily unavailable, or the new Redis node is not yet ready for traffic.

## 12. Minimal Illustrative Configuration for Three Sentinels Monitoring a Group

A Redis replication group: one primary P and two replicas R1/R2. On each **Sentinel instance**, an initial configuration might look like:

~~~conf
# sentinel.conf - example for one Sentinel; each instance needs its own file
port 26379
sentinel monitor catalog-cache 10.0.1.10 6379 2
sentinel down-after-milliseconds catalog-cache 10000
sentinel failover-timeout catalog-cache 120000
sentinel parallel-syncs catalog-cache 1
~~~

Explanation:

| Parameter | Effect | How to Read It |
| --- | --- | --- |
| `monitor catalog-cache host port 2` | Monitors named primary with quorum 2 | Group name must match between client and Sentinel |
| `down-after-milliseconds 10000` | Time threshold for Sentinel to assess SDOWN | Not a 10-second failover SLO |
| `failover-timeout 120000` | Relates to coordination timeouts/state and failover retries | Not "always finishes after 120 seconds" |
| `parallel-syncs 1` | Limits how many replicas reconfigure/sync in parallel after failover | Balances convergence speed vs. load on new primary |
| `port 26379` | Sentinel port used by clients/peers | Distinct from typical Redis data port 6379 |

Place each Sentinel in its own host/failure domain with network paths to monitor Redis and communicate with other Sentinels. **Sentinel can rewrite/update its config file**, so the config file and directory must have appropriate write permissions; mounting an immutable read-only config file in deployment can prevent Sentinel from operating properly.

The `sentinel monitor` line only points to the **initial** primary. After failover, Sentinel updates current primary info via its topology management; do not manually edit config files across nodes mid-failover without a procedure.

### Replica Configuration on Redis Data Nodes

On R1 or R2, replication to the initial primary must be configured like:

~~~conf
replicaof 10.0.1.10 6379
replica-read-only yes
~~~

Authentication, ACL, TLS, persistence, announce addresses, filesystem, network, and real deployment settings must be added. Example addresses are illustrative only; replace them with IPs/DNS reachable from the application environment.

## 13. Quorum, Majority, and Failure Domains: What Placement Makes Sense?

A system with three Sentinels S1/S2/S3 all running **on one physical machine** cannot survive the loss of that machine, even though configurationally there are three voting processes.

~~~text
Risky placement:
  Host X:
    Redis primary
    Sentinel S1
    Sentinel S2
    Sentinel S3

More independent placement:
  Failure domain A: Redis P  + Sentinel S1
  Failure domain B: Redis R1 + Sentinel S2
  Failure domain C: Redis R2 + Sentinel S3
~~~

In the second model, losing failure domain A alone may leave R1, R2, and Sentinels S2/S3 with **quorum 2 / majority 2**. This provides better conditions for failover if networking, topology, and promotion candidates meet requirements. It does not mean every outage in AZ A affects only one Sentinel or that the service recovers within a fixed time.

When choosing topology, clarify:

1. **Failure domains:** which hosts, racks, zones, or regions can fail together?
2. **Network reachability:** can Sentinels communicate and reach Redis via addresses clients can also use?
3. **Eligible replicas:** if one replica has heavy lag or `replica-priority 0`, is a promotion candidate still available?
4. **Quorum/majority:** when losing N failure domains, does the cluster retain enough votes and data?
5. **Data durability:** can the cache be rebuilt from DB, or does Redis hold irreplaceable state?
6. **Client failover:** do all applications know and use Sentinel discovery?

**Separating failure domains is part of HA**, not a decorative option. Sentinel cannot rescue a system if the primary, all replicas, and too many Sentinels share the same failure.

## 14. Spring Boot: Configuring a Sentinel-Aware Redis Client

Spring Boot using Spring Data Redis/Lettuce or Jedis can declare the **primary group name** and multiple Sentinels so the driver discovers the active primary:

~~~yaml
# Example configuration style commonly used in Spring Boot 3.x.
spring:
  data:
    redis:
      sentinel:
        master: catalog-cache
        nodes:
          - 10.0.1.11:26379
          - 10.0.2.12:26379
          - 10.0.3.13:26379
      timeout: 2s
      connect-timeout: 1s
~~~

Real configurations must add **password/ACL/TLS and secret management** for both Sentinels and Redis data nodes when infrastructure requires it. Older Spring Boot versions used `spring.redis` instead of `spring.data.redis`; verify the exact version. `master` must match the name `catalog-cache` in `sentinel monitor`, not the primary's DNS address.

Common mistakes:

- Putting Redis primary `10.0.1.10:6379` into `sentinel.nodes` instead of Sentinel port 26379 addresses.
- Setting up Sentinel while clients still **hard-code** the old Redis primary address without a Sentinel-aware connection factory.
- Configuring authentication only for Redis while forgetting Sentinel authentication/ACL, or vice versa.
- Omitting timeouts and reconnect policies, causing requests to hang too long during failover.
- Assuming `@Cacheable` configuration automatically handles all retries, idempotency, and stale data.

A service can use `StringRedisTemplate` backed by a **Sentinel-aware `RedisConnectionFactory`**, such as a factory auto-configured by Spring Data Redis with Lettuce/Jedis. This is the client configuration boundary deciding which Redis data node to connect to; Sentinel only supplies topology information:

~~~java
@Service
public class ProductRedisCache {
    private final StringRedisTemplate redis;

    public ProductRedisCache(StringRedisTemplate redis) {
        this.redis = redis;
    }

    public String get(String tenantId, long id) {
        return redis.opsForValue().get(
                "product:v3:tenant:" + tenantId + ":id:" + id);
    }

    public void put(String tenantId, long id, String json) {
        redis.opsForValue().set(
                "product:v3:tenant:" + tenantId + ":id:" + id,
                json, Duration.ofSeconds(90));
    }
}
~~~

The example assumes the Redis bean is properly auto-configured. Redis clients may need to reconnect after failover; **never assume an in-flight command executes exactly once**. When Redis returns `READONLY`, timeouts, or connection errors, do not translate them into `GET = nil` or business `NOT_FOUND`.

## 15. Sentinel and Topology Monitoring Commands

~~~bash
# Observation commands run against Sentinel, not the data port.
redis-cli -h 10.0.1.11 -p 26379 SENTINEL masters
redis-cli -h 10.0.1.11 -p 26379 SENTINEL master catalog-cache
redis-cli -h 10.0.1.11 -p 26379 SENTINEL replicas catalog-cache
redis-cli -h 10.0.1.11 -p 26379 SENTINEL sentinels catalog-cache
redis-cli -h 10.0.1.11 -p 26379 SENTINEL get-master-addr-by-name catalog-cache
redis-cli -h 10.0.1.11 -p 26379 SENTINEL ckquorum catalog-cache
~~~

| Command | What to Inspect |
| --- | --- |
| `SENTINEL masters` | List of monitored groups and states |
| `SENTINEL master NAME` | Primary status/metadata |
| `SENTINEL replicas NAME` | Replicas and readiness conditions |
| `SENTINEL sentinels NAME` | Discovered Sentinel peers |
| `SENTINEL get-master-addr-by-name NAME` | Primary host/port from Sentinel's view |
| `SENTINEL ckquorum NAME` | Checks ability to reach quorum and majority |
| `INFO replication` on data node | Redis role and replication link/offset |

`CKQUORUM` is a **point-in-time snapshot**, not a guarantee of future failover. During a network partition, Sentinels may have differing views. Events such as `+sdown`, `+odown`, `+try-failover`, `+elected-leader`, `+promoted-slave`, and `+switch-master` help trace execution, yet `+switch-master` **does not prove all clients have reconnected** or no data was lost.

Do not run manual failover commands in production just to experiment without an approved operational runbook.

## 16. High Availability Does Not Mean Zero Disruption

| Incident | What Sentinel Can Help With | Conditions / Limits |
| --- | --- | --- |
| Primary process dies | ODOWN, leader election, replica promotion | Needs enough Sentinel votes and eligible replica |
| Loss of AZ holding primary | Switches to replica in another AZ | Must not lose too many Sentinels/replicas |
| Loss of one Sentinel out of three | Other two Sentinels can continue | Must retain network, quorum, and majority |
| Only one Sentinel left out of three | Usually cannot auto-failover | Healthy primary can still keep serving |
| Replica dies, primary alive | Monitors and alerts on lost redundancy | Normally no primary change needed |
| All Redis data nodes fail | No replica left to promote | Must fall back to origin or accept errors |
| Redis primary CPU/network overloaded | May be judged down | Failover might not fix the root bottleneck |
| Client blocked from Sentinel network | Cannot discover new primary | Fix network, ACL/TLS, endpoints |
| Hot key or insufficient maxmemory | Does not shard keys | Sizing, admission, Cluster, or model change |

**HA does not mean 100% uptime.** A cycle of detection, promotion, reconfiguration, and reconnection can still cause request timeouts or failures. If the application sends all cache misses to the database at once, a Redis failure can cascade into an origin outage. Timeouts, circuit breakers, bulkheads, rate limits, and bounded fallbacks are needed.

## 17. Asynchronous Replication: ACKed Writes Can Still Be Lost

Redis replication in a typical Sentinel setup is **asynchronous**. The primary can ACK a `SET` before replicas receive the write.

~~~mermaid
sequenceDiagram
    participant A as Writer application
    participant P as Redis primary P
    participant R as Redis replica R1
    participant S as Sentinels
    A->>P: SET session:42 v8
    P-->>A: OK
    Note over P,R: v8 has not reached R1
    P-xR: Primary P fails
    S->>R: Promote R1 to primary
    A->>R: GET session:42
    R-->>A: v7 or nil
    Note over A,R: OK on P does not guarantee v8 survives failover
~~~

For a cache backed by a database source of truth, losing a cache write may be acceptable **if** the origin can be re-read and the application does not treat a stale copy as an authoritative decision. But if Redis is the sole holder of a financial transaction, Sentinel **does not satisfy zero-loss requirements**.

Options that restrict writes when replicas lag:

~~~conf
# Redis primary configuration, use only after evaluating availability.
min-replicas-to-write 1
min-replicas-max-lag 10
~~~

These can cause the primary to reject writes if not enough replicas are considered connected/close enough per thresholds, yet they **do not turn replication into a synchronous commit**. The Redis `WAIT` command can wait for a number of replicas to confirm receipt of prior writes on the connection, yet still does not create a durable commit across all failovers or a joint transaction with the DB.

**Actual RPO** depends on replication lag, failure timing, persistence configuration, network conditions, and write policy. Never promise RPO = 0.

## 18. Network Partitions, Split-Brain, and Redis Distributed Locks

Suppose primary P still serves client A while losing contact with the majority of Sentinels/replicas. The other side promotes R1; client B begins writing to R1.

~~~mermaid
flowchart LR
    subgraph A["Network Zone A"]
        P["Old primary P"]
        CA["App A"] -->|"SET K=v8"| P
    end
    subgraph B["Network Zone B"]
        S["Sentinel majority"]
        R["New primary R1"]
        CB["App B"] -->|"SET K=v9"| R
        S -->|"Promote"| R
    end
    P -. "Partition" .- R
~~~

During the transition, **two applications can see two different primaries**. When P recovers and is reconfigured to replicate from R1, writes existing only on P may be discarded.

This is also why a Redis lease must not be treated as an **unbreakable distributed lock**:

~~~text
T0: A SET lock:K tokenA NX PX 3000 on P -> OK.
T1: Lock has not replicated to R1; P fails/partitions.
T2: R1 is promoted and lacks lock:K.
T3: B SET lock:K tokenB NX PX 3000 -> OK.
T4: A and B may execute the critical section concurrently.
~~~

- **Token-safe release** prevents an old owner from mistakenly deleting the new owner's lock.
- **Lease TTL** lets locks expire automatically but does not stop a worker already in flight.
- **Fencing tokens/generations checked at the destination** are what prevent stale workers from overwriting newer results in properly designed systems.
- For inventory holds, money, or permissions, use transactions/constraints at the **authoritative source**, not a Redis cache lock as a business transaction.

Sentinel provides HA for Redis replication, not a consensus system with strong mutual exclusion across arbitrary network partitions.

## 19. TTL, Eviction, and Stale Data After Failover

~~~redis
SET product:v3:t7:42 '{"version":8}' EX 120
PTTL product:v3:t7:42
~~~

After promotion, a replica may be missing a few recent writes sent to P. Thus GET on the new primary may return **v7, nil, or v8**, depending on replication state. TTL only reports expiration metadata of the key **on the node being read**, not proof that the source shares the same version.

| Symptom | Why Does It Happen? | Mitigation |
| --- | --- | --- |
| Cache MISS after failover | Replica missed the key or key expired | Bounded source load and cache-aside |
| Stale value vs. source | Replica lagged or invalidation delayed | Source version, authoritative read when required |
| Entry has no TTL | Earlier SET/refresh path omitted EX/PX | SET with TTL, check PTTL |
| Eviction on new primary | `maxmemory` pressure, large values | Capacity planning and admission |
| Many callers MISS together | Outage, cold start, synchronized TTL expiry | Single-flight, TTL jitter, rate limiting |
| Caffeine L1 differs from Redis L2 | Each JVM holds an independent local copy | TTL, invalidation, and versions across tiers |

Keeping `TTL=90` seconds is not enough to guarantee fresh data, especially with lagging read replicas. Some values updated by the application after origin commit may have in-memory invalidation events that are lost if the process crashes.

A batch warming the entire cache across every JVM immediately after failover can multiply database load by the number of replicas. Prefer coordinated Redis L2 warming, then let L1 load only the hot subset on demand.

## 20. Caffeine L1 and Spring Cache Are Not Synchronized by Sentinel

~~~mermaid
flowchart TD
    U["HTTP Request"] --> L["Caffeine L1 / current JVM"]
    L -->|"MISS"| R["Redis L2 / current primary"]
    R -->|"MISS"| D[("Database / source")]
    S["Redis Sentinels"] -. "Discover/failover" .-> R
    D -->|"Fill with TTL"| R
    R -->|"Promote to L1"| L
~~~

Sentinel does not send invalidation commands to Caffeine on JVMs A/B/C. When Redis primary changes:

1. L1 HITs can keep returning old values **without contacting Redis**.
2. L1 MISSes need a Redis client connected to the right new primary or falling back to origin.
3. One JVM may have reconnected while another still sees timeouts/READONLY.
4. If the new Redis lacks write v8 while Caffeine A still holds v8, when A's L1 expires it may reload v7 from Redis and expose version regression to users.

`@Cacheable` is only a Spring Cache abstraction. If `RedisCacheManager` uses a Sentinel-aware connection factory, the driver can discover the new primary; the annotation does not automatically provide idempotent retries, version fencing, fallbacks, or protection against stale reads.

Combining `CaffeineCacheManager` and `RedisCacheManager` **does not by default** build an L1→L2 pipeline. `CompositeCacheManager` typically selects a cache by name from a list of managers; to read across two tiers and invalidate all JVMs, you need an explicit adapter/cache-aside path with clear contracts.

### Replica Reads Require a Separate Decision

Some drivers offer a read-from-replica option to reduce Redis primary GET QPS, but read replicas can lag. A GET right after SET may return an old version, affecting **read-your-writes**. When Sentinel fails over, roles/topology change and the driver must update read routing.

**Sentinel picks the primary on failure; read routing policy picks where to read.** Do not enable replica reads for data with strict freshness budgets without measuring lag and testing.

## 21. Application Errors Must Be Classified: MISS Differs from Redis Outage

During failover, cache commands may encounter connection resets, timeouts, `READONLY`, or ambiguous outcomes. Never turn all errors into `GET = nil`.

~~~text
Redis GET K:
    HIT(value)
        -> check version/freshness if required by contract
    MISS
        -> bounded origin read and consider cache-aside
    CONNECTION_ERROR / TIMEOUT / READONLY
        -> record metric, reconnect, circuit breaker,
           bounded fallback, do not fabricate NOT_FOUND
    WRONGTYPE / DESERIALIZATION_ERROR
        -> check schema/key prefix, do not overwrite arbitrarily
~~~

An example of non-idempotent retry:

~~~text
Client: INCR analytics:views
Primary: applied command, reply lost
Client: timeout -> retries INCR
Current primary: increments a second time
~~~

Each INCR may be atomic on one Redis server, but retrying does not give **exactly-once**. Even repeating SET with the same key/value is only final-state idempotent without concurrent updates; if a worker retries SET v7 after v8 occurred, it can **overwrite the new version with the old one**. A retried DEL can delete a value just loaded by another worker.

Timeouts, idempotency keys for important side effects, source version/conditional publishing where needed, and a **no-infinite-retry** policy are necessary. For product requests tolerant of brief staleness, a bounded stale response may work; for financial decisions, returning an error or reading the authoritative source is better than serving uncertain Redis cache data.

## 22. Monitoring: Measure Sentinel, Redis, and User Experience Together

| Layer | Metric or Signal | Purpose |
| --- | --- | --- |
| Sentinel | Reachable peers; `CKQUORUM` | Can failover votes still succeed? |
| Sentinel | SDOWN/ODOWN, failover start/success/failure | Detect false positives and real failures |
| Sentinel | Primary address, configuration epoch | Have Sentinels converged on the same topology? |
| Redis replica | Link status, lag/replication offset | Which replica is fresh enough to promote? |
| Redis data nodes | Role, connection count, CPU, restarts | Which node is actually serving requests? |
| Redis cache | hit/miss, evicted_keys, expired_keys, used memory | How did failover impact the working set? |
| Client | Reconnect rate, READONLY errors, timeouts | How fast do apps follow topology changes? |
| API | p50/p95/p99, 5xx, queue/fallback rate | How long are users affected? |
| Database | Source QPS, connection pool, CPU | Is cache outage cascading to origin? |
| Consistency | Stale-read, invalidation lag, version mismatch | Do regressions or staleness exceed budget? |

### Measuring Recovery Time Across Milestones

~~~text
T0: Primary failure begins in controlled test.
T1: First Sentinel marks SDOWN.
T2: Enough Sentinels mark ODOWN.
T3: Leader elected, promotion starts.
T4: New primary announced in topology.
T5: Application Redis clients reconnect successfully.
T6: API error rate/p99 return to steady-state thresholds.
~~~

**\(T_6-T_0\)** is closer to user experience than just \(\,T_4-T_1\,\). Also record failed request count and peak source QPS between T0–T6. Do not promise "RTO = 5 seconds" before measuring and clearly defining start/end points.

Avoid metric labels per cache key/user ID due to cardinality and privacy. Group by cache name, deployment, AZ, Redis role, error type, and endpoint; use sampled tracing to investigate specific requests.

## 23. Testing Failover: Each Scenario Proves Something Different

### A. Primary Dies, Quorum and Replica Remain

1. In a test environment, deploy P, R1/R2, and three distributed Sentinels.
2. Verify `get-master-addr-by-name` returns P beforehand.
3. Populate keys with TTL and source versions.
4. Stop Redis process P in a controlled manner.
5. Observe SDOWN, ODOWN, leader, promotion, and switch-master.
6. Verify Spring Boot clients reconnect and GET/SET on the new primary.
7. Measure API errors, p99, source QPS, values/versions, and TTL after failover.
8. Restart P and verify P reconfigures as a replica as expected.

### B. One Sentinel Out of Three Lost

1. Stop S1, leaving S2/S3.
2. Check `CKQUORUM` and communication with Redis.
3. Simulate P failure, observe whether S2/S3 retain authority and an eligible replica to promote.
4. Restore S1, verify topology/epoch convergence.

### C. Only One Sentinel Out of Three Remains

1. Keep S1, make S2/S3 unavailable in simulated network.
2. Check `CKQUORUM` and majorities.
3. Fail P; **do not expect** S1 to validly fail over alone with quorum 2.
4. Distinguish: if P remains alive, apps can still GET/SET P even though auto-failover capability is lost.

### D. Network Partition and Old Primary

1. Isolate P from majority Sentinels/replicas while letting client A reach P.
2. Let the majority side promote R1; client B connects to R1.
3. Record whether P still accepts writes; compare versions with R1.
4. Heal partition, observe P rejoining and writes that existed only on P.
5. For critical business flows, verify fencing/authority rejects state from the old branch.

### E. ACK Before Replication

1. Run an incrementing-version write workload and record ACKs.
2. Inject replication network delay in test, then fail P.
3. Compare versions on the new primary against versions ACKed to clients.
4. Confirm cache writes can be lost, not merely delayed.
5. Never run data-loss tests in production holding irreplaceable unique state.

### F. Cold Cache and Stampede

1. Have multiple Spring Boot JVMs hold warm Caffeine L1s and normal Redis L2.
2. Fail over Redis while restarting part of the JVMs, creating L1 misses.
3. Measure Redis hit rate, DB QPS, p99, and duplicate source loads.
4. Apply local single-flight, bounded fallbacks, TTL jitter, and coordinated warm-up.
5. Verify stale data is served only within allowed intervals/data categories.

**Tests must check caller outcomes and source data**, not just switch-master events. Use fault injection and barriers/hooks to reproduce races deterministically rather than hoping random sleeps trigger bugs.

## 24. Anti-Patterns When Operating Sentinel

1. **Running only one Sentinel** and treating it as full HA.
2. **Placing all Sentinels on one host/AZ**, letting one outage wipe out voting.
3. **Setting quorum too low just for speed**, forgetting majority requirements and network false positives.
4. **Clients connecting to a static primary IP** despite Sentinel running on the Redis side.
5. **Using Sentinel port as a data proxy** instead of the discovered Redis master.
6. **Assuming Sentinel provides sharding** or splits hot keys across multiple write nodes.
7. **Assuming ACKed writes cannot be lost** despite asynchronous replication.
8. **Ignoring network partitions**, testing only primary process kills.
9. **Retrying every command unconditionally** on primary change, causing duplicate INCRs, stale SETs, or wrong DELs.
10. **Unbounded DB fallbacks**, turning a cache outage into an origin outage.
11. **Enabling replica reads for immediately fresh data** without measuring replication lag.
12. **Only DELing Redis while forgetting Caffeine L1** across other JVMs.
13. **Read-only Sentinel configs**, hindering state/topology rewrites.
14. **Missing ACL/TLS, announce addresses, or network reachability**, preventing clients from reaching the new primary.
15. **Relying on Redis locks for business decisions**, even though lock keys can be lost on failover.
16. **Having no runbook to restore redundancy**, leaving zero healthy replicas after the first failover.

## 25. Design Scenario: Catalog Redis Cache Across Three AZs

A catalog service has eight Spring Boot instances running across three availability zones. Caffeine L1 in each JVM holds frequently read products; Redis L2 shares keys with a 90-second TTL; the product database is the authoritative source.

**Requirements:** losing the AZ containing the Redis primary must support automatic failover while sufficient quorum/majority remains, limiting API errors and origin load. Data affecting payments/inventory reservations must not be decided solely from Redis.

**Proposed design for evaluation:**

1. Place primary P in AZ A, replica R1 in AZ B, R2 in AZ C; three Sentinels S1/S2/S3 in three independent failure domains.
2. Each Sentinel monitors name `catalog-cache`, quorum 2; timeout/down-after and parallel-syncs measured under real network faults.
3. Configure Spring Data Redis as Sentinel-aware with the three Sentinels. Verify clients truly use discovery with no static P endpoints left.
4. Configure secrets, TLS/ACL, routing/announce addresses, and writable Sentinel configs per infrastructure workflows.
5. Design cache keys containing schema, tenant, locale, and entity ID; TTL and source version reflect freshness contracts.
6. When Redis misses/is unavailable, use circuit breakers, DB rate limits, and per-JVM Caffeine single-flight; do not let every instance warm the full catalog simultaneously.
7. Upon new product DB commits, invalidate Redis and Caffeine L1s per policy, handling lost events/late loaders.
8. Accept that a new Redis primary may lack writes ACKed by P, so critical read paths verify version/source when needed.
9. Test P crash, losing one Sentinel, losing quorum, partitions, and client reconnects; measure API recovery time, not just promotion events.
10. After failover, restore required replica counts/failure domains before declaring the cluster back to initial redundancy.

**Expected outcome:** clients can discover the new primary and the service recovers when sufficient Sentinels and an eligible replica remain. **Do not promise specific RTO seconds or zero write loss** prior to testing on the actual topology.

## 26. Reference Blueprint and Deployment Checklist

~~~yaml
# Illustrative architectural contract, NOT runnable Redis/Spring config.
service: DATA_CACHING
topology:
  mode: redis-replication-with-sentinel
  masterGroupName: catalog-cache
  primaryNodes: 1
  replicaNodes: 2
  sentinelInstances: 3
  quorum: 2
  placement: independent-failure-domains
client:
  framework: spring-data-redis
  discovery: sentinel-aware
  retries: command-and-idempotency-aware
  connectionTimeout: bounded
  tlsAuth: for-sentinel-and-data-nodes
cache:
  l1: caffeine-per-jvm
  l2: redis-shared
  authority: database
  dataVersion: required-when-freshness-is-critical
  ttlEviction: explicit
  invalidation: after-source-commit
resilience:
  replication: asynchronous
  ackedWriteSurvival: not-guaranteed
  cacheMiss: bounded-fallback
  staleWorker: source-fencing-when-required
  warmup: coordinated-not-per-app-instance
monitoring:
  - sentinel-quorum-majority
  - sdown-odown-switch-master
  - replication-lag
  - client-reconnect-and-readonly-errors
  - api-p99-and-source-qps
  - stale-read-and-invalidation-lag
~~~

Pre-production checklist:

1. **Which Redis group does Sentinel monitor?** Do service name, primary, replicas, and Sentinel count match?
2. **If one failure domain is lost, do quorum and majority remain?** Are processes on separate hosts?
3. **Can replicas be promoted?** Are priority, link status, and replication offset/lag appropriate?
4. **Are applications truly using Sentinel mode?** Have hard-coded primary IPs been removed?
5. **Can clients reach the new primary?** Are TLS/ACL/NAT/announce addresses and firewalls consistent?
6. **Is losing ACKed Redis writes acceptable?** If not, where does the authoritative source live?
7. **Do timeouts/retries distinguish idempotent commands?** Are stale SETs, wrong DELs, and duplicate INCRs blocked?
8. **After failover, will cache MISSes overload the DB?** Are limiters/bulkheads and coordinated warm-up in place?
9. **Can Caffeine L1 go stale?** Are invalidation, TTL, source version, and read-your-writes clear?
10. **From whose perspective is recovery time measured?** Are API p95/p99, error rate, T0–T6, and source QPS tracked?
11. **Will you know when quorum stops working?** Are alerts/`CKQUORUM`/dashboards active?
12. **Have partitions and client reconnects been rehearsed?** Not just killing the Redis primary.
13. **Does Sentinel have write permission to its config?** Can it persist updated state after failover?
14. **Who owns restoring redundancy after the first failure?** Are runbooks and capacity budgets ready?

## 27. Self-Check Questions

1. What functions does Sentinel perform, and why must it not be treated as a Redis data proxy?
2. How does SDOWN differ from ODOWN? Is one Sentinel seeing a failure enough to promote a replica immediately?
3. Three Sentinels, quorum 2, one Sentinel dies: what conditions are still needed for failover?
4. Five Sentinels, quorum 2, only two Sentinels remain: why can't they elect a leader by default?
5. Why does `down-after-milliseconds 10000` not guarantee API recovery within 10 seconds?
6. What signals does Sentinel use to pick a replica? Does the replica with the highest offset always contain every ACKed write?
7. How is the old primary reconfigured when it returns after R1 is promoted? What happens to unreplicated writes?
8. How does Redis + Sentinel differ from Redis Cluster in sharding and failover?
9. Will Spring Boot pointing to a static Redis primary IP automatically switch targets after Sentinel failover?
10. Why might auth/TLS settings differ between Sentinels and Redis data nodes?
11. Primary returns SET OK without replicating and crashes; what might apps observe on the new primary?
12. Do `min-replicas-to-write` and `WAIT` turn Redis replication into a zero-loss synchronous commit?
13. Why can a Redis `SET NX PX` lock be lost on failover, and why is token-safe release alone insufficient to preserve invariants?
14. If Caffeine L1 has v8 while the new Redis primary has v7, what happens when L1 expires?
15. Why doesn't Spring Cache `@Cacheable` synchronize local caches across multiple JVMs?
16. Only one Sentinel survives while the Redis primary is healthy: must all GETs fail immediately?
17. Which metrics measure API recovery rather than just switch-master timing?
18. Design a network partition test with two client branches and state a business invariant that must not be entrusted to the cache.

## 28. Conclusion: Sentinel Increases Availability, Not Data Correctness

**Redis Sentinel monitors a replication group, detects failures via SDOWN/ODOWN, coordinates quorum and leader election, promotes a replica, and supplies the new primary address to clients.** It is a vital component for shared Redis cache systems needing automated recovery from certain failures.

Sentinel does **not** provide sharding, guarantee that all ACKed writes survive failover, synchronize Caffeine L1 across JVMs, or make Redis share transactions with a database. Asynchronous replication, network partitions, stale values, non-idempotent retries, and recovery cache stampedes must still be handled in the application.

In **DATA_CACHING**, use Sentinel as the high-availability layer for Redis L2, paired with Sentinel-aware Spring Data Redis/Spring Cache, TTL and eviction, versioned cache keys, post-commit invalidation, source QPS budgets, and user-perspective testing. Business decisions that cannot afford errors must still be verified and committed via transactions/constraints at the authoritative data source.

**Success is not merely seeing a primary-switch event: it is the API genuinely recovering, knowing write-loss bounds, measuring staleness and origin load, and remaining ready for the next failure.**
