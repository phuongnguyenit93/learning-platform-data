# Choosing Virtual Machines, Containers, or Managed Services for Deploying Redis

Redis is an in-memory key-value data system supporting String, Hash, Set, Sorted Set, Streams, TTL, replication, and Redis Cluster. These capabilities can serve caching, sessions, leaderboards, rate limiting, or event processing. However, how Redis is deployed directly affects latency, data recovery capability, availability, cost, and operational responsibility.

Three common options are **self-managing on virtual machines (VMs)**, **running in containers**, and **using a managed Redis service**. There is no single best option for every system. The choice should be based on the role of the data, operational requirements, and team capabilities.

After this lesson, learners will be able to:

- Distinguish between **Redis runtime environment**, **high-availability/sharding topology**, and **persistence mechanisms**.
- Compare VMs, containers, and managed services in terms of flexibility, HA, security, backups, cost, and operational effort.
- Design a deployment approach for TTL caches, sessions, Sorted Set leaderboards, or Streams according to RPO/RTO requirements.
- Build a checklist for deployment, failover testing, performance monitoring, and connecting from Java applications.

## 1. Before Choosing an Environment: What Type of Data Is Redis Holding?

The criticality of the data usually drives the deployment option more than whether the system is using VMs or Kubernetes.

| Role of Redis | Examples with data structures | When Redis fails | Requirements to clarify |
|---|---|---|---|
| Reconstructible cache | String storing query results with TTL, Hash storing temporary product information | Increased load on the primary database, increased cache misses | Acceptable latency during cold cache, eviction policy, preventing cache stampede |
| Session/ephemeral data with business value | String/Hash containing sessions or state tokens with TTL | Users may have to log in again, degraded experience | Disconnection duration, acceptable session loss level, TTL policy |
| State that must be preserved | Sorted Set holding leaderboard scores, Set managing membership | Most recent changes may be lost if there is no recovery source | Source of truth, how to rebuild, RPO/RTO |
| Event/job streams | Streams and consumer groups | Risk of processing delays, replays, or losing unpersisted events | Delivery guarantees, idempotency, backup, monitoring pending entries |

**Fundamental question:** Is Redis a **reconstructible copy** or is it holding **data the system cannot afford to lose**? If Redis is only a cache, complexity can be reduced by not requiring full key recovery. If Redis holds critical data, you must analyze the limitations of RDB snapshots, AOF, asynchronous replication, and independent backups. Enabling persistence alone is not enough to guarantee zero data loss.

Three concepts must be evaluated separately:

1. **Deployment environment:** VM, single-host container, Kubernetes, or managed service; answers *who manages the infrastructure and process lifecycle?*
2. **Redis topology:** single node, primary–replica with Sentinel, or Redis Cluster; answers *when a node fails, how does the service continue and is data sharded?*
3. **Persistence and recovery:** RDB, AOF, backups, cross-region copies; answers *when data is lost or deleted by mistake, to what point in time can it be restored?*

A VM or container **does not automatically create HA**; having a replica **does not replace backups**; a managed service **does not implicitly meet an RPO of 0**. You must verify the specific configuration of each option.

## 2. Technical and Operational Criteria

Before choosing a platform, write down testable requirements.

| Criterion | Questions to answer | Impact on decision |
|---|---|---|
| Availability | What is the internal SLO/SLA target? If one VM or one AZ is lost, must service continue? | Determines number of failure domains, failover mechanism, and multi-AZ capability |
| Data loss and recovery | What are the **RPO** (maximum acceptable loss of recent data) and **RTO** (how fast recovery must take)? | Determines AOF/RDB, backup schedule, restore testing, and topology |
| Memory and growth | Number of keys, average value size, `used_memory_peak`, TTL, write rate, growth rate? | Choosing RAM capacity, `maxmemory` limit, and headroom level |
| Latency | P95/P99 from application to Redis, peak traffic, application placement? | Must place close to application, measure network path, and control storage latency during persistence |
| Security | Private network requirements, TLS, ACL, secret management, backup encryption, and audit? | Eliminates products or models that do not meet mandatory controls |
| Features and versions | Do you need Redis Cluster, Streams, Lua/functions, extension modules, or special configurations? | Some managed services restrict commands, modules, configuration, or upgrade processes |
| Operational capability | Is there an on-call team to handle alerts, upgrades, failover, and after-hours recovery? | Lack of operations staffing usually favors a managed service |
| Total cost | RAM, replicas, storage, backups, cross-AZ bandwidth, monitoring, labor? | Compare total cost of ownership, not just the price of a single node |

