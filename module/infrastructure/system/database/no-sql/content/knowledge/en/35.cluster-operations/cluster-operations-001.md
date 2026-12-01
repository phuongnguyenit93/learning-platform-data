# Cluster Topology Design and Node Placement Across Failure Domains

In a distributed NoSQL system, **three copies of data** do not automatically mean **surviving the loss of an Availability Zone (AZ)**. If all three replicas reside in the same rack, on the same storage controller, or in the same AZ, a failure in that exact failure domain can still wipe out all read/write capability. Conversely, spreading replicas across multiple AZs can improve fault tolerance, yet **quorum, bandwidth, latency, spare capacity, disk placement, metadata nodes, and failover procedures** can still render the service unavailable after an AZ outage.

This lesson belongs to the **Cluster Operations** chapter of the **Database No SQL** module, focusing on how to design and verify topology: **node counts, shards/partitions, replication factor, voter/metadata roles, placement across failure domains, topology-aware scheduling, N+1/N+AZ capacity, and multi-region disaster recovery**. The examples apply to common NoSQL architectures such as document stores, wide-column databases, key-value stores, search clusters, and managed cloud databases; they do not assume every product shares the exact same replication semantics.

> **Core Principle:** Design your topology starting from **the failures that can occur and the service level you must preserve when those failures happen**, not by picking an arbitrary number of machines and dividing them evenly. Replicas only matter when they exist in appropriate failure domains and possess sufficient data and decision-making authority to serve requests under the published consistency contract.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish between **host, process, VM, node, rack, power domain, storage domain, AZ, region, and provider**.
2. Draw a topology explicitly showing **data nodes, replicas, shards/partitions, leaders/coordinators, voters/metadata nodes, and client routes**.
3. Calculate the fault-tolerance limits of **majority/quorum** under appropriate assumptions; explain why placement determines how many failure domains can be survived.
4. Identify **correlated failures**: multiple nodes going down together due to shared power, network, storage, AZ, or operational configuration.
5. Design **replica placement, anti-affinity, and topology spread** in VM/bare-metal/Kubernetes environments.
6. Calculate **capacity after losing a node or an AZ**, including CPU, RAM, storage, network, and read/write/repair traffic.
7. Distinguish between **data replication**, **metadata/control-plane quorum**, and **client discovery/routing**.
8. Explain the trade-offs among **availability, consistency, latency, RPO, RTO, and cross-AZ/cross-region cost**.
9. Understand product-specific constraints when deploying MongoDB, Cassandra/ScyllaDB, Redis, Elasticsearch/OpenSearch, and managed NoSQL services.
10. Build a **runbook**, design node/AZ loss experiments, and verify quorum, correctness, p99, recovery, and post-failover placement.

## 2. Running Scenario: Order Service Must Survive an AZ Loss

Suppose an Order Service runs on Java and stores Orders in NoSQL. The operations team has the following requirements:

~~~text
Business:
  - Customers can still create and view orders during peak hours.
  - Losing a single server must not cause prolonged unavailability.
  - If an entire AZ is lost, the system must still accept critical writes.
  - Writes acknowledged under the durability contract must not be lost.
  - Recovery time and p99 latency are explicitly defined.

Infrastructure:
  - Cloud Region R has three AZs: A, B, C.
  - Self-managed database cluster or managed equivalent.
  - Java application has replicas spread across all three AZs.
~~~

**The most critical requirement to define precisely**: What does "keep serving during an AZ outage" mean in terms of request success percentage, within what timeframe, at which write concern/consistency level, and with what RTO/RPO? A topology might still have two data copies left yet only allow read-only access; that fails the requirement to **accept critical writes**.

### 2.1. An Incorrect Way to Place Three Replicas

~~~mermaid
flowchart TB
    C["Java Order API"] --> AZA
    subgraph AZA["AZ A"]
      P["Primary / Leader"]
      R1["Replica 1"]
      R2["Replica 2"]
    end
    B["AZ B — empty"]:::faint
    D["AZ C — empty"]:::faint
    classDef faint fill:#f5f5f5,color:#555
~~~

There are three copies, but they **share the AZ A failure domain**. If AZ A goes down, all copies are lost simultaneously.

### 2.2. A Better Placement for a Three-Member Majority Model

~~~mermaid
flowchart TB
    APP["Java application — deployed across zones"]
    subgraph A["AZ A"]
       N1["Node A: replica/voter"]
    end
    subgraph B["AZ B"]
       N2["Node B: replica/voter"]
    end
    subgraph C["AZ C"]
       N3["Node C: replica/voter"]
    end
    APP --> N1
    APP --> N2
    APP --> N3
    N1 <--> N2
    N2 <--> N3
    N1 <--> N3
~~~

With a group of **three voting members** requiring a **2/3 majority**, losing an entire AZ still leaves two voters in the remaining two AZs. **This only establishes that the group still has quorum**; you must also verify that those two nodes have full data/roles/eligibility, sufficient CPU/disk/network capacity, and that clients can actually reach them.

### 2.3. Why "Having Quorum" Alone Is Not Enough

Examples:

- Two voters remain, but one is only a **non-data-bearing witness/arbiter**; the write ACK requirement may fail to be met.
- Two data replicas remain, but the **metadata/cluster-manager quorum** has been lost.
- Quorum remains, but CPU after the AZ loss hits 140%, causing widespread p99 timeouts.
- Storage volumes/attachments share the same storage failure domain and fail together.
- The cluster has sufficient data, but the Java client was only configured with the IP of the dead node.
- The load balancer/API tier resides in the failed AZ, so no requests reach the database.
- A network partition isolates the quorum-holding side from the application, even though quorum exists on paper.

**Topology is an end-to-end system design**, not just a diagram showing three database pods.

## 3. Failure Domain Hierarchy

A **failure domain** is a boundary within which a single common incident can take multiple components offline simultaneously. Failure domains do not always nest cleanly; cross-cutting dependencies exist, such as shared KMS/DNS/IAM or a shared storage control plane.

| Failure domain | Example incident | Placement principle |
| --- | --- | --- |
| Process/container | Crash, OOM, deadlock | Restart/health check; do not treat multiple containers on the same host as independent HA |
| VM/host | Kernel panic, NIC failure, host reboot | Place replicas on different hosts/VMs |
| Rack | Top-of-rack switch, rack power | Place replicas in different racks when on-prem |
| Power/cooling | PDU or cooling segment | Spread across real physical power/cooling domains |
| Storage | SAN controller, storage pool, disk enclosure | Avoid sharing a storage failure domain even across distinct VMs |
| Network segment | Switch, route, firewall, VLAN | Keep replication/client paths free of a shared single point of failure |
| Availability Zone | A regional infrastructure zone is impacted | Place replicas/voters across different AZs |
| Region | Regional control plane, network, or power outage | Multi-region DR/replication if required by the business |
| Cloud/provider | Broader IAM/DNS/provider outage | Multi-provider only when explicitly required and operationally feasible |
| Configuration/deployment | Bad rollout/schema change/bulk script | Staged rollouts, blast-radius controls, immutable backups |
| Security | Compromised credentials/ransomware | Isolated backups/credentials, deletion protections |

### 3.1. Different Hosts, Same AZ

Two different VMs are independent at the host level, **not independent at the AZ level**. If the requirement is to survive an AZ loss, host-level anti-affinity is **necessary but not sufficient**.

### 3.2. Different AZs, Same Region

Multiple AZs within a region reduce the risk of zone-level infrastructure faults, but they do not completely eliminate **regional dependencies**. A region-wide outage, a bad IAM policy, or a simultaneous application rollout can still impact all three AZs.

### 3.3. Different Regions, Same Bad Configuration

A destructive schema migration automatically deployed to all regions is a **correlated logical failure**. Multi-region deployment does not replace backups, staged deployments, least-privilege access controls, and point-in-time recovery.

### 3.4. A Question to Uncover Real Failure Domains

> If you pull the power plug or block the network of a single infrastructure component, **which nodes/roles disappear together?**

Apply this question to power, storage, network, scheduler, DNS, secrets, certificates, cluster-management nodes, and the backup pipeline.

### 3.5. Failure Domains Unintentionally Created by the Scheduler

In Kubernetes, three StatefulSet pods may run on three distinct nodes, yet all three nodes belong to **one AZ** if zone spread/anti-affinity is not enforced and backed by capacity. A storage volume bound to AZ A can also prevent a pod from **being rescheduled** to AZ B after a node loss.

## 4. Topology Fundamentals: Replication and Sharding Are Different

### 4.1. Replication

**Replication** creates multiple copies of the same logical data to increase availability, durability, and sometimes read capacity:

~~~text
Shard S1:
  replica S1-A in AZ A
  replica S1-B in AZ B
  replica S1-C in AZ C
~~~

If only one replica is lost, other copies still exist.

### 4.2. Sharding / Partitioning

**Sharding** splits data across multiple partitions to scale storage/throughput:

~~~text
Orders shard S1: keys hash range 0..33%
Orders shard S2: keys hash range 33..66%
Orders shard S3: keys hash range 66..100%
~~~

Shards S1, S2, and S3 **are not three copies of the same data**. If each shard only has one copy, losing the node holding S2 makes part of the dataset unavailable.

### 4.3. Combining Replication + Sharding

~~~text
Shard S1 -> A, B, C
Shard S2 -> B, C, A
Shard S3 -> C, A, B
~~~

Each shard has three replicas spread across three AZs. You can rotate leader/coordinator placement to distribute load if the engine supports it and it fits the routing/replication protocol.

### 4.4. Roles Are Not Equivalent to Machines

A single physical/virtual node can hold:

- Multiple partition replicas.
- The primary role for shard S1 and a follower role for shard S2.
- A coordinator/query router role.
- A cluster-manager/voter role.
- A CDC/backup agent.

Therefore, evaluating topology requires inspecting the **placement of each replica group and control-plane group**, not merely counting total nodes.

### 4.5. A Replica Is Not a Backup

Replication propagates bad changes as well—such as accidental deletes, corrupted application writes, and ransomware operations—in many designs. Backup/PITR requires an **independent recovery path, retention, and isolated access permissions**.

## 5. Quorum: Where You Place Replicas Matters as Much as How Many You Have

For a **majority voting group** with \(N\) voters requiring more than half:

\[
Q_{\mathrm{majority}} =
\left\lfloor\frac{N}{2}\right\rfloor+1
\]

The number of voters that can be lost while retaining a majority, assuming the remaining voters are reachable and eligible:

\[
F_{\mathrm{voter}}=
N-Q_{\mathrm{majority}}
\]

Examples:

| Voting members \(N\) | Majority \(Q\) | Maximum voters lost while keeping majority |
| ---: | ---: | ---: |
| 1 | 1 | 0 |
| 2 | 2 | 0 |
| 3 | 2 | 1 |
| 4 | 3 | 1 |
| 5 | 3 | 2 |
| 6 | 4 | 2 |
| 7 | 4 | 3 |

**Note:** This table only describes a **majority voting group**, not the complete durability/write-availability model of every NoSQL engine. Data replicas, metadata voters, consistency levels, and protocols may differ.

### 5.1. Why Are Three Voters in Three AZs Useful?

~~~text
AZ A: voter A
AZ B: voter B
AZ C: voter C
~~~

Lose one AZ ⇒ two voters remain ⇒ preserves a 2/3 majority **if both remaining voters can communicate**.

### 5.2. Three Voters Distributed 2–1–0

~~~text
AZ A: voter A1, voter A2
AZ B: voter B1
AZ C: none
~~~

If AZ A is lost ⇒ only voter B1 remains ⇒ no majority. Still three voters, yet **AZ fault tolerance is completely different**.

### 5.3. Four Voters Do Not Automatically Survive Two Member Losses

N=4 requires a majority of 3; losing 2 leaves only 2 ⇒ no quorum. Thus, using an **odd-sized** voting group usually avoids an extra voter that adds no majority fault tolerance. However, the optimal voter count still depends on the product, role constraints, and placement.

### 5.4. Five Voters and AZ Distribution

If 5 voters are distributed A:2, B:2, C:1, losing any **single AZ**:

- Lose A: 3 voters remain ⇒ 3/5 majority.
- Lose B: 3 voters remain ⇒ majority.
- Lose C: 4 voters remain ⇒ majority.

It still survives 1 AZ loss. However, losing A and B simultaneously leaves 1 voter ⇒ no majority. **Do not confuse surviving 2 voter failures with surviving 2 AZ failures**.

### 5.5. Quorum Does Not Mean Sufficient Data

Some systems use a **witness/arbiter** that participates in leader elections without holding a full copy of the data. If data availability or write acknowledgment requires enough data-bearing replicas, having enough votes alone is insufficient. You must evaluate **data quorum and voting quorum simultaneously**.

### 5.6. "Quorum Intersection" Requires Conditions

In a replicated log/consensus model, majority quorums intersect, which helps preserve decision ordering under the protocol. However, in leaderless NoSQL systems, the formula `R + W > RF` does not by itself prove linearizability under all faults or concurrent writes; you must examine engine semantics, conflict resolution, sloppy quorum, hinted handoff, repair, and timestamp ordering.

## 6. Split-Brain and Fencing

**Split-brain** occurs when two groups of members both believe they have the authority to perform primary/leader operations or write to the same resource without sufficiently strong coordination.

### 6.1. An Example Network Partition

~~~text
AZ A      |          AZ B + AZ C
Leader A  |          Follower B, Follower C
          X  network partition
