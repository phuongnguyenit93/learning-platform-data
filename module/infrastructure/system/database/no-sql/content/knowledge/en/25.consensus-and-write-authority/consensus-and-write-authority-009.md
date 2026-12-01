# Cluster Membership, Configuration Changes, and Transition Risks in NoSQL

## 1. Why Can Adding a Node Make Writes Harder?

A NoSQL storage system has three voting members `A`, `B`, and `C`. Operations prepares to scale out the cluster by adding two nodes `D` and `E`.

```text
Before:

           +-------+
           |   A   | leader
           +---+---+
               |
          +----+----+
          |         |
      +---v---+ +---v---+
      |   B   | |   C   |
      +-------+ +-------+

       3 voters, majority = 2

After:

       A     B     C     D     E
       |     |     |     |     |
       +-----+-----+-----+-----+

       5 voters, majority = 3
```

An easily overlooked fact: **increasing the number of voting members does not automatically increase availability immediately**. If `D` and `E` have not synchronized yet, links are flaky, or configurations change out of order, the system can hit timeouts, repeated elections, or temporary quorum loss.

A far more serious scenario arises when a network partition happens right during the change:

```text
                         NETWORK PARTITION

       A, B, C        X        C?, D, E
  (old configuration)      (new configuration)

       Who holds authority to elect a leader?
       Which majority is used to confirm writes?
       Can both groups return COMMITTED?
```

If each side uses a different configuration without a safe transition protocol, the system can create **two sources of write authority**. When connectivity returns, you cannot simply pick whichever side has a newer timestamp and treat all ACKs as valid.

In the **Consensus and Write Authority** chapter for NoSQL, *membership reconfiguration* is a problem of **reaching consensus on who participates in consensus decisions**. It involves elections, quorums, logs, durability, routing, and client response policies—not merely adding IPs to a server list.

## 2. Learning Outcomes and Scope

After this lesson, you should be able to distinguish:

1. **Physical membership, voting membership, and replication placement**.
2. **Old quorums, new quorums**, and the risk of two groups disagreeing on configuration.
3. **Safe reconfiguration**, such as joint consensus or one-voter-at-a-time transitions per supported protocol.
4. The roles of **learners/non-voting members, log catch-up, leader terms, epochs, and fencing**.
5. The impact of adding/removing/replacing members on **write ACKs, availability, and read consistency**.
6. Risks during **network partitions, crashes, failovers, restores, rolling upgrades, or losing a coordinator** mid-transition.
7. How to observe, test, and write runbooks for configuration changes without breaking business invariants.

Not all NoSQL databases use the same algorithm. This lesson uses **Raft-style consensus** to explain core safety principles, then points out other models such as MongoDB replica sets, Redis Cluster/Sentinel, Cassandra/ScyllaDB, Elasticsearch, and managed services. Never apply one product's algorithm or commands verbatim to another product.

## 3. "Cluster Member" Is Not a Single Concept

### 3.1. Physical Node

A running machine, instance, or process. It may already exist and listen on ports yet **not yet participate in voting** or receive data.

### 3.2. Voting Member

A node authorized to participate in leader elections, configuration changes, or commit decisions under the specific consensus protocol. A voting member **does not necessarily** store full application data; for example, an arbiter in some systems votes without holding a readable data replica like a data-bearing member.

### 3.3. Data-Bearing Replica

A node storing data/logs and participating in replication. A replica might not vote or be eligible for leadership until it catches up.

### 3.4. Learner / Non-Voting Member

A node added to **receive logs, snapshots, synchronize, and prove readiness** before becoming a voter. Learner roles are supported in some Raft-based systems; not every NoSQL database has a member type with that exact name.

### 3.5. Observer / Read Replica

A replica that can serve reads or merely observe without deciding write quorums. Ability to read the latest data depends on the read protocol, not merely whether the node "has a copy."

### 3.6. Shard Owner / Partition Replica

A node responsible for a **portion of the keyspace**. A cluster can contain many replica groups; changing membership of one group does not automatically change the whole cluster.

### 3.7. Routing / Control-Plane Member

A component storing **cluster metadata** or coordinating shard ownership. It may run a separate consensus group from the data-storage groups. When the control plane loses quorum, some data-plane reads may continue using cached metadata, yet configuration changes, placement changes, or new ownership transfers can be blocked.

### Quick Comparison

| Concept | Participates in elections? | Stores data? | Decides writes independently? |
|---|---|---|---|
| Voting data replica | Protocol-dependent, usually yes | Yes | Only per protocol/leader/quorum |
| Learner / non-voter | No, prior to promotion | Usually has logs/data | Cannot cast commit votes as a voter |
| Arbiter / witness | Yes in supporting systems | Not as a full data replica | Does not replace durable data replicas |
| Read replica | Usually no | Yes | Normally cannot confirm authoritative writes alone |
| Shard router | Not necessarily | Mostly metadata/cache | Routes; does not replace storage consensus |
| Newly restarted node | Per active membership | May hold stale state | Only once verified under right epoch/role |

**Important:** "Having 5 machines" differs from "having 5 voters," and "5 voters" differs from "5 data copies eligible to confirm durability."

## 4. Quorums and Write Authority: Foundational Numbers

In a consensus group of \(N\) voting members with majority:

\[
Q(N) = \left\lfloor \frac{N}{2} \right\rfloor + 1
\]

| Voters \(N\) | Majority \(Q\) | Max voters that can be lost while retaining majority |
|---:|---:|---:|
| 1 | 1 | 0 |
| 2 | 2 | 0 |
| 3 | 2 | 1 |
| 4 | 3 | 1 |
| 5 | 3 | 2 |
| 7 | 4 | 3 |

These numbers assume **a majority-voting group** where remaining voters can communicate and are eligible to serve. They **do not** cover cases where a node is alive yet lags too far behind, is ineligible to vote, or lacks required network connectivity.

### Why Do Two Majorities Intersect?

Within the same set of \(N\) members, any two subsets larger than \(N/2\) intersect in at least one member.

Example \(N=3\):

```text
Quorum 1: {A, B}
Quorum 2: {B, C}
Intersection: {B}
```

Intersection lets the consensus protocol use log/term/vote rules to protect committed history. **Quorum overlap alone is not enough**: the intersecting node must also enforce the protocol's voting, log-freshness, and commit rules.

### Adding a Voter Can Raise the Majority Before the Node Is Ready

Going from 3 to 4 voters:

```text
Old: {A, B, C}; majority 2
New: {A, B, C, D}; majority 3
```

If D was just added yet cannot receive messages, A+B now have only **2/4**, failing the new majority. Before the change, A+B had **2/3**.

That is why many systems recommend **adding a non-voting/learner member first, letting it catch up and checking its health, and only then promoting it**, or following a supported reconfiguration procedure.

### Even Counts Are Not Always "Wrong," Yet Tradeoffs Matter

Moving from 3 to 4 voters does not increase simultaneous voter-loss tolerance (still 1), while raising quorum from 2 to 3. Moving from 4 to 5 raises tolerance from 1 to 2. Raw counts **say nothing about data-bearing/arbiter roles, geography, and failure domains**; adding nodes on the same host or rack may not improve tolerance to a shared failure.

## 5. Membership Changes From One Committed Configuration to Another

Suppose:

```text
C_old = {A, B, C}
C_new = {C, D, E}
```

This is not merely updating an IP list from:

```json
{"members": ["A", "B", "C"]}
```

to:

```json
{"members": ["C", "D", "E"]}
```

Question: **who confirms that the new configuration has taken effect?** If A+B are still allowed to commit under \(C_{old}\) while D+E commit under \(C_{new}\), these two majorities:

```text
Old majority: {A, B}
New majority: {D, E}

Intersection: empty
```

Both sides can commit conflicting histories without a safe transition rule. The fact that **the full sets share C** does not prevent two majorities from **being disjoint**.

### Two Invariants That Must Hold

1. **Election safety:** in a valid term/epoch, never allow two leaders to both be accepted by the protocol as authorized to commit conflicting changes.
2. **Committed-history safety:** operations validly committed under the protocol must never be lost by another configuration merely because membership changed.