**Sizing example:** a dataset measured at 8 GiB in Redis does not mean you only need an 8 GiB RAM VM. Beyond the data itself, there is key/object overhead, client buffers, replication backlog, memory fragmentation, the operating system, and extra memory usage when the process forks to create an RDB or rewrite the AOF. Run tests with a realistic dataset and write rate, recording `used_memory`, `used_memory_rss`, `used_memory_peak`, and peaks during backups. Keep headroom determined through measurement rather than applying a fixed multiplier to every workload.

## 3. Option A: Redis on Virtual Machines (VMs)

With VMs, the operations team installs Redis and manages the operating system, disks, networking, configuration, patches, monitoring, backups, and upgrade procedures. VMs can be in a private data center or on an IaaS platform.

**Strengths**

- Full control over the operating system, Redis configuration, upgrade schedule, RDB/AOF file locations, and diagnostic tools.
- Easy to integrate with internal regulations, private networks, and existing logging and backup systems.
- Suitable when specific versions, modules, or configurations not supported by managed services are required.

**Engineering costs**

- The operations team is responsible for failure detection, node replacement, security, OS patching, recovery testing, and night-time incident response.
- If there is only one VM, it remains a **single point of failure** regardless of how large the VM is or whether it has durable disks.
- If the VM fails completely, data on local disks may be lost; you must define block storage type, snapshots, backup storage location, and recovery capability in another failure domain.

### 3.1. Single VM, Replica/Sentinel, or Cluster?

- **Standalone:** a single Redis node; easy to understand and inexpensive, suitable for development, small staging, or caches that tolerate downtime. Recovery depends on backups or the ability to repopulate data.
- **Primary–replica + Sentinel:** replication for copies and Sentinel for monitoring and electing a new primary on failure. Sentinel requires enough members/quorum placed across appropriate failure domains. This option supports HA but **does not shard data**, and replication remains asynchronous; some writes near the time of failover may be lost.
- **Redis Cluster:** data is partitioned by hash slots across primaries; can be combined with replicas for failover. Suitable when capacity or throughput must scale across multiple shards, at the cost of higher operational and client complexity. Multi-key commands and transactions in Cluster must adhere to same-hash-slot constraints where applicable.

Do not default to Redis Cluster just to get HA. If capacity and throughput fit within a single primary, a replica/Sentinel model can be simpler. Conversely, adding RAM to a single machine will not solve horizontal scaling indefinitely.

### 3.2. What Must Be Managed When Self-Hosting on VMs

1. Use private subnets and firewalls to restrict connections to the Redis port; never expose port `6379` directly to the Internet.
2. Provision CPU/RAM and disks with appropriate IOPS; monitor swap, memory pressure, disk space, file descriptors, and I/O latency.
3. Configure ACLs, TLS where appropriate, secret rotation, and read permissions on RDB/AOF files. Redis and the OS must be patched following a tested process.
4. Determine `appendonly`, `appendfsync`, `save`, `maxmemory`, and `maxmemory-policy` settings according to the data role; test restores before going to production.
5. Prepare runbooks: unreachable node, AOF write error, disk full, replication drift, failover, or post-upgrade rollback.

VMs are usually reasonable when the organization already has a strong Redis administration team, requires deep control, or has constraints on where data is stored.

## 4. Option B: Redis in Containers