~~~

In a 2/3 majority model, the B+C side can elect a new leader; side A **no longer has a majority** and must not continue committing quorum writes. If the application keeps sending writes to A and A ACKs them as successful, the system can create diverging histories if protocol/fencing does not prevent it.

### 6.2. Fencing Tokens / Terms

Consensus systems typically use a **term/epoch/generation**, lease, and admission rules to prevent an old leader from continuing to write after losing authority. Never manually "force-elect a leader" via node-level configuration flags without safe fencing.

### 6.3. DNS/IP Failover Is Not Fencing

Pointing DNS to the new leader does not stop a client using an existing open connection from writing to the old leader. The system must enforce **write authority at the server/storage/protocol layer**, not just tweak client routing.

### 6.4. Safety and Availability

During a network partition, a system may **refuse writes on the non-quorum side** to protect consistency. That is correct behavior under a strong contract, not a bug where "any surviving node should accept writes."

### 6.5. Multi-Region Split-Brain Is More Complex

Two active-active regions accepting valid concurrent writes during a partition may require **domain conflict resolution/CRDTs/authority routing**, not merely picking the maximum wall-clock timestamp. Business invariants must be defined before allowing every region to accept concurrent writes.

## 7. Illustrative Architecture: Three AZs, Multiple Shards and Replicas

Suppose a cluster has six data nodes: two nodes per AZ. Data is divided into three logical shards, each with **three copies across three AZs**:

~~~text
Region R
┌──────────────────── AZ A ────────────────────┐
│ Node A1: S1 replica, S3 replica             │
│ Node A2: S2 replica                         │
└──────────────────────────────────────────────┘
┌──────────────────── AZ B ────────────────────┐
│ Node B1: S1 replica, S2 replica             │
│ Node B2: S3 replica                         │
└──────────────────────────────────────────────┘
┌──────────────────── AZ C ────────────────────┐
│ Node C1: S1 replica, S3 replica             │
│ Node C2: S2 replica                         │
└──────────────────────────────────────────────┘

Each shard S1/S2/S3 has one replica in each AZ.
~~~

This is a **placement model**, not a ready-made config. Some engines create partition replication automatically by policy; actual shard counts, data volumes, and leader roles may differ widely from this diagram.

### 7.1. Why Must You Map by Individual Shard?

A summary table might report "cluster=6 nodes, replicationFactor=3", yet if shard S2 has all three copies in AZ C, losing C still renders S2 unavailable. **Fault-tolerance verification must inspect the placement of every replication group**, not just count total data nodes.

### 7.2. Distributing Leaders

In leader–follower/sharded systems, you may want:

~~~text
S1 leader -> AZ A
S2 leader -> AZ B
S3 leader -> AZ C
~~~

This reduces the likelihood that all writes must cross through a single AZ, but you must consider **hot keys**, load distribution, client affinity, failover, and which leader placement controls the engine actually supports.

### 7.3. Interpreting Node Count

The diagram above has **six data nodes** and **nine shard copies**. A single node can store multiple shard copies. Nine shard copies do not mean nine machines, nor do they mean the cluster keeps every shard if any three nodes fail: if the three lost nodes happen to hold all copies of one shard, that shard still becomes unavailable.

### 7.4. Data Placement and Metadata Placement Are Independent

Beyond data shards, many engines have:

- Cluster-manager/control-plane voting members.
- Configuration servers.
- Schema/catalog metadata.
- Router/coordinator services.
- Service discovery.

If the metadata quorum sits only in AZ A while data replicas span all three AZs, losing AZ A can still **halt topology changes, shard routing, or certain operations**. Always diagram the control plane as a distinct group requiring its own protection.

## 8. N+1 and N+AZ Capacity: Surviving Is Not Enough to Serve Well

**N+1 capacity**: the system can continue meeting its SLO after losing one defined unit of capacity, typically one node. **N+AZ capacity**: sufficient resources remain after losing all nodes/resources in the largest AZ that the workload could depend on.

### 8.1. A Starting Formula

Suppose there are \(N\) uniform nodes, each with useful capacity \(C\), and the workload demands total \(W\). When \(F\) nodes are lost:

\[
\mathrm{utilizationAfterFailure}
\approx \frac{W}{(N-F)\,C}
\]

In normal operation:

\[
\mathrm{utilizationNormal}\approx\frac{W}{N\,C}
\]

Combining them:

\[
u_{\mathrm{after}}\approx
u_{\mathrm{normal}}\cdot\frac{N}{N-F}
\]

**This assumes an idealized even load distribution.** With hot shards, pinned leaders, per-partition throughput caps, and extra replication work after failover, real-world pressure can be higher.

### 8.2. Example: Six Nodes, Losing One Two-Node AZ

~~~text
3 AZ: A, B, C
2 data nodes per AZ
Total nodes N=6
Worst single-AZ loss F=2
~~~

If average normal utilization is 55%:

\[
u_{\mathrm{after}}\approx
55\%\times\frac{6}{4}=82{,}5\%
\]

An average of 82.5% may leave insufficient headroom for bursts, rebuilding, compaction, and quorum overhead. If you want post-failure utilization **not to exceed 70%** in this model:

\[
u_{\mathrm{normal}}\le
70\%\times\frac{4}{6}
\approx46{,}7\%
\]

This is a **back-of-the-envelope calculation**, not a rule that every engine must run below 46.7% CPU. Load may not redistribute uniformly; you must test against throughput/latency SLOs, per-shard metrics, and I/O/memory bottlenecks.

### 8.3. Sizing Must Track Each Constraining Resource

Evaluate separately:

| Resource | Question after AZ loss |
| --- | --- |
| CPU | Can remaining nodes handle increased reads/writes, replication, and compaction? |
| RAM/cache | Does the working set get squeezed, driving up cache misses? |
| Network | Are cross-AZ links/egress, client routing, and replication saturated? |
| Disk IOPS | How much do quorum writes, random reads, and rebalancing increase? |
| Disk throughput | Do rebuild/snapshot operations consume all available bandwidth? |
| Storage free | Is there space to rebuild replicas/SSTables? |
| Connection limits | Do clients shifting to surviving nodes exceed max connections? |
| Metadata quorum | Do remaining nodes have enough voters/roles to coordinate? |
| Application | Can remaining API pods serve the traffic? |

A cluster with spare CPU but zero free storage during a rebuild still fails resilience requirements.

### 8.4. N+1 Node Differs from Losing an AZ

If a 3-AZ cluster has 10 nodes placed 8 in AZ A, 1 in B, and 1 in C, losing a single node is mild; losing AZ A wipes out 80% of capacity. **Size for the AZ with the largest blast radius**, not just a single node.

### 8.5. Data Capacity and Replication Factor

If logical live data is \(D\) and replication factor is \(RF\), raw replicated data payload is approximately:

\[
D_{\mathrm{raw}}\approx D\times RF
\]

This accounts only for **copies**, excluding indexes, WAL, tombstones, compaction workspace, compression variability, backups, temporary snapshots, replication logs, and metadata.

For example, 10 TiB of logical data at RF=3 requires roughly **30 TiB of raw replica payload** before overhead. Capacity allocation **per AZ and per node** also governs fault tolerance. Never put all 30 TiB on one storage pool and assume you are protected against a pool failure.

### 8.6. During an AZ Outage, Should You Immediately Restore RF?

Suppose a shard has one copy in each of AZ A/B/C, and AZ A goes down. B/C still hold two copies:

- Some systems keep serving reads/writes per their quorum/consistency contract.
- Creating a **third copy in B or C** may colocate copies in the same failure domain without restoring AZ diversity.
- Waiting for AZ A to return leaves RF temporarily below target, increasing risk if another failure occurs.
- If the cluster has an AZ D or a cross-region failover plan, you must evaluate network/placement/consistency.

Never assume a replica operator automatically rebuilds to the original RF while preserving all failure-domain guarantees.

## 9. Data Loss, Durability, Availability: Three Separate Problems

### 9.1. Availability

Does the system respond to operations within the defined deadline/SLO after a failure?

### 9.2. Durability / RPO

Which writes already ACKed by the source—and at what level—can be lost after a failure?

### 9.3. Consistency

While operational, which causal/ordering/transactional contract do reads and writes satisfy?

A topology can be **available yet eventual/stale**, or **preserve consistency by rejecting writes** when quorum is lost. Never use the phrase "highly available" vaguely without specifying behavior for critical reads and writes.

### 9.4. RPO and RTO

- **Recovery Point Objective (RPO):** Maximum acceptable data loss, typically expressed in time or committed business operations.
- **Recovery Time Objective (RTO):** Time required to restore service to a defined operational level.

RPO=0 for acknowledged critical writes is a demanding requirement that depends on the replication/durability protocol and failure model; ordinary **asynchronous** multi-region replication does not automatically provide RPO=0 if the entire source region is lost.

### 9.5. RTO Differs from Failover Detection Time

If a node loss is detected in 5 seconds, but election takes 15 seconds, Java driver reconnection takes 10 seconds, and data catch-up takes 2 minutes, **user-visible RTO is not 5 seconds**. Measure end-to-end from outage start to stable, correct operations.

### 9.6. Availability and Quorum During an Outage

A majority-based cluster that loses quorum may allow certain reads from snapshot/local state depending on configuration, while rejecting leader writes. That may still uphold the safety contract; operations must design **error modes, client fallbacks, and runbooks** instead of forcing writes to proceed.

## 10. Reference Topologies and Trade-Offs

### 10.1. Single Node, Single AZ

~~~text
AZ A: data node + app
~~~

Pros: simple, low cost. Cons: host/AZ outage causes downtime; suitable only for learning, development, or workloads that explicitly accept the risk.

### 10.2. Two Nodes, Two AZs

~~~text
AZ A: data/voter A
AZ B: data/voter B
~~~

With a **majority of 2**, 2/2 are required; losing one node loses quorum. Some products use a witness/arbiter or different failover modes, but that does not automatically guarantee data-bearing quorum/durability.

**Never treat 2 replicas as automatic high availability for consistent writes.**

### 10.3. Three Voting Data Nodes, Three AZs

~~~text
AZ A: A
AZ B: B
AZ C: C
~~~

Well-suited for analyzing 2/3 majority and single-AZ fault tolerance. However, throughput, storage, and recovery policies must still be measured. A data-heavy cluster may need more than three machines and per-shard placements.

### 10.4. Multiple Data Nodes, Multiple Nodes per AZ

~~~text
AZ A: A1 A2 A3
AZ B: B1 B2 B3
AZ C: C1 C2 C3
~~~

Uses replication-aware partitioning so every shard has replicas in different AZs, while **spreading leaders, hot partitions, and capacity**. Simply adding nodes does not guarantee correct placement if the scheduler/engine can still place multiple copies in the same AZ.

### 10.5. Two Regions, Active–Passive

~~~mermaid
flowchart LR
    APP["Java app"] --> RA["Region A — active cluster"]
    RA -->|asynchronous DR replication| RB["Region B — standby"]
    RB --> REC["Region failover after policy check"]
~~~

Pros: provides a DR/region-failure plan with normal reads/writes anchored to a single authority. Trade-offs: asynchronous replication has **RPO > 0 across certain failure windows**, and failover requires fencing plus standby state verification.

### 10.6. Two Regions, Active–Active

~~~text
Region A accepts writes <---- cross-region replication ----> Region B accepts writes
~~~

Pros: low latency close to users and ability to serve writes in multiple regions. Trade-offs: concurrent writes/conflicts, duplicate business actions, failover/routing complexity, cross-region egress, and complex semantics. **Do not treat active-active as a "config-only upgrade" from active-passive.**

### 10.7. Three-Region Quorum / Witness Arrangement

A topology with two data regions and a third region for voting/witness can resolve certain election ambiguities, depending on the engine. However:

- A witness stores no data copy.
- Losing one data region may leave insufficient data quorum for writes.
- Cross-region round trips increase write latency.
- Putting multiple voters in one region can create fault-domain imbalance.

You must analyze **both vote quorum and data quorum** for every failure case, rather than just drawing three dots on a map.

## 11. Cross-AZ / Cross-Region Latency and Cost

Synchronous replication or quorum acknowledgment may require **at least one or more round trips** between replicas. Latency is governed by the **critical quorum path**, not just latency to the nearest node.

### 11.1. Logical Latency Example

~~~text
Client -> leader: 3 ms
Leader -> replica same AZ: 1 ms
Leader -> replica other AZ: 3 ms
Leader -> replica other region: 75 ms
~~~

If a write ACK requires a remote-region vote/replica on the critical path, p99 can rise dramatically compared to a same-region quorum. These numbers are illustrative only; actual network paths and protocols vary.

### 11.2. Do Not Trade Away Consistency for Pretty Benchmarks

Lowering write concern from majority/durable to one/async can lower latency, but it alters **the risk of losing acknowledged writes**. That is a product/data contract decision, not a harmless CPU tuning knob.

### 11.3. Calculate Egress

If the source emits 50 MiB/s of logical writes that must be replicated to two remote replicas, raw replication payload traffic can reach hundreds of MiB/s once protocol overhead, indexing/compaction/tracing, and topology routing are included. Cloud providers may charge for cross-AZ/cross-region data transfer. Measure **actual replication bytes, ACK paths, and egress charges**, not only logical application bytes.

### 11.4. Read Locality and Caching

