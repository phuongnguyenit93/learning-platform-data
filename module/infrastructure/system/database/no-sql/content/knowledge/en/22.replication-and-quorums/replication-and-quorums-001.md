# Replication Goals and Failure Domain Modeling in NoSQL

A NoSQL database storing three copies of the same data can survive the failure of a single server — **but it may not survive the failure of a rack, an availability zone, or an entire deployment region**. If all three copies reside on three machines in the same data center sharing a power source, a power outage can disconnect all three simultaneously.

Conversely, placing copies across distant geographic regions can reduce the risk of a single shared physical incident, but increases data transfer latency, network cost, and the difficulty of reaching a quorum when inter-region links are disrupted.

That is why designing **replication** does not stop at the question "how many replicas are needed?". You must also answer:

1. **Why are we replicating?** To increase availability, prevent data loss, serve reads close to users, perform zero-downtime maintenance, or support disaster recovery?
2. **What failures do we want to tolerate?** Process, server, disk, rack, availability zone (AZ), region, network, accidental human action, or software bug?
3. **Are the replicas truly independent?** Do they share a power source, storage controller, network switch, encryption key, control plane, or a mechanism that deletes data across all nodes simultaneously?
4. **When a failure domain is lost, does the quorum still function?** Can the system continue serving reads/writes at the required consistency level, or must it reject requests?
5. **During recovery, how does the system restore data and correctness?** Are logs, snapshots, anti-entropy, repair, backups, and failover procedures sufficiently clear?

This lesson belongs to the **Replication and Quorums** chapter of **NoSQL Databases**, focusing on replication goals, failure domain modeling, and how to turn RPO, RTO, availability, and latency requirements into a verifiable topology. Examples use MongoDB, Cassandra, Redis, and principles applicable to managed NoSQL services such as DynamoDB.

---

## 1. What Is Data Replication?

**Replication** is maintaining multiple instances of data — or sufficient information to recover/access data — across different nodes/locations according to a protocol.

A conceptual diagram:

```text
                 Application
                    |
                    v
             +--------------+
             | Node A       |
             | Primary      |
             +--------------+
                 |      |
         replicate      replicate
                 |      |
                 v      v
         +----------+ +----------+
         | Node B   | | Node C   |
         | Replica  | | Replica  |
         +----------+ +----------+
```

Each replica may hold:

- Data or replication logs needed to reconstruct the data.
- Indexes and metadata serving the read path.
- Replication progress state, such as log index, timestamp, version, or sequence.
- A role in the protocol: leader, follower, voter, read replica, witness/arbiter, or data-only member.
- Engine-specific persistence policies and write acknowledgment levels.

**Not every "member" in a cluster holds a full copy of the data.** For example, an arbiter or witness may participate in role/quorum decisions without storing application data; such a node does not count as a data replica for recovery.

### 1.1. Synchronous vs. Asynchronous Replication

| Characteristic | Conditionally Synchronous (by ACK) | Asynchronous |
| --- | --- | --- |
| Write response | Waits for selected nodes/acknowledgment conditions | May ACK before other replicas receive the data |
| Latency | May increase with network and slow replicas | Typically reduces write-path latency |
| Risk on source node loss | Depends on durability guarantees and where ACKs were recorded | Recent unpropagated writes may be lost |
| Availability on network failure | May decrease if required ACKs cannot be met | May keep accepting writes but must resolve data divergence |
| Use cases | Critical writes requiring bounded fault tolerance | Cache, read replicas, derived data, eventual propagation |

The table above shows **general tendencies**, not complete definitions of individual databases. Some systems allow per-request acknowledgment levels; some use consensus and expose writes only once the commit log reaches quorum; some replicate asynchronously yet still provide certain session guarantees.

**Do not treat "a replica received the write" as equivalent to "the replica persisted it durably to disk"** without knowing the product's WAL/journal/fsync policy.

---

## 2. Different Goals of Replication

Replicating the same dataset can serve multiple goals; each goal implies a different topology and protocol.

### 2.1. Increasing Availability

If one node stops working, another node can serve requests or be elected as the new leader.

Example:

```text
A (primary)   -- hardware failure
B (replica)   -- alive, eligible to become primary
C (replica)   -- alive
```

If the election protocol and quorum remain intact, the cluster can continue operating after failover. However:

- Failover takes time to detect the failure, hold an election, and establish the write path.
- In-flight requests may time out.
- Reads and writes may have different availability conditions.
- Having two nodes "up" does not automatically guarantee the cluster can serve writes if quorum/voter configuration is unsuitable.

**Availability is not merely the number of running nodes**; it is the ability to complete **operations under the promised consistency/acknowledgment guarantees**.

### 2.2. Reducing Data Loss Risk from Node or Disk Failure

If a drive fails completely and another replica holds a valid durable copy, the system has a chance to recover without losing the entire dataset.

However, protecting against single-disk failure differs from protecting against:

- Loss of an entire rack holding multiple drives.
- Failure of an entire AZ.
- Logic bugs that cause every replica to delete data.
- Malware/ransomware with permission to modify all replicas.
- Accidental cluster-wide administrative operations.
- Replicated or undetected data corruption.

**Replication does not replace independent backups and versioned storage.**

### 2.3. Distributing Read Load

Read replicas can serve query requests:

```text
                 Write path
                     |
                 Primary A
                  /      \
                 v        v
            Read B       Read C
```

Depending on the model, the application can route reads to B/C to offload A.

Trade-off: B/C may **lag behind the committed state on A**, or require specific read concern levels before responding. Therefore, scaling reads and ensuring read-your-writes must be addressed together.

### 2.4. Bringing Data Closer to Users

An application with users in Asia and Europe can place read replicas near each user group to reduce network latency.

However, if writes must be acknowledged across multiple regions, the system incurs inter-region network latency. If each region accepts writes independently, it must also resolve conflicts and multi-region business invariants.

**Read locality does not automatically mean local write quorum.**

### 2.5. Maintenance and Upgrades with Reduced Disruption

When multiple independent replicas exist and quorum remains sufficient, you can:

1. Take one node out of service.
2. Perform maintenance or upgrade.
3. Wait for the node to catch up on data.
4. Restore its role.
5. Move on to the next node.

This is *rolling maintenance*. However, if the cluster is already at the minimum node count required for quorum, losing one more node during maintenance can halt writes.

**Fault tolerance under full capacity differs from fault tolerance during maintenance.**

### 2.6. Supporting Disaster Recovery

A replica in another region can reduce dependence on a single geographic location. However:

- It may only be an asynchronous replica with non-zero RPO.
- It may not be ready to assume the primary role.
- Data and encryption keys may depend on the same control plane.
- Redirecting DNS/clients and re-authenticating can lengthen RTO.
- Accepting writes in two regions during a partition may require reconciliation.

Therefore, **disaster recovery** must be designed and tested separately, rather than simply "creating a node in region B".

---

## 3. What Is a Failure Domain?

A **failure domain** is a set of components likely to be affected together by a single shared incident.

A failure domain may be defined by hardware, network, power, physical environment, software, or administration.

Common tiers:

```text
Cloud provider / operating organization
└── Region
    ├── Availability Zone A
    │   ├── Rack 1
    │   │   ├── Host A1
    │   │   │   ├── DB Process A
    │   │   │   └── Volume A
    │   │   └── Host A2
    │   └── Rack 2
    ├── Availability Zone B
    │   └── ...
    └── Availability Zone C
        └── ...
```

**Branches in the diagram do not guarantee absolute independence.** You must verify the actual topology and infrastructure contracts. Two AZs may be designed with many isolated components, yet an entire region can still suffer a shared outage; two regions may depend on the same DNS service, IAM, or application management system.

### 3.1. Failure Domain Model Table