Containers package Redis together with its version and startup configuration, helping reproduce environments across developer machines, CI, staging, and production. However, **containers are a packaging/process runtime mechanism**, not a persistence or HA mechanism.

### 4.1. Running with Docker/Compose

The example below creates a Redis instance for **local or testing environments**. Data is stored on a named volume, the port is bound only to the host's loopback interface, and AOF is enabled to observe behavior after container recreation.

```yaml
services:
  redis:
    image: redis:7.4
    command:
      - redis-server
      - --appendonly
      - "yes"
      - --appendfsync
      - everysec
      - --maxmemory
      - 512mb
      - --maxmemory-policy
      - allkeys-lru
    ports:
      - "127.0.0.1:6379:6379"
    volumes:
      - redis_data:/data
    restart: unless-stopped
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 10s
      timeout: 3s
      retries: 5

volumes:
  redis_data:
```

Start and verify:

```bash
docker compose up -d
docker compose exec redis redis-cli PING
docker compose exec redis redis-cli SET demo:product:42 available EX 300
docker compose exec redis redis-cli TTL demo:product:42
docker compose exec redis redis-cli INFO persistence
```

With this configuration, `allkeys-lru` allows Redis to evict keys when reaching `maxmemory`; that is reasonable for a **reconstructible cache** but requires very careful consideration if Redis holds critical state. `appendfsync everysec` also does not guarantee every write operation survives a crash. Volumes keep data when replacing a container, but do not replace backups if the volume is corrupted or data is deleted by mistake.

The example intentionally omits ACL/TLS configuration because it is only for local development bound to loopback. In real deployments, you need private networking, authentication, transport encryption as required, secret management, and tested image versions/digests. A `PING` healthcheck only proves the process responds; it does not confirm the node holds the primary role or can serve business traffic properly.

### 4.2. Running on Kubernetes

Kubernetes is suitable when an organization already uses an orchestration platform and needs resource management, rollout scheduling, service discovery, and centralized observability. For persistent Redis, a **StatefulSet + PersistentVolumeClaim (PVC)** and appropriate topology are usually required. A standard multi-replica `Deployment` **does not automatically turn into Redis replication or Redis Cluster**; each individual Redis pod will have divergent state if data relationships are not configured.

Key aspects to design:

- **Storage:** PVCs for data that must be retained, with storage classes and IOPS meeting RDB/AOF needs; backups require copies outside the PVC/cluster.
- **Network stability:** service discovery and endpoints suited for primary/replica/Sentinel or Redis Cluster; the Java client must understand the topology discovery mechanism.
- **True HA:** spread pods across nodes/AZs, anti-affinity/topology spread, PodDisruptionBudget, Sentinel quorum or Cluster orchestration; evaluate AZ isolation scenarios.
- **Health probes:** liveness/restarts must not turn transient network glitches into restart loops; readiness must reflect whether the node can serve its intended role.
- **Version changes:** verify restart ordering, replica sync duration, data compatibility, and rollback; do not assume `kubectl scale` equals adding shards.

If an operations team only uses Kubernetes to manage a small Redis cache, the complexity of PVCs, failover, and backups may outweigh the benefits. Kubernetes is better suited when there is already experience operating stateful workloads and clear operational standards.

## 5. Option C: Managed Redis Services

A managed service provides Redis through an infrastructure provider's offering. Depending on the product and tier, the provider may manage servers, node replacements, patching, failover mechanisms, infrastructure monitoring, and part of the backup/restore process.

**Common benefits**

- Reduces the work of provisioning nodes, maintaining the OS, and handling infrastructure incidents.
- Easy to add replicas, choose built-in multi-AZ HA, and integrate with provider monitoring, if supported by the tier.
- Suitable for application teams wanting to focus on key design, TTL, queries, transactions, and application-level resilience.

**What you remain responsible for**