Different algorithms structure their proofs differently. Applications cannot replace those proofs with "during normal operation we only saw one leader."

## 6. Unsafe Reconfiguration: Manually Updating Node Lists

Consider a hypothetical deployment lacking a membership transition protocol:

```text
T0: A,B,C running old config, A is leader.
T1: admin updates config file of D,E,C to new config.
T2: network splits A,B | C,D,E.
T3: A+B assume old quorum 2/3 -> commit x=1.
T4: D+E assume new quorum 2/3 -> commit x=2.
T5: network reconnects.
```

If both writes returned `COMMITTED` to clients, the history cannot be explained as a single authoritative write sequence for the same object.

**The flaw lies in changing membership outside consensus.** It cannot be repaired cleanly by comparing timestamps:

```text
x=1 @ 10:00:01.001
x=2 @ 10:00:01.002
```

Clocks can skew; more importantly, both ACKs were promised under incompatible authorities. LWW can make data converge, yet cannot make those prior confirmations valid under a linearizable model.

### Why Is Sequential Deployment Still Not Enough?

Deploying A then B then C then D then E merely avoids restarting all processes simultaneously. If membership changes take effect **outside a configuration-change protocol**, members can still hold conflicting quorum views concurrently.

**Always use the engine's membership API/workflow**—never edit config files independently and hope a rolling deploy sorts everything out.

## 7. Joint Consensus: One Safe Way to Transition Configurations

An approach commonly explained in **Raft** is *joint consensus*. During the transition phase, the system uses a combined configuration:

\[
C_{joint}=(C_{old}, C_{new})
\]

Decisions must be accepted by **a majority of the old configuration AND a majority of the new configuration**, per the protocol's commit/vote rules.

Example:

```text
C_old = {A,B,C}          majority = 2
C_new = {C,D,E}          majority = 2

Joint config:
  need >=2 votes/acks from {A,B,C}
  AND  >=2 votes/acks from {C,D,E}

Valid joint quorum example: {A,B,C,D}
  old votes: A,B,C => 3 >= 2
  new votes: C,D   => 2 >= 2
```

The joint phase spans nodes from both old and new configurations, yet it **must never be interpreted** as letting each side take its own majority and commit independently. Every decision must satisfy **the joint rule**.

### Conceptual Phases

```text
Configuration C_old
       |
       | commit transition into joint configuration
       v
Configuration C_old,new
       |
       | quorum includes majorities of old AND new
       | finish log synchronization / transfer authority
       v
Configuration C_new
       |
       v
Only new configuration authorizes future decisions
```

### What Does Joint Consensus Protect?

- An old majority cannot commit unilaterally against a decision confirmed under joint consensus.
- A new majority cannot yet act as the final configuration before the transition commits.
- Once the new configuration commits validly, protected history must be carried forward per consensus log rules.

### Availability Cost During Transition

If connectivity between the old and new groups breaks, **both majorities might not be reachable together**, stalling the transition. That is the tradeoff to prevent two independent authorities.

Never interpret "unable to finish adding a node" as a consistency bug. Sometimes **pausing writes/config changes is the safe behavior**.

### Do All Raft Systems Use Exact Joint Consensus?

No. Some protocols implement **single-voter-at-a-time changes** with safety preconditions, or other membership variants. Treat joint consensus as **a common way to explain the principle**, rather than assuming every engine implements it identically.

## 8. Changing One Voter at a Time and Why Order Matters

Some consensus implementations step through membership changes sequentially instead of switching a large set at once:

```text
Old: A B C
Add D as learner/non-voter
Catch up D
Promote D (if protocol permits)
Remove A (if desired)
...
```

### Why Avoid Adding Multiple Unready Voters at Once?

Suppose old has 3 voters A/B/C, and both D/E are network-blocked yet counted as voters:

```text
New voters A,B,C,D,E
Majority = 3

If A and B remain online only:
  2/5 < 3 => cannot commit
```

Before adding them, A+B formed a 2/3 majority. Raising quorum with unready nodes can **reduce write availability**, even though the goal was higher resilience.

### Never Invent a Rule That "Changing Just One Voter Is Always Safe"

Single-voter changes are safe **when executed through the implementation's reconfiguration protocol and commit rules**. If an admin changes the voter list via disjoint local configs applied independently per node, even a single-node change can create a window where nodes disagree on quorums.

"One member at a time" is an **operational practice** that reduces risk; actual safety comes from the engine's **reconfiguration protocol**.

## 9. Learners and Non-Voting Members: Syncing Before Voting

A learner typically has:

```text
Role: LEARNER
Can replicate log/snapshot: YES
Can vote in election: NO
Can be leader: NO
Can count toward voter majority: NO
```

### Illustrative Workflow

1. Provision new node `D` and establish authenticated connectivity/resources.
2. Add `D` to the group as a **learner/non-voter**, if supported by the engine.
3. Let snapshots/logs catch up to an appropriate position.
4. Observe `received`, `durable`, `applied`, and error rates.
5. Verify `D` sustains replication throughput under realistic load.
6. Promote `D` to voter **via the consensus membership API**.
7. Verify quorum/elections after promotion rather than just checking `D`'s health endpoint.

### Why Is "Snapshot 100%" Not Proof of Readiness?

```text
Leader committed position: 12,080
D snapshot applied:        11,500
D log received:            12,080
D log durable:             12,000
D log applied:             11,940
```

D received logs up to 12,080 yet **has not applied** all of them and may not yet be ready for reads or leader eligibility. Depending on protocol, promotion readiness is more than a static lag threshold; follow the **engine's readiness criteria**.

### Overly Slow Learners Have Costs Too

- Snapshots consume leader I/O and network bandwidth.
- Replay backlogs can grow faster than apply throughput.
- Log retention faces pressure; the learner might need another snapshot.
- A broken learner must never be counted as a ready voter to claim higher fault tolerance.

Never promote a node simply because "the process is up and responds to ping."

## 10. Removing an Old Member: Is It Easier Than Adding One?

Not necessarily. Removing a node alters quorums, election capability, and durability of data copies.

Suppose a cluster has:

```text
A,B,C voters (majority 2)
Remove C -> A,B voters (majority 2)
```

After removing C, **both A and B must stay available** for the two-voter group to form a majority. Previously one node could fail; afterward losing either node loses quorum. Shrinking from 3 to 2 members **lowers fault tolerance**.

### When a Removed Member Is Still Running

A node C removed from membership may:

- Still have its process running.
- Still hold old snapshots/logs.
- Still receive requests from apps holding stale addresses.
- Still think it is leader if metadata is stale or configs changed improperly.

It must be **fenced** from voting/committing in the new configuration. If applications can hit an old process directly and trigger local writes, the app tier can write data outside authoritative history.

### Cleanup Must Never Precede Committed Removal

Never wipe C's data or destroy disks as soon as a remove command is **initiated**. Confirm the new configuration has committed and remaining replicas satisfy durability and recovery targets.

When rolling back, distinguish **re-adding C via the membership protocol** from turning an old-state process back on; never restore write authority by hand-editing files.

## 11. Changing Leaders vs. Changing Members: Two Distinct Operations

### Leadership Transfer

Transferring the leader role from A to B while membership stays unchanged:

```text
Members: A,B,C
Before:  leader=A
After:   leader=B
```

### Membership Reconfiguration

Changing the set of voters/data replicas:

```text
Before: {A,B,C}
After:  {B,C,D}
```

The two operations may occur close together yet **must not be conflated**. An operator planning to remove A should consider transferring leadership to an eligible node, yet **transferring leadership does not automatically remove A from membership**.

### Transfer Leadership Before Removing the Old Leader

A generally smoother sequence:

1. Ensure B has a sufficiently fresh log and is an eligible leader candidate.
2. Use the appropriate leadership-transfer API.
3. Verify the new leader and commit progress.
4. Reconfigure to remove A per protocol.

Exact availability impact and coordination details vary; **never blindly force step-downs or kill production leaders** without verifying APIs and quorums.

## 12. Terms, Epochs, Config Versions, and Write Authority

Some protocols use:

- `term`: leader/election generation.
- `configVersion`: membership version.
- `epoch`: generation of authority, routing, or a replica group.
- `commitIndex`: committed log position.
- `logIndex`: position of an entry in the log.

Example:

```text
Current config:
  configVersion=42
  voters=A,B,C,D,E
  leader=B
  leaderTerm=19
  committedIndex=12,080

Old isolated node:
  configVersion=41
  voters=A,B,C
  leader=A?
  leaderTerm=18
  appliedIndex=12,050
```

Node A must not be treated as authoritative just because it self-reports `leader=true`. Judge by the **cluster-accepted membership/term/commit protocol**.

### Fencing the Old Leader

Once B becomes valid leader in term 19, writes under term-18 authority must not commit independently if they would conflict with the newer history.

```text
Client -> old A: WRITE x=1
A checks leadership validity / quorum
If no valid authority:
  reject / retry-later / redirect
```

In some systems, an old leader learns it lost authority only upon receiving a message or when a quorum lease expires. Clients/drivers must avoid trusting a fixed endpoint blindly; safety rests on server-side protocol enforcement, not routing alone.

### Application Epochs Do Not Replace Consensus Terms

Applications can store document versions for CAS or issue fencing tokens for leases. Those are useful, yet **they do not replace terms/config membership protected by the consensus layer**.

## 13. Split-Brain During Membership Changes

"Split-brain" is commonly used when multiple sides act as authority for the same data.

Example:

```text
Network partition:

Left: A,B believe old config {A,B,C}
Right: C,D,E believe new config {C,D,E}

Left accepts reservation(A12)=U1
Right accepts reservation(A12)=U2

Both return CONFIRMED
```

If both ACKs carry the same meaning of **exclusive confirmation**, the system created a business violation that cannot be fixed cleanly by picking the latest timestamp.

### Crucial Caveat

**A properly implemented majority consensus protocol** does not let two sides commit conflicting histories within its guarantee scope, even if an old node briefly misperceives its role. The example above illustrates **flawed/bypassed reconfiguration**, not normal behavior permitted by Raft/Paxos.

### Why Separate "Primary Thinks It Has Authority" from "Write Committed"?

An old primary might accept a local write before discovering it is isolated, yet that write **has not met commit conditions**. If clients rely on weak ACKs or bypass the protocol, applications may falsely assume success. Always check the **ACK/commit milestone**, not merely whether a process still accepts TCP requests.

## 14. Risks to ACKs and Durability When Membership Changes

A write passes through milestones:

```text
Client sends W
    |
    v
Leader receives W
    |
    v
Log appended locally
    |
    v
Required quorum / commit condition satisfied
    |
    v
Write committed by protocol
    |
    v
Client receives ACK
```

This is a conceptual model. Engines vary in fsync/journaling, apply, and writeConcern behavior; **an ACK does not always equal a "quorum commit."**

### Uncommitted Writes Can Be Lost

```text
A leader appends W at index 501
B,C have not received/committed W
A isolated
B,C elect new leader
```

If W sits only in A's uncommitted log, the protocol may drop or replace W per the chosen history. Do not treat this as losing a **quorum-durably committed** write; first check which ACK level was returned to the client.

### A Data-Less Voter Helps Elect Leaders Without Storing Data

Consider a replica set with:

```text
Data-bearing: A, B
Arbiter: C
Election voters: A, B, C
```

C can vote in elections without holding documents/data logs like B. **An election majority does not automatically mean a majority of data replicas persisted a write.** Therefore never equate "3 votes give majority" with "writes have two durable data copies."

### Member Removal and RPO

If you remove B (a key data copy) and keep A+C (arbiter), data replica count drops even though voter count still looks healthy. Recovery Point Objective depends on **write ACK level, persistence, replica placement, and failure domains**, not just member count on a dashboard.

## 15. Network Partitions Right During Reconfiguration

A matrix helps distinguish phases:

| Phase | Network fault | Safe behavior to expect |
|---|---|---|
| Before change | Old quorum intact | Continue under old config |
| Learner catch-up | New node disconnects | Keep learner non-voting; never promote blindly |
| Joint transition | Old majority intact, new majority missing | Joint transitions/writes may stall; never skip one side |
| Joint transition | Both sides view different configs | Obey commit/vote rules; never self-recognize separate configs |
| Final config commit | Leader's ACK to admin is lost | Inspect committed config state; never issue an arbitrary new config |
| After committing new config | Old nodes still running | Fence old authority; redirect or remove per protocol |
| Cleanup | Replica needs missing logs | Resnapshot/recover from authority; never let stale copy lead |

### "No Response" Does Not Always Mean "Config Change Failed"

An admin issues a reconfigure command, the cluster commits the new config, and the network drops the response:

```text
Admin -> cluster: remove A, config version 42
Cluster -> commit version 42
ACK lost
Admin -> timeout
```

Blindly running another command could alter the cluster based on an outdated intent. Read the **committed membership**, check operation/config versions, and use supported idempotent/retry APIs.

### Never "Force" Just Because of a Timeout

Some engines provide force-reconfigure or quorum-recovery commands for extreme situations. They can bypass normal safety checks and risk rollbacks or divergence. Use them only per **official disaster-recovery runbooks**, after identifying the authoritative data source and explicitly accepting the risks.

## 16. Failure-Domain Placement When Scaling Members

A 5-voter cluster where all 5 run on the same host or rack **cannot survive that host/rack failing**.

### Poor Placement Example

```text
AZ-1: A, B, C, D, E
AZ-2: none
AZ-3: none
```

If AZ-1 fails, no majority remains.

### Intentional Placement Example

```text
AZ-1: A, B
AZ-2: C, D
AZ-3: E

5 voting members, majority=3
```

In this layout, losing any one 2-voter AZ leaves 3 voters, enough for a majority if remaining members connect and qualify. Still, never claim this survives **every two-AZ outage**: losing AZ-1 and AZ-2 together leaves only 1 voter.

### Latency and Quorums Over WAN

When voters span regions, majority communication can raise commit/election latency. An inter-region partition can also leave one side without a majority for strong writes.

**Adding geographic regions does not automatically "solve CAP."** Balance:

- AZ/region fault tolerance.
- Write p95/p99 latency.
- WAN cost.
- Network partition risk.
- Data residency and access controls.
- Read/write workload patterns and key distribution.

## 17. Voter Count, Data Replica Count, and Shard RF Differ

A NoSQL cluster may contain:

```text
Cluster control plane: 3 voters
Shard group ORDERS-1: 3 data replicas
Shard group ORDERS-2: 5 data replicas
Read cache: 6 nodes
Search index: 4 shards x 2 replicas
```

Adding a node to the cluster does not necessarily give **every shard an extra voter**, nor does it automatically change the **replication factor (RF)** of every partition.

Metrics to separate:

- **Membership of which consensus group?**
- **Voting quorum of that group?**
- **RF of which data partition?**
- **How many replicas have caught up?**
- **Read/write consistency level of which request?**

Without separating these layers, a design might assume "a 5-node cluster tolerates losing 2 nodes" while a shard only has `RF=2`, or both copies of a key sit on the two nodes lost simultaneously.

## 18. If the Control Plane Loses Quorum, What Happens to the Data Plane?

Some architectures use a metadata cluster to manage:

- Shard routing.
- Placement/ownership.
- Membership and leader elections.
- Schema/index lifecycles.
- Rebalancing/resharding.

If the control plane lacks quorum:

- It may be **unable to commit metadata changes**, add/remove nodes, or reassign shards.
- Already-known routes/leaders may **continue serving some requests** if the data plane still holds valid authority and the protocol allows it.
- Paths needing fresh authority decisions may block.

There is no universal rule that "if metadata cluster is down, all GETs fail" or "since GETs work, writes are definitely safe." Know the exact architecture and which requests need control-plane decisions.

### Beware Stale Metadata

App A caches route `range R -> shard S1` at epoch 41 while the authority already moved `R -> S3` at epoch 42. The old server must **redirect/fence**. If apps can send local writes bypassing shard routers, stale metadata caches can produce writes outside authoritative history.

Membership consensus and shard ownership handoffs **relate closely yet are not the same single reconfiguration type**.

