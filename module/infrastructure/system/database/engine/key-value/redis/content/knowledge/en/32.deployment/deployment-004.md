# Deploying Sentinel or Cluster Across Multiple Failure Domains

## 1. Learning Objectives

After this lesson, learners will be able to:

- Explain **failure domains** and why Redis deployed across multiple machines in the same failure domain can still suffer simultaneous outages.
- Choose **Redis Sentinel** when a single Redis dataset needs automatic primary failover, or **Redis Cluster** when data sharding and write scaling are required.
- Design topologies across at least three independent failure domains, identifying quorum, voting rights, replication paths, and Availability Zone (AZ) loss scenarios.
- Deploy an illustrative setup, inspect status, execute failover drills, measure RPO/RTO, and bring Java clients back online.
- Identify limitations of asynchronous replication, network partition risks, internal security, and backup/recovery requirements.

**Context:** Redis is a key-value data system supporting String, Hash, Set, Sorted Set, Streams, TTL, and persistence. An application may use Redis to cache login sessions, enforce rate limits, maintain leaderboards, or process event streams. Multi-failure-domain deployment aims to reduce service downtime when losing a host, rack, or AZ; Sentinel and Cluster themselves do not replace key design, durability selection, and recovery procedures.

## 2. Properly Understanding Failure Domains and Recovery Objectives

A **failure domain** is a set of components that can go down together from a single shared cause: a physical machine, rack, power feed, switch, Availability Zone, region, or provider. Two pods on two nodes in the same AZ still share AZ outage risk; three VMs running on one physical host do not create three failure domains.

| Scope | Example incident | How to reduce shared dependency |
| --- | --- | --- |
| Process or VM | Redis killed, out of memory, machine reboot | Replica on another machine; process monitoring and self-healing |
| Rack / network segment | Switch failure or rack power loss | Place primary, replicas, and Sentinels across different racks |
| Availability Zone | Power outage or network isolation of an AZ | Distribute Redis and voting components across three AZs |
| Region | Multi-AZ outage or inter-region network loss | Regional DR plan, cross-region backups, restore testing |
| Logic error | Accidental key deletion, bad data write, wrong TTL config | Versioned backups, least-privilege access, recovery testing |

Two targets must be defined upfront:

- **RTO (Recovery Time Objective):** maximum acceptable downtime during an incident. This includes failure detection, election, promotion, topology updates, and client reconnect/retry.
- **RPO (Recovery Point Objective):** maximum acceptable data loss, measured in time or write count. Redis replication is **asynchronous** by default, so even if a client received acknowledgment, writes shortly before primary loss may not have reached the replica yet.

For example: a cache may tolerate an RPO of several seconds and rebuild data from the source database; payment data or account balances should generally not rely solely on Redis replication to achieve an RPO of zero.

Placing machines across three AZs increases availability against a single-AZ failure, yet also increases latency, network cost, and operational complexity. Verify stable inter-AZ connectivity and measure p99 latency under realistic load.

## 3. Sentinel or Cluster?

| Criterion | Redis Sentinel | Redis Cluster |
| --- | --- | --- |
| Data model | One keyspace on one primary; replicas copy the same dataset | Keyspace partitioned across **16,384 hash slots** on multiple primaries |
| Primary goal | High availability for a single-primary model | High availability **and** horizontal scaling via sharding |
| Write capacity | Concentrated on one primary | Distributed across multiple primaries by key slot |
| Minimum count for 3-AZ example | 1 primary + 2 replicas + 3 Sentinels | 3 primaries + 3 replicas, each primary having a replica in another AZ |
| Decision mechanism | Sentinels reach quorum to declare primary down; leader elected by majority of Sentinels | Cluster primaries exchange state; failover requires majority of eligible primaries |
| Application connection | Sentinel-aware client: resolves current primary by logical name | Cluster-aware client: tracks slot map, handles `MOVED`/`ASK` |
| Multi-key transactions | Supported on one primary when keys share an instance | Many multi-key operations require the same hash slot; use hash tags where appropriate |
| Topology changes | Sentinel reassigns primary after failover | Requires managing slots, replicas, rebalancing, and failover |
| Best suited for | Cache, sessions, rate limits, or workloads fitting one primary | Large datasets/throughput where data partitions cleanly by key |

