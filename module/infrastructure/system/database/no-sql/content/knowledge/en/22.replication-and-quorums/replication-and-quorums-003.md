# Replication Factor and Replica Placement Across Nodes, Racks, and Datacenters

In a distributed NoSQL database, storing a record on **a single machine** makes both data durability and service availability depend on that machine. When the machine fails, a drive breaks, or network connectivity drops, the application may no longer be able to read or write. A common approach is **replication**: maintaining multiple copies of data across different machines.

However, **three copies do not automatically mean surviving every failure**. If three nodes sit in the same rack and share one switch, losing rack power or networking can impact all three simultaneously. If they sit across three racks in the same datacenter, a datacenter-wide outage can still take all of them offline.

Therefore, replication design must answer **two tightly coupled questions**:

1. **What is the replication factor (RF)?** How many target copies does each piece of data have within a defined scope?
2. **Where are the replicas placed?** Across which nodes, racks, availability zones, datacenters, or regions are the copies distributed?

A third question connects this topic to **quorums**: **how many replicas must acknowledge or participate in a read/write before returning a result?**

This lesson covers how to calculate RF and quorums, why failure-domain-aware placement is needed, Apache Cassandra configuration examples, comparisons with MongoDB and managed NoSQL, changing RF, replica recovery, capacity planning, and fault-tolerance design exercises.

> **Scope note:** the terms `RF`, `rack`, `datacenter`, and replica placement algorithms have specific meanings in each DBMS. Cassandra allows configuring per-datacenter RF in `NetworkTopologyStrategy`; many fully managed services do not let users select nodes/racks directly or declare RF through the same API. Always identify the product and scope before drawing conclusions.

## 1. What Is a Replica?

Suppose we have a document:

~~~json
{
  "orderId": "O-801",
  "customerId": "C-42",
  "status": "PAID",
  "totalMinor": 275000
}
~~~

If stored only on Node A:

~~~text
Client → Node A → order:O-801
              │
              X  Node A fails
       No online copies remaining
~~~

If replicated across three nodes:

~~~text
                        Client
                          │
                      Coordinator
                          │
            ┌─────────────┼─────────────┐
            ▼             ▼             ▼
          Node A        Node B        Node C
          copy 1        copy 2        copy 3
          O-801         O-801         O-801
~~~

A node failure **does not necessarily** interrupt service, **provided** the remaining nodes hold the required data, can communicate, and the consistency/commit protocol permits operations to continue.

### Replicas Are Not Necessarily Identical Immediately

~~~text
Node A: status=SHIPPED, version=12
Node B: status=PAID,    version=11
Node C: status=SHIPPED, version=12
~~~

With asynchronous replication, B may be lagging. The system must decide:

- Which version is considered valid.
- Under what conditions reads may return stale copies.
- At what point a write is ACKed.
- How lagging replicas catch up.
- How concurrent/conflicting writes are resolved.

**Replication increases copy count; it does not by itself create a complete consistency, durability, and conflict-resolution model.**

## 2. What Number Is the Replication Factor (RF)?

**Replication factor** is typically the target number of replicas for a piece of data **within the scope of the replication strategy**.

~~~text
RF=1: each partition has one copy.
RF=2: each partition has two copies.
RF=3: each partition has three copies.
~~~

With Apache Cassandra and `NetworkTopologyStrategy`:

~~~text
dc_hcm: RF=3
dc_hn:  RF=3

Target:
  3 copies per partition in dc_hcm
  3 copies per partition in dc_hn
  Expected total: 6 copies per partition across both DCs
~~~

Do not say "the cluster RF is 3" if the configuration specifies 3 **per DC**.

### Configured RF Differs from Usable Copies

When configured with RF=3:

~~~text
Assigned replicas: A, B, C
Current health:     A=UP, B=UP, C=DOWN
~~~

RF is still 3 in metadata; **only two copies are reachable**. Even when C comes back and health checks report UP, C may still be lagging.

Distinguish between:

| Term | Meaning |
| --- | --- |
| **Configured RF** | Target replica count per strategy |
| **Assigned replica set** | Nodes chosen by topology for a partition/token range |
| **Reachable replicas** | Nodes currently reachable over the network |
| **Healthy replicas** | Nodes meeting operational health criteria |
| **Up-to-date replicas** | Copies at the appropriate state/version |

A dashboard showing only UP node counts does not guarantee every replica is fully synchronized.

## 3. Node, Rack, Availability Zone, Datacenter, and Region

When saying "put copies on different machines," ask **are those machines truly independent in infrastructure?**

| Failure Domain | Explanation | Example Correlated Failures |
| --- | --- | --- |
| **Process** | A single DBMS process | Process crash, out-of-memory |
| **Disk/volume** | Storage device/volume | Disk failure, lost volume |
| **Node/host/VM** | Machine/instance running the DBMS | Kernel panic, reboot, host failure |
| **Rack** | Group of machines sharing power/network gear | Rack power loss, ToR switch failure |
| **Availability zone (AZ)** | Cloud provider failure domain | AZ-level infrastructure outage |
| **Datacenter (DC)** | Facility or topology domain named by the DBMS | DC-wide network/power outage |
| **Region** | Geographic/administrative infrastructure region | Regional outage, inter-region link loss |

### Rack Does Not Always Equal AZ

A physical rack is a server cabinet. A cloud AZ may span many racks and other infrastructure components. However, in some DBMSs, operators **assign logical rack labels per AZ** so the replication strategy spreads replicas across AZs:

~~~text
Cloud region X:
  AZ-1 → rack-label "az1"
  AZ-2 → rack-label "az2"
  AZ-3 → rack-label "az3"
~~~

That is a **topology mapping convention**, not a claim that an AZ contains only one physical rack.

### DC in a DBMS Is a Configuration Unit

In Cassandra, a name like `dc_hcm` can be a **logical datacenter** assigned by the snitch. That name must map accurately to physical infrastructure:

~~~text
Cassandra DC: dc_hcm
  Rack/zone A → Nodes a1, a2
  Rack/zone B → Nodes b1, b2
  Rack/zone C → Nodes c1, c2
~~~

