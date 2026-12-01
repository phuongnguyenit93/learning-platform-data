# Checking Topology, Fault Tolerance, and Recovery Mechanisms

When selecting a NoSQL system for a real-world application, asking "does the database support replication?" is **not enough**. A three-node cluster can still stop serving when an availability zone (AZ) is lost; a managed service with multiple copies may still miss the application's **Recovery Time Objective (RTO)** if restoring requires provisioning a new table and changing connection settings. A cluster that automatically elects a leader may continue accepting reads while temporarily rejecting writes, and a surviving replica might still lack a write whose ACK the client already received depending on durability configuration.

Evaluating topology, fault tolerance, and recovery means **identifying where data and coordination authority actually reside, modeling plausible failures, cross-checking stated guarantees, and then testing them under controlled load and faults**. Never pick a NoSQL store just because its cluster diagram shows multiple boxes or its docs say "highly available".

For example, a car rental service has requirements:

- Never create two valid bookings for the same car at the same time.
- Customers who have paid must see the accurate status on the authoritative read path.
- Search and analytics can update with lag under a separate SLO.
- Losing one node or one AZ must not stop the entire system from accepting bookings longer than committed.
- Recovery must work when an operator accidentally deletes data, not only when a server crashes.
- Fault tolerance and operational costs must fit within budget.

One solution may excel for catalog/search yet be unsuitable for holding exclusive vehicle booking state. Another may offer strong consistency yet carry high cross-region latency and write costs. This lesson helps **evaluate and select** based on concrete conditions rather than product slogans.

**Context:** Module **Database NoSQL**, chapter **Evaluation and Selection**, lesson **Checking Topology, Fault Tolerance, and Recovery Mechanisms**.

## Learning Objectives

After this lesson, you will be able to:

1. Read and draw **logical, physical, and request-path topologies** for a NoSQL cluster.
2. Identify **failure domains** across node, process, disk, rack, AZ, region, and control plane.
3. Distinguish **replica, shard/partition, quorum, leader, coordinator, and metadata service**.
4. Estimate quorum survival and remaining capacity when one or more components fail.
5. Evaluate **consistency, durability, and availability** of read/write paths during failover.
6. Distinguish **node replacement, replica repair, backup, PITR, and disaster recovery**.
7. Define and measure **RPO, RTO, failover time, catch-up time, restore time, and recovery confidence**.
8. Design **PoC/chaos tests with pass/fail criteria** tailored to each system's version and configuration.
9. Build a decision matrix comparing MongoDB, Cassandra, DynamoDB, Redis, OpenSearch, Cosmos DB, or other options against business requirements.
10. Spot when a "multi-node" diagram still hides a **single point of failure**.

> **Principle:** **Fault tolerance is a property of the entire serving path** — including data nodes, quorum, metadata, DNS/routing, application, network, IAM/KMS, backups, and operator workflows. A single component without a fallback can prevent a multi-replica cluster from meeting its commitments.

---

# Part I — Understanding Topology Before Selecting a Product

## 1. What Is Topology?

In distributed NoSQL contexts, **topology** describes how system components are organized and connected:

- Which nodes/processes participate in serving data.
- By which rules data is **partitioned/sharded**.
- How many **replicas** each partition has and where they sit.
- Who accepts writes/reads, who coordinates metadata, or who elects leaders.
- Which nodes clients reach via drivers, routers, or gateways.
- How many racks/AZs/regions exist and what networks link them.
- Where backups, snapshots, and WAL/commit logs live.
- Which flows govern node replacement, shard migration, recovery, or failover.

A config table stating only `replicationFactor=3` is insufficient to tell whether all three replicas accidentally share the same failure domain.

### 1.1. Three Topology Layers

| Layer | Question | Example |
| --- | --- | --- |
| **Logical** | Which keys belong to which partition/shard? Who is replica/leader? | Range A on shard 1, two copies |
| **Physical** | Which processes, disks, VMs, racks, AZs, and regions hold the data? | Node 1 in AZ-a, node 2 in AZ-b |
| **Service path** | How do requests travel from client through router, network, auth, and control plane to data? | Java API → private endpoint → mongos → shard primary |

### 1.2. Why All Three Matter

If logical replica placement is sound yet the network load balancer is a single non-redundant instance, the service path still has a single point of failure. If the application spans two regions while the database sits only in region A, region B is not automatically complete DR.

---

## 2. Draw the Topology Diagram Before Filling Scorecard Numbers

A simple diagram for a three-replica cluster:

```text
                   Java Booking API
                         |
                 Cluster-aware driver
                         |
               +---------+---------+
               |                   |
            Region X            Region Y
           Production          DR / backup
               |
       +-------+-------+
       |       |       |
      AZ-a    AZ-b    AZ-c
       |       |       |
      DB-1    DB-2    DB-3
       \       |       /
        Replica / quorum
```

This diagram is **only a shape**; it does not yet prove quorum, synchronous commits, or RTO.

### 2.1. Add Necessary Metadata

For every node/link, record:

```text
role: leader / follower / coordinator / router / manager
dataOwnership: which ranges / slots / shards
replicaPlacement: node -> AZ -> region
writeAck: exact policy
readRouting: exact policy
network: RTT and bandwidth
capacity: CPU, memory, disk IOPS, throughput
recovery: rebuild source and estimated time
```

### 2.2. Do Not Draw "3 Databases" as 3 Independent Copies If Data Is Sharded

A 3-shard cluster where each shard has only one copy has **3 nodes yet zero redundancy per shard**. Losing one node loses read availability for part of the dataset.

---

## 3. Sharding Differs from Replication

**Sharding/partitioning** splits data by key/range/hash to scale capacity and throughput.

**Replication** creates copies of the same logical partition to raise availability/durability/read capacity per protocol.

```text
Dataset
  |
  +--- Shard A --- Replica A1 (AZ-a)
  |            \-- Replica A2 (AZ-b)
  |            \-- Replica A3 (AZ-c)
  |
  +--- Shard B --- Replica B1 (AZ-b)
               \-- Replica B2 (AZ-c)
               \-- Replica B3 (AZ-a)
```

### 3.1. Questions to Ask

- How many logical shards exist?
- Is the replication factor counted **per shard** or cluster-wide?
- Does each AZ hold a replica of every shard or only a subset of shards?
- When a replica is unavailable, at what consistency level can the shard still read/write?
- When auto-sharding splits, how is new data distributed?

### 3.2. Partitioning Does Not Mean Even Load Distribution

A 10 GiB shard receiving 30,000 writes/s can be much hotter than a 300 GiB shard receiving 100 writes/s. Topology evaluation must account for both **data skew and traffic skew**.

---

## 4. Failure Domain: Boundaries That Can Fail Together

A **failure domain** is a group of components at risk of failing simultaneously from a shared root cause.

Examples:

1. **Process/container** crash.
2. **VM/physical host** failure.
3. **Disk/storage volume** failure.
4. **Rack/power/network switch** loss.
5. **Availability zone** isolation.
6. **Region** outage.
7. **Cloud account/control plane/IAM/KMS** incident.
8. **Application/operator logic bug** replicated across all regions.

### 4.1. Replication Does Not Help When Replicas Share a Domain

```text
Poor placement:
Host X / AZ-a:
    Replica 1
    Replica 2
    Replica 3
```

Three replica processes on the same host cannot survive host loss.

### 4.2. Zone Spread

```text
Better placement for one-zone outage:
AZ-a: replica 1
AZ-b: replica 2
AZ-c: replica 3
```

Still verify **network paths, quorum, consistency settings, and post-failure capacity**. A tidy diagram does not guarantee the system keeps meeting SLOs.

### 4.3. Independent Backup Failure Domain

Backup copies on the same disk, credentials, or delete permissions as the source cannot protect against many incident classes. DR must account for admin mistakes and ransomware.

---

## 5. Minimum Topology Inventory Table

| Component | Location / Failure Domain | Role | Impact If Lost |
| --- | --- | --- | --- |
| Java API | AZ-a/b/c | Client requests | Loss of partial API capacity |
| DB replica A | AZ-a | Shard 1 leader or peer | Requires failover/repair |
| DB replica B | AZ-b | Shard 1 follower or peer | Reduced redundancy |
| DB replica C | AZ-c | Shard 1 follower or peer | Reduced redundancy |
| Router/gateway | AZ-a/b/c? | Routing to shards | Potential SPOF |
| Metadata/control nodes | AZ-a/b/c? | Cluster membership | May halt cluster coordination |
| DNS/service discovery | Multi-AZ? | Endpoint discovery | Clients cannot find new leader |
| Secret/KMS | Region/service | Decrypt/auth | DB has data yet is inaccessible |
| Backup storage | Other region/account? | Historical recovery | Cannot restore on region loss |
| Monitoring/incident channel | Independent failure domain? | Operations | Loss of detection/remediation |

### 5.1. Do Not Forget Dependencies Outside the Database

A running DB where the app cannot refresh credentials, the load balancer still points at a dead node, or KMS cannot decrypt volumes still looks like an outage to users.

---

## 6. Control Plane and Data Plane

The **data plane** typically handles reads, writes, and data replication.

The **control plane** typically manages topology, leadership, shard placement, metadata, scaling, and configuration.

```text
                        Control plane
                membership / topology / config
                            |
                            v
Client -> router/driver -> data plane -> storage replicas
```

### 6.1. Can Data Keep Serving When the Control Plane Fails?

Depends on design. Some systems keep reading/writing on a stable topology while disallowing membership changes; some operations require metadata quorums; some managed services completely abstract this layer.

### 6.2. Do Not Infer Control-Plane Availability from Data Replicas

Three data nodes may not help if a single metadata manager or sole router dies. Evaluate topology across **every component required by the committed API path**.

---

## 7. Leader–Follower and Leaderless Are Two Design Families

### 7.1. Leader–Follower (Common Model)

```text
         Client writes
               |
               v
             Leader
           /        \
       Follower 1  Follower 2
```

A leader/coordinator sequences writes; followers apply replication. When the leader dies, the system may need election, catch-up, and rerouting.

### 7.2. Leaderless/Multi-Coordinator (Engine-Dependent)

```text
Client -> Coordinator
          /   |   \
        R1    R2   R3
```

The coordinator sends requests to a replica set per consistency policy. There is not necessarily a single leader for all writes in a partition, yet you must understand conflict resolution, timestamps, quorums, and repair.

### 7.3. Do Not Force Every NoSQL Store into Two Simple Shapes

Some products have leaders **per shard**, some use consensus for metadata, and some use local leaders with cross-region async replication. Read the exact architecture for your version/edition.

---

# Part II — Quorum, Placement, and Fault Tolerance

## 8. Majority Quorum in Consensus Groups

In a **majority-based consensus group** with \(N\) voting members, a majority quorum has size:

\[
Q = \left\lfloor \frac{N}{2}\right\rfloor + 1.
\]

Under an ideal model where all other components qualify, at most:

\[
f = N-Q
\]

voting members can be lost while retaining a majority.

| Voters \(N\) | Majority \(Q\) | Voters Lost Tolerated in Quorum Model |
| ---: | ---: | ---: |
| 1 | 1 | 0 |
| 2 | 2 | 0 |
| 3 | 2 | 1 |
| 4 | 3 | 1 |
| 5 | 3 | 2 |
| 7 | 4 | 3 |

### 8.1. Why Can Two Voters Not Tolerate Losing One?

If \(N=2\), majority requires 2. Losing one voter leaves one, short of a majority.

### 8.2. Majority Does Not Mean the Application Always Serves

Quorum may exist while:

- Leader election takes several seconds.
- Clients have not refreshed routing.
- Remaining nodes' storage/disks saturate.
- A shard lost necessary data.
- A service outside the DB is down.
- Consistency rules reject requests.

Quorum is only **one condition**, not the entire system SLO.

---

## 9. Placement Matters More Than Adding Voters

Same 5 voters, placed differently:

```text
Bad:
AZ-a: 3 voters
AZ-b: 1 voter
AZ-c: 1 voter

Lose AZ-a -> 2 of 5 remain -> NO majority.
```

```text
More balanced:
AZ-a: 2 voters
AZ-b: 2 voters
AZ-c: 1 voter

Lose AZ-a -> 3 remain -> majority.
Lose AZ-b -> 3 remain -> majority.
Lose AZ-c -> 4 remain -> majority.
```

### 9.1. Still Check Leader Placement and Data Ownership

Voters may vote on metadata without holding all data. Never infer from control-node majority that every shard still has a valid replica.

### 9.2. Distinct Hosts, Power, and Network

An AZ with multiple hosts tolerates single-host failures yet cannot survive a zone-wide event. Match the failure domain to the desired SLO.

### 9.3. "Multi-AZ" Semantics Differ from Surviving Region Loss

Multiple AZs inside one region improve intra-region fault isolation without automatically creating a replica in a second region.

---

## 10. Replica-Counting Read/Write Quorums

In classic quorum models with replication factor \(RF=N\):

- Write quorum uses \(W\) replicas.
- Read quorum uses \(R\) replicas.

Common intersection condition:

\[
R + W > N.
\]

For example, \(N=3\) with \(R=2, W=2\) gives \(R+W=4>3\).

### 10.1. Quorum Intersection Is Not Universal Proof of Linearizability

You must also inspect:

- Which replicas were actually contacted.
- Timestamps/versioning/conflict resolution.
- Concurrent writes and last-write-wins.
- Hinted handoff, sloppy quorums, or availability fallback modes if present.
- Read repair/anti-entropy.
- Client driver retries and unknown outcomes.
- ACK definitions and execution ordering.