**Selection rule:** If the main constraint is availability of a single Redis instance and data fits comfortably on one machine, Sentinel is usually simpler. If you need more primaries to hold more data or spread write load, use Cluster and adapt keys/access patterns accordingly. Both models have a data-loss window due to asynchronous replication and do not provide the strong consistency of a synchronous transactional database.

**Note:** Redis Cluster handles shard failover natively; you **do not normally run Sentinel alongside Cluster** to orchestrate another layer of failover. Pick one primary topology management mechanism per deployment.

## 4. Designing Sentinel Across Three Availability Zones

### 4.1. Proposed Topology

We need three Redis data nodes and three independent Sentinels:

| AZ | Redis data node | Sentinel | Initial state |
| --- | --- | --- | --- |
| AZ-A | redis-a — 10.20.1.10:6379 | sentinel-a — 10.20.1.11:26379 | redis-a is primary |
| AZ-B | redis-b — 10.20.2.10:6379 | sentinel-b — 10.20.2.11:26379 | redis-b is replica |
| AZ-C | redis-c — 10.20.3.10:6379 | sentinel-c — 10.20.3.11:26379 | redis-c is replica |

Addresses here are strictly illustrative private network IPs. In real deployments, verify routing, IP/DNS, security groups, firewalls, and certificates. Sentinels can co-reside on Redis hosts in small environments, though separating hosts or at least failure domains is preferable for high availability. An **odd** number of Sentinels—typically three or five—supports majority consensus during failures; adding Sentinels does not increase data copies.

~~~mermaid
flowchart TB
    subgraph A["AZ-A"]
        P["Redis primary A"]
        SA["Sentinel A"]
    end
    subgraph B["AZ-B"]
        RB["Redis replica B"]
        SB["Sentinel B"]
    end
    subgraph C["AZ-C"]
        RC["Redis replica C"]
        SC["Sentinel C"]
    end
    P -->|"asynchronous replication"| RB
    P -->|"asynchronous replication"| RC
    SA <-.->|"monitoring, voting"| SB
    SB <-.->|"monitoring, voting"| SC
    SC <-.->|"monitoring, voting"| SA
~~~

If AZ-A goes offline, `sentinel-b` and `sentinel-c` remain connected. With **quorum = 2** across three Sentinels, two Sentinels confirm the primary is down and one Sentinel authorized by the majority orchestrates failover; `redis-b` or `redis-c` can be promoted to primary. If AZ-B fails, primary `redis-a` keeps running with reduced redundancy; restore a new replica before another failure occurs.

### 4.2. Quorum Does Not Equal Replica Count

Sentinel uses two related yet distinct forms of agreement:

1. **Quorum:** minimum number of Sentinels agreeing a primary is unreachable to transition from *SDOWN* (subjectively down) to *ODOWN* (objectively down). For example, three Sentinels with quorum 2.
2. **Sentinel majority:** a Sentinel seeking to become failover leader must win authorization from a majority of known Sentinels; the configured quorum must also be satisfied. With three Sentinels, a lone Sentinel cannot automatically fail over the primary.

Sentinel quorum counts **Sentinel processes**, not Redis data nodes, AZs, or replicas. Two Sentinels in the same AZ disappear simultaneously if that zone fails, so spread voting processes across failure domains.

This reduces false failovers during localized network blips, yet does not eliminate **dual-primary views across a partition**: the old primary may keep serving some clients even after a Sentinel majority deems it unavailable. Combine safe write settings, client redirection, and partition handling procedures; never treat Sentinel as guaranteeing zero data loss or conflict.

## 5. Step-by-Step Redis Sentinel Deployment

The example below illustrates Redis OSS on three Linux VMs in a private network. Abbreviated configs explain topology; before production, enable ACL/TLS, protect config files, and manage secrets externally.

### Step 1: Prepare Hosts and Networking

- Use compatible Redis versions and sync clocks via NTP across all six processes.
- Allow app clients to reach needed Redis nodes on data port **6379**, and Sentinel-aware clients to reach Sentinels on **26379**. Allow Sentinel/Redis peer administrative traffic only from designated subnets.
- Each Redis has its own data directory and write permissions. Each Sentinel has a **writable** config file, because Sentinel rewrites it when topology changes.
- Place primary and replicas in different AZs, check bidirectional DNS/IP reachability, and tune timeouts to measured latency.

### Step 2: Configure Data Nodes

On **redis-a** (initial primary), key parts of `redis.conf`:

~~~conf
port 6379
bind 10.20.1.10
protected-mode yes
dir /var/lib/redis
appendonly yes
appendfsync everysec
~~~

On **redis-b** (replica in AZ-B):

~~~conf
port 6379
bind 10.20.2.10
protected-mode yes
dir /var/lib/redis
appendonly yes
appendfsync everysec
replicaof 10.20.1.10 6379
replica-read-only yes
~~~

On **redis-c** (replica in AZ-C), change `bind` to **10.20.3.10**, keep remaining options, and point `replicaof` to **10.20.1.10:6379**.

ACLs and replication authentication must be configured consistently: the master must let replicas authenticate, Sentinel needs a user with sufficient monitoring/failover privileges, and applications need separate least-privilege ACLs. On networks requiring encryption, configure TLS for client, replica, and Sentinel paths before opening access.

**Continuity note:** If automation blindly overwrites `replicaof` pointing back to `redis-a` on every restart, it can revert nodes to the old topology after Sentinel fails over. Startup automation must respect current Sentinel-managed configuration and be tested across failover/restart.

### Step 3: Configure Three Sentinels

On **sentinel-a**, sample `sentinel.conf`:

~~~conf
port 26379
bind 10.20.1.11
protected-mode yes
sentinel monitor app-cache 10.20.1.10 6379 2
sentinel down-after-milliseconds app-cache 10000
sentinel failover-timeout app-cache 180000
sentinel parallel-syncs app-cache 1
~~~

On **sentinel-b** and **sentinel-c**, configure the same logical name **app-cache**, initial primary endpoint, and quorum 2; change `bind` to **10.20.2.11** and **10.20.3.11** respectively. Launch in Redis Sentinel mode, for example:

~~~bash
redis-server /etc/redis/sentinel.conf --sentinel
~~~

The **10,000 ms** and **180,000 ms** thresholds are illustrative, not failover SLA guarantees. Balance rapid failure detection against false failovers during inter-AZ latency spikes, VM pauses, or clock/resource saturation.

Ensure the Sentinel process can write back to `sentinel.conf`. Once started, Sentinels must see each other and the replicas; if not, check firewalls, authentication, replication paths, and monitor output before running drills.

### Step 4: Verify Topology Before Fault Testing

~~~bash
redis-cli -h 10.20.1.11 -p 26379 SENTINEL get-master-addr-by-name app-cache
redis-cli -h 10.20.1.11 -p 26379 SENTINEL master app-cache
redis-cli -h 10.20.1.11 -p 26379 SENTINEL replicas app-cache
redis-cli -h 10.20.1.11 -p 26379 SENTINEL sentinels app-cache
redis-cli -h 10.20.1.11 -p 26379 SENTINEL CKQUORUM app-cache
redis-cli -h 10.20.1.10 -p 6379 INFO replication
redis-cli -h 10.20.2.10 -p 6379 INFO replication
~~~

Expected: master endpoint returns **10.20.1.10:6379**; `redis-a` has role `master`, `redis-b/c` have role `slave`/`replica` with replication online; Sentinel knows three Sentinels and reports sufficient quorum/majority for failover. With ACL/TLS enabled, commands must use proper authentication and TLS flags rather than exposing passwords in command lines or logs.

### Step 5: Drill Primary Loss in Staging

1. Start a write stream tagged with sequence numbers and timestamps, recording client-side ACKs.
2. Stop **redis-a** or isolate AZ-A in the test environment. Never induce network faults in production without an approved control plan.
3. Observe SDOWN, ODOWN, election, promotion events, and when Sentinels agree on the new primary.
4. Query **SENTINEL get-master-addr-by-name app-cache** via `sentinel-b/c`, verifying the new node has role `master` and clients switched addresses.
5. Compare ACKed sequences against remaining data to measure lost writes; measure time from fault until the app reads/writes steadily again.
6. Bring `redis-a` back and confirm it syncs as a replica of the current primary; avoid forcing it back to primary before reconciling state.

A single successful primary switch does not prove RPO = 0. If the app uses Redis only as a cache, verify cache miss/refill behavior. If using Redis Streams, check ACKed messages, consumer groups/pending entries, and duplicate handling after retries.

### Step 6: Connect Java Applications Matching Topology

With **Lettuce**, a Sentinel-aware application must know the master group name and multiple Sentinel seeds. The example illustrates URI setup; production needs TLS, credentials, and reconnect options matching your library version:

~~~java
RedisURI sentinelUri = RedisURI.Builder
    .sentinel("10.20.1.11", 26379, "app-cache")
    .withSentinel("10.20.2.11", 26379)
    .withSentinel("10.20.3.11", 26379)
    .build();

RedisClient client = RedisClient.create(sentinelUri);
StatefulRedisConnection<String, String> connection = client.connect();
~~~

Never hardcode a single primary IP as a long-term write target. Verify the client detects primary switches, reconnects, safely retries operations, and emits outage metrics. For side-effecting operations, retries must rely on **idempotency** or deduplication: losing connection after execution leaves the outcome unknown.

## 6. Designing Redis Cluster Across Three Availability Zones

### 6.1. Distributing Six Data Nodes

In Cluster, each primary owns a subset of hash slots. The baseline layout uses three primaries, each with one replica in a **different AZ**:

| AZ | First node | Second node |
| --- | --- | --- |
| AZ-A | redis-a1 — 10.30.1.11:6379, **M1** | redis-a2 — 10.30.1.12:6379, **replica of M3** |
| AZ-B | redis-b1 — 10.30.2.11:6379, **M2** | redis-b2 — 10.30.2.12:6379, **replica of M1** |
| AZ-C | redis-c1 — 10.30.3.11:6379, **M3** | redis-c2 — 10.30.3.12:6379, **replica of M2** |

~~~mermaid
flowchart LR
    subgraph A["AZ-A"]
        M1["M1: slot group 1"]
        R3["R3: replica M3"]
    end
    subgraph B["AZ-B"]
        M2["M2: slot group 2"]
        R1["R1: replica M1"]
    end
    subgraph C["AZ-C"]
        M3["M3: slot group 3"]
        R2["R2: replica M2"]
    end
    M1 -->|"replicate"| R1
    M2 -->|"replicate"| R2
    M3 -->|"replicate"| R3
    M1 <-.->|"cluster bus"| M2
    M2 <-.->|"cluster bus"| M3
    M3 <-.->|"cluster bus"| M1
~~~

When one AZ disappears, at least two of the three original primaries remain along with another AZ's replica for the lost primary. After failure detection, the corresponding replica **can** be elected primary if it holds adequate data/eligibility and wins a majority vote. The cluster can restore write availability for those slots, though redundancy drops; rebuild a replacement replica in a surviving or recovered AZ.

This is a **necessary design condition**, not an absolute guarantee. Complex partitions, excessive replication lag, multi-AZ failures, exhausted resources, or cluster policies can block auto-failover.

### 6.2. Cluster Elections and Availability

- **16,384 hash slots** are partitioned across primaries. Writes for a key go to the primary owning its slot.
- Primaries use the **cluster bus** and PFAIL/FAIL detection; a lost primary's replica can only win automatic election if Cluster rules are met, including votes from a **majority of eligible primaries**.
- With three initial primaries, losing one AZ typically leaves two voting primaries and allows promoting the cross-AZ replica. Losing two AZs typically breaks majority, even with nodes still running.
- With **cluster-require-full-coverage yes**, operations can be rejected if any slot lacks an active primary. Changing coverage only alters error-tolerance behavior; it does not recover data or create consistency.
- Clients must track slot topology. **MOVED** errors require updating the slot owner route; **ASK** occurs during slot migration. Cluster-capable clients must handle both.

### 6.3. Cluster Networking

Redis Cluster normally uses **data port 6379** and **cluster bus port 16379** (defaulting to data port + 10000). Allow node-to-node traffic on cluster bus, replication, and data ports across AZs, and ensure advertised node addresses are reachable by clients.

When running across containers, NAT, multiple network interfaces, or TLS, carefully check **cluster-announce-ip**, **cluster-announce-port**, **cluster-announce-bus-port**, and corresponding paths. The cluster bus port is strictly for trusted peers—never expose it publicly to the Internet. With TLS, verify data/cluster bus port settings and certificates for your exact Redis version.

## 7. Step-by-Step Redis Cluster Deployment

### Step 1: Configure Each Redis Node

Sample common configuration on each node:

~~~conf
port 6379
bind 10.30.1.11
protected-mode yes
dir /var/lib/redis

cluster-enabled yes
cluster-config-file nodes.conf
cluster-node-timeout 15000
cluster-require-full-coverage yes