| Failure Domain | Illustrative Incident | How to Reduce Dependency |
| --- | --- | --- |
| **Process** | Database process crash or memory leak | Multiple processes on independent hosts, health checks |
| **Container/VM** | VM stopped, hypervisor bug | Anti-affinity across physical hosts |
| **Disk/Volume** | SSD failure, filesystem corruption | Replicas on separate volumes/devices, checksums/backups |
| **Physical host** | Motherboard, CPU, NIC, or host power failure | Do not place all replicas on the same host |
| **Rack** | Top-of-rack switch or rack power failure | Spread replicas across independent racks |
| **AZ/Datacenter** | Widespread power outage in an AZ | Place replicas across multiple AZs |
| **Region** | Infrastructure region unreachable | Multi-region/DR as required |
| **WAN link** | Connectivity loss between regions | Appropriate quorum/failover policy and temporary state handling |
| **Control plane** | Cloud management API unavailable | Do not depend on control plane operations to serve critical requests |
| **Software/Config** | Bug or misconfiguration pushed to all nodes | Canary, staged rollouts, version compatibility |
| **Security/Permissions** | Key/KMS/IAM unreachable | Resilient dependency design, recovery, and access control |
| **Human error** | Accidental data deletion, faulty schema migration | Independent backups, versioning, permission/approval checks |

A replica on a different host within the same rack protects better against single-host failure; it **does not automatically protect** against switch or rack power failures.

### 3.2. Shared Fate — Multiple Replicas Sharing One Destiny

*Shared fate* is a situation where multiple components fail together due to a single common cause.

Example:

```text
Replica A -> Host 1 -> Rack X
Replica B -> Host 2 -> Rack X
Replica C -> Host 3 -> Rack X

Rack X loses power
         |
         v
    A, B, C all lost
```

Three replicas do not equal three independent failure domains if they all reside in rack X.

A less obvious failure:

```text
Replica A -> AZ 1
Replica B -> AZ 2
Replica C -> AZ 3

All of them:
  - use the same KMS key that cannot decrypt when the dependent service fails,
  - receive the same config update that prevents the database from starting,
  - undergo the same replicated DROP COLLECTION operation.
```

Geographic distribution protects against **physical infrastructure failures**, not automatically against **common-mode software/operational failures**.

---

## 4. Replication Factor (RF) Alone Does Not Define Fault Tolerance

**Replication factor (RF)** is typically the number of data copies maintained within a system-defined scope.

Example RF=3:

```text
Dataset X
  -> Replica A
  -> Replica B
  -> Replica C
```

But there are three placement options:

| Option | Placement of 3 Replicas | Tolerates 1 Host Failure? | Tolerates 1 AZ Loss? |
| --- | --- | --- | --- |
| **P1** | 3 processes on 1 host | No | No |
| **P2** | 3 hosts in 1 AZ | Possibly, if hosts are independent | No |
| **P3** | 3 AZs, 1 replica per AZ | Possibly | Possibly, **if quorum and topology are appropriate** |

The word "possibly" matters: when an AZ is lost, the outcome still depends on **how the system elects leaders, the ACK level, voter count, infrastructure independence, and the actual state of remaining nodes**.

### 4.1. Replication Factor per Dataset or per Cluster?

In sharded/partitioned systems, RF typically applies to **a shard/partition/range**, meaning not every node holds the entire database.

Example:

```text
Shard 1 -> A, B, C
Shard 2 -> B, C, D
Shard 3 -> C, D, E
```

One node may hold replicas for multiple shards. When a node is lost, **multiple shards are affected simultaneously**, while the number of remaining replicas differs per shard.

You must inspect **the placement of each shard**, not just the total node count of the cluster.

### 4.2. Higher RF Does Not Mean Linear Availability Gains

RF=5 can protect against more failures than RF=3 if copies are placed independently with an appropriate quorum. However, it also brings:

- Additional storage capacity.
- Additional replication traffic.
- Increased time and bandwidth for bootstrap/repair.
- Potentially higher latency if the ACK level requires more replicas.
- More members to manage, upgrade, and replace.

If all five replicas share a single common failure domain, increasing RF from 3 to 5 **does not protect** against losing that domain.

---

## 5. Independent vs. Correlated Failure Models

To see the impact of placement, we can use a very simple probability model.

Suppose each host has failure probability \(p\) over an observation window. If **truly independent**, the probability that all three hosts fail together is:

\[
P(\text{all three fail}) = p^3
\]

For example, \(p=0.01\):

\[
p^3 = 0.000001
\]

However, if all three hosts sit in the same rack and the rack can lose power, the probability of losing all replicas is **not merely** \(p^3\). You must account for shared rack risk and other dependencies.

### 5.1. A Fault Tree Representation

```text
No available replicas remaining
        |
        +-- Shared failure of rack / AZ / region
        |
        +-- All hosts fail independently
        |
        +-- Config or permission error making all replicas unusable
        |
        +-- Network failure preventing clients from reaching quorum
```

This is a **qualitative fault tree**. Do not assign concrete probabilities to each branch without empirical measurements and verified independence assumptions.

### 5.2. Co-Failure Probability Differs from Quorum-Loss Probability

With three replicas, if a **2/3 majority** is required to write, the cluster loses write capability before all three replicas fail: having just **two members unable to participate in quorum** is enough to disrupt writes.

Therefore, distinguish between:

- **Loss of all data copies:** risk of total data loss if no recovery source remains.
- **Insufficient quorum:** writes may temporarily stop even though one intact copy remains.
- **Loss of leader:** failover may be required even though a majority of nodes are alive.
- **Loss of client–cluster path:** nodes may still be running while clients cannot reach them.

Availability and durability have **different failure thresholds**.

---

## 6. Basic Quorum and Its Meaning for Failure Domains

In many majority-voting systems, with \(N\) voting members, a majority is:

\[
Q = \left\lfloor \frac{N}{2} \right\rfloor + 1
\]

| Voters \(N\) | Majority \(Q\) | Max Unavailable Voters Before Losing Majority |
| ---: | ---: | ---: |
| 1 | 1 | 0 |
| 2 | 2 | 0 |
| 3 | 2 | 1 |
| 4 | 3 | 1 |
| 5 | 3 | 2 |
| 7 | 4 | 3 |

This table reflects the math of a **voter-set majority**. It **does not directly describe** read/write quorums in every NoSQL engine; for instance, Cassandra uses consistency levels and replica strategies that differ from MongoDB/Raft leader election.

### 6.1. Three Voters Across Three AZs

```text
AZ A: Voter 1
AZ B: Voter 2
AZ C: Voter 3

Majority = 2/3
```

When AZ A is lost:

```text
AZ A: X
AZ B: Voter 2
AZ C: Voter 3

2/3 remaining -> majority can be maintained
```

Such a configuration can tolerate the loss of **one AZ** for operations requiring a majority, provided the network between the two remaining AZs works and other protocol conditions are met.

### 6.2. Three Voters Skewed 2–1 Across Two AZs

```text
AZ A: Voter 1, Voter 2
AZ B: Voter 3

Majority = 2/3
```

- Loss of AZ B: two voters remain in A, so majority can be reached.
- Loss of AZ A: only one voter remains in B, **cannot reach majority**.

The outcome is asymmetric. The system tolerates losing one specific AZ, but **cannot tolerate losing any arbitrary AZ**.

### 6.3. Are Two Voters Across Two AZs Actually Good?

```text
AZ A: Voter 1
AZ B: Voter 2
Majority = 2/2
```

Losing one AZ leaves 1/2, failing majority. Hence a 2-voter topology usually does not provide write availability across a single voter failure under majority semantics.

A **witness/arbiter in a third domain** can assist elections in some systems, but keep in mind:

- A witness may **hold no data**.
- It does not increase the number of copies available to recover the dataset.
- Protocol details and durability/commit conditions must still be evaluated separately.
- If data resides on a single surviving node, having a tie-breaking vote does not necessarily recover unpersisted recent writes.

**Do not count a witness as a data replica.**

---

## 7. Read/Write Quorum \(R + W > N\) and Its Limits

In a simple quorum model:

- \(N\): number of replicas in a fixed set.
- \(R\): number of replicas required to participate in a read.
- \(W\): number of replicas required to participate in a write.