Therefore never look solely at \(R+W>N\) and conclude every write in Cassandra or another quorum store is linearizable.

### 10.2. Per-DC Quorum or Cluster-Wide?

A system may use `LOCAL_QUORUM` within one datacenter. That differs from synchronously ACKing across all regions. Read docs and verify routing.

---

## 11. Connecting Quorum to Latency and Availability

Assume three replicas across three regions with substantial inter-region RTT.

If writes require ACKs from a majority including a remote-region replica, minimum latency can be governed by cross-region round trips. If waiting only for local ACKs, latency drops yet durability/visibility during region loss may be weaker.

### 11.1. Trade-offs

| Decision | Benefit | Trade-off |
| --- | --- | --- |
| Intra-region quorum | Lower latency | Does not protect against region failure |
| Synchronous cross-region commit | Reduces lost-ACK risk per protocol | Latency, cost, partition availability |
| Async cross-region replication | Lower write latency normally | Regional RPO may exceed 0 |
| Multi-writer regions | Local write availability | Complex conflicts/ordering/invariants |
| Reads from local async replica | Low latency | Staleness/freshness requires contract |

### 11.2. Do Not Invoke "CAP" as a Substitute for Design

During a network partition, the system must decide which operations still confirm to preserve consistency or accept weaker contracted behavior. Even in normal operation, latency–consistency trade-offs apply. Specify **operation, mode, failure case, and consequence** instead of slapping on a simple "CP/AP database" label.

---

## 12. Evaluating Split-Brain and Write Authority

**Split-brain** in practice is the risk that two groups of components both believe they hold authority to serve an exclusive operation, or clients write to uncoordinated authorities.

Example:

```text
Before partition:
  Leader A receives writes.

Network split:
  A isolated, B/C elect B.
  Stale client continues writing to A.
```

### 12.1. An Old Leader Must Not Continue Exclusive Writes After Losing Authority

A proper consensus design uses rules/fencing to prevent two leaders from committing conflicting writes under the contract. Even then, clients may still see timeouts, connection resets, or ACKs whose durability semantics must be analyzed.

### 12.2. Fencing Tokens

For external resources, you may need a monotonically increasing **epoch/term/generation** checked by the sink authority. A plain lease TTL does not stop a stale worker from sending requests after ownership moved.

### 12.3. Multi-Writer Is Not Synonymous with Split-Brain

If a system intentionally accepts writes in multiple regions with conflict resolution, that can be a valid design. Yet an invariant like "only one booking per vehicle" needs stronger protocols than last-write-wins.

---

## 13. Tolerating Node Loss Differs from AZ or Region Loss

A system may have three replicas on three nodes, all sitting in AZ-a.

| Incident | Survival Under This Placement |
| --- | --- |
| One process dies | Two replicas may remain |
| One host dies (if replicas on separate hosts) | Two may remain |
| AZ-a lost | All three lost |
| Region containing AZ-a lost | All three lost |
| Accidental delete replicated | May delete across all three |

### 13.1. Distinguish Three Goals

- **Node HA:** survives losing one or more nodes.
- **Zone HA:** survives losing an entire AZ.
- **Region DR:** can recover/continue in another region.

### 13.2. A Standby Region with Data Alone Lacks Full Service

Application DR needs DNS, LBs, IAM, secrets, database endpoints, service dependencies, network connectivity, payment integrations, and observability. Having a DB replica in another region is not enough.

---

## 14. Calculating Capacity When an AZ Is Lost

Suppose peak workload is **5,400 requests/s**. Three AZs, each with sustainable capacity of **2,000 requests/s**, totaling 6,000 requests/s when healthy.

If one AZ is lost:

\[
C_{\mathrm{remaining}} = 2\times2000 = 4000\ \mathrm{requests/s}.
\]

However:

\[
L_{\mathrm{peak}}=5400>4000.
\]

The cluster **still has nodes** yet lacks capacity to serve the traffic.

### 14.1. To Survive Losing One AZ

If 5,400 requests/s must be handled by the two remaining AZs, minimum capacity per AZ is:

\[
C_{\mathrm{perAZ}}\geq \frac{5400}{2}=2700\ \mathrm{requests/s}.
\]

That is theoretical capacity with zero headroom. To retain roughly **15% spare capacity post-AZ loss**, you need:

\[
2C_{\mathrm{perAZ}}\times0.85 \ge 5400
\quad\Rightarrow\quad
C_{\mathrm{perAZ}}\geq3176.48.
\]

In this example, plan at least around **3,200 requests/s per AZ** after accounting for routing, data placement, and real bottlenecks.

### 14.2. Do Not Count QPS Alone

Capacity is constrained by CPU, IOPS, disk throughput, network, connections, memory, compaction, and replication catch-up. One request can cost 100× another.

---

## 15. N-1 Capacity and Degraded Modes

**N-1 capacity planning** checks whether the system handles workload when losing one unit per the failure model.

If you must survive **losing an entire AZ**, N-1 must be calculated at the **AZ level**, not merely losing one VM.

### 15.1. Post-Incident Service Levels

- **Full function:** all APIs meet SLOs.
- **Degraded-but-correct:** pause analytics/reindexing while still taking bookings safely.
- **Read-only:** pause writes while reads meet contracts.
- **Fail closed:** reject operations that cannot uphold invariants.
- **Unavailable:** fails to meet targets.

### 15.2. Degraded Modes Must Be Designed Upfront

Example:

```text
Search recommendation -> can be paused temporarily.
Booking read -> prefer canonical source.
Confirm/capture payment -> do not run if uniqueness/idempotency cannot hold.
```

Never read a stale cache to confirm a vehicle is free if the invariant is unprotected.

---

## 16. Failure Matrix: One Node, One AZ, One Region

| Scenario | Decisive Questions |
| --- | --- |
| One data node stops | Which shards lose a replica? Does quorum hold? Auto-rebuild? |
| One leader stops | Election time? Old leader fenced? Client reconnect? |
| One follower stops | Do writes/reads degrade? Is catch-up history sufficient? |
| Metadata leader stops | Can cluster keep serving? How long to elect a new one? |
| One AZ lost | Does every shard retain replicas/quorum? Sufficient capacity? |
| One AZ network-partitioned yet alive | Which partition accepts writes? Split-brain prevention? |
| Region lost | DNS/DR routing? RPO/RTO and data residency? |
| Cross-region link disrupted | How do local/remote writes react? |
| One disk full | Write stalls? Rebalance/cleanup headroom? |
| Control plane unreachable | Does data plane keep running? Can we scale/failover? |
| KMS/IAM failure | Do reads/writes or startup/recovery require keys/roles? |
| Backup deleted or corrupted | Immutable/offline copy? Latest restore test? |
| Operator logic error | Where is PITR or clean point snapshot? |

### 16.1. Pick the Right Failure Model Before Scoring

A business needing only host-loss tolerance can pick a simpler topology than one requiring cross-region active-active. Do not pay for unneeded capabilities, yet never substitute "the product supports it" for the actual deployed config.

---

## 17. Common Shared Yet Overlooked Failure Domains

Frequently missed correlated failures:

- All replicas share an OS image with a bug.
- Same DB version hitting a compaction bug.
- Shared DNS/service-discovery control plane.
- Shared IAM credential/KMS key revoked.
- Same cloud account hitting a quota or bad policy.
- A cron job accidentally deleting data across all regions.
- Shared network firewall rule blocking replication.
- Same storage class/capacity profile throttled.
- Same backup repository as the source.
- Simultaneous application rollout across all zones.

### 17.1. Multi-AZ Does Not Eliminate Common-Mode Failures

AZ distribution protects against one class of physical faults, not automatically against deploy bugs or credential compromise.

### 17.2. Assess Blast Radius of Changes

A cluster-wide compaction config, schema, or credential change can cause an outage even if the topology handles node loss well. Roll out canary per AZ/rack with rollback.

---

# Part III — Read/Write Paths During Failures

## 18. Write ACKs and Durability Must Be Defined

A client may receive:

```text
WRITE -> ACK
```

Yet `ACK` can mean very different things:

- Coordinator received the request.
- One replica wrote to memory.
- One node persisted per storage semantics.
- A quorum confirmed.
- Transaction committed per protocol.
- Multi-region replication completed.

### 18.1. Do Not Infer from HTTP 200

An HTTP 200 from an API wrapper does not prove the DB achieved required durability if the app responds before futures/commits complete.

### 18.2. Verification Test

In an approved test:

1. Write unique values and capture ACKs.
2. Record exact write options.
3. Immediately inject node/leader failure.
4. Post-failover, read from the stated canonical path.
5. Check which ACKed writes remain present.
6. Compare against the configuration's durability guarantee.

A missing post-ACK record may or may not violate the contract depending on ACK level and fault assumptions.

---

## 19. Read Consistency by Topology

Read sources can be:

- Leader/primary.
- Follower/secondary.
- Quorum read.
- Local replica in another AZ.
- Cross-region async replica.
- Materialized view.
- Cache/read model/search index.

### 19.1. What Must Be Recorded in the Evaluation

```text
read mode / read concern / consistency level
route and preferred region
session or causal token
observed revision/commit position
replication lag and read freshness
```

### 19.2. The Fastest Read Path May Not Fit the Invariant

Checking availability in a cache may return "car free" while the canonical database already reserved it. The booking API still needs a conditional/authoritative protocol to prevent double-booking.

### 19.3. Do Not Equate Physical Replicas with Logical Read Models

A secondary holding a data replica has different replication semantics from an OpenSearch index updated via CDC. Keep two separate SLOs.

---

## 20. Failover Is More Than Leader Election

A typical timeline:

```text
T0  Leader becomes unreachable
T1  Cluster detects failure
T2  Election/ownership decision finishes
T3  Data path becomes writable again
T4  Client drivers discover new route
T5  API error/timeout rate returns to SLO
T6  Old replica repaired/replaced
```

### 20.1. Failover Time from the User's Perspective

Do not measure only \(T_2-T_1\). A realistic SLO measures:

\[
T_{\mathrm{serviceRecovery}}
=
T_5-T_0.
\]

### 20.2. Replica Recovery Can Extend Far Beyond Service Recovery

At T5 the API meets SLO yet the cluster still runs with 2/3 replicas. T6 may take hours. During that window, **redundancy is not yet fully restored**.

### 20.3. Distinguish Failover from Disaster Restore

Failover uses surviving replicas, primarily serving availability. Restore uses backups/history to recover data when replicas are lost or logically corrupted.

---

## 21. Client Discovery and Routing After Failover

The cluster elected a new leader, yet the Java driver might:

- Keep connection pools open to the old endpoint.
- Cache stale topology metadata.
- Wait for DNS TTL expiration.
- Retry without jitter.
- Lack connect timeouts or server-selection timeouts.
- Close/open connections en masse, causing a stampede.
- Read from a stale replica under a wrong fallback policy.

### 21.1. Test Using the Real Driver

Do not just ping nodes via shell. Run an API/driver workload using the exact production JVM/driver/configuration and measure results.

### 21.2. Connection Timeout Is Not Operation Deadline

One request can hit connect timeout + retry + server selection + read timeout, blowing past the API SLO without an **end-to-end deadline**.

### 21.3. Never Retry Unboundedly

During election, retry storms can overload the recovering cluster. Use backoff + jitter, bounded retry budgets, and idempotency.

---

## 22. Timeout After Write: Unknown Outcome

A sequence:

```text
Client sends WRITE booking-42
    |
    v
DB commits
    |
    x response lost during failover
    |
Client sees TIMEOUT
```

The client **does not know** whether the write occurred.

### 22.1. What the Application Needs

- Stable request ID / idempotency key.
- Conditional writes or uniqueness constraints.
- Status lookup by operation ID before/during retry.
- Never charge a card again solely due to timeout.
- Audit trail of accepted/committed requests.

### 22.2. Do Not Treat Every Timeout as a Failed Write

If the app calls `chargeCard()` or `reserve()` again with a fresh ID, it can create double charges/double bookings. Topology failover must be tested with full business semantics.

---

## 23. Leader Fencing and Write Safety

If node A loses leadership, it must not keep committing writes as a valid leader once quorum has moved to B.

### 23.1. Questions

- Where is term/epoch/lease authority managed?
- During a network partition, which side accepts writes?
- Is the old leader rejected upon returning?
- Can clients send stale ownership metadata?
- Do external side effects need fencing tokens?

### 23.2. Leases Are Insufficient If External Resources Do Not Check Them

Worker A holds an expired lease yet still writes to an external sink. If the sink does not enforce fencing/conditional versions, split ownership can happen outside the DB even when DB elections work.

### 23.3. Do Not Claim Strong Failover Consistency from Marketing Docs Alone

Verify exact read/write configuration, leader election behavior, and committed-history guarantees via docs + PoC.

---

## 24. Availability Differs from Data Preservation

| Situation | Availability | Durability / Correctness |
| --- | --- | --- |
| Read-only during network partition | Writes unavailable | Can protect consistency |
| Accept local writes in each region | Writes may stay available | Needs conflict resolution/invariant model |
| Stale replica reads | Fast read availability | May violate RYW |
| ACK before durable commit | Good latency/throughput | Risk of losing writes on crash |
| Majority ACK + strict read path | May slow/pause on quorum loss | Stronger guarantees per protocol |

### 24.1. Choose by Business Need

Booking confirmation usually requires correctness first; search/recommendations can accept staleness or degraded availability. Never pick one consistency mode for every use case merely for config simplicity.