appendonly yes
appendfsync everysec

cluster-announce-ip 10.30.1.11
cluster-announce-port 6379
cluster-announce-bus-port 16379
~~~

**You must replace** `bind` and `cluster-announce-ip` with each node's own IP. Each node needs its **own** `nodes.conf` in a writable directory; this is Redis-managed topology metadata, not to be edited manually to assign slots. The data directory must persist across restarts. ACLs, TLS, and policies follow Sentinel patterns, while Cluster also requires authenticated peer communication.

### Step 2: Create the Cluster and Review Placement

Once all six Redis nodes are ready, create the cluster with one replica per primary:

~~~bash
redis-cli --cluster create \
  10.30.1.11:6379 10.30.2.11:6379 10.30.3.11:6379 \
  10.30.1.12:6379 10.30.2.12:6379 10.30.3.12:6379 \
  --cluster-replicas 1
~~~

The create command **is not an AZ-aware topology scheduler**. After creation, inspect Node IDs, roles, slots, and each replica's assigned master. If placement does not match Table 6.1, adjust replica mapping with **CLUSTER REPLICATE** using the target primary's Node ID, or use controlled provisioning workflows. Only adjust when you understand topology, load, and sync state; never manually edit `nodes.conf`.

~~~bash
redis-cli --cluster check 10.30.1.11:6379
redis-cli -h 10.30.1.11 -p 6379 CLUSTER NODES
redis-cli -h 10.30.1.11 -p 6379 CLUSTER INFO
redis-cli -h 10.30.2.12 -p 6379 INFO replication
~~~

When healthy, **cluster_state:ok**, all hash slots are assigned, replicas follow masters in opposite AZs, and replication is online. Test via a Cluster-aware client:

~~~bash
redis-cli -c -h 10.30.1.11 -p 6379 SET order:1001 pending
redis-cli -c -h 10.30.2.11 -p 6379 GET order:1001
~~~

Depending on slot, clients may be redirected to another primary. Never deploy Cluster behind a single TCP load balancer that hides individual node addresses; applications need reachable seed nodes to discover topology.

### Step 3: Design Keys and Queries for Cluster

Multi-key operations must account for slot placement. For example:

~~~text
cart:{user42}:items   -> same hash slot as cart:{user42}:meta
cart:{user42}:meta    -> same hash slot as cart:{user42}:items
cart:{user43}:items   -> different hash slot (usually)
~~~

The portion inside curly braces is a **hash tag**; Redis hashes the tag instead of the full key name when valid syntax is used. This places keys needed for transactions/Lua scripts or multi-key commands in the same slot. If keys span different slots, multi-key commands return **CROSSSLOT**. Avoid putting all keys under a single tag, which skews load and defeats sharding.

TTL, eviction, memory limit, and persistence strategies still apply per primary. Total cluster capacity does not allow a single key or Lua script to span multiple primaries.

### Step 4: Cluster-Aware Java Client

Example using Lettuce and multiple seed nodes:

~~~java
List<RedisURI> seeds = List.of(
    RedisURI.create("redis://10.30.1.11:6379"),
    RedisURI.create("redis://10.30.2.11:6379"),
    RedisURI.create("redis://10.30.3.11:6379")
);

RedisClusterClient client = RedisClusterClient.create(seeds);
ClusterTopologyRefreshOptions topology = ClusterTopologyRefreshOptions.builder()
    .enableAllAdaptiveRefreshTriggers()
    .enablePeriodicRefresh(Duration.ofSeconds(30))
    .build();

client.setOptions(ClusterClientOptions.builder()
    .topologyRefreshOptions(topology)
    .build());

StatefulRedisClusterConnection<String, String> connection = client.connect();
~~~

Java snippets illustrate the API; add imports, Lettuce dependencies, timeouts, TLS/ACL, and connection lifecycle management for your exact version. Enable **topology refresh** for slot moves or failovers, set sensible timeouts, and monitor `MOVED`/`ASK`, `TRYAGAIN`, and `CLUSTERDOWN` errors. With Spring Data Redis, use proper cluster/sentinel configuration instead of connecting straight to one node.

## 8. When an AZ Fails, What Does the System Actually Do?

### 8.1. Sentinel

Suppose AZ-A containing the primary disappears:

1. `sentinel-b` and `sentinel-c` lose contact with `redis-a` long enough to mark SDOWN.
2. Reaching quorum 2, Sentinels recognize ODOWN; a leader wins majority votes for failover.
3. The leader picks an eligible replica, promotes it to primary, and reconfigures remaining replicas to follow the new primary.
4. Sentinel-aware clients discover the new address, reconnect, and resume processing.
5. When `redis-a` returns, it must become a replica and sync from the new primary.

The outage duration depends on detection timeout, election time, replication lag, network latency, promotion, client timeouts, and retries. If two Sentinels were in AZ-A or surviving Sentinels cannot reach each other, lacking a majority prevents **automatic failover**, even though replicas still hold data.

### 8.2. Cluster

Suppose AZ-A fails, taking M1 and replica R3 offline:

1. Remaining nodes detect M1's failure over the cluster bus.
2. Replica R1 in AZ-B requests failover for M1; once elected by a majority of primaries and eligible, R1 becomes primary for slot group 1.
3. M2 in AZ-B and M3 in AZ-C continue operating; clients update their slot map to R1.
4. Since R3 disappeared, M3 temporarily lacks a replica; rebuild a copy to restore tolerance for the next failure.

Do not confuse **Cluster failover** with **resharding**: failover transfers slot ownership from a lost primary to its replica, whereas resharding redistributes slots across primaries to adjust load/capacity and requires separate planning.

### 8.3. Partitions and ACKed Data

Suppose an isolated old primary on the minority side keeps accepting writes while the majority promotes a new primary. Once the network heals, the old primary is demoted and its diverging writes are discarded. This is a consequence of asynchronous replication and failure-detection windows.

Redis supports protective limits such as:

~~~conf
min-replicas-to-write 1
min-replicas-max-lag 10
~~~

These allow a primary to accept writes only if it sees at least one replica within the lag threshold; they **reduce the risk** of an isolated primary accepting writes, yet do not guarantee zero data loss, do not perform synchronous commits, and can lower availability when replicas fail. Choose thresholds from business requirements rather than copying blindly.

Neither Sentinel nor Cluster prevents accidental key deletes or logic bugs. Replication rapidly propagates those mistakes. Always maintain independent backups and test restores.

## 9. Persistence, Backups, and DR Planning

**High availability ≠ durability ≠ disaster recovery.** These three related concepts require separate mechanisms:

| Mechanism | What problem does it solve? | Limitations |
| --- | --- | --- |
| Cross-AZ replica | Service continuity after host/AZ loss | Asynchronous copying; also replicates accidental deletes/bad writes |
| AOF (e.g., `appendfsync everysec`) | Reduces data loss on process/host restart | Has a data-loss window; outcome depends on disk state and fsync |
| RDB snapshot | Recovery from a point-in-time data snapshot | Writes after the snapshot may be lost upon restore |
| Versioned backup to independent storage | Recovery from logic errors, multi-AZ failures, or cluster loss | RPO/RTO depend on backup schedule, size, and restore duration |
| Multi-region DR | Reduces impact of whole-region loss | Requires dedicated routing, sync, security, failover, and split-brain design |

A three-AZ Sentinel/Cluster deployment within one region **does not automatically survive whole-region loss**. Spreading Sentinels across distant regions slows elections and invites partitions; stretching Cluster across high-latency regions increases lag and timeout risk. If multi-region DR is required, design cross-region copies/backups, run restore tests, and define cutover procedures per explicit RPO/RTO targets; do not assume active-active multi-region simply by adding replicas.

A sound backup plan defines: consistent backup source, storage outside the failure domain, encryption and access controls, retention periods, checksum verification, isolated restore test procedures, key/TTL/Streams validation, and cutover authority.

## 10. Operating on VMs, Containers, and Kubernetes

Whether running Redis with systemd, Docker, or Kubernetes, failure-domain separation rules remain identical:

- **Pod/VM placement:** use node affinity, pod anti-affinity, or topology spread constraints by zone/hostname so primaries and replicas do not share hosts/AZs. Verify actual placement **after scheduling**, not just by reading manifests.
- **Storage:** every data node needs a persistent volume; with zone-bound cloud block volumes, pods cannot automatically pull an old volume into another AZ. When an AZ fails, failover needs a replica in another AZ with its own volume.
- **Identity and network:** Redis/Sentinel/Cluster must advertise stable reachable addresses; StatefulSet DNS, service discovery, TLS certificates, and DNS caching must match client connection patterns.
- **Health checks:** distinguish a live process from a node authorized to serve its role/slots. Never let liveness probes mass-restart Redis during failover; readiness should reflect node state as the application requires.
- **Disruption limits:** `PodDisruptionBudget` protects against **voluntary disruptions** during maintenance, not unexpected AZ loss. Perform maintenance sequentially, avoiding taking down a primary and its replica together.
- **Resources:** memory limits, `maxmemory`, and eviction policies must fit the workload; budget replication bandwidth and disk I/O during AOF rewrites, backups, and full resyncs.