A Java application in AZ A reading from a replica in AZ C can incur extra RTT; conversely, a load balancer routing to a stale follower based on a nearest-node policy trades off freshness. In practice, combine **replica eligibility, source consistency, and network proximity** instead of pinning all reads to a single node.

### 11.5. Region Failover Differs from AZ Failover

AZ failover usually happens within the same region via internal cluster mechanisms. Region failover can involve DNS, global load balancing, data replication modes, regional identities, application endpoint changes, and RPO verification procedures. Never apply the same default RTO/RPO assumptions to both.

## 12. MongoDB: Replica Sets, Shard Placement, and Config Servers

MongoDB uses **replica sets** and, when sharded, **shards that are replica sets**, **config servers**, and **mongos routers** under its supported deployment model.

### 12.1. Three Data-Bearing Member Replica Set

An illustrative topology:

~~~text
AZ A: mongod member A (voting, data-bearing)
AZ B: mongod member B (voting, data-bearing)
AZ C: mongod member C (voting, data-bearing)
~~~

A replica set with three voting members needs a 2/3 majority to elect a primary. If one AZ is lost, the remaining two members can maintain election quorum **provided they are voting-eligible, have valid data/priority, and remain connected**.

### 12.2. Election Quorum Does Not Equal Durable Data Quorum

MongoDB features **write concern**, journaling/durability, and majority commit semantics. If one member is an **arbiter**, that member can vote but **holds no data copy**. A `primary + secondary + arbiter` layout is not equivalent to three full data replicas when a data-bearing member goes down.

To satisfy acknowledged writes under a durability contract, inspect the **number of data-bearing members available to receive/ack writes**, not just the voter count.

### 12.3. Secondary Read Preference

If the Java client reads from a secondary, replica placement affects:

- RTT/locality.
- Replication freshness.
- Post-election/recovery eligibility.
- Read concern and session semantics.

A secondary in the AZ nearest the app can return fast reads yet **lag behind**; topology must align with read policy and metrics.

### 12.4. Sharded MongoDB: Placement per Shard

~~~text
MongoDB sharded cluster:
  Shard S1 replica set: A, B, C
  Shard S2 replica set: B, C, A
  Shard S3 replica set: C, A, B

  Config server replica set: A, B, C
  mongos routers:           A, B, C
~~~

If data shards are spread across zones but the **config server replica set** resides only in AZ A, the topology still has a failure-domain weakness. Routers must also have service discovery/load balancing and sufficient placement to survive an AZ failure.

### 12.5. Zone Sharding Is Not Replica-AZ Placement

MongoDB sharding has a **zones** concept for pinning data ranges/shards per placement rules. Do not equate a "MongoDB zone" with a "cloud Availability Zone": one is a shard-tagging/placement rule, the other is physical fault-domain infrastructure. You must verify the physical location of every shard replica set member and config server member.

### 12.6. Priority / Hidden / Delayed Members

Some replica set members may be configured with low/zero election priority, or marked hidden or delayed. Do not count a "live" member as a **primary candidate** if it is not eligible for election; delayed members also serve a recovery role distinct from synchronous serving replicas.

### 12.7. When an AZ Is Lost

Check:

1. Was the primary in the lost AZ?
2. Does a voting majority remain?
3. Do remaining data-bearing members satisfy the write concern?
4. Are the config server majority and routers available?
5. Does the Java driver discover/reselect the new primary?
6. Are secondary reads routing to a member that has not caught up?
7. Is remaining disk/network capacity enough for queries and replication?
8. When the AZ returns, how much I/O and time will resync/rollback require?

### 12.8. Do Not Assume "Primary Down = Entire Cluster Down"

If a majority and an eligible secondary remain, an election can promote a new primary. However, during the failover window there will be **transient read/write errors/timeouts**; the API must implement timeouts, bounded retries, and idempotency/unknown-outcome handling for writes.

## 13. Cassandra / ScyllaDB: Replication by Datacenter / Rack / Token Range

Cassandra/ScyllaDB uses **peer-to-peer/token-range replication** with its own topology and consistency levels, rather than a single cluster-wide leader like a simple replica set.

### 13.1. Datacenter and Rack Awareness

A Cassandra architecture is commonly described as:

~~~text
Datacenter DC1 (Cloud Region R):
  Rack/AZ A: N1, N2
  Rack/AZ B: N3, N4
  Rack/AZ C: N5, N6
~~~

A cloud-aware snitch/rack configuration is used to define the DC/rack mapping that the replication strategy relies on. **Ensure rack labels match real failure domains**—never assign every node to `rack1` when VMs span three AZs.

### 13.2. NetworkTopologyStrategy and RF per DC

In supported versions, conceptual CQL looks like:

~~~cql
CREATE KEYSPACE orders
WITH replication = {
  'class': 'NetworkTopologyStrategy',
  'DC1': 3
};
~~~

RF=3 in DC1 means every token range/partition has three replicas **within DC1 per the strategy**, not that the whole cluster only has three nodes. Rack-aware placement aims to distribute copies across racks when the topology supports it.

### 13.3. What If Three Racks Exist Physically, But Mapping Is Wrong?

If physical AZs A/B/C exist yet all rack labels are configured as `rack1`, the replication strategy lacks accurate information to prioritize cross-AZ placement. Measure/inspect actual token-range placements to verify fault isolation.

### 13.4. `LOCAL_QUORUM` Depends on Understanding RF per DC

With RF=3 in a DC, `LOCAL_QUORUM` corresponds to a local majority of replicas for operations in that DC per contract. When one AZ holding a single copy of a partition is lost, two local copies can remain, **provided network and resources are sufficient**. With different per-DC RFs, the quorum count changes.

### 13.5. Do Not Automatically Read `QUORUM` as Absolute Strength

Quorum read/write intersection provides strong guarantees under many conditions, yet timing, hinted handoff, repair, concurrent writes/timestamps, and product semantics still matter. Never turn "has quorum" into a blanket claim of transactional linearizability for every workload.

### 13.6. Coordinator Routing in Java

The Java driver can select a coordinator using datacenter locality and a token-aware policy, while replicas enforce read/write consistency. Placing the application near the local DC generally reduces latency; **driver configuration must use the exact DC name advertised by the cluster**.

### 13.7. Seed Nodes Are Not Database Masters

Seed nodes support discovery/gossip/bootstrap per engine mechanics; they are not single leaders or authorities for reads/writes. Still, if all seed endpoints sit in one AZ, **restarts/scaling/discovery while that AZ is down** can become difficult even if the existing cluster keeps serving. Spread seed/discovery endpoints appropriately.

### 13.8. Bootstrap / Decommission and Token Movement

Adding nodes or changing rack/placement can require streaming large token ranges, increasing disk/network/compaction pressure. When scaling, check:

- Current token ownership.
- Expected replica placement.
- Data movement bytes.
- Network egress.
- Free disk space.
- Repair/cleanup requirements.
- Application consistency SLO.

Never arbitrarily change rack/DC labels on a live node assuming the engine will safely relocate all replicas; follow the product's topology migration procedure.

### 13.9. Multi-Region Cassandra

Example per-DC replication:

~~~cql
CREATE KEYSPACE orders_global
WITH replication = {
  'class': 'NetworkTopologyStrategy',
  'DC1': 3,
  'DC2': 3
};
~~~

`LOCAL_QUORUM` in each region scopes to the local RF, while remote replication introduces latency and conflict semantics. A multi-DC design supports locality/DR, but **is not automatically synchronous cross-region RPO=0** across all failures. Choose the CL according to the operation's contract.

### 13.10. Repair and Topology

Short-term replica availability does not guarantee data has fully converged after a prolonged outage. You need repair/anti-entropy, TTL/tombstone retention policies, and consistency verification. An AZ outage lasting longer than retention windows may require special recovery procedures.

## 14. Redis: Primary/Replica, Sentinel, and Redis Cluster

Redis deployments follow **distinct** models; never just say "a 3-node Redis cluster" without clarifying which model:

- One primary and replicas, without automated failover.
- Sentinel-assisted monitoring/failover.
- Redis Cluster sharded by hash slots with primaries and replicas.
- A managed Redis-compatible service with its own topology/semantics.

### 14.1. Redis Primary and Replica

~~~text
AZ A: primary P
AZ B: replica R1
AZ C: replica R2
~~~

Redis replication is normally **asynchronous**. When the primary dies, replica promotion can happen depending on the HA mechanism, but **the most recently acknowledged writes may not have reached the promoted replica** within the failure window. This matters directly for RPO and business correctness.

### 14.2. Sentinel Quorum

Redis Sentinel has its own monitoring/failover election/quorum semantics. Spreading Sentinels across three AZs reduces correlated failure risk. However, **Sentinel quorum does not mean data has been synchronously majority-persisted**. Verify all of the following:

- Sentinel availability/votes.
- Primary/replica links.
- Replication offset/backlog.
- Promotion eligibility.
- Client failover discovery.

### 14.3. Redis Cluster and Hash Slots

Redis Cluster partitions data by hash slots, with primary nodes owning slot ranges; each primary's replicas must sit in a **different AZ from its primary** if the goal is surviving an AZ failure.

~~~text
AZ A: Primary P1, Replica of P2, Replica of P3
AZ B: Primary P2, Replica of P1, Replica of P3
AZ C: Primary P3, Replica of P1, Replica of P2
~~~

This is a logical placement model. Depending on memory capacity, you may need more machines so a single host does not pack too many processes and become a correlated failure domain.

### 14.4. One Replica per Primary Does Not Guarantee Surviving an AZ Loss

If both the primary and replica for P1 are in AZ A, losing AZ A makes P1's slot ranges unavailable even while other primaries stay online.

### 14.5. Redis Cluster Failover and Majority

Cluster failover uses a protocol/majority based on master nodes and eligibility, which **is not identical to per-shard Raft majority**. Check the exact version and cluster configuration; do not mechanically apply a 2/3-per-shard formula.

### 14.6. `WAIT` and Write Safety

Redis provides mechanisms to wait for replicas to acknowledge offsets; this can reduce replication-delay exposure, yet **does not turn all Redis replication into a distributed strongly-consistent transaction**. For critical data, design durability/idempotency/source-of-truth around the product contract rather than relying on Redis cache replication as the sole ledger if inappropriate.

### 14.7. RAM Sizing After Failover

When a primary dies, its replica can be promoted, and read/write traffic shifts to the new node. If a single node acts as primary for one shard while hosting replicas for others, memory/CPU/network can become overloaded. Placement must size for **post-failover role capacity**, not just steady state.

### 14.8. Client Discovery

Java Lettuce/Jedis/Sentinel/Cluster clients need a distributed list of seeds/discovery endpoints. Never hard-code a dead primary IP or a single Sentinel in AZ A. Verify appropriate driver version, connection lifetimes, and topology refresh intervals.

## 15. Elasticsearch / OpenSearch: Shard Copies, Awareness, and Cluster Manager

Elasticsearch/OpenSearch splits indices into **primary shards and replica shards**, and maintains a group of **master-eligible/cluster-manager-eligible nodes** (terminology varies by product/version).

### 15.1. Data Shard Allocation

A shard with a primary + two replicas:

~~~text
Shard S:
  primary in AZ A
  replica 1 in AZ B
  replica 2 in AZ C
~~~

If one AZ is lost, two shard copies remain. However, the cluster still needs **allocation/health**, sufficient disk/CPU on remaining nodes, and a cluster-manager quorum to handle node removal/relocation.

### 15.2. Allocation Awareness

Features like **shard allocation awareness / forced awareness** can use zone attributes to guide copy placement across failure domains per the engine. Verify:

- Node attributes reflect real AZs.
- Primary/replica distribution rules.
- Behavior when an AZ is lost.
- Whether extra replicas get placed in the same remaining AZ.
- Disk watermarks and relocation limits.

Forced awareness can prevent piling replicas into a remaining failure domain while an AZ is absent, at the trade-off of leaving shards under-replicated/unassigned per policy. Understand that trade-off before enabling it.

### 15.3. Control-Plane / Quorum Nodes

If cluster manager/voter nodes sit only in AZ A, losing A can block cluster state updates even when data shard copies exist in B/C. Placing eligible control-plane nodes across three AZs generally avoids failure-domain concentration.

### 15.4. Do Not Confuse Shard Replicas with a Search Cache

Having two shard copies does not guarantee a search query sees the latest document if indexing refresh has not occurred. Topology and freshness require dedicated metrics:

- Shard health/assignment.
- Replication/recovery progress.
- Index refresh delay.
- Query latency/queue.
- Read routing/caches.

### 15.5. Disk Watermarks and Recovery

After an AZ loss, remaining nodes can hit **disk watermarks**, blocking relocation/replica allocation. Sizing capacity and temporary overhead matters just as much as shard counts.

### 15.6. Shards Too Small / Too Many

An index with thousands of tiny shards can inflate heap/metadata/coordinator overhead; too few huge shards can prolong recovery and create hotspots. Choose shard sizing and replica counts based on workload, disk, recovery objectives, and vendor constraints—not just to put "one shard per AZ."

### 15.7. Query Availability After an AZ Loss

Even when primary/replica copies remain to serve requests, p99 can spike due to:

- Read QPS concentrating on fewer copies.
- Search threadpool queues/rejections.
- Rebalancing/segment recovery.
- Cold caches.
- Cross-AZ data transfer.

You must load-test **degraded mode**, not simply observe `yellow/green` cluster state and assume the SLO holds.

## 16. DynamoDB, Cosmos DB, and Managed NoSQL: Service-Managed Topology