If:

\[
R + W > N
\]

then every read quorum and write quorum within the same set \(N\) **must intersect in at least one replica**.

Example:

\[
N=3,\ R=2,\ W=2\ \Rightarrow\ R+W=4>3
\]

However, **quorum intersection does not automatically guarantee linearizability**.

### 7.1. What Additional Assumptions Are Needed?

To conclude that reads observe the right version, you also need to know:

1. How the system selects the newest version from responses.
2. How concurrent writes and conflicts are handled.
3. Whether membership can change during an incident.
4. Whether **sloppy quorum**, hinted handoff, or temporary writes outside the original set are used.
5. When a write is considered committed.
6. Whether replicas ACK from RAM or after durability sync.
7. During failover, how log/leader terms preserve ordering.
8. Whether an operation spans one key or multiple documents.

**Never use a single inequality as proof that a system is "strongly consistent in all situations".**

### 7.2. Election Majority and Data Quorum Are Two Separate Questions

In some engines, majority votes are used to **elect a leader**. A write concern level may require **data-bearing members** or specific commit conditions.

A voting member without data can help decide who the leader is, but does not itself create a durable data copy on an extra host.

Therefore, distinguish between:

- **Election quorum:** who is authorized to be leader.
- **Commit/write quorum:** when a write is declared complete.
- **Read quorum:** how read data is determined.
- **Data replica count:** where recovery data actually resides.

Depending on the engine, these sets may overlap or differ.

---

## 8. A Failure Matrix for a Three-AZ Topology

Assume three **data-bearing replicas/voters**, each placed in an independent AZ within the same region. The model uses a 2/3 majority.

| Incident | Reachable Data Replicas | Majority? | Expected Behavior |
| --- | ---: | --- | --- |
| No failure | 3 | Yes | Normal reads/writes as configured |
| Process loss in A | 2 | Yes | Can failover/continue, then recover A |
| Entire AZ A lost | 2 | Yes | Majority operations can continue if B–C are connected |
| Simultaneous loss of AZ A and B | 1 | No | Majority writes cannot complete |
| Network loss A ↔ B,C | 2 on one side, 1 on the other | Only the 2/3 side | Minority side must not claim majority leadership |
| Client cannot reach cluster | All 3 nodes may still run | Internal quorum may remain | Client still fails to complete requests |
| Entire region lost | 0 | No | Requires DR in another region; cannot assume availability |

This table holds only under **the diagram's assumptions**. A real deployment may experience leader loss, re-election timeouts, leases, fencing, read preferences, or voting configurations that alter observed behavior.

### 8.1. Why Losing One AZ Does Not Mean "Zero Disruption"

When the AZ hosting the leader fails:

1. Clients may encounter timeouts or connection errors.
2. Remaining nodes must detect the failure.
3. The protocol may elect a new leader.
4. Drivers/apps must update routing.
5. Reads/writes resume after a transition interval.

Thus, **the ability to continue operating after failure** is not synonymous with **zero downtime**. RTO and p99 latency during failover still need measurement.

### 8.2. Two Surviving AZs Isolated from Each Other

If AZs B and C both have running machines but the network link between them breaks, **no group of 2 voters can connect**, unless an alternate path exists. The cluster can lose majority without any additional hardware failure.

**"Healthy" node counts on a dashboard are not enough**; connectivity between required members must be verified.

---

## 9. Leader–Follower, Multi-Leader, and Leaderless Models

### 9.1. Leader–Follower

One node is permitted to accept writes as the ordering source, and followers replicate from it.

```text
Client WRITE
    |
    v
Leader A ---- replicate ----> Follower B
    |
    +------- replicate ----> Follower C
```

Advantages:

- A clear single coordinator for write ordering.
- Easy to identify the primary write path.
- Fits certain transaction models and log replication.

Risks/trade-offs:

- The leader is a centralized write bottleneck.
- Requires election/fencing to prevent **two leaders from being trusted simultaneously**.
- Followers can be stale if asynchronous reads are allowed.
- Failover must handle uncommitted writes and client retries.

### 9.2. Multi-Leader

Multiple regions/nodes can accept writes and synchronize afterward.

```text
Region A leader <---- async sync ----> Region B leader
      ^                                 ^
      |                                 |
   Clients A                         Clients B
```

Advantages: writes close to users and ability to continue accepting local operations during some partitions.

Trade-offs:

- Two leaders can modify the same key or create conflicting constraints.
- Requires conflict resolution, versioning, merging, or coordination.
- Replica convergence alone does not protect unique seats, quotas, or payments.

**A feature allocating scarce resources should not be made unconditionally multi-leader just for low latency.**

### 9.3. Leaderless/Quorum-Oriented

The client/coordinator sends reads/writes to multiple replicas according to a consistency level. The system may use versions, timestamps, repairs, and reconciliation mechanisms.

Having no fixed leader **does not mean no consensus protocol is needed for certain invariants**. In Cassandra, LWT operations use a separate mechanism from regular reads/writes.

### 9.4. Choosing a Model from Requirements

| Problem | A Potentially Suitable Approach |
| --- | --- |
| Strictly ordered writes with low conflict | Leader–follower/consensus commit |
| Multi-region reads, single-region writes | Source leader + read replicas across regions |
| Multi-region writes accepting reconciliation | Multi-leader/active-active with conflict policy |
| Events/counters with safe merge | Eventual/CRDT suitable |
| Multi-region unique seat | Atomic authority, escrow/reservation, or equivalent protocol |
| Multi-document transactions | Engine with published atomicity/isolation scope |

---

## 10. Replica Placement Across Failure Domains

A core rule is **do not place multiple replicas of the same shard in the same failure domain if the goal is to survive losing that domain**.

### 10.1. Anti-Affinity

*Anti-affinity* is a rule that avoids scheduling replicas that need independence onto the same host/rack/AZ.

Example:

```text
Wrong for single-host fault tolerance:
  Shard S replica A -> Host X
  Shard S replica B -> Host X
  Shard S replica C -> Host Y

Better:
  Shard S replica A -> Host X
  Shard S replica B -> Host Y
  Shard S replica C -> Host Z
```

If the goal is tolerating **one AZ loss**, Hosts X/Y/Z must also be placed in appropriate AZs; merely using different hosts is insufficient.

### 10.2. A Placement Table by Target

| Fault Tolerance Goal | Minimum Placement to Consider | Additional Constraints |
| --- | --- | --- |
| Single process loss | Multiple independent processes | No shared faulty process manager dependency |
| Single host loss | Replicas on distinct physical hosts | Avoid sharing storage/VM host |
| Single rack loss | Spread across independent racks | Truly separate rack network/power |
| Single AZ loss | Spread across multiple AZs, quorum remains after AZ loss | Protocol/leader/clients stay connected |
| Single region loss | Data/quorum/DR placed in multiple regions | WAN latency, failover, data residency |
| Logic bug/accidental deletion | Replicas are not enough | Separate-privilege backup/PITR/retention |
| Malware/credential compromise | Replicas are not enough | Immutable backup, privilege/trust-domain isolation |

**Placement is part of the failure model**, not an "infrastructure detail" to delegate arbitrarily and optimize later.

### 10.3. Shard-Aware Placement

If a cluster has 50 shards, you must avoid letting a single AZ hold **the majority of voters for too many shards** such that losing that AZ prevents many shards from accepting writes.

Check:

- Where the replicas of **each shard** are placed.
- Whether each shard retains quorum after losing one AZ.
- Whether leaders are overly concentrated in one AZ.
- Whether any node holds too many "hot" shards creating load risk.
- Whether rebalancing temporarily degrades placement.

---

## 11. Single Region or Multi-Region?

A region typically contains multiple AZs; deploying across AZs and deploying across regions serve **different goals**.

### 11.1. Three Replicas Across Three AZs in One Region

```text
Region R1
  AZ A: Replica 1
  AZ B: Replica 2
  AZ C: Replica 3
```