An operator can manage replica creation, resharding/rebalancing, rolling restarts, or recovery, yet actual behavior must be tested; an "HA Redis" label in a chart/operator does not prove AZ fault tolerance.

## 11. Monitoring, Alerting, and Drills

### 11.1. Signals to Collect

| Component | State to monitor | Alert suggestions |
| --- | --- | --- |
| Sentinel | Alive Sentinels; `CKQUORUM` results; discovered master; `+sdown`/`+odown`/`+switch-master` events | Lost quorum or unexpected primary switch |
| Redis replication | `role`, `master_link_status`, replica lag, replication offset, full resyncs | Replica disconnected, lag exceeding RPO threshold |
| Cluster | `CLUSTER INFO`, `cluster_state`, failing slots, node list, failovers, slot mapping | `cluster_state:fail` or missing slots/replicas |
| Persistence | `INFO persistence`, AOF/RDB errors, disk space and latency | Snapshot/AOF failure, disk nearly full |
| Performance | p95/p99 latency, CPU, `used_memory`, `evicted_keys`, `rejected_connections`, network throughput | SLO breach, rising evictions/timeouts |
| Application | error rate, reconnects, retries, latency, ACKed writes | Spike in 5xx/timeouts, app fails to recover after failover |

Do not monitor only `cluster_state:ok` or running processes. After failover, every process might look alive while clients cling to stale endpoints, replicas undergo full resyncs, or skewed keys overload one primary.

### 11.2. Minimum Drill Matrix

| Scenario | Sentinel expectation | Cluster expectation | What to measure |
| --- | --- | --- | --- |
| Stop one replica | Primary keeps writing; fewer copies remain | Shard keeps serving if primary remains | Alerts, lag, replica rebuild time |
| Stop primary | Remaining two Sentinels elect new primary | Shard replica promoted when majority exists | RTO, RPO, reconnects, errors by type |
| Lose one AZ | Failover succeeds if quorum and eligible replica exist in remaining AZs | Replica promotes, restoring lost master's slots | Remaining data, post-failover topology, redundancy level |
| Network partition isolating minority | Minority lacks majority to fail over | Minority side cannot elect a new primary | Old primary write behavior, potential ACK loss |
| Lost quorum/majority | Cannot initiate automatic failover | Cannot elect replica to primary without votes | Time to restore quorum and app |
| Mass restart / disk full | Promotion may delay or fail | Full sync, failover, or coverage may delay/fail | Disk pressure, recovery time, alerts |

Run drills in staging or approved environments. For each scenario, record baseline state, fault injection time, client outage window, final data state, retry counts, post-recovery topology, and remediation steps if outcomes diverge. Re-run after changing timeouts, discovery mechanisms, AZ placement, or Redis versions.

## 12. Incident Recovery Runbook

When applications report sustained errors, proceed in order:

1. **Scope the incident:** one Redis node, an entire AZ, inter-AZ networking, or client error? Check application health, Sentinel `CKQUORUM` or `CLUSTER INFO`, and platform monitoring.
2. **Protect data:** pause non-idempotent writes if necessary; preserve logs of sequenced ACKs; do not re-initialize the cluster or delete topology files before identifying the valid primary.
3. **Confirm current source of truth:** for Sentinel, query master endpoint from a majority of active Sentinels and check `ROLE`; for Cluster, check Node IDs, slot map, failover status, and active primaries.
4. **Restore app connectivity:** update topology/seeds per client mechanism, inspect retries, and re-measure reads/writes; avoid routing traffic to the old primary.
5. **Restore redundancy:** provision a replacement replica in another failure domain, verify full resync, memory/disk/network, then verify role and lag.
6. **Reconcile data:** compare ACKed sequences, inspect TTLs, Stream consumer offsets, and reconcile against authoritative data sources; if data loss exceeds RPO, trigger restore/DR procedures.
7. **Post-incident review:** timeline of SDOWN/ODOWN or PFAIL/FAIL, why failover succeeded/failed, outage seconds, lost data, routing issues, and preventive actions.

