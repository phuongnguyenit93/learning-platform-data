# Adding, Removing, Replacing Nodes, and Post-Change Data Verification

## 1. Why Can Changing One Node Make Data "Disappear" Even While the Cluster Keeps Running?

Imagine a Java service storing orders in a distributed NoSQL cluster of three machines: `node-a`, `node-b`, and `node-c`. Traffic grows, and the operations team decides to add `node-d`. After the new node starts, the dashboard shows "healthy," the API still returns 200, and thousands of new orders are written. A day later, queries over a specific key range start returning incomplete results.

The incident can stem from several causes:

- The new node joined **membership** without completing **data streaming**.
- Data moved, yet the client's **topology routing/cache** has not refreshed.
- Some partitions/chunks/slots were transferred out of order or remained pinned to the old owner.
- Replicas exist in sufficient count yet fail to span distinct **failure domains**.
- A new replica holds lagging data while clients are allowed to read from it.
- The old node was deleted before all data and leader responsibilities transferred.
- Background replication/repair still has queued work, yet "node up" was mistaken for "data consistent."
- Indexes, search projections, or CDC consumers have not caught up with the source.
- Deleted records were **resurrected** because tombstones or deletion history were mishandled.
- A migration wrote across different nodes without protecting **commit outcomes** or ordering.

In NoSQL, a node is rarely just a server holding files. It can also hold **replicas**, **partition ownership**, **shards**, **token ranges**, **leader roles**, **quorum votes**, **coordination metadata**, **transaction logs**, and event-emission responsibilities. Topology changes must therefore be **controlled processes verified by data**, not merely adding or deleting VMs.

This lesson belongs to the **Database No SQL** module, **Cluster Operations** chapter, topic **"Adding, Removing, Replacing Nodes, and Post-Change Data Verification"**.

> **Core Principle:** A topology change is complete only when all constraints around **data safety, serving availability, replication, ownership, performance, and recoverability** have been verified; a node status of "RUNNING" or cluster status of "GREEN" is a useful operational signal, not proof that data is accurate.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish **adding a node**, **planned node removal**, **replacing a failed node**, **replacing an instance with the same identity**, and **moving shards/partitions**.
2. Understand the relationships among replication factor, quorum, consistency level, availability, and failure domains.
3. Describe the stages of discovery, bootstrap, sync/catch-up, rebalance, drain, decommission, and cleanup.
4. Identify when to scale data capacity, scale request throughput, add replicas for fault tolerance, or isolate workloads.
5. Define **go/no-go** criteria before and after a topology change.
6. Recognize risks when modifying MongoDB, Cassandra, Redis Cluster, Elasticsearch/OpenSearch, and managed NoSQL clusters.
7. Avoid confusing **node replacement** mechanics with accidentally creating an independent new node with a separate identity.
8. Design post-change verification using counts, manifests, checksums, sampling, version/CAS checks, tombstones, and CDC watermarks.
9. Evaluate replication lag, leader elections, routing, client pools, hot partitions, and tail latency.
10. Know how to pause, roll back, continue, or recover when a migration stalls mid-flight.
11. Write a runbook with checkpoints, owners, metrics, kill-switches, audits, and rollback strategies.
12. Design pre-production tests, fault injection, and Java client checks for topology changes.

## 2. Minimal Glossary: Node, Partition, Replica, Shard, Slot

These terms are often used interchangeably, yet must be distinguished.

| Term | Meaning | Example |
|---|---|---|
| **Node** | A process or machine participating in the cluster | MongoDB member, Cassandra node, Redis instance |
| **Membership** | Set of nodes and their cluster participation state | Voting members, gossip peers |
| **Partition/shard** | Logical subset of data split by key/range/hash | Order IDs 1000–1999, token range |
| **Replica** | A copy of a data subset | Primary/secondary, RF=3 |
| **Leader/primary** | Node responsible for coordinating/writing depending on engine | Replica-set primary |
| **Follower/secondary** | Node following writes from a leader depending on engine | MongoDB secondary |
| **Coordinator** | Receives requests and coordinates replicas | Cassandra coordinator |
| **Token range** | An interval on the data hash ring | Cassandra token ownership |
| **Hash slot** | Unit of keyspace distribution | Redis Cluster's 16,384 slots |
| **Chunk/range** | Movable group of data | MongoDB sharded collection range |
| **Index shard** | Segment of a search index | OpenSearch primary shard |
| **Failure domain** | A relatively independent blast-radius zone | Rack, AZ, node, region |
| **Quorum** | Votes/replica responses needed for a decision | Majority election, CL=QUORUM |
| **Bootstrap** | A new node joins and acquires required state | Streaming data and metadata |
| **Catch-up** | A node catches up on updates missed while lagging | Oplog replay, replica sync |
| **Rebalance** | Moving ownership/data to restore balance | Token/chunk/slot moves |
| **Decommission** | Planned node removal, transferring ownership first | Drain/leave cluster |
| **Replace** | Swapping out a failed or maintenance-bound node | Instance replacement |
| **Repair** | Auditing/syncing replicas via engine mechanisms | Cassandra anti-entropy repair |
| **Rebuild** | Reconstructing data from valid sources/replicas/logs | Replica resync, index rebuild |

### 2.1. Membership Differs from Ownership

Appearing in the membership list does not mean a node has received all shards/tokens or can answer every query accurately. Verify **assigned data**, **synced data**, and **client routing paths**.

### 2.2. A Replica Is Not a Backup

Replicas aid availability and read throughput in certain setups, yet bad writes and accidental deletes replicate too. Backups/PITR with separate retention are what recover from those errors.

### 2.3. Managed NoSQL "Nodes" Are Not Always Under Your Control

DynamoDB and similar cloud abstractions manage physical partitions and replicas internally. Users adjust capacity, keys, replicas/regions, and table/index configs rather than running an "add server node" command like Cassandra. This lesson always distinguishes **self-managed clusters** from **managed services**.

## 3. Three Operations with Different Goals and Risks

### 3.1. Adding a Node — Scale Out

Possible goals:

- Increase total storage capacity.
- Increase aggregate read/write throughput.
- Improve partition distribution.
- Add failure-domain redundancy.
- Reduce disk-full risk on existing nodes.
- Increase replica count for durability.

However, adding a node **does not automatically** raise write throughput if the bottleneck is a hot partition, a single primary, a global index, or a lock.

### 3.2. Removing a Node — Scale In / Decommission

Possible goals:

- Cut costs after traffic drops.
- Retire aging hardware.
- Migrate to another rack/AZ.
- Release unneeded capacity.
- Perform planned maintenance.

Removing a node reduces **capacity and fault-tolerance margins** until data moves, replicas rebuild, and quorum/topology settle. Accidentally removing a leader or the node holding the last surviving copy can cause an outage or data loss.

### 3.3. Replacing a Node — Replacement

Possible goals:

- Swap a failed instance or disk.
- Change OS or storage class.
- Migrate off failing host hardware.
- Restore a lost replica's presence.
- Preserve the desired logical topology and voting setup.

**Replacing a failed node** differs from "adding a new node and waiting for the cluster to figure it out" whenever the engine relies on replacement semantics, token/slot identities, or special metadata cleanup.

### 3.4. Rule: Never Bundle Many Changes Together

Never simultaneously replace all nodes, upgrade a major server version, change shard keys, and alter replication factor in one maintenance window without a thoroughly validated engineering plan. Isolating and rolling back a failure becomes far harder when many variables move at once.

## 4. Before-and-After Topology Diagrams

Suppose data is split into three logical partitions `P1`, `P2`, and `P3`, each with three replicas.

```mermaid
flowchart LR
  subgraph Before["Before: 3 nodes"]
    A["A: P1 P2 P3"]
    B["B: P1 P2 P3"]
    C["C: P1 P2 P3"]
  end
  subgraph After["After: 4 nodes, redistributed"]
    A2["A: P1 P3"]
    B2["B: P1 P2"]
    C2["C: P2 P3"]
    D2["D: P1 P2 P3"]
  end
```

This diagram illustrates replica redistribution, not any specific engine's placement algorithm. In multi-shard systems, real placement depends on:

- Partition keys, hashes, and ranges.
- Per-keyspace/collection/table replication factor.
- AZ/rack awareness.
- Capacity weights and disk usage.
- Replica eligibility.
- Election/voting members.
- Node roles (data, master, coordinating, arbiter, etc.).
- Background streaming and rebalancing.

### 4.1. Total Replica Count Differs from Replica Placement

A partition with RF=3 whose three copies all sit in one AZ **cannot survive an AZ outage**. Post-change verification must inspect placement across failure domains, not merely verify count=3.

### 4.2. Balanced Distribution Does Not Mean Identical Byte Counts

Nodes can differ in disk sizes, partition skew, compression ratios, replica/index counts, and reserved headroom. Evaluate reasonable capacity/throughput ratios by role rather than expecting exact byte equality across every node.

## 5. Safety, Availability, and Durability Must Be Evaluated Separately

Three distinct properties:

- **Safety:** never confirm conflicting outcomes; never lose committed data per contract.
- **Availability:** the system continues serving requests within SLO.
- **Durability:** committed data survives failures covered by the deployment's fault model.

During a network partition, a system may deliberately reject writes to protect safety. A `503` response is not a bug when the contract mandates **fail-closed** behavior without quorum.

### 5.1. Consensus Majorities

With `N` voting members, majority is:

\[
majority(N)=\left\lfloor N/2\right\rfloor+1
\]

Examples:

| Voting members | Majority | Max votes lost while keeping majority? |
|---:|---:|---:|
| 1 | 1 | 0 |
| 2 | 2 | 0 |
| 3 | 2 | 1 |
| 4 | 3 | 1 |
| 5 | 3 | 2 |

This table describes only majority voting logic; specific systems add rules for eligibility, data-bearing members, lag, write concern, failure domains, and placement.

### 5.2. Adding a Voter Can Raise the Quorum Threshold

A 3-voter group needs 2 for a majority. A 4-voter group needs 3. Adding a voter at the wrong moment **can raise the quorum threshold before the new node is useful**, hurting availability.

Never assume "adding one more voting member" always makes the cluster safer. Check your engine's membership-change mechanism (e.g., Raft joint consensus or replica-set reconfiguration rules).

### 5.3. Leaderless RF Does Not Equal Voter Count

Cassandra `replication_factor=3` governs copy placement under a strategy, while read/write quorum depends on consistency levels, coordinators, and topology. Do not mechanically equate this with MongoDB/etcd majority elections.

### 5.4. Simple Quorum Read/Write Formula and Its Limits

In consistent replication models, people often cite:

\[
R+W>RF
\]

so read and write quorums intersect at least one replica, under **specific assumptions**. Never infer from this formula alone that all Cassandra reads/writes at chosen consistency levels are linearizable, or that stale/tombstone/clock anomalies cannot occur.

Operation safety requires analyzing engine behavior, write ordering, consistency semantics, LWT/transactions, and failure recovery.

### 5.5. Never Lower Consistency Just to Make a Migration "Green"

If the application requires majority acknowledgments, switching to single-replica ACKs just to remove a node faster trades away a **business durability guarantee**—it is not a routine operational tweak.

## 6. What Must Be Inventoried Before Touching Topology

A baseline inventory should cover at least:

| Group | Questions |
|---|---|
| Cluster | Engine/version/edition; self-managed or cloud-managed? |
| Membership | Node IDs, endpoints, roles, voting/data-bearing status? |
| Replication | RF, primary/secondary, placement by AZ/rack/region? |
| Ownership | Which nodes hold which shards/chunks/slots/token ranges? |
| Storage | Disk used/free, I/O bandwidth, WAL/oplog/log retention? |
| Workload | Read/write QPS, hot keys, scans, index builds? |
| Consistency | Write/read concerns, consistency levels, timeout contracts? |
| Transactions | Cross-shard transactions, active locks, long-running jobs? |
| CDC | Outbox/Change Streams/Streams/consumer watermarks? |
| Recovery | Last verified backup/PITR, restore drill, RPO/RTO? |
| Security | Node TLS/auth, disk encryption, service identities, firewalls? |
| Operations | Known issues, background repair/compaction, open alerts? |
| Client | Driver versions, topology discovery, connection pools, routing? |
| Cost | Node/storage/data-transfer, migration bandwidth, headroom? |

### 6.1. Do Not Rely on a Single "Healthy" Screen

An overview dashboard may show all nodes UP while an RF=3 keyspace has one under-streamed replica, an index shard is yellow, or read queries are timing out.