- Data design, `maxmemory`, eviction, TTL, key sizes, hot keys, Java client latency, and cost control.
- Verifying explicitly whether the service tier supports Redis Cluster, multi-AZ replicas, TLS, ACL, required versions/commands/modules, backups, and restores.
- Choosing target RPO/RTO and testing them in practice. The words "managed" or "HA" do not mean writes are never lost.
- Managing access permissions, secrets, private networking, quotas, maintenance windows, alerts, and data export/migration plans.

**Trade-offs:** service rental costs can be higher than raw VMs; some configurations/commands are restricted, there is a risk of vendor lock-in, and cross-AZ/region network or backup fees can be significant. TLS, ACL, import/export capabilities, Redis-compatible engine type, and failover strategies depend on each product. You must verify the documentation and exact service tier being purchased rather than guessing from the product name.

A managed service is often a reasonable default choice for **production systems needing HA** without a dedicated Redis administration team, provided it meets feature, compliance, latency, and budget requirements.

## 6. Comparison Table of the Three Options

| Aspect | Self-managed VM | Container (Docker/Kubernetes) | Managed service |
|---|---|---|---|
| Control | High: OS, process, patches, files, config | High for Redis/image; constrained by host and orchestrator | Per provider interface and features |
| Initial provisioning | Manual or automated installation and setup | Fast once images and pipelines exist; Kubernetes needs cluster infra | Usually fast via console/API/IaC |
| Persistence | Self-managed disks, RDB/AOF, snapshots, and backups | Requires volumes/PVCs and backup workflows | Per supported policy/tier; restore still needs verification |
| HA/failover | Self-assembled replica/Sentinel/Cluster | Self-organized topology or proven operator | May be built-in depending on tier |
| Infrastructure security | Self-managed OS patches, firewall, TLS/ACL, backups | Adds image, secret, node, and orchestration security | Provider handles infra; customer handles access/data |
| Day-to-day operations | Most operational work | Fewer repetitive tasks, but must manage stateful workloads | Least infrastructure work; still must monitor workload |
| Customizability | Broadest | Broad for Redis, depends on cluster/runtime | May restrict commands, modules, configs, or versions |
| Scaling | Resize VMs or self-operate sharding | Convenient infra scaling, still requires Redis Cluster config | Depends on node/cluster types and service limits |
| Costs to account for | VMs, RAM, disks, network, operational labor | Nodes, PVCs, orchestrator, backups, operational labor | Service fees, replicas, backups, network, quotas, and support plans |

Do not choose based solely on "ease of deployment." A single-node Redis starts in seconds but can take hours to recover if backups have never been tested; conversely, a full-featured managed service may exceed the budget for a small testing cache.

## 7. Decision Tree for Choosing a Model

```mermaid
flowchart TD
    A[Classify data and define SLO, RPO, RTO] --> B{Need control over OS, modules, or custom environment?}
    B -- Yes --> C{Already have stable stateful container infrastructure?}
    C -- Yes --> D[Container/Kubernetes with PVC, topology, and backups]
    C -- No --> E[Self-managed VM with topology and backups]
    B -- No --> F{Does managed service meet features, compliance, and budget?}
    F -- Yes --> G[Managed service with suitable HA tier and backups]
    F -- No --> H{Have capability to operate stateful containers?}
    H -- Yes --> D
    H -- No --> E
    D --> I[Test restore, failover, load, and Java application]
    E --> I
    G --> I
```

The tree above only helps **choose where to run**. Afterwards, you must still choose standalone, Sentinel, or Cluster and design persistence accordingly. For example, Redis Cluster on VMs and Redis Cluster in a managed service may share the same key partitioning approach while differing completely in backup, upgrade, and incident response responsibilities.

### 7.1. Four Reference Scenarios

**Scenario 1 — Product information cache:** Java application uses `SET cache:product:42 ... EX 300`; the source of truth is the database. Losing the entire cache and repopulating it as needed is acceptable. A small Redis container or basic managed tier may fit; prioritize memory limits, TTL, eviction, cache stampede protection, and hit-ratio monitoring. Do not enable a multi-shard architecture just because there are many keys if a single node handles the load.