## 19. MongoDB Replica Sets: Elections, Voting Members, and Reconfig

MongoDB replica sets support member roles, elections, and options such as `votes`, `priority`, arbiters, and hidden/delayed secondaries within version-specific documented behavior.

### Questions When Adding a Member

- Is the new member a **data-bearing secondary** or an **arbiter**?
- Should the member start with **`votes=0`/`priority=0`** while syncing?
- Does the primary retain a majority of voters to satisfy required write concerns?
- Is the oplog window large enough for the new member's initial sync/catch-up?
- Can the primary's disk/network/CPU handle extra initial-sync traffic?
- Should the new member become eligible for primary once caught up?

### Observing State Examples

In `mongosh`, in an authorized environment:

```javascript
rs.conf();
rs.status();
rs.printSecondaryReplicationInfo();
```

These commands inspect configuration, roles, and replication per deployment and version; they are **not proof every write is durable or every member is election-ready**.

### Staging a Non-Voting Secondary

A common pattern when appropriate is adding a new member as **non-voting, non-electable**, letting it sync before changing voting config:

```javascript
// Illustrative example in a lab environment; fictitious hostnames.
rs.add({
  host: "db4.example.test:27017",
  votes: 0,
  priority: 0
});
```

Promoting the member to voter must go through official `rs.reconfig`/APIs within MongoDB's version limits and rules—never hand-edit local configs. Before any live change, consult docs for your exact running version; never copy-paste snippets blindly into production.

### Arbiters Do Not Make Data Replicas Catch Up

With A (primary), B (secondary), and C (arbiter), C holds a vote without holding a data copy like B. If B fails, A+C may satisfy an election majority of votes, yet that **does not give new writes a second durable data copy**. Write concerns carry their own acknowledgment rules; never infer data durability from voter majority.

### Forced Reconfiguration

**Force reconfig** carries elevated risk during partitions or missing quorums. Unmajority-durable history, rollbacks, or divergent configs can occur depending on circumstances. Use only per official disaster-recovery docs after auditing ACKed data.

## 20. etcd/Raft as a Clear Example of Quorum Membership

etcd is a Raft-backed distributed key-value store often used as a **control-plane metadata store**. It illustrates:

- Adding/removing members via consensus-managed membership APIs.
- Voting members and **learner** roles in supporting versions.
- How growing cluster size changes the majority threshold.
- Quorum requirements for commits and leader coordination.

### Scenario: 3 → 4 Voters

```text
Old voters: A, B, C     majority=2
Add D as voting member  majority=3

D not responding
B also down

Remaining A,C = 2/4
=> No majority
```

Adding D as a learner to catch up before promoting gives operators time to verify health and avoids raising quorum while a node cannot yet serve.

### Never Arbitrarily Restore From Snapshot and Auto-Join

A node rebuilt from an old snapshot may hold **cluster ID, member ID, or Raft log metadata** incompatible with the live cluster. Official recovery distinguishes **member replacement**, **snapshot restore**, **force-new-cluster/recovery**, and rejoin workflows. Never use stale data to elect a rogue leader outside the active cluster.

### Verify Membership Safely

A remove operation might commit even though the CLI timed out. Re-check **members and term/leader** via the cluster API rather than repeating a remove/add that no longer matches current state.

## 21. Redis Sentinel and Redis Cluster: Do Not Merge Two Mechanisms

### Redis Sentinel

Sentinel monitors primary/replicas and coordinates failovers. Concepts like **quorum for subjective/objective down detection** and the Sentinel count required to authorize a failover belong to Sentinel's protocol; they are **not a Raft-style commit log quorum for every Redis command**.

Example:

```text
Sentinel S1, S2, S3
Redis primary P
Redis replica R1, R2
```

Sentinel counts and detection quorums affect failover authorization. Yet Redis replication can be asynchronous; failovers **do not automatically protect every ACKed write like a Raft majority-committed log**. Evaluating durability requires inspecting `WAIT`, persistence, replication, and application policies for your exact version.

### Redis Cluster

Redis Cluster uses **hash slots**, master/replica pairs, cluster-bus/gossip, and its own failover semantics. Adding a node can involve:

- Node join and role assignment.
- Slot distribution / resharding.
- Updating routing metadata.
- `MOVED`/`ASK` redirects as slots change owners.
- Replica placement and failover quorums.

A joined node does not automatically **own hash slots** or replicate a specific slot. Changing physical membership differs from changing **slot ownership**.

### Do Not Assume Redis Cluster Uses Raft Joint Consensus

Redis Cluster has its own algorithms and tradeoffs; never describe slot/membership changes as a Raft joint-consensus log unless engine docs say so. Strong uniqueness or atomic multi-key guarantees also do not appear automatically just because the cluster uses majority failover votes.

### Client Stale Routing

After resharding or failover, clients must handle `MOVED`, `ASK`, and route refreshes properly. Clients hitting an old node receive redirects; **never bypass cluster protocol to write standalone to an old node**.

## 22. Cassandra/ScyllaDB: Gossip Membership and Token Ownership Differ from Raft Voter Groups

Cassandra-style systems organize topology around token ranges, replicas, coordinators, gossip, streaming, hints, and repairs. Clusters add nodes via **bootstrap** or remove them via **decommission**, with metadata mechanisms varying by version.

**Never state as a general rule that "Cassandra changes membership via Raft joint consensus."** Regular data writes use consistency levels like `ONE`, `QUORUM`, and `LOCAL_QUORUM`, while lightweight transactions and metadata/topology use distinct mechanisms depending on implementation.

### During Node Bootstrap

Token ranges shift replica placement. During streaming:

- The new node may not yet hold full data for assigned token ranges.
- Coordinators need current topology awareness.
- Hints/repairs reconcile discrepancies per engine mechanisms.
- Consistency levels govern how many replicas must respond and read/write outcomes.

```text
Before: token range R stored on A,B,C
During bootstrap: D streaming relevant data
After topology transition: ownership/replica placement changes
```

Never assume "D appears in `nodetool status`" means it is immediately ready for all reads/writes across all token ranges.

### During Decommission

Ensure required data/replicas transfer, topology metadata updates, and anti-entropy/repair runs appropriately. Removing a node before remaining replicas are ready can cause request timeouts or stale reads depending on CL.

### Observation Tools

Depending on engine/version:

```text
nodetool status
nodetool netstats
nodetool tablestats
```

These tools report status, streaming, and metrics; they are not a single global linearizable membership API across Raft groups. Follow the exact bootstrap/decommission procedure for your version.

## 23. Elasticsearch/OpenSearch: Voting Configuration and Shard Allocation

Search clusters separate **cluster-manager/master-eligible** roles, data nodes, and metadata/shard allocation systems.

A cluster might have:

```text
Cluster-manager eligible: M1, M2, M3
Data nodes: D1, D2, D3, D4
Index shards: distributed across data nodes
```

Adding D5 increases shard placement capacity yet **does not alter the cluster-manager voting quorum** unless D5 is eligible. Conversely, changing cluster-manager-eligible members affects metadata elections/management and follows its own procedure.

### During Cluster State Transitions

- Control-plane leader/quorum must remain intact to publish metadata safely.
- Shard allocation/relocation can cause temporary recovery or backlogs.
- Search/index APIs may see retries, partial results, or unavailability depending on shard state.
- Index replication/acknowledgment semantics differ from global transaction semantics in a transactional NoSQL store.

Never equate **"cluster green"**, **"metadata quorum intact"**, and **"every search query reads the latest version of source data."** Search refresh intervals and CDC projection lag are separate pipelines.

## 24. DynamoDB and Managed NoSQL: Internal Membership Is Not a Customer Knob

In managed services, users typically do not see or directly control the membership of internal replication groups.

Application decisions still remain:

- Choosing read API consistency where supported.
- Defining write ACK requirements and conditional/transaction semantics.
- Designing partition keys to avoid hotspots.
- Configuring multi-region setups and replication modes.
- Distinguishing base-table reads, GSIs, and Streams/consumers.
- Planning traffic shifts or failovers at the **application level**, not editing internal voter lists.

### Common Mistake When Switching Regions

```text
Region A receives order v8 -> ACK
Traffic router switches to Region B
Region B still shows order v7
```