### 6.2. Do Not Start When Unexplained Errors Already Exist

If unacknowledged write errors, missing replicas, long CDC lag, or failed backups exist beforehand, triage and resolve them—or document the accepted risk in a clear change plan. Otherwise, post-change triage cannot separate pre-existing bugs from new damage.

### 6.3. Capture a Baseline

Before touching anything, capture:

- Node membership and versions.
- Replica placement and ownership manifests.
- Dataset cardinality/sizes across key scopes.
- Snapshots/watermarks.
- p50/p95/p99 and error rates.
- Replication lag.
- Cache hit/miss rates, compaction, and rebalancing activity.
- CDC offsets and oldest outbox age.
- Backup status and restore readiness.
- Application SLOs and business invariants.

## 7. General Node State Transitions

A conceptual model:

```mermaid
stateDiagram-v2
    [*] --> Provisioned
    Provisioned --> Discovered: connect/auth/connectivity
    Discovered --> Bootstrap: join request
    Bootstrap --> Streaming: acquire data
    Streaming --> CatchingUp: replay changes
    CatchingUp --> Serving: readiness gates pass
    Serving --> Draining: planned removal
    Draining --> Leaving: transfer owners and sessions
    Leaving --> Removed: membership cleanup
    Serving --> Failed: crash/disk failure
    Failed --> Replacing: approved recovery
    Replacing --> CatchingUp: replica rebuild
```

This is a learning model. Exact names and command sequences vary by engine; clusters may elect leaders, move shards, rebalance asynchronously, or require manual steps.

### 7.1. State Transitions Require Observable Exit Criteria

Never "wait 10 minutes and assume complete." Require observable conditions such as:

- Required replicas reached healthy/serving state.
- Data streaming and rebalance queues drained.
- Oplog/commit-log catch-up completed.
- Membership, slot, and token ownership consistent.
- Replication lag below defined threshold.
- Client discovery and routing healthy.
- Business data checks passing.

### 7.2. Serving Does Not Always Require Waiting for Every Auxiliary Byte

Some engines safely serve reads/writes during shard migration under protocol guarantees. Do not invent a blanket rule that "a node serves only after copying 100% of disk bytes" if the engine supports safe online migration. Rely on the **official readiness/correctness contract**, never guesswork.

### 7.3. Never Pull the Power Plug to Simulate Decommission

Graceful drain/decommission differs from force-kill or disk loss. Their recovery paths are completely different. A runbook must clearly state whether it handles a **planned removal** or a **failed node**.

## 8. Why Calculate Capacity and Bandwidth Beforehand?

Suppose a cluster holds 8 TB of logical data at RF=3. Total replicated payload is roughly:

\[
8\ \text{TB}\times3=24\ \text{TB}
\]

This is a rough estimate before overhead, compaction, indexes, compression, logs, and spare headroom.

### 8.1. Adding a Node

If adding a node to relieve fullness, data moved depends on shard placement, token/slot layout, and existing skew. A new node does not immediately take exactly 1/4 of physical data in every engine.

### 8.2. Removing a Node

A four-node cluster holds 24 TB physical evenly (~6 TB/node). Removing one node while keeping RF and total data constant forces the remaining three nodes to hold ~8 TB/node **before headroom**. If each node only has 7 TB usable, decommission will cause disk pressure or fail.

### 8.3. Headroom for Data Movement

Migrations may temporarily store old and new copies side by side, plus write-ahead logs, compaction scratch, and snapshots. Never run at 95–99% disk full and expect adding a node to rescue you instantaneously.

### 8.4. Network Bandwidth

Transferring 2 TB at an effective 200 MB/s:

\[
T_{\min}\approx\frac{2\times10^{12}}{200\times10^6}
=10{,}000\ \text{seconds}
\approx2.78\ \text{hours}
\]

This is only an **ideal lower bound** for a single stream. In practice, TLS, checksums, compaction, concurrent writes, retries, throttling, and shared network links extend duration; never promise execution time from this formula alone.

### 8.5. Adding a Node Can Increase Load

Bootstrap streaming consumes disk I/O, CPU, network, and cache. If strict p99 SLOs apply, throttle migration bandwidth/concurrency and monitor client SLOs rather than handing the entire link to movement.

## 9. Failure Domains: Do Not Merely Count Replicas

Example cluster with `RF=3`:

```text
AZ-1: node-a, node-b, node-c
AZ-2: node-d
AZ-3: node-e
```

If placement rules put all three replicas of a partition in `AZ-1`, the cluster still reports RF=3, yet one AZ outage wipes out all three copies.

### 9.1. Anti-Affinity

Replicas of the same shard/partition should span independent fault domains per your fault-tolerance target. Use engine-appropriate rack/AZ or allocation awareness.

### 9.2. Balancing Data and Quorum

In leader/voting setups, inspect placement of both voters and data-bearing members. A vote-only arbiter assists elections yet holds no data copy. Never count an arbiter as a data replica.

### 9.3. Topology Adjustments Do Not Automatically Change RF

Adding a data-bearing node does not necessarily create an extra replica per partition; it may only **redistribute** existing replicas at the current RF. Raising durability requires changing replication config and syncing new copies—a distinct operation from adding a node.

### 9.4. Multi-Region

Placing nodes across regions does not automatically create safe active-active operation. WAN latency, conflict resolution, leader placement, consistency, and DR orchestration require explicit design.

## 10. Preparation Phase: Change Plan and Stop Conditions

Before executing, prepare a plan:

```yaml
changeId: "cluster-change-2026-041"
target: "orders-nosql-prod"
operation: "add-node"
plannedNode: "node-d"
expectedTopology: "4 data nodes, RF3"
owner: "database-oncall"
changeWindow: "approved-window"
preconditions:
  - "backup created and restore drill valid"
  - "all required replicas healthy"
  - "no unknown operation outcomes"
  - "sufficient disk/network headroom for streaming"
  - "client SLOs within valid baseline"
stopConditions:
  - "committed write invariant violation"
  - "quorum unavailable beyond limit"
  - "replication/streaming stuck"
  - "disk pressure exceeds safety threshold"
  - "client error rate or p99 exceeds approved limit"
  - "CDC/outbox exhibits non-auto-recoverable gap"
postconditions:
  - "membership and ownership accurate"
  - "required replicas/placements healthy"
  - "watermark reconciliation passes"
  - "application SLOs recovered"
  - "audit and inventory updated"
```

This is a **plan template**, not a cluster config file or real organizational SLO threshold.

### 10.1. Clear Accountability

Define explicitly: who executes, who monitors SLOs, who holds stop authority, who approves rollback, and who validates data correctness. In sensitive systems, the operator executing the change should not be the sole person signing off on results.

### 10.2. Change One Node at a Time When Possible

In many clusters, proceeding one node at a time and waiting for gates reduces the risk of losing quorum or copies. Some algorithms support batched changes, yet must be justified and pre-tested—never assumed.

### 10.3. When Should a Change Be Aborted or Deferred?

If backups are broken, the cluster is already unstable, disk headroom is insufficient, or an active incident is unresolved, defer the change. "Our maintenance window started" is never a reason to skip a safety gate.

### 10.4. Never Promise Rollback Is Always Easy

Adding/removing nodes changes ownership and accepts new writes after cutover. Rollback is not always "hit undo." Some scenarios require **forward recovery**, provisioning a new node, or rebuilding from source copies rather than reattaching an old node as if nothing happened.

## 11. General Procedure for Adding a Node

Engine-agnostic workflow:

1. **Verify preconditions:** quorum, RF, capacity, backups, versions, and client metrics.
2. **Provision the node:** OS/image, disk, network, identity, TLS, clock sync, and certificates.
3. **Configure role:** node ID, storage paths, cluster ID, rack/AZ/zone, and seeds/discovery.
4. **Join membership:** join via official protocol—never clone metadata haphazardly.
5. **Bootstrap:** transfer shard/token/replica data per engine.
6. **Catch-up:** replay oplog/WAL/changelog to absorb writes made during copy.
7. **Assign ownership:** shift shard/slot/leader responsibilities as needed.
8. **Serving readiness:** verify driver routing and replica availability.
9. **Verify data:** checksums, versions, CDC, and queries per verification plan.
10. **Observe stability:** error rates, latency, resources, and repair/replication backlogs.
11. **Update inventory and audit:** topology, versions, costs, and incident notes.

### 11.1. Initialize Nodes with Clean, Distinct Identity

Never clone a disk containing the cluster UUID, node ID, or instance metadata of a live node and boot both simultaneously. Depending on the engine, duplicate identities corrupt membership, stale replica states, or ownership.

### 11.2. Use Permitted Versions Only

Never introduce a node running an incompatible major server version just because the binary starts. Verify rolling-upgrade compatibility and protocol flags per vendor. Node replacement should not double as an unplanned major upgrade.

### 11.3. Never Serve Traffic Too Early

A node may open its TCP port before holding complete data, indexes, or session state. Readiness must check cluster assignment and replication health, not just `ping`.

### 11.4. Client Connection Pools

Java drivers cache discovery/topology state. After a node joins, monitor new connections, server selection, backoff, connection pool saturation, and logs/metrics. Never assume every app instance discovers the new node instantaneously at the same moment.

### 11.5. More Capacity Does Not Mean Uniform Throughput Gains

If a shard is hot because one tenant drives 70% of traffic, adding nodes may not relieve the hot partition; fix the data model, key strategy, or read routing instead.

## 12. Bootstrap and Data-Copy Phase

During bootstrap, historical data streams to the new node while writers keep creating new data.

### 12.1. Snapshot + Delta

Conceptual framework:

```text
T0: Start base data snapshot/copy.
T1: Writers continue committing to authoritative owners.
T2: New node receives base snapshot.
T3: New node replays delta/log from checkpoint T0.
T4: Catch up until eligible for serving.
T5: Cut over routing/ownership under consistent protocol.
```

Not every engine executes these exact five steps, yet **never losing writes committed during the copy** is a universal invariant.

### 12.2. Never Copy Data Directories Manually as a Migration Protocol

Copying SSTables, MongoDB data files, or Redis RDB files from another node outside official procedures can mismatch metadata, log positions, encryption, or identities. Use official backup/restore/streaming/snapshot tools.

### 12.3. Idempotent Movement

If a shard move fails mid-way and retries, the system must reconcile source/destination state without creating duplicate logical owners. Never manually delete a source chunk just because files appeared on the destination.

### 12.4. Propagate Deletion History

When a record is deleted while a snapshot copies, the new node must receive the deletion/tombstone via log replay or protocol. Copying old records while dropping deletes causes deleted data to resurrect.

### 12.5. Indexes and Metadata

Source records may be present while secondary indexes or query plans are unready. Readiness must verify indexes, compaction, and metadata required by the query contract.

## 13. What to Verify Immediately After Adding a Node

A newly added node is operationally sound only when all groups pass:

| Group | Example questions |
|---|---|
| Membership | Does the new node appear with the right ID, role, and zone? |
| Ownership | Are partitions/chunks/slots assigned cleanly with none unassigned? |
| Replication | Are all required copies healthy and caught up? |
| Quorum | Do election and commit paths preserve guarantees? |
| Storage | Are disks free of errors, I/O spikes, or runaway compaction backlogs? |
| Client | Are Java drivers free of routing errors and timeout spikes? |
| Data | Do checksums, sample queries, and version manifests match at the same cutoff? |
| Metadata | Are indexes, schemas, and configs compatible? |
| CDC | Are outbox/event streams intact with no gaps? |
| Security | Are TLS, auth, ACLs, encryption, and auditing working post-join? |
| Workload | Are p95/p99, write/read errors, and QPS within bounds? |
| Recovery | Are backups/PITR working and restore paths valid? |

### 13.1. "Traffic Works" Is a Smoke Test, Not Data Verification

An API ping or 100 successful GETs may never touch the newly moved token ranges. Stratified sampling across key ranges, shards, replicas, and tenants is required.

### 13.2. Temporary Imbalance May Appear

Background rebalancing takes time. Still, track progress, expected rate, backlog thresholds, and stall indicators; never declare "done" while data movement remains unfinished without an approved exception.

## 14. Planned Node Removal Procedure (Graceful Decommission)

General procedure:

1. **Select the target node** and inspect its role, partitions, replicas, and zone.
2. **Prove remaining capacity suffices** for total data and peak traffic.
3. **Prove quorum and replication remain safe** after the node disappears.
4. **Drain traffic** or transfer leadership/client routes if required by the engine.
5. **Transfer shard/slot/token ownership** to surviving nodes.
6. **Wait for replication/rebalance completion**, not just traffic draining.
7. **Run data checks and verify CDC/consumer health** before dropping membership.
8. **Use the official leave/decommission command**, never manual metadata deletion.
9. **Verify topology and client health** after membership changes.
10. **Revoke credentials/certs and clean up infrastructure** once safe.

### 14.1. Mistake: Stopping the Process and Deleting the Machine

If the node holds the last copy of a range or a primary/leader role, stopping abruptly can cause outages or data loss. Planned decommission must follow the engine's removal protocol.

### 14.2. Mistake: Checking Only Disk Usage

Seeing 30% free disk is not enough. Surviving nodes might choke on IOPS, hot-partition load, compaction, and replica rebuild overhead. Budget **storage, CPU, network, connections, and quorum**.

### 14.3. Enforce One Node at a Time

Removing two replicas of the same RF=3 partition simultaneously can break quorum and lose copies. Even after one node leaves cleanly, wait for rebalance/repair and stability gates before removing the next.

### 14.4. If Decommission Runs Over Time

Pause reversible steps, throttle streaming rates, or suspend the change. Never run "force remove" just because the maintenance window is ending. Follow escalation paths with explicit risk review.

### 14.5. Watch Out for Node ID Reuse

A decommissioned node may need cleanup in cluster metadata and on disk. Never reboot an old data directory/ID after membership has changed without following replacement rules.

## 15. Procedure for Replacing a Failed Node

Replacing a failed node differs from removing a healthy one. Data may be unreadable from the dead node, forcing recovery from **surviving replicas** or backups.

### 15.1. First Assess the Severity of Failure

- Is the process restartable with disks intact?
- Is disk corrupted or full?
- Did the node merely lose network connectivity temporarily?
- Was the machine destroyed?
- Is the node ID/identity still valid?
- Was it a voter, primary, coordinator, or data replica?
- How many RF copies survive?
- Could any ACKed writes exist solely on this node under the write concern used?
- Are oplog/commit-log/backup retention windows still sufficient?

### 15.2. Two Distinct Paths

**Path A — Restart/repair with same identity:** when disk data and metadata remain trustworthy and the engine supports safe restart/rejoin.

**Path B — Lossy replacement:** provision a new instance under the replacement protocol, rebuild replicas/logs, verify state, and retire the old identity.

Never rush into Path B if the old node only dropped off the network for a few minutes: two nodes claiming the same logical identity or tokens can trigger split-brain or ownership conflicts.

### 15.3. Never Confuse "Unreachable" with "Definitely Dead"

In distributed systems, a node may be alive behind a network partition. Forcing replacement while the old node can still return requires fencing/identity guards—otherwise two concurrent owners can corrupt state.

### 15.4. New Replicas Need Trustworthy Sources

If rebuilding from a stale replica, verify log and catch-up guarantees. Never assume a sole surviving copy holds all acknowledged writes, especially if weak write concerns or consistency levels were used previously.

### 15.5. "Replace" Increases Disk and Network Load on Surviving Nodes

Surviving copies must stream data to the replacement. Bound migration concurrency and monitor disk, network, and compaction. During an already degraded state, an overly aggressive replacement can trigger cascading failures.

### 15.6. Restore Fault Tolerance After Replacement

"The cluster is back up" is insufficient if an RF=3 partition still has only two healthy copies or copies stuck in the same AZ. Close the incident only once target fault tolerance is restored.

## 16. MongoDB Replica Sets: Adding, Removing, and Replacing Members

A MongoDB replica set is a group of `mongod` processes maintaining the same dataset under primary/secondary roles. Unlike a sharded cluster, **adding a replica-set member does not partition data across smaller shards**.

### 16.1. Adding a Secondary Properly

Common workflow:

1. Verify version compatibility, auth, TLS, replica set name, and networking.
2. Provision `mongod` with a clean data directory or supported backup/initial sync method.
3. Connect via `mongosh` using an account authorized for reconfiguration.
4. Add the member using the official replica-set membership operation.
5. Monitor initial sync, secondary state, and replication lag.
6. Verify data-bearing vs arbiter/voting settings.
7. Allow secondary reads or primary eligibility only once readiness gates pass.
8. Verify majority write concern, driver server selection, and backups.

Illustrative replica-set admin pattern:

```javascript
// Only in an authorized environment.
// Host/port, voter/priority config, version,
// and security must be verified before execution.
rs.status()
rs.conf()
rs.add("mongo-d.internal:27017")
rs.status()
```

Never copy commands directly into production without a plan. In certain situations, you may need to add the member as non-voting / priority 0 per version/constraints before adjusting voting rights so quorum does not shift prematurely.

### 16.2. Initial Sync and Lag

A secondary copies baseline data and then replays oplog operations generated during sync. If the oplog window is shorter than initial sync duration, the member falls behind and must retry. Monitor:

- Replica state.
- Initial sync progress.
- Oplog window.
- Replication lag.
- Disk I/O and network.
- Index build/replication state.
- Election activity.

**Do not treat `rs.add` returning success as sync completion.**

### 16.3. Voting/Election and Write Concern

Adding or removing a voting member can change the majority size. In a 3-voter set, adding a 4th voting member pushes majority from 2 to 3. Know MongoDB's rules for maximum voting members, voting transitions, and reconfiguration on your **exact running version**.

### 16.4. Planned Secondary Removal

Before running `rs.remove(...)`:

- Confirm the node is no longer targeted by backups, analytics, or secondary reads.
- Confirm remaining data-bearing members and voters suffice.
- Confirm client read preferences and connection strings do not depend on that host.
- Confirm no critical initial sync or rebuild is active.
- Confirm configuration aligns with quorum and write concern.
- Plan cleanup of the removed replica's ID/host.

Syntax illustration:

```javascript
// Execute only after safety preconditions are verified.
rs.remove("mongo-d.internal:27017")
```

Never remove a primary without handling leadership/elections properly. A planned `rs.stepDown` may be used when appropriate, subject to secondary election readiness and write concern—never run it casually.

### 16.5. Replacing a Failed Member

If the old host is permanently lost, you may remove the old member from config and add the new host, or follow MongoDB's same-hostname/node-replacement procedure. Key rules:

- Prevent the old node from rejoining with conflicting metadata/membership.
- Never assume a new secondary holds data immediately.
- Verify healthy data-bearing member counts.
- Verify majority-committed data from a valid source.
- Never reset replica-set config independently across nodes as a routine fix.

### 16.6. Arbiters Hold No Data

An arbiter participates only in elections and stores no dataset copy like a secondary. Where durability matters, adding an arbiter **never replaces** adding a data-bearing replica. In post-change audits, never count an arbiter as a data copy.

### 16.7. Java Driver and Read Preference

A MongoDB client configured with `secondaryPreferred` may route to the new member as soon as it becomes `SECONDARY`. If replication lag is high, a query expecting fresh data can read stale state. Design consistency, read concern, and read preference explicitly rather than assuming secondary reads match primary freshness.

### 16.8. Acceptance Criteria

- Topology has accurate voting and data-bearing roles.
- Required majority and write concern are satisfied.
- Replication lag is below threshold.
- Initial sync completed cleanly.
- No unexpected election loops occur.
- Client connections remain stable.
- Primary/secondary read paths obey contract.
- Reconciliation queries/sampling pass across eligible replica reads.

## 17. MongoDB Sharded Clusters: Totally Different from Replica-Set Scaling

MongoDB sharding distributes **collections by shard key**. Each shard is typically a replica set, alongside cluster metadata/config servers and `mongos` routers.

```mermaid
flowchart TB
    A["Java client"] --> M["mongos routers"]
    M --> CS["Config servers / metadata"]
    M --> S1["Shard 1 replica set"]
    M --> S2["Shard 2 replica set"]
    M --> S3["Shard 3 replica set"]
```

### 17.1. Adding a Shard Differs from Adding a Member

- **`rs.add`**: adds a data replica inside **one** replica set.
- **Add shard**: adds another shard capable of holding chunks/ranges of sharded collections.

If a single primary bottlenecks writes for an unsharded collection, adding a secondary does not scale write throughput. If the shard key lacks spread, adding shards will not cure a hot key either.

### 17.2. Adding a Shard

Workflow:

1. Provision a replica set with sufficient nodes and failure domains for the new shard.
2. Verify version compatibility, TLS/internal auth, and cluster configs.
3. Add the shard via `mongos` using the official cluster management API/command.
4. Verify shard membership and metadata.
5. Monitor balancer/migration tasks, bytes moved, and jumbo/hot ranges.
6. Verify chunk distribution and read/write targeting.
7. Compare data manifests by shard key and check for missing/duplicate docs in queries/projections.
8. Verify SLOs before declaring scale-out complete.

Administrative example:

```javascript
// Illustrative operation via mongos; verify
// exact syntax for your MongoDB server version.
sh.status()
sh.addShard("ordersShard3/mongo-s3a:27017,mongo-s3b:27017,mongo-s3c:27017")
sh.status()
```

In managed environments, the provider's dashboard/API may be the only supported path; never run manual cluster commands prohibited by the vendor.

### 17.3. Chunk/Range Migration and the Balancer

The balancer moves ranges gradually; "new shard added" does not mean data is already balanced. Monitor:

- Chunk/range distribution.
- Migration activity and errors.
- Hot shard/key traffic.
- Jumbo chunks or immovable ranges.
- Config metadata health.
- Source and destination disk/I/O/network load.
- Targeted queries vs scatter-gather queries.

### 17.4. Removing a Shard

Removing a shard means **draining data and responsibilities**, not `rm -rf shard`:

- Select the target shard and map all collection/database placements.
- Run the shard removal mechanism for your MongoDB version.
- Monitor operation state and pending chunks.
- Handle database primary placements and unsharded data transfers per version guidance.
- Wait for all remaining responsibilities to clear.
- Verify metadata and data access before shutting down shard resources.
- Never force-remove a shard still holding data or primary database placements.

Commands and behavior for moving database primaries, unsharded collections, and balancer controls vary across MongoDB versions. Always use a **version-specific runbook** rather than applying legacy commands blindly.

### 17.5. Config Servers and `mongos`

Never treat config server nodes like ordinary data shards. They hold critical metadata; changing config-server replica-set membership/quorum follows strict rules. `mongos` routers hold routing state rather than business data; adding `mongos` scales routing capacity, not storage replicas.

### 17.6. Test Queries by Shard Key After Changes

Integration tests should cover:

- Shard-key queries and tenant lookups.
- Non-shard-key queries confirming routing/latency stay within SLO.
- Cross-shard aggregations or transactions if used.
- Unique index and shard-key constraints.
- Pagination/cursors while ranges are migrating.
- Deletes and tombstones.
- Resharding or zone constraints if configured.

## 18. Apache Cassandra: Token Ring, Bootstrap, and Decommission

Cassandra distributes data across token ranges using placement driven by its replication strategy, without a single global primary for all writes like a MongoDB replica set.

### 18.1. Token Ownership and Vnodes

One Cassandra node can own multiple token ranges (virtual nodes). When adding a node, ranges/replicas stream from existing nodes to the newcomer. Movement volume depends on `num_tokens`, rack/DC topology, keyspace replication strategy, and version.

### 18.2. Adding a Node (Bootstrap)

Operational flow:

1. Verify seed providers, cluster name, partitioner, and DC/rack topology.
2. Verify RF/consistency and capacity/headroom.
3. Initialize data directories and node identity properly.
4. Let the node join/bootstrap via the official mechanism.
5. Monitor `nodetool status` and streaming progress.
6. Verify schema agreement, gossip health, and ownership.
7. Monitor read/write availability during bootstrap.
8. Verify data/replica placement and run repair when required by design/version.
9. Verify client routing and consistency.

Common **read-only** inspection commands:

```bash
nodetool status
nodetool ring
nodetool netstats
nodetool info
```

Exact commands and output vary by Cassandra distribution/version. Never assume `nodetool status` showing `UN` proves full consistency; verify streaming, repair, snapshots, and query semantics.

### 18.3. Quorum When a Node Is Lost

With RF=3 and `LOCAL_QUORUM`, the coordinator needs the contracted number of replicas in the local DC. One lost node may stay operational, yet a second failure during replacement can break quorum across affected token ranges.

Therefore, **never start decommissioning a second node** before the first has rebuilt into a healthy, verified replica.

### 18.4. Removing a Healthy Node via Decommission

Decommission uses a dedicated admin command:

```bash
# IMPACTFUL COMMAND: illustrative only,
# never run without an approved runbook.
nodetool decommission
```

This operation streams data and updates ring ownership; monitor completion closely. Post-decommission, some deployments/versions require running cleanup/repair on surviving nodes per version docs.

### 18.5. Dead Node: `removenode` Differs from `decommission`

A dead node cannot stream its own data to decommission. Cassandra provides dead-node removal and replacement workflows (e.g., `removenode` or replacement startup flags, depending on version).

**Never use planned `decommission` as recovery for a dead node**, and never run force-removal without verifying surviving replicas can restore the data.

### 18.6. Node Replacement and Duplicate Identity

Cassandra replacement semantics tie tightly to addresses, host IDs, tokens, and release-specific startup flags. Misconfigured flags or letting the old node unexpectedly come back online causes ownership/identity conflicts.

Some versions document flags like `replace_address_first_boot` or `replace_address`; **never copy flags across versions** without checking the release manual. In cloud/operator setups, use the supported orchestration API.

### 18.7. Schema Agreement

If nodes disagree on schema metadata, a query via one coordinator can differ from another. During join/remove, watch schema agreement and errors; avoid concurrent schema migrations until topology changes stabilize unless explicitly coordinated.

### 18.8. Anti-Entropy Repair and Tombstones

Cassandra uses anti-entropy repair to reconcile replicas. Key points:

- Replicas diverge due to downtime, timeouts, or hinted handoff gaps.
- Tombstone propagation must occur before relevant GC grace horizons expire.
- A node offline too long can hold stale data and resurrect deleted rows if repair/GC are mishandled.
- Repair consumes I/O and network bandwidth and must be scheduled carefully.

Do not rely solely on `COUNT(*)` per replica; Cassandra queries traverse coordinators/CLs rather than scanning raw SSTables per node directly.

### 18.9. Cleanup

Once token ranges move away, stale data left on former owners may require cleanup per procedure. Running `cleanup` consumes disk/compaction I/O; execute only once ownership and version guidance are clear. **Never run cleanup early** before new owners safely hold their copies.

### 18.10. Cassandra Post-Change Checks

- Ring membership, gossip, and token ownership.
- Per-DC RF and replica placement.
- Schema agreement.
- Streaming finished and queues drained.
- Repair/anti-entropy state per policy.
- Hinted handoff, mutation failures, and pending compactions.
- Coordinator latency and read/write CL success rates.
- Tombstone/TTL behavior and data access patterns.
- Disk headroom and large partitions / hot tokens.

## 19. Redis Cluster: Hash Slots, Masters, and Replicas

Redis Cluster partitions the keyspace into **16,384 hash slots**. Masters own slots; replicas follow a master for failover. Adding an instance does not automatically rebalance slots.

### 19.1. Distinct Roles

- **Master/primary**: owns a set of hash slots and handles writes for them.
- **Replica**: follows a primary and may be promoted under failover conditions.
- **Empty master**: joined the cluster yet owns zero slots; adds no key-serving capacity until resharded.
- **Standalone Redis**: lacks Redis Cluster hash-slot routing.

### 19.2. Adding a Primary Master

Workflow:

1. Provision a Redis instance with valid Cluster mode, security, and config.
2. Join the node via the official cluster join procedure.
3. Inspect `CLUSTER NODES`, `CLUSTER INFO`, `CLUSTER SLOTS`, or `CLUSTER SHARDS` per version.
4. Reshard/migrate hash slots from existing masters to the new master.
5. Watch `migrating`/`importing` slot states and key movement.
6. Verify client `MOVED`/`ASK` redirects and slot-map refreshes.
7. Confirm **all 16,384 hash slots have valid owners**, with none unassigned or duplicated.
8. Check balance by bytes, QPS, and hot slots—not slot count alone.
9. Assign replicas across failure domains appropriately.
10. Verify key counts, TTLs, and values across source/target safely.

Common inspection commands:

```text
CLUSTER INFO
CLUSTER NODES
CLUSTER SLOTS
CLUSTER SHARDS
```

An admin CLI such as `redis-cli --cluster reshard` assists slot migration. Never run it in production without a plan, state checks, and awareness of client/key impact.

### 19.3. Adding a Replica Does Not Transfer Slot Ownership

Adding a node as a replica **does not** make it the primary owner of slots. It improves redundancy/failover without automatically increasing write capacity for a hot primary.

### 19.4. Removing a Primary

Before removing a primary, migrate all its slots away or perform a controlled failover/role transition. Deleting a slot-owning primary abruptly breaks slot coverage and renders keys unavailable.

### 19.5. Removing a Replica

Verify remaining replicas, placement, and failover SLOs. Never strip the last replica from multiple masters in the same maintenance window when fault tolerance is required.

### 19.6. Planned Failover vs Crash

Redis Cluster supports failover per configuration to promote a replica. Promotion/replacement must account for replication state, lag, async replication risk, and topology epoch. Never treat master promotion as proof that every acknowledged write survived unless explicitly guaranteed.

### 19.7. Async Replication Can Lose Writes

Redis Cluster replication is normally asynchronous; recently acknowledged writes can be lost during failover under certain failure models. `WAIT` and related features have specific limits and do not turn Redis into strong consensus. Define your business contract before using Redis as an authoritative store.

### 19.8. Hash Tags and Multi-Key Commands

Keys such as:

```text
order:{O42}:status
order:{O42}:items
```

map to the same hash slot via hash tags. After topology changes, multi-key operations and Lua scripts still obey hash-slot and ACL rules. Test against a real Redis Cluster, not standalone Redis.

### 19.9. Redis Slot Migration and Data Verification

- Zero unassigned slots.
- Client redirects work properly.
- Target masters actually own the assigned slot ranges.
- Key, value, and TTL semantics match contract.
- Evictions/expirations are not confused with migration data loss.
- Replica lag and role recovery meet targets.
- ACL/TLS/clients succeed after endpoint updates.

## 20. Elasticsearch / OpenSearch: Allocation, Shard Replicas, and Index Health

In distributed search engines, node roles, primary/replica shards, and shard allocation determine which data is readable and writable.

### 20.1. Adding a Data Node

When a node joins, the shard allocator may redistribute shards per allocation, awareness, tier, and capacity settings. A node showing "joined" does not mean indices have finished rebalancing.

### 20.2. Health States

A `green` cluster typically reflects all primary and replica shards assigned (per engine/version), `yellow` indicates missing replica allocations, and `red` indicates unassigned primary shards. Yet **cluster color never proves business source/projection correctness**.

### 20.3. Removing a Node via Allocation Exclusion / Drain

A common strategy excludes the target node from shard allocation, waits for relocation and replica health, and then stops the node. Check exact APIs and version-specific settings in your deployment docs.

### 20.4. Replicas and Zero-Downtime Index Replacement

Rebuilding an index is different from replacing a node. If a search index has bad projection data, create a new index, backfill it, and swap the alias with a controlled cutover. Keep this separate from physical node swaps for easier verification and rollback.

### 20.5. Beware Unassigned Shards

Removing a node holding a primary shard with no valid replica can make documents temporarily or permanently unavailable. Always inspect allocation explain/health and snapshots before destructive actions.

### 20.6. Verification

- Shard allocation and relocation completion.
- Primary and replica counts.
- Zero unexpected unassigned shards.
- Index mappings, versions, and aliases.
- Search query accuracy, doc counts, and `sourceVersion`.
- Refresh lag and event/projector watermarks.
- TLS, auth, roles, and client transport.
- p99 query/indexing latency and segment/merge pressure.

## 21. DynamoDB and Managed NoSQL: No Direct Physical Node Add/Remove

DynamoDB is managed as a service: AWS handles internal physical partitions and replicas. Customers adjust:

- Provisioned/on-demand throughput or autoscaling.
- Table and secondary index structures.
- Global Table replica regions (if used).
- Table class, backups, and PITR.
- Hot partition-key access patterns.
- Per-API read/write consistency options.

### 21.1. "Add Node" Is Not a Customer API

Never write a runbook saying `ssh into DynamoDB node` or `nodetool decommission DynamoDB`. To scale throughput, evaluate capacity modes, partition key design, quotas, throttling metrics, and service options.

### 21.2. Global Tables Are Not Adding a Secondary in the Same AZ

Adding a region replica introduces multi-region replication with different semantics and conflict resolution than a single-region table. Understand MREC/MRSC capabilities and constraints for your service version/region/config rather than assuming global uniqueness or instant global consistency.

### 21.3. Table Backups and Restores

When scaling capacity or altering region replicas, rely on backups/PITR and data validation per service guarantees. Run positive and negative tests in a sandbox rather than trying to simulate physical node failures the provider does not expose.

### 21.4. Cloud-Managed Differs from Self-Managed

Even when a provider calls a service "fully managed," the customer still owns:

- Access patterns and hot shard keys.
- IAM, encryption, and data retention.
- Query and transaction semantics.
- CDC/Streams consumers.
- Backup and restore drills.
- Application-level idempotency.
- Latency, cost, and throttling SLOs.
- Data correctness and validation.

## 22. Consensus / Coordination Systems: etcd, ZooKeeper, and Raft-Based Stores

When a NoSQL cluster or coordination backend relies on majority consensus, **voting members** must be changed strictly through safe protocol transitions.

### 22.1. Adding a Voter Is Not Just Starting a Process

Membership changes may require a learner/non-voting stage, catch-up, and promotion so majority thresholds do not rise before the new node is ready. In etcd, `member add/remove` and learner semantics depend on version.

### 22.2. Never Edit Membership Metadata Outside the Protocol

Never edit config files across multiple nodes or copy state directories to "force" a new member into a cluster. Membership/election metadata is consensus-managed state governed by protocol rules.

### 22.3. A Brand-New Follower Does Not Immediately Add Safety

Until a follower receives sufficient committed log entries, it may not vote or serve per protocol rules; misconfigured quorum changes can reduce availability.

### 22.4. Replacing a Dead Node

If an old node cannot return, remove the dead member via the surviving quorum, add the new member, restore snapshots, or follow the exact documented recovery path. **Never reset cluster ID or spin up a "fresh cluster" from stale snapshots** without guarding against divergent histories.

### 22.5. Losing Quorum

Once majority is lost, normal membership operations fail. Recovery may require disaster restoration from snapshots and special procedures carrying data-loss risk; never grant casual permission to force-reset just to bring an API back up.

## 23. Comparison Table: Adding, Removing, and Replacing Nodes by System

| System | Distribution unit | Add node | Remove node | Replace failed node | Key post-checks |
|---|---|---|---|---|---|
| MongoDB replica set | Full dataset copy per replica | Add member + initial sync | Reconfigure membership | Rebuild/sync member + reconfig | Votes, replication lag, write concern |
| MongoDB sharded | Shards / key ranges | Add shard + balancer | Drain shard/chunks/metadata | Replace node inside shard RS | Shard routing/chunks + replica health |
| Cassandra | Token ranges / vnodes by RF | Bootstrap/stream | Decommission | Replacement/`removenode` per failure | Ring, schema agreement, repair, CL |
| Redis Cluster | 16,384 hash slots | Join + reshard or add replica | Move slots/role + forget per procedure | Failover/rejoin and resync | Slot coverage, redirects, replica lag |
| Elasticsearch/OpenSearch | Primary/replica index shards | Allocation/rebalance | Shard relocation/drain | Replica recovery/reallocation | Assigned shards, health, index correctness |
| DynamoDB managed | Service-managed physical partitions | Adjust capacity/model/regions | No physical host ops | Provider-managed | Throttling, key spread, table/replica semantics |
| etcd / consensus | Replicated state machine / votes | Learner/member add | Membership remove | Member recovery/re-add | Majority, commit index, log catch-up |

### 23.1. No Single Universal Command

You cannot write a generic `cluster.addNode(host)` script and expect data correctness across every NoSQL engine. Control-plane APIs, quorum semantics, and ownership transfers differ fundamentally.

### 23.2. Reading Version-Exact Docs Is a Core Skill

Even within MongoDB, Cassandra, or Redis, commands and behaviors shift across major versions and managed operators. Every runbook must record engine version, deployment topology, official APIs, and destructive-command guards.

## 24. "Cluster Healthy" and "Data Correct" Are Two Different Things

After a node change, observe three outcome layers:

1. **Infrastructure:** node processes, disks, network, and cluster membership run.
2. **Database protocol:** replica placement, leader elections, routing, transactions, and contracted reads/writes work.
3. **Business / data:** all expected records remain accessible, revisions never regress, deletions stay enforced, and invariants hold.