With **managed NoSQL services**, you typically **do not directly control individual storage replicas, pods, or racks**. The provider manages replication/placement within a Region or across AZs under its service contract; the application must still design **region choice, partition keys, request routing, quotas, durability, regional DR, and multi-region consistency**.

### 16.1. DynamoDB Within a Single Region

Users configure tables, capacity modes, partition keys, indexes, APIs, and consistency options; the service manages much of the underlying infrastructure. You do not manually spin up three VMs in three AZs to act as replicas for a DynamoDB table.

Decisions the application/team still owns:

- Region hosting the table.
- Partition-key distribution / hot partitions.
- Global Secondary Index design.
- Strong vs eventual read options per API call.
- SDK region endpoints and retry budgets.
- Backups/PITR and regional recovery needs.
- Multi-region Global Tables when appropriate.

### 16.2. Global Tables Are Not a "Fourth AZ"

Global Tables replicate across **Regions** under the chosen mode/contract. This addresses a fault domain larger than an AZ, while introducing:

- Replication lag or consistency constraints.
- Region-specific routing.
- Concurrent write conflict semantics in applicable modes.
- Egress/capacity cost.
- Global failover workflows.

Do not assume every Global Table mode provides identical consistency or RPO/RTO. Choose based on requirements and documentation for the specific service version deployed.

### 16.3. Azure Cosmos DB for NoSQL

Cosmos DB exposes **Regions, availability zones (where supported/configured), consistency levels, partition keys, and multi-region write/replication**. Check:

- Account region configuration.
- Zone redundancy availability/settings in the Region.
- Single-region vs multi-region writes.
- Consistency mode and session tokens.
- Region failover priority/routing.
- RU/s and per-logical-partition hotness.

If you enable multiple regions yet the application client hard-codes one regional endpoint or lacks session/consistency handling, user-visible RTO or freshness may miss targets.

### 16.4. Cloud Vendor Guarantees Have Scope

A service may commit to AZ fault tolerance for the **data plane**, while a control-plane outage can still disrupt administrative operations. Backup SLA/durability also differs from read/write availability. In architecture decisions, cite the exact **product/mode/region/replication scope and RPO/RTO assumptions** rather than extrapolating from "multi-AZ" marketing.

### 16.5. Managed DBs Do Not Eliminate Hot Partitions

Even when the provider manages replicas well, a partition key receiving 90% of writes can still hit per-partition/throughput limits. Your topology plan must cover **logical partition distribution**, not just physical/regional placement.

### 16.6. External Dependencies

Managed NoSQL services may depend on:

- IAM / service principals.
- VPC endpoints / private links.
- Encryption keys / KMS.
- DNS.
- Network egress / gateways.
- Quotas and organization policies.

If all application pods span AZs yet DB traffic routes through **a single NAT gateway/endpoint** in AZ A, the system still has a correlated failure. External components belong on the **fault-domain map** as well.

## 17. Kubernetes: The Scheduler Does Not Automatically Understand Database HA Goals

Kubernetes manages pods/volumes/placement, yet **pod placement** may not equate to **replica data placement** if an operator does not manage membership and replication properly.

### 17.1. Node Labels Must Be Accurate

In modern Kubernetes, standard well-known topology labels typically include:

~~~text
topology.kubernetes.io/region
topology.kubernetes.io/zone
kubernetes.io/hostname
~~~

Verify that the cloud provider / node bootstrap populates these labels accurately. Never use node or pod names as a proxy for AZ if naming can change.

### 17.2. Pod Anti-Affinity by Hostname

A policy can prevent placing two database pods on the same Kubernetes node:

~~~yaml
affinity:
  podAntiAffinity:
    requiredDuringSchedulingIgnoredDuringExecution:
      - labelSelector:
          matchLabels:
            app: nosql-db
        topologyKey: kubernetes.io/hostname
~~~

This is an **illustrative PodSpec snippet**. With the same `app=nosql-db`, this rule spreads the pod group, yet **has no awareness of whether pods are replicas of the same shard or different shards**. Choose labels/selectors according to operator/data-placement goals to avoid over-constraining the cluster.

### 17.3. Anti-Affinity by AZ

If there are exactly three pods needing one pod per AZ:

~~~yaml
affinity:
  podAntiAffinity:
    requiredDuringSchedulingIgnoredDuringExecution:
      - labelSelector:
          matchLabels:
            app: orders-metadata-voter
        topologyKey: topology.kubernetes.io/zone
~~~

With three AZs and matching pods, this rule forces each voter into a different AZ. **If only two AZs exist or capacity is lacking, the third pod stays Pending**, which may be the right choice to avoid violating fault-domain guarantees, but requires capacity and rollout planning.

### 17.4. Topology Spread Constraints

Example to minimize uneven spread across a pod group:

~~~yaml
topologySpreadConstraints:
  - maxSkew: 1
    topologyKey: topology.kubernetes.io/zone
    whenUnsatisfiable: DoNotSchedule
    labelSelector:
      matchLabels:
        app: orders-db
~~~

`maxSkew: 1` balances pod counts across eligible topology domains per scheduler/version semantics. However, it **does not guarantee that two replicas of each partition reside in different AZs** when a database operator manages multiple logical shard groups. Database replica placement must be coordinated at the engine level.

### 17.5. `ScheduleAnyway` vs `DoNotSchedule`

- `DoNotSchedule`: Enforces the constraint; pods may remain Pending if no valid placement exists.
- `ScheduleAnyway`: Attempts to balance, yet can still schedule unevenly due to other scheduling priorities.

If the SLO strictly requires separating voters across AZs, a soft preference may be insufficient. If an AZ outage lasts a long time, a hard constraint can block replacement pods from starting; you need a runbook for unsatisfiable conditions and an explicit decision on which priority wins.

### 17.6. StatefulSet and Stable Identity

StatefulSets provide stable pod/volume identities for running stateful applications. However:

- Stable pod names do not guarantee placement remains in the right AZ.
- Running a StatefulSet does not automatically create data replication.
- Rolling update order does not replace DB membership/drain rules.
- A PVC can be bound to a specific zone and unable to migrate.

A database operator that understands engine topology and membership may be necessary over a hand-rolled StatefulSet.

### 17.7. Persistent Volumes and Topology

Many block volumes are provisioned per AZ. If a volume is in AZ A, a pod attached to that volume **cannot simply reschedule to AZ B** when A fails, unless the storage layer supports cross-zone migration/attachment per its contract.

This is fundamental: **durability lives in replicated data copies across zones**, not in expecting Kubernetes to move an AZ-local disk to another AZ when an entire AZ fails.

### 17.8. `WaitForFirstConsumer`

With an appropriate StorageClass, `volumeBindingMode: WaitForFirstConsumer` ensures the volume is provisioned to match the pod's scheduled placement, reducing the risk of binding a volume to a zone before the scheduler decides. Do not modify a production StorageClass without understanding the CSI driver, reclaim policy, and storage topology.

Illustrative example:

~~~yaml
apiVersion: storage.k8s.io/v1
kind: StorageClass
metadata:
  name: zone-aware-storage-example
provisioner: example.csi.driver
volumeBindingMode: WaitForFirstConsumer
reclaimPolicy: Retain
allowVolumeExpansion: true
~~~

`example.csi.driver` is a placeholder, not a runnable provisioner. `Retain` and expansion policies must be chosen according to your data lifecycle and operational procedures.

### 17.9. PodDisruptionBudget Does Not Prevent AZ Outages

A PodDisruptionBudget (PDB) regulates **voluntary disruptions** through the Eviction API per policy, such as drains/upgrades. It **does not prevent involuntary failures** like node crashes or AZ outages, nor does it guarantee replication quorum after a disaster.

An example PDB:

~~~yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: orders-voters-pdb
spec:
  minAvailable: 2
  selector:
    matchLabels:
      app: orders-metadata-voter
~~~

This only makes sense if the group has three pods and must retain two eligible members **as observable by Kubernetes**. A PDB does not know whether a node holds the latest data, whether a replica has caught up, or whether a leader has been elected. Never substitute a PDB for database-specific safe draining.

### 17.10. Hard Constraints and Rollout Deadlock

Suppose there are three database pods across three AZs with hard zone anti-affinity, and one pod is lost due to an AZ A outage. If the scheduler still requires the replacement to sit in an AZ different from the surviving pods, the new pod cannot start while AZ A is down. **Never blindly remove anti-affinity to force two copies into the same AZ** without evaluating the risk to failure-domain diversity and write safety.

### 17.11. Rolling Deployments Do Not Equal Database Rolling Upgrades

An application Deployment can roll out via `maxUnavailable`, whereas a database may require:

- Stepping down the leader before restart.
- Draining connections.
- Waiting for replica catch-up.
- Quorum and cluster-manager health checks.
- Version compatibility/upgrade paths.
- Upgrading one member at a time.
- Fencing against stale leaders.

Running `kubectl rollout restart statefulset` does not verify that any of those steps happen safely.

### 17.12. Node Autoscaling and Placement Drift

Cluster Autoscaler or node pool changes can spin up new nodes outside the expected AZ, or leave pods unschedulable due to pinned PVCs. Check:

- Node groups span multiple AZs.
- Minimum capacity per AZ.
- Accurate node taints/tolerations.
- StorageClass zone affinity.
- Pod topology constraints.
- Operator replica placement after rescheduling.
- Quorum/availability during scale-down.

## 18. Kubernetes: Illustrative Manifest for Metadata Voters

Suppose there is a group of **three metadata-voter pods** across three AZs and an operator handles membership initialization. Partial PodSpec (not a complete Kubernetes manifest):

~~~yaml
metadata:
  labels:
    app: orders-metadata-voter
spec:
  affinity:
    podAntiAffinity:
      requiredDuringSchedulingIgnoredDuringExecution:
        - labelSelector:
            matchLabels:
              app: orders-metadata-voter
          topologyKey: topology.kubernetes.io/zone
  topologySpreadConstraints:
    - maxSkew: 1
      topologyKey: topology.kubernetes.io/zone
      whenUnsatisfiable: DoNotSchedule
      labelSelector:
        matchLabels:
          app: orders-metadata-voter
  terminationGracePeriodSeconds: 120
  containers:
    - name: voter
      image: "example/metadata-voter:documented-version"
      ports:
        - containerPort: 7000
~~~

Fields such as `image`, role, port, and `terminationGracePeriodSeconds` are illustrative only; you cannot deploy a working metadata quorum with this manifest alone. You need service/operator lifecycle management, membership/bootstrap, health/readiness probes, and storage semantics for the **specific product**.

### 18.1. Why You Cannot Copy This Example Directly to Production

- Missing volume claims, Service, securityContext, probes, resource requests/limits, TLS, and secrets.
- Every NoSQL engine requires its own metadata membership/consensus configuration.
- `requiredDuringSchedulingIgnoredDuringExecution` **does not continuously evict** running pods if topology labels change after scheduling.
- If all nodes are in one AZ, hard constraints produce Pending pods rather than inventing new AZs.
- Pod health does not mean a replica is synced or eligible.

### 18.2. What Should a Database Operator Do?

A suitable operator should:

1. Understand replica groups, shards, and roles.
2. Enforce placement across real failure domains.
3. Verify quorum/eligibility before rolling actions.
4. Manage bootstrap, promotion, and replica replacement.
5. Track PVC/volume identities.
6. Refuse to remove the last member of a quorum group.
7. Rebalance when nodes/AZs recover.
8. Expose enough health/metrics to detect placement drift.

### 18.3. Kubernetes Scheduler and Database Planner Must Coordinate

The scheduler only sees pods, nodes, labels, and resources. The database planner knows **which pods hold the same shard and which pods can replace one another**. If these two layers have conflicting policies, the cluster can end up with pods valid to the scheduler yet broken for replication placement—or vice versa.

## 19. Placement Constraints on Bare Metal / VMs

Outside Kubernetes, the exact same principles apply:

~~~yaml
nodes:
  - id: db-01
    region: r1
    zone: a
    rack: rack-a1
    powerDomain: pdu-a1
    storageDomain: local-nvme-a1
  - id: db-02
    region: r1
    zone: b
    rack: rack-b1
    powerDomain: pdu-b1
    storageDomain: local-nvme-b1
  - id: db-03
    region: r1
    zone: c
    rack: rack-c1
    powerDomain: pdu-c1
    storageDomain: local-nvme-c1
~~~

This is an **inventory model**. Node labels must be populated from real infrastructure, never inferred from hostnames if hosts can be relocated.

### 19.1. On-Prem Rack Awareness

If a datacenter only has two racks while a replication group requires three independent rack-level failure domains, **you cannot achieve that goal through config alone**. You must add infrastructure or adjust the failure model/SLO—never slap a fake "rack-C" label onto a node physically in rack-A.

### 19.2. Storage Controllers Are Independent Failure Domains

Three VMs may run on three separate hypervisors yet have all disks on the same SAN. Losing the SAN controller still makes all three replicas unavailable. Evaluate **physical storage dependencies**, not just compute.

### 19.3. Shared Load Balancer / NAT / DNS

If database endpoints are only reachable through one load balancer instance or a NAT gateway with single-AZ affinity, a failure in that gateway can isolate the entire cluster from clients. A complete topology diagram must mark **network ingress/egress and discovery control points**.

## 20. Java Client Topology Awareness and Failover

Even with a sound database topology, the Java application can still be a **single point of failure** if connection, discovery, or region routing is misconfigured.