Never assume a DC name in the DBMS always corresponds to exactly one building or matches one cloud region. **Semantics and boundaries must be documented in the topology spec.**

## 4. Failure Domains and Correlated Failures

Consider two ways to place three replicas:

~~~text
Option A — same rack
  Rack R1:
    Node A → copy 1
    Node B → copy 2
    Node C → copy 3

Option B — three racks
  Rack R1: Node A → copy 1
  Rack R2: Node B → copy 2
  Rack R3: Node C → copy 3
~~~

If one node fails, both A and B retain two replicas. But if **Rack R1 loses power**:

- Option A can lose access to all three copies.
- Option B still retains copies in R2 and R3.

This is the difference between **independent failures** and **correlated failures**.

### What Is Anti-Affinity?

**Anti-affinity** is a policy that tries or enforces placing replicas of the **same data** in different failure domains.

~~~text
Partition P
   ├── Replica 1 → rack-a
   ├── Replica 2 → rack-b
   └── Replica 3 → rack-c
~~~

Goals:

1. Avoid losing multiple replicas from a single rack/zone failure.
2. Increase the chance of preserving quorum.
3. Reduce the blast radius of single-failure-domain maintenance.
4. Distribute some I/O and recovery traffic across locations.

If a DC has only **two racks** while RF=3, you cannot place three replicas **each in its own rack**. The system may have to co-locate in a rack or follow algorithm limits; **never treat RF=3 as proof of surviving any rack failure**.

## 5. What Inputs Does Replica Placement Use?

A distributed storage engine may determine replicas via:

~~~text
Partition key
    │
    ▼
Hash/token or range mapping
    │
    ▼
Node list and token ownership
    │
    ▼
Replication strategy + RF + topology labels
    │
    ▼
Replica set for partition/token range
~~~

Example:

~~~text
Partition = (tenant:T17, customer:C42)
Token = hash(partition key)

Placement per topology:
  Node A1 / dc_hcm / rack-a
  Node B2 / dc_hcm / rack-b
  Node C1 / dc_hcm / rack-c
~~~

This is an **illustrative outcome**, not a fixed mapping for every partition. Other partitions may map to different nodes depending on token ranges and the algorithm.

### Distinguishing Roles

- **Replica:** where a copy is stored.
- **Leader/primary:** node coordinating/accepting authoritative writes in certain protocols.
- **Coordinator:** node receiving the request and coordinating replicas.
- **Token owner:** node assigned one or more token ranges.

Do not use these terms interchangeably when comparing Cassandra, MongoDB, or managed services.

## 6. RF and Node-Loss Tolerance

Suppose RF=3, with three replicas on three nodes:

~~~text
Initial: A=UP, B=UP, C=UP
After failure: A=DOWN, B=UP, C=UP
~~~

In terms of **remaining copies**, the system has two. Whether requests succeed still depends on:

- Read/write consistency level.
- Quorum/commit protocol.
- Network connectivity.
- Data state on surviving replicas.
- Leader/epoch/transaction status.

Never equate **RF** with **required ACKs**.

### Majority Quorum

In a group of `N` replicas, the minimum count for a **strict majority** is:

\[
Q(N)=\left\lfloor\frac{N}{2}\right\rfloor+1
\]

| Replicas N | Majority Q(N) | Max Failed Replicas Keeping Majority (assuming survivors are connected & eligible) |
| ---: | ---: | ---: |
| 1 | 1 | 0 |
| 2 | 2 | 0 |
| 3 | 2 | 1 |
| 4 | 3 | 1 |
| 5 | 3 | 2 |
| 6 | 4 | 2 |
| 7 | 4 | 3 |

This is a **counting-math table**, not accounting for correlated rack/DC failures. You cannot deduce from this table alone that a DBMS will definitely succeed, because the protocol may impose extra conditions.

### Why Even RF Does Not Automatically Increase Majority Fault Tolerance

~~~text
RF=3 → majority=2 → tolerates losing 1 replica by count
RF=4 → majority=3 → tolerates losing 1 replica by count
RF=5 → majority=3 → tolerates losing 2 replicas by count
~~~

Increasing RF from 3 to 4 under strict majority **does not increase the number of tolerable replica losses**. Yet do not assume even RF is always useless: replica roles, topology, read goals, multi-DC setups, and consistency options may have valid reasons for it.

## 7. R, W, N: Read/Write Quorum Relative to RF

One analytical model in replicated systems uses:

- `N`: number of replicas in the considered set.
- `R`: number of replicas required for a read.
- `W`: number of replicas required to acknowledge a write.

The common condition:

\[
R+W>N
\]

states that **a fixed R-node read set and W-node write set** within the same N-node group must overlap in at least one member.

Example:

~~~text
N=3, W=2, R=2

Write x=1 acknowledged by A and B:
  A: x=1
  B: x=1
  C: x=0

Read from B and C:
  B returns 1
  C returns 0
~~~

If the protocol has proper version rules, the read can use B's response to observe the newer value.

**Crucial point:** `R+W>N` **does not by itself prove linearizability**. You must account for concurrent writes, version ordering, partial writes, sloppy quorums, membership changes, commit semantics, and conflict resolution. Intersecting quorum sets are only one component of a protocol.

## 8. RF Differs from Quorum and Durability

~~~text
Configured RF = 3

Write ACK policy = ONE, QUORUM, or ALL depending on system
Read policy      = ONE, QUORUM, STRONG... depending on system
~~~

RF specifies **how many places should hold data**. Consistency/write concern specifies **when a result may be returned**.

If a write requires only one replica ACK, it may achieve lower latency, while its fault tolerance before data reaches other replicas differs from a write requiring majority/ALL.

### Durability Is Another Axis

Even when a replica reports receiving a write, ask:

- Was it written to the WAL/commit log at the durable threshold?
- Is a device flush/sync required?
- How durably have the ACKing replicas persisted it?
- If a node fails physically before replication, which copies remain?

**Replication factor does not automatically dictate WAL policies, ACKs, or data recoverability.**

## 9. Cassandra: RF Is Configured per Keyspace

Apache Cassandra lets you configure the replication strategy at the **keyspace** level rather than making the application write records multiple times.

Example:

~~~sql
CREATE KEYSPACE ecommerce
WITH replication = {
    'class': 'NetworkTopologyStrategy',
    'dc_hcm': 3,
    'dc_hn': 3
}
AND durable_writes = true;
~~~

Meaning:

~~~text
Keyspace ecommerce

In dc_hcm:
  target RF=3 per partition

In dc_hn:
  target RF=3 per partition
~~~

**Datacenter names must match the topology declared by nodes in the cluster.** If DC names differ, do not assume an example snippet can be applied verbatim.

### A Table Using That Keyspace

~~~sql
CREATE TABLE ecommerce.orders_by_customer (
    tenant_id text,
    customer_id text,
    created_at timestamp,
    order_id text,
    status text,
    total_minor bigint,
    PRIMARY KEY (
        (tenant_id, customer_id),
        created_at,
        order_id
    )
) WITH CLUSTERING ORDER BY (
    created_at DESC,
    order_id ASC
);
~~~

The partition key is `(tenant_id, customer_id)`. Token mapping and the replication strategy determine which replicas store each customer's partition.

The application simply issues logical mutations to the table; Cassandra distributes mutations to replica nodes per protocol.

## 10. NetworkTopologyStrategy and Rack-Aware Placement

An illustrative DC:

~~~text
dc_hcm
  rack-a: node-a1, node-a2
  rack-b: node-b1, node-b2
  rack-c: node-c1, node-c2

Replication factor: 3
~~~

`NetworkTopologyStrategy` uses topology/tokens to choose replicas and **attempts to spread them across distinct racks when possible**, per version-specific algorithm details.

One partition might be placed on:

~~~text
Partition P
  node-a1 / rack-a
  node-b2 / rack-b
  node-c1 / rack-c
~~~

Another partition may land on different nodes. Do not hardcode "all data lives on a1, b2, c1" without inspecting the token map.

### What If Fewer Racks Exist Than RF?

~~~text
RF=3
Available distinct racks=2
~~~

You cannot have three distinct racks for three replicas in the same DC. The placement engine falls back to what is physically available, weakening rack fault tolerance relative to the goal.

**Design should start from the count of independent failure domains**, not just node counts.

## 11. Snitch: Accurate Topology Enables Accurate Placement

In Cassandra, the **snitch** reports or determines which datacenter and rack each node belongs to. Replication and routing rely on this information.

Sensible example:

~~~text
node-a1 → dc_hcm / rack-a
node-b1 → dc_hcm / rack-b
node-c1 → dc_hcm / rack-c
~~~

Risky example:

~~~text
node-a1 → dc_hcm / rack-default
node-b1 → dc_hcm / rack-default
node-c1 → dc_hcm / rack-default
~~~

If they physically reside in three different AZs yet share one rack label, the placement policy **cannot see the isolation operators intended**.

Conversely, if all three hosts share one switch/power source yet are labeled as three racks, metadata creates an **illusion of failure-domain independence**.

### Topology Information Checklist

1. Every node has DC/rack labels matching physical infrastructure.
2. DC names match those used in keyspace replication maps.
3. Labels reflect sufficient independence to meet fault-tolerance goals.
4. Enough nodes and racks exist for the algorithm to pick replicas.
5. Changing DC/rack labels follows the DBMS migration procedure, never ad-hoc text edits in production.
6. Actual replica maps are observed directly, not guessed from schemas.

## 12. Token Ring and Virtual Nodes (vnodes)

In Cassandra, the partition key is hashed into a **token**. Nodes own token ranges; the replication strategy uses token ownership and topology to select replicas.

~~~text
Partition key
     │
     ▼
Partitioner → token
     │
     ▼
Token range / owners
     │
     ▼
Replica placement
~~~

**Virtual nodes (vnodes)** allow a node to own multiple token ranges, aiding distribution and rebalancing. However:

- Vnodes do not turn RF=3 into data stored on every node.
- Vnodes do not guarantee all partitions have equal size.
- Hot keys/hot partitions can still cause skew.
- Replacing a node may require streaming many token ranges.

Measure data bytes/node, token ownership, hot partitions, compaction/repair backlogs, and network load when evaluating placement.

## 13. LOCAL_QUORUM in Multi-DC Cassandra

Consider:

~~~text
dc_hcm: RF=3
dc_hn:  RF=3
~~~

### LOCAL_QUORUM

With three replicas in the **local DC**, the arithmetic majority threshold is:

\[
Q_{local}(3)=2
\]

Thus `LOCAL_QUORUM` in a DC with RF=3 requires confirmation from **two replicas in the local DC**, rather than waiting by default for 4/6 replicas across both DCs.

### QUORUM

Considering all `N=6` replicas for a key in the configuration above, the overall majority is:

\[
Q(6)=4
\]

Exact `QUORUM` semantics and replica selection belong to Cassandra's protocol. Do not replace it mentally with a naive loop like "wait for four ACKs from any nodes" and call that an accurate implementation.

### EACH_QUORUM

For operations where Cassandra supports `EACH_QUORUM`, the requirement is evaluated **per DC**. With RF=3 in each DC, majority is two replicas in each DC. This write mode can depend on both WAN links and the availability of every DC.

**Consistency-level support per feature and operation must be checked against your Cassandra version and driver.** Never infer from a level's name that reads and writes support it identically.

| Configuration | Arithmetic Scope | Majority |
| --- | --- | ---: |
| RF=3, single DC | 3 local replicas | 2 |
| RF=5, single DC | 5 local replicas | 3 |
| RF=3+3, across both DCs | 6 total replicas | 4 |
| RF=3+3, per DC | 3 replicas per DC | 2 per DC |

## 14. Placement Determines Whether LOCAL_QUORUM Survives Rack Loss

**Placement 1 — one replica per rack:**

~~~text
DC HCM, RF=3

Rack A: Replica A
Rack B: Replica B
Rack C: Replica C

Rack A lost → B,C remain → 2 replicas
~~~

If B and C are reachable and the protocol permits, they still meet the 2/3 local majority threshold.

**Placement 2 — two replicas sharing one rack:**

~~~text
DC HCM, RF=3

Rack A: Replica A, Replica B
Rack B: Replica C
Rack C: no replica of P