You cannot conclude "the service lost majority nodes" without knowing the managed service's mode. Distinguish **multi-region replication modes**, client consistency settings, and failover semantics for your exact feature/version.

Another region may act as an eventually consistent read replica in some configurations, requiring dedicated read-your-writes or authority protection; never assume an ACKed write in A is instantaneously visible in every B.

## 25. Changing Membership Is Not Changing Shard Keys

Two operations often happen near each other:

1. **Membership reconfiguration:** who belongs to the replica/voter group, and who can vote/commit?
2. **Resharding/rebalancing:** which shard or range holds which keys/data?

Example:

```text
Add node D as data replica of shard R:
  membership/replica placement changes

Move range [1000,2000) from shard S1 to S3:
  ownership/routing changes

Change shard key tenantId -> (tenantId, userId):
  data partitioning model changes
```

You may need **all three changes**, yet their safety rules differ. Having a majority in the control plane does not guarantee range migration never drops post-snapshot writes. A shard that changed owners does not automatically have an elected leader/quorum in its new replica group.

When writing runbooks, list **which consensus/metadata groups are affected** and **which read/write paths change targets**.

## 26. Client Behavior: Stale Leaders, Redirects, and Unknown Commits

A client may still hold an old primary endpoint:

```text
T0: leader=A, term=18, config=41
T1: leader transfers/failover -> B term=19
T2: client still sends WRITE to A
```

A proper driver discovers new topology, handles redirects/not-leader errors, and retries per API contract. Yet two error classes must be separated:

### 26.1. Known-Not-Committed

The server rejects before starting commit because it is not leader:

```text
NOT_LEADER / STALE_CONFIG
=> refresh route, retry same logical operation
```

### 26.2. Unknown Commit Outcome

The request reached the leader and may have committed, while the response was lost mid-reconfiguration:

```text
Client -> old leader: INCREMENT balance
Server commits through quorum
Response lost
Client timeout
```

Never treat a timeout as definitely uncommitted. Retrying `increment` without idempotency can apply **twice**.

### Safe Design

- Stable `operationId` / `idempotencyKey` per business intent.
- Conditional state transitions/CAS with `expectedVersion`.
- Durable request ledger or server-side deduplication with suitable retention/semantics.
- Bounded retries with backoff and jitter.
- Overall deadline to avoid retry storms during elections.
- Outcome lookup when receiving unknown responses.

**Client libraries cannot create exactly-once business effects solely by reconnecting** if the operation is non-idempotent and the server persists no deduplication proof.

## 27. Java 17 Example: Route Refresh and Retry Classification

This illustrates an abstract write API during cluster leader transitions. It **is not a Raft implementation** and does not replace official SDKs.

```java
import java.util.Objects;

record LeaderRoute(
    String endpoint,
    long configurationEpoch,
    long leaderTerm
) {}

record WriteRequest(
    String tenantId,
    String accountId,
    String operationId,
    long expectedVersion,
    long delta
) {}

record WriteResult(
    String operationId,
    long newVersion,
    String commitReference
) {}

interface ClusterDirectory {
    LeaderRoute currentLeader(String accountId) throws Exception;
    void invalidate(String accountId);
}

interface WriteTransport {
    // Must check authority and perform durable idempotent commit
    // according to backend's contract.
    WriteResult send(
        LeaderRoute route, WriteRequest command
    ) throws NotLeaderException, UnknownCommitException, Exception;
}

final class NotLeaderException extends Exception {}
final class UnknownCommitException extends Exception {}

final class AccountWriter {
    private final ClusterDirectory directory;
    private final WriteTransport transport;

    AccountWriter(ClusterDirectory directory, WriteTransport transport) {
        this.directory = Objects.requireNonNull(directory);
        this.transport = Objects.requireNonNull(transport);
    }

    WriteResult applyDelta(WriteRequest command) throws Exception {
        if (command.operationId() == null ||
            command.operationId().isBlank()) {
            throw new IllegalArgumentException("Missing operationId");
        }

        for (int attempt = 0; attempt < 3; attempt++) {
            LeaderRoute route =
                directory.currentLeader(command.accountId());

            try {
                return transport.send(route, command);
            } catch (NotLeaderException retryable) {
                // Only safe if this error guarantees no commit
                // occurred at the rejecting endpoint.
                directory.invalidate(command.accountId());
            } catch (UnknownCommitException ambiguous) {
                // Query operation ledger/status before any retry.
                throw ambiguous;
            }
        }

        throw new IllegalStateException(
            "Current leader could not be resolved"
        );
    }
}
```

### Limitations and Assumptions

1. `NotLeaderException` **must guarantee the request did not commit**; if the API cannot guarantee that, classify it as unknown.
2. `operationId` prevents duplicates **only when the server persists durable deduplication/ledgers** inside the authority domain. Passing an ID string does not make addition idempotent by itself.
3. `expectedVersion` prevents lost updates/CAS within an aggregate, yet does not replace membership protocols.
4. `tenantId` must come from authenticated identity and be authorized at the source; routing tokens are not authorization credentials.
5. Production requires overall deadlines, timeouts, cancellation, jitter/backoff, and full SDK error handling.
6. Multi-shard transactions cannot be retried piece by piece; resolve or retry **the entire transaction** per contract.

This example highlights a **separation of responsibilities**: the consensus layer decides authority, while clients preserve operation identity and handle outcomes accurately.

## 28. When Configuration Changes Intersect Multi-Partition Transactions

Suppose transaction T transfers funds between account A on shard S1 and B on shard S2:

```text
T:
  debit(A, 100) on S1
  credit(B, 100) on S2

During T:
  S1 reconfigures voter membership
  S2 leader fails over
```

Questions:

- Has T entered the prepare phase yet?
- Has the coordinator durably persisted its COMMIT/ABORT decision?
- Does S1 preserve T's logs/locks across leader changes?
- Does a removed participant still hold responsibilities for recovering T?
- May a client timing out at commit retry by starting a new transfer?

**Each shard's reconfiguration protocol** must interoperate with the **transaction coordinator** per supported API. A log quorum on S1 does not mean a two-shard transaction atomically committed.

### 2PC Does Not Automatically Give System-Wide Global Consistency

Two-phase commit (2PC) coordinates atomic commit decisions across participants, yet:

- Can block/stay in-doubt if coordinator or participants lose connectivity.
- Isolation depends on the engine's transaction mechanics.
- Does not include external payment providers or email brokers unless they participate.
- Membership changes can raise latency, abort rates, or recovery complexity.

When choosing reconfiguration windows, account for **long-running transactions and read snapshots**. Never rush to force-remove a node holding state needed for pending decisions.

## 29. Rolling Upgrades and Membership: Avoid Changing Both Together Unless Needed

An upgrade rollout may involve:

- Changing binaries/database versions.
- Changing voter configurations.
- Adding/removing nodes.
- Rebalancing data placement.
- Transferring leaders.
- Changing read/write concerns.

Doing everything simultaneously makes it very hard to tell whether failures come from **protocol incompatibility, lag, elections, topology, or schemas**.

### Staged Procedure

1. Verify compatibility matrices and rolling-upgrade procedures for your engine.
2. Confirm cluster health and quorums before starting.
3. Upgrade one member at a time per documented procedure; avoid losing majority simultaneously.
4. Wait until each member returns healthy and caught up before advancing.
5. Perform membership changes separately if needed.
6. Monitor read/write SLOs, elections, and client retries.
7. When enabling protocol/schema features that require a one-way migration, document **rollback compatibility**.

"Rolling upgrade" does not mean arbitrary mixed versions can run indefinitely. Some cluster metadata or storage-format upgrades are difficult to reverse.

## 30. Restores, Disaster Recovery, and the Risk of Creating a Second Cluster

A scenario:

```text
Site A has old cluster snapshot at commitIndex=1000
Site B has live cluster committed through index=1200

Operator restores old snapshot at Site A
Then allows both clusters to accept writes for same IDs
```

If Site A and Site B operate as two independent authorities for the same data, **operational split-brain** occurs even though each cluster runs sound consensus internally.

### Recovery Must Establish Authority