---

# Part IV — RPO, RTO, and Recovery Scenarios

## 25. RPO and RTO Must Be Bound to Failure Types

**RPO (Recovery Point Objective)**: maximum acceptable time window of data loss.

**RTO (Recovery Time Objective)**: maximum acceptable time to restore defined service.

However, separate them:

```text
RPO after one-node failure
RPO after one-zone failure
RPO after region loss
RPO after logical delete / corruption
```

Majority replication can yield very low RPO on node loss yet cannot undo a replicated delete.

### 25.1. Well-Defined SLO Example

| Incident | Target RPO | Target RTO | Recovery Direction |
| --- | --- | --- | --- |
| One data node lost | Zero loss of acknowledged critical writes | 2 minutes | Replica failover |
| One AZ lost | Zero loss of acknowledged critical writes per scope | 10 minutes | Zone failover |
| Region lost | Max 5 minutes | 60 minutes | Regional DR |
| Accidental deletion | Max 10 minutes | 4 hours | PITR + reconciliation |

Figures are **illustrative**, not default SLOs or product capabilities.

### 25.2. Do Not Measure RPO by Replica Lag Alone

If logs are not durably archived, `replicationLag=0` still does not prove a historical restore point exists before a logical delete.

---

## 26. RTO Consists of Multiple Intervals

A planning calculation:

\[
RTO_{\mathrm{observed}} \approx
T_{\mathrm{detect}}
+
T_{\mathrm{decide}}
+
T_{\mathrm{provision}}
+
T_{\mathrm{restore}}
+
T_{\mathrm{verify}}
+
T_{\mathrm{cutover}}.
\]

Steps can overlap; the sum is an estimate rather than a strict mathematical identity across every workflow.

### 26.1. Cluster-Wide Restore Example

```text
Detect:            5 minutes
Select clean point: 10 minutes
Provision:         20 minutes
Restore data:      90 minutes
Verify:            30 minutes
Cutover:           15 minutes
------------------------------
Total sequential: 170 minutes
```

If target RTO is 60 minutes, the current topology/backup architecture fails even if the restore tool itself works properly.

### 26.2. Verification Cannot Be Skipped

A cluster starting up does not mean data, schemas, ACLs, indexes, TTLs, CDC, or payment reconciliation are valid.

---

## 27. Recovery Paths: Failover, Rebuild, and Restore Differ

| Mechanism | Purpose | Data Source | Watch Out For |
| --- | --- | --- | --- |
| **Failover** | Switch serving node/owner | Surviving replica/quorum | Election, client routing, ACK semantics |
| **Replica rebuild** | Replace failed replica, restore redundancy | Healthy replica + log/snapshot | Catch-up window, stream pressure |
| **Repair/anti-entropy** | Fix replica divergence | Digest compare/stream across replicas | Tombstones, I/O, consistency |
| **Rebalance/reshard** | Balance load or move data placement | Range/chunk/slot migration | Copy/cutover/old-copy cleanup |
| **Backup restore** | Recover from historical copy | Snapshot/full/incremental | RPO, integrity, KMS, RTO |
| **PITR** | Pick recovery point within window | Managed history or snapshot + logs | Retention, consistent cut |
| **Business reconciliation** | Restore cross-service invariants | Ledgers/events/external providers | Does not auto-rewind with DB |

### 27.1. Do Not Use Repair as Backup

Repair converges replicas per protocol and can propagate valid deletes/corruption too. It does not magically retrieve last week's clean state.

### 27.2. Do Not Use a Lagging Replica as a Time Machine

A lagging secondary might happen to hold older data yet will continue catching up; it is not a historical recovery plan with a guaranteed RPO.

---

## 28. What Does Restoring from a Snapshot Require?

A recovery manifest should include:

```json
{
  "backupId": "orders-backup-20261114",
  "engine": "product-and-version",
  "sourceCluster": "orders-prod",
  "scope": ["all-bookings"],
  "snapshotPoint": "consistent-checkpoint",
  "logFrom": "position-a",
  "logTo": "position-b",
  "checksumVerified": true,
  "encrypted": true,
  "recoveryKeyRef": "dr-key-alias",
  "targetRegion": "dr-region",
  "lastRestoreDrill": "recorded-test-run-id"
}
```

This is an **illustrative design manifest**, not a vendor schema.

### 28.1. Requirements

- Engine-consistent snapshot/dump.
- Unbroken log chain if PITR is needed.
- Zero archive gaps.
- Matching schema/index/metadata versions.
- Sufficient IAM/KMS/secrets/network.
- Backup in an independent failure domain.
- Sufficient capacity/IOPS/temp disk.
- Runbook to spin up an isolated environment.

### 28.2. Never Restore Directly Over Production

Restoring into a new cluster/table lets you verify before shifting traffic and preserves current data/forensic evidence.

---

## 29. Point-in-Time Recovery Is Not Default in Every NoSQL

Having a WAL/oplog/commitlog/AOF **does not automatically** enable restoring to an arbitrary timestamp.

### 29.1. Conditions

1. Suitable base state.
2. Continuous history after base.
3. Replay protocol honoring transaction/commit boundaries.
4. Supported earliest/latest restorable window.
5. Metadata/cross-shard consistency preserved.
6. Valid retention and permissions/keys.
7. Restore drill verified for exact version/topology.

### 29.2. Managed Services May Have Specific PITR Modes

DynamoDB, Cosmos DB, MongoDB Atlas, and other managed services offer backup options varying by tier/mode/region/config. Verify **enabled prior to incident** and the specific resource's current restorable range.

### 29.3. PITR Rewinding Can Lose Valid Updates After the Recovery Point

If an accidental delete happened at 13:45, restoring to 13:44 may also drop valid bookings/payments made between 13:44 and cutover. Plan selective merge or business reconciliation.

---

## 30. Risk of Replicated Corruption and Deletion

A cluster has three healthy replicas:

```text
Operator runs destructive delete
       |
       v
Leader commits delete
       |
       v
Replicas apply delete
```

Availability remains 100%, yet business data is destroyed.

### 30.1. Why Independent Backups Are Needed

- Application logic bugs.
- Accidental admin deletion.
- Ransomware.
- Propagated corruption.
- Bad schema migrations.
- User privacy deletions requiring controlled history.

### 30.2. Backups Are Only Useful If Restorable

A backup sitting in the same cloud account with shared delete privileges, or missing its KMS key, may be unusable. Evaluations must verify **isolation, immutable retention, restore drills, and business integrity**.

---

## 31. Cross-Service Recovery and Business Transactions

A car rental app may store state across:

```text
Booking canonical DB
    |
    +-- Payment provider
    +-- Email/SMS
    +-- Search index
    +-- Redis cache
    +-- Accounting ledger
```

Restoring the Booking DB to yesterday does not undo payments captured or emails sent today.

### 31.1. Plan Must Cover

- Source of truth per dataset.
- Idempotency keys and transaction IDs.
- Outbox/CDC replay safety.
- Restore epoch/namespace for consumers.
- Reconciling payment/refund/provider states.
- Rebuilding caches/search indexes.
- Preventing re-sending external side effects on replay.
- Re-applying privacy deletions and ACLs before cutover.

### 31.2. Never Promise RPO 0 Enterprise-Wide Just Because the DB Has Quorum

A workflow spanning multiple services needs dedicated reconciliation/saga/ledger mechanisms to keep invariants intact.

---

# Part V — Node, Data, and Redundancy Recovery

## 32. Replica Catch-Up and Log Windows

A replica returning after an outage may need:

```text
Rejoin
  |
  +-- incremental catch-up from log (if history remains)
  |
  +-- initial/full sync from healthy replica (if log gap)
  |
  v
Apply changes
  |
  v
Validate data and eligibility
  |
  v
Resume role under cluster protocol
```

### 32.1. Catch-Up Window

If a node was offline for 6 hours while incremental sync logs only keep 2 hours, a rebuild/full sync or engine-supported recovery is needed. Never allow a node with stale state to serve strong reads.

### 32.2. ETA Depends on Incoming Writes

If the source generates 1,200 changes/s while the replica applies 1,000/s, the backlog grows by 200/s; the replica **will never catch up** at those rates.

### 32.3. Provision Recovery Headroom

The new node consumes network, source disk reads, target disk writes, and compaction. Right after losing an AZ, surviving nodes are already carrying heavier foreground load.

---

## 33. Time to Restore Redundancy (TTRR)

Do not measure **service RTO** alone. Another key metric:

\[
T_{\mathrm{redundancyRestore}}
=
t_{\mathrm{allRequiredReplicasHealthy}}
-
t_{\mathrm{failure}}.
\]

A cluster may resume serving in 30 seconds yet take 5 hours to return to full safe replica count.

### 33.1. Why It Matters

During those 5 hours, a second fault can cause an outage or data loss. Evaluate the **duration of the elevated-risk window**, not just API uptime.

### 33.2. Test Two Closely Spaced Faults

In the lab, simulate losing one node and then another before the replica finishes rebuilding. Never assume "survives two faults" means two faults spaced after full recovery between them.

---

## 34. Anti-Entropy/Repair and Divergent Data

In some NoSQL systems, replication/repair involves:

- Comparing range hashes/digests.
- Streaming missing records.
- Applying version/timestamp resolution.
- Read repair.
- Scheduled background repair.
- Rebuilding indexes/projections.

### 34.1. Repair Is a Heavy Workload

It consumes CPU, disk, network, and temporary storage. A cluster surviving node loss with overly slow repair may run for days in degraded redundancy.

### 34.2. Do Not Confuse Repair with Compaction

Compaction reorganizes on-disk storage structures; repair reconciles replica divergence per protocol. The two are related yet do not replace each other.

### 34.3. Tombstone Safety

In designs using delete markers, purging tombstones too early while a replica is offline can resurrect deleted data. Check retention, repair intervals, and engine-specific rules.

---

## 35. Free Space, Compaction, and Restore Overhead

Migrations/rebuilds/compactions may need **temporary space for both old and new copies** or intermediate files.

### 35.1. Do Not Target Running at 95% Disk Steadily

Even with 5% free in normal state, node recovery/reindexing/snapshots/compaction may fail for lack of temp space, triggering write blocks/stalls.

### 35.2. Capacity Model

An evaluation should specify:

```text
Dataset logical size
Replica factor / storage overhead
Index sizes
Compaction/write amplification
Temporary migration storage
Free disk after one-AZ loss
Backup/snapshot storage
Restore target capacity
Growth headroom 6/12/24 months
```

### 35.3. Auto-Scaling Does Not Create Instant Capacity

Managed services can auto-scale yet face quotas, provisioning latency, hot partitions, or costs. PoCs must measure scaling duration under load and outage.

---

## 36. Shard Movement and Recovery Storms

One node dying can trigger:

- Shard ownership changes.
- Creating new replicas.
- Streaming data from surviving nodes.
- Spikes in disk IOPS and network.
- Load rebalancing.
- Cold cache starts.
- Index refreshes/merges or compactions.

### 36.1. Thundering Herd

If many shards rebuild onto new nodes simultaneously, each source streams concurrently, degrading throughput and spiking foreground latency.

### 36.2. Rate/Concurrency Budgets

Set:

```text
max concurrent recoveries per node
max stream MiB/s per source/destination
disk IOPS budget
minimum free disk
per-shard priority
pause optional reindex/backup jobs
```

### 36.3. Do Not Throttle Recovery Indefinitely to "Keep p99 Pretty"

Prolonging a replica-depleted state is also dangerous. Balance foreground SLOs against redundancy recovery deadlines.

---

## 37. Cross-Region Replication and Conflict Resolution

An active-passive topology:

```text
Region A (active writes)
        |
        | async replication
        v
Region B (DR standby)
```

An active-active topology:

```text
Region A (writes) <----> Region B (writes)
               conflict resolution
```

### 37.1. Active-Passive

Simpler write authority, though RPO may exceed 0 if async. Upon failing over to B, know the last safe position and policy when A returns.

### 37.2. Active-Active

Writing in both regions can improve local availability yet requires handling:

- Concurrent edits on the same key.
- Conflict resolution via version/clock/rules.
- Global unique constraints.
- Idempotency and causal order.
- Network partitions and convergence.

### 37.3. Do Not Use Last-Write-Wins for Exclusive Car Bookings Unverified

If two regions both confirm the same vehicle, picking "whichever booking wrote later wins" cannot fix the business breach after customers paid in both regions.

---

## 38. Data Residency and Topology Choices

Some domains require keeping data inside a specific region/country. Adding replicas/backups in another region can impact:

- PII storage location.
- Cross-border transfer policies.
- Provider/subprocessor access.
- Encryption key locality.
- Logs/telemetry containing data.
- Cross-region read latency and egress costs.

### 38.1. Do Not Inspect Only Primary Data

Backups, CDC, snapshots, support/debug exports, and search projections can all store sensitive data.

### 38.2. Topology Selection Must Align with Compliance

Never score a multi-region deployment "best" if it violates data residency requirements.

---

## 39. Security and Control-Plane Recovery

Frequently missed questions:

- When an AZ is lost, are IAM/STS/DNS/private endpoints still available?
- When a region is lost, does DR have KMS decrypt permissions?
- If backups live only in a compromised account, is there an off-account copy?
- Can the cluster start up if secrets manager is temporarily unreachable?
- Can certificate rotation sever all peer connections simultaneously?
- Do firewall/network policies permit replica catch-up/rebalance/restore?
- Is there audited JIT/JEA admin access or break-glass procedures?
- Could restoring a new environment accidentally expose a public network?