Rack A lost → C remains → 1 replica
~~~

Local majority is lost.

**RF=3 cannot protect against rack failure if placement puts two replicas in the same failure domain.**

## 15. Calculating RF from Failure Scenarios

Instead of picking RF=3 merely because it is popular, do this:

1. Identify failures to tolerate: single host, rack, AZ, DC, or region.
2. Identify operations that must stay available: catalog reads, strong reads, inventory writes, transactions.
3. Identify the protocol's quorum/commit rules.
4. Place replicas across enough independent failure domains.
5. Verify how many replicas can coordinate after each failure.
6. Calculate storage, traffic, latency, and repair/rebuild time.

### Example: Tolerating One Rack Failure

~~~text
Goal: losing one rack still serves majority strong operations.
Placement: RF=3 across three independent racks.
Quorum: 2/3.

One rack lost → two replicas remain.
~~~

The system **can** continue if other conditions (network, leader, data state, protocol) hold.

### Example: Tolerating Two Rack Failures

With RF=3 across three racks, losing two racks leaves one replica — short of majority. A rough design like RF=5 across **five independent failure domains** with majority=3 can tolerate up to two replica/domain losses arithmetically. Still, verify the placement algorithm and actual failure domain isolation.

Simply raising RF to 5 across **three racks** does not create five failure domains.

## 16. Probability Formulas Hold Only Under Independence

If each replica has an independent failure probability `p` over a period, the probability that **all N replicas fail** is:

\[
P(\text{all replicas fail})=p^N
\]

For example, `p=0.01` and `N=3`:

\[
0.01^3=0.000001
\]

This is an illustrative calculation, **not a real-world SLA**. If all three replicas share a rack, one power/switch outage can take all three offline together, breaking the independence assumption.

### Probability of Losing Majority in RF=3

With majority=2, quorum is lost when at least two replicas fail. Under independent failures:

\[
P(\text{no majority})
=3p^2(1-p)+p^3
\]

If `p=0.01`:

\[
P(\text{no majority})=0.000298
\]

Roughly **0.0298% in this simple mathematical model**.

Do not use this formula to forecast production uptime without factoring in network partitions, correlated failures, repair time, maintenance windows, operator errors, and failover mechanics.

## 17. Two-DC RF and Total DC Loss

Suppose:

~~~text
dc_hcm: RF=3
dc_hn:  RF=3
~~~

Total loss of DC HCM:

~~~text
dc_hcm: X X X
dc_hn:  UP UP UP
~~~

By replica design, each partition has replicas in DC HN. Yet **whether the service can continue** still depends on:

1. Can clients/routers fail over to DC HN?
2. Up to what point has data synced to HN?
3. Were prior writes ACKed via local quorum or cross-DC quorum?
4. Do post-failover reads/writes change consistency levels?
5. Can leaders/quorums/state machines commit safely in HN?
6. Do dependencies like DNS, auth, secrets, payments, search, and backups still work?

### RPO and RTO

- **RPO (Recovery Point Objective):** acceptable data loss upon recovery.
- **RTO (Recovery Time Objective):** target time to restore service.

RF across two DCs supports a redundancy strategy, but **does not automatically guarantee RPO=0 or RTO=0**. If cross-region replication is asynchronous, some writes ACKed at the source may not have reached the standby region when the source fails.

## 18. Local Writes, Cross-DC Writes, and WAN Latency

Writes requiring only local conditions:

~~~text
HCM Client
   │
   ▼
DC HCM quorum → ACK
   │
   └── Replicate to DC HN per protocol
~~~

avoid waiting for inter-region round trips before responding. In exchange, reads in DC HN can temporarily be stale under the model.

Writes requiring both DCs:

~~~text
HCM Client
   │
   ├── Local replicas HCM
   └── Remote replicas HN over WAN
            │
     Wait for commit condition
            ▼
           ACK
~~~

introduce WAN latency and DC HN availability into the write path.

**No single choice fits every feature.**

- Dashboards may tolerate delayed data.
- Shopping carts may tolerate convergence/merging.
- Granting unique ownership may require a strict decision point.
- Payments require idempotency and protocols protecting balances/state.

The choice depends on **business contracts**, not merely optimizing average latency.

## 19. Data Residency and Compliance

Placing copies in another DC/region may face constraints:

- Customer/tenant policies.
- Personal data localization regulations.
- Data-sharing contracts.
- Encryption and key management requirements.
- Access permissions for operations staff in other regions.

Beyond primary table replicas, check:

~~~text
Backups/snapshots
Search indexes
CDC / event streams
Logs containing payloads
Temporary exports
DR staging
Analytics warehouses
~~~

Do not inspect only CQL RF and assert that data never leaves a region.

## 20. Capacity Planning: How Much Storage Does Replication Cost?

A simple estimate:

\[
\text{Replicated data size}
\approx \text{Logical live data size}\times RF
\]

For a **2 TiB** logical dataset with RF=3 in one DC:

\[
2\ \text{TiB}\times 3=6\ \text{TiB}
\]

If the DC has 6 nodes, arithmetically on average:

\[
6\ \text{TiB}/6=1\ \text{TiB/node}
\]

Yet this is **not the actual maximum disk requirement** because of:

- Indexes and metadata.
- WAL/commit logs.
- Tombstones, versions, temporary compaction space.
- Snapshots/backups.
- Compression and block overhead.
- Disk/data skew and hot partitions.
- Headroom during rebuilds or node replacements.

A cluster sized to hold just the replicated data may lack room for **compaction/streaming needed to recover from failures**. Provisioning capacity and bandwidth headroom is part of fault tolerance.

## 21. Increasing RF Does Not Mean Latency Scales Linearly

A logical write can be sent in parallel:

~~~text
                   Coordinator
                  /     |     \
               Node A Node B Node C
~~~

Increasing RF raises the **total data volume/traffic/I/O** the cluster processes. Request latency, however, depends on:

- How many replicas must ACK.
- Whether WAN waits are involved.
- Disk/WAL latency.
- Network RTT.
- Compaction/backpressure.
- Contention on keys.

Hence there is no law saying "RF=3 makes every write exactly three times slower than RF=1." Measure sustained throughput and p95/p99 latency under realistic workloads alongside disk usage.