Layer 1 is necessary for many operations, yet insufficient for layers 2 and 3.

### 24.1. Post-Change Verification Matrix

| What to prove | Required data / evidence |
|---|---|
| New node joined cleanly | Membership, role, ID, and zone from authoritative cluster metadata |
| No range lacks an owner | Ownership manifest by shard, token, or slot |
| Required copies present | Replica state, RF, placement, and lag |
| Routing accurate | Client routes and queries succeed across all representative ranges |
| No lost records | Counts, manifests, and checksums at the same snapshot or watermark |
| No duplicate entities | Unique business keys, ID manifests, target dedup guards |
| No resurrected deletes | Tombstone/deletion ledgers and version checks |
| No regressed versions | Source vs target revision comparisons |
| No lost ACKed commits | Operation ledgers, checkpoints, and transaction semantics |
| CDC unbroken | Source positions, resume checkpoints, and gap detection |
| Indexes and queries sound | Index definitions, query plans, and result sets |
| API meets SLOs | p95/p99, error rates, and throttle rates post-stabilization |
| Survives next fault | Failure-domain-aware replica placement and recovery state |
| Still recoverable | Valid backups/PITR and restore drills |
| No data exposure | Auth, TLS, ACLs, KMS, and resource policies intact post-join |

### 24.2. "Present" Differs from "Complete"

A `GET order O42` query returning a record does not prove every order survived. An unchanged table-wide count does not prove **the exact same IDs** survived.

### 24.3. Data Changes While Checking

The cluster keeps accepting writes, so comparing before and after at arbitrary timestamps causes false positives. Proving integrity requires a **consistent cutoff, snapshot, high-water mark, event/commit position, or invariant logic accounting for concurrent writes**.

## 25. Count Checks: Fast, Yet Insufficient

A simple check:

```text
Before change: 10,000,000 orders
After change:  10,000,000 orders
```

Both numbers match, yet order A could be missing while order B is duplicated.

### 25.1. Why Counts Can Mislead

- Legitimate inserts/deletes occurred during the maintenance window.
- TTL expirations kept running.
- One replica is lagging.
- Queries lacked a consistent snapshot.
- Index counts differ from source counts.
- Approximate/estimated counts are not exact.
- Pagination/routing shifts caused scans to skip or double-read rows.
- Document key collisions or mismatched tenant scopes.

### 25.2. Bucketed Counts

Compare in buckets instead:

```text
tenant=t17, key_range=00-0f, status=ACTIVE, count=...
tenant=t17, key_range=10-1f, status=ACTIVE, count=...
...
```

Choose buckets by stable partition/key distribution or business-ID hash to localize faults. Avoid tying bucket definitions to fixed physical nodes when resharding moves owners.

### 25.3. Time-Bounded Counts

Express counts cleanly:

```text
count(orders WHERE commitVersion <= watermark W)
```

or use a consistent snapshot ID if supported by the engine. Not every DB exposes a global queryable commit version; others require snapshot/CDC/transactional snapshot protocols.

### 25.4. Exact Counts Can Be Expensive

Scanning hundreds of millions of rows spikes I/O and can hurt SLOs. Build incremental manifests, per-partition totals, off-peak checks, or statistically sound samples instead of running full scans at peak traffic.

### 25.5. When Are Counts Enough?

Counts catch gross discrepancies and verify coverage, yet never suffice as the **sole** acceptance gate for financial correctness, tenant isolation, deletions, or data consistency.

## 26. Verifying Record Identity and Revisions

A stronger check compares sets of stable IDs:

```text
source/order IDs at W = {O1, O2, O3}
target/order IDs at W = {O1, O2, O3}
```

Beyond IDs, compare:

```text
(id, tenantId, logicalRevision, deletedFlag, canonicalFields)
```

### 26.1. Missing, Extra, and Mismatched

Classify discrepancies:

- **MISSING:** present in source, absent in target.
- **EXTRA:** present in target, absent in source (possibly deletion or lag).
- **STALE:** target revision lower than source.
- **FUTURE/CONFLICT:** target revision higher or conflicting value needing investigation.
- **SCHEMA_MISMATCH:** same business fact encoded/decoded differently.
- **DUPLICATE:** duplicated business identity where uniqueness is required.
- **TOMBSTONE_MISMATCH:** deleted entity still readable at target.
- **UNKNOWN_CUTOFF:** incomparable due to missing snapshot/offset.

### 26.2. Revisions Must Carry Real Semantics

A newer `updatedAt` timestamp is untrustworthy under clock skew. Authority-issued CAS `revision` numbers or monotonic source sequences are far stronger guards against stale writes.

### 26.3. Aggregate IDs Need Tenant Scope

`O42` in Tenant A and `O42` in Tenant B may be two distinct records. Checking uniqueness on `orderId` alone can raise false alarms or expose cross-tenant data.

### 26.4. Per-Node Verification

Where the engine supports reading specific replicas via consistency/read-preference controls, you can compare copies for the same key and version. Never query nodes in unsupported ways that bypass coordinator/quorum semantics; design verifiers around official engine APIs.

## 27. Hashes / Checksums: Stronger Than Counts When Canonicalization Is Right

Suppose you must verify two record sets carry identical business values.

One approach computes:

\[
H=\operatorname{SHA256}(\text{canonical rows sorted by stable key})
\]

with each row structured as:

```text
tenantId | orderId | revision | deleted | amountMinor | currency
```

### 27.1. Canonicalization Must Be Explicit

The same business value can serialize differently:

```json
{ "a": 1, "b": 2 }
```

```json
{ "b": 2, "a": 1 }
```

Hashing raw JSON bytes for those two objects produces different digests despite identical semantics. Enforce:

- Fixed field ordering.
- Uniform UTF-8 encoding.
- Explicit null vs missing-field handling.
- Explicit numeric precision and signedness.
- Timestamps normalized to UTC and fixed units.
- Normalized enums, versions, and units.
- Sorted arrays **only when** element order is semantically meaningless.
- Contracted byte-array, collation, and Unicode normalization.
- Stable row sorting.

### 27.2. Never Concatenate Fields with Unescaped Delimiters

```text
("ab", "c")  -> ab|c
("a", "b|c") -> a|b|c
```

Unescaped delimiters allow collisions. Prefer length-prefixed encoding, canonical serialization, or per-field hashing with type and length markers.

### 27.3. Content Hash Plus Row Count

A bucket digest should record at least:

```json
{
  "bucket": "orders:hashprefix=0a",
  "count": 81243,
  "schemaVersion": 3,
  "snapshotId": "snap-..."
}
```

alongside digest bytes. On mismatch, drill down into smaller buckets and compare IDs/values. Matching cryptographic digests have negligible collision probability when implemented properly, yet **do not prove the snapshots or source semantics themselves were consistent**.

### 27.4. Do Not Compare Storage Internals as Business Data

Two nodes can store different compression blocks, SSTables, or storage pages while holding identical logical data. Raw disk-file hashes cannot replace logical record checksums unless explicitly defined by an engine repair tool.

### 27.5. SHA-256 Is a Tool, Not an Authority

If both source and target recorded the same wrong value, checksums still match. Business invariants, audit ledgers, and recovery evidence must be validated independently.

## 28. Merkle Trees and Anti-Entropy

At large scale, streaming every record over the network to compare is too costly. A **Merkle tree** hashes leaf data per range/bucket and hashes parent nodes from child hashes.

```text
                 Root H
             /            \
           H01            H23
          /   \          /    \
        H0    H1       H2      H3
      Range0 Range1   Range2  Range3
```

If roots differ, descend only differing branches to isolate mismatched ranges.

### 28.1. Conditions for Valid Comparison

Two Merkle trees are directly comparable only if they share:

- Identical key ranges / partitioning schemes.
- Identical canonicalization and hash algorithms.
- Identical snapshot / logical cutoff.
- Identical representation of deletions/tombstones.
- Identical dataset/tenant scope.

### 28.2. Cassandra Repair Is Not an Application Checksum

Engine anti-entropy/repair uses Merkle-like comparisons and streaming to sync replicas. That is an **engine-internal mechanism** with specific semantics—never build a custom Merkle script to patch raw SSTables manually.

### 28.3. Merkle Trees Do Not Solve Concurrent Writes Mid-Scan

If the source keeps mutating, branches can differ simply because leaves were read at different times. Use a consistent snapshot or a watermark/CDC reconciliation protocol.

### 28.4. Repair Risks

Repairs consume CPU, disk, and network; running full repairs simultaneously across all nodes of a degraded cluster can trigger a secondary outage. Schedule, throttle, and use official tools.

## 29. Snapshots and Watermarks: Comparing Mutating States

Suppose the API writes continuously while a node is added. Accurate comparison must define "data as of when?"

### 29.1. Consistent Snapshots

If the database supports point-in-time snapshot reads:

```text
Snapshot S at commit point W
Read all keys under S
Compute manifest M(S)
```

After the change, read the same logical state or reconstruct an equivalent view from backups/logs. Not all engines support cluster-wide or cross-database snapshots; work within your system's consistency guarantees.

### 29.2. Snapshot + CDC Catch-Up

A pattern for projection rebuilds or target checks:

```text
Source snapshot at watermark W
  -> Bulk copy state as-of W
  -> Replay CDC events after W
  -> Catch up to watermark W2
  -> Compare target to source at W2
```

Taking a snapshot unaligned with a consistent CDC start position risks dropping writes committed between "snapshot start" and "CDC start."

### 29.3. High-Water Marks Are Not Necessarily Timestamps

Prefer commit/log sequences or source positions where available. Server/app wall clocks fail to order concurrent transactions under clock skew or multi-region writes.

### 29.4. Multi-Partition Offsets

Kafka offset=100 in partition 1 is unrelated to offset=100 in partition 2. A multi-partition watermark is a **vector of source positions**—never collapse it into one meaningless scalar.

### 29.5. Freshness vs Completeness

A target can be complete up to offset `W` while lagging 5 minutes behind live source traffic. Two distinct dimensions:

- **Completeness:** zero missing events up to `W`.
- **Freshness:** how far `W` trails the current source head.

Post-change checks must verify both for read models and CDC pipelines.

## 30. Tombstones, TTL, and Preventing Deleted-Data Resurrection

A subtle failure mode occurs when a long-offline node rejoins or a replica is restored from an old snapshot.

### 30.1. Timeline

```text
T0: Record O42 exists, version 10.
T1: Delete O42, tombstone/version 11.
T2: Node B is offline, misses deletion.
T3: Tombstone is purged per retention/compaction.
T4: Node B returns holding O42 version 10.
T5: Faulty reconciliation/repair treats old O42 as valid and resurrects it.
```

Exact mechanics depend on storage engines and deletion semantics. Cassandra tombstone GC and anti-entropy require precise policies, while MongoDB oplogs/change streams behave differently—yet **stale sources resurrecting deleted data** is a universal risk to guard against.

### 30.2. TTL Does Not Always Delete Physically Right Away

Many engines apply logical expiry followed by background cleanup; a record becomes logically expired before disk blocks are reclaimed. Post-change counts or backup sizes may shift from normal TTL expiry rather than migration loss.

### 30.3. Deletion Ledgers

For strict deletion/privacy requirements, maintain a ledger:

```json
{
  "entityId": "O42",
  "generation": 3,
  "deleteVersion": 11,
  "deletedAt": "2026-11-14T10:00:00Z",
  "reasonClass": "PRIVACY_DELETION"
}
```

Protect the ledger with adequate retention. During backup replays or node replacements, consult the ledger before serving data—never treat an old snapshot as authoritative over a recorded deletion.

### 30.4. Identity Reuse

Reusing `O42` for a new entity with version reset to 1 may be blocked by tombstone version 11. Use generation/incarnation IDs or non-reuse policies rather than unscoped version numbers.

### 30.5. Testing Deletions Matters Just as Much as Inserts

After node changes, verify:

- Soft deletes stay hidden.
- Hard deletes/tombstones do not resurrect.
- TTLs do not silently reset outside contract.
- Replayed old events are rejected by version guards.
- Search/read caches no longer serve deleted items.
- Backup restores apply suppression rules.

## 31. Logical Data Can Be Right While Indexes and Queries Fail

After resharding or rebalancing, verify every read API the application relies on.

### 31.1. Primary Data vs Secondary Indexes

A record may exist by primary key while queries by `customerId`, `status`, or full-text search miss it because:

- Secondary index builds have not finished.
- Index metadata is out of sync.
- The query planner falls back to a scan that times out.
- The search projector is lagging.
- Unique constraint migrations were misapplied.
- Cursors/routing had bugs mid-shard move.

### 31.2. Queries to Test

- Point lookups by partition/business key.
- Range queries and paginated scans.
- Secondary index queries.
- Aggregations/reports with explicit cutoffs.
- Multi-key/batch operations if supported.
- Conditional/CAS writes.
- Production transaction paths.
- Deletes and recreates.
- Queries issued from every AZ and client pool where routing differs.

### 31.3. Never Compare Raw `explain` Strings Fragilely Across Versions

Execution plan formats evolve across upgrades. Check meaningful properties—index usage, docs examined, shard targeting, and latency—instead of demanding byte-for-byte plan string equality.

### 31.4. Hot Partitions

A shard balanced by byte size can still saturate on QPS. Inspect hottest keys, token ranges, and tenant classes via metrics—never declare balance achieved solely from even disk usage.

### 31.5. Queries Using Different Read Preferences / Consistency Levels

If the API reads with majority while a verifier reads a stale secondary with `local`, discrepancies reflect read semantics rather than data loss. Match read semantics to the test and know each option's limits.

## 32. CDC, Outbox, and Event Consumers After Topology Changes

Topology changes can affect source positions/resume tokens, node endpoints, connector leases, and broker streams.

### 32.1. A Typical Pipeline

```mermaid
flowchart LR
  S["NoSQL source"] --> C["CDC/Outbox connector"]
  C --> B["Kafka/Stream"]
  B --> P["Java projector"]
  P --> R["Search/Read model"]
```

If the old node held the change-stream connection and is removed, the connector must reconnect and resume from a valid token/offset—never skip ahead to "now" if zero event loss is required.

### 32.2. Checkpoints to Preserve

- Source commit/log position.
- CDC resume token/offset.
- Broker topic-partition offsets.
- Consumer group offsets.
- Sink applied `sourceVersion`/operation ID.
- DLQ/quarantine positions.
- Delete/tombstone tracking.

### 32.3. Common Failures

- Resume tokens expiring past retention.
- Connectors re-reading snapshots and emitting duplicate events.
- Consumer redeliveries causing double-counts.
- Changing shard keys reordering events.
- Stopping an old node before change-stream/log entries replicated safely elsewhere.
- Deletion events falling outside the replay window.
- Source node addresses hard-coded in connectors.

### 32.4. Do Not Watch Only Consumer Lag

Lag dropping to zero can mean the connector **skipped a segment of events**. Reconcile source state/manifests against targets and detect missing source positions; `lag=0` never proves completeness.

### 32.5. Restores/Replacements Shift History Boundaries

If the source is restored from an older snapshot, CDC may need a fresh bootstrap or different resume semantics. Never blindly reattach old consumers when cluster identity, collection UUIDs, or stream timelines changed. Maintain a connector runbook and gap-free rebuild plan.

## 33. Business Invariants After Changes

A cluster with matching record counts can still violate business contracts via bad updates or concurrent state overwrites.

### 33.1. Inventory

\[
available = initial + validRestocks - confirmedReservations + validReleases
\]

and for non-negative inventory:

\[
available\ge0
\]

Depending on domain, enforce invariants via conditional writes/transactions, not only post-change audits.

### 33.2. Idempotency

For an `operationId`:

```text
same logical command -> at most one committed business effect
```

After failover/retries, a timed-out request may already have committed. If the client resends the same operation ID, the ledger must return the prior outcome or reconcile—never create a duplicate order or charge.

### 33.3. Per-Tenant Unique Keys

`(tenantId, orderId)` must be unique. Shard migrations can expose flawed assumptions about global uniqueness, shard-key/index constraints, or duplicate business IDs.

### 33.4. Revisions Must Never Regress

A projection receiving event v17 after already applying v19 must reject the stale event or merge per protocol. Node replacements or consumer redeliveries must never overwrite newer revisions with older ones.

### 33.5. Source and Target Are Not Equal Authorities

If a search index disagrees with the source DB, never pick whichever has a newer `lastUpdated` timestamp when the source is authoritative. Verify state against the true authority using version/transaction semantics.

### 33.6. Audit Trails and Business Outcomes

If a transaction returned `SUCCESS` to a customer, post-change validation should find the matching authoritative state or flag an investigated discrepancy. Never trust API logs alone, as logs can drop entries or record "attempt started" rather than "committed."

## 34. Stratified Sampling and Key-Range Probes

When full scans are too costly, combine **risk-based sampling** with exact invariant checks on critical data.

### 34.1. Never Just Pick 100 Random IDs

100 random rows out of 100 million will rarely hit a small missing range. Instead:

- Sample across **every shard/token/slot range** holding data.
- Cover every AZ/rack/replica placement class.
- Cover both hot and cold partitions.
- Cover tenant and data-size buckets.
- Cover newly moved, unmoved, and boundary keys.
- Cover old and new schema versions.
- Cover recently created, updated, and deleted records.
- Cover long-TTL and near-expiry records.
- Cover transactional and conditional-write paths.

### 34.2. Samples Must Hit the Source of Truth

If both before and after samples hit the same stale proxy cache, they can match without proving server data survived. Use authoritative read paths or validated snapshots with explicit consistency.

### 34.3. Sentinel Records

Seed **synthetic canary data** across test ranges/slots/tenants with known expected values and revisions. After migration, test reads, conditional updates, and deletes. Never use PII or trigger real payments/emails in canaries.

### 34.4. State Confidence Honestly

A passing sample proves only "no defects found in the sample"—not zero data loss across the cluster. Critical invariants still require exact ledger reconciliation or strong engine guarantees plus targeted checks.

## 35. Java: Checksum Verification for Ordered Logical Data

Java 17 example computing a digest over `OrderRecord` rows **read at the same snapshot/cutoff**, **sorted by identical stable key order**, and **within the same scope**.

### 35.1. Verification DTO

```java
public record OrderRecord(
    String tenantId,
    String orderId,
    long revision,
    boolean deleted,
    long amountMinor,
    String currency
) {}
```

Illustrative data only; omit emails, phone numbers, and PII from verifiers unless strictly required.

### 35.2. Length-Prefixed Hashing to Prevent Delimiter Collisions

```java
import java.io.ByteArrayOutputStream;
import java.io.DataOutputStream;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.Iterator;
import java.util.HexFormat;
import java.util.Objects;

public final class OrderDigest {
    private OrderDigest() {}

    public record Result(long count, String sha256) {}

    public static Result compute(
            Iterator<OrderRecord> sortedRows) {
        Objects.requireNonNull(sortedRows, "sortedRows");

        MessageDigest sha;
        try {
            sha = MessageDigest.getInstance("SHA-256");
        } catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException(e);
        }

        String previousKey = null;
        long count = 0L;

        while (sortedRows.hasNext()) {
            OrderRecord row = sortedRows.next();
            String key = keyOf(row);

            if (previousKey != null &&
                previousKey.compareTo(key) >= 0) {
                throw new IllegalArgumentException(
                    "Rows must have unique, strictly sorted keys"
                );
            }

            sha.update(encodeRow(row));
            previousKey = key;
            count++;
        }

        return new Result(count,
            HexFormat.of().formatHex(sha.digest()));
    }

    private static String keyOf(OrderRecord row) {
        Objects.requireNonNull(row);
        return Objects.requireNonNull(row.tenantId())
            + "\u0000"
            + Objects.requireNonNull(row.orderId());
    }

    private static byte[] encodeRow(OrderRecord row) {
        try {
            ByteArrayOutputStream bytes =
                new ByteArrayOutputStream();
            DataOutputStream out =
                new DataOutputStream(bytes);

            writeString(out, row.tenantId());
            writeString(out, row.orderId());
            out.writeLong(row.revision());
            out.writeBoolean(row.deleted());
            out.writeLong(row.amountMinor());
            writeString(out, row.currency());
            out.flush();

            return bytes.toByteArray();
        } catch (java.io.IOException impossible) {
            throw new IllegalStateException(impossible);
        }
    }

    private static void writeString(
            DataOutputStream out, String text)
            throws java.io.IOException {
        if (text == null) {
            out.writeInt(-1);
        } else {
            byte[] value = text.getBytes(
                StandardCharsets.UTF_8);
            out.writeInt(value.length);
            out.write(value);
        }
    }
}
```

### 35.3. Explanation

- `DataOutputStream` writes numbers in fixed big-endian format.
- Nullable strings are distinguished via `length = -1`.
- Key ordering must use a rule **compatible with the comparator backing the iterator**.
- Any change to a tracked business field changes the digest.
- `Result` returns both count and SHA-256 to localize mismatches.
- Avoids loading the entire dataset into memory when `Iterator` streams via proper cursor/pagination.

### 35.4. Warning on Comparators and Keys

`keyOf` uses a NUL separator to validate ordering in this example. If IDs can contain NUL, or DB collation differs from Java UTF-16 comparison, order checks can fail. In production, use a **canonical composite-key encoding** and comparator matching your DB scan order. Never treat this snippet as a universal key format.

### 35.5. Critical Warning on Snapshots

Two calls to `compute` can return different digests if they read at different instants. This hash utility **does not create a consistent snapshot**; callers must supply cursors sharing the same business scope and consistent watermark/snapshot, or compare snapshots plus replayed logs.

### 35.6. Warning on Deletes

If deleted rows are omitted by the cursor, the hash only protects the currently visible set. Guard against resurrection with separate tombstone and deletion-ledger checks.

### 35.7. Do Not Use This to Mutate the Database

This code only computes digests. On mismatch, investigate source authority, timing, and key ranges, then use a controlled repair protocol. Never blindly copy rows from one side to another based solely on a digest mismatch.

## 36. Drill-Down Procedure on Checksum Mismatch

A playbook:

```text
root checksum mismatch
  -> compare bucket hashes
  -> identify mismatched buckets
  -> compare stable IDs and revisions
  -> classify missing/extra/stale/deleted
  -> verify snapshot/cutoff equality
  -> inspect source and target logs/CDC
  -> create findings, not blind writes
  -> approved targeted repair/rebuild
  -> reverify postconditions
```

### 36.1. Never Repair the Source from a Stale Replica

A lagging replica may simply lack newer records rather than being corrupted. Using it as authority to "delete" newer rows on other replicas destroys valid data.

### 36.2. Do Not Assume Every Mismatch Is a Data-Movement Bug

Differences can stem from:

- Legitimate concurrent writes.
- Background TTL expiration.
- Replica lag.
- Differing read preferences.
- Mismatched projection schemas.
- Differing query filters or tenant scopes.
- Different canonicalization or hash versions.
- CDC lag or missing events.
- Privacy-policy deletions.

Classify the discrepancy before executing any repair.

### 36.3. Scope When Repairing

Apply repairs only to verified entities/ranges using `sourceVersion`/`targetVersion` CAS, max record bounds, rate limits, approvals, and auditing. Never jump to "full reimport and overwrite" without evaluating impact on newer writes.

## 37. Performance, Replication, and Client SLOs During Maintenance Windows

Data can remain intact while a migration causes downtime beyond SLO. Monitor continuously over time:

- API success/error rates.
- Client p50/p95/p99.
- Per-operation database read/write latency.
- Timeouts, throttling, and retries.
- Open connections and connection pool wait.
- CPU, memory, and disk used/free.
- Disk read/write latency and compaction/write amplification.
- Network throughput and packet loss.
- Background streaming/relocation bytes and ETA.
- Replica lag and under-replicated ranges.
- Leader elections and reconfig events.
- CDC consumer lag, DLQ, and outbox backlogs.
- Hot partition/slot/shard skew.
- Node restart/crash/OOM rates.

### 37.1. Separate Foreground from Background Throughput

A rebalance tool may boast 300 MB/s and "finishing fast" while API p99 quadruples. Throttle background movement to protect foreground service targets.

### 37.2. Validate Under Representative Load

A change completed at 03:00 has not yet survived peak hours. Evaluate post-change stability across at least one representative workload window or safe synthetic load test.

### 37.3. Alerts Must Drive Decisions

Agree on explicit thresholds:

```text
if write error rate exceeds change budget:
    PAUSE migration and investigate

if replication lag exceeds retention safety budget:
    STOP risky removal steps

if disk headroom falls below minimum:
    STOP streaming/scale-in, recover capacity

if data invariant violation observed:
    ABORT cutover, block unsafe writes if required
```