This can satisfy single-AZ fault tolerance with a 2/3 majority, but **losing the entire region R1** can still render the cluster unavailable.

Common advantage: inter-AZ latency is much lower than inter-region WAN (must be measured per provider and location).

### 11.2. Three Replicas Split 2–1 Across Two Regions

```text
Region R1:
  AZ A: Replica 1
  AZ B: Replica 2

Region R2:
  AZ C: Replica 3
```

With a 2/3 majority:

- Lose R2: two replicas remain in R1, majority can be reached.
- Lose R1: only one replica remains in R2, cannot reach majority.

**Having replicas in two regions does not mean the system can survive losing either region and keep writing.**

### 11.3. Three Replicas Across Three Regions

```text
Region R1: Replica 1
Region R2: Replica 2
Region R3: Replica 3
```

If connectivity and protocol permit, a 2/3 majority can survive losing one region.

However, a majority write may need to **wait on inter-region links**, impacting p95/p99 latency and write acceptance when the WAN degrades. Low-latency applications must consider **the geography of the quorum**, not only the replica count.

### 11.4. Primary Region and DR Region Model

Another approach:

```text
Primary region:
  Replicas A, B, C -> normal serving

DR region:
  Async standby / backup / restore target
```

This approach separates **AZ availability** from **disaster recovery**. It does not necessarily provide RPO=0 when the primary region fails, because the DR region may not have received every write.

This can be a sensible choice if the product accepts **a defined RPO and RTO**, rather than paying multi-region latency on every commit.

---

## 12. RPO, RTO, Availability, and Latency Must Be Expressed as Concrete Targets

### 12.1. RPO (Recovery Point Objective)

**RPO** is the target limit on the amount of data that may be lost when a defined incident type occurs.

Example:

> "Upon total loss of the primary region, accept losing at most up to 5 minutes of unreplicated changes."

This is a **stated requirement**, not an automatic promise of replication.

If the application cannot accept losing **any acknowledged write** when a region is lost, it needs a commit and durability protocol strong enough across the failure model's domains, along with practical verification.

### 12.2. RTO (Recovery Time Objective)

**RTO** is the target time to restore service.

A DR replica may have data, yet still require:

- Promoting a new primary.
- Updating permissions, DNS, and firewall/routing.
- Ensuring no old writer continues accepting writes.
- Validating the dataset and executing recovery.
- Waiting for applications/queues/caches to become ready.

RTO can remain high even when data is fully replicated.

### 12.3. Availability SLO

For example, a contract might state:

> "During the loss of one AZ, read and write APIs for shards retaining quorum must be able to recover within the verified target time."

You must define:

- Which reads? Local, majority, snapshot, or linearizable?
- Which writes? Single-document or multi-document transactions?
- Is **failover duration** counted as downtime?
- Are operations returning **PENDING** counted as available?
- When quorum is lost, does the API return an error or fall back to a different consistency level?

**Operation-level availability** matters more than a "server responds to ping" indicator.

### 12.4. Latency SLO

A write requiring an ACK from a distant region depends on WAN round-trip time. Choosing a high RF without changing the ACK requirement may affect write latency less than choosing a write quorum spanning multiple regions.

Do not trade off latency based only on **averages**. Measure p95/p99 under packet loss, congestion, a slow replica, or temporary AZ disconnection.

---

## 13. Replica Durability and Quorum Are Not the Same Thing

Suppose two replicas both send an ACK for a write. At least two questions remain:

1. **Does ACK mean the data is in RAM or durable via log/journal?**
2. **Does the protocol guarantee the write survives failover, leader change, and replay?**

An ACK from two nodes **does not automatically answer** either question.

### 13.1. Logs, Journals, and Storage Sync

An engine may do:

```text
Client write
     |
     v
Append WAL/commit log
     |
     v
Update memory state
     |
     v
Sync log per policy
     |
     v
ACK per write concern
```

Exact timing and ordering depend on the engine.

If the WAL is not durably synced, a power failure can lose recent changes under the system's fault model. If two replicas share a single failing power source, two ACKs still do not protect against that shared risk.

### 13.2. Do Not Assume RPO=0 from RF=3 Alone

To state an RPO target, you must specify:

- Which writes count as **committed/ACKed**.
- Where that write's data/log is durable.
- Which failure domains can fail simultaneously.
- Whether it is protected against failover/leader rollback.
- How recovery identifies the true commit point.
- Whether backup/PITR exists to recover from logic failures.

RF is a **placement parameter**, not a complete recovery contract.

---

## 14. Replication Is Not Backup

This is a critical operational distinction.

| Scenario | Can Replication Help? | Is Backup/PITR Usually Needed? |
| --- | --- | --- |
| One node dies | Yes, if other replicas qualify | Recommended for broader protection |
| One disk fails | Yes, if data elsewhere is durable | Yes |
| One AZ is lost | Yes, if placement/quorum are appropriate | Yes |
| Accidental collection drop | Replicas usually replicate **the drop command too** | **Yes** |
| App writes logically bad data | Replicas may store the same bad data | **Yes**, plus business validation |
| Ransomware encrypts data on multiple nodes | Probably not | **Immutable/offsite backup** |
| Propagated corruption | Probably not | Verified backups and checksums |
| Entire region lost | Only with suitable topology/DR | Yes, in another failure domain |
| Need to restore to yesterday's state | Current replicas are insufficient | **PITR/historical snapshots** |

### 14.1. Why Logic Errors Replicate Easily

```text
Admin accidentally runs DROP COLLECTION orders
            |
            v
Primary executes it
            |
            v
Replication propagates the change
            |
            v
All replicas lose the collection together
```

A system can **faithfully replicate an operational mistake**. That is not a bug in the replication protocol, which is why separate protection against deletion/corruption is required.

### 14.2. A Good Backup Must Prove Restore Capability

Check:

- Are snapshots/backups consistent while data is changing?
- Is PITR available from logs, or only periodic snapshots?
- Is data encrypted, and are keys recoverable?
- Are backups stored outside the cluster's failure domain?
- Are retention and immutable/versioned protections enabled?
- Can you restore into **an isolated environment** and verify checksums/invariants?
- Does actual restore RTO meet requirements?

**An untested backup is merely an unproven assumption.**

---

## 15. MongoDB Replica Set: Three-AZ Placement Example

MongoDB typically organizes a replica set with a primary and secondaries, using election and configurable write concern.

### 15.1. Deployment Diagram

```text
Primary region
  AZ-a: db-a.example.test :27017  (data-bearing voter)
  AZ-b: db-b.example.test :27017  (data-bearing voter)
  AZ-c: db-c.example.test :27017  (data-bearing voter)

Voters: 3
Majority: 2
```

These hostnames are illustrative only. To practice for real, you need three configured `mongod` processes running in a **test replica set** with appropriate connectivity and security.

### 15.2. Illustrative Initialization Config

Run in `mongosh` on a **test deployment being prepared for initialization**; do not re-run on an existing production replica set:

```javascript
rs.initiate({
  _id: "rsGeoLab",
  members: [
    {
      _id: 0,
      host: "db-a.example.test:27017",
      priority: 1
    },
    {
      _id: 1,
      host: "db-b.example.test:27017",
      priority: 1
    },
    {
      _id: 2,
      host: "db-c.example.test:27017",
      priority: 1
    }
  ]
});
```

Compatible configuration must already exist on each node, such as the replica set name and network/authentication settings per MongoDB documentation. This snippet does not start servers or guarantee the hostnames exist.

### 15.3. A Write Operation with Majority Concern

```javascript
const lab = db.getSiblingDB("nosql_replication_lab");

lab.orders.insertOne(
  {
    _id: "order-01",
    status: "CONFIRMED",
    createdAt: new Date()
  },
  {
    writeConcern: {
      w: "majority",
      wtimeout: 10000
    }
  }
);
```

`wtimeout` is the wait limit for the write concern in this example, **not a guarantee that an expired write was not applied**. When encountering a write concern error, the data may have been partially written or not yet reached the acknowledgment level; the application must **reconcile state** and retry safely.