### 20.1. Seed Lists Are Not a Permanent List of All Servers

Many NoSQL drivers discover cluster topology from a set of seed/contact points. However:

- If **all seeds sit in one AZ**, newly restarted services during an outage of that AZ may fail to bootstrap connections.
- Drivers may cache topology; failover requires topology refresh/discovery.
- DNS/proxies may not directly reflect DB states or roles.
- A node may still accept TCP connections while no longer being **leader/eligible**.

Distribute discovery endpoints and run **cold-start tests** during an AZ outage, not just tests on apps that were already connected before the outage.

### 20.2. A Logical Java Configuration Structure

~~~yaml
nosql:
  topology:
    region: "region-r1"
    preferredDatacenter: "dc-r1"
    discoveryEndpoints:
      - "db-a.example.internal:9042"
      - "db-b.example.internal:9042"
      - "db-c.example.internal:9042"
  client:
    operationDeadlineMs: 800
    connectTimeoutMs: 1000
    maxRetryAttempts: 2
    retryJitter: true
  routing:
    preferLocalDatacenter: true
    requireEligibleReplica: true
~~~

This is an **illustrative configuration model**, not YAML that can be loaded generically by MongoDB/Cassandra/Redis. Port 9042 illustrates CQL style; other products use different ports and SDK settings.

### 20.3. MongoDB Java Driver

A connection string can supply multiple hosts and the replica set identity for topology discovery:

~~~text
mongodb://db-a.example:27017,db-b.example:27017,db-c.example:27017/orders?replicaSet=orders-rs
~~~

Configure TLS, credentials, timeouts, retries, `readPreference`, and read/write concerns to match the deployment. **Do not assume listing three hosts forces the database to place three members in three AZs**; that belongs to server/infrastructure placement.

### 20.4. Cassandra Java Driver

A `CqlSession` typically bootstraps from contact points and local datacenter metadata. The datacenter name must match the cluster topology; the driver uses a policy to select coordinators and replicas. Avoid creating a session per request, as each session carries topology discovery, connection pools, and overhead.

### 20.5. Redis Java Clients

Redis Sentinel/Cluster clients use different discovery mechanisms than a standalone Redis client. If you hard-code a client to primary P1, when P1 fails over to replica P2, the application can remain disconnected indefinitely until restarted or manually reconfigured. Use the proper Sentinel/Cluster mode and verify topology refresh.

### 20.6. Timeouts and Retries Need a Budget

During failover, the sequence may look like:

~~~text
old leader becomes unavailable
  -> connection error / timeout
  -> discovery/election
  -> client retries
  -> new leader receives request
~~~

If the gateway, service, and SDK **all retry multiple times**, an outage can amplify load onto surviving nodes. You need:

- A shared overall request deadline.
- Bounded retry attempts.
- Exponential backoff + jitter where appropriate.
- Circuit breakers / load shedding.
- Per-operation idempotency / unknown-outcome semantics for writes.
- Observability separating logical requests from retry attempts.

### 20.7. Unknown Write Outcome

A Java client receives a socket timeout after sending a write:

~~~text
Client sent reserveInventory(requestId=R42).
Leader committed the write.
Connection reset before ACK reaches client.
~~~

**A timeout does not prove the write failed.** Retrying with a new request ID can double-reserve inventory. Failover-safe applications need idempotency keys, conditional mutations, or domain-level transaction/outcome lookup.

### 20.8. Cold-Start Test

A mandatory test:

1. Simulate AZ A failure in a test environment.
2. **Start a brand-new Java pod** in AZ B.
3. Let the driver discover topology from surviving seeds.
4. Initialize connection pools.
5. Execute reads/writes at the required consistency level.
6. Confirm no dead host or region was hard-coded.

Testing only a Java process that already held warm connections before the AZ failed will miss many discovery, credential, and DNS bugs.

### 20.9. Driver Locality Does Not Equal Replica Safety

Choosing the "nearest replica" lowers RTT, yet the nearest replica may have apply lag or be recovering. Read preferences must combine **consistency, replica eligibility, and session context** to avoid stale reads when the business cannot tolerate them.

## 21. Distributing the Application Alongside DB Topology

If the database spans A/B/C while all Java API pods live in A, losing A takes down the entire service even though the DB retains quorum. You need a fault-domain map covering **app, ingress, cache, message broker, DB, control plane, and backups**.

### 21.1. Example Structure

~~~mermaid
flowchart TB
    CLIENT["Clients"] --> LB["Regional load-balancing / ingress"]
    subgraph ZA["AZ A"]
      AA["Java API pods A"]
      DA["NoSQL replicas A"]
    end
    subgraph ZB["AZ B"]
      AB["Java API pods B"]
      DB["NoSQL replicas B"]
    end
    subgraph ZC["AZ C"]
      AC["Java API pods C"]
      DC["NoSQL replicas C"]
    end
    LB --> AA
    LB --> AB
    LB --> AC
    AA --> DA
    AB --> DB
    AC --> DC
    DA <--> DB
    DB <--> DC
    DA <--> DC
~~~

Ingress, DNS, and credentials must also be distributed/resilient per contract; the diagram cannot show every dependency.

### 21.2. API Autoscaling Increases Total DB Connections

Suppose:

~~~text
10 Java pods normally
30 Java pods during rollout/autoscale
maxPoolConnections = 50 per pod
~~~

Mechanical upper bound with one pool per pod:

\[
30\times50=1500\text{ connections}
\]

However, if the SDK creates **a pool per server** or multiple HTTP transports, the total can differ. After an AZ failure, remaining pod counts may scale up and in-flight DB operations may climb, putting extra pressure on surviving nodes.

### 21.3. Global Budget

Check:

~~~text
Max pods during rollout × per-pod connection pools
  + batch/CDC/backup clients
  + admin/monitoring
  + leader/replica internal communication
  <= verified connection/resource budgets by endpoint
~~~

This is a **relationship to verify**, not an exact connection sum across every driver/protocol. Connection count is not the only metric; account for in-flight DB operations, CPU/IO, and partition caps.

### 21.4. Does the Cache Layer Share a Fault Domain?

If API pods span A/B/C yet the distributed cache sits only in A, losing A can trigger:

- Cache outage.
- Database cache stampede.
- A read spike on surviving DB nodes.
- Latency violating the SLO even while DB quorum holds.

Design **cache fail-open/fail-closed behavior per business rules**, rate limits, and cache warm-up so you do not trigger a secondary outage.

## 22. Analyzing Single Failures and Correlated Failures

| Failure scenario | Expected impact if topology is right | What must be verified |
| --- | --- | --- |
| One data process crashes | One replica copy unavailable, cluster continues | Auto restart, quorum, replica eligibility |
| One host dies | Pods/replicas on that host are lost | Not enough copies lost from any single shard |
| One rack/power domain dies | Multiple hosts lost together | Rack awareness, no shared storage |
| One AZ lost | All nodes in that AZ lost | Quorum, N+AZ capacity, app ingress |
| One region lost | Regional data/compute/control plane unavailable | DR mode, RPO/RTO, fencing |
| Inter-AZ network partition | Subset of nodes isolated | Safety, election/term, write refusal |
| Multi-region WAN partition | Regions cannot communicate | Authority/conflict resolution |
| Bad schema migration | All replicas apply the bad change | Backups, staged rollout |
| Accidental dataset delete | Replication propagates the delete | PITR/backup recovery |
| Stolen credentials | Writes/deletes can affect all replicas | IAM isolation, audit, immutable backups |
| Voluntary node drain | Pod eviction/restart | PDB, db-aware drain, quorum |
| Disk full on one node | Replica slow/unavailable | Free-space/compaction headroom |
| Connection/DNS failure | Clients cannot locate healthy nodes | Multiple seeds/endpoint resiliency |
| Hot partition | A shard subset saturates | Partition placement, key design |
| Driver retry storm | Remaining nodes overloaded | Admission, deadlines, idempotency |

### 22.1. The Fault Model Must State What Cannot Be Survived

For example, an RF3 cluster across three AZs can claim "survives one AZ loss while the rest of the cluster and network remain healthy," which **does not** mean it survives:

- Two AZs lost simultaneously.
- One AZ + one additional voter failing at the same time.
- A region-wide network outage.
- Corruption replicated across all three copies.
- KMS credentials revoked across the board.
- Storage filling up on surviving nodes.

A strong architecture decision states **assumptions and limits**, not merely "HA=yes".

## 23. Running a Pre-Deploy Placement Audit

A deployment plan should be audited at two layers:

**Infrastructure layer:** Where are the nodes located, and which power/network/storage dependencies do they share?

**Database layer:** Which partition replicas, leader roles, and voter roles actually sit on those nodes?

### 23.1. Sample Inventory

~~~yaml
cluster: orders-nosql-r1
region: r1
nodes:
  - id: A1
    az: a
    rack: rack-a1
    roles: [data, voter]
  - id: B1
    az: b
    rack: rack-b1
    roles: [data, voter]
  - id: C1
    az: c
    rack: rack-c1
    roles: [data, voter]
replicationGroups:
  - id: order-shard-01
    replicationFactor: 3
    members: [A1, B1, C1]
  - id: metadata
    votingMembers: [A1, B1, C1]
~~~

This is a custom data structure for auditing, not an operational config for a specific database engine.

### 23.2. Simple Condition to Verify AZ Spread

For each replication group that must survive one AZ loss without immediate external recovery:

~~~text
For every group G:
    collect all data-bearing members of G
    map each member to its actual AZ
    verify enough copies remain under loss of each AZ
    verify the remaining copies satisfy operation quorum

For metadata/voter groups:
    verify election/management quorum under each AZ failure
~~~

Never check just `distinctAZCount >= 3` and assume it is sufficient. For example, RF5 placed 3–1–1 spans three AZs, yet losing the AZ holding three copies leaves only two, which can fail a 3/5 data quorum.

### 23.3. Placement Drift

After 6 months, due to node incidents, rebalancing, or scheduler actions, replicas can drift into skewed placement:

~~~text
Initial S1: A, B, C
After incident recovery S1: B1, B2, C
~~~

If "B1, B2" share AZ B, losing B leaves S1 with only C. You need **periodic placement audits**, alerts for under-replication, and repair policies.

### 23.4. Data and Voter Roles Need Separate Reports

An audit report should list:

- Logical data replicas by shard/range.
- Voting/control-plane members.
- Source/leader ownership by AZ.
- Healthy/eligible state.
- Storage volume AZ and free disk space.
- Read/write traffic by AZ.
- Connection endpoints/seed distribution.

### 23.5. Negative Testing: Simulating Each AZ Loss

Run a simulation against the inventory:

~~~text
Remove all nodes in AZ A -> enough copies/voters/capacity?
Remove all nodes in AZ B -> enough copies/voters/capacity?
Remove all nodes in AZ C -> enough copies/voters/capacity?
~~~

Then validate real failure behavior in a safe staging experiment, because static simulation **cannot accurately predict election duration, network behavior, or storage load**.

## 24. Maintenance Procedures and Topology Changes

A topology that looks sound on a diagram can still lose quorum due to **two overlapping operational actions**: one node is being upgraded while another unexpectedly crashes, or an operator moves replicas across two AZs simultaneously.

### 24.1. Controlled One-Change-at-a-Time Principle

Before changing a data/voter node:

1. Verify cluster health and confirm no replica groups are already degraded.
2. Confirm enough voters/data copies remain while the target node temporarily leaves.
3. Pause or throttle background rebalancing/backups as needed.
4. Drain traffic / step down leadership per the product-specific procedure.
5. Remove the node from serving or perform the rolling upgrade.
6. Wait for the node to restart, rejoin, and **catch up to a valid watermark**.
7. Verify data/metadata quorum, read/write SLOs, and replica placement.
8. Only then proceed to the next node.

Do not blindly apply "one node at a time" across every product: some rolling operations require coordinated transitions, while disjoint replica groups may be upgraded in parallel **if the engine proves it safe**.

### 24.2. Maintenance by Failure Domain

Never accidentally upgrade **all nodes in AZ A**, then proceed to AZ B while A has not recovered. Practical rule:

~~~text
Before touching any node:
  evaluate remaining quorum under planned removal
  evaluate unplanned extra node/AZ failure margin
  verify recovery/catch-up from previous step
~~~

If the system is already missing an AZ and sitting on a razor-thin majority, you may need a **maintenance freeze** until redundancy is restored.

### 24.3. Application Rollouts Also Affect the Database

Rolling out from 10 to 20 Java pods can cause:

- Connection creation bursts.
- TLS/auth load.
- Topology discovery requests.
- Retry storms if endpoints shift.
- Cold-cache miss bursts.

While the database is re-replicating after a node loss, an application rollout can overload the remaining quorum. Schedule and rate-limit **both app and DB changes**.

### 24.4. Scale Up: Adding a Node Does Not Immediately Increase Capacity

A new node may have to:

1. Join membership.
2. Receive token/partition assignments.
3. Stream/restore data.
4. Build indexes.
5. Catch up the change log.
6. Become healthy/eligible.
7. Receive read/write routing.

During this window, it can **consume more resources** from existing nodes than it immediately contributes in usable capacity.

### 24.5. Scale Down: Decommission Before Deleting the VM

Never delete a VM/pod holding the last shard copy or a majority member just because CPU is low. Procedures typically require **decommission/drain/data relocation** followed by verifying replicas/votes; exact APIs/CLIs depend on the engine.