### 39.1. Do Not Trade Security for Restorability

Opening all ports or using root admin keys everywhere is not a sound DR plan. Create dedicated roles, controlled network paths, and test restores beforehand.

### 39.2. A Deleted KMS Key Can Render Backups Useless

Full backup integrity and encryption still cannot save you without the decryption key or DR permissions. Test using **the actual DR personnel/automation credentials**.

---

## 40. Separating Mandatory Criteria from Trade-Off Criteria

In the technology selection process, split criteria into two tiers:

**Hard gates:**

- Survives the committed failure classes.
- Loses zero critical acknowledged writes under that failure model.
- Compliant data residency and security.
- Feasible RPO/RTO with supported restore mechanisms.
- Enforces business invariants.
- Clear owner and acceptable operations path.

**Trade-off criteria:**

- Infrastructure/egress cost.
- Operational complexity.
- Normal read/write latency.
- Scaling and recovery throughput.
- Observability and troubleshooting.
- Automation/backup tooling.
- Support/licensing/vendor lock-in.

### 40.1. Never Use Weighted Scores to Hide a Hard-Gate Fail

A product scoring 9/10 on speed yet unable to enforce booking exclusivity in the chosen topology **must not win** on average score.

### 40.2. Unproven Does Not Mean Pass

If a vendor claims "multi-AZ HA" yet no PoC proved failover on the exact deployment, mark **UNKNOWN / TEST REQUIRED**, never auto-mark pass.

**End of foundations:** Next steps put topology and recovery into a per-NoSQL evaluation matrix, PoC design, fault tests, and evidence-backed selection decisions.
# Part VI — Evaluating Topology by NoSQL Family

## 41. MongoDB: Replica Sets and Sharded Clusters

MongoDB is commonly deployed as:

- **Replica set:** a group of members with election/replication mechanisms.
- **Sharded cluster:** multiple shards, each potentially a replica set, plus routing/metadata infrastructure.
- **Managed MongoDB Atlas:** offers topology, backup, and multi-region options depending on tier/region/config.
- **Self-managed:** the ops team manages placement, backups, upgrades, and networking.

### 41.1. Replica Set Evaluation Diagram

```text
                  Java MongoDB driver
                           |
              Replica set discovery
                           |
          +----------------+---------------+
          |                |               |
         AZ-a             AZ-b            AZ-c
          |                |               |
       Member A         Member B        Member C
        Primary        Secondary       Secondary
          \________________|______________/
               election / replication
```

Illustrative topology; the `Primary` role shifts during failover.

### 41.2. Critical Questions

1. How are voting members distributed across AZs?
2. Are there arbiters or non-data-bearing members? How do they affect quorum?
3. How long do primary stepdowns/elections actually take?
4. What is the Java driver's read preference?
5. Do `writeConcern` (e.g., majority) and `readConcern` (e.g., majority/linearizable as needed) match business contracts?
6. How much lag/commit point/oplog history window remains?
7. If a secondary is offline long enough, does it need an initial sync?
8. How are backups/PITR enabled and verified?
9. If sharded, are config servers and `mongos` HA?
10. When shards move/rebalance, do capacity and data placement respect failure domains?

### 41.3. Sharded Does Not Automatically Mean Better Fault Tolerance

If a shard has only one data-bearing node, losing that node still loses data availability for keys on that shard. Every shard needs its own replica strategy.

### 41.4. Config/Metadata Service

A sharded cluster requires evaluating the **config server replica set, mongos/routers, and metadata update permissions**, not just data shards. A healthy data plane may fail to scale/rebalance properly if metadata/control paths fail.

---

## 42. MongoDB PoC: Primary Loss, AZ Loss, and Restore

A lab plan:

1. Build a representative replica set/sharded topology across real failure domains available in the test environment.
2. Use the production Java driver version with the exact `readPreference`, `readConcern`, and `writeConcern`.
3. Write a sequence of unique booking keys; log every `ACK`, timeout, and unknown.
4. Trigger primary failure via supported tooling.
5. Measure detection, election, driver topology refresh, and API availability.
6. Read back all ACKed writes per the durability contract.
7. Verify client retries create zero duplicate bookings.
8. Track secondary lag and time to return to full replica redundancy.
9. Repeat during index builds/backups/resharding if applicable to production.
10. Restore from backup into a separate cluster; verify data, schemas/indexes, auth, and RPO/RTO.

### 42.1. Metrics to Record

```text
election duration
API write unavailability
read error/latency p99
lost acknowledged writes under tested policy
driver reconnect and retry count
oplog window during recovery
time to full replica health
backup latest restorable point
actual restore time
```

### 42.2. Never Test by Deleting Production Data

Chaos/failover drills must run in approved environments with run IDs, bounded blast radius, and rollback. Never arbitrarily force resyncs/reconfigurations on a customer-serving cluster.

---

## 43. Cassandra: Topology by Tokens, Racks, and Datacenters

Apache Cassandra typically distributes partitions by tokens and replication strategies; clients talk to coordinators rather than having one cluster-wide primary for all writes like leader-based databases.

```text
               Java CQL driver
                     |
          Token-aware / DC-aware routing
                     |
             Datacenter DC-1
           +---------+---------+
           |         |         |
         Rack-a    Rack-b    Rack-c
           |         |         |
         Node A    Node B    Node C
           \         |        /
          Replicas of token range
```

### 43.1. Parameters to Check

- `NetworkTopologyStrategy` and replication factor **per datacenter**.
- Does rack/AZ mapping (snitch) reflect actual physical placement?
- Read/write consistency levels per API.
- Java driver coordinator/replica routing.
- Pending hinted handoff, streaming, compactions, repairs.
- Tombstone retention and repair schedules.
- Node bootstrap/decommission/replace behavior.
- Cross-DC traffic and latency.
- Storage headroom, partition size, hot partitions.
- Snapshot/commitlog archiving and restore workflows.

### 43.2. `LOCAL_QUORUM` Is Local to a DC

A write may be confirmed by a quorum of the local datacenter per consistency policy, not automatically a synchronous commit across all datacenters.

### 43.3. Network Partitions

When too few replicas exist to satisfy the requested consistency level, operations may fail or time out; that can be the right behavior to uphold the consistency contract.

---

## 44. Cassandra PoC: Quorums, Repair, and Node Replacement

Tests:

1. With chosen RF and CL, take down one replica and measure reads/writes.
2. With one rack/AZ lost, verify enough replicas remain for CL.
3. Observe CQL read/write latencies and errors under load.
4. Restart the old node; measure hinted handoff/catch-up per config.
5. Run repair per supported schedule/parameters for the version.
6. Test a node offline longer than the relevant replication/history window.
7. Rebuild/replace a node; measure time to restore full RF.
8. Verify tombstones/TTL never resurrect deleted data.
9. Measure compaction backlog and disk headroom during streaming.
10. Test snapshot restore into an isolated cluster per runbook.

### 44.1. Do Not Treat `nodetool repair` as Magic

Repair consumes substantial I/O and network. Without concurrency controls, a "reliability test" can tank API p99.

### 44.2. Outcomes Depend on Consistency Level

`ONE` may keep serving in scenarios where `QUORUM` rejects requests. Evaluations must specify **which mode meets the application contract**, not just "the database stayed alive".

### 44.3. Be Careful with Counters and LWTs

If workloads use counters, CAS/LWT, or batches, test them separately under their exact semantics. Never extrapolate from regular writes to every operation type.

---

## 45. DynamoDB: Managed Regional Topology and Global Tables

Amazon DynamoDB is a managed NoSQL service, so many physical placement and internal replication details are operated by the provider. Practical evaluation focuses on **service contracts, table/index configuration, resource limits, and tested recoverability**.

### 45.1. Must Distinguish

- Regional tables and intra-region availability provided by the service.
- Global tables / multi-region options where applicable.
- On-demand/provisioned capacity, quotas, and hot-partition behavior.
- Base table vs GSI/LSI read consistency.
- Available and enabled PITR/backup/export/restore.
- KMS/IAM encryption, VPC endpoints/network integration.
- How much region failover/routing the application manages.
- Conflict/concurrency model when writing across multiple regions.

### 45.2. Managed Service Does Not Mean Nothing to Design

Provider-managed disks/nodes do not automatically protect apps from:

- Hot partition keys.
- GSI throttling.
- Capacity quotas.
- Querying an eventual index when business needs strong reads.
- Accidental table/item deletion.
- Applications routing all traffic to a single regional endpoint.
- IAM/KMS/endpoint misconfigurations.
- Cross-region conflicts or stale reads.

### 45.3. PITR and Source of Truth

When PITR is enabled per policy and within the restorable window, you can restore data to a point in time via supported APIs. In many workflows, restore creates a **new table**; the app must execute verification/cutover. Do not equate PITR with Global Tables replication.

---

## 46. DynamoDB PoC: Measuring Availability and Recovery

A test needs:

1. Representative key distributions and realistic item sizes.
2. Peak writes/reads; measure throttling, consumed capacity, and hot keys.
3. Compare strong `GetItem` (where supported by API) vs eventual GSI queries.
4. Competing conditional writes verifying booking uniqueness.
5. For global tables, measure replication lag, conflict behavior, and routing.
6. Test app routing when one region is unreachable under a safe fault model.
7. Confirm PITR is actually enabled on the table.
8. Restore into a new table and measure RPO/RTO.
9. Verify indexes, alarms, IAM, TTL, Streams, autoscaling, and ancillary configs post-restore.
10. Rebuild read models and test consumer offsets post-cutover.

### 46.1. Do Not Score "Service Node Loss" via Unsupported Commands

With managed services, you cannot see or control physical nodes. Instead of trying to break provider backends, test **client-side network loss, endpoint routing, region-level contingencies**, and restore workflows within permitted bounds.

### 46.2. When Real Region Outages Cannot Be Injected

State clearly that the test only proved the application reroutes when region A endpoints are blocked, **not** that the provider upholds every guarantee during a real region outage.

---

## 47. Redis: Primary–Replica, Sentinel, and Redis Cluster

Redis has several deployment models with different failure semantics.

### 47.1. Redis with Sentinel

Uses primary/replicas with Sentinels for monitoring/failover. Evaluate Sentinel quorum/placement, replica promotion, and client discovery.

### 47.2. Redis Cluster

Data is sharded across hash slots; nodes/replicas have distinct roles. Losing a primary can trigger slot failover per cluster mechanisms if replicas and conditions hold.

### 47.3. Async Replication and Durability

Never assume a write ACK on the primary **definitely survives on a promoted replica** in every failure scenario. Safety depends on persistence, replication, failover policies, and supported protocols.

### 47.4. Redis as Cache or Primary Source?

If purely a rebuildable cache backed by a source, losing Redis increases origin load without necessarily losing business data. If Redis is the authority, backup/restore/durability requirements are far stricter.

---

## 48. Redis PoC: Tests That Must Be Separated

| Case | What Must Be Proven |
| --- | --- |
| Primary crash | Failover duration and client reconnect |
| Replica crash | Primary continues serving; recovery/catch-up |
| Sentinel quorum loss | Can a new primary be elected? |
| Redis Cluster primary loss | Slot failover and unavailable slot window |
| Network partition | No two authorities violating contract |
| Write ACK before failover | Durability per persistence/replication policy |
| Full replica sync | Network, memory, disk headroom |
| TTL/eviction storm | Cache hit rate / origin QPS / p99 |
| RDB/AOF restore | Dataset restore, downtime, and integrity |
| Large hot key | Even after moving slots, is the hotspot handled? |

### 48.1. `WAIT` and Synchronous Durability

Commands awaiting replica ACKs have specific semantics and **do not turn Redis replication into a consensus commit** like a majority-log system with different guarantees. Verify the exact product version/config.

### 48.2. Cache Fallback Can Trigger Cascades

When Redis goes down, if all 30,000 RPS suddenly hit the canonical DB sized for 8,000 RPS, the app can trigger a double outage. Topology evaluations must size **origin capacity in cache-failure mode**.

---

## 49. OpenSearch/Elasticsearch: Primary Shards, Replicas, and Cluster Managers

A search cluster typically has:

```text
Client / Search API
        |
        v
Coordinating / data nodes
        |
        +-- Shard A primary / replica
        +-- Shard B primary / replica
        |
        +-- Cluster manager / metadata quorum
```

Roles and terminology depend on product/version.

### 49.1. Topology Questions

- How many primary shards and replicas per index?
- Are primary/replica shards placed in separate AZs?
- Do cluster-manager-eligible nodes have proper quorum/placement?
- Is shard allocation awareness configured by AZ/rack?
- Disk watermarks, free disk, and recovery concurrency?
- Can one hot shard bottleneck an entire node?
- Which failure domain hosts the snapshot repository?
- How long does recovering a large shard take?
- Does search refresh/visibility contract fit the business API?
- When cluster health is `yellow`, does data availability hold or are replicas missing?

### 49.2. Search Does Not Replace Canonical Transactions

An index can be restored/reindexed from a canonical NoSQL source. For "search suggestions", stale reads may be fine. For deciding whether a car is free, another authority must guard the booking.

---

## 50. OpenSearch PoC: Allocation and Recovery