## 22. Repair, Hints, and Lagging Replicas

Suppose:

~~~text
T0: A/B/C all at version=10
T1: C goes offline
T2: A/B accept writes up to version=14
T3: C comes online, still at version=10
~~~

Node C does not automatically jump to version 14 just because its health check turns UP. Depending on the DBMS, mechanisms may include:

- Streaming/log catch-up.
- Hinted handoff.
- Read repair in supported scenarios.
- Anti-entropy repair.
- Node rebuild/replacement.

### Hinted Handoff Does Not Replace Repair

In Cassandra, hinted handoff stores mutation details for a temporarily offline replica within configured bounds and replays them later. Yet hints have time, storage, and conditional limits and do not fully replace anti-entropy repair.

If a replica stays offline for an extended period, **proper synchronization repair is still required**, especially for deletes/tombstones.

### Tombstones and Deleted Data

A replica that missed a tombstone may still hold the old value. If tombstones elsewhere are garbage-collected before affected copies are safely repaired, deleted data risks resurfacing under certain recovery histories.

Therefore, repair policies and tombstone lifecycles are integral to replication correctness. Never arbitrarily shorten grace periods/tombstone retention just to save disk space.

## 23. Bootstrap and Decommission Change the Replica Map

Before adding a node:

~~~text
Partition P → A, B, C
~~~

After scaling out the cluster, token ownership/placement may shift:

~~~text
Partition P → A, C, D
~~~

Node D must **receive P's data** before it counts as a complete replica for fault tolerance.

A conceptual topology-change workflow:

1. Verify cluster health, RF, topology labels, and repair status.
2. Check capacity headroom for streaming and temporary compaction.
3. Run bootstrap/decommission using supported tools and version procedures.
4. Monitor network, disk, streaming, timeouts, and latency.
5. Verify token/replica maps and synced data.
6. Run appropriate verification/repair steps.
7. Update monitoring, DR docs, and backups.

This is **not a production command checklist**; each DBMS has specific operations and constraints.

## 24. Changing RF in Cassandra: Metadata Differs from Data

Example raising RF from 2 to 3:

~~~sql
ALTER KEYSPACE ecommerce
WITH replication = {
    'class': 'NetworkTopologyStrategy',
    'dc_hcm': 3,
    'dc_hn': 3
};
~~~

After the statement:

~~~text
Target replicas change in schema/metadata.

However:
  New replica nodes do not automatically hold historical data yet.
~~~

You need **repair/streaming and verification** per Cassandra version so new replicas actually contain the required data. When lowering RF, also inspect ownership rules, cleanup, and redundancy reduction risks.

Distinguish:

1. RF changed in schema.
2. Placement map recalculated under new topology.
3. New replicas **hold complete, safe data**.

Do not report "resilience increased" merely because step 1 succeeded.

## 25. Losing a Rack or Switch Can Make Multiple Replicas Unreachable

Topology:

~~~text
            Switch S1
             /  |  \
            A   B   C

RF=3, replicas on A/B/C
~~~

When Switch S1 fails:

~~~text
A/B/C may still be running, yet lose connectivity to the coordinator.
~~~

This is an example of a **network failure domain**. Not every dangerous failure is a node crash. Spreading replicas across three machines sharing one switch/rack/power source fails to protect the service from that network outage.

Even when spread across racks, inspect upstream switches, gateways, DNS, authentication, and shared dependencies that could become a **single point of failure** for the entire service.

## 26. Locality: The Nearest Replica Is Not Necessarily the Freshest

A read in DC HCM may have lower RTT than a cross-DC read. Yet if the newest write was ACKed in another region before reaching HCM, the **local replica** can be stale:

~~~text
DC HCM: x version=11
DC HN:  x version=12
~~~

Therefore:

- **Locality** optimizes network path/proximity.
- **Consistency** governs which data may be read.
- **Session guarantees** such as read-your-writes require explicit semantics.

When designing driver routing:

1. What is the client/coordinator's local DC?
2. Which consistency level does the query use?
3. Is there a session token/version watermark?
4. How does failover to another DC work when local fails?
5. After failover, which requests are permitted to read stale data?

Never let a library silently re-route to another replica and cause users to see time go backward.

## 27. MongoDB: Replica Sets and Placement of Data-Bearing Members

MongoDB uses a **replica set** with primary/secondaries and election/commit rules. A three-availability-zone topology:

~~~text
AZ-1: Primary P    (data-bearing)
AZ-2: Secondary S1 (data-bearing)
AZ-3: Secondary S2 (data-bearing)
~~~

Placement across independent failure domains helps preserve data copies and primary election/failover conditions under MongoDB rules.

### Voting Members Are Not Always Data Replicas

An **arbiter** can vote in a replica set yet **stores no user data copies**.

~~~text
AZ-1: Primary       → has data
AZ-2: Secondary     → has data
AZ-3: Arbiter       → no user data
~~~

Thus **three members do not necessarily equal three data copies**.

If AZ-1 and AZ-2 fail together, an arbiter cannot recover documents. Distinguish between:

- Count of **data-bearing replicas**.
- Count of **voting members**.
- Election majority.
- Write concern and durability.
- Read concern/read preference.

You cannot port Cassandra RF math directly to MongoDB merely by counting members.

## 28. DynamoDB: Managed Placement Differs from Self-Configured RF

In a fully managed NoSQL service like DynamoDB, the provider manages replication and placement within service boundaries. Users do not manually assign:

~~~text
RF=3
Replica 1→rack-a
Replica 2→rack-b
Replica 3→rack-c
~~~

through Cassandra-style configuration.

Instead, review the service's **official guarantees and APIs**:

- Failure-domain scope managed by the provider.
- Consistency options for base tables/indexes.
- Replication across AWS Regions/global tables per chosen mode.
- Application failover and routing.
- Backup/PITR and data residency.

In DynamoDB, GSIs and other replication streams have distinct update semantics; never assume "once the base table commits, every GSI everywhere offers immediate strong reads."

**General lesson:** managed services can provide strong replication, yet customer **control over RF and node placement** differs from self-managed systems.