### 24.6. Replacing a Failed Node vs Moving a Volume

When AZ A goes down, you cannot expect node A's AZ-local volume to attach in B if the CSI/cloud contract does not support it. You can provision a **new node and rebuild the replica from surviving copies** per the engine, requiring adequate capacity, bandwidth, free space, and policies preserving failure domains.

### 24.7. Ordered Cluster Stop / Start

Shutting down an entire cluster and starting it back up can have different semantics than a rolling restart: leader elections, snapshots, WAL recovery, bootstrap seeds, and quorum. Follow vendor runbooks/automation; never assume all nodes can restart simultaneously with zero downtime.

## 25. Recovery Capacity and Replica Rebuild Time

A cluster must not only survive a failure, it must **restore redundancy before the next failure strikes**.

### 25.1. Estimating Data Transfer Time

Suppose an 8 TiB replica needs rebuilding at an effective sustained copy throughput of 250 MiB/s:

\[
T_{\mathrm{copy}}
\approx \frac{8\times1024\times1024\ \mathrm{MiB}}
{250\ \mathrm{MiB/s}}
\approx33\,554\text{ s}\approx9{,}32\text{ hours}
\]

This is a rough lower bound from bytes/throughput alone, **excluding compaction, index building, throttling, catch-up writes, consistency checks, retries, or storage read contention**. Actual recovery can take much longer.

### 25.2. Why Rebuilding Can Worsen RTO / SLOs

When a node dies:

- Surviving nodes absorb the read/write workload.
- At the same time, they must **stream data to the replacement node**.
- Disk, network, and cache all share the contention.
- p99 increases even after the replacement joins and the node count is no longer reduced.

Maximizing rebuild speed is not always better; it can **cause critical user traffic to time out**. You need a recovery bandwidth budget.

### 25.3. Catch-Up After Copy

If snapshot/rebuild takes 9 hours while the source continues accepting writes, the new replica must replay all changes from that copy window. Log retention/backlog buffers must be large enough, or reinitialization/rebuild can fail into a loop.

### 25.4. Workloads with Hot Partitions

One 10 TiB shard can take many hours to rebuild while other shards are small. Measure recovery time by the **largest shard/replica group and slowest critical path**, not average data per node.

### 25.5. Inter-AZ Network Limits

Transferring 8 TiB over an effective 1 Gbit/s link takes far longer than at 250 MiB/s. Where cloud charges, egress quotas, or instance bandwidth cap throughput, benchmark real effective rates. Account concurrently for normal replication traffic, backups, and rebalancing.

### 25.6. Capacity While an AZ Remains Down

With RF3 across three AZs and one AZ down, you cannot restore three distinct AZ copies across only two surviving AZs. One option accepts **temporarily under-replicated** state with monitoring and a no-further-failure assumption; another uses a fourth AZ or another region by design. Tie the decision to business risk, durability, and storage cost.

### 25.7. Backup / PITR Complements Replication

If all replicas apply a bad logical delete, re-replication simply reproduces the **corrupted state**. Your recovery path needs:

- Backups with valid retention.
- Periodic recovery tests.
- Isolated object storage / backup accounts.
- Point-in-time restore where supported by the product.
- RPO/RTO targets for accidental deletion/corruption.

**Replication handles infrastructure faults; backups address many logical data-loss scenarios.**

## 26. Operational SLOs to Verify After Losing a Failure Domain

A topology should never be signed off just because all containers report `Ready=true`. Define concrete SLOs:

~~~yaml
availability:
  criticalWriteSuccessRateDuringSingleAzLoss: ">=99.9%"
  criticalReadSuccessRateDuringSingleAzLoss: ">=99.9%"
  maxUserVisibleFailoverSeconds: 30

latency:
  criticalReadP99MsAfterStabilization: 250
  criticalWriteP99MsAfterStabilization: 500

durability:
  acknowledgedCriticalWriteLoss: "none under documented single-AZ failure model"

capacity:
  maxNodeCpuAfterAzLossPercent: 75
  maxDiskUtilAfterAzLossPercent: 80
  requiredStorageFreeForRecoveryGiB: 500
~~~

These thresholds are **illustrative business objectives**, not universal recommendations or a runnable vendor config file. You can only claim "no loss" when the actual durability protocol and failure model have been verified.

### 26.1. Failover Interruption vs Steady-State Degraded SLO

Distinguish between:

- **Impact window:** Election/reconnect window where transient errors/timeouts may occur.
- **Degraded steady state:** Cluster has stabilized, but with reduced capacity.
- **Recovery window:** Rebuilding/rebalancing while serving live traffic.

A system with a 10-second failover followed by 3 hours of p99 SLO violations during rebuild can **fail business objectives**, even if "time to come back up" was only 10 seconds.

### 26.2. Read-Only Degradation

If read availability remains while write quorum is lost, expose the mode explicitly:

~~~text
criticalWriteStatus: UNAVAILABLE_DUE_TO_QUORUM
readStatus: AVAILABLE_WITH_CONSISTENCY_LIMITS
~~~

Never ACK writes into a non-durable local buffer and treat them as committed orders or payments.

### 26.3. Replica Eligibility

After an AZ recovers, a node may be:

- Alive/reachable.
- Yet still in resync/initial sync.
- Not yet eligible to serve reads.
- Not yet eligible to vote or become primary.
- Still catching up on logs.

Mark recovery complete only after verifying **engine-level data/metadata readiness**, not merely a TCP health check.

### 26.4. Failover Drills Reveal Misconfigurations

For example, a database cluster has leader P in A and followers in B/C, yet Java API pods use a **primary-only IP** instead of replica-set discovery. When A goes down, the database elects a new leader, yet the app stays broken. That is an **end-to-end topology failure**, not a DB quorum failure.

## 27. A Failure Testing Matrix

| Test in authorized environment | What is disabled / constrained | Outcome to verify |
| --- | --- | --- |
| Process crash | One data process | Restart, membership, no data corruption |
| Host outage | One VM/node | Per-shard copies continue serving |
| AZ A failure | All nodes/apps in A | Quorum, API availability, SLO, reconnect |
| AZ B failure | All nodes/apps in B | Same; do not test only the leader AZ |
| AZ C failure | All nodes/apps in C | Same |
| Leader loss | Leader node | Election/fencing, unknown write outcomes |
| Network partition | Split voting group 1+2 | Minority writes refused, no split-brain |
| Slow disk | One replica fsync/IO throttled | Apply lag, quorum p99, failover policy |
| Disk full | One replica near capacity | No unexpected data loss/compaction deadlock |
| Cold new node | Empty replacement node | Rebuild time, bandwidth, catch-up |
| Metadata voter loss | One control-plane node | State changes/election still safe |
| Client cold-start | New app process while AZ is down | Seed discovery/reconnect/credentials |
| PDB rolling eviction | Evict one node/pod | No quorum lost during planned changes |
| Autoscale burst | 10→30 app pods | DB connection/IO budgets not exceeded |
| Region DR | Disable primary Region in lab | RPO/RTO/fencing/routing |
| Expired credentials/DNS | One discovery dependency fails | Does not become a single point of failure |
| Bad migration | Staged incompatible config | Rollback/restore plan |
| Restore from backup | Isolated restore environment | PITR/RTO and data integrity |

### 27.1. Key Assertions

In each experiment, record:

~~~text
Election/leader state and term/epoch
All data/voter groups still meeting required quorum?
Every shard/key range reachable?
Write outcome for all acknowledged operations?
Transient errors and timeouts during failover
HTTP p50/p95/p99 and success rate
DB read/write throughput after failure
Per-node CPU, memory, IOPS, disk free, network
Client reconnect / topology refresh
Recovery time and bytes transferred
Final replica placement across AZ
~~~

### 27.2. Don't Conflate Fault Injection with Outage Creation

Do not run network partitions or disk kills in production unless governed by an approved procedure with strict blast-radius bounds. A staging cluster with data distribution and topology mirroring production allows safer validation.

### 27.3. Losing an AZ While the Cluster Is Already Degraded

If one replica is already offline for maintenance and another AZ fails, the cluster can lose quorum even though its normal topology survives one AZ. Test **sequential failures** from a degraded state to define maintenance-freeze policies and alerts.

### 27.4. A Restored AZ Does Not Mean the Incident Is Over

After an AZ returns:

- A node may hold a stale term or stale data.
- Replicas need to resync.
- Shard placement may have drifted.
- Temporary double capacity / rebalance pressure can occur.
- Caches may be cold and app connections may churn.

Enforce a **recovery-complete gate** before resuming upgrades or scaling down.

## 28. Runbook When an AZ of a NoSQL Cluster Goes Down

### Step 1 — Confirm the Failure and Blast Radius

- Which AZ is affected? Is there a regional or shared-network outage?
- Which nodes and data/metadata votes are lost?
- Are API pods, load balancers, seeds, KMS, or DNS affected?
- Was there a recent deployment causing a logical outage?

Do not assume "AZ outage" from a single unresponsive node.

### Step 2 — Protect Safety

- Determine term/leader/quorum state.
- Never allow two primaries to accept writes simultaneously.
- Do not arbitrarily override votes or quorum configuration.
- Halt any in-progress maintenance or decommission operations.
- Maintain idempotency/outcome reconciliation for timed-out writes.

### Step 3 — Assess Serving Capability

Check live read/write operations against the consistency contract:

~~~text
critical read path
critical write path
per-shard coverage
unknown write outcomes
application error and latency SLO
~~~

If quorum is lost, **explicitly return unavailable** for critical writes rather than writing locally on an unauthorized branch.

### Step 4 — Shift Traffic Safely

- Remove unreachable/unready nodes from read/write routing.
- Rely on driver topology discovery and healthy endpoints.
- Verify app pods in B/C have enough capacity.
- Check caches, ingress, and gateways.
- Do not funnel all retries simultaneously into the remaining leader.

### Step 5 — Protect Degraded Capacity

- Throttle background analytics, reindexing, and backups.
- Apply admission control / bulkheads to avoid overloading surviving nodes.
- Monitor hot shards/partitions, free disk space, compaction, and network.
- Block risky schema migrations and rollouts.

### Step 6 — Recover the AZ / Replacement Nodes

Per the product runbook:

1. Verify AZ, storage, and network links are stable.
2. Rejoin/recreate members with proper identity/generation.
3. Safely resync/rebuild data.
4. Wait for catch-up and eligibility.
5. Verify placements return to proper failure domains.
6. Throttle rebalance/repair pressure within SLO limits.

Never reintroduce a stale node as the "old leader" unless fencing/epoch rules are verified.

### Step 7 — Recovery Complete

Close the incident only after:

- All critical shard groups meet target redundancy.
- Metadata/control plane is healthy.
- No unexpected divergence or lost acknowledged writes.
- Application cold-start and read/write tests pass.
- Resource and latency metrics return to safe levels.
- Backup/PITR and recovery plans remain valid.
- No pending maintenance could jeopardize quorum.

### Step 8 — Postmortem

Document root cause, duration, AZ and service impact, consistency/durability issues, RTO/RPO, retry volume, recovery bandwidth/time, placement drift, and fixes needed in placement, capacity, or automation.

## 29. Common Anti-Patterns in Topology Design

| Anti-pattern | Why it is dangerous | Remediation |
| --- | --- | --- |
| Three replicas in the same AZ | One AZ outage wipes out all three | Per-replica AZ spread |
| Three pods on three hosts in the same rack | Shared rack switch/power failure | Rack/power awareness |
| Voters spread across AZs, data copies not | Election survives, writes still fail | Verify data quorum |
| Data shards healthy, metadata in one AZ | Control-plane outage | Spread metadata quorum |
| Using a 2-node majority group expecting 1-node survival | Majority is 2/2 | Appropriate quorum design |
| Placing quorum across two Regions without witness/fencing plan | WAN partition ambiguity | Product-supported DR/election |
| Counting a witness as a full replica | Holds no data | Separate votes from data copies |
| Assuming RF=3 automatically survives 1 AZ | Placement may share a zone | Audit per-group placements |
| Checking only normal-state CPU | Degraded mode overloads | N+AZ capacity testing |
| Auto-rescheduling stateful pods across AZs | AZ-local PVC cannot attach | Replicated data / operator-aware restore |
| Treating `PodDisruptionBudget` as AZ outage protection | PDB only governs voluntary evictions | Real fault-domain resilience |
| Using `ScheduleAnyway` when hard isolation is needed | Scheduler can violate spread | Hard placement rules where required |
| Hard anti-affinity without spare capacity | Pods stuck Pending, rollout blocked | Spare AZ/node capacity budget |
| Treating a new node as immediately healthy | Data not yet copied/caught up | Readiness gated on replica state |
| Rolling multiple voters simultaneously | Loses quorum | Sequential safe maintenance |
| Client configured with only one seed in AZ A | Cold-start fails after A is lost | Multi-AZ discovery |
| Hard-coding old primary IP | Failover goes undetected | Driver-supported topology |
| Blindly retrying every write timeout | Duplicate business effects | Idempotency / outcome lookup |
| Relying on RF instead of backups | Logical deletes/corruption replicate | PITR / offline immutable backups |
| Packing multiple shards onto one host | Correlated failure of copies | Per-shard anti-affinity |
| Adding nodes without fixing hot keys | Partition bottleneck remains | Data/key distribution |
| Ignoring cross-AZ egress | Surprise costs and latency | Network/cost budgeting |
| Measuring only election time | User-facing RTO is much longer | End-to-end API recovery |
| Testing node crash without testing AZ loss | Misses correlated failures | Per-AZ fault injection |
| Ignoring app/cache capacity | DB keeps quorum yet service goes down | End-to-end topology map |
| Moving PVCs without understanding CSI | Volume fails to attach | StorageClass topology |
| Skipping placement audits after recovery | Replica group drift | Periodic placement checks |
| Forcing reads/writes in a minority partition | Split-brain / data loss | Fencing / quorum compliance |