Determine:

- Which cluster holds the **committed history** to preserve.
- Which index, term, and cluster ID the snapshot carries.
- Whether writes were ACKed after the snapshot.
- Whether logs/change streams can replay to the target.
- Which clients still route to the old cluster.
- Whether cutover/recovery enforces network, credential, or authority-epoch fencing.

### Never Treat a Snapshot as a Valid Member

A disk image containing old logs may not belong to the live cluster. It must join or restore via **the product's official procedure**, never advertise itself as leader simply because a local config file says so.

### Backups and Consensus Differ

Consensus orders operations and authority within designed failure models; it does not replace backups, undo accidental deletes by authorized users, or replace disaster-recovery plans.

## 31. Security and Authorization to Add Members

A new node receives **full replicated data**, including sensitive fields. Membership changes are therefore also security operations:

- Restrict add/remove member permissions to authorized admins/automation.
- Enforce mutual TLS / certificates between nodes.
- Verify node identity, endpoints, and keys before admitting members.
- Enforce data residency, network policies, and disk encryption.
- Audit-log who changed the voter set, when, and under which change ticket.
- Rotate/revoke credentials of removed nodes per procedure.

### A Rogue Host Impersonating a New Node

If a system admits members solely by IP without strong authentication, a wrong host can receive data or disrupt membership. "New node responds to ping" is not identity verification.

### Never Use Config Epochs as Authorization

A node holding a new epoch still has no right to access arbitrary tenant/application data outside policy. **Consensus authority** and **user/service authorization** are two distinct layers.

## 32. Observability Before, During, and After Reconfiguration

### 32.1. Consensus and Membership

| Metric | Question |
|---|---|
| `cluster_config_version` | What is the currently committed configuration? |
| `cluster_voting_members` | How many voters exist, and who are they? |
| `cluster_learner_members` | Who is catching up without voting yet? |
| `leader_id` / `leader_term` | Is there a valid leader, or are elections churning? |
| `quorum_available` | Does the group currently have its required majority? |
| `election_count` | Did adding a member trigger election storms? |
| `configuration_change_pending` | Is a reconfig stuck or in doubt? |
| `stale_config_rejections` | Are requests hitting old endpoints/epochs? |

### 32.2. Replication / Readiness

| Metric | Question |
|---|---|
| `leader_committed_index` | What is the authority's committed position? |
| `member_received_index` | How far has the new node received logs? |
| `member_durable_index` | How far has the new node persisted durably? |
| `member_applied_index` | How far has the new node applied and become readable? |
| `snapshot_transfer_bytes` | How much snapshot data remains? |
| `log_replay_backlog` | Is catch-up progressing? |
| `log_retention_window` | Is enough log history retained for replay? |
| `initial_sync_failures` | Are new nodes repeatedly restarting initial sync? |

### 32.3. Service and Data

| Metric | Question |
|---|---|
| `write_ack_latency_p99` | How much did commits slow down? |
| `write_unavailable_rate` | Are requests hitting missing quorum? |
| `read_staleness_rate` | Are read paths returning overly stale data? |
| `unknown_commit_outcomes` | Are client timeouts leaving ambiguous outcomes? |
| `idempotent_retry_count` | Are retries spiking? |
| `transaction_abort_rate` | Are transactions aborting on leader changes? |
| `rollback_events` | Were local writes dropped? |
| `reconciliation_mismatches` | Did data diverge after transitions? |

**These metric names are conceptual suggestions**, not literal keys exported by MongoDB/etcd/Redis/Cassandra. Map them to metrics actually exposed by your exporter/API when building dashboards.

### Cardinality and Sensitive Data

Never put `email`, `userId`, or arbitrary application keys into metric labels. Use cluster/group/member/config versions in metrics and access-controlled trace IDs.

## 33. SLOs During Configuration Changes

Illustrative objectives, **not product defaults**:

```yaml
reconfigurationObjectives:
  safety:
    - no_conflicting_committed_leaders
    - no_loss_of_acknowledged_majority_commits
    - no_unauthorized_old_member_writes
  availability:
    - foreground_write_success_rate_above_service_target
    - bounded_leader_election_unavailable_window
  progress:
    - new_member_catches_up_before_promotion
    - config_change_has_a_clear_committed_result
  recovery:
    - interrupted_change_can_resume_or_abort_safely
    - client_unknown_outcomes_are_reconciled
```

### Never Trade Correctness for p95

An invariant like "never confirm two reservations for the same seat" cannot be satisfied by being right **99%** of the time. That is a correctness requirement demanding authority and atomic conditional writes.

Conversely, p95/p99 latency and leader election time are **performance/availability targets**. Temporarily returning unavailable to protect safety is preferable to "succeeding" by confirming writes on two disconnected sides.

## 34. Safe Member Addition Runbook

Conceptual runbook; **always substitute your engine and version's official procedure**:

### Step 1 — Prepare

Record cluster name, consensus group, current voters, data replicas, leader, quorum, topology, and failure domains. Confirm backup/restore/recovery plans.

### Step 2 — Check Health

- Stable leader exists.
- No missing quorum.
- No other config change in progress.
- Replication lag and log retention are healthy.
- p99 latency/timeouts are within acceptable bounds.

### Step 3 — Prepare New Node

Verify identity/certificates, disks, network, version compatibility, failure-domain placement, monitoring, and ensure no stale cluster data is reused accidentally.

### Step 4 — Join With Appropriate Role

Where supported, add as a learner/non-voter first; otherwise follow the documented voter-addition procedure. Never raise quorum with multiple unready nodes at once.

### Step 5 — Catch Up

Wait for snapshot/log sync to reach protocol milestones; verify not just received, but required durable/applied state. Evaluate throughput and ability to keep up with live write rates.

### Step 6 — Promote / Reconfigure

Invoke the consensus membership API; use joint consensus or the sequential protocol per implementation. Never deploy a new config independently per node.

### Step 7 — Verify Commit

Read back the committed membership version, voter set, leader/term, and new quorum. If the admin command timed out, **inspect current state** before retrying or issuing new changes.

### Step 8 — Measure Service Impact

Monitor write/read latency, error rates, stale config redirects, idempotent retries, transaction aborts, and duplicate business effects.

### Step 9 — Clean Up and Update Docs

Document the new config, updated rollback plan, routing rules, placement/failure domains, and quorum alerts.

### Step 10 — Verify Failure Tolerance

Verify **which node/AZ combinations** the cluster tolerates after the change rather than assuming "higher N is good."

## 35. Safe Member Removal/Replacement Runbook

1. Check whether the member to remove is currently **leader** or holds the sole copy/needed replica for any scope.
2. Verify remaining voters/replicas still meet quorum and durability targets after removal.
3. If it is leader, perform an official leadership transfer where appropriate.
4. If replacing a host, **add and catch up the replacement first** within protocol rules.
5. Remove via the membership API / consensus configuration change.
6. Verify the reconfig commit version; do not rely on admin command timeouts.
7. Confirm the old member is fenced from voting and committing.
8. Refresh routing, driver discovery, and firewalls/credentials as needed.
9. Wipe disks or release the host only after verifying authoritative history is safe.
10. Run read/write probes and recovery checks; archive audit records.

### Shortcuts You Must Never Take

```text
Kill old leader
Delete its disk
Edit peer list on surviving nodes
Start a restored node with an old cluster snapshot
Assume all commits are intact
```

This sequence is never a safe general procedure. It bypasses quorums, committed membership, log catch-up, and idempotency.

## 36. When Reconfiguration Gets Stuck

### Symptom A — No Leader

Check:

- Which config are voters currently on?
- Can a majority communicate?
- Is a new node counted as a voter before coming online?
- Are there election storms or clock/network issues?

Never force-promote an old node by editing files without an official recovery protocol.

### Symptom B — New Member Fails to Catch Up

Check networking, disks, snapshot progress, log retention, apply throughput, TLS/auth, and version compatibility.

If required logs aged out of retention, resnapshot per engine procedure. Never grab an arbitrary snapshot lacking a clear checkpoint and replay blindly.

### Symptom C — Admin Change Times Out