## 29. RF Does Not Replace Backups

A common mistake:

> "We already have three copies, so we don't need backups."

Yet:

~~~text
Admin accidentally deletes records.
        │
        ▼
Delete replicates to all replicas.
        │
        ▼
All copies reflect the deleted state.
~~~

Replication protects **online replica availability**, not historical versions against every bad operation.

| Mechanism | Role |
| --- | --- |
| **Replication** | Serving and tolerating node/failure-domain loss |
| **Repair/anti-entropy** | Bringing replicas into consistent alignment |
| **Backup/snapshot** | Recovering from independent copies after accidental drops/corruption |
| **Restore drill** | Proving backups actually work |
| **Audit/event log** | Tracing changes and supporting reconciliation |

Replication can also propagate an erroneous command to every replica very quickly. **Independent backups and restore testing remain separate requirements.**

## 30. Active-Active Across Two DCs Requires Conflict Resolution

Suppose users in both DCs can update the same document:

~~~text
DC-HCM                        DC-HN
address = "Da Nang"          address = "Da Nang"
     │                            │
write "Ha Noi"               write "Hue"
     │                            │
     └──── WAN partition ─────────┘
~~~

Once connectivity returns, the system must decide:

- Which value wins?
- Should both versions be kept?
- Use last-write-wins with trustworthy metadata?
- Merge per field, per operation, or ask the user to resolve?
- Is there an audit log showing overwritten edits?

**RF=3 per DC does not by itself define conflict resolution.**

For shopping carts, add-item operations may merge cleanly. For quotas or balances, automatic last-write-wins can lose business effects. Where single ownership is required, use coordination/conditional writes or proper allocation schemes.

## 31. Failure Matrix for RF=3 Across Three Racks

Assume one DC has RF=3, one replica per rack per partition, and an operation type requiring majority=2.

| Incident | Remaining Replicas | Arithmetic Majority? | Notes |
| --- | --- | --- | --- |
| One node fails | 2/3 | Yes | If the other two replicas are reachable and protocol allows |
| One rack fails | 2/3 | Yes | Because each rack holds only one replica |
| Two racks fail | 1/3 | No | Strong operations may be unavailable |
| Entire DC fails | 0/3 | No in that DC | Requires standby/DR DC |
| 2–1 network split | Group of 2 has two | Yes on quorum side | Side with 1 cannot commit under strict majority |
| One replica UP but stale | 3 nodes up | Depends on protocol | UP does not imply latest version |
| RF just raised, not streamed | Target 3, actually incomplete | Do not assume | Must verify data |

This is a **majority-model matrix**, not a guaranteed outcome for every Cassandra CL or MongoDB deployment.

## 32. Java: Simulating Rack-Aware Anti-Affinity

The following Java snippet is an **educational model** that picks at most one node per rack in a DC and checks surviving replica counts after a rack outage. It is **not Cassandra's placement/token-ring algorithm** and does not implement real quorums or replication.

Create file `ReplicaPlacementDemo.java`:

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.HashSet;
import java.util.List;
import java.util.Set;

public final class ReplicaPlacementDemo {
    static final class Node {
        final String name;
        final String dc;
        final String rack;
        boolean up = true;

        Node(String name, String dc, String rack) {
            this.name = name;
            this.dc = dc;
            this.rack = rack;
        }
    }

    static List<Node> selectDistinctRacks(
            List<Node> nodes, String dc, int rf) {
        if (rf < 1) {
            throw new IllegalArgumentException("RF must be positive");
        }

        List<Node> selected = new ArrayList<>();
        Set<String> racks = new HashSet<>();

        for (Node node : nodes) {
            if (!dc.equals(node.dc)) {
                continue;
            }
            if (racks.add(node.rack)) {
                selected.add(node);
            }
            if (selected.size() == rf) {
                return selected;
            }
        }

        throw new IllegalStateException(
                "Not enough distinct racks for RF=" + rf);
    }

    static int majority(int rf) {
        return rf / 2 + 1;
    }

    static int reachableCount(List<Node> replicas) {
        int total = 0;
        for (Node node : replicas) {
            if (node.up) {
                total++;
            }
        }
        return total;
    }

    public static void main(String[] args) {
        List<Node> nodes = Arrays.asList(
                new Node("a1", "dc_hcm", "rack-a"),
                new Node("a2", "dc_hcm", "rack-a"),
                new Node("b1", "dc_hcm", "rack-b"),
                new Node("c1", "dc_hcm", "rack-c"),
                new Node("d1", "dc_hn", "rack-a")
        );

        int rf = 3;
        List<Node> replicas =
                selectDistinctRacks(nodes, "dc_hcm", rf);

        for (Node node : replicas) {
            System.out.println(node.name + " / " + node.rack);
        }
        System.out.println("Required majority=" + majority(rf));

        // Simulate the entire rack-a becoming unavailable.
        for (Node node : replicas) {
            if ("rack-a".equals(node.rack)) {
                node.up = false;
            }
        }

        int reachable = reachableCount(replicas);
        System.out.println("Remaining replicas=" + reachable);
        System.out.println(
                "Enough by count=" + (reachable >= majority(rf)));
    }
}
~~~

Run in a dedicated lab directory:

~~~bash
javac ReplicaPlacementDemo.java
java ReplicaPlacementDemo
~~~

Expected output:

~~~text
a1 / rack-a
b1 / rack-b
c1 / rack-c
Required majority=2
Remaining replicas=2
Enough by count=true
~~~

### Example Limitations

- Does not simulate token ownership/vnodes.
- Does not simulate replica versions or WALs.
- Does not simulate asymmetric network partitions.
- Does not simulate leader elections, LWT, or quorum protocols.
- Does not account for disk usage, streaming, or data skew.

"Enough by count" **does not guarantee a real DBMS will accept writes**.

## 33. Raising RF from 3 to 4 Across Three Racks Can Fail to Help Fault Tolerance

Initially:

~~~text
Rack A: replica A
Rack B: replica B
Rack C: replica C
RF=3, majority=2
~~~

Losing Rack A leaves two replicas, meeting majority by count.

If you simply add a fourth replica into Rack A:

~~~text
Rack A: replica A1, replica A2
Rack B: replica B
Rack C: replica C
RF=4, majority=3
~~~

Losing Rack A leaves **two**, failing the 3/4 majority.

This is a **conceptual counterexample** to the belief that "higher RF always increases resilience." It does not claim Cassandra would blindly pick node A2; the point is that **quorum and placement must be evaluated together**.

## 34. Checklist Before Choosing RF or Adding a DC

Document clearly in your architecture spec:

1. **Which partitions/datasets need replication?** All keyspaces or a subset?
2. **Is RF per-DC or per-cluster?** Per product semantics.
3. **Which failure domains must be tolerated?** Host, rack, AZ, DC, region.
4. **How many truly independent racks/AZs exist?** Are topology labels accurate?
5. **Which nodes hold a given partition?** Have you inspected actual replica maps?
6. **Does quorum survive losing one rack for critical operations?**
7. **What are the read/write ACK policies?** Local/overall quorum, majority, strong...
8. **During a WAN partition, which side may commit?** Are conflict rules defined?
9. **Do reads from another DC require read-your-writes?**
10. **What are RPO/RTO upon losing an entire DC?** Has a DR drill been executed?
11. **Is there enough capacity, compaction, streaming, and bandwidth headroom?**
12. **How are long-offline replicas repaired?**
13. **What data steps follow metadata changes when altering RF/topology?**
14. **Do independent backups/restores exist apart from replication?**
15. **Do data residency, backups, and CDC meet compliance rules?**
16. **Do dependencies like DNS, auth, and KMS have aligned failure domains?**
17. **Are metrics tracking lag, repair, node/rack health, and p99?**
18. **Are fault-injection tests run for node/rack/DC loss and partitions?**

A nice RF number on a slide is insufficient; turn it into a **verifiable fault-tolerance contract**.

## 35. Common Misconceptions

| Misconception | Why It Is Wrong | Correction |
| --- | --- | --- |
| "RF=3 tolerates three node failures." | Losing all three leaves no copy; majority=2 tolerates one replica loss by count | Calculate quorum and surviving replicas |
| "RF=3 guarantees three racks." | Topology may have only two racks or wrong metadata | Inspect physical placement |
| "Three distinct nodes survive DC loss." | All three may sit in one DC | Place replicas across appropriate DCs |
| "Node UP means latest version." | Replica may be stale/unrepaired | Monitor freshness |
| "RF sets the ACK count." | Write/read concern is configured separately | Specify consistency levels |
| "R+W>N alone proves linearizability." | Missing concurrency and membership protocols | Evaluate the full protocol |
| "LOCAL_QUORUM on RF=3+3 needs 4." | LOCAL_QUORUM within one RF=3 DC needs 2 | Distinguish local vs. overall |
| "ALTER RF means new nodes already have data." | Metadata changes before streaming finishes | Run repair/verification |
| "Hints replace repair." | Hints have strict limits | Establish repair policies |
| "RF=4 is always better than RF=3 for majority." | Both typically tolerate only one replica loss | Examine failure domains |
| "MongoDB 3 voting members = 3 data copies." | Arbiters store no user data | Count data-bearing members |
| "Managed NoSQL uses Cassandra-style RF/rack APIs." | Placement may be provider-managed | Use actual service contracts |
| "Multi-DC RF means RPO=0." | Cross-DC replication may be asynchronous | Check ACKs, lag, and DR |
| "RF replaces backups." | Accidental drops replicate to all copies | Backups and restore drills |
| "Multiple replicas eliminate all SPOFs." | Load balancers/auth/networks may be shared | Review the full dependency graph |

## 36. Practice Exercises

### Exercise 1 — Counting Copies per DC

A Cassandra keyspace has:

~~~text
dc_hcm RF=3
dc_hn  RF=2
~~~

How many expected copies does each partition have in each DC and in total? Why should you not call the total "RF=3"?

**Hint:** HCM 3, HN 2, total 5; RF is defined per DC in `NetworkTopologyStrategy`.

### Exercise 2 — Three-Rack Placement

A DC has `R1: N1,N2`, `R2: N3,N4`, `R3: N5,N6`. Pick an RF=3 placement to tolerate losing one rack. Why is choosing N1,N2,N3 worse?

**Hint:** one replica per rack, e.g., N1,N3,N5.

### Exercise 3 — Majority Quorum

Compute `Q(N)` for N=1,2,3,4,5,6,7. For each N, how many replica losses can be tolerated while retaining majority?

**Hint:** `floor(N/2)+1`, assuming surviving replicas remain connected.

### Exercise 4 — Even RF and Rack Failure

RF=4, 2–1–1 placement across three racks, majority=3. If the rack holding two replicas fails, can majority remain?

**Hint:** only 2 remain, short of 3.

### Exercise 5 — Two-DC LOCAL_QUORUM

Both HCM and HN have RF=3. What is local majority in each DC? If HCM fails, does simply pointing client addresses to HN guarantee prior transactions were fully replicated?

**Hint:** local 2/3; must examine write acknowledgments, lag, and failover contracts.

### Exercise 6 — Snitch/Rack Labels

Three nodes physically in three AZs are all tagged with rack label `default`. Which anti-affinity assumptions break?

**Hint:** the placement engine cannot see the three intended failure domains; plan a safe topology migration.

### Exercise 7 — Changing RF

After `ALTER KEYSPACE` from RF=2 to 3, an operator reports "we now have three data copies." What must you verify?

**Hint:** new replica ownership, repair/streaming, data completeness, disk space, and timeouts.

### Exercise 8 — Long-Offline Node

Replica C disconnects for four days while A/B keep processing writes, deletes, and TTLs. When C returns, why is checking UP status alone insufficient?

**Hint:** hints expire/overflow; tombstones, repair, and version gaps must be addressed.

### Exercise 9 — Capacity Calculation

Logical live data is 4 TiB, RF=3, 8 nodes. Compute total replicated data before overhead and average per node. Name four required headroom categories.

**Hint:** 12 TiB total, 1.5 TiB/node average; add compaction, streaming, growth, and skew.

### Exercise 10 — Rack Failures

RF=3, one replica per rack. Build a matrix for losing one node, one rack, two racks, and the whole DC when operations require majority=2.