These are pseudo-rules, not fixed thresholds for every system. Some platforms have distinct rollback semantics requiring **forward recovery** rather than reversal.

## 38. Security and Node Identity After Changes

A new node must be an **authorized** cluster member, not merely TCP-reachable. Where supported, verify mTLS, certificate/hostname verification, node/cluster IDs, rack/AZ labels, workload identities, KMS grants, and firewalls/private endpoints.

- Never clone the data directory/identity of a live node to run two in parallel.
- Never disable TLS verification to "bootstrap faster."
- Never copy admin secrets into application runtime configs.
- Never let a retired old node rejoin with stale identities/keys.
- After decommission, enforce disk/data sanitization, secret/cert revocation, and cloud inventory cleanup per policy.
- Never let sensitive data migrate into unauthorized regions, AZs, or accounts.
- Use operator/JIT admin roles only during maintenance windows and log change IDs, node roles, commands, approvals, and outcomes.

### 38.1. Security Is Part of Post-Change Readiness

A node can hold complete data yet fail client reads—or worse, allow unauthorized access—due to misconfigured TLS, auth, or KMS. Test both positive and negative access paths, running destructive permission tests only in sandboxes.

### 38.2. Decommissioned Nodes Can Still Hold Data on Disk

Dropping cluster membership does not automatically wipe physical disks, snapshots, or volumes. Enforce secure wipe/crypto erasure, backup retention rules, and access controls on lingering storage.

## 39. Pre-Production Fault Injection

A cluster behaving well on calm days does not prove safety when faults hit **during** node add, remove, or replacement.

| Fault scenario | Expected behavior to verify |
|---|---|
| New node restarts mid-initial-sync | Resumes/rebuilds safely per protocol |
| Network drops during streaming | Source data is not deleted prematurely |
| Target disk fills | Migration halts safely; source retains ownership |
| Replica lag during cutover | Read consistency / serving gates hold |
| Primary election during client retries | Unknown-commit resolution and idempotency hold |
| CDC connector restarts | Resumes without gaps; redelivery avoids double-counting |
| Redis slot move interrupted | Slot migration/redirects recover without key loss |
| Cassandra decommission interrupted | Membership/streaming/repair handled cleanly per state |
| Old node returns after replacement | No duplicate ownership or split-brain |
| An AZ fails during rebalance | Fault tolerance stays within change risk bounds |
| TLS/KMS denied | System never silently bypasses security |
| Backup restore test | RPO/RTO, keys, schemas, and identities suffice |
| Scanning active mutating source | Verifier distinguishes snapshot skew from data loss |

### 39.1. Safety Testing Is Not Just Testing 2xx Responses

If lost quorum causes the system to reject writes without committing conflicting histories, that is the right behavior. Outcomes must match the consistency contract rather than forcing every request to return 200.

### 39.2. Never Run Ad-Hoc Chaos in Production

Use multi-node staging with matching RF, zones, and drivers, synthetic data, and safety guards. Process restarts do not simulate disk loss, network partitions, or identity collisions; inject faults matching real risks.

## 40. Diagnosing Common Post-Change Incidents

### 40.1. New Node Is UP Yet One Query Range Misses Data

Inspect token/slot/chunk ownership, streaming/initial sync, replica lag, driver routing/read preference, and indexes; then compare stable IDs/revisions at a consistent cutoff. Never copy data haphazardly from a stale replica into an authoritative source.

### 40.2. Removing a Node Spikes Disk / CPU on Surviving Nodes

Capacity may have been underestimated, background repair/compaction may be running, or hot tokens concentrated on one node. Pause stoppable steps per protocol, lower movement concurrency, and add capacity—never proceed to remove the next node.

### 40.3. MongoDB Election Loops After Voting Changes

Inspect voting config/majority thresholds, network, priorities, lag, and node eligibility. Never run independent force-reconfigs across multiple members without a supported recovery plan.

### 40.4. Cassandra Lag / Hinted Handoff Persists After Decommission

Inspect schema agreement, pending compactions, repair progress, token ranges, and CQL consistency errors. Never launch cluster-wide cleanup/repair simultaneously when disk I/O is saturated.

### 40.5. Redis Cluster Loses Slot Coverage

Inspect `CLUSTER INFO/NODES/SLOTS/SHARDS`, master owners, `importing`/`migrating` states, epochs, and client `MOVED`/`ASK` support. Never assign the same slot to arbitrary masters just to turn a dashboard green.

### 40.6. Search Cluster Green Yet Projection Missing Documents

Separate shard allocation from business correctness: inspect source of truth, index aliases, projector offsets, refresh lag, `sourceVersion`, and tombstones. Green never proves data completeness.

### 40.7. Deleted Records Reappear

Inspect restore snapshot age, stale replicas, tombstones/TTL, deletion ledgers, and replay ordering. Suppression may need restoration before allowing reads.

### 40.8. Database Healthy Yet Java API Times Out

Investigate driver topology discovery, stale hostnames, TLS/DNS, connection pool waits, primary selection, retries, and routing. Never mask the failure by blindly raising timeouts.

### 40.9. Reports Double-Count Revenue

Connectors may replay events across node transitions while consumer deduplication is weak or mints new event IDs. Reconcile against operation ledgers, source positions, and versions. Never overwrite source records based on guesses from reports.

## 41. Rollback, Pause, and Forward Recovery

| State | Candidate strategy | Risks |
|---|---|---|
| New node provisioned, not yet joined | Cancel provisioning | Cleanup secrets/resources |
| Joined, no ownership yet | Leave/remove per protocol | Membership metadata consistency |
| Streaming / moving ranges | Pause/resume/rollback per engine | Dangling copies, in-flight writes |
| Cut over and accepting new writes | Usually reverse migration or forward recovery | Old snapshots lose committed writes |

### 41.1. Undoing Topology Is Not Undoing Business State

If you cut over at version 100 and then commit versions 101 and 102, restoring a v100 snapshot wipes out confirmed writes. True rollback must account for source/target ownership, log/CDC catch-up, live client routing, and operation ledgers.

### 41.2. Never Force-Remove Just Because the Maintenance Window Ended

Force removal can strip a node from metadata before surviving replicas hold enough data. Once quorum or source authority is endangered, invoke DR procedures and approvals—never hit force just to "finish the change."

### 41.3. Decision Criteria

Preserve baselines, current membership/ownership, business health, data manifests, backups/PITR, and risk of continuing. **Pausing in a safe intermediate state and continuing later** is often wiser than attempting to reverse an irreversible step.

## 42. Runbook: Adding a Node

### Preparation

- [ ] Backups and restore evidence are valid.
- [ ] Cluster/driver versions are compatible; no unexplained errors exist.
- [ ] Capacity, IOPS, network, and RF/quorum/failure-domain headroom suffice.
- [ ] Node identity, TLS, KMS, clock sync, and rack/AZ labels are ready.
- [ ] Manifests/watermarks, query baselines, and business invariants are recorded.
- [ ] Change owner, approvals, stop conditions, and incident contacts are clear.

### Execution

1. Provision the node in the right environment.
2. Verify identity, version, and cluster ID.
3. Join via the supported membership operation.
4. Monitor initial sync, streaming, and replication.
5. Rebalance ranges/chunks/slots per engine rules.
6. Block promotions and read routing until readiness gates pass.
7. Verify replicas/owners/placements, membership, and client routing.
8. Compare stable IDs, digests/revisions, and deletions at a cutoff.
9. Verify CDC resume, lag, and reporting invariants.
10. Observe SLOs post-stabilization and update inventory/audits.

## 43. Runbook: Removing a Node

1. Select the target node and map its leadership, votes, replicas, slots, and tokens.
2. Prove post-removal capacity and fault tolerance remain sufficient.
3. Drain traffic and leadership per engine rules.
4. Transfer shard/slot/token ownership while maintaining valid replicas.
5. Monitor data movement, under-replication, queues, and latency.
6. Verify records, revisions, tombstones, and CDC completeness.
7. Decommission/remove membership only when permitted by the engine.
8. Confirm zero stale client or slot references and healthy cluster state.
9. Revoke secrets/certs, sanitize disks, and update audits/inventory.
10. Do not remove the next node before full stabilization.

## 44. Runbook: Replacing a Failed Node

1. Distinguish true process/disk failure from a network partition.
2. Record old node ID, data roles, votes, and recovery options.
3. Confirm ACKed data has sufficient surviving replicas, logs, or backups to rebuild.
4. Isolate/fence the old node per identity/fencing procedures.
5. Provision the replacement with the right cluster, rack/AZ, version, and auth.
6. Run the engine's standard node replacement, rebuild, or removal API.
7. Monitor streaming, catch-up, repair, quorum, and driver errors.
8. Verify data manifests, `sourceVersion`, tombstones, and business invariants.
9. Confirm RF/fault tolerance, latency, and CDC recovered.
10. Retire old credentials/identities and write a postmortem.

**Never assume** the old node is permanently dead just because monitoring lost contact; if it returns, the protocol must block duplicate owners. When no trustworthy surviving replica exists, node replacement alone cannot recover lost writes—invoke backups/PITR and data-impact notification policies.

## 45. Pre- and Post-Change Testing Matrix

Every valid test report states **which environment**, **which property**, and **the limits** of its conclusions.

| Test | Unit / single-node | Multi-node staging | Post-change production |
|---|---|---|---|
| Encode/decode and point lookups | Yes | Yes | Smoke |
| Unique key / CAS | Real engine | Yes | Sampled |
| Initial sync and node join | Insufficient | Primary | Observe state |
| Quorum/election on node loss | Insufficient | Primary | Never inject faults while degraded |
| Cassandra range streaming/repair | Insufficient | Matching RF/CL | Monitor |
| Redis Cluster slot migration | Standalone insufficient | Proper Cluster | Slot coverage |
| MongoDB sharded chunk movement | Insufficient | Sharded cluster | Balancer/routing |
| Elasticsearch shard allocation | Insufficient | Replica shard topology | Health + queries |
| Delete/tombstone resurrection | Partial unit guards | Replay/fault tests | Ledger/checks |
| CDC connector reconnect / no-gap | Mocks insufficient | Real source/connector | Watermarks |
| Snapshot/checksum logic | Unit functions | Consistent snapshot | Bucket manifest |
| Unknown commit / idempotency | Protocol unit tests | Fault injection | Ledger reconcile |
| TLS/ACL/KMS post-join | No | Secure staging | Verify config |
| Backup/restore | Isolated logic | Sandbox restore | Evidence |
| Hot partition / capacity | Small dataset insufficient | Load/scale rehearsal | p99/throughput |

### 45.1. Untested Is Not Passed

If CI runs only a single container, it cannot claim the suite proved production leader failover, quorum, or shard rebalancing. Report blocked/skipped coverage honestly and build appropriate test environments.

### 45.2. Acceptance Requires Both Metrics and Correctness

A migration with zero exceptions that pushes p99 from 100 ms to 5 s is an availability failure. A migration keeping p99 flat while dropping tombstones is a safety/correctness failure. Both require acceptance gates.

### 45.3. Post-Change Testing Must Never Break the Cluster

Never kill another replica in production right after losing redundancy just to "prove fault tolerance." Rely on verified topology state and staging fault drills, or schedule dedicated chaos exercises once stabilized.

## 46. Practice Exercises

### Exercise 1 — Distinguishing Operations

A 5-node cluster faces three situations: storage nearing full, one node with a failed disk, and a cost goal to drop one node.

**Task:** assign add/decommission/replace, along with differing preconditions and rollback options.

### Exercise 2 — Majority

Compute majority for 3, 4, 5, and 6 voting members. Explain why adding a fourth voter can raise the quorum threshold before improving fault tolerance.

### Exercise 3 — Failure Domains

An RF=3 partition has all three replicas in the same AZ.

**Task:** propose a corrected placement and an acceptance test proving single-AZ survival per target.

### Exercise 4 — Scale-In Capacity

24 TB physical replicated data sits across four nodes with 7 TB usable each.

**Task:** analyze removing one node alongside streaming, compaction, and log headroom.

### Exercise 5 — Bandwidth

1.5 TB must transfer at 150 MB/s. Compute the ideal minimum duration and list real-world reasons it takes longer.

### Exercise 6 — MongoDB Replica Set

A set has three voting data members and needs an additional secondary.

**Task:** plan `rs.add`, initial sync, write concern, voting/elections, read preference, and readiness.

### Exercise 7 — Arbiter

Someone proposes replacing a failed secondary with an arbiter.