**Scenario 2 — Sessions for a multi-user service:** sessions reside in String/Hash with TTL, and losing Redis causes mass logouts. Consider replica/failover via Sentinel or a managed HA tier, co-locate the application and Redis, design reconnect logic, and define acceptable session loss. Asynchronous replicas increase availability but do not guarantee preserving every write.

**Scenario 3 — Leaderboard using Sorted Set:** `ZADD`/`ZREVRANGE` can have heavy access and require low latency. If scores are durably stored in another system, Redis can rebuild them; if Redis is the sole write store, persistence, backups, and recovery testing are required. If you must shard across a Cluster, identify multi-key operations and related hash slots upfront.

**Scenario 4 — Event processing with Streams:** producers use `XADD`, workers read with consumer groups. Evaluate data durability, duplicates upon reprocessing, `XACK`, pending entries, dead-letter/error event handling, and potential write loss during failover. A managed Redis with suitable AOF/backups or proven self-managed infrastructure can work, but if zero event loss is required, you must evaluate the delivery model and another durable data store; asynchronous Redis replication alone does not guarantee this.

## 8. Persistence, HA, and Backups: Choosing by Business Objective

| Mechanism | Problem solved | Limitations to remember |
|---|---|---|
| RDB snapshot | Point-in-time state snapshot, convenient for certain backup/restore workflows | Writes after the latest snapshot may be lost; snapshot/fork causes I/O and memory pressure |
| AOF | Logs mutating operations for recovery; fsync policy affects durability and latency | Data loss window exists depending on fsync mode and crash scenario; must monitor rewrites, disk space, and write errors |
| Replication | Provides copies, supports reads or failover | Usually asynchronous; accidental deletes or corrupt data still propagate to replicas |
| Sentinel/Redis Cluster | Failure detection, failover orchestration; Cluster also shards data | Does not replace backups; depends on quorum and distribution across failure domains |
| Independent backups and restore tests | Recovery from accidental deletion, data corruption, wide-scale outages | Must test consistency, recovery duration, and backup accessibility |

For example, a requirement of "RPO max 5 minutes, RTO max 20 minutes" must be turned into a test: write a sample keyset, take a backup, simulate primary loss or volume loss, restore into an isolated environment, and measure remaining data along with time until the application operates again. Only measured results show whether the architecture meets the target.

Two easily misunderstood configurations:

- `maxmemory-policy allkeys-lru` is an **eviction** mechanism that allows losing keys when RAM is tight; it is unsuitable if every key must be kept until business logic deletes it.
- `appendonly yes` and AOF `everysec` improve recoverability compared to RAM-only operation, but do not equal RPO of 0. For critical data, combine application architecture, synchronization, backups, and failure testing.

## 9. Step-by-Step Production Deployment

### Step 1: Define Data Roles and Service Requirements

Document key types (cache String/Hash, Set, Sorted Set, Streams), TTLs, key counts, value sizes, read/write workload, peak QPS, target latency, and acceptable data loss. Clearly select the source of truth and how the cache is repopulated.

### Step 2: Choose Topology and Environment

Decide between standalone, replication + Sentinel, or Cluster based on data size, scalability, failure domains, and Java client support. Then choose VM, container, or managed service based on the comparison table and operational constraints. If using a managed service, verify specific HA tier, backups, connection limits, Redis features, and networking.

### Step 3: Design Durability and Security

Define RDB/AOF, fsync policy, backup retention, off-node backups, recovery plan, and drill schedule. Configure private networking, firewalls/security groups, TLS, ACLs, secrets from a secret manager, logging, and least-privilege operational access. Never place Redis passwords in source code, Docker images, logs, or repositories.

### Step 4: Size and Deploy via Infrastructure-as-Code