### 15.4. When the AZ Hosting the Primary Is Lost

- The primary may lose connectivity.
- The two remaining voters can hold a majority and elect a new primary.
- The driver must discover the new topology.
- In-flight requests may fail/timeout and require retries under supported semantics.

To claim **no loss of ACKed data**, you must verify **write concern, journal/durability, majority commit state, and the fault model**. Do not equate `w:1` with `w:"majority"`.

### 15.5. An Arbiter Does Not Replace a Data-Bearing Replica

An arbiter can help cast votes in certain topologies, but holds no application data.

For instance, two data nodes + one arbiter in a third AZ may improve some election scenarios, **but does not provide three data copies**. You must also examine data-node loss, write concern conditions, and application availability.

Do not use an arbiter as the sole way to "achieve RF=3".

---

## 16. Cassandra: Topology, Replication Factor, and Network Topology Strategy

Cassandra is an example of a wide-column distributed NoSQL database where replicas are placed by partition/token range and topology. Its consistency model differs from leader–follower replica set majority elections.

### 16.1. Per-Datacenter Replication Configuration

CQL example:

```sql
CREATE KEYSPACE geo_lab
WITH replication = {
  'class': 'NetworkTopologyStrategy',
  'dc1': 3,
  'dc2': 3
};
```

Meaning: the keyspace uses a replication factor of 3 in `dc1` and 3 in `dc2`, subject to Cassandra's topology and constraints.

**This does not mean six nodes total hold the entire keyspace.** Replicas are distributed across partitions and token ranges.

### 16.2. Rack Awareness and Snitch

Cassandra uses datacenter/rack information provided by the snitch/topology to guide replica placement.

If the topology configuration is misdeclared — for example, three nodes physically in the same rack are labeled as different racks — placement logic cannot protect against a real rack failure.

Verify topology metadata against **physical infrastructure**.

### 16.3. LOCAL_QUORUM and QUORUM

With RF=3 in one datacenter, `LOCAL_QUORUM` typically requires a majority of replicas within the local datacenter for that operation.

Conceptual example:

```sql
CONSISTENCY LOCAL_QUORUM;
SELECT * FROM geo_lab.orders
WHERE order_id = 'order-01';
```

However:

- `LOCAL_QUORUM` does not necessarily wait for replicas in other datacenters.
- A locally acknowledged read/write does not automatically provide RPO=0 upon **loss of the entire local datacenter/region**.
- `QUORUM`, `EACH_QUORUM`, and other levels have specific conditions and scopes; consult documentation for your exact version.
- Regular CQL writes are not by default multi-partition serializable transactions.

### 16.4. Repair, Hinted Handoff, and Anti-Entropy

When a replica is temporarily offline, the system needs mechanisms to catch up or repair divergence according to policy.

Mechanisms such as hinted handoff and repair/anti-entropy **should not be assumed to guarantee eternal recoverability of every record**. Tombstone retention, repair schedules, and the state of involved replicas affect the ability to avoid stale data resurrection.

Long-term durability requires **operational repair and backups**, not just setting RF.

---

## 17. Redis Replication and Sentinel: Separating Roles

Redis typically has a primary and replicas with its own replication mechanism. Redis Sentinel can assist with monitoring and orchestrating failover in deployments that use it.

### 17.1. Asynchronous Replicas

```text
Redis primary
     |
     +----> Replica A
     |
     +----> Replica B
```

A replica can lag behind. When the primary fails, recent writes **that have not reached the promoted replica** may be lost after failover, depending on mechanism and timing.

Do not assume multiple Redis replicas automatically imply **strong durability of every ACKed write**.

### 17.2. Sentinel Quorum Differs from Data Replica Count

Sentinel quorum is used for **failure detection and failover orchestration**, not as a data write quorum equivalent to a majority-committed transaction.

Distinguish between:

- Number of Redis servers holding data.
- Number of Sentinels participating in monitoring/voting per the algorithm.
- How caught up the replicas are.
- AOF/RDB persistence and fsync levels.
- How clients are routed to the new primary.

Having "three Sentinels" **does not mean having three durable data copies**.

### 17.3. Redis Cluster and Placement

In Redis Cluster, check how masters/replicas are distributed across hosts/AZs, along with hash slot coverage and failover. A cluster with many nodes where each slot lacks a replica in an independent failure domain can still lose data or availability for that slot when one domain fails.

---

## 18. Managed NoSQL Services: Do Not Guess the Replica Count

With a managed service like DynamoDB, the provider manages replication and multi-AZ storage internally per its service architecture. Customers do not necessarily see or control individual replicas as in a self-managed replica set.

Distinguish between:

- **Intra-region replication** managed by the service.
- **Cross-region replication** via global tables or an equivalent feature.
- **Read API consistency** for a specific resource/region.
- **Multi-region write conflicts** and resolution rules.
- **Backup/PITR** within the scope supported by the service.
- **Failover and SLA**: is it automatic in all scenarios, and are route/DNS changes needed?

### 18.1. Do Not Extrapolate from the Label "Multi-AZ"

A service advertised as multi-AZ may protect against single-AZ loss under specific conditions. Yet you cannot automatically conclude:

- Losing an entire region leaves service uninterrupted.
- Global tables offer strong consistency across all regions.
- A local transaction spans all multi-region replicas.
- Writes ACKed in region A cannot be lost under any failure type.
- Backups and PITR inherently protect against compromised accounts.

**The SLA and specific API documentation are the authoritative sources of guarantees.**

---

## 19. How Do Placement and Consistency Levels Affect Latency?

### 19.1. A Qualitative Comparison

| Topology | Reads Near Users | Writes Needing Quorum | Fault Tolerance |
| --- | --- | --- | --- |
| 3 replicas same AZ, different hosts | Often fast locally | Minimal inter-AZ network | Does not survive AZ loss |
| 3 replicas in 3 AZs, same region | Depends on routing | Must cross AZs within region | Can tolerate one AZ loss |
| 3 replicas in 3 regions | Local replica in each region | Quorum may cross WAN | Can tolerate one region loss per protocol |
| Primary region + async DR | Faster primary reads/writes | No WAN needed per primary ACK | DR may have non-zero RPO |

This table omits exact latency numbers because they depend on infrastructure, location, load, read/write concern, and time of measurement.

### 19.2. Followers Serve Fast Reads but May Be Stale

Sending a read to a nearby follower can reduce network latency. If the user just wrote to a distant primary, additional mechanisms are needed:

- Session-level read-your-writes.
- Causal consistency/version tokens.
- Routing reads to the primary for an appropriate window/scope.
- Waiting for the follower to reach a minimum version.

**Optimizing network distance does not automatically satisfy freshness.**

### 19.3. Quorum Tail Latency

If a quorum requires ACKs from two of three replicas, write latency can track **the second-fastest replica** under a simple model. When one replica slows down or the network experiences packet loss, p95/p99 latency can spike.

Measure under varied load and failure conditions, not solely when all nodes are healthy.

---

## 20. Capacity Planning: Every Replica Has a Real Cost

The replication factor typically multiplies logical storage demand by the number of copies, while real cost also includes logs, indexes, compaction, snapshots, network, and overhead.

A rough calculation:

\[
\text{Raw replicated data size} \approx
D_{\text{logical}} \times RF
\]

With 2 TiB of logical data and RF=3:

\[
2 \text{ TiB} \times 3 = 6 \text{ TiB}
\]

**6 TiB is not the final disk capacity forecast.** Overhead also includes:

- Indexes and metadata.
- WAL/commit logs or journals.
- MVCC versions/tombstones.
- Free space needed for compaction/rebalancing.
- Differing compression ratios.
- Temporary files and snapshots.
- Independent backups.

### 20.1. Replication Bandwidth

If logical ingest rate is 100 MiB/s, multiple replicas can generate substantial network traffic, especially across regions.

Do not naively assume **network cost = 100 MiB/s × RF** in every architecture: fanout topology, compression, batching, chain replication, and data transfer billing all vary.