1. Create representative data, mappings, and shards.
2. Test search/indexing throughput and p99 under load.
3. Stop a data node; measure shard promotion/reallocation.
4. Track missing/unassigned shards and allocation explanations.
5. Verify cluster-manager elections per topology.
6. Simulate AZ loss in the lab; verify placement stays valid.
7. Measure disk watermark/write-block behavior.
8. Test snapshotting and restoring indexes into a new cluster.
9. Compare data coverage, mappings, aliases, and security policies.
10. Measure search visibility after CDC replay/cutover.

### 50.1. `green` Is Only One Signal

A `green` cluster does not prove backups exist, search relevance is right, there are no hot shards, or p99 meets SLO.

### 50.2. `yellow` Is Not Always an Outage

A cluster missing replicas while primaries still serve can keep returning results, yet **redundancy is reduced**. Measure time back to safe state.

### 50.3. Snapshots Are Not Arbitrary-Timestamp PITR

With scheduled snapshots, restore points are those provided by the backup system. Translogs used for durability/recovery do not automatically allow picking arbitrary historical timestamps.

---

## 51. Azure Cosmos DB: Consistency Modes and Geographic Regions

Cosmos DB provides multiple consistency modes configurable per account/API alongside service-managed region replication.

Common levels:

- Strong.
- Bounded staleness.
- Session.
- Consistent prefix.
- Eventual.

### 51.1. Topology to Inspect

- Regions serving reads and writes.
- Failover policies and routing priorities.
- Single-/multi-write region configuration.
- Session token handling in Java/SDK.
- Actual consistency mode used by the application.
- Target RPO/RTO during a region outage.
- Continuous/periodic backup modes and restore scope.
- Partition keys, logical/hot partitions.
- Throughput provisioning/limits and cross-region costs.

### 51.2. Availability Depends on Consistency Mode

Stronger consistency modes can affect latency/availability when inter-region links degrade. Never extrapolate one mode's test results to all modes.

### 51.3. Multi-Region Replication Does Not Replace Historical Backups

If a document deletion replicates across regions, recovering the old version needs proper backups/history, not just switching read regions.

---

## 52. Cosmos DB PoC: Sessions, Regions, and Continuous Backup

Test cases:

1. Verify read-your-writes with properly propagated session tokens.
2. Drop the session token and document how behavior changes.
3. Measure bounded staleness against configured thresholds and contract metrics.
4. Measure region routing/failover in an appropriate environment.
5. Generate hot-partition/throughput pressure and record 429/throttling.
6. Verify application retries honor idempotency and deadlines.
7. Check account backup mode and earliest/latest restore points.
8. Restore into a supported target resource.
9. Verify IAM/network/KMS-equivalent settings and app routing.
10. Run end-to-end data/business reconciliation.

### 52.1. Look Beyond SLA Documentation

Service SLAs carry specific conditions on deployment, consistency, and options. The evaluation must show **which SLA conditions the app configuration satisfies** and what fault tests observed.

---

## 53. Couchbase, ScyllaDB, and Other Systems

Evaluate with the same question set, yet **never copy one system's options onto another**.

Examples:

- Couchbase: vBucket/data-service partitioning and replica placement, rebalancing, failover/recovery, backup tooling/DCP, edition/version constraints.
- ScyllaDB: token topology/rack/DC replication, data repair/streaming, CQL consistency, and backups per version/product.
- Graph DB: leader/replica, distributed transactions, traversal correctness, index/backup coverage.
- Vector DB: shards/replicas, index rebuilds, embedding generation, source data recovery, freshness, and snapshots.
- Managed key-value: replication/DR/backup capabilities may depend on service tier.

### 53.1. Stick to the Verification Principle

If a feature lacks docs/PoC for your version, mark `UNKNOWN` rather than guessing based on "similar to Cassandra" or "MongoDB API compatible".

---

# Part VII — From Topology to Selection Decision

## 54. Self-Managed vs Managed: Shifting Responsibilities

| Item | Self-Managed | Managed |
| --- | --- | --- |
| Node/placement | Ops actively arranges placement | Provider handles much of it; app selects HA options |
| Patch/upgrade | Self-scheduled and tested | Service/option driven; requires app coordination |
| Backup | Self-designed/tested | Managed features exist yet must be enabled/monitored |
| Fault injection | Can test processes/nodes directly | Often external tests only, per provider limits |
| Capacity | Tune VMs/storage/partitions | Quotas/throughput/capacity modes |
| HA | Depends on actual config and runbook | Depends on SLA and enabled options |
| DR | Full self-design | Managed backups/replication cover part of it |
| Internal visibility | Broader access possible | May see only service APIs/metrics |
| IAM/network | Mostly self-built | Shared responsibility with provider |
| Cost | Infra + staffing + on-call | Service pricing + egress/backups + app ops |

### 54.1. Managed Does Not Mean Zero SRE

The application still defines deadlines, retries, session consistency, restore cutovers, idempotency, capacity limits, and data correctness.

### 54.2. Self-Managed Is Not Automatically Cheaper

Costs must include on-call, backups, upgrades, hotfixes, incident recovery, and failure-domain redundancy—not just VM bills.

---

## 55. Evaluating via Hard Gates Before Scoring

A table might look like:

| Hard Gate | Objective | Must Prove |
| --- | --- | --- |
| Booking uniqueness | No double-booking | Concurrent reservation PoC |
| Single-AZ failure | Booking API recovers per SLO | Zone-loss drill |
| Write durability | Zero lost ACKed writes per contract | Failover readback |
| Region DR | RPO ≤ policy | Cross-region/restore drill |
| Logical delete recovery | Clean restore point exists | PITR/snapshot restore |
| Backup independence | No shared destructive privileges | IAM/storage audit |
| Data residency | Permitted regions only | Placement + backup/export audit |
| Security | Least privilege/TLS/KMS | Access/DR role tests |
| Scalability | Handles peak + N-1 headroom | Load and failure capacity tests |
| Team operability | Runbooks and on-call ready | Tabletop + restore drill |

### 55.1. Rule

A candidate missing a critical hard gate must be rejected, or paired with an explicit **architectural mitigation** such as a stronger booking source of truth, cache for search only, or supplementary DR.

### 55.2. Do Not Force One Product to Do Everything

An architecture may pick a strong database for bookings and OpenSearch for search. Evaluate the entire **data path** rather than forcing one datastore to optimize every requirement.

---

## 56. Weighted Evaluation Matrix

After passing hard gates, weigh trade-off criteria.

| Criterion | Illustrative Weight | Required Evidence |
| --- | ---: | --- |
| Healthy latency | 15% | p95/p99 under representative workload |
| Actual availability | 20% | Node/AZ drills |
| Recovery RPO/RTO | 20% | Restore/PITR drills |
| Capacity/growth | 15% | N-1 and scaling tests |
| Consistency fit | 15% | Contract and anomaly tests |
| Cost/operations | 10% | TCO and on-call |
| Observability/tooling | 5% | Dashboards/runbooks/automation |
| **Total** | **100%** | |

### 56.1. Scoring Formula

With each criterion scored \(s_i\) on 0–5, total score:

\[
S = \sum_i w_i \times s_i
\]

where \(w_i\) is the normalized weight (e.g., 20% = 0.20).

### 56.2. Do Not Turn Gut Feel into Fake Numbers

If no restore drill has run, recovery should not get "5 because docs advertise PITR". Record `UNKNOWN`, confidence level, and the missing test.

### 56.3. Separate Score from Confidence

A system scoring 4.5/5 from docs while missing a crucial PoC can be riskier than one scoring 4.0/5 with full measurements. Report confidence separately.

---

## 57. Evidence Ledger: Which Evidence Backs Each Criterion?

A selection record may include:

```yaml
candidate: NoSQL-Option-A
deployment: "version/tier/region/topology"
requirement: "survive-one-availability-zone"
evidence:
  source: "PoC-run-2026-11-14-04"
  workload: "booking-peak-1.2x"
  failure: "AZ-b routes blocked"
  observedRecoverySeconds: 73
  acknowledgedWritesLost: 0
  healthAfterDrill: "full-redundancy-restored"
confidence: "lab-only"
decision: "conditional-pass"
openQuestions:
  - "provider backend AZ outage not directly simulated"
```

Values are illustrative only.

### 57.1. Three Tiers of Evidence

1. **Vendor claims/docs:** understand what features can support.
2. **Configuration inspection:** verify the feature is actually enabled and topology is valid.
3. **Measured drill:** prove the application path survives the specific scenario.

### 57.2. Do Not Invert These

A 30-second PoC does not override long-term product commitments/limits; conversely, vendor docs never replace end-to-end measurement. Both are needed.

---

## 58. Risk Register for Topology and Recovery

| Risk | Qualitative Likelihood | Impact | Mitigation |
| --- | --- | --- | --- |
| Replicas in same AZ | Depends on placement | High | Anti-affinity/failure-domain spread |
| Quorum control service on shared host | Depends on topology | High | Independent voters/routers |
| Insufficient N-1 capacity | Rises at peak | High | Headroom/load shedding |
| Oplog/CDC retention too short | Depends on write rate | High | Monitor window, archive/re-snapshot |
| Backup KMS inaccessible | Depends on keys/IAM | High | DR restore drill |
| Stale writes from old leader | Depends on election/fencing | High | Protocol/fencing/idempotency |
| Cross-region replication lag | Depends on network | Medium–high | RPO monitoring, traffic policies |
| TTL/compaction backlog | Depends on workload | Medium–high | Resource budget/storage |
| Hot partition | Depends on key distribution | Locally high | Data modeling/cache strategy |
| Unrehearsed restore runbook | Default risk | High | Periodic disaster drills |
| Replicated accidental delete | Depends on permissions/process | High | PITR/backup independence |

### 58.1. Assign Owners and Actions

Every risk needs an owner, deadline, detection signal, active mitigation, and residual risk. A table saying only "Risk=High" does not help operations.

---

# Part VIII — Designing a PoC to Measure Failover and Recovery

## 59. Workloads Must Represent the Application

Do not test only random 1 KiB `GET/PUT`.

A workload suited to car rentals:

- 40% catalog/availability reads.
- 20% booking detail reads.
- 15% booking writes with conditional uniqueness.
- 10% status updates with revision/CAS.
- 10% reads by tenant/time partition.
- 5% batch/reporting or search.

Proportions are **illustrative**; derive them from real telemetry.

### 59.1. Three Load Regimes

1. **Normal:** everyday traffic.
2. **Peak:** peak hours/events.
3. **Peak under failure:** peak traffic while missing one node/AZ.

### 59.2. Add Long-Term Data Characteristics

Datasets must reflect realistic sizes, tombstones, partition skew, TTLs, indexes, concurrent writes, compaction, and backfills. A 1,000-record PoC does not prove restoring 10 TiB meets RTO.

---

## 60. Fault Scenarios to Execute in Order

A standard campaign:

```text
Stage 0: Baseline healthy topology
Stage 1: Single process/node failure
Stage 2: Leader/coordinator failure
Stage 3: Network partition between replicas
Stage 4: Whole-AZ route loss
Stage 5: Node rejoin and replica catch-up
Stage 6: Disk full / throttling (safe lab only)
Stage 7: Logical deletion + historical restore
Stage 8: Region failover / DR route
Stage 9: Post-recovery verification and cleanup
```

### 60.1. Do Not Run an Outage Only Once

Random interleaving, write concurrency, replica choices, and election timing vary. Repeat across runs/seeds and record distributions of latency/failover durations.

### 60.2. Isolate the Fault Controller from the DB If Possible

A fault-injection script dying in the same AZ as the database may not know when the fault actually took effect. Record control-plane events and metrics for actual fault onset.

---

## 61. Recovery Time Must Be Measured from the API, Not Just the DB Console

A test run should record:

```text
faultRequestedAt
faultEffectiveAt
firstClientErrorAt
lastSuccessfulWriteBeforeFault
newLeader/routeReadyAt
firstCorrectWriteAfterFault
p99BackWithinSloAt
replicationHealthyAt
fullRedundancyRestoredAt
```

### 61.1. Derived Metrics

- **Failure detection time**.
- **Election/ownership transition time**.
- **Unavailability window**.
- **p99 recovery time**.
- **Lost acknowledged writes** under tested mode.
- **Unknown outcomes** and retry attempts.
- **Time to full redundancy**.
- **Post-incident throughput** and degraded behavior.

### 61.2. Define "Ready" Clearly

A DB accepting TCP connections may not yet serve reads/writes at required consistency. Readiness probes should perform meaningful operations in a test namespace.

---

## 62. When Does a Scenario Count as PASS?

A sample criteria sheet:

```yaml
scenario: "lose-one-az"
requirements:
  maxBookingApiInterruptionSeconds: 120
  maxP99MillisDuringRecovery: 1000
  acknowledgedCriticalWritesLost: 0
  doubleBookingsAllowed: 0
  recoveryToFullRedundancyMinutes: 180
  minRemainingDiskFreePercent: 20
  restoreOrRepairDataMismatchCount: 0
```

All thresholds in the YAML are **illustrative targets**; organizations must derive them from actual SLOs/risk tolerance.

### 62.1. Fast Failover That Loses Data Fails If the Invariant Is Mandatory

If interruption lasted 30 seconds yet lost one ACKed booking under a "zero-loss" contract, the run cannot pass based on good uptime.

### 62.2. Do Not Fail a Model Using a Stronger Requirement Than It Claims

If reading an eventual replica is permitted to be stale, do not mark the product as violating linearizability. Instead evaluate **whether the app can tolerate staleness or must choose another read path**.

---

## 63. Telemetry Must Explain the Results

Minimum PoC dashboard:

| Metric | Purpose |
| --- | --- |
| API success/timeout/5xx | User-visible availability |
| API p50/p95/p99 | Latency during/following fault |
| Database read/write errors by reason | Quorum, throttling, routing, auth |
| Primary/leader/ownership changes | Failover |
| Replica lag / apply positions | Catch-up |
| Replication/quorum health | Redundancy |
| Shard/partition placement | Failure-domain safety |
| Disk IOPS, latency, queue, free bytes | Recovery bottleneck |
| Network bytes/s, RTT, errors | Streaming/partition |
| CPU, heap, GC | Compute pressure |
| Retry attempts and budgets | Retry storms |
| Pending compaction/repair | Background pressure |
| Checkpoint/log retention window | Recovery feasibility |
| Latest restorable point | RPO |
| Backup checksum/restore drill | Historical recovery |
| KMS/auth/network failures | DR access |
| Double-booking/invariant violations | Business correctness |

### 63.1. Event Logs per Run Help

```json
{
  "runId": "topology-poc-01",
  "event": "fault_effective",
  "scope": "az-b",
  "observedBy": "control-probe",
  "timestampUtc": "2026-11-14T09:00:00Z"
}
```

### 63.2. Clock Uncertainty

When measuring end-to-end across hosts, NTP/PTP and offset/error bounds matter. Record intervals using the **same harness clock** when possible, or report clock uncertainty.

---

## 64. Java 17: Read/Write Probe via Client Adapter

A safe probe can log ACKed writes, read them back, and distinguish unknown write outcomes. This is an **evidence-gathering template**, not a destructive node-killing script.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Optional;
import java.util.UUID;
import java.util.concurrent.Callable;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public final class NoSqlFailoverProbe {

    public interface Store {
        // Implement with one chosen NoSQL driver and exact ACK policy.
        void putIfAbsent(
            String key, String value, String operationId
        ) throws Exception;

        // Implement with the required read consistency setting.
        Optional<String> read(String key) throws Exception;
    }

    public enum Outcome {
        WRITE_ACK,
        WRITE_UNKNOWN,
        READ_OK,
        READ_UNKNOWN,
        MISMATCH
    }

    public record Evidence(
        String opId,
        String key,
        Outcome outcome,
        String expected,
        String observed,
        long startNanos,
        long endNanos,
        String exceptionType
    ) {}

    private final Store store;

    public NoSqlFailoverProbe(Store store) {
        this.store = store;
    }

    public List<Evidence> run(
            String runId,
            int workers) throws Exception {

        if (workers < 1 || workers > 64) {
            throw new IllegalArgumentException("worker range 1..64");
        }

        ExecutorService pool = Executors.newFixedThreadPool(
            Math.min(workers, 8)
        );

        try {
            List<Future<List<Evidence>>> futures =
                new ArrayList<>();

            for (int i = 0; i < workers; i++) {
                final int workerId = i;

                Callable<List<Evidence>> task = () -> {
                    String key = "probe/" + runId + "/" + workerId;
                    String opId = UUID.randomUUID().toString();
                    String value = "unique-" + opId;
                    List<Evidence> evidence = new ArrayList<>();

                    long writeStart = System.nanoTime();
                    boolean acknowledged = false;

                    try {
                        store.putIfAbsent(key, value, opId);
                        acknowledged = true;

                        evidence.add(new Evidence(
                            opId, key, Outcome.WRITE_ACK,
                            value, null,
                            writeStart, System.nanoTime(), null
                        ));

                    } catch (Exception e) {
                        evidence.add(new Evidence(
                            opId, key, Outcome.WRITE_UNKNOWN,
                            value, null,
                            writeStart, System.nanoTime(),
                            e.getClass().getSimpleName()
                        ));
                    }

                    long readStart = System.nanoTime();

                    try {
                        Optional<String> current = store.read(key);
                        String actual = current.orElse(null);

                        boolean equal = value.equals(actual);
                        Outcome readOutcome =
                            acknowledged && !equal
                                ? Outcome.MISMATCH
                                : Outcome.READ_OK;

                        evidence.add(new Evidence(
                            opId, key, readOutcome,
                            value, actual,
                            readStart, System.nanoTime(), null
                        ));

                    } catch (Exception e) {
                        evidence.add(new Evidence(
                            opId, key, Outcome.READ_UNKNOWN,
                            value, null,
                            readStart, System.nanoTime(),
                            e.getClass().getSimpleName()
                        ));
                    }

                    return evidence;
                };

                futures.add(pool.submit(task));
            }

            List<Evidence> result = new ArrayList<>();

            for (Future<List<Evidence>> future : futures) {
                result.addAll(future.get());
            }

            return result;

        } finally {
            pool.shutdownNow();
        }
    }
}
```

### 64.1. Usage

Build a `Store` adapter using a MongoDB/Cassandra/DynamoDB/Redis client where `putIfAbsent()` and `read()` apply the **exact read/write policies promised by the design**. Pass a distinct `runId` per run; never touch production bookings.

### 64.2. A Probe Is Only One Simple Measurement

A `MISMATCH` **does not automatically prove a vendor bug**, because:

- The read route may be eventual.
- Write durability depends on ACK policy.
- Application/driver retries may occur.
- Reads may hit a cache/projection.
- A store may allow TTL/eviction.
- The test adapter might mishandle timeouts.
- A conflicted `putIfAbsent()` may require a distinct outcome rather than an ACK from the adapter.

### 64.3. What a Full Harness Still Needs

- Durable `invoke`/completion event histories.
- Per-attempt IDs when drivers auto-retry.
- Per-request consistency settings and routing.
- Explicit end-to-end deadlines/timeouts.
- Barriers to induce intentional concurrency overlap.
- Chaotic fault controller, timestamps, and scopes.
- Correctness checker handling unknown writes.
- Backup/restore operations and service-level probes.
- Measuring traffic/latency for minutes/hours post-failover.
- Test data cleanup and privacy controls.

This code does not inject outages itself and does not replace a full failure-drill plan.

---

## 65. Modeling One Recovery with Milestone Measurements

An illustrative result table:

| Milestone | Relative Time |
| --- | ---: |
| Fault actually takes effect | 0 s |
| DB detects leader failure | 4 s |
| New ownership/election completes | 12 s |
| Java driver write succeeds again | 19 s |
| API p99 returns below SLO | 45 s |
| Replica starts catch-up | 60 s |
| All required replicas healthy | 90 minutes |

### 65.1. How to Report

- Service recovery: roughly **45 seconds** per the p99-back-under-SLO definition.
- Full redundancy recovery: roughly **90 minutes**.
- Were there any unknown writes or data mismatches?
- During the 90 minutes of reduced redundancy, what is the second-fault risk?

### 65.2. Do Not Cut Out the Risky Window

A marketing slide claiming "12-second failover" hides 45 seconds of user impact and 90 minutes to regain full redundancy.

---

## 66. Before Running a Fault Drill: Preflight

1. Approver and owner assigned.
2. Isolated test environment or approved scope.
3. Topology/region/version config snapshotted/saved.
4. Test data separated from customer data.
5. Latest healthy backup and restore plan ready.
6. Fault controller safeguards to avoid severing the entire network.
7. Heal/rollback runbook and on-call operator present.
8. Metrics/logs/history collectors active.
9. Clock synchronization/uncertainty plan.
10. Stop conditions if touching real SLOs.
11. Test namespace cleanup script.
12. Pass/fail criteria locked before starting.

### 66.1. Tests Need Safeguards Against Unintended Impact

If a test environment shares queues/clusters with production, a network block can affect real customers. Analyze blast radius beforehand.

### 66.2. Never Use Chaos Testing as Emergency Recovery

During a real incident, the goal is protecting data and service—not injecting extra destructive chaos. Reproduce later in a safe environment.

---

## 67. Runbook: Simulating Loss of One Data Node

**Preparation:**

1. Identify involved nodes, shards, and replicas.
2. Record baseline workload/latency/lag.
3. Confirm physical fault domains.
4. Verify expected quorum and capacity post-node-loss.

**Execution per approved test:**

5. Stop one node via supported orchestration.
6. Record fault effective timestamp.
7. Observe election/ownership transition.
8. Record success/timeout/error rates.
9. Verify ACKed writes per contract.
10. Check for double bookings or duplicate side effects.
11. Sustain workload in degraded state for a defined window.

**Recovery:**

12. Heal node per runbook.
13. Verify catch-up/repair/rebalance.
14. Measure when full replication/placement returns.
15. Save history and report.
16. Clean up resources.

### 67.1. Do Not Use Only `ping`

TCP health checks can succeed even when quorums cannot serve reads/writes. Use meaningful application-level probes.

---

## 68. Runbook: Simulating Loss of One AZ

1. Identify all nodes/routers/metadata clients in the simulated AZ.
2. Diagram post-failure quorum and replica placement upfront.
3. Calculate remaining CPU/IOPS/network capacity.
4. Ensure workload reflects peak load.
5. Cut routes/AZ via approved chaos tooling.
6. Measure time to API availability and correct responses.
7. Check each shard's state/role.
8. Check DNS/LB/Java driver failover.
9. Throttle optional background jobs if needed.
10. Watch for retry storms and cache-miss thundering herds.
11. Verify live writes violate zero invariants.
12. Heal orderly; observe streaming/recovery load.
13. Measure time to full redundancy.
14. Compare numbers against hard gates and SLOs.
15. Document blockers, mitigations, and **lab vs true zone outage** caveats.

**Note:** Blocking network from the app to an AZ is **not identical** to a provider AZ power outage. Document differences in the report instead of overclaiming.

## 69. Runbook: Region Loss and DR Cutover

Losing a region is a different problem from losing a node or AZ. A DR plan must cover **the database + the entire application stack**.

### 69.1. Before Incident

- Define active/passive or active/active authority.
- Define write-acceptance points and promotion/cutover criteria.
- Monitor cross-region replication/backup lag.
- Ensure IAM/KMS, private networks, endpoints, DNS, and secrets exist in DR.
- Provision capacity for peak workload, not just a few health checks.
- Have a split-brain prevention policy if the old region returns.
- Have external payment/provider routing and idempotency plans.
- Have backup/restore storage with independent permissions.

### 69.2. When Incident Occurs

1. Confirm outage scope and last-restorable/replicated data position.
2. Fence writers that might still accept writes in the old authority when needed.
3. Execute the engine-supported DR promotion procedure.
4. Inspect consistency/ACK history and potential data-loss window.
5. Shift application routing in a controlled manner.
6. Measure first correct read/write and API p99.
7. Throttle optional jobs to protect capacity.
8. Prevent both regions from accepting conflicting exclusive writes outside protocol.
9. Record RPO/RTO and unknown outcomes.

### 69.3. When the Original Region Returns

Do not immediately flip traffic back. DR may have new writes; the old source is now a stale authority. Perform **resynchronization, conflict reconciliation, fencing, and planned failback**. Without protocol controls, letting both stay writable creates business split-brain.

---

## 70. Runbook: Restoring from Backup After Accidental Deletion

A logic error can put bad data onto every replica, so failing over between replicas cannot fix it.

### 70.1. Phases

```mermaid
flowchart TD
    A[Detect accidental deletion] --> B[Stop faulty writer]
    B --> C[Find clean recovery point]
    C --> D[Verify backup chain and keys]
    D --> E[Restore isolated target]
    E --> F[Validate data and invariants]
    F --> G[Reconcile valid later writes and external systems]
    G --> H[Rebuild read models and permissions]
    H --> I[Controlled cutover]
    I --> J[Monitor and record actual RPO/RTO]