Use realistic test data to measure peak RAM under peak load and during backups/AOF rewrites. Set `maxmemory`/eviction appropriately for the data role; verify CPU, IOPS, bandwidth, and connection counts. Manage VM/Compose/Kubernetes/IaC configurations with version control to enable reproducible builds and controlled rollbacks.

### Step 5: Java Integration Testing

- With Lettuce or Jedis, use the **client type matching the topology**: standalone, Sentinel-aware, or Cluster-aware. A single endpoint pointing to the current primary does not solve all failover issues.
- Configure timeouts, bounded retries, reconnects, pooling where appropriate, and TLS/ACL. Retrying write operations can duplicate side effects; business logic must account for idempotency.
- When using Redis Cluster, verify multi-key commands, Lua/transactions, and `{...}` hash tags so co-executed keys land in the same slot.
- Test from the application to Redis over a real network, including primary switches, restarts, packet loss, and Redis overload; measure client-side P95/P99.

### Step 6: Run Failure Drills Before Production Traffic

Test at least: node loss, AZ loss if HA is required, container/pod termination, PVC/volume failure, memory exhaustion, disk full, accidental deletion, and backup access failure. Measure RPO/RTO, confirm the app sheds load gracefully when Redis is unavailable, and ensure retry loops do not cause a request storm. Only release to production once critical scenarios have runbooks and acceptable results.

## 10. Monitoring Redis After Deployment

Monitor metrics from **Redis**, **the OS/container**, and **the Java application**; avoid looking only at `PING` or average CPU.

| Metric group | Suggested metrics/commands | Used to detect |
|---|---|---|
| Memory | `INFO memory`: `used_memory`, `used_memory_peak`, `used_memory_rss`; `maxmemory` | Memory peaks, fragmentation, headroom, OOM risk |
| Cache/TTL | `INFO stats`: `keyspace_hits`, `keyspace_misses`, `evicted_keys`, `expired_keys` | Cache efficiency, unexpected evictions, mis-sized TTL or memory |
| Load and connections | `instantaneous_ops_per_sec`, `connected_clients`, `rejected_connections`, `blocked_clients` | Overload, connection exhaustion, blocking commands |
| Persistence | `INFO persistence`: RDB/AOF status, latest duration and errors; system logs | Backup/persistence failures, prolonged rewrites, I/O bottlenecks |
| HA and replication | `INFO replication`, Sentinel status/`CLUSTER INFO` if used | Lagging replicas, broken links, missing cluster slots, or abnormal failover |
| Latency | Client-side P95/P99, `SLOWLOG`, `LATENCY DOCTOR` if available | Hot keys, expensive commands, network, disk, or CPU impact |

Example inspection commands from an environment with appropriate access:

```bash
redis-cli INFO memory
redis-cli INFO persistence
redis-cli INFO replication
redis-cli INFO stats
redis-cli SLOWLOG GET 10
```

In production with ACL/TLS, use the secure connection method configured for clients; avoid printing secrets in shell history. These commands primarily read operational info, but collection frequency and permissions must comply with system policies.

When investigating latency, correlate P99 spikes with CPU throttling, disk latency, fork pauses, reconnects, failovers, and traffic shifts. For caches, track hit ratio alongside primary database load: a drop in hit ratio can overload the origin system even while Redis looks healthy.

## 11. Calculating Total Cost of Ownership (TCO)

Comparing single-server prices often leads to wrong decisions. Mental formula:

`TCO = compute/RAM + storage/backup + networking + monitoring + operations/on-call + downtime risk + service/support fees`

For example: a VM has a low rental price, yet needs three nodes to achieve HA, plus SSDs, backups, and on-call engineers to handle failover. Containers can leverage existing Kubernetes clusters, yet still consume nodes, PVCs, bandwidth, and stateful workload management time. Managed services have higher direct fees while reducing infrastructure toil; in return, they may incur replica, multi-AZ, cross-zone traffic, snapshot, and support tier costs.