### 20.2. Recovering a Node Can Increase Load

When replacing a failed node, the new replica must:

1. Receive a snapshot/bootstrap state.
2. Receive deltas/logs generated during the copy.
3. Build/sync indexes or metadata if required by the engine.
4. Catch up with current progress.
5. Be allowed to serve/assume a role per the protocol.

This process consumes I/O, CPU, and network bandwidth on surviving replicas. If the cluster is barely holding quorum, rebuilding is a **high-risk window for a subsequent failure**.

---

## 21. Recovery Process After Losing a Failure Domain

A runbook must lay out clear step-by-step procedures.

### 21.1. When a Host Dies

```text
1. Detect that the host/process is no longer serving.
2. Classify host failure vs. network failure.
3. Verify quorum and affected shards.
4. If needed, failover to an eligible replica.
5. Prevent the old node from acting as an unauthorized writer.
6. Replace host/volume and provision a new replica.
7. Bootstrap data, catch up, and validate state.
8. Confirm placement has returned to the required fault-tolerance level.
```

Never automatically initialize an empty cluster during a network partition when existing nodes still hold valid data and are only temporarily unreachable.

### 21.2. When an AZ Is Lost

Check:

- Does each shard/replica set retain quorum in the surviving AZs?
- Can a new leader be elected from eligible members?
- Do load balancer/DNS configurations route traffic to surviving AZs?
- Does read preference accidentally force clients to read from the lost AZ?
- Do dependencies like KMS, secrets, or network gateways live in that same AZ?
- Is there enough capacity headroom to handle traffic with fewer replicas?

**Having sufficient quorum without sufficient capacity** can still cause the service to miss its SLOs.

### 21.3. When a Region Is Isolated

A region may still be running while cut off from other regions. If both sides believe they are primary, the risk of **split brain** can lead to conflicting writes.

The protocol needs:

- Proper membership/election/terms or fencing.
- Rules determining which side may accept writes.
- A mechanism preventing the old primary from continuing to accept writes once stripped of authority.
- Policies for handling acknowledged vs. uncommitted writes.
- A failback procedure that avoids overwriting newer versions.

Do not enable writes in the DR region **manually on guesswork** without verifying that the old primary has been isolated/fenced per the runbook.

---

## 22. Reconfiguration and Risks During Transitions

Replication topology changes when:

- Adding/removing nodes.
- Replacing drives or hosts.
- Upgrading versions.
- Migrating from two AZs to three AZs.
- Opening a new region.
- Rebalancing shards.
- Moving a primary for maintenance.

### 22.1. "New Node Created" Does Not Mean Safe

A new node may be in states such as:

```text
CREATED -> BOOTSTRAPPING -> CATCHING_UP -> READY -> VOTING/READING
```

Do not count it toward data recovery capacity until it **holds complete state and meets engine eligibility requirements**.

If you shift roles/quorum too early, the cluster may have more voters while the data itself has not yet been replicated as required.

### 22.2. Membership Changes Must Preserve Quorum Intersection

In consensus-based systems, safe membership changes usually require a dedicated protocol to prevent old and new configurations from forming disjoint quorums and committing conflicting histories.

Do not change multiple voting members at once simply by editing config files if the engine requires a safe reconfiguration procedure.

### 22.3. Risk Windows During Maintenance

For example, in a 3-AZ topology with a 2/3 majority, if one replica is under maintenance and another AZ fails, only one voter remains → loss of majority.

Maintenance schedules should:

- Confirm all nodes are healthy and caught up.
- Limit the number of simultaneously unavailable nodes.
- Pause immediately if replication lag or topology anomalies appear.
- Include a rollback plan.
- Avoid risky changes when infrastructure conditions are unstable.

---

## 23. External Dependencies Creating Hidden Failure Domains

Even three replicas placed across three AZs can all go down together due to a shared dependency.

### 23.1. KMS and Encryption Keys

If data is encrypted and nodes cannot fetch or use keys to start up or read files, they may fail to serve even though physical data files are intact.

Design key availability, rotation, permissions, and key backup/recovery in accordance with the fault model.

### 23.2. DNS, Service Discovery, and Load Balancers

The database may be healthy while applications still cannot reach it if:

- Domain names fail to resolve.
- The load balancer only routes to backends in the lost AZ.
- Service discovery caches stale topology.
- Drivers fail to handle reconnections/primary elections.

**Client-observed availability** reflects true service quality.

### 23.3. Configuration and Simultaneous Rollouts

A faulty configuration pushed to every node can crash all database processes. Multi-AZ placement cannot cure a common-mode bug.

Use canaries, staged rollouts, compatibility testing, feature flags, and rollback plans.

### 23.4. Administrative Privileges and Operational Mistakes

An account with permission to drop every collection can cause cluster-wide data loss regardless of replica count.

Enforce least privilege, change approvals for destructive actions, immutable backups, auditing, trust-domain separation, and restore drills.

### 23.5. Monitoring and Automation

Automation that treats a network partition as a "dead node" and automatically wipes/replaces every node can turn a recoverable glitch into a major outage.

Health checks should distinguish **unresponsive node**, **insufficient quorum**, **control plane failure**, and **whether readable data still exists**.

---

## 24. Designing from a Fault Model: Ride-Booking App Example

A car rental/ride-booking system might include:

- Querying nearby vehicles.
- Viewing vehicle details.
- Reserving a vehicle for a time window.
- Confirming payment/rental orders.
- Trip history.
- Vehicle utilization reports.

### 24.1. Not All Data Needs the Same Topology/Consistency

| Flow | Business Invariant | Replication/Failure Goal |
| --- | --- | --- |
| Nearby vehicles list | Display data authorized for the user | Read locality, eventual index with freshness SLO |
| Vehicle GPS location | Bounded staleness per contract | High ingest, partitioning/retention, replay |
| Vehicle reservation | No two valid overlapping reservations | Atomic reservation/transaction, clear write availability |
| Payment | A `paymentId` is applied only once | Durable commit, idempotency, audit, DR |
| Vehicle metadata | Accurate ID/tenant/permission | Read-your-writes after edit, suitable replicas |
| Invoice history | Accurate and auditable figures | Backup/PITR, snapshot/reporting watermark |
| Analytics dashboard | Delayed updates acceptable | Async projection, read replicas |

### 24.2. Fault Model for Vehicle Reservation

Example requirement:

> "Loss of one AZ in the primary region must not allow two reservation requests for the same vehicle and time window to both be confirmed as valid."

To achieve this:

1. The reservation invariant must be enforced on the write path.
2. Members required for commit/election must be placed so losing one AZ cannot produce two authorized writer groups.
3. Drivers must handle failover and ambiguous commit outcomes.
4. Reservations must carry an operation ID and check time-overlap logic correctly.
5. If quorum is unavailable, the API may return `PENDING/UNAVAILABLE`, **and must never falsely confirm**.
6. The system must test competing requests during failover.

**Replication does not replace double-booking prevention rules**, though quorum/fencing is needed to enforce those rules consistently under infrastructure failures.

### 24.3. Fault Model for Nearby Vehicle Search

A read index in a nearby region may lag by a few seconds. If used only to suggest vehicles, this can be an acceptable trade-off.

When the user clicks to reserve a vehicle, the system **re-checks state against the authoritative source**. This optimizes read locality without letting stale reads allocate scarce resources.

---

## 25. Building a Fault Domain Matrix for a Real System

Start with the actual topology diagram, not just the intended diagram.

### 25.1. Sample Table

| Component | Region | AZ | Rack/Host | Data Held | Voter? | Role | Shared Dependencies |
| --- | --- | --- | --- | --- | --- | --- | --- |
| DB-A | R1 | AZ-a | host-a | Shard X | Yes | Primary | KMS-1, DNS-1 |
| DB-B | R1 | AZ-b | host-b | Shard X | Yes | Secondary | KMS-1, DNS-1 |
| DB-C | R1 | AZ-c | host-c | Shard X | Yes | Secondary | KMS-1, DNS-1 |
| DR-D | R2 | AZ-d | host-d | Async standby | Optional | DR | DNS-1 or separate |