Read committed membership/config version from the authority to see if the command succeeded. Retry only per API semantics—never submit a different config version number on a whim.

### Symptom D — Client Writes Time Out

Distinguish `NOT_LEADER`, `NO_QUORUM`, `UNKNOWN_COMMIT`, storage timeouts, and transaction conflicts. Each requires different retry/verification behavior.

### Symptom E — Old Member Still Receives Requests

Check driver discovery, DNS/caches, direct node connections, protocol fencing, and APIs allowing stale reads. Prevent stale leaders from **faking commit ACKs** once they lose authority.

### Symptom F — Missing or Duplicate Business Effects After Reconfig

Collect ACK histories, operation IDs, commit terms, replica positions, failover/rollback logs, and outbox/consumer logs. Reconcile from authoritative sources rather than picking the largest timestamp.

## 37. Lab Fault-Injection Experiments

Simulate network partitions, crashes, or node kills only in **lab/staging with synthetic data**, never in production without explicit procedures and authorization.

### Scenario 1 — Add a Learner Under Write Load

```text
Old voters A,B,C
New learner D
Writer: 100 writes/s (example)
Reader: read-after-write checks
Fault: D network briefly delayed
```

Observe that D does not raise majority before promotion, the leader commits under the old quorum when protocol allows, snapshot/replay catches up, and main-traffic latency remains bounded.

### Scenario 2 — Promote While Learner Lags

In a test environment, induce lag on D and attempt promotion. Does tooling reject or warn? If allowed, how are availability and readiness affected? **Do not assume every protocol requires `appliedIndex == leaderIndex` at promotion time**; verify against official specs.

### Scenario 3 — Partition During Joint Phase

```text
C_old={A,B,C}
C_new={C,D,E}
Phase=JOINT
Partition: {A,B} | {C,D,E}
```

Verify which operations can commit under **old majority AND new majority**; neither side may turn an old-only or new-only quorum into a valid commit.

### Scenario 4 — Leader Crash During Final Config Commit

Admin command times out and the leader crashes. After electing a new leader, which config does the system report committed? Did two leaders commit conflicting writes? Must the client verify the unknown outcome?

### Scenario 5 — Remove Leader With Active Session Writes

Client writes version 8 and receives an ACK under the selected concern. Transfer leadership / remove old member, then client reads back. Verify read-your-writes / linearizable reads per API—never equate secondary stale reads with source durability.

### Scenario 6 — Rejoin a Removed Node

Bring the removed node back onto the network with its old disk/logs. Verify it cannot reclaim voter/leader roles once removed, and direct connections are redirected or rejected per protocol.

### Scenario 7 — Rolling Upgrade Plus Reconfig

Test upgrades separately, membership changes separately, and then combined transitions across supported version matrices. Observe election rates, log catch-up, and client timeouts.

### Scenario 8 — Multi-Region Latency/Partition

Simulate WAN delays preventing a remote-region voter from responding on time. Determine which group retains majority and measure commit latency under that layout.

## 38. Histories and Evidence for Analyzing Transition Risk

Minimal operation log:

```json
{
  "runId": "membership-test-001",
  "operationId": "OP-42",
  "clientId": "C07",
  "kind": "WRITE",
  "key": "orders/ORD-1001",
  "expectedVersion": 7,
  "returnedVersion": 8,
  "invokedAt": "2026-11-14T10:00:00.100Z",
  "completedAt": "2026-11-14T10:00:00.190Z",
  "result": "COMMITTED",
  "servingNode": "A",
  "knownConfigVersion": 41,
  "knownLeaderTerm": 18
}
```

Config event log:

```json
{
  "runId": "membership-test-001",
  "changeId": "CFG-42",
  "phase": "JOINT_TO_NEW",
  "oldVoters": ["A", "B", "C"],
  "newVoters": ["C", "D", "E"],
  "newConfigVersion": 42,
  "decision": "COMMITTED",
  "commitReference": "term=19,index=12080"
}
```

These are **illustrative logging schemas**, not official structures of any SDK.

### Log Failed Requests Too

Logging only successful writes misses timed-out requests that committed or writes retried twice. Record:

- Request invocation/completion times.
- Result: committed, conflict, unavailable, retryable, unknown.
- Config/leader epoch the client thought it used.
- Actual serving node.
- Stable operation ID.
- Commit reference/log metadata if exposed by the API.
- Leader-change and membership-commit events.

### Clocks Across Machines Can Skew

To check linearizability, never just compare two unsynchronized client timestamps. Use a test controller enforcing explicit non-overlap: wait for write A's ACK before issuing read B.

A history showing zero counterexamples **does not formally prove every history is safe**; combine protocol contracts, fault injection, and recovery observation.

## 39. Checking With Concrete Numbers

### 39.1. 3 to 5 Voters

```text
Old {A,B,C}, Qold=2
New {A,B,C,D,E}, Qnew=3
```

If during the joint phase the protocol requires old majority **and** new majority, `{A,B,C}` provides:

- 3 old votes (meets 2).
- 3 new votes (meets 3).

It satisfies the count requirement if remaining members meet log/term rules. `{A,B}` has only 2 new votes and is **insufficient**.

### 39.2. 3 to 3 With One Shared Member

```text
Old {A,B,C}, Qold=2
New {C,D,E}, Qnew=2
```

`{A,B}` has an old majority yet **lacks a new majority**. `{D,E}` has a new majority yet **lacks an old majority**. Neither group may commit independently during the joint phase.

`{A,C,D}` satisfies:

```text
Old: A,C = 2/3
New: C,D = 2/3
```

yet must still obey protocol log/election rules, not just ACK counts.

### 39.3. 3 Down to 2 Voters

```text
Old {A,B,C}, majority 2
New {A,B}, majority 2
```

Once C is removed, cluster A+B cannot survive losing either A or B. Operators must record the change in **fault tolerance**, not merely "we still have two healthy nodes."

### 39.4. Two Data Voters and One Arbiter

```text
Voters A,B,C(arbiter), majority votes 2
Data copies A,B
```

When B is down, A+C may satisfy certain election conditions, yet **two data copies do not hold new changes**. ACKs requiring multiple data-bearing replicas must be evaluated separately.

## 40. Common Misconceptions

| Misconception | Why is it wrong? | Correct understanding |
|---|---|---|
| "Adding a node always raises HA immediately." | Majority can increase before the node is ready | Learner/catch-up then promote per protocol |
| "A 5-machine cluster has 5 voters." | May include read replicas, observers, or arbiters | Distinguish roles |
| "5 voters means 5 data copies." | Voters may not be data-bearing | Verify durability separately |
| "Two configs sharing a node are safe." | Old/new majorities can still be disjoint | Safe reconfiguration protocol |
| "Editing peer files on each host suffices." | Nodes apply different configs out of sync | Consensus membership API |
| "Joint consensus is OR of two majorities." | Must satisfy both configs per protocol | Old AND new quorums during joint |
| "Every Raft engine uses joint consensus." | Single-step variants exist with specific rules | Read the exact implementation |
| "Changing just one node needs no protocol." | Config-commit races still occur | Use official APIs |
| "Learner copied snapshot = ready to vote." | May not have replayed/applied logs fully | Engine readiness checks |
| "Leader transfer = remove member." | Membership can stay unchanged | Separate role change from config change |
| "Green ping = healthy voter." | Ignores log/term/commit or TLS | Monitor readiness and quorums |
| "Removed node can still write locally since it has data." | No longer holds authoritative rights | Fencing / redirects |
| "Primary ACK = quorum commit." | Write concerns vary | Read exact ACK semantics |
| "Election majority = durability majority." | Arbiters vote without holding data copies | Separate elections from data replication |
| "During a partition, force config immediately." | Risks split-brain/rollbacks | Recover per protocol |
| "Admin command timeout = config did not commit." | ACK can be lost after commit | Read committed membership |
| "Having quorum makes all multi-shard transactions safe." | Transaction coordinators/isolation differ | Check transaction semantics |
| "Cassandra, Redis, and MongoDB all reconfig like Raft." | Protocols and roles differ | Read version-specific engine docs |
| "DynamoDB users manage voter membership." | Managed service abstracts internals | Focus on APIs and region semantics |
| "Cluster healthy afterward means zero lost writes." | Rollbacks, stale reads, side effects may remain | Reconcile ACK history and data |
| "Restoring an old snapshot creates a valid new member." | Cluster identity/log history differs | Join/restore per procedure |
| "One clean test run is a formal proof." | Does not cover all partitions/failovers | Contract + history + fault tests |