**Task:** explain why an arbiter does not replace a data-bearing replica, and when election availability differs from durability.

### Exercise 8 — MongoDB Shards

An app has a collection bottlenecking writes on one primary.

**Task:** contrast adding a secondary vs adding a shard; select a shard key from access patterns rather than node counts.

### Exercise 9 — Draining a Shard

A shard still holds chunks and database primary ownership.

**Task:** explain why the host cannot be shut down immediately, and list everything to verify before removal.

### Exercise 10 — Cassandra Bootstrap

A node reports `UN`, yet streaming queues remain non-empty.

**Task:** define acceptance gates for token ownership, schema agreement, CL availability, and data checks.

### Exercise 11 — Cassandra RF / CL

RF=3 with `LOCAL_QUORUM`. During replacement, another node loses network connectivity.

**Task:** analyze read/write rejection risk across token ranges and the dangers of switching CL to `ONE`.

### Exercise 12 — Dead Cassandra Node

A node loses its disk and cannot stream or decommission itself.

**Task:** distinguish `decommission`, `removenode`, and version-specific replacement; what must be verified about surviving copies?

### Exercise 13 — Tombstones

An offline replica misses a delete and returns after tombstone retention expires.

**Task:** describe resurrection risk and the roles of repair and deletion ledgers.

### Exercise 14 — Redis Cluster

An empty master joins a 3-master Redis Cluster.

**Task:** explain why throughput does not automatically rise; plan resharding and verification of all 16,384 slots.

### Exercise 15 — Redis Failover

A master ACKs a write and crashes before the replica receives the update.

**Task:** analyze async replication, lost-write risk, and Redis limits as an authoritative store.

### Exercise 16 — Green Search Engine

An OpenSearch cluster reports green yet queries miss 10% of records after a node change.

**Task:** prove the gap between shard allocation and projection correctness.

### Exercise 17 — Managed DynamoDB

Someone suggests launching an EC2 instance to add a "DynamoDB node."

**Task:** rewrite the runbook into a capacity/index/partition-key/region-replica plan fitting a managed service.

### Exercise 18 — Matching Counts Yet Wrong Data

Before and after both count 1,000,000 records, yet O42 vanished and another record duplicated.

**Task:** design ID manifests, revision/digest buckets, and a reconciliation procedure.

### Exercise 19 — Skewed Snapshot Timestamps

A verifier reads source at 10:00 and target at 10:05 while writes continue.

**Task:** explain false checksum mismatches and design same-cutoff or snapshot+CDC verification.

### Exercise 20 — Merkle Trees

A 16-bucket dataset differs only in bucket 7.

**Task:** show how a Merkle tree isolates it and state required canonicalization/cutoff preconditions.

### Exercise 21 — Canonical Hashing

Two JSON objects share identical fields in different order.

**Task:** specify canonical encoding, null vs missing fields, currency, timestamps, and array ordering.

### Exercise 22 — Java Verifier

Run `OrderDigest` from the lesson across 3 records from two sources. Mutate revision or currency.

**Task:** explain why the digest changes, and state sorted-key, consistent-snapshot, and deletion-handling requirements.

### Exercise 23 — Adding a Node to a Full Cluster

A cluster sits at 95% disk, and the team wants to add a node to rescue it.

**Task:** evaluate bootstrap scratch-space/compaction risks and propose a safe recovery plan.

### Exercise 24 — Lost ACK

The primary changes right as a command commits; the Java client times out.

**Task:** design a stable operation ID and status lookup preventing duplicate side effects.

### Exercise 25 — CDC Gap

A connector reconnects after its resume token expired.

**Task:** design snapshot+CDC recovery preserving event IDs and detecting gaps instead of jumping to "now."

### Exercise 26 — Privacy Deletions

An older backup contains records that were legally deleted.

**Task:** design deletion-ledger/tombstone replay prior to serving cutover.

### Exercise 27 — Tenant Isolation

Two tenants both have `orderId=O42`, and a shard-key migration alters key format.

**Task:** verify composite IDs, authorization, and zero cross-tenant overwrites.

### Exercise 28 — Fault Injection

Design network split, disk loss, and stale-identity rejoin scenarios during node replacement.

**Task:** separate expected safety vs availability outcomes and specify the required staging setup.

### Exercise 29 — Post-Cutover Rollback

A shard accepted writes v101/v102 while the old backup only holds v100.

**Task:** explain why overwriting from the backup fails, and outline safe reverse migration / forward recovery.

### Exercise 30 — Full Runbook

A Java application uses MongoDB as source, Redis Cluster as cache, Cassandra as read model, and Kafka CDC.

**Task:** build a change plan to replace a failed Cassandra node covering baseline, IAM/TLS, cluster procedures, business correctness, CDC offsets, p99 SLO, stop conditions, incident escalation, and post-change audit.

## 47. NoSQL Cluster Operations Checklist

### Before the Operation

- [ ] Correct engine, version, and deployment model identified?
- [ ] Add, remove, and replace distinguished clearly?
- [ ] Node IDs, roles, membership, and ownership mapped?
- [ ] RF, CL, voting/majority, and failure domains verified?
- [ ] Impact of any new voter on quorum threshold checked?
- [ ] Capacity, disk, I/O, network, and temporary headroom sufficient?
- [ ] Backups/PITR and restore drills valid?
- [ ] No unexplained replication, repair, or data issues pending?
- [ ] Source/target watermarks and dataset baselines recorded?
- [ ] Business invariants and critical IDs/canaries defined?
- [ ] TLS, auth, KMS, secrets, networking, and regions verified?
- [ ] Java driver routing and topology discovery configured properly?
- [ ] Change owner, approvals, stop criteria, and recovery plan clear?

### Adding a Node

- [ ] New node has a distinct identity and joined the right cluster?
- [ ] Version, role, zone, seeds, and config match?
- [ ] Streaming, initial sync, and catch-up completed per protocol?
- [ ] Required replicas and failure-domain placements satisfied?
- [ ] Chunk/token/slot ownership balanced?
- [ ] Clients refreshed routing and connection pools?
- [ ] No unexpected elections or lag spikes?
- [ ] API error rates, p99, and background load within change budget?

### Removing a Node

- [ ] Quorum and data copies preserved?
- [ ] Surviving nodes have headroom after redistribution?
- [ ] Traffic, leadership, and ownership drained/transferred?
- [ ] Zero shard/token/slot ownership left on the target node?
- [ ] Data, CDC, and transactions verified before removal?
- [ ] Old node prevented from rejoining with stale identity?
- [ ] Certificates/secrets revoked and storage sanitized?

### Replacing a Node

- [ ] Real dead node distinguished from network partition?
- [ ] Authoritative replicas, logs, or backups sufficient to rebuild?
- [ ] Old identity fenced/retired per procedure?
- [ ] Replacement follows version-exact protocol?
- [ ] Zero duplicate ownership or membership?
- [ ] Repair, catch-up, rebalance complete and RF restored?
- [ ] Acknowledged writes, tombstones, and business effects reconciled?

### Post-Change Verification

- [ ] Counts and stable-ID manifests/digests match at the same snapshot/cutoff?
- [ ] Zero missing, duplicate, stale, or extra records?
- [ ] Zero resurrected deletions/tombstones?
- [ ] TTL, schema, indexes, queries, and search verified?
- [ ] CDC resumed with zero gaps and projections fresh?
- [ ] Tenant authorization, unique keys, and CAS tested?
- [ ] p95/p99, retries, disk, lag, and compaction metrics checked?
- [ ] Cluster can survive the next designed failure?
- [ ] Backups and restores remain operational?
- [ ] Zero unresolved integrity alerts?
- [ ] Audit logs, inventory, and incident runbooks updated?
- [ ] Untested scope and residual risks explicitly documented?

## 48. References

In real operations, consult **official documentation for your exact engine and version**. Suggested links:

- [MongoDB Replica Set Members](https://www.mongodb.com/docs/manual/core/replica-set-members/) — primary/secondary/arbiter.
- [MongoDB Expand Replica Set](https://www.mongodb.com/docs/manual/tutorial/expand-replica-set/) — add member/initial sync.
- [MongoDB Remove Replica Set Member](https://www.mongodb.com/docs/manual/tutorial/remove-replica-set-member/) — membership reconfiguration.
- [MongoDB Replica Set Elections](https://www.mongodb.com/docs/manual/core/replica-set-elections/) — voting/majority.
- [MongoDB Sharding](https://www.mongodb.com/docs/manual/sharding/) — shard keys, router, and data distribution.
- [MongoDB Add Shards](https://www.mongodb.com/docs/manual/tutorial/add-shards-to-shard-cluster/) — add shard.
- [MongoDB Remove Shards](https://www.mongodb.com/docs/manual/tutorial/remove-shards-from-cluster/) — drain/remove and metadata.
- [MongoDB Change Streams](https://www.mongodb.com/docs/manual/changeStreams/) — CDC/resume behavior.
- [Apache Cassandra Documentation](https://cassandra.apache.org/doc/latest/) — tokens, replication, bootstrap, decommission, and repair.
- [Apache Cassandra nodetool](https://cassandra.apache.org/doc/latest/cassandra/managing/tools/nodetool/nodetool.html) — cluster inspection/operations.
- [Redis Cluster Specification](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/) — slots, epochs, failover.
- [Redis Cluster Operations](https://redis.io/docs/latest/operate/oss_and_stack/management/scaling/) — resharding and slot migration.
- [Elasticsearch Shard Allocation Settings](https://www.elastic.co/docs/reference/elasticsearch/configuration-reference/cluster-level-shard-allocation-routing-settings) — allocation/awareness.
- [OpenSearch Cluster Health](https://docs.opensearch.org/latest/api-reference/cluster-api/cluster-health/) — shard assignment and status.
- [Amazon DynamoDB Documentation](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/Introduction.html) — managed partitions/capacity.
- [Amazon DynamoDB Backup and Restore](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/Backup-and-Restore.html) — PITR.
- [etcd Documentation](https://etcd.io/docs/) — consensus membership/learners/recovery.
- [Apache Kafka Documentation](https://kafka.apache.org/documentation/) — stream offsets/CDC integration.
- [OpenTelemetry Documentation](https://opentelemetry.io/docs/) — client/database telemetry.
- [Google SRE Books](https://sre.google/books/) — SLO, change management, recovery.
- [Designing Data-Intensive Applications](https://dataintensive.net/) — replication, partitioning, fault tolerance.

Admin commands in this lesson are illustrative only. **Never run remove, force-reconfigure, decommission, or restore commands in production from an unadapted example without matching your real topology, version, permissions, and safety gates.**

## 49. Conclusion

**Adding, removing, and replacing a node are never merely adjusting a server count.** They reshape token-range/shard/hash-slot ownership, quorum, leader elections, Java driver routing, replication, CDC, backups, and user data accessibility.

A rigorous plan distinguishes:

1. **Adding a node:** provision distinct identity safely, join cleanly, bootstrap/catch up, rebalance, and serve only after readiness gates pass.
2. **Removing a node:** prove surviving capacity and fault tolerance suffice, transfer ownership, and only then decommission.
3. **Replacing a node:** separate dead nodes from network partitions, select trustworthy data sources, fence/retire old identities, and rebuild per protocol.
4. **Replication and quorum:** track data-bearing replicas, votes, CL/read/write concerns, and AZ/rack placement rather than just counting nodes.
5. **Data verification:** verify at consistent cutoffs/snapshots using stable IDs, revisions, canonical checksums, deletes/tombstones, indexes, CDC, and business invariants.
6. **Operations:** enforce stop conditions, backups/PITR, client SLOs, auditing, and state-aware rollback/forward recovery.

NoSQL engines differ sharply: MongoDB replica sets and sharded clusters scale very differently; Cassandra relies on token rings, streaming, and anti-entropy; Redis Cluster requires all 16,384 slots validly owned; Elasticsearch/OpenSearch rely on shard allocation; managed DynamoDB exposes no direct physical node add/remove.

**"Cluster healthy" is a necessary signal, never proof that data is complete, accurate, and fault-tolerant.** The final acceptance question for any topology change is:

> **If a request received an ACK right before the node change, a CDC event was awaiting processing, a record had been deleted, and another replica fails right after cutover, does the system still preserve accurate data, avoid duplicate business effects, prevent resurrecting deleted records, and uphold the consistency contract—and do we hold verifiable evidence for every point?**

A runbook that answers that question with replica placement, authoritative state, watermarks, business invariants, and rehearsed recovery drills is a truly **safe NoSQL cluster operations procedure**.