The entries in this table are **hypothetical examples**, not a configuration of an existing service.

### 25.2. Verification Method

1. Collect all replicas/voters for each shard.
2. Label actual failure domains.
3. List failure scenarios: host, rack, AZ, region, WAN loss.
4. For each scenario, remove the affected nodes.
5. Compute **remaining connected quorum** and where durable data resides.
6. Verify leader/election roles, read paths, and client routing.
7. Verify post-failure capacity, not just node counts.
8. Define expected RPO and RTO.
9. Design drill test cases.
10. Record measurements and update the runbook.

### 25.3. A Hard but Mandatory Question

If the entire primary region is lost and a DR region holds data:

- Up to what point has data caught up?
- Which ACKed writes have not reached DR?
- Who is authorized to declare DR as primary?
- How is the old primary fenced?
- How are duplicate writes avoided when clients retry?
- Are applications, secrets, networking, and DNS ready in DR?
- Once the old region returns, how is failback executed safely?

If these cannot be answered, do not claim the system "automatically survives region loss" merely because a DR replica exists.

---

## 26. Operational Metrics and Alerting

| Category | Metric | Question |
| --- | --- | --- |
| **Placement** | Replica count per shard/AZ/region | Does it match the failure-domain design? |
| **Membership** | Voting/eligible members | Where can quorum form? |
| **Health** | Node availability | Which members are down? |
| **Replication** | Lag by bytes/time/oplog index | Are replicas keeping up with the source? |
| **Durability** | WAL/journal sync status | Have ACKs met the durability policy? |
| **Failover** | Election duration/count | How long does leader transition take? |
| **Quorum** | Write/read concern errors | Are ACKs failing? |
| **Performance** | Read/write p95/p99 | Are SLOs impacted when a node is lost? |
| **Repair** | Rebuild/repair progress | How long until RF is restored? |
| **Capacity** | CPU, disk, network, headroom | Can remaining capacity sustain the load? |
| **Availability** | Client-side error rate | Can users still complete operations? |
| **DR** | Backup age, RPO watermark, restore time | What is lost on region outage, and how long is recovery? |

### 26.1. Do Not Alert Only on "Node Down"

With RF=3, alerting on "one node down" is necessary but insufficient. You need to know:

- Is this node in the same AZ as another node undergoing maintenance?
- Which shards just lost majority?
- Are remaining replicas caught up and eligible to become leader?
- How large is the replication backlog?
- Are write concern timeouts occurring while clients treat them as successes?
- How much did post-failover latency SLO degrade?

Metrics must tie to **operation availability and correctness**, not merely infrastructure state.

---

## 27. Controlled Resilience Testing

Never claim fault tolerance from a diagram alone. Test against the fault model in an appropriate environment.

### 27.1. Single-Process Loss Test

1. Generate read/write load with operation IDs and versions.
2. Stop one database process in a test environment.
3. Record read/write latency, error rate, and quorum behavior.
4. Restart the node.
5. Verify it replays/catches up.
6. Compare ACKed data against the final state.

Process loss differs from power loss: OS page cache may still exist. Do not infer power-loss durability from a process-stop test alone.

### 27.2. Single-Host Loss Test

Simulate host/VM failure in a disposable environment to test anti-affinity, failover, and rebuild.

Specifically verify:

- Did the failure also knock out another replica on the same host?
- Did drivers/ingress re-route properly?
- How many shards retained majority?
- Was there data loss or write rollback beyond the contract?

### 27.3. Single-AZ Loss Test

- Isolate the node group in AZ A.
- Verify B/C can still form a majority.
- Execute reads and writes at the required consistency level.
- Measure failover latency and error counts.
- Verify data after AZ A recovers.
- Verify the cluster rejects an unauthorized old primary.

Run only in authorized test environments with rollback and runbooks ready.

### 27.4. Network Partition Test

```text
Partition 1: A
Partition 2: B + C
```

With a 2/3 majority, B+C can continue accepting writes under the valid protocol. Side A must not elect a competing majority leader.

If a request was sent during network loss and the client receives a timeout, its outcome may be **unknown**. The application needs idempotency/reconciliation rather than blindly creating new operations.

### 27.5. Region Loss and Recovery Test

A complete DR drill should check:

1. Can the application switch routing to the DR region?
2. What is the actual recovery time (RTO)?
3. What is the data divergence at the recovery point (RPO)?
4. Which ACKed writes are present vs. missing?
5. Do dependent services like IAM/KMS/DNS/queues work?
6. Are live read/write checks with test data safe?
7. Does failback when the old region returns avoid split brain?

Do not run destructive tests in production without an approved environment and procedure.

---

## 28. Common Pitfalls

### 28.1. "RF=3 Means It Tolerates Three Failures"

False. Replica count does not equal the number of independent failures tolerated; placement, failure type, and quorum all matter.

### 28.2. "Three Replicas on Three VMs Means Three Failure Domains"

Not necessarily. Three VMs may sit on the same physical host, rack, AZ, or shared storage.

### 28.3. "Having One Replica in Another Region Protects Against Losing the Primary Region"

Not if the DR region has only one voter while the majority stays in the primary region, or if there is no promote/restore procedure.

### 28.4. "Losing One AZ Means Zero Downtime"

Not necessarily. Elections, DNS/routing updates, driver retries, and failover load can cause brief disruption.

### 28.5. "Two Voters Tolerate Losing One Voter"

With a 2/2 majority, losing one voter leaves you without a majority.

### 28.6. "An Arbiter Counts as a Durable Data Copy"

False. Arbiters/witnesses usually store no user data.

### 28.7. "Quorum Intersection Guarantees Linearizability"

Not automatically. Ordering/commit protocols, conflict handling, reconfiguration, and durability are also required.

### 28.8. "One Surviving Node Means Data Is Still Available"

Data may exist without enough quorum to write, or clients may be unable to reach it.

### 28.9. "Node Received the Write Means It Was fsynced"

You cannot infer durability from an ACK without knowing the durability policy.

### 28.10. "Replication Replaces Backups"

False. Accidental drops, corruption, ransomware, and logic errors replicate alongside valid data.

### 28.11. "Multi-AZ Eliminates Common-Mode Failures"

No. Control plane, DNS, IAM, KMS, software bugs, and operational mistakes still apply.

### 28.12. "Local Quorum in One Datacenter Guarantees Zero Data Loss If That Datacenter Is Lost"

Not by default. If replicas in other datacenters have not received/synced the writes, RPO can be non-zero.

### 28.13. "A DR Replica with Data Means Fast Failover"

Not guaranteed. Promotion, fencing, secrets, app routing, capacity, and validation all take time.

### 28.14. "Higher RF Only Costs Extra Storage"

It also adds network traffic, WAL, compaction, repair, lag, CPU, and standby capacity overhead.

### 28.15. "Maintenance Does Not Count as a Failure"

Maintenance reduces redundancy and can expose the cluster to quorum loss if another failure occurs.

### 28.16. "2 Living Nodes Guarantee Quorum"

Not if the two nodes cannot communicate, or if membership/voting eligibility differs from assumptions.

### 28.17. "Identical Replicas Mean Correct Business State"

No. All replicas may faithfully store negative inventory due to a buggy write path. Replication does not replace transactions/constraints.

### 28.18. "Successful Backups Guarantee Restores"

Not yet. You must verify restore execution, keys/permissions, checksums, RPO/RTO, and actual data integrity.

---

## 29. Self-Check Exercises

### Exercise 1: Three Processes on One Host

A system runs three database processes holding three copies, all on one physical machine. If that machine's motherboard fails, how many reachable copies remain?

**Hint:** All three can be lost simultaneously. This is not three independent failure domains.

### Exercise 2: Three Hosts in One Rack

Replicas live on three distinct machines sharing one top-of-rack switch and rack power. How should placement change to tolerate a single rack failure?