## 30. Practice Exercises

### Exercise 1 — Three Replicas, One AZ

A cluster has three data nodes all in AZ A. Each node holds one copy of the data, replication factor RF=3.

1. Does it survive losing one host?
2. Does it survive losing AZ A?
3. What is the minimal physical placement change to survive losing one AZ?
4. Beyond changing placement, what else must be checked before promising critical writes stay operational?

### Exercise 2 — Majority with Three Voters

A Raft-like group has three voting data-bearing members in AZs A, B, and C.

1. What is the majority?
2. If AZ B is lost, do enough voters remain?
3. If A and B are lost simultaneously, does quorum remain?
4. If A was leader and fails, what conditions are required for B/C to elect a new leader?

### Exercise 3 — Even Numbers of Voting Members

Compute the majority and tolerable voter losses for N=2, N=4, N=5, N=6.

1. Why does going from 3 to 4 voters not increase tolerable voter losses under majority voting?
2. Is "even is wrong" true across every consensus/protocol design?
3. Why should voter count be weighed alongside topology and roles rather than just picking a larger number?

### Exercise 4 — Five Voters Across Three AZs

Voters are placed A:2, B:2, C:1. Requirement: survive one AZ loss.

1. What is the majority?
2. Lose AZ A: does quorum remain?
3. Lose AZ C: does quorum remain?
4. Lose A and B simultaneously: does quorum remain?
5. If the two voters in A hold no data, is data availability still guaranteed?

### Exercise 5 — Bad Placement for One Shard

There are six data nodes, two per AZ. Shard S1 has replicas on A1, A2, and B1; shard S2 has copies on A1, B1, and C1.

1. If AZ A is lost, how many copies remain for each shard?
2. Can you conclude the whole cluster survives a single-AZ loss from RF=3 alone?
3. Propose a placement for S1.
4. Which groups must a placement auditor inspect?

### Exercise 6 — N+AZ Capacity

A cluster has 12 nodes evenly across three AZs (four nodes/AZ). Normal average utilization is 48% with an evenly distributed workload.

1. How many nodes remain after losing one AZ?
2. Estimate post-failure utilization under the simple model.
3. If the degraded utilization target is ≤70%, does this configuration still have headroom?
4. What factors make the uniform division model inaccurate?

### Exercise 7 — Maximum Normal Utilization

A six-node cluster has two nodes/AZ. You want post-AZ-loss utilization ≤65%.

1. Calculate the normal utilization cap assuming uniform load distribution.
2. If one shard handles 30% of traffic, can you commit to that number directly?
3. What additional storage and network metrics must be measured?

### Exercise 8 — Storage RF3

Logical data is 12 TiB, RF=3. Indexes/WAL/compaction add raw overhead beyond copied payload.

1. Compute the initial replicated raw payload.
2. If each node has 8 TiB usable storage, what is the minimum node count by payload alone?
3. Why is the byte-based minimum node count insufficient for choosing topology?
4. What factors determine required temporary free space?

### Exercise 9 — Data Voters and Witness

A cluster has primary data A, replica data B, and witness C.

1. How many data copies exist?
2. How many votes exist if all three are configured as voting?
3. When B dies, can A+C maintain election quorum?
4. Is that sufficient to satisfy a majority **data-bearing write ACK**?
5. Which engine-specific conditions must be checked?

### Exercise 10 — 1+2 Network Partition

Leader A is network-partitioned from followers B/C in a majority-based group.

1. Which side retains quorum?
2. May A continue acknowledging quorum writes?
3. If clients still hold open connections to A, how must fencing work?
4. Why is switching DNS to B/C insufficient as a safety mechanism?

### Exercise 11 — AZ Resilience When the Control Plane Is Skewed

Data replicas S1/S2/S3 all span three AZs, yet metadata voting members all reside in A.

1. If A is lost, how many data copies remain?
2. Does metadata quorum remain?
3. Which operations can be impacted?
4. How should the metadata topology be fixed?

### Exercise 12 — MongoDB Arbiter

A MongoDB replica set has primary data in A, secondary data in B, and an arbiter in C.

1. What does losing C affect?
2. If B is lost, one data copy and the arbiter remain; how should you reason about durable majority writes?
3. Why does an arbiter not replace a data-bearing replica?
4. With a requirement of no loss of acknowledged writes under single-AZ failure, which configuration should be evaluated?

### Exercise 13 — MongoDB Sharded Cluster

Shards have replica sets spread across A/B/C. The config server replica set and mongos routers reside only in A.

1. If A is lost, are surviving data copies enough to claim the system is HA?
2. What are the roles of config servers and routers?
3. How should they be distributed?
4. How must the Java connection string handle topology discovery?

### Exercise 14 — Cassandra Rack Awareness

A 9-node Cassandra cluster has 3 nodes per AZ. All nodes are configured as `rack1`, NetworkTopologyStrategy RF3.

1. Why do incorrect rack labels degrade placement quality?
2. Does RF3 guarantee three distinct AZs when rack mapping is wrong?
3. How should partition token ranges be audited?
4. What must you watch out for when fixing rack labels in a live cluster?

### Exercise 15 — Cassandra LOCAL_QUORUM

DC1 has RF=3, with each partition's replicas in A/B/C; one AZ fails.

1. How many replicas does local quorum require?
2. Can the two remaining replicas serve writes under the given assumptions?
3. What happens if the app uses CL ALL?
4. Why can't you claim all reads are linearizable just from RF3 and LOCAL_QUORUM?

### Exercise 16 — Redis Cluster

Three primaries P1/P2/P3 sit in AZs A/B/C. Replica R1 of P1 is also in A, R2 of P2 is in C, R3 of P3 is in A.

1. If AZ A is lost, what happens to P1 and R1?
2. If AZ C is lost, which primary can promote a replica?
3. Is there sufficient slot coverage and failover election?
4. Reallocate the replicas so none share an AZ with their primary.

### Exercise 17 — Elasticsearch / OpenSearch

An index has 5 primary shards and 1 replica per primary; the cluster has 3 AZs.

1. Across how many AZs can the two copies of each shard be placed?
2. Is it guaranteed to survive *any* single AZ loss if replicas are properly placed in a different AZ?
3. If you must survive one AZ loss while still retaining 2 copies, how should replica count be planned?
4. Where should metadata/cluster-manager roles be placed?
5. Why do disk watermarks affect relocation after an AZ loss?

### Exercise 18 — Kubernetes Spread

A StatefulSet has 3 pods and `topologySpreadConstraints` maxSkew=1, yet all workers reside in AZ A.

1. Can Kubernetes create AZ B/C?
2. What node pools/capacity are required?
3. What state can a `required` zone anti-affinity produce?
4. Is pod topology spread enough to prove shard replica placement?

### Exercise 19 — PVC Pinned to AZ

A data pod in AZ A uses a block volume that can only attach within A. AZ A dies.

1. Can the scheduler automatically attach that volume in B?
2. How does recovery differ from having a replicated database copy already in B/C?
3. Which provisioning phase does `WaitForFirstConsumer` help with?
4. Why should StatefulSets not be mistaken for data replication?

### Exercise 20 — PodDisruptionBudget

Three metadata-voter pods have PDB `minAvailable: 2`.

1. How does it affect a voluntary drain?
2. Does the PDB block an involuntary AZ outage?
3. Can the scheduler see a pod as Ready while the database voter has not caught up?
4. What product-specific safe-drain hooks should be added?

### Exercise 21 — Java Client Seeds

A Java service has three DB seeds, yet all three FQDNs point to AZ A.

1. When A dies, can a new Java pod bootstrap?
2. Can an already-connected Java process keep running? What determines this?
3. How should discovery endpoints and DNS dependencies be fixed?
4. How should a cold-start failover test be run?

### Exercise 22 — Java Retry Storm

After a leader failover, there are 2,000 logical writes/s; the gateway retries 3 times, the app retries 3 times, and the SDK retries 2 times.

1. What is the worst-case attempts multiplier under multiplicative layering?
2. What is the theoretical maximum attempts/s rate?
3. What happens to the surviving nodes?
4. How should attempt and deadline budgets be coordinated?
5. Why do write timeouts require idempotency?

### Exercise 23 — Recovery Throughput

An 8 TiB replica needs rebuilding at an effective copy throughput of 250 MiB/s.

1. What is the minimum raw payload transfer time?
2. Why do index rebuild, compaction, and catch-up prolong recovery?
3. Is increasing copy throughput to 500 MiB/s necessarily better for users?
4. What network/IO budgets and max lag limits are needed?

### Exercise 24 — Losing an AZ During Peak Hours

A 3-AZ cluster with two nodes/AZ runs at 60% normal CPU. One AZ fails during peak traffic.

1. What is the post-failure CPU under the uniform division model?
2. If remaining nodes have disk IOPS near their limit, what happens?
3. Should you increase the connection pool size to "help throughput"?
4. How should admission control and load shedding be designed?
5. If critical writes require quorum, is it acceptable to switch to write ONE to mitigate the incident?

### Exercise 25 — Two Regions and RPO

Region A is active and Region B is standby via asynchronous replication.

1. If A fails abruptly, is RPO=0 guaranteed?
2. Can B be promoted even if it is missing recent writes?
3. Which source positions and data correctness checks are needed before failover?
4. How do you fence A when the network recovers?
5. While B serves traffic, how are client DNS and session routing replaced?

### Exercise 26 — Active–Active Conflict

Regions A and B both allow editing inventory SKU1, and each sells the last remaining unit during a network partition.

1. Does cross-region replication after the partition heal automatically fix the oversell?
2. Is wall-clock LWW enough to preserve the domain invariant?
3. How can a single-authority, escrow, or reservation model be used?
4. How must topology availability align with business invariants?

### Exercise 27 — Placement Drift

Initially shard S1 sits in A/B/C. After repairing a failed node, S1 sits on B1/B2/C1.

1. How many distinct AZs remain?
2. If B fails, how many copies remain?
3. Does a 2/3 data quorum still hold?
4. What automation/alert detects this drift?
5. Should a copy automatically move back to A while A is still failing?

### Exercise 28 — Backup vs Replication

A script accidentally deletes all Orders, and the delete replicates to all three AZs.

1. Can you recover by "reading from a follower" if all replicas have applied the delete?
2. Why is RF3 not DR for logical errors?
3. What isolation and retention do backups/PITR require?
4. How should restores be tested?

### Exercise 29 — Full Topology Review

Design a NoSQL service meeting these requirements:

~~~text
Regions: 1 primary region, 3 AZ
Peak: 25,000 point reads/s + 4,000 writes/s
Logical live data: 18 TiB
Must survive any one AZ failure
Critical write RPO under defined single-AZ failure: 0
Read p99 degraded-mode goal: <250ms
Write p99 degraded-mode goal: <500ms
Java API autoscale: 12 to 36 pods
~~~

Propose:

1. Data node / shard / replication group topology.
2. Metadata / control-plane / voter placement.
3. Maximum normal utilization under the degraded capacity model.
4. Usable/copy disk capacity, compaction, and re-replication headroom.
5. AZ-aware application/ingress/caches.
6. Java driver discovery / read consistency / retries / deadlines.
7. Backup / PITR / RPO / RTO plan.
8. Pre-production dashboard and test matrix.

### Exercise 30 — Proposal Critique

A proposal states:

> "Deploy 6 database pods on Kubernetes, enable RF=3 and PDB minAvailable=5. Let the scheduler distribute AZs automatically. The app connects only to db-0. During an incident, increase pool size and increase timeouts. Use one shared SAN for easier operations. Since we have replicas, no backups are needed."

Find **at least ten flaws or unproven assumptions**, then rewrite the topology/operations plan to guarantee single-AZ fault tolerance, data safety, and end-to-end API availability.

## 31. Suggested Solutions for Key Exercises

### 31.1. Exercise 1 — Three Copies in the Same AZ

RF3 across three hosts in AZ A can survive **one host** failure assuming independent hosts and supportive replica quorum/placement, yet **cannot** survive losing AZ A. Moving/rearranging replicas across A/B/C is a required step; afterward you still must check data/metadata quorum, read/write concerns, failover, and degraded capacity.

### 31.2. Exercise 2 — Three-Voter Majority

\[
Q=\lfloor3/2\rfloor+1=2
\]

Losing one AZ holding one voter leaves 2/3 ⇒ majority. Losing two AZs leaves 1/3 ⇒ no majority. If leader A dies, B/C must remain connected, be eligible for election, and satisfy log/term safety rules—not just "two machines still respond to ping."

### 31.3. Exercise 3 — Even/Odd Voters

| N | Majority | Failures tolerated |
| ---: | ---: | ---: |
| 2 | 2 | 0 |
| 4 | 3 | 1 |
| 5 | 3 | 2 |
| 6 | 4 | 2 |

For majority voting groups, N=4 does not improve on N=3 in tolerable voter failures. However, some protocols use weighted votes, witnesses, alternative quorums, or role constraints; do not turn "pick an odd number" into an absolute rule across all NoSQL systems.