**Hint:** 2, 2, 1, 0 remaining replicas respectively.

### Exercise 11 — R+W>N

For N=5, R=3, W=3, verify intersection. Why can you not yet declare the whole system linearizable?

**Hint:** concurrent writes, version resolution, partial writes, membership changes, clock/network issues, commit rules.

### Exercise 12 — MongoDB Arbiter

A replica set has primary in AZ1, secondary in AZ2, and arbiter in AZ3. How many **data-bearing copies** exist? What does the arbiter help with, and what does it not help with?

**Hint:** two data copies; the arbiter participates in voting but cannot recover user documents.

### Exercise 13 — Cross-Region Read-Your-Writes

A client writes in HCM then reads immediately in HN, where data hasn't caught up. Name two ways the app or protocol can achieve cross-region read-your-writes.

**Hint:** session watermark/waiting for version catch-up, or stronger read/ACK paths supported by the DBMS.

### Exercise 14 — Single AZ

Three VMs sit in the same AZ, RF=3. Can the system survive one VM failure? Can it survive losing the entire AZ?

**Hint:** the two failures have different blast radii.

### Exercise 15 — Failure Probability

Each node fails independently with 1% probability. Compute the probability all three replicas fail if independent. Why does this formula fail if they share one switch?

**Hint:** `0.01^3=0.000001`; shared-fate failures break independence.

### Exercise 16 — Active-Active

Two DCs both write `customerAddress` during a WAN partition. Does RF=3 in each DC automatically decide which address wins?

**Hint:** no; business-aligned conflict semantics/versioning/merging are required.

### Exercise 17 — Surviving Two Rack Failures

A system must maintain majority across two independent rack losses. Propose a hypothetical topology and arithmetically valid RF, then list conditions to verify in a real DBMS.

**Hint:** one model is RF=5 across five failure domains with majority=3; not a universal rule for all engines.

### Exercise 18 — RF and Backups

An accidental delete replicates to all five replicas. Does RF=5 automatically restore pre-deletion data?

**Hint:** requires backup/PITR/restore capable of recovering an older version.

### Exercise 19 — Data Residency

A tenant forbids personal data from leaving country A. The team proposes backups and replicas in country B. What must be reviewed?

**Hint:** contracts/regulations, log/CDC locations, backups, encryption/access control, and compliant in-country DR.

### Exercise 20 — Ordering App Design

A system has two DCs, three racks per DC. Requirements:

~~~text
RF=3 in each DC
No overselling
Survive one rack loss in local DC
Catalog reads may be stale
Order commits must protect invariants
~~~

Design:

1. Replica placement across racks.
2. Consistency/conditional writes for inventory.
3. Read path for catalog.
4. Failover and RPO/RTO on DC loss.
5. Repair, backups, and network partition testing.

**Hint:** do not use one consistency level for every endpoint; separate display data, commit decisions, and cross-DC sync.

## 37. Replication Decision Document Template

~~~yaml
dataset: "Order reservations"
database: "Product, deployment and version TBD"
replication:
  scope: "Per datacenter"
  strategy: "NetworkTopologyStrategy when Cassandra"
  datacenters:
    dc_hcm:
      replicationFactor: 3
      independentRacks: 3
    dc_hn:
      replicationFactor: 3
      independentRacks: 3
businessRequirements:
  - "No overselling"
  - "One accepted reservation per idempotency key"
faultModel:
  tolerate:
    - "One node failure in local DC"
    - "One rack failure in local DC"
  dcFailure:
    rpo: "TBD"
    rto: "TBD"
consistency:
  inventoryWrites: "Define authoritative conditional commit"
  catalogReads: "May use bounded/eventual freshness by contract"
  crossDcReadAfterWrite: "Define session version requirement"
operations:
  - "Verify replica mapping and rack labels"
  - "Plan headroom for rebuild/compaction"
  - "Monitor lag, repair and streaming"
  - "Maintain backup/restore procedures"
validation:
  - "Single node failure"
  - "Entire rack failure"
  - "Cross-DC network partition"
  - "Replica recovery with stale data"
  - "Timeout after committed write"
  - "Restore data after accidental deletion"
~~~

This is an **architecture decision template**, not a deployment config. Every field must be filled using specific DBMS and infrastructure guarantees; `TBD` must never remain in a production plan.

## 38. Summary

To design **replication factor and replica placement across nodes, racks, and datacenters**, remember:

1. **RF is the target copy count within a defined scope.** In Cassandra `NetworkTopologyStrategy`, RF is declared per DC; the sum across DCs is not a single default RF.
2. **Placement matters as much as RF.** Three copies in one rack do not offer the same rack-loss tolerance as three copies across three independent racks.
3. **Node, rack, AZ, DC, and region are distinct failure domains.** Understand the real infrastructure diagram and map topology labels accurately.
4. **Anti-affinity requires enough failure domains.** If RF exceeds independent racks, each replica cannot sit in a separate rack.
5. **RF is not quorum.** Consistency levels and commit protocols govern read/write requirements; majority and `R+W>N` are only partial analytical tools.
6. **LOCAL_QUORUM differs from overall QUORUM.** In a Cassandra DC with RF=3, local majority is 2; do not add replicas across DCs when using local quorum.
7. **Changing RF must move actual data.** Metadata updates do not replace repair, streaming, and verifying new replicas hold complete content.
8. **Multiple DCs add redundancy options without automatically ensuring RPO/RTO, read-your-writes, or conflict semantics.** WAN latency, failover, and data residency must be designed.
9. **Replication does not replace backups.** Accidental deletes and corruption can propagate to all copies.
10. **Each DBMS has its own topology.** Cassandra has DC/rack replica strategies; MongoDB distinguishes data-bearing members from arbiters; fully managed NoSQL uses provider-managed placement.

**Practical principle:** before choosing RF=2, RF=3, or RF=5, draw the **replica map across failure domains**, simulate **node/rack/DC loss**, compute **remaining quorum thresholds**, and decide **which APIs must continue serving and which must reject to preserve data correctness**. Only then does the replication factor become part of a verifiable fault-tolerance commitment rather than just a configuration number.