**Hint:** Spread replicas across independent racks and maintain quorum after losing one rack.

### Exercise 3: RF=3, Majority=2

Three replicas across three AZs. AZ A is lost, while B and C can communicate. Does majority remain?

**Hint:** Two of three voters remain, so majority can be met under the stated assumptions.

### Exercise 4: RF=3, 2–1 Across Regions

R1 holds two voters, R2 holds one voter. When R1 is completely lost, R2 has one voter left. Can majority writes continue immediately?

**Hint:** No; 1/3 does not satisfy majority=2.

### Exercise 5: Two Voters

A system has exactly two voters across two AZs, requiring both for majority. What happens if one AZ is lost?

**Hint:** Insufficient quorum; two voters cannot tolerate losing one voter under majority semantics.

### Exercise 6: Witness

A system has two data nodes and one witness. Does it have three data copies?

**Hint:** No. A witness is not a data replica if it only participates in voting.

### Exercise 7: Quorum Intersection

With N=5, R=3, W=3, prove R+W>N and state what **cannot** yet be concluded.

**Hint:** 3+3=6>5 guarantees overlap within a fixed set. It is not enough to conclude linearizability, durability, or multi-key invariants.

### Exercise 8: Losing Two AZs

Three voters across three AZs; two AZs fail simultaneously. Does majority remain?

**Hint:** Only 1/3 remains; majority is lost.

### Exercise 9: Network Partition

A is on one side, B+C on the other. Under a 2/3 majority, which side may continue committing?

**Hint:** Side B+C if protocol and other conditions hold. A must not act as a majority primary.

### Exercise 10: Stale Read Replica

Primary wrote `PAID`, while secondary still returns `PENDING`. Is the transactional data necessarily wrong?

**Hint:** No. This may be replica lag; check read preference/consistency and separate business invariants.

### Exercise 11: Replication and Accidental Deletion

An accidental collection drop replicated to all nodes. Does increasing RF help recover yesterday's state?

**Hint:** No. Independent backups, historical snapshots, or PITR are required.

### Exercise 12: RPO and RTO

An async DR replica lags by 30 seconds; restoring DNS/applications takes several minutes. Distinguish RPO and RTO.

**Hint:** RPO relates to potential data loss; RTO relates to time until service resumes. Observed numbers are not hard guarantees.

### Exercise 13: Local Quorum

A keyspace has RF=3 in datacenter dc1 and RF=3 in dc2. A write is acknowledged at `LOCAL_QUORUM` in dc1. Can you automatically conclude the write is durable in dc2?

**Hint:** No. Inspect replication progress and per-datacenter durability/consistency policies.

### Exercise 14: Cassandra Rack Awareness

Three nodes physically share one rack, but topology metadata declares three different racks. What happens if that rack fails?

**Hint:** Actual placement does not survive rack failure; inaccurate metadata does not create physical isolation.

### Exercise 15: Redis Sentinel

Three Sentinels vote on failover, yet only one Redis instance holds data. Does this count as three data replicas?

**Hint:** No. Voting/monitoring members differ from data-bearing replicas.

### Exercise 16: Capacity Rebuild

A node holding 2 TiB of data is lost. A new replica must bootstrap from surviving nodes. Which metrics should be monitored to avoid bottlenecking the application?

**Hint:** Network, disk throughput, CPU, backlog, replication lag, read/write p95/p99, remaining free space, and rebuild duration.

### Exercise 17: DR Without Fencing

The primary region loses WAN connectivity, and operators enable a writer in the DR region. The primary region was never stopped and still accepts local writes. What is the main risk?

**Hint:** Split brain and conflicting data. Fencing/authority protocols are required.

### Exercise 18: Common-Mode Software Bug

Replicas sit across three independent AZs, but a buggy upgrade crashes all three processes. Is adding more AZs enough?

**Hint:** No. Canarying, staged rollouts, rollback, and software failure-domain isolation are needed.

### Exercise 19: Defining Failure Domains for a Ride-Booking System

A system allows only one reservation per vehicle and time window. Losing the AZ containing the primary must not produce two `CONFIRMED` reservations.

**Question:** What do replication/quorum and business constraints each protect?

**Hint:** Quorum/fencing prevents two competing authoritative writers; unique/transaction/reservation protocols protect the specific invariant.

### Exercise 20: Writing a Fault Matrix

Design an RF3 or RF5 topology for a system that must survive losing one AZ with clear RPO/RTO requirements. Build a table covering host, rack, AZ, WAN, and region failures.

**Hint:** For each failure, count connected quorum, durable data locations, client routing paths, capacity, and restore capability. Do not write only "OK/FAIL" without stating assumptions.

---

## 30. Workflow for Designing a Replication Topology from Requirements

A process usable for both self-managed NoSQL and managed services:

1. **Define business goals.** What are the availability, RPO, RTO, and freshness requirements per operation?
2. **List failure types to tolerate.** Process, host, rack, AZ, region, WAN, corruption, human error.
3. **Draw the dependency graph.** Nodes, volumes, network, KMS, DNS, IAM, monitoring, control plane.
4. **Classify failure domains.** Identify resources that can fail together due to shared fate.
5. **Determine replication semantics.** Leader/follower, quorum, multi-leader, async vs. sync.
6. **Choose replica and voter counts.** Calculate quorum per the specific protocol rather than applying one formula to every system.
7. **Place replicas across failure domains.** Anti-affinity per shard/partition across appropriate racks/AZs/regions.
8. **Test chosen failure scenarios.** Remove nodes in each fault domain and check whether quorum stays connected.
9. **Verify where data is truly durable.** WAL/journal sync, majority commit, and failover logs.
10. **Verify business invariants.** Replication does not replace atomic conditions, unique constraints, transactions, or idempotency.
11. **Design backup and DR separately.** PITR, immutable backups, retention, restore drills, fencing, and failback.
12. **Plan capacity under failure.** Surviving cluster members must have enough resources to serve and rebuild.
13. **Write runbooks.** Distinguish dead node, network partition, AZ loss, and region loss.
14. **Run coordinated tests.** Measure failover, stale reads, data loss, RPO/RTO, and client-visible outcomes.
15. **Monitor per shard and per operation.** Look beyond simple node up/down status.
16. **Re-verify after every reconfiguration.** Adding nodes, migrating shards, or changing regions can alter failure domains.

### Quick Decision Summary Table

| Requirement | What Must Be Checked |
| --- | --- |
| Tolerate one host loss | Replicas truly on separate physical hosts with sufficient quorum |
| Tolerate one rack loss | Cross-rack placement, switch/power independence |
| Tolerate one AZ loss | Replicas/voters spread across AZs, majority connected, app routing, and capacity |
| Tolerate one region loss | Quorum/DR in another region, RPO/RTO, WAN, fencing, and failback |
| Zero loss of ACKed writes | Write concern, journal/log sync, commit protocol, fault model |
| Reads close to users | Read locality, staleness/session guarantees |
| No duplicate business writes | Unique/conditional/transaction/idempotency rules, **not replication alone** |
| Protection against accidental drop/corruption | Backup/PITR, immutable storage, restore testing |
| Zero-disruption rolling upgrade | Quorum headroom, lag, one-at-a-time maintenance |
| Self-healing cluster after node loss | Bootstrap, catch-up, placement validation, and sufficient capacity |

**Conclusion:** Maintaining multiple replicas in NoSQL is how you build **fault tolerance and recoverability**, yet replication's effectiveness depends heavily on **what you need to protect** and **the actual failure domain of each replica**. Three replicas in one failure domain can vanish together; three replicas across three AZs can preserve majority after one AZ fails but cannot survive losing an entire region; a DR replica can recover data yet still requires time, fencing, and failback. A reliable design must combine **replica placement, quorum semantics, durability, RPO/RTO, client reachability, capacity, and independent backups**. Only by analyzing and testing each failure domain can you substantiate that a NoSQL system truly tolerates the failures it promises to withstand.