```

### 70.2. Recovery Scope

Rolling the whole database back in time can erase valid operations that occurred after the recovery target. When only a few documents are affected, restore into a separate cluster/table and **selectively merge** by revision/business rules.

### 70.3. Prevent Replay from Triggering Side Effects

When replaying event streams, ensure you do not re-send confirmation emails, re-capture payments, or fire unintended webhooks.

### 70.4. Do Not Forget Privacy Deletions

An older backup may hold PII that was legitimately deleted afterward; reapply suppression/deletion policies before opening the restored system to users.

---

## 71. Evaluating Backup/Restore with a Real Drill

A successful backup drill must measure:

| Phase | Question |
| --- | --- |
| Locate | Can we find the right backup and clean recovery point? |
| Authorize | Do DR operators have needed permissions without root admin? |
| Decrypt | Do KMS/secrets/certs work in the DR environment? |
| Provision | Are resources/quotas/networks sufficient? |
| Restore | Is the backup chain readable with valid integrity? |
| Start | Are engine/application versions compatible? |
| Verify | Are counts, hashes, indexes, constraints, ACLs, and TTLs right? |
| Reconcile | Do payments/search/cache/events align with business state? |
| Cutover | Are DNS/routes/clients/health checks ready? |
| Time | Did RPO/RTO meet targets? |
| Cleanup | Do backup artifacts/test resources avoid data leaks? |

### 71.1. Adverse-Condition Tests

- Backup 10× larger than staging dataset.
- One archive segment missing.
- KMS key lacking DR permissions.
- Target region temporarily short on quota.
- Backup storage throttled.
- App schema upgraded after the snapshot.
- CDC consumer offsets from a prior data epoch.
- Search index not yet fully rebuilt.

### 71.2. Do Not Score Based Only on a "Restore Succeeded" Button

A table with data yet missing IAM/Streams/autoscaling/alarms cannot serve production. Service-level `Restored` differs from **business-ready**.

---

## 72. Recoverability When a Shard or Partition Overheats

Even with three replicas per shard, a **hot partition** can overwhelm every involved replica.

### 72.1. Example

```text
Tenant A: 60% of total system writes
Shard S: receives most of Tenant A's writes
Other shards: low load
```

Adding cluster nodes may not help if the partition key keeps routing all writes to S.

### 72.2. Evaluate

- Partition key cardinality and skew.
- Read/write amplification.
- Per-shard p99, CPU, IOPS, and throughput.
- Does rebalancing relieve the hotspot or just move the owner?
- Can keys be bucketed/sharded/salted while preserving query semantics?
- How much does multi-partition querying increase fan-out?
- If S loses one replica, can the remaining two carry the load?

### 72.3. Correctness Must Remain Intact

Sharding one logical booking reservation across multiple keys solely to spread load can break uniqueness without a matching authority/conditional write.

---

## 73. Recovery Overhead and Cost Model

A NoSQL choice should estimate storage/network/cost in healthy state and during recovery.

Suppose logical dataset size is **8 TiB** and each logical byte has **three copies** in one region:

\[
S_{\mathrm{replicated}} \approx 8 \times 3 = 24\ \mathrm{TiB}.
\]

This is only **base replica payload size**, excluding:

- Indexes and compression/encoding.
- WAL/oplog/commitlog, SSTables/compaction.
- Temporary snapshots/streaming.
- Free-space headroom.
- Backup retention and cross-region copies.
- Replication metadata.
- Cloud provisioned IOPS/throughput fees.
- Cross-AZ/cross-region egress.

### 73.1. Do Not Divide Costs Blindly by Node Count

A managed service may bill by provisioned/consumed capacity and backup bytes; a search cluster bills shard allocations/instance types; a self-managed store must count on-call staffing and restore time.

### 73.2. Costs Are Not Just Steady-State

Losing an AZ and auto-healing replicas can generate massive network transfers and disk I/O. Check whether quotas/cost spikes could block DR.

---

## 74. SLO, SLA, and Error Budget

**SLO** is a measurable internal product target. **SLA** is a conditional service commitment, usually with scopes and exclusions. **Error budget** represents the allowable SLO miss within a time window.

### 74.1. Example

Suppose the car-booking API requires **99.95%** availability over 30 days. Simple maximum downtime budget:

\[
30 \times 24 \times 60 \times 0.0005
=21.6\ \mathrm{minutes}.
\]

Thresholds are illustrative; availability measurement and windows must be formalized.

### 74.2. One 20-Minute Failover Nearly Exhausts the Error Budget

If every node maintenance triggers 20 minutes of API downtime, a system requiring monthly maintenance will struggle to meet its SLO despite good backups.

### 74.3. Availability Does Not Replace Data Correctness

An API always returning `200` with double-bookings cannot be deemed healthy. Proper metrics track success **under business invariants**, not just HTTP status codes.

---

## 75. Distinguishing "Recovered" from "Back to Safe"

There are at least four states:

```text
SERVICE_UP
     |
     v
DATA_VERIFIED
     |
     v
FULL_REDUNDANCY_RESTORED
     |
     v
NORMAL_OPERATIONS_RESUMED
```

### 75.1. `SERVICE_UP`

The API accepts requests again, yet may be running on minimum replicas.

### 75.2. `DATA_VERIFIED`

Contracted writes checked, invariants confirmed, and unknown outcomes reconciled.

### 75.3. `FULL_REDUNDANCY_RESTORED`

Full replicas restored, placed across proper AZ/rack/region domains, lag and restore pipelines within bounds.

### 75.4. `NORMAL_OPERATIONS_RESUMED`

Backups/reindexing/maintenance running again, SLO stable, secondary risk subsided. Do not rush to fire all background jobs the instant traffic returns.

---

## 76. Selecting Technologies by Usage Path

A car rental solution might use:

```text
                   Booking Command API
                           |
                  Strong reservation path
                           |
                   Canonical NoSQL store
                           |
                    Durable outbox/CDC
                           |
            +--------------+-------------+
            |              |             |
        Customer view    Search index    Cache
        (read model)     (eventual)      (TTL)
```

### 76.1. Do Not Optimize One Store for Everything

- Reservations need authority and uniqueness.
- Customer views need customer-keyed queries.
- Search needs full-text/index relevance.
- Caches need low latency and source-backed warming.
- Analytics/reporting need scans/aggregations.

### 76.2. Recovery Must Be Ordered

1. Restore the canonical source with invariants.
2. Establish the recovery epoch/commit position.
3. Rebuild projections/indexes/caches via snapshot + CDC.
4. Reconcile external payment/notification systems.
5. Re-enable only read paths meeting freshness/security SLOs.

### 76.3. Reduce Blast Radius

If the search cluster dies, bookings should keep working as long as the authority and critical read paths remain healthy. The service path needs a degraded mode independent of search.

---

## 77. Selection Case Study: Car Booking Service

Assumed product requirements:

- Exclusive booking per `(vehicleId, timeWindow)`.
- Peak load 5,400 booking-related requests/s, skewed by tenant.
- Lose one AZ: preserve critical write availability within SLO.
- Lose region: max RPO 5 minutes, max RTO 60 minutes.
- Accidental delete: recover to a clean point per policy.
- Search queries may lag up to 10 seconds, booking confirmation may not.
- PII must stay within permitted regions.
- Team may or may not have cluster-operations experience.

### 77.1. Step 1 — Reservation Authority

Needs a primitive enforcing uniqueness/conditional reservation **matched to the actual data model**. Never pick eventual replicas and rely on `GET available` + `PUT booking` without CAS/transactions.

### 77.2. Step 2 — AZ Placement

Diagram every data partition, replica, control node, route, and gateway. Calculate quorum/remaining capacity and test driver failover.

### 77.3. Step 3 — Region DR

If a 5-minute RPO relies on cross-region async replication, monitor lag and maintain historical restore/reconciliation plans. Region DR is more than swapping endpoints.

### 77.4. Step 4 — Recovery

Run restore drills with a representative dataset. If a full restore takes 4 hours, redesign the architecture, pre-provision, or adjust RTO; never mark PASS from provider docs alone.

### 77.5. Step 5 — Separate the Search Path

An eventual search index fits catalog display well; never let it atomically arbitrate car reservations.

### 77.6. Step 6 — Conditional Conclusion

Never declare "MongoDB/Cassandra/DynamoDB is best" generically. Pick the candidate with **evidence passing hard gates** and fitting TCO; any high-risk unknowns must be tested before production.

---

## 78. Case Study: Content System Tolerating Staleness

A service storing posts/likes can accept:

- Cross-region reads lagging by a few seconds.
- Like counters handled via eventual/commutative designs.
- Fast failover, low latency, and modest cost.
- No global cross-region transactions for every content read.

### 78.1. Evaluates Differently from Booking

You can prioritize local reads, multi-region availability, and conflict resolution over strict cross-region serialization for every operation.

### 78.2. Invariants Still Exist

Access control, privacy, policy-driven content deletion, and payments/subscriptions may still require consistent authorities. Never stamp one blanket "eventual" label over the entire system.

---

## 79. Case Study: Large-Scale Search/Analytics

A search cluster holds 40 TiB of logical indexes, large shards, and heavy aggregation queries.

### 79.1. Decisive Questions

- If one AZ fails, are all shards still served?
- Is cluster-manager quorum safe?
- How long does recovering one shard take?
- Do disk watermarks trigger write blocks?
- Does query p99 hold when only 1 replica remains?
- How long does snapshot restore from object storage take?
- Is there a canonical source to reindex from?
- Is there a CDC catch-up/visible watermark before cutover?

### 79.2. Difference from Transactional Systems

Choices may optimize throughput, search relevance, and rebuildability, yet do not replace the source system guarding transactions and business invariants.

---

## 80. NoSQL Selection Decision Document Template

```markdown
# NoSQL topology and recovery decision