### 31.4. Exercise 4 — Five Voters, A:2/B:2/C:1

3/5 majority:

- Lose A ⇒ 3 remain ⇒ retains majority.
- Lose B ⇒ 3 remain ⇒ retains majority.
- Lose C ⇒ 4 remain ⇒ retains majority.
- Lose A+B ⇒ only 1 remains ⇒ loses majority.

If some members are non-data witnesses, **write durability/data quorum** must be evaluated separately.

### 31.5. Exercise 5 — Skewed AZ Placement for Shard S1

S1 sits on A1/A2/B1. Losing AZ A leaves **one copy** on B1. S2 on A1/B1/C1 retains **two copies** in B/C. Under an assumed 2/3 data majority, S1 fails while S2 can succeed. Fix S1 to A1/B1/C1 or an equivalent placement.

### 31.6. Exercise 6 — N+AZ with 12 Nodes

Losing four nodes leaves eight:

\[
u_{\mathrm{after}}=0{,}48\times\frac{12}{8}
=0{,}72=72\%
\]

This exceeds the 70% target even under uniform distribution, before accounting for query skew, replication/repair, and hardware nonuniformity.

### 31.7. Exercise 7 — Normal Headroom for 6 Nodes

Two nodes/AZ; losing an AZ leaves four. To keep \(u_{\mathrm{after}}\le65\%\):

\[
u_{\mathrm{normal}}\le65\%\times\frac46
\approx43{,}33\%
\]

This figure does not apply directly to per-shard hot keys, cold caches, or other resource bottlenecks; you must measure degraded-mode p99.

### 31.8. Exercise 8 — 12 TiB RF3

\[
12\times3=36\ \mathrm{TiB}
\]

If each node has 8 TiB usable storage, the payload-only lower bound is:

\[
\lceil36/8\rceil=5\text{ nodes}
\]

However, **five nodes may not provide proper data placement, headroom, or three-AZ capacity**, and leaves no free space for indexes/WAL/compaction. Never use a raw `ceil` calculation to choose production machine counts.

### 31.9. Exercise 9 — Arbiter / Witness

Primary A and replica B are two data copies; C is a witness without full data. When B dies, A+C may hold a voting majority in some protocols, yet do not automatically satisfy majority **data-bearing durable acknowledgments**. Read the engine's election, write concern, and data safety contract.

### 31.10. Exercise 10 — 1+2 Network Partition

Side B+C retains majority; side A is in the minority and must not commit majority writes per the safety protocol. **Term/epoch/fencing** protects against writes from the old leader. Updating DNS does not block a client holding a stale connection to A.

### 31.11. Exercise 15 — Cassandra LOCAL_QUORUM

With RF=3 in a single datacenter:

\[
\mathrm{LOCAL\_QUORUM}=\lfloor3/2\rfloor+1=2
\]

Losing one AZ holding one replica for a partition leaves two that can satisfy local quorum if healthy, reachable, and properly placed. CL ALL requires all three and may become unavailable. `LOCAL_QUORUM` does not automatically guarantee strict linearizability for all concurrent updates.

### 31.12. Exercise 17 — Elasticsearch Replicas

One primary + 1 replica = **2 copies** of each shard; if placed across two distinct AZs, losing any single AZ leaves at least one copy (assuming proper assignment and management). However, if you require **two full copies surviving a single-AZ loss**, consider one primary + 2 replicas across three AZs, along with storage/capacity/cluster-manager quorum.

### 31.13. Exercise 20 — PDB

`minAvailable: 2` can block voluntary evictions that would drop matching Ready pods below 2, yet cannot prevent node/AZ crashes. Kubernetes readiness is only a configured health signal; **it does not prove a database voter has caught up** unless probes inspect engine state. Database-specific drain/step-down/catch-up hooks are required.

### 31.14. Exercise 22 — Multi-Layer Retries

If "3 times", "3 times", and "2 times" are defined as **total attempts per layer**, the worst-case multiplier is:

\[
3\times3\times2=18
\]

At 2,000 logical writes/s:

\[
2000\times18=36\,000\text{ deep attempts/s}
\]

In practice this depends on retry triggers, timeouts, and pipeline structure. If "retry 3 times" means **3 retries after the initial attempt**, the multiplier for that layer becomes 4. Always explicitly define `maxAttempts` vs `maxRetries`.

### 31.15. Exercise 23 — 8 TiB Recovery

\[
T=\frac{8\times1024\times1024}{250}
\approx33\,554\text{ s}=9{,}32\text{ hours}
\]

This is the **minimum raw-payload transfer time**, excluding index rebuilding, stream catch-up, compaction, and resource contention. Increasing copy speed can degrade user p99 if shared disk/network capacity is already saturated.

### 31.16. Exercise 24 — CPU After AZ Loss

\[
u_{\mathrm{after}}=60\%\times\frac64=90\%
\]

90% under the uniform model poses a very high risk of saturation once rebuild/repair runs. Prioritize bounded admission/queues, throttle background workloads, protect quorum/correctness, and scale capacity if possible. **Never lower consistency/durability arbitrarily to mask an incident.**

### 31.17. Exercise 25 — Active–Passive RPO

Asynchronous replication from A to B may not have transferred recently ACKed writes when A fails; **RPO=0 is not guaranteed by default**. Inspect replay/source positions, missing data, promotion runbooks, and fencing of the old region upon recovery. If the business requires zero data loss, design synchronous/transactional authority accordingly or revise the business workflow.

### 31.18. Exercise 27 — Placement Drift

S1 on B1/B2/C1 ⇒ **2 distinct AZs**. Losing B leaves one copy in C. With a 2/3 data majority, that is insufficient. The placement checker should alert on **group-level under-diversity**, not just node count. While A remains in outage, you cannot recreate a replica in A; run temporarily degraded under policy or use an additional AZ if designed for it.

### 31.19. Exercise 28 — Accidental Delete

Once every replica has applied a logical delete, replication offers no older version to restore from. You need tested backups/PITR, retention, and isolated access permissions. Perform the restore **in an isolated environment** and verify logical checksums/business invariants before cutover.

### 31.20. Exercise 30 — Proposal Critique

Key flaws:

1. No AZ/rack labels or per-shard replica placement declared.
2. RF=3 does not prove copies reside in separate fault domains.
3. PDB does not protect against AZ outages.
4. `minAvailable: 5` can block voluntary upgrades without guaranteeing database majority.
5. Pods may land in the same AZ without topology constraints.
6. Stateful volumes may be AZ-pinned.
7. A shared SAN is a single storage failure domain.
8. No metadata/control-plane voter placement.
9. No N+AZ CPU/memory/IO/storage capacity model.
10. App connects only to `db-0`, a single discovery point.
11. Increasing connection pools after failure can overload surviving nodes.
12. Increasing timeouts does not fix election/fencing and holds connections open longer.
13. No bounded retries or idempotent writes.
14. No backup/PITR for logical deletes/corruption.
15. No cold-start/AZ fault tests or recovery SLOs.

Fix this with an **end-to-end topology plan** covering per-zone data/voter group placement, storage-domain isolation, resilient client discovery, N+AZ headroom, backup/PITR, safe maintenance, fault injection, and a runbook.

## 32. Topology Design and Deployment Checklist

### 32.1. Objectives and Failure Model

1. Have you documented which **single-host, rack, AZ, region, and network partition** failures the system must survive?
2. Did you separate **read availability**, **write availability**, and durability of acknowledged writes?
3. Are p95/p99 and error-rate SLOs defined for degraded steady state?
4. Are separate RPO/RTO targets defined for AZ loss vs region loss?
5. Are failure conditions **not** supported explicitly documented?
6. Is backup/PITR designed for logical corruption/deletes?

### 32.2. Data and Quorum Placement

7. Do you have an inventory of host/rack/AZ/region/storage/power/network dependencies?
8. Does every replication group have data-bearing copies matching RF?
9. Do the copies of **each shard/partition** span the required failure domains?
10. Was quorum evaluated for each failure scenario?
11. Were data quorum and metadata/voting quorum evaluated separately?
12. Could a witness/arbiter be miscounted as a full data replica?
13. Are leaders/coordinators concentrated in one AZ?
14. Is term/epoch/fencing in place against split-brain?
15. Are the engine's read/write concerns and failure behaviors understood?
16. Are group placements audited after failover/rebalance?

### 32.3. Capacity

17. Does normal utilization preserve N+1 and N+AZ headroom?
18. Was capacity measured across **CPU/RAM/cache/disk IOPS/throughput/network**?
19. Was p99 tested under AZ loss at **peak load**?
20. Are hot shards/partition skew modeled instead of assuming uniform load?
21. Is there enough free storage/compaction headroom to rebuild?
22. Is replication/rebalance bandwidth throttled so it does not break user SLOs?
23. Are index/WAL/tombstone/snapshot/backup overheads accounted for?
24. Are connection quotas and API autoscale rollouts budgeted?
25. Does sufficient app/ingress/cache capacity remain after an AZ loss?

### 32.4. Kubernetes / Infrastructure

26. Do `topology.kubernetes.io/zone` and infra labels match real AZs?
27. Do anti-affinity/topology spread rules target the right **replica group labels**?
28. Do hard scheduling constraints have enough node/AZ capacity to avoid Pending pods?
29. Do StatefulSet/PVC/CSI StorageClasses have matching zone affinity?
30. Are `WaitForFirstConsumer` and storage provisioning timing understood?
31. Is it understood that PDBs only control voluntary disruptions?
32. Does the database operator understand cluster membership/quorum/readiness?
33. Do rolling upgrades/decommissions verify catch-up before advancing to the next node?
34. Do seeds/DNS/credentials/KMS/routers have any single-AZ point of failure?
35. Were VM/SAN/power domains checked outside the scheduler?

### 32.5. Java Client and Correctness

36. Does the driver have discovery endpoints across multiple AZs and the right topology mode?
37. Have you tested **Java cold-start while an AZ is already down**?
38. Do read policies distinguish latency locality from stale-replica eligibility?
39. Do writes have deadlines and retry budgets coordinated across gateway/app/SDK?
40. Are idempotency/conditional mutations/outcome lookups implemented for write timeouts?
41. Are there metrics separating logical requests from DB attempts and connection creation storms?
42. Are in-flight requests/queues bounded during failover?
43. Does the client avoid hard-coding an old primary IP?

### 32.6. Multi-Region and Recovery

44. Is AZ HA distinguished from region DR?
45. Are cross-region sync/async modes and actual RPO accurately understood?
46. Do region promotion, fencing, and rollback/reconciliation procedures exist?
47. Do active-active conflicts have domain resolution and authority rules?
48. Are cross-AZ/cross-region latency and egress costs bounded?
49. Is rebuild/catch-up time measured, not just estimated from raw copy speed?
50. Are post-AZ-return recovery and placement drift verified?

### 32.7. Observability and Testing

51. Is there a dashboard for per-shard copies/health/leader AZ?
52. Is there a dashboard for voter/data quorum and metadata health?
53. Are network latency/loss/replication backlog tracked per route?
54. Are per-node free disk, IOPS, fsync, compaction, and memory metrics tracked?
55. Is there an alert when replica placement loses diversity?
56. Does the fault matrix test **losing each AZ**, not only the leader's AZ?
57. Are 1+2 network partitions and safety/fencing tested?
58. Is voluntary maintenance tested while the cluster is already degraded?
59. Are regional recovery and isolated backup/PITR restores tested?
60. Is there a clear on-call runbook/owner when quorum or an AZ is impacted?

## 33. Conclusion

Designing a sound NoSQL topology is not guessing a node count. It means placing **data replicas, voting/control-plane members, and application dependencies** across **truly independent failure domains**, while proving the system still meets consistency and capacity requirements after any committed failure.

Key takeaways:

- **Replication does not equal fault isolation.** Three copies in one AZ still fail together if that AZ goes down.
- **Sharding does not equal replication.** Each shard needs its own placement and quorum.
- **Quorum depends on voters, data-bearing members, roles, and placement.** Having enough votes does not always guarantee durability or write capacity.
- **Failure domains go beyond VMs.** Racks, power, network, storage controllers, AZs, regions, credentials, and operational configuration all introduce correlated risks.
- **N+AZ capacity is an operational requirement.** A cluster with quorum yet stuck at 90% CPU or full disk cannot honor latency/availability SLOs.
- **Multi-region DR does not mean synchronous zero-loss.** Active–passive async has an RPO window; active–active requires conflict resolution.
- **Kubernetes labels, anti-affinity, topology spread, PDBs, and StatefulSets solve only part of the problem.** You still need database-aware replication/membership and storage topology.
- **Java clients must be topology-aware.** Multiple seed endpoints, driver discovery, bounded retries, and idempotency determine end-to-end failover.
- **Maintenance, scaling, and recovery can break HA themselves** if quorum/catch-up are not verified after each step.
- **Backups/PITR remain essential** because replicas propagate logical deletes and corruption too.
- **Real fault testing across every AZ** under peak workload, cold-start, node rebuild, and network partition is what proves resilience.

Before approving a NoSQL cluster, answer with diagrams and measured evidence:

> **"If any single failure domain we commit to surviving is lost, how many data copies remain for every shard; do metadata/voting groups retain quorum; can the application still connect to eligible members; and does remaining capacity meet SLOs during both failover and recovery?"**

Only once that question is answered completely is a topology a **verifiable fault-tolerant design**, rather than merely a cluster with many machines.