**Never hastily force failover, run `CLUSTER RESET`, reassign slots, or delete persistence files in production.** Such actions can destroy topology state and data; perform them only per tested runbooks with explicit quorum awareness and objectives.

## 13. Common Design Mistakes

**Three replicas in the same AZ:** an AZ outage wipes out all live data simultaneously. Check true failure domains, not just node count.

**Three Sentinels on one host:** process count looks sufficient when healthy, yet lacks votes once that host dies. Distribute voting processes.

**Mistaking quorum for a consistency guarantee:** Sentinel and Cluster use majorities to orchestrate failover, not synchronous commits per write; ACKed writes right before a crash can still be lost.

**Creating Cluster without verifying replica placement:** automatic creation flags do not enforce AZ rules, so losing one AZ can wipe out both a primary and its own replica.

**Using a single-node Redis client:** the app pins to an old IP or ignores `MOVED`/`ASK`, leaving the service broken even after the cluster recovers.

**Treating replication as backup:** accidental deletes or bad writes replicate immediately. Maintain independent, versioned backups and restore drills.

**Stretching Cluster across high-latency networks unmeasured:** replication lag, election timeouts, and cross-zone traffic can breach RTO/RPO; balance HA needs against network topology.

**Omitting access restrictions:** exposing Redis/Sentinel/cluster bus ports broadly, hardcoding passwords in source, or omitting TLS risks data compromise and topology hijacking.

## 14. Hands-On Exercises

**Exercise A — Choose topology:** A system uses Redis for ~12 GiB of product cache; one primary handles throughput, and it must survive single-AZ loss. Choose Sentinel or Cluster; draw a 3-AZ diagram listing Sentinel count, primaries, replicas, quorum, and how clients locate the master. Explain potential data loss and how the cache rebuilds.

**Exercise B — Test 6-node Cluster:** Create three primaries and three replicas matching Table 6.1. Use `CLUSTER NODES` to prove each replica sits in a different AZ from its primary, verify all 16,384 slots, and run a workload mixing String, Hash, and TTL keys. Simulate shutting down AZ-A; record before/after failover state, slot ownership transfers, and client retry counts.

**Exercise C — Measure RPO/RTO:** Write monotonically increasing sequences for 5 minutes, log Java client ACKs, cut the primary at a marked timestamp, and wait for recovery. Compute:

- RTO = timestamp when app resumes steady writes − timestamp fault injected.
- Lost writes = count of ACKed sequences absent from recovered data.
- Observed RPO = duration between the last surviving ACK and the newest pre-fault ACK (if data was lost).

Repeat under flaky networking and compare results. If using Redis as a cache, add refill time to determine application-level downtime.

## 15. Self-Check Questions

1. Why do three Sentinels placed in the same AZ fail to survive single-AZ loss?
2. With Sentinel quorum = 2, is one Sentinel detecting primary loss enough to trigger failover? Why?
3. Why does a Redis Cluster with at least three primaries maintain majority more easily than a two-primary setup when one AZ fails?
4. After Cluster automatically promotes a lost shard's replica, why must you still add a new replica?
5. Why can an ACKed write still be lost after failover even with AOF and replication enabled?
6. What is the difference between failover and resharding in Cluster?
7. What happens if a Java client stays connected to an old primary IP or fails to handle `MOVED`?
8. Why are backups to independent storage still required even with three data copies?
9. Besides election time, what else must be measured to determine end-user RTO?
10. When an entire region fails, why is a three-AZ topology in one region not a DR solution?

## 16. Practical Deployment Takeaways

A fault-tolerant Redis deployment requires **proper regional/zonal placement**, **surviving quorum**, **accurate client topology discovery**, **replication/persistence aligned with RPO**, **restorable backups**, and **drills** proving RTO. Sentinel suits one primary with replicas; Cluster adds sharding and multiple primaries. In either case, surviving AZ loss is only considered achieved once operators observe the application recover, data meet acceptability criteria, and redundancy restored.

**Official references to consult before production:** Redis Sentinel (Redis Documentation), Redis Cluster specification/scaling, Redis persistence, and Redis security/ACL/TLS matching your exact running Redis version.