Workload / business invariant:
Candidate products and exact versions:
Deployment type / cloud / regions:
Data volume now, 12-month growth:
Peak QPS, p99, key skew:
Consistency/read-write options:
Replica/shard placement diagram:
Control-plane dependencies:
Required node/AZ/region failure model:
SLO / RPO / RTO:
Acknowledged-write durability guarantee:
Backup/PITR coverage and retention:
Data residency / IAM / KMS:
Required restore procedures:
Recovery bandwidth and N-1 headroom:
PoC run IDs and measured results:
Hard gate PASS/FAIL/UNKNOWN:
Weighted evaluation and confidence:
Known risks, mitigations and owners:
Decision, approval, review date:
```

### 80.1. Must Pin Versions

Features can vary by release, tier, or region. Record the **exact deployment** and link docs with verification dates in internal records.

### 80.2. Never Base Selection on Personal Faith

Decisions must trace cleanly: requirement → evidence → evaluation → residual risk → approver.

---

# Part IX — Common Misconceptions

## 81. Thirty-Six Misconceptions About Topology and Recovery

1. **"Three nodes means surviving an AZ loss."** False if all three sit in one AZ or placement breaks quorum.
2. **"Replication factor three means three shards."** RF and shard count are distinct.
3. **"Sharding automatically creates redundancy."** Sharding splits data; it does not replicate it.
4. **"All replicas in one region is enough DR."** Cannot survive region loss.
5. **"Multi-AZ means zero common-mode outages."** Code bugs/IAM/KMS can hit the whole cluster.
6. **"Having quorum guarantees p99."** Latency, routing, and remaining capacity still apply.
7. **"Two voting members survive losing one voter."** Majority of two voters is two.
8. **"Five voters always survive losing one AZ."** If three sit in one AZ, losing that AZ loses quorum.
9. **"Quorum overlap guarantees every API is linearizable."** Conflicts, timestamps, protocols, and configs matter.
10. **"Leaderless means no ordering issues."** Concurrent writes and conflict resolution still matter.
11. **"Multi-region replication guarantees zero lost acknowledged writes."** Async history can lag.
12. **"Read replicas always have the latest data."** Replicas can lag; read mode sets the contract.
13. **"HTTP 200 ACK means durable across all regions."** Depends strictly on ACK/commit definition.
14. **"A write timeout definitely didn't commit."** It may commit while the response is lost.
15. **"Retries don't need idempotency."** Risks double bookings/payments.
16. **"Election complete means the app has recovered."** Drivers/DNS/connection pools may still route old paths.
17. **"Service up means redundancy is restored."** Catch-up can take hours.
18. **"A lagging secondary works as yesterday's backup."** Not a historical recovery strategy.
19. **"Repair is backup."** Repair syncs replicas; it cannot recover states prior to logical deletes.
20. **"Compaction is repair."** Storage rewrites and replica reconciliation differ.
21. **"PITR exists because the DB uses a WAL/commitlog."** Requires supported snapshots+history/protocol.
22. **"Backup success equals restore success."** Must verify decryption, integrity, app config, and cutover.
23. **"Restoring the DB rewinds the payment provider."** External side effects do not auto-rewind.
24. **"Having data in region B means DR is done."** Still need app, IAM, network, KMS, DNS, and capacity.
25. **"Auto-scaling is instant."** Quotas, provisioning, and hot partitions still constrain it.
26. **"Running at 95% disk is fine while healthy."** Recovery/compaction needs temp space.
27. **"Losing one node only loses one-third of throughput."** Workload skew can amplify impact.
28. **"Balancing disk usage balances QPS."** Hot keys/partitions can carry most traffic.
29. **"Adding nodes fixes every hot key."** Often merely relocates the hotspot.
30. **"Redis async replication equals consensus majority ACK."** No; semantics differ.
31. **"DynamoDB GSI strong reads match the base table."** GSIs are typically eventual.
32. **"Green OpenSearch cluster guarantees search correctness and backups."** Cluster color proves neither correctness nor restorability.
33. **"Managed service means no DR design needed."** Apps still own routing, restores, and dependencies.
34. **"Only compare VM costs for TCO."** On-call, backups, egress, downtime, and transfers matter.
35. **"Staging failover PoCs prove every prod outage."** Only proves tested scenarios and configs.
36. **"A high total score offsets any failed hard gate."** Business correctness and compliance cannot be traded for speed.

---

# Part X — Practice Exercises

## 82. Exercise 1 — Distinguish Shards and Replicas

A cluster has three nodes, each holding a single unique shard with no other replicas.

**Question:** Can it survive losing one node while serving the full dataset?

**Hint:** Not automatically; the shard on the lost node has no copy.

---

## 83. Exercise 2 — Shared Failure Domain

Three replicas are deployed across three VMs inside the same AZ.

**Question:** Which faults does it survive? Which does it not?

**Hint:** Survives single-VM failure, fails AZ-wide outage.

---

## 84. Exercise 3 — Majority Quorum

A group has \(N=5\) voters.

**Question:** What is the majority, and at most how many voters can be lost while retaining quorum in the simple model?

**Hint:** Quorum 3; tolerates losing 2.

---

## 85. Exercise 4 — Bad AZ Placement

With 5 voters, AZ-a holds 3, AZ-b holds 1, AZ-c holds 1.

**Question:** What happens if AZ-a is lost?

**Hint:** 2 of 5 remain; majority lost.

---

## 86. Exercise 5 — Quorum Read/Write

RF=3, R=2, W=2.

**Question:** Do they overlap? Can you infer from this formula alone that every Cassandra write is linearizable?

**Hint:** They overlap in the model; insufficient to conclude linearizability.

---

## 87. Exercise 6 — N-1 Capacity

Three AZs, 2,000 requests/s each, peak 5,400 requests/s.

**Question:** When one AZ is lost, what is the theoretical max remaining throughput and does it meet peak?

**Hint:** 4,000 requests/s; fails 5,400.

---

## 88. Exercise 7 — Capacity with Headroom

Same peak 5,400 requests/s, wanting 15% free capacity after losing one AZ.

**Question:** Roughly what minimum capacity does each AZ need?

**Hint:** At least ~3,177 requests/s; round up in practice and test bottlenecks.

---

## 89. Exercise 8 — Leader Failover Timeline

Leader dies at T0; election finishes T0+12s; Java driver write succeeds T0+19s; p99 meets SLO T0+45s.

**Question:** Why is reporting "12s failover" insufficient?

**Hint:** User-visible recovery is 45s, and redundancy rebuild is still unmeasured.

---

## 90. Exercise 9 — ACK Durability

The app gets an ACK after writing to a single node with no multi-node durability guarantee.

**Question:** What happens if that node dies right after the ACK?

**Hint:** Data loss risk depending on persistence/replication contract.

---

## 91. Exercise 10 — Timeout Unknown Outcome

A booking write times out during primary failure.

**Question:** Can you resubmit the booking with a new ID?

**Hint:** Duplicate risk; use an idempotency key and reconcile state.

---

## 92. Exercise 11 — Stale Read

A write returns majority ACK; a subsequent read from an eventual secondary returns the old value.

**Question:** Should you conclude the DB broke linearizability?

**Hint:** No, when that read path never promised linearizability.

---

## 93. Exercise 12 — Quorum vs Correctness

A system has three replicas/majority, yet the app uses read-then-write without CAS to reserve cars.

**Question:** Can double-booking happen?

**Hint:** Yes; requires an atomic business reservation protocol.

---

## 94. Exercise 13 — Cache Outage

Redis cache fails; all 30,000 RPS hit the canonical DB rated for 8,000 RPS.

**Question:** How does a cascading outage happen?

**Hint:** Cache failure overloads origin; requires rate limits/load shedding/cache warming.

---

## 95. Exercise 14 — Cassandra Rack Mapping

Cassandra RF=3, yet snitch/rack config places replicas in the same physical rack.

**Question:** Can data availability be lost if that rack dies?

**Hint:** Yes; logical RF does not prove physical isolation.

---

## 96. Exercise 15 — Redis Cluster Slot

A hot key drives 60% of GET/s inside slot S; you migrate slot S to another node.

**Question:** Does that split the hot key's load?

**Hint:** No, it usually just moves the hotspot.

---

## 97. Exercise 16 — MongoDB Sharded Cluster

Every shard has three replicas, yet the app's `mongos` runs as a single instance in AZ-a.

**Question:** Can losing AZ-a break the app even though shards retain full replicas?

**Hint:** Yes, because the routing path still has a SPOF.

---

## 98. Exercise 17 — DynamoDB Restore

A table has PITR; restore creates a new table, yet the Java app still points at the old table.

**Question:** Is the DR drill complete?

**Hint:** No; requires verification, routing/IAM/config/cutover.

---

## 99. Exercise 18 — OpenSearch Health

Cluster is `yellow`; searches currently return accurate results.

**Question:** Is full resilience restored?

**Hint:** Replicas may still be missing; verify health and placement.

---

## 100. Exercise 19 — Cosmos DB Session

A Java service switches read regions without passing session tokens even though the API promises RYW.

**Question:** What must be checked?

**Hint:** Session/token propagation and the request's actual consistency mode.

---

## 101. Exercise 20 — RPO Differs from Replication Lag

Cross-region replication is near real-time yet lacks backup history; an operator accidentally drops the entire table.

**Question:** Can replication recover yesterday's data?

**Hint:** No; replicas also apply the delete, requiring historical backups/PITR.

---

## 102. Exercise 21 — RTO

Detect 5m, choose point 10m, provision 20m, restore 90m, verify 30m, cutover 15m; all sequential.

**Question:** Total time? Does it meet a 60m target?

**Hint:** 170 minutes; fails target.

---

## 103. Exercise 22 — Full Redundancy

The API recovers in 30s, yet the cluster runs at 1/3 replicas for 6 hours.

**Question:** Why report TTRR too?

**Hint:** The elevated risk window for a second fault lasts 6 hours.

---

## 104. Exercise 23 — Commit Log Retention

A replica is offline 5 hours; the source keeps only 2 hours of replayable logs.

**Question:** Can it incrementally catch up from the old checkpoint?

**Hint:** Unlikely; requires full sync/backup recovery per engine.

---

## 105. Exercise 24 — Compaction During DR

One AZ is lost; surviving nodes handle peak load while running major compaction and full backups simultaneously.

**Question:** How should these be scheduled safely?

**Hint:** Prioritize recovery, throttle optional jobs, keep headroom, avoid disabling essential maintenance indefinitely.

---

## 106. Exercise 25 — Backups and KMS

The backup file exists, yet the DR role lacks decrypt permissions and the KMS key was deleted.

**Question:** Can you declare restore readiness?

**Hint:** No; data is unreadable despite an intact file.

---

## 107. Exercise 26 — Region Returns

Region A fails; Region B is promoted for writes. Region A returns with older data.

**Question:** Should writes resume in A immediately?

**Hint:** No; requires fencing, resynchronization, and planned failback.

---

## 108. Exercise 27 — Logical Delete

An operator accidentally deletes 1,000 bookings; all replicas apply the delete.

**Question:** Does failing over to another replica save the data?

**Hint:** No; use historical restore/PITR and selective merge if appropriate.

---

## 109. Exercise 28 — Multi-Region Privacy

You want standby backups in another country, while policy prohibits storing PII outside one region.

**Question:** Can you pick multi-region solely for better RTO?

**Hint:** No, data residency is a hard gate; find a compliant solution.

---

## 110. Exercise 29 — Scorecard

Candidate A is faster yet has not tested restores; B is slightly slower yet passed its DR drill and all hard gates.

**Question:** How should the decision be presented?

**Hint:** Separate scores from confidence, never treat unknown recovery as pass; require A to run a PoC before finalizing.

---

## 111. Exercise 30 — Comprehensive Evaluation Design

A Java car-booking app requires:

- 5,400 requests/s peak.
- Zero double-bookings.
- Survives losing one AZ.
- Region DR RPO ≤ 5 minutes, RTO ≤ 60 minutes.
- Search may be stale up to 10 seconds.
- Data stores include booking source, Redis cache, search index, CDC, and external payments.
- PII has data residency rules.

Design a selection report covering:

1. Business invariants / operation model.
2. Peak workload, dataset size, and key skew.
3. Logical/physical/service-path topology diagrams.
4. Replica/shard placement and per-AZ failure domains.
5. Quorum/election/leaderless assumptions.
6. Read/write consistency and ACK policies.
7. N-1/AZ capacity/headroom.
8. Node and AZ failure test plans.
9. Failover and full redundancy recovery measurements.
10. Multi-region authority/replication/conflict policies.
11. RPO/RTO calculations and restore drills.
12. Backup/PITR scope and keys/permissions.
13. Repair/compaction/TTL/rebalance budgets.
14. CDC/cache/search freshness and rebuild plans.
15. Cross-service payment reconciliation.
16. Data residency/network/observability requirements.
17. Hard gates per candidate.
18. Post-gate weighted scorecard.
19. Evidence ledger, pinned versions/configs, and unknowns.
20. Operational runbooks and residual risks.

**Hint:** The key is **proving the booking path stays accurate and sufficiently provisioned post-failure**, not merely describing three nodes and a backup.

---

# Part XI — Final Checklists and Evaluation Questions

## 112. Checklist Before Shortlisting a NoSQL Candidate

### A. Workload and Business Contract

1. Identified which operations require uniqueness/atomicity.
2. Have p95/p99, peak QPS, and concurrency estimates.
3. Have data sizes, index sizes, growth, and hot-key distributions.
4. Separated canonical writes from eventual projections.
5. Defined RPO/RTO by incident type.
6. Captured regional/security/data-residency constraints.

### B. Topology

7. Mapped partition/shard and replica placements.
8. Recorded rack/AZ/region and shared failure domains.
9. Documented network paths and router/metadata dependencies.
10. Verified quorum/voting placement.
11. Verified roles/leader election and fencing semantics.
12. Have a split-brain prevention plan.
13. Calculated capacity after node/AZ loss.
14. Defined cross-region authority and conflict policies.
15. Eliminated SPOFs in endpoints, IAM, KMS, and DNS where required by policy.

### C. Recovery

16. Have node/leader failover procedures.
17. Tracked API recovery time and full redundancy recovery time separately.
18. Defined log/catch-up/initial sync policies.
19. Defined anti-entropy/repair/tombstone safety.
20. Allocated compaction/streaming headroom.
21. Have historical backups independent of replication.
22. Have PITR if business needs point-in-time recovery.
23. Verified backup integrity and KMS restore paths.
24. Verified DR region capacity and application cutover.
25. Have a failback protocol preventing stale authority.
26. Have cross-service reconciliation and CDC restore epochs.

### D. PoC

27. Used real Java driver/configs and representative workloads.
28. Logged successful/unknown writes with IDs.
29. Recorded exact fault timelines and clock sources.
30. Tested single-node, AZ, region routing, and relevant recoveries.
31. Measured p99/errors/quorum/lag/retry storms.
32. Checked correctness and durability per contract.
33. Measured TTRR and N-1 resource pressure.
34. Executed restore drills into isolated environments.
35. Locked canary/pass/fail/inconclusive criteria.
36. Ran multiple seeds/iterations without overclaiming.

### E. Decision

37. Evaluated hard gates before weighted scoring.
38. Used docs/metrics matching exact version/tier/region.
39. Recorded evidence links/run IDs/checksums.
40. Distinguished `PASS`, `FAIL`, `UNKNOWN`.
41. Included TCO for infra, on-call, backups, and egress.
42. Assigned owners for residual risks and runbooks.
43. Set a review trigger/date when workload/region/version changes.

---

## 113. Quick Triage Table

| Signal or Need | Check First | Decision or Action |
| --- | --- | --- |
| "Three replicas" | Same AZ/rack? | Verify placement by failure domain |
| "Has sharding" | How many replicas per shard? | Never equate sharding with redundancy |
| Leader lost | Election, clients, ACK semantics | Measure end-to-end failover |
| AZ lost | Quorum and remaining capacity | Calculate N-1/AZ headroom |
| Restarted node still stale | Log window/catch-up state | Block serving reads violating contract |
| 8-hour replica rebuild | Second-fault risk | Measure TTRR and boost recovery throughput |
| Region A lost | Authority/DR routing/data lag | RPO/RTO and planned promotion |
| Region A returns | Stale writes/split-brain | Fencing and controlled failback |
| DB API timeout on write | Unknown commit outcome | Idempotency and reconciliation |
| Redis cache lost | Origin capacity | Rate-limit, degrade, warm cache |
| Cassandra loses a rack | RF/CL/rack mapping | Verify consistency availability |
| MongoDB sharded cluster loses router | mongos/config topology | Eliminate service-path SPOF |
| DynamoDB GSI stale | Eventual GSI behavior | Never use as booking authority |
| OpenSearch yellow | Unassigned replica shards | Measure redundancy recovery |
| Search index lost | Canonical source/backup | Restore/reindex and CDC catch-up |
| Accidental delete on all replicas | Clean historical point | PITR/backup restore |
| Backup succeeds yet restore fails | IAM/KMS/quota/schema | Run DR restore drill |
| Compaction + streaming fill disk | Free space/IOPS | Throttle and capacity planning |
| Hot key despite many nodes | Partition routing | Fix access pattern/valid authority |
| "Multi-region" feature | Actual consistency/replication options | Test exact version/region |
| High score yet missing DR | Hard gate unknown | Require PoC before selecting |
| Needs 99.95% SLO | Error budget and failover frequency | Assess planned maintenance impact |
| Compliance bans data abroad | Replica/backup regions | Data residency hard gate |

---

## 114. Conclusion: Select by Topology and Evidence, Not Slogans

**Checking topology, fault tolerance, and recovery mechanisms** turns a product name and a cluster sketch into **measured commitments**.

A sound NoSQL solution must answer:

- **Where do data and write authority reside?** Which shards, replicas, control nodes, routing dependencies, and AZ/region placements exist?
- **When components fail, do serving conditions still hold?** What happens to quorum, leader election, read consistency, durability ACKs, networking, and remaining capacity?
- **When the system resumes, is the data still right?** How are unknown write outcomes, idempotency, stale reads, split-brain, and business invariants controlled?
- **When recovery is required, how is it executed?** Are there runbooks and evidence for failover, replica rebuild, repair, historical backups, PITR, and cross-service reconciliation?
- **Does it hit committed RPO/RTO and SLOs?** Was it tested with representative workloads, fault scenarios, and datasets?
- **Are remaining costs and risks acceptable?** What are TCO, on-call, storage/egress, data residency, IAM/KMS, vendor limits, and test confidence?

Do not count nodes alone: inspect **failure domains, quorums, N-1 headroom, authority, read/write policies, log windows, backup independence, and end-to-end client routing**. Do not merely ask "does it have failover?": measure **user impact duration, survival of ACKed writes, time back to full redundancy, and actual restorability from backups**. When comparing MongoDB, Cassandra, DynamoDB, Redis, OpenSearch, Cosmos DB, or others, score **concrete configurations in business context**, never generic family marketing. Only once hard gates are met and backed by PoC records do weighted scores and costs form a solid basis for selection.