## 41. Practice Exercises

### Exercise 1 — Basic Majorities

Compute majority for 2, 3, 4, 5, and 7 voters. Does a 4-voter cluster with two live nodes have quorum? Compare with a 3-voter cluster with two live nodes.

### Exercise 2 — Learners

Cluster A/B/C plans to add D. D has received logs through 10,000, while the leader committed 10,500 and D applied only through 9,800. Why should D not be promoted simply because snapshot copy finished? What else must be checked?

### Exercise 3 — Two Disjoint Majorities

`C_old={A,B,C}`, `C_new={C,D,E}`. Identify one majority from each config that do not intersect. Explain the risk if each side commits independently under its own config.

### Exercise 4 — Joint Consensus

Using old/new from Exercise 3, evaluate `{A,B}`, `{C,D,E}`, and `{A,C,D}`. Which satisfies **old majority AND new majority**? Why is counting majorities still insufficient if logs/terms are invalid?

### Exercise 5 — Admin Config Timeout

An admin requests removing A; the command times out, yet the new config version may have committed. Why must you not immediately run force-reconfig? List the state checks to perform.

### Exercise 6 — Removing a Member

A 3-voter group A/B/C wants to remove C without replacement. Compute fault tolerance before and after. If B later dies, how will the system handle writes requiring a majority?

### Exercise 7 — Elections and Durability

A MongoDB replica set has two data-bearing members and one arbiter. When one data secondary dies, how can election quorums and majority write conditions differ? Why does an arbiter not replace a data replica?

### Exercise 8 — Old Leader Rejoining

A was leader in term 18; after a partition, B was elected in term 19. A still receives a write from an old client. What must servers/drivers do to avoid producing a conflicting authoritative history?

### Exercise 9 — Unknown Commit

A client sends `INCR balance +100`; the cluster commits it, yet the ACK is lost during a leader change. Design `operationId`, a request ledger, and retry handling without double-incrementing.

### Exercise 10 — AZ Placement

5 voters are placed AZ-1:2, AZ-2:2, AZ-3:1. Can the system survive losing any single AZ? Can it survive losing AZ-1 and AZ-2 simultaneously? Why is "5 voters" insufficient to evaluate all failure domains?

### Exercise 11 — Config Change During a Partition

During a joint phase requiring old majority 2/3 and new majority 2/3, the network splits `{A,B} | {C,D,E}`. Which side satisfies both majorities without exchanging messages? Should the system prioritize safety or confirm invalid writes?

### Exercise 12 — MongoDB Reconfig

An admin wants to add a MongoDB secondary. List the questions about `votes`, `priority`, oplog, initial sync, write concern, and compatibility that must be answered before making it a voter.

### Exercise 13 — Redis Sentinel vs. Raft

Explain why Sentinel failover quorums do not automatically create Raft-style consensus commits for every Redis `SET`. What facts must you check to know whether an ACKed write can be lost across failover?

### Exercise 14 — Redis Cluster

Adding a node to Redis Cluster without assigning slots yet: what changed in membership, and what has **not** changed in data ownership? After resharding, how should clients handle `MOVED`/`ASK`?

### Exercise 15 — Cassandra Bootstrap

A new node is streaming token ranges. What details about replica placement, CL, hints/repair, active topology, and streaming rate are needed to conclude the node addition is safe?

### Exercise 16 — Control Plane Loses Quorum

A metadata group loses its majority, while data nodes stay up with cached routes. Which APIs may keep working and which changes may block? Why should you avoid one blanket conclusion for all requests?

### Exercise 17 — Multi-Shard Transactions

A two-shard transaction is in prepare when shard S1 changes leaders and removes a member. List possible pending/unknown transaction states and how the coordinator must recover the commit decision.

### Exercise 18 — Restoring Snapshots

A cluster has committed through index 1200; an old snapshot at index 1000 is restored as a second cluster with the same namespace accepting writes. What happens if both clusters accept traffic? Design authority and cutover safeguards.

### Exercise 19 — Rolling Upgrades

A team plans to upgrade MongoDB versions, add two voters, and reshard all on the same day. Separate the sequence of steps, readiness checks, and hard-to-debug failures caused by combining them.

### Exercise 20 — Test Plan and Report

Design a lab with old voters A/B/C and learner D, then promote D and remove A. Inject network delays, a leader crash, and an admin timeout. Record operation histories, config versions, terms, commit indices, write ACKs, and read results. Write a **scoped** conclusion without claiming "all possible bugs have been disproven."

## 42. Decision Checklist Before Any Membership Change

1. **Whose membership is changing?** Control-plane voters, shard replicas, slot owners, or read replicas?
2. **What is the currently committed configuration?** Voter IDs, roles, leader term, version, commit index?
3. **What are the old and new quorums?** Any risk of raising majority before new members are ready?
4. **Which reconfiguration protocol does the engine use?** Joint consensus, one-at-a-time, or another mechanism?
5. **Has the new node caught up?** Received/durable/applied positions, snapshots, and log retention?
6. **Is the node to remove currently leader or the sole data replica for any scope?**
7. **Do failure domains** genuinely improve after the change?
8. **Do the application's read/write ACKs** align with quorum/durability targets?
9. **Are long-running transactions** or other resharding operations in flight?
10. **If the network fails mid-transition**, which operations does the protocol allow or block?
11. **If an admin command times out**, is there a clear way to inspect committed config?
12. **Do clients/drivers** handle leader refreshes, stale metadata, idempotency, and unknown-commit recovery?
13. **Do backups/recovery** account for cluster authority, membership identity, and log history?
14. **Are TLS/credentials/permissions** managed for both new and removed nodes?
15. **Do monitoring and runbooks** measure elections, quorums, lag, p99, failed writes, and post-transition data integrity?

If any critical question remains unanswered, never alter the voter set solely because a new node is online.

## 43. Summary

**Cluster membership, configuration changes, and transition risks** are write-authority safety problems, not just infrastructure operations. The same data can reside on multiple nodes, yet there must be agreement on **who may vote, which leader holds authority, which quorum commits writes, and when a new configuration takes effect**.

Key takeaways:

1. **Node, voter, learner, and data-bearing replica are distinct roles.** Counting machines is insufficient to judge quorums or durability.
2. **Majorities depend on the committed configuration.** Adding voters can raise quorum thresholds before new nodes catch up, reducing availability.
3. **Configuration changes must use a safe protocol.** Joint consensus or consensus-managed sequential transitions prevent old and new majorities from independently confirming conflicting histories.
4. **Catching up before promotion** lowers risk; finishing a snapshot copy does not mean a new node is ready to vote, read, or lead.
5. **Removing or restoring members requires fencing.** A running old node does not imply remaining write authority; an old snapshot does not form an authoritative cluster.
6. **ACKs and durability must be separated.** Local ACKs, election majorities, and majority data replication are not synonymous; arbiters can vote without storing data copies.
7. **Reconfiguration affects clients and transactions.** Stale leaders, unknown commits, non-idempotent retries, long-running transactions, and shard ownership all need dedicated handling.
8. **Do not apply one algorithm to all NoSQL systems.** MongoDB, etcd, Redis Sentinel/Cluster, Cassandra, Elasticsearch, and managed services have distinct membership and failure semantics.
9. **Tests must include mid-transition failures.** Network partitions during joint configs, leader crashes, admin timeouts, stale routers, rejoining old nodes, and post-commit rollbacks are what matter.

Before adding, removing, or replacing a cluster member, answer:

> "**Which configuration is validly committed, which quorum protects ACKed writes, how far has the new node caught up, and if the network splits mid-transition, could two authorities both commit conflicting data?**"

Only when these questions are addressed through **official membership protocols, write-authority controls, progress observability, and conditional recovery** can a NoSQL cluster scale or replace members while preserving data-history correctness.