For a fair comparison, calculate for the **same usable capacity, same HA/RPO/RTO targets, and same operational horizon**. A standalone Redis on a VM cannot be placed on equal footing in cost with a managed service providing multi-AZ replicas and automated backups while ignoring the difference in resilience.

## 12. Verifiable Architecture Decision Example

Suppose a Java e-commerce system has two workloads:

- **Product page cache:** 5 GiB of data with TTL from 1 to 30 minutes, reconstructible from the database, tolerating cold cache for a few minutes.
- **Login sessions:** 2 GiB, requiring short downtime; mass session loss degrades user experience; RTO and acceptable data loss must be confirmed by system owners.

If the company lacks a dedicated Redis on-call team, a well-grounded starting option is a **managed service** with an HA configuration suited for sessions; the cache can use a separate instance/tier so eviction policies and traffic spikes do not impact sessions. If the company already has standardized stateful Kubernetes with drilled runbooks and backups, containers are also viable. If OS customization or keeping data on private infrastructure is required, VMs may fit better.

The decision record should contain measurable values:

| Item | Decision/evidence example |
|---|---|
| Data | Cache has a rebuild source; sessions are failover-sensitive; isolate risk across the two workloads |
| Environment | Managed HA service for sessions if features, pricing, and constraints are satisfied |
| Topology | Replica/failover per tier; avoid Cluster if one shard handles the load |
| Persistence and backups | Matches approved RPO; restore drill schedule and measured test results |
| Security | Private VPC/subnet, ACL/TLS, secret rotation, least privilege |
| Performance | Java-side P99, key count, `used_memory_peak`, hit ratio, peak traffic |
| Acceptance criteria | Application continues operating across failover; restore meets RPO/RTO; no unexpected evictions |

If testing later reveals sessions fail RPO or overly large Redis keys inflate P99, fix the data storage/recovery architecture and workload before scaling up infrastructure. Moving from a VM to a managed service does not automatically fix poor key design, hot keys, TTLs, or expensive queries.

## 13. Common Mistakes to Avoid

1. **Equating containers with high availability:** containers restart quickly but can still suffer data loss and downtime without PVCs, replica/failover, and backups.
2. **Treating replicas as backups:** replicas normally synchronize accidental deletes, application bugs, and corrupted data.
3. **Believing managed services need no operations:** application teams still must set memory limits, choose policies, configure alerts, manage access, and test recovery.
4. **Enabling eviction for mandatory persistent data:** Redis may evict keys to free RAM according to policy, losing business state.
5. **Ignoring client behavior during failover:** DNS/endpoints may change, connections drop, async writes may be lost, and uncontrolled retries cause cascading failures.
6. **Sizing based on static data volume:** forks during snapshots/rewrites, client buffers, memory fragmentation, and traffic shifts can exceed RAM.
7. **Skipping recovery drills:** having a backup file does not mean it is readable, consistent, or recoverable within committed timelines.

## 14. Pre-Selection Checklist

- [ ] Identified which data is reconstructible, which must be persisted, and the source of truth.
- [ ] P95/P99, availability, RPO, and RTO targets agreed upon with stakeholders.
- [ ] Selected standalone/Sentinel/Cluster topology and verified Java client support.
- [ ] Tested peak load, key growth, eviction, failover, and memory usage during RDB/AOF activity.
- [ ] Configured private networking, appropriate TLS/ACL, secret management, and protected backups.
- [ ] Tested independent restore, measured RPO/RTO, wrote runbooks, and configured alerts.
- [ ] Compared TCO across equivalent HA levels, capacity, and operational duration.
- [ ] Prepared a plan for version upgrades, rollbacks, capacity scaling, and cost tracking.

**Guiding principle:** choose VMs when deep control is needed and operational capability exists; choose containers when a reliable stateful workload platform is already in place; choose managed services when reducing infrastructure burden is the priority and the service meets all requirements. In all cases, verify data durability, failover, and performance through actual testing with the application's Redis workload.
