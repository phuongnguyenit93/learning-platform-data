# Starting, Stopping, and Determining Node Serving State

## 1. Introduction: A Running Process Does Not Mean a Serving Node

A NoSQL cluster has three nodes, and a Java application uses a connection pool to read and write data. The operations team restarts `db-node-2`. After 10 seconds, the OS reports the process `active`, the TCP port is open, and the container shows `Running`. The load balancer immediately puts the node back into the serving pool.

Moments later, several requests time out because the node is still replaying logs, downloading snapshots, and catching up on replication. Those failures cause the driver to retry against the remaining nodes, slowing down the entire cluster.

~~~text
10:00:00 Process started
10:00:03 TCP port opened
10:00:05 TLS handshake succeeded
10:00:08 Node registered in cluster membership
10:00:40 Replica still syncing data
10:01:15 Node caught up within allowed lag
10:01:30 Read/write readiness confirmed
~~~

**There is no reason to treat those six milestones as a single point in time.**

An even more dangerous scenario: a node reports `UP`, yet the cluster has lost enough members to commit at the required consistency level; the API can connect, yet critical writes still must be rejected.

The lesson **"Starting, Stopping, and Determining Node Serving State"** belongs to the **Cluster Operations** chapter of the **Database No SQL** module. Its goal is to establish an operational procedure that determines exactly when a node may enter traffic, when it may be stopped, and when an action must be deferred to avoid corrupting data or losing availability.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish **process, network, TLS, membership, replication, data recovery, read readiness, and write readiness** states.
2. Explain why *liveness*, *startup*, *readiness*, and *cluster health* are not a single measurement.
3. Describe the steps of bootstrap, restart, recovery, rolling restart, graceful shutdown, and decommission.
4. Verify safety preconditions involving quorum, leadership, replication lag, and data ownership before stopping a node.
5. Analyze node state across Cassandra, MongoDB replica sets, Redis Sentinel/Cluster, Elasticsearch/OpenSearch, Couchbase, and managed services like DynamoDB.
6. Design Kubernetes startup/readiness/liveness probes without causing restart loops.
7. Distinguish successful driver/server selection from actually succeeding business read/write operations.
8. Write a runbook with proceed, pause, rollback, and final verification gates.
9. Build a Java model representing serving readiness with explicit rejection reasons.
10. Design fault-injection tests verifying the cluster never serves unsafe data when a node starts up or shuts down.

---

## 2. "Node State" Has Multiple Layers

| Layer | Question | Example signals |
|---|---|---|
| **Process** | Is the process running? | `systemctl is-active`, process/container status |
| **Transport** | Is the service port reachable? | TCP connect |
| **Security** | Is the TLS peer valid and authentication succeeding? | TLS handshake, certificate identity |
| **Protocol** | Does the server understand client requests? | Ping/hello/health command |
| **Membership** | Does the node belong to the right cluster? | Gossip/cluster topology/replica-set membership |
| **Ownership** | Which shards/ranges does the node own? | Token ranges, slot ownership, shard allocation |
| **Recovery** | Have WAL/oplog/replay/checkpoints/flushes finished? | Recovery/sync progress |
| **Replication** | Has the node caught up within policy limits? | Lag, sync state, applied position |
| **Role** | Is the node leader/primary, follower/secondary, or replica? | Role state, term/epoch |
| **Read eligibility** | Can the node serve the requested read type? | Read preference, consistency, shard availability |
| **Write eligibility** | Can the node accept/commit writes per contract? | Primary/leader, quorum, slots, disk/ACL |
| **End-to-end service** | Does the application still meet SLOs and data correctness? | Successful request rate, p99, error budget |

No single check command can replace this entire table. In particular, `ping` can succeed even while a node is recovering or unable to serve part of the keyspace.

### 2.1. Readiness Is a Conditional Statement

Instead of saying "the node is ready," be explicit:

> "This node is eligible to serve **point reads** at the configured consistency and read preference, for the partitions it owns, at the time of inspection."

Or:

> "The cluster can currently commit writes at the application's write concern/consistency level, with no recovery or reconfiguration violating policy."

Readiness depends on the **operation class**, not just the process.

### 2.2. Node Health Differs from Cluster Health

Three running nodes isolated by a network partition can form a cluster with no quorum; conversely, one node reporting unavailable may leave the remaining nodes able to serve many operations.

---

## 3. Node Lifecycle Model

A conceptual state machine:

~~~mermaid
flowchart TD
    OFF["STOPPED"] --> START["STARTING"]
    START --> NET["TRANSPORT_READY"]
    NET --> JOIN["JOINING_CLUSTER"]
    JOIN --> REC["RECOVERING / CATCHING_UP"]
    REC --> READY["SERVING_ELIGIBLE"]
    READY --> DEG["DEGRADED"]
    DEG --> READY
    READY --> DRAIN["DRAINING"]
    DEG --> DRAIN
    DRAIN --> OFF
    START --> FAIL["FAILED"]
    JOIN --> FAIL
    REC --> FAIL
    DRAIN --> FAIL
    FAIL --> START
~~~

This is a **mental model**, not standardized state names across all NoSQL engines.

### 3.1. `STARTING`

The process reads config, authenticates secrets, opens storage, recovers metadata, and initializes logs and listeners. Many engines do not open client ports yet during this stage.

### 3.2. `TRANSPORT_READY`

TCP/TLS connections succeed, yet the node may not have joined the cluster, caught up on replication, or become eligible for writes.

### 3.3. `JOINING_CLUSTER`

The node exchanges membership/discovery messages, receives roles/ownership, and may wait for elections or metadata consistency.

### 3.4. `RECOVERING/CATCHING_UP`

Replays WAL/commit logs, downloads snapshots, syncs shards, rebuilds indexes, runs anti-entropy, or applies missing replicated writes.

### 3.5. `SERVING_ELIGIBLE`

Operational gates confirm the node can accept defined request classes. It may be read-ready only (not write-ready), or ready only for certain shards.

### 3.6. `DEGRADED`

The node is running but fails one or more full criteria: high replica lag, nearly full disk, missing shards, throttling, or lost connectivity to part of the cluster.

### 3.7. `DRAINING`

The node stops accepting new requests via the appropriate mechanism, waits for or signals in-flight work, flushes logs/buffers, and prepares to leave traffic or topology.

### 3.8. `FAILED/STOPPED`

`STOPPED` can be an intentional outcome; `FAILED` is an unrecovered fault. Never treat these two states as equivalent in alerting and incident response.

---

## 4. Liveness, Startup, and Readiness: Three Distinct Purposes

### 4.1. Liveness: Should the Process Be Restarted?

Liveness should detect a hung process that cannot recover on its own. An overly aggressive `livenessProbe` can restart a node while it is legitimately bootstrapping or running compaction, triggering a **crash loop**.

### 4.2. Startup: Is It Still Within a Valid Startup Window?

Startup probes protect engines that need long log replay or SSTable/segment loading times. They keep the orchestrator from enforcing liveness checks too early during boot.

### 4.3. Readiness: Should Traffic Be Sent to the Node?

Readiness can report `false` while the process runs normally and catches up on data. This is **expected behavior**, not necessarily a fault requiring a restart.

### 4.4. Readiness Is Not a Binary 0/1 for All Operations

A replica may be ready for eventual reads yet ineligible for writes or strongly consistent reads. Load balancers and drivers must understand endpoint roles and consistency rather than relying on one generic `healthy` bit.

### 4.5. The Cluster Can Serve Even If One Node Is Not Ready

Availability is a property of topology, quorum, and access patterns. Never mark the **entire** API unavailable just because one node is draining, as long as the cluster still satisfies its contract.

---

## 5. Minimum Preconditions Before a Node Receives Traffic

A reasonable check list depending on engine:

1. The process runs the approved binary and version.
2. Config and identity belong to the **correct cluster and environment**.
3. No storage corruption or recovery error blocks serving.
4. TCP/protocol endpoints respond and TLS certificates validate.
5. Authentication, authorization, and role mappings are intact.
6. Membership/topology is not split or inconsistent.
7. Shard/slot/range ownership is confirmed.
8. Node role matches the driver's read/write operation type.
9. Recovery/replication catch-up meets policy thresholds.
10. Sufficient peers/quorum exist for the required consistency/write concern.
11. Disk, memory, CPU, and I/O headroom are outside danger zones.
12. No maintenance lock or routing drain marks the node off-limits.
13. Drivers can discover the node via its advertised address.
14. A **safe, bounded canary operation** succeeds as defined.
15. Metrics/alerts show no stale data, stuck recovery, or retry storms.

Not every engine exposes every metric; the crucial rule is **never fabricate a guarantee when the underlying signal is missing**.

---

## 6. Quorum and Roles: An Alive Node May Still Not Accept Writes

### 6.1. Consensus-Based Replica Groups

For a group of **5 voting members**, majority quorum is:

\[
q=\left\lfloor\frac{5}{2}\right\rfloor+1=3.
\]

If only 2 voting members can reach each other, the group cannot achieve consensus quorum under standard protocols even if both processes answer pings.

### 6.2. Do Not Lump All NoSQL Engines into Raft

- MongoDB replica sets have their own election/voting and write concern semantics.
- Cassandra uses replication/consistency levels and its own membership mechanics, not a single global leader per cluster.
- Redis Sentinel/Cluster uses its own failure detection and failover; asynchronous replication does not equal a durable quorum commit.
- Elasticsearch uses cluster-manager elections and shard-level allocation/replica behavior.
- DynamoDB is a managed service; users do not operate storage-node quorum directly.

### 6.3. Per-Operation Quorum Differs from Node State

For example, with RF=3 in Cassandra and an operation requiring `LOCAL_QUORUM`, if too few matching replicas exist in the local DC, writes can become unavailable. Another node elsewhere in the cluster cannot immediately substitute for the missing key-range replica.

### 6.4. Readiness Must Reflect the Actual Contract

A follower may serve local eventual reads, yet cannot promise linearizable reads just because it is online. In leader-based systems, strong reads may require the leader or a freshness-verifying protocol.

### 6.5. Never Disable Quorum Arbitrarily to "Save Availability"

Weakening write concern or consistency alters durability and consistency contracts, creating acknowledged-but-lost writes. That is a business/risk decision, never a routine step in a restart runbook.

---

## 7. Starting a Node: Common Internal Steps

~~~mermaid
sequenceDiagram
    participant O as Orchestrator
    participant N as NoSQL node
    participant P as Cluster peers
    participant M as Monitoring/Driver
    O->>N: Start process
    N->>N: Validate config, secrets, storage
    N->>N: WAL/journal/checkpoint recovery
    N->>P: Discover membership/topology
    P-->>N: Role/range/shard metadata
    N->>P: Replication catch-up / streaming
    N->>N: Warm caches / indexes as needed
    N-->>M: Readiness eligible by policy
    M->>N: Bounded canary operation
    N-->>M: Success
    Note over N,P: Node can begin serving approved workload
~~~

Exact ordering differs by engine; many steps run concurrently.

### 7.1. Check Version and Storage Compatibility

A node may refuse to open files if the binary and on-disk format are incompatible. Never swap binaries manually to "bypass" migration guards.

### 7.2. Load Credentials and Certificates

If the TLS truststore, private key, or secret is wrong, a node may start its process yet fail to handshake with peers. Readiness checks should distinguish peer-auth errors from data recovery.

### 7.3. Replay Logs

Crash recovery may replay journals, WALs, or commit logs before allowing writes. Duration depends on log size, disk speed, and the prior checkpoint state.

### 7.4. Restore Membership

The node must verify cluster ID, peer addresses, epoch/term, shard ownership, and replication role. If it joins the wrong cluster, a running process is a severe incident.

### 7.5. Catch Up on Data

A replica offline for 6 hours may need to replay source history or run a full resync/snapshot. An open port does not prove it has up-to-date data.

### 7.6. Warm-Up Is Not Always an Absolute Gate

Cold caches can hurt p99, yet not every system must load its entire working set into RAM before marking ready. Set thresholds based on SLOs, capacity, and safety.

---

## 8. Distinguishing Restart, Bootstrap, Replace, and Rejoin

| Action | Meaning | Risks / conditions |
|---|---|---|
| **Restart existing node** | Process stops and restarts with existing data volume and identity | WAL recovery, stale replica, cert/version |
| **Bootstrap new node** | New node receives data and ownership | Streaming, disk/network, token/shard assignment |
| **Rejoin** | Former member rejoins the cluster | Membership epoch, stale logs, cluster identity |
| **Replace node** | New node assumes a failed member's identity/ownership per protocol | May need re-seeding; avoid duplicate owners |
| **Decommission** | Controlled removal of a node from topology | Data migration and peer capacity |
| **Force remove** | Removes an unrecoverable member via special procedure | Data availability / durability risk |
| **Disaster restore** | Restores data/cluster from backups and logs | RPO/RTO, replay, consistency, deletion state |

**Never treat `stop` + wipe data directory + `start` as a normal restart.** It can create a brand-new node identity, break storage identity, or cause durable data loss.

### 8.1. Restarts May Preserve Membership

A node temporarily offline and restarted may retain ownership; you must still verify offline duration, token/shard ownership, replica history, and freshness.

### 8.2. Bootstrapping Consumes Capacity on Both Source and Target

A new node streams data from healthy peers; source peers incur extra disk, network, and CPU load while streaming.

### 8.3. Replacements Must Follow Engine Rules

MongoDB, Cassandra, Elasticsearch, Redis Cluster, and Couchbase all follow different protocols. Never copy "replace token/node ID" steps between products.

---

## 9. Controlled Startup Procedure

### 9.1. Before Starting

- Confirm change/incident ID, owner, and maintenance window.
- Know the cluster topology and replica placements.
- Verify no conflicting recovery, decommission, or upgrade is running.
- Verify backup/restore paths and data protection requirements.
- Check disk headroom on both the target node and peers.
- Verify certs, secrets, ports, DNS, and advertised addresses.
- Verify binary, config, and feature compatibility.
- Define **success criteria** and **stop criteria**.

### 9.2. Start the Process

Use the deployment's service manager or orchestrator—never launch a second manual process outside supervision that touches the same data directory.

### 9.3. Monitor Startup Progress

Watch structured logs, membership, recovery, replication progress, I/O saturation, memory/GC, network, and handshake errors. Never just run `sleep 30`.

### 9.4. Verify Data and Role

Allow routing only once the node is eligible for the intended operation classes.

### 9.5. Ramp Traffic Gradually

Where load balancers or drivers support it, ramp traffic incrementally; watch p95/p99, error rates, retries, per-node CPU/I/O, and cache warm-up.

### 9.6. Conclude Based on Evidence

Record timestamps for process start, join, catch-up, eligibility, and SLO attainment. If the node fails gates, report degraded/blocked rather than logging "startup success."

---

## 10. Stopping a Node: Stop, Drain, and Decommission Are Three Different Concepts

### 10.1. Stop

Terminates the process, e.g., via an appropriate signal from the service manager. The cluster may temporarily mark the member offline while retaining its data ownership and membership.

### 10.2. Drain

Instructs the node to stop accepting new requests or finish internal tasks per protocol. This can include:

- Removing the node from load balancers or driver routing.
- Halting new writes.
- Waiting for in-flight requests within a deadline.
- Flushing buffers/logs depending on the engine.
- Gracefully closing client connections.
- Coordinating with peers and leader/replica roles.

**The word "drain" means different things across tools.** For instance, Cassandra's `nodetool drain` focuses on stopping writes and flushing memtables prior to shutdown; it is **not** equivalent to an HTTP load-balancer drain or a topology decommission.

### 10.3. Decommission

Removes a node from the cluster per protocol, typically streaming ownership/data away and updating membership. It can consume heavy network/disk I/O and permanently alter topology.

### 10.4. Deleting a Pod or VM Is Not a Decommission

Deleting a VM without adjusting membership/ownership properly can leave a "ghost member" or unrecovered missing shards/replicas.

### 10.5. When Is a Simple Stop Appropriate?

A rolling restart of a member whose data volume and identity are preserved, within a topology with sufficient redundancy, is completely different from permanently removing a node from the cluster.

---

## 11. Graceful Shutdown: What Must Happen?

~~~mermaid
flowchart TD
    A["Maintenance approved"] --> B["Check cluster quorum / redundancy"]
    B --> C["Prevent new traffic to target"]
    C --> D["Wait for inflight work / transfer role"]
    D --> E["Engine-specific drain / checkpoint"]
    E --> F["Stop service process"]
    F --> G["Verify peers continue serving"]
    G --> H["Start or decommission according to plan"]
~~~

### 11.1. Quiescing Is Not a "Sudden Kill"

A server can receive a stop signal and finish active requests during a grace period. If the orchestrator kills the process immediately, in-flight operations can be aborted mid-way.

### 11.2. Which Timeouts Apply?

You may have:

- Application HTTP/gRPC request deadlines.
- Database driver socket/read timeouts.
- Connection-pool drain timeouts.
- Kubernetes termination grace period.
- Database engine shutdown timeout.
- Replication/leadership transfer timeout.

Never apply a single 5-second timeout everywhere. Specifically, a write committed on the server whose client disconnects before receiving the ACK has an **unknown outcome** and must not be blindly retried if it causes side effects.

### 11.3. Transfer Roles Before Stopping

In leader/primary architectures, use an **engine-supported step-down / leadership transfer** mechanism to minimize disruption. This must respect quorum/lag conditions; never force an election when peers are unready.

### 11.4. Flushing Is Not Equivalent to Committing

Engines implement WAL durability, checkpoints, and memtable flushes with different semantics. Never promise "graceful shutdown = RPO 0 across all failure modes."

### 11.5. After Stopping

Observe the cluster long enough to verify elections, replica lag, routing, error rates, p99, and disk/network health. A node stopping cleanly while overloading its peers is still a failed operational change.

---

## 12. Forced Stops and Crash Recovery

### 12.1. Cases Where Draining Is Impossible

- Unresponsive process.
- Host power loss.
- Disk/controller failure.
- Network partition.
- OOM kill.
- Preempted VM or Pod eviction.

In these cases, follow a **recovery runbook**—never treat the stop as "clean."

### 12.2. WAL / Journal Replay

After restarting, the storage engine uses logs and checkpoints to recover committed data per its durability contract.

### 12.3. Unknown Write Outcomes

A request sequence:

~~~text
Client -> node: write transaction K
Node commits write
Node crashes before ACK reaches client
Client observes timeout
~~~

The client must never assume "the write definitely failed" and issue a fresh business operation without an idempotency key.

### 12.4. Avoid Restart Storms

If liveness is overly sensitive, the process crashes and restarts repeatedly mid-replay. Each restart lengthens RTO and increases I/O pressure on peers.

### 12.5. Never Delete Logs to Boot Faster

Manually deleting WALs, commit logs, oplogs, or SSTables can destroy data or recovery points. Use only engine-supported recovery tools under DBA/SRE authorization.

---

## 13. Rolling Restarts: The "One Safe Group at a Time" Principle

A cluster with sufficient redundancy can update nodes sequentially instead of taking the entire cluster down at once.

### 13.1. Before Each Node

1. Verify the cluster is healthy under the operation contract.
2. Confirm no required quorum or replicas are already missing.
3. Confirm no other maintenance is occurring in the same failure domain.
4. Identify the target's role and the impact of losing it.
5. Verify remaining nodes have capacity to serve the load.
6. Verify rollback and on-disk data-format compatibility.

### 13.2. Each Iteration

~~~text
Check gates -> Drain target -> Stop -> Start
            -> Join -> Recover -> Ready -> Observe
            -> Proceed to next node
~~~

### 13.3. Never Apply "One Node at a Time" Blindly

If a shard has only two copies and one is already broken, stopping the remaining copy is dangerous even though you are technically stopping only one node. Safety gates must inspect **actual placement and replica health**.

### 13.4. Never Restart All Voter Nodes Simultaneously

In consensus clusters, stopping too many voting members at once eliminates the ability to elect a leader or commit writes.

### 13.5. When to Pause Before the Next Node?

If replica lag has not subsided, the node has not reclaimed full ownership, write p99 misses SLO, or shards remain under-replicated, **do not advance to the next node**.

---

## 14. Example: Budgeting Availability Maintenance

Suppose a replica group has RF=3 and the application requires 2 replicas to respond per the protocol.

~~~text
Replica A: healthy
Replica B: healthy
Replica C: healthy
~~~

If A is stopped for restart, B+C can still satisfy the two-replica requirement assuming valid networking and placement.

However, if B is stopped before A catches up:

~~~text
Replica A: recovering
Replica B: down
Replica C: healthy
~~~

Only one replica can participate. Even though process A is alive, writes and reads at the required consistency level may fail.

### 14.1. Check by Data Range

A single node holds many partitions with varying replica placements. Node-count-only checks can miss an under-replicated keyspace.

### 14.2. `R + W > N` Does Not Prove Linearizability by Itself

Quorum overlap is one piece of many consistency designs; you also need protocols governing write/read versions, membership, and commit semantics.

### 14.3. Is Graceful Degradation Permitted?

Some business workflows tolerate stale reads or brief write unavailability; others do not. Runbooks must obey SLOs and consistency policies—never downgrade guarantees just to finish maintenance faster.

---

## 15. Cassandra: `UP`, `NORMAL`, and Serving Reality

In Cassandra, `nodetool` commands expose membership and ownership, interpreted for your exact version and topology:

~~~bash
nodetool status
nodetool netstats
nodetool compactionstats
nodetool tpstats
~~~

These are illustrative diagnostic commands; exact output formats and permissions depend on deployment.

### 15.1. Status Codes in `nodetool status`

Usually two letters appear side by side:

- Liveness state: `U` (Up), `D` (Down).
- Membership state: `N` (Normal), `J` (Joining), `L` (Leaving), `M` (Moving), depending on version/protocol.

Example:

~~~text
UN  10.0.0.11  ...
UJ  10.0.0.12  ...
DN  10.0.0.13  ...
~~~

`UN` means Up/Normal via gossip; it **does not prove** every read/write at all consistency levels succeeds or that every replica is fully repaired.

### 15.2. Joining and Bootstrap

`UJ` indicates a node is joining; data streaming and ownership transitions may still be underway. Do not send heavy production load before confirming completion per runbook.

### 15.3. Netstats and Streaming

`nodetool netstats` shows active bootstrap, repair, and streaming transfers. Inspect throughput, pending streams, and load on source nodes.

### 15.4. Additional Signals to Inspect

- Gossip reachability and schema agreement.
- Pending compactions and flushes.
- Read/write latencies and dropped messages.
- Disk pressure.
- Replication consistency.
- Internode and client TLS status.
- Repair and snapshot health.

### 15.5. `nodetool drain`

Cassandra provides `nodetool drain` to prepare for shutdown by stopping client writes and flushing memtables per engine semantics. After draining, do not treat the node as eligible for normal writes; follow the stop/start procedure for your Cassandra version.

### 15.6. `nodetool decommission`

Decommission removes the node from the ring and streams its ownership away. **Never use decommission instead of drain** when you only intend a rolling restart.

### 15.7. Long-Offline Nodes

If a Cassandra node stays offline past safe tombstone/repair horizons, do not simply start it and let stale data re-enter; replace or rebuild it per the repair runbook to prevent zombie data.

---

## 16. Cassandra: Read/Write Readiness by Consistency Level

An `UN` node can still fail operations because:

- It does not hold a replica for the queried partition.
- Required replicas are unreachable.
- A replica in a remote DC is unavailable.
- Compaction, disk I/O, or GC causes timeouts.
- Native client ports are misconfigured.
- Authentication, TLS, or schema differs.
- The coordinator accepts the request yet cannot satisfy the consistency level.

### 16.1. Coordinator Health Differs from Replica State

A client connects to a healthy coordinator, which must then contact replica nodes. A successful TCP connection to the coordinator **does not prove the operation will succeed**.

### 16.2. `LOCAL_QUORUM` Scopes to the Local DC

Seeing three live nodes across the whole cluster is insufficient if two sit in another DC and the local DC holds only one required replica.

### 16.3. Never Probe with Full-Table `SELECT`

Readiness probes must be lightweight, bounded, and never trigger scans or compaction pressure. Query a specific partition key with a strict deadline.

### 16.4. Benchmark After Restart

After bootstrapping, cold SSTable/page caches and repairs can elevate p99. Measure sustained performance before declaring full recovery.

---

## 17. MongoDB Replica Sets: PRIMARY, SECONDARY, and RECOVERING

MongoDB replica sets expose explicit roles and states. Useful tools:

~~~javascript
rs.status()
db.hello()
db.serverStatus()
~~~

A `hello` response reports server role and driver-facing readiness; `rs.status()` provides member-by-member operational state.

### 17.1. PRIMARY

The primary typically accepts replica set writes and standard strong/primary reads. Still, write readiness also depends on write concern, majority availability, disk health, authentication, and transactions.

### 17.2. SECONDARY

A secondary replicates and applies the oplog; it can serve reads under matching read preferences, subject to potential **staleness**. Secondaries do not accept writes like a primary.

### 17.3. STARTUP, STARTUP2, RECOVERING

The node may be initializing, running initial sync, or recovering; healthy process/TCP state does not mean it is eligible for reads or writes.

### 17.4. ROLLBACK or Resync

If histories diverge after a failover, a node may roll back or resync state. Never route freshness-sensitive reads to it just because its TCP port is open.

### 17.5. ARBITER

An arbiter participates in elections per configuration but **holds no data copy**. Never count an arbiter as a data-bearing replica capable of serving reads or writes.

### 17.6. Majority Elections

When a primary steps down, clients experience an election and server-selection window; drivers need appropriate retries and backoff for the operation class. A `mongod` process can be alive yet not primary.

### 17.7. Oplog Window

A secondary offline too long may fall out of the oplog window and require an initial sync. Never let a node serve stale data by ignoring recovery state.

---

## 18. MongoDB: Read/Write Readiness Must Follow the Client Contract

Example:

~~~text
Primary: healthy
Secondary A: lag 2 seconds
Secondary B: lag 90 minutes
Client readPreference: secondaryPreferred
```

If the application has a <5-second read freshness SLO, Secondary B must not be considered an eligible read target just because its role is `SECONDARY`.

### 18.1. Signals

- Primary/secondary state.
- Election term and topology changes.
- Per-member replication lag.
- Majority availability and write concern.
- Storage recovery and index readiness.
- WiredTiger cache and I/O pressure.
- Read preference, read concern, and session semantics.

### 18.2. Driver Server Selection

The MongoDB Java driver performs topology discovery and server selection. Monitor application errors such as server selection timeouts, retryable reads/writes, and unknown write outcomes.

### 18.3. Never Trigger Failover by Unplanned Primary Kill

A `stepDown` or maintenance action impacts the whole set. Execute only once a candidate secondary is eligible and election/majority safety are confirmed.

### 18.4. Canaries

A bounded read canary with matching consistency helps validate end-to-end paths, though it never replaces replica status and lag metrics.

---

## 19. Redis: Standalone, Sentinel, and Cluster Have Different States

### 19.1. Standalone Redis

`PING` returning `PONG` shows a connection reached Redis and the server answered that command. It does not prove persistence is healthy, memory has headroom, replication is intact, or application keys exist.

### 19.2. Sentinel

Redis Sentinel monitors primary/replicas and coordinates failover by policy. Check client discovery, the Sentinel-recognized primary, replicas, replica lag, and replication links.

### 19.3. Redis Cluster

Redis Cluster distributes hash slots with master and replica roles. Inspection commands:

~~~text
INFO replication
CLUSTER INFO
CLUSTER NODES
CLUSTER SHARDS
```

`CLUSTER SHARDS` is available on supported Redis versions; verify against your version.

### 19.4. What Does `cluster_state:ok` Say?

It is a cluster-state health indicator per Redis Cluster rules, yet **does not prove** all cache keys survived, pre-failover writes are durable, or clients handle redirects properly.

### 19.5. Hash Slots

Clients may receive `MOVED` or `ASK` during reconfiguration. If one slot/owner goes unavailable, a subset of keys fails even while other nodes still reply `PONG`.

### 19.6. Redis Cluster Topology Changes

When nodes leave or are replaced, failover or resharding manages slot ownership; stopping a master before its replica is eligible can make slots unavailable.

### 19.7. Replication Does Not Equal Absolute Durability

Redis replication is commonly asynchronous. After failover, some writes ACKed by the old primary may not have reached the promoted replica; never infer RPO=0 from `PING`, `ROLE`, or Sentinel promotion.

---

## 20. Redis: Graceful Stop and Cache-Dependent Applications

One Redis instance might hold:

~~~text
product:*        -> derived cache
session:*        -> session state
ratelimit:*      -> security counters
idempotency:*    -> deduplication data
queue:*          -> pending work
```

If a restart drops keys due to persistence policy, the impact varies sharply by namespace.

### 20.1. Derived Cache

A cold cache can multiply read load on the NoSQL source tenfold; prepare admission control and cache warm-up.

### 20.2. Sole State Store

If sessions, rate limits, idempotency keys, or queues live only in Redis, an unsafe stop/crash/restore loses business or security state—no longer a "harmless cache restart."

### 20.3. Shutdown Commands

Redis exposes shutdown flags, save/persistence options, and service-manager integration; never pass flags that skip persistence blindly just to restart faster. Understand RDB/AOF/replication/RPO.

### 20.4. Warm Cache Does Not Equal Cluster Safety

Redis `PONG` and rising hit rates do not verify idempotency ledgers, revoked tokens, or pending jobs are intact. Reconcile business state.

---

## 21. Elasticsearch / OpenSearch: Node Up Yet Shards Not Ready

In Elasticsearch/OpenSearch, a node starts and joins the cluster; data shards may still need recovery or relocation before indices are eligible.

Observation APIs:

~~~text
GET /_cluster/health
GET /_cat/nodes?v
GET /_cat/shards?v
GET /_cat/recovery?v
GET /_cluster/allocation/explain
```

Exact endpoints and fields vary by version.

### 21.1. `green`, `yellow`, `red`

- **Green:** primary and replica shards are allocated per cluster health semantics.
- **Yellow:** primary shards are allocated, yet some replica shards are not ready.
- **Red:** at least one primary shard is unassigned.

Do not equate Yellow with "all queries fail": many queries still succeed with reduced redundancy. Red can also affect only **a subset of indices**, rather than failing every cluster request.

### 21.2. Cluster-Manager Health vs Data-Node Health

Cluster-manager elections, cluster metadata, and shard allocation govern routing and recovery. A data node with a healthy process yet unready shards or incomplete join is not service-ready for the target index.

### 21.3. Disk Watermarks

Near-full disks can block shard allocation or trigger write blocks per engine/config. Inspect health status alongside filesystem metrics.

### 21.4. Search vs Indexing

A node may serve searches from primary shards while write/indexing paths are throttled or blocked. Probe each operation class separately.

### 21.5. Never Force Merge or Relocate Shards to Cure Every Readiness Failure

Those operations consume heavy I/O, disk, and network; diagnose the root allocation/recovery blocker with a runbook. A restarted node may simply need time to recover shards without destructive intervention.

---

## 22. Couchbase: Processes, Services, Buckets, and Rebalancing

Couchbase can run multiple services: Data/KV, Query, Index, Search, Analytics, etc. A node joining the cluster **does not guarantee every service on that node is ready to serve**.

### 22.1. Membership and Service Roles

Verify assigned node services, cluster state, and routing to target buckets and indexes.

### 22.2. Warm-Up

The Data service may need to warm caches/indexes from disk; applications may observe latency spikes or partial availability during warm-up depending on version and architecture.

### 22.3. Rebalance

Adding or removing nodes may require a rebalance. Stopping a process alone does not complete ownership or replica handoffs.

### 22.4. Failover

Certain topologies/protocols allow failover followed by rebalance/recovery. Node `healthy` status must be paired with vBucket/replica placement checks.

### 22.5. Observability

Use the Couchbase management UI, SDK diagnostics/ping, node/service metrics, and CLI/REST APIs for your version; verify data/replica service readiness, not just the web admin port.

---

## 23. Managed NoSQL: A Different Operational Scope

With **Amazon DynamoDB**, users do not directly start or stop internal storage nodes. What you monitor and manage includes:

- Table lifecycle states such as `CREATING`, `ACTIVE`, `UPDATING`, `DELETING` per API.
- GSI creation and backfill status.
- Request success, latency, and throttling.
- Region, endpoint, and IAM/TLS.
- Global table replication state and lag per mode.
- Backup, export, and restore status.

### 23.1. `ACTIVE` Table Does Not Replace End-to-End Health

An `ACTIVE` table can still suffer hot partitions, throttling, IAM denials, SDK timeouts, or GSI eventual lag.

### 23.2. Never Invent Internal Storage Nodes

Do not write a runbook saying `systemctl restart dynamodb-node`—customers do not manage underlying managed infrastructure like a self-hosted cluster.

### 23.3. Managed Caches Still Have Nodes and Failover Semantics

Managed Redis-compatible or search services still expose node/failover behaviors; client retries, routing, and restore RPO contracts must still be tested.

---

## 24. Kubernetes: Process/Container Running Differs from Pod Ready

A database StatefulSet pod may report:

~~~text
Pod phase: Running
Container state: Running
Readiness: False
Startup probe: in progress
Storage replay: 75%
```

This can be a **normal state** during recovery.

### 24.1. Startup Probe

Gives long bootstrap phases room to complete before liveness kicks in, preventing liveness restarts mid-replay.

### 24.2. Readiness Probe

Controls whether the Pod is included as a Service endpoint per policy. Database nodes must avoid premature traffic while recovering. Remember, however, that drivers may connect via **direct node addresses** bypassing Kubernetes Services, so Service readiness alone will not block all clients.

### 24.3. Liveness Probe

Should target **unrecoverable wedged processes**. Never define `liveness = entire cluster healthy`, or a network partition can cause every replica to restart simultaneously.

### 24.4. Termination Grace

`terminationGracePeriodSeconds` must cover signal handling, draining, and shutdown paths; setting it too short kills the process mid-shutdown.

### 24.5. `preStop` Hook

Hooks can assist draining and endpoint removal, yet Kubernetes enforces an overall termination deadline and can interrupt the hook. Never build data safety solely around `sleep 20` in `preStop`.

### 24.6. PodDisruptionBudget

PDBs help govern certain **voluntary disruptions** via the Eviction API, yet cannot protect nodes from crashes, OOM kills, or host failures—nor do they understand database quorum topology.

### 24.7. Stateful Identity / PersistentVolume

StatefulSet, PVC/PV bindings, and node identity are critical. Attaching a new pod to the wrong volume or deleting a PVC to "fix startup" risks data corruption or loss. Touch storage only under an approved playbook.

---

## 25. Kubernetes YAML Illustrating Probe Separation

A **directional configuration snippet**, not production-ready YAML for any NoSQL engine:

~~~yaml
apiVersion: apps/v1
kind: StatefulSet
metadata:
  name: nosql-node
spec:
  serviceName: nosql-headless
  replicas: 3
  selector:
    matchLabels:
      app: nosql-node
  template:
    metadata:
      labels:
        app: nosql-node
    spec:
      terminationGracePeriodSeconds: 120
      containers:
        - name: nosql
          image: example.invalid/nosql:approved-version
          ports:
            - containerPort: 9042
          startupProbe:
            exec:
              command:
                - /bin/sh
                - -c
                - /opt/ops/startup-check
            failureThreshold: 60
            periodSeconds: 5
          readinessProbe:
            exec:
              command:
                - /bin/sh
                - -c
                - /opt/ops/readiness-check
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 3
          livenessProbe:
            exec:
              command:
                - /bin/sh
                - -c
                - /opt/ops/liveness-check
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 6
~~~

### 25.1. Never Fake the Probe Scripts

`/opt/ops/*-check` are placeholders. In production, implement them for your database version, protocol, topology, and security context—never use a stub script that just runs `exit 0`.

### 25.2. Never Put Heavy Commands Inside Probes

Never run full table scans, `nodetool repair`, index rebuilds, or expensive queries every 5 seconds. Probes multiplied across nodes create substantial load.

### 25.3. Overly Strict Readiness Causes Cascading Failures

If readiness requires every peer to be healthy, one downed peer can flip **every Pod to Ready=False**, even when a majority can still serve. Match criteria to the operation contract and avoid circular dependencies.

### 25.4. Overly Loose Readiness Is Also Dangerous

An open TCP port while the node is still `JOINING` can route live requests before shard ownership stabilizes.

---

## 26. VM / systemd: Monitor Both the Service and the Actual Protocol

On VMs, basic checks look like:

~~~bash
systemctl status nosql-service
systemctl is-active nosql-service
journalctl -u nosql-service --since "15 minutes ago"
ss -ltn
~~~

`nosql-service` is a placeholder. These commands **describe only the OS service/process and sockets**, not database-native health.

### 26.1. Use the Supervisor Consistently

Never start a second manual process if systemd or a container supervisor already manages the data directory; dual processes risk file-lock failures or corruption.

### 26.2. Logs Help, Provided Secrets Stay Out

TLS private keys and database credentials must never appear in logs. Enable debug logging only for approved windows and scopes.

### 26.3. An Open Port Is Insufficient

TCP reachability does not prove the node joined the right cluster, holds shard ownership, or meets quorum.

---

## 27. Designing Health Checks by Operation Class

A suggested schema:

~~~text
HealthSnapshot:
  nodeProcess
  transportTls
  membership
  role
  recovering
  replicationLag
  ownsTargetData
  readEligible
  writeEligible
  clusterQuorum
  capacitySafe
  timestamp
  reasons
```

### 27.1. Read Probes

Can use a point read against a known **sentinel record** in an appropriate test partition/dataset, avoiding PII. Still, one successful point read does not prove all partitions are healthy.

### 27.2. Write Probes

Write probes carry side effects and must be engineered safely: dedicated namespace, TTL/cleanup, bounded rate, unique IDs, idempotency, and consistency protection. Never run arbitrary canary writes into real business data.

### 27.3. Server Status APIs Are Essential

Engine-native status APIs are the primary source for roles, lag, and topology. Never rely solely on canaries while ignoring election and quorum metrics.

### 27.4. Health Checks Have Staleness

Every snapshot carries a timestamp; a node can change role immediately after a probe succeeds. Client operations still need deadlines, bounded retries/idempotency, and topology-change handling.

### 27.5. Distinguish `UNKNOWN` from `HEALTHY`

If replication lag cannot be read, never report `lag=0` or "healthy." Report `UNKNOWN` and apply conservative policies for critical operations.

---

## 28. Java: A State Model That Explains Rejection Reasons

The following Java 17 example is an **illustrative policy class** representing readiness, not a replacement for real NoSQL driver checks.

~~~java
import java.time.Duration;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public final class NodeReadinessPolicy {

    public enum Phase {
        STARTING, JOINING, RECOVERING,
        SERVING, DRAINING, STOPPED, FAILED
    }

    public enum Role {
        PRIMARY, SECONDARY, COORDINATOR,
        DATA_NODE, UNKNOWN
    }

    public enum Decision {
        READY, NOT_READY, UNKNOWN
    }

    public record Snapshot(
        String nodeId,
        Phase phase,
        Role role,
        boolean transportAuthenticated,
        boolean clusterMember,
        boolean dataRecovered,
        boolean eligibleForRead,
        boolean eligibleForWrite,
        boolean quorumSatisfiedForWrite,
        boolean capacitySafe,
        Duration replicationLag,
        boolean replicationLagKnown
    ) {
        public Snapshot {
            Objects.requireNonNull(nodeId);
            Objects.requireNonNull(phase);
            Objects.requireNonNull(role);
        }
    }

    public record Result(
        Decision decision,
        List<String> reasons
    ) {
        public Result {
            reasons = List.copyOf(reasons);
        }
    }

    // Example policy: 5s is the threshold for this demo app.
    // Do not apply by default to every Cassandra/MongoDB/Redis deployment.
    private static final Duration MAX_READ_LAG =
        Duration.ofSeconds(5);

    public Result readReady(Snapshot state) {
        List<String> reasons = baseReasons(state);

        if (!state.eligibleForRead()) {
            reasons.add("NOT_READ_ELIGIBLE");
        }

        if (!state.replicationLagKnown()) {
            reasons.add("REPLICATION_LAG_UNKNOWN");
            return new Result(Decision.UNKNOWN, reasons);
        }

        if (state.replicationLag() == null ||
                state.replicationLag().isNegative()) {
            reasons.add("INVALID_REPLICATION_LAG");
            return new Result(Decision.UNKNOWN, reasons);
        }

        if (state.replicationLag().compareTo(MAX_READ_LAG) > 0) {
            reasons.add("REPLICATION_LAG_TOO_HIGH");
        }

        return new Result(
            reasons.isEmpty() ? Decision.READY
                              : Decision.NOT_READY,
            reasons
        );
    }

    public Result writeReady(Snapshot state) {
        List<String> reasons = baseReasons(state);

        if (!state.eligibleForWrite()) {
            reasons.add("NOT_WRITE_ELIGIBLE");
        }

        if (!state.quorumSatisfiedForWrite()) {
            reasons.add("WRITE_QUORUM_NOT_SATISFIED");
        }

        return new Result(
            reasons.isEmpty() ? Decision.READY
                              : Decision.NOT_READY,
            reasons
        );
    }

    private List<String> baseReasons(Snapshot state) {
        List<String> reasons = new ArrayList<>();

        if (state.phase() != Phase.SERVING) {
            reasons.add("PHASE_" + state.phase());
        }
        if (!state.transportAuthenticated()) {
            reasons.add("TRANSPORT_NOT_AUTHENTICATED");
        }
        if (!state.clusterMember()) {
            reasons.add("NOT_IN_EXPECTED_CLUSTER");
        }
        if (!state.dataRecovered()) {
            reasons.add("RECOVERY_INCOMPLETE");
        }
        if (!state.capacitySafe()) {
            reasons.add("CAPACITY_UNSAFE");
        }

        return reasons;
    }
}
~~~

### 28.1. Why Return `reasons`?

A boolean `ready=false` does not tell you whether to fix TLS, wait for recovery, repair membership, or scale capacity. Structured reasons make metrics and runbooks actionable.

### 28.2. `UNKNOWN` Matters

In the code, when lag cannot be measured, read policy returns `UNKNOWN` instead of defaulting to `READY`. Production systems should classify missing/unavailable metrics explicitly and alert accordingly.

### 28.3. Role Is Only Metadata

In this example, `Role` does not unilaterally decide read/write eligibility; an **engine-specific adapter** must set `eligibleForRead/Write` based on consistency, read preference, and placement.

### 28.4. Lag Thresholds Are Not Universal

Five seconds illustrates an eventual-read contract, never a linearizable read or financial transaction check.

### 28.5. Snapshots Can Go Stale

Immediately after policy returns `READY`, a node can step down. Clients must always handle server selection, retries, and unknown outcomes properly.

---

## 29. Java JUnit 5: Basic Readiness Scenarios

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.time.Duration;
import org.junit.jupiter.api.Test;

public class NodeReadinessPolicyTest {

    private final NodeReadinessPolicy policy =
        new NodeReadinessPolicy();

    private NodeReadinessPolicy.Snapshot snapshot(
            NodeReadinessPolicy.Phase phase,
            boolean writeQuorum,
            Duration lag) {

        return new NodeReadinessPolicy.Snapshot(
            "db-2",
            phase,
            NodeReadinessPolicy.Role.SECONDARY,
            true,  // TLS/authenticated
            true,  // cluster member
            true,  // recovery completed
            true,  // read eligible
            false, // secondary not writable in this demo
            writeQuorum,
            true,  // capacity safe
            lag,
            true   // lag known
        );
    }

    @Test
    void transportAliveButRecoveringIsNotReady() {
        var state = snapshot(
            NodeReadinessPolicy.Phase.RECOVERING,
            true,
            Duration.ofSeconds(1)
        );

        assertEquals(
            NodeReadinessPolicy.Decision.NOT_READY,
            policy.readReady(state).decision()
        );
    }

    @Test
    void readEligibleSecondaryCanBeReadReady() {
        var state = snapshot(
            NodeReadinessPolicy.Phase.SERVING,
            true,
            Duration.ofSeconds(2)
        );

        assertEquals(
            NodeReadinessPolicy.Decision.READY,
            policy.readReady(state).decision()
        );
        assertEquals(
            NodeReadinessPolicy.Decision.NOT_READY,
            policy.writeReady(state).decision()
        );
    }

    @Test
    void replicationLagBlocksFreshnessSensitiveRead() {
        var state = snapshot(
            NodeReadinessPolicy.Phase.SERVING,
            true,
            Duration.ofMinutes(2)
        );

        assertEquals(
            NodeReadinessPolicy.Decision.NOT_READY,
            policy.readReady(state).decision()
        );
    }

    @Test
    void missingLagMeasurementIsNotHealthy() {
        var state = new NodeReadinessPolicy.Snapshot(
            "db-2",
            NodeReadinessPolicy.Phase.SERVING,
            NodeReadinessPolicy.Role.SECONDARY,
            true, true, true, true, false,
            true, true, null, false
        );

        assertEquals(
            NodeReadinessPolicy.Decision.UNKNOWN,
            policy.readReady(state).decision()
        );
    }

    @Test
    void drainingNodeMustNotReceiveNewWork() {
        var state = snapshot(
            NodeReadinessPolicy.Phase.DRAINING,
            true,
            Duration.ZERO
        );

        assertEquals(
            NodeReadinessPolicy.Decision.NOT_READY,
            policy.readReady(state).decision()
        );
    }
}
~~~

### 29.1. What Does This Test Verify?

It tests the Java policy logic—**not** whether Cassandra/MongoDB/Redis drivers actually report the right roles or lag. Integration tests must connect to a real test server/cluster and observe real faults.

### 29.2. Do Not Treat Unit Test Results as Distributed Proof

Unit tests do not prove cluster quorum, election safety, consistency, or zero loss of ACKed writes across crashes.

---

## 30. Measuring Readiness in the Java Application

A Java service often needs two distinct health checks:

1. **Process/application readiness:** can accept HTTP requests and reach required dependencies per the API contract.
2. **Database client readiness:** can select servers, authenticate, query with the right consistency/read preference, and receive results within deadline.

### 30.1. Never Run Heavy DB Reads on Every HTTP Readiness Poll

If 500 app instances each hit the DB every second with an expensive query, the health system becomes a major workload and can trigger a secondary outage.

### 30.2. Caching Health Snapshots

You can sample database-native health on a bounded cadence and serve fast readiness responses from a short-TTL snapshot. Once the snapshot expires, report `UNKNOWN`/`NOT_READY` per policy—never stay "green" indefinitely on stale state.

### 30.3. Do Not Tie Whole-App Liveness Directly to DB Health

If the database is briefly unavailable, restarting every Java pod creates a connection storm. Liveness should check whether the app process itself is viable; readiness and circuit breakers manage traffic.

### 30.4. Driver Pools

A connection pool may still hold sockets yet fail to select a writable server, causing timeouts. Measure pool acquisition wait, server selection latency, topology changes, and retry attempts.

### 30.5. Canary Operations and Permissions

Canary accounts must carry minimal privileges, never admin credentials; if write canaries are needed, build idempotency/cleanup and enforce strict deadlines.

---

## 31. Driver Topology: Client View Can Differ from Node State

A database node may already be promoted while the Java driver briefly holds a stale topology cache.

### 31.1. DNS / Advertised Addresses

If a node advertises an IP or hostname unreachable from Java workloads, client connections fail even though the server's internal port is open.

### 31.2. TLS Identity

If the client connects to a discovered node address whose certificate SAN does not match, the handshake fails. Never disable hostname verification just to get through a rolling restart.

### 31.3. Failover

After a primary election or slot/shard move, the driver must ingest topology updates and route to the new role/owner. APIs need deadline and retry budgets sized to survive that transition window.

### 31.4. Connection Pooling

Existing pooled connections break when a node shuts down; the client must evict broken connections without opening unbounded new ones.

### 31.5. Separate Client Failures from Node Failures

If only one app deployment fails to connect while other clients work fine, check driver version, truststore, DNS, and ACLs before restarting database nodes.

---

## 32. Slow Startup: Common Root-Cause Categories

| Symptom | Possible cause | Distinguishing signal |
|---|---|---|
| Process won't start | Config, permissions, binary, or storage lock | Service logs, exit code |
| Port won't open | Bind address/port conflict or early boot | Listener status, logs |
| TLS fails | Expired cert, SAN mismatch, CA trust | Handshake diagnostics |
| Won't join cluster | DNS, gossip, quorum, or cluster ID | Membership/peer logs |
| Joins but not ready | Streaming, initial sync, or recovery | Lag, recovery progress |
| Sustained busy disk | WAL replay, compaction, or repair | IOPS, disk await |
| JVM repeatedly restarts | Heap/GC/OOM or probe timeout | GC logs, OOM events |
| No primary elected | Voting quorum or ineligible candidate | Election state |
| Slow reads after start | Cold caches or index warm-up | Cache hits, p99 |
| Node boots wrong data | Wrong PV/volume or cluster ID | Storage identity, restore logs |
| Node owns no shards | Routing or slot allocation issue | Shard/slot owner map |
| Node refuses writes | Read-only role, disk watermark, no quorum | Role, capacity metrics |
| Stuck in `JOINING` | Streaming bottleneck or peer overload | Network, netstats |
| Only some clients fail | Driver DNS/TLS/topology cache | Client logs and endpoints |
| Node drops minutes later | Readiness/liveness loop or bad health policy | Probe failures/events |

Never rush to "wipe the data directory for a clean start." When the root cause is cluster identity or lag, wiping data can turn a recoverable fault into data loss.

---

## 33. Monitoring: Watch Node, Cluster, and Application Together

| Group | Metrics / variables | Meaning |
|---|---|---|
| Process | Uptime, restart count, exit code | Did the node crash or restart intentionally? |
| Startup | Time to listen/join/recover/ready | Pinpoint boot bottlenecks |
| Membership | Joined members, failed peers | Topology health |
| Role | Primary/secondary/leader/replica transitions | Detect elections and failovers |
| Replication | Lag, applied position, sync state | Freshness and catch-up ability |
| Ownership | Available shards/slots/ranges | Data coverage |
| Quorum | Voting availability / required replicas | Commit/read availability |
| Service | Read/write success, p95/p99, errors | User-visible impact |
| Routing | Server selection, redirects, retries | Is the driver adapting to topology? |
| Storage | Free disk, IOPS, pending compaction | Resource constraints |
| Security | TLS handshake errors, cert expiry | Cluster access blockers |
| Kubernetes | Pod readiness/liveness/startup events | Orchestrator behavior |
| Recovery | Initial sync/rebalance/repair progress | ETA and backlog |
| Capacity | N+1 headroom, remaining replicas | Safe to stop the next node? |

### 33.1. Metrics Must Separate Scheduled Stops from Crashes

A planned rolling restart needs a change ID and maintenance annotation to suppress noisy paging—without ever hiding a real quorum loss.

### 33.2. Never Rely on Ready Count Alone

`3/3 nodes ready` does not prove healthy p99, successful majority writes, zero stale replicas, or complete shard coverage.

### 33.3. Per-Node and Per-Shard

An average replication lag of 2 seconds can mask one shard lagging by 20 minutes. Read SLOs depend on the worst-affected key range.

### 33.4. Avoid High-Cardinality Labels

Never place unbounded customer IDs, document IDs, or request IDs into Prometheus labels. Use node ID, role, DC, operation class, failure reason, and bounded cohorts.

---

## 34. A Composite Readiness Payload

Instead of one "healthy bit," operations can expose:

~~~json
{
  "nodeId": "db-2",
  "phase": "RECOVERING",
  "processAlive": true,
  "transportAuthenticated": true,
  "memberOfExpectedCluster": true,
  "role": "SECONDARY",
  "readEligible": false,
  "writeEligible": false,
  "replicationLagSeconds": 145,
  "reasonCodes": [
    "REPLICATION_LAG_TOO_HIGH",
    "RECOVERY_NOT_COMPLETE"
  ]
}
~~~

This is an illustrative schema, not a specific engine's output.

### 34.1. Node-Level vs Cluster-Level Fields

Never conflate a single node's `writeEligible` with cluster-wide `clusterWriteAvailable` if clients can route to other nodes.

### 34.2. Include Observation Timestamp

Every status needs `observedAt`/age. Never treat a 10-minute-old cached response as proof of current readiness.

### 34.3. Protect Health Endpoints

Never expose member IPs, cluster roles, or replication metadata to anonymous Internet clients. Enforce access control on internal monitoring endpoints.

### 34.4. Failed Snapshots

When the health collector cannot query the engine, report `UNKNOWN` instead of fabricating `0` or freezing the old state forever.

---

## 35. Anatomy of a Broken Rolling Restart

~~~text
Cluster: 3 voting data-bearing members
Node A: PRIMARY
Node B: SECONDARY, caught up
Node C: SECONDARY, behind 30 minutes
```

The operator stops B for maintenance simply because B is not primary. Moments later, A suffers a host failure, leaving only C with 30-minute lag.

### 35.1. Decision Flaw

"B is secondary so it is safe to stop" is insufficient. You must evaluate the surviving voting/data-bearing topology, C's catch-up viability, write concern, election candidacy, and recovery RPO.

### 35.2. Safer Approach

- Confirm C is healthy/eligible and within lag policy before stopping B.
- Stop a target only after quorum and replica-placement gates pass.
- Watch B fully rejoin and catch up before touching A or C.
- Define rollback/abort triggers if lag climbs or elections destabilize.

### 35.3. Additional Sharded-Cluster Example

A 12-node cluster may look fine by total replica count while one shard has only a single active copy remaining. Stopping the node holding that copy makes the shard unavailable. Check by shard/range, not total node count.

---

## 36. Runbook A: Planned Rolling Restart

### Phase A — Preflight

1. Confirm change authorization and owner.
2. Record topology, roles, version, and shard/replica placement.
3. Confirm the cluster meets current read/write SLOs.
4. Check quorum/consistency requirements with the target removed.
5. Check source/target disk and recovery capacity.
6. Check replication lag, pending streams, and repairs.
7. Confirm backups/restore paths and log history.
8. Check TLS cert, secret, and version compatibility.
9. Define target scope and a non-destructive rollback path.

### Phase B — Traffic Drain

10. Remove the target from new-traffic routing per engine/driver.
11. For primary/leader nodes, run engine-supported role transfer if appropriate.
12. Wait for in-flight requests; enforce timeout/idempotency policies.
13. Confirm peers absorbing shifted load remain within SLO.

### Phase C — Stop

14. Use engine/service-manager graceful shutdown.
15. Verify the process actually stopped and storage writes ceased.
16. Never delete data volumes or membership metadata.
17. Monitor read/write availability across the surviving cluster.

### Phase D — Start

18. Restart with the exact same identity, binary, config, and PV.
19. Monitor recovery, join, sync, and compaction/disk activity.
20. Verify TLS, authentication, topology, and schema agreement.
21. Wait until role/ownership and replica-lag policies pass.
22. Execute approved canary reads/writes.
23. Ramp traffic incrementally and measure p99/retries.

### Phase E — Gate Before the Next Node

24. Is the node eligible per policy?
25. Are zero shards under-replicated or missing beyond allowed policy?
26. Do quorum and write concern still pass?
27. Have replication lag and queues returned to acceptable bounds?
28. Are error budget and p99 unaffected?
29. If not: **halt the maintenance loop** and resolve the blocker.
30. If yes: archive evidence before proceeding to the next node.

---

## 37. Runbook B: Unexpected Node Crash

### Step 1 — Protect Data and Traffic

- Check current leader/primary/replicas and quorum.
- Shed optional queries, backfills, and unnecessary retries.
- Prioritize critical reads/writes within surviving capacity.
- Track client timeouts and unknown write outcomes.

### Step 2 — Classify the Crash

- Process crash, OOM, host power loss, disk failure, or network partition?
- Is the node truly down, or is only one monitoring path unreachable?
- Was it fenced/isolated to prevent split-brain per protocol?

### Step 3 — Verify Whether Restarting on Existing Storage Is Safe

- Is the data volume intact?
- Are cluster identity, node ID, and token/slot ownership intact?
- Are backups and log history sufficient?
- Did offline duration exceed recovery, tombstone, or oplog windows?

### Step 4 — Choose Restart vs Replace

If storage/identity are intact and history suffices, the engine can rejoin via recovery. If disk is lost or the replica fell out of window, follow the engine's **replace / reseed / resnapshot** procedure.

### Step 5 — Monitor Recovery

Watch WAL/journal replay, initial sync, replica lag, shard allocation, disk pressure, TLS, process restarts, and recovery logs.

### Step 6 — Readiness Gate

Never return a recovering node to full traffic until eligibility and stability checks pass.

### Step 7 — Outcome Reconciliation

Audit ACKed writes, unknown commits, deleted records, lost cache state, consistency, and client retry side effects.

---

## 38. Runbook C: Whole-Cluster Restart or Power Outage

A full-cluster outage is fundamentally different from a rolling restart.

### 38.1. Never Randomly Start Every Replica at Once

Engines have strict recovery ordering, quorum election rules, or persistent metadata requirements. Follow engine/version recovery procedures rather than "start everything simultaneously."

### 38.2. Identify the Authoritative Source

- Which node holds the latest commit history?
- Which snapshots/backups are restorable?
- Are WAL/oplog/commit logs intact?
- What is the state of quorum/consensus metadata?
- Is there split-brain or dual-primary risk?
- Is another region still serving?

### 38.3. Recovery Must Follow Engine Protocol

MongoDB majority elections, Cassandra ring/bootstrap, Redis promotions, Elasticsearch cluster-manager/shard recovery, and managed services each have dedicated procedures. Never "force promote" via improvised hacks.

### 38.4. Open Traffic Only After These Milestones

1. Control plane / member elections stabilize.
2. Data ownership and replica availability are verified.
3. Committed source state meets RPO.
4. Minimum read/write contracts succeed.
5. Application drivers have refreshed topology.
6. Warm-up and compaction do not overwhelm the cluster.
7. Security and certificates are valid.

### 38.5. Restores Can Resurrect Deleted Data

When restoring from an older backup, replay deletion events/tombstones per protocol before serving—especially for personal data or revocations.

---

## 39. Decision Rules: Restart, Wait, or Stop Further Action

| Situation | Default response |
|---|---|
| Process DOWN, peers healthy, target storage intact | Diagnose and restart per runbook |
| Process UP, startup/recovery progressing | Wait and monitor; avoid restart loops |
| Process UP, join failing on truststore/cluster ID | Fix identity/config; never bypass security |
| High replication lag | Block freshness-critical reads; wait for catch-up or rebuild |
| Cluster lacks quorum | Postpone planned stops; restore quorum per protocol |
| Disk nearly full | Protect capacity; never blindly start compaction/rebuilds |
| One shard lacks any active copy | Fix allocation/replication; never claim full readiness |
| Node `DRAINING` too long | Inspect in-flight/recovery work and deadlines; avoid blind kills |
| Client cannot connect yet native node health looks fine | Check DNS, TLS, driver topology, and ACLs |
| Node offline past tombstone/oplog retention | Re-seed/resnapshot; avoid unsafe incremental joins |
| Backup restore running | Hold traffic until source correctness passes |
| Cluster healthy after restart iteration | Record evidence; advance only if gates pass |

---

## 40. Fault-Injection Matrix for Node Lifecycle

| ID | Scenario | What to prove |
|---|---|---|
| N01 | Process starting, TCP not yet open | Startup probe grants valid grace period |
| N02 | TCP open, membership not yet joined | Readiness remains false |
| N03 | TLS certificate wrong SAN | Invalid peer rejected |
| N04 | Wrong secret or database identity | Node does not join wrong cluster |
| N05 | Long WAL replay | Startup probe avoids restart loops |
| N06 | Disk fills during recovery | Alerts fire and node never claims healthy |
| N07 | Probe sends test traffic to `JOINING` node | Routing gate blocks premature traffic |
| N08 | 10-minute replica lag | Freshness-sensitive reads blocked |
| N09 | Replica lag metric missing | Reports `UNKNOWN`, never assumes zero |
| N10 | Planned primary step-down | Driver transitions roles safely |
| N11 | Primary crashes before ACK | Unknown outcome / idempotency handled |
| N12 | Election lacks quorum | Writes rejected per contract |
| N13 | One Cassandra replica down | CL-dependent availability behaves properly |
| N14 | Cassandra node offline past grace/repair window | Rebuild/reseed avoids zombie data |
| N15 | MongoDB secondary in initial sync | Never serves writes as primary |
| N16 | MongoDB rollback state | Never serves wrong freshness |
| N17 | Redis Cluster loses one master | Slot failover and redirects succeed |
| N18 | Promoted Redis replica lags | System never promises all ACKed cache writes survived |
| N19 | Elasticsearch node joins, shards unassigned | Index readiness behaves accurately |
| N20 | Elasticsearch yellow cluster | Distinguishes degraded from unavailable |
| N21 | Couchbase node warm-up/rebalance | KV and index service readiness tracked separately |
| N22 | Overly strict Kubernetes liveness | No crash loops |
| N23 | Overly strict Kubernetes readiness | One peer does not mark entire cluster unready |
| N24 | Pod killed before termination grace | Recovery and data safety hold |
| N25 | Wrong PV mounted / wrong cluster ID | Prevents importing data into wrong cluster |
| N26 | Inter-node TLS fails after cert rotation | Trust overlap and runbook work |
| N27 | Node DNS changes while driver caches old topology | Driver refreshes with bounded retries |
| N28 | Rolling restart started with one broken replica | Preflight gate halts stop |
| N29 | Rebalance active when stopping target | Maintenance safety gate blocks action |
| N30 | All nodes crash, restore from backup | RPO, replay, and deletion correctness hold |
| N31 | Read canary passes while writes fail | Read and write eligibility separated |
| N32 | Process healthy, API p99 poor during compaction | Never falsely declares SLO recovered |
| N33 | Readiness probe generates heavy load | Probe budget stays bounded |
| N34 | Node loses network to only one DC | Regional quorum distinguished properly |
| N35 | Graceful stop with in-flight write | Commit vs unknown outcome handled |
| N36 | Node repeatedly restarted by orchestrator | Liveness/startup policies fixed |

Run deliberate crashes, network partitions, disk-full tests, quorum losses, and certificate failures only in authorized staging/disposable test environments or under a formal chaos program with clear safety rules.

---

## 41. Exercise 1: Classifying Seven Levels of "Ready"

A node reports:

~~~text
Process alive:       YES
TCP listener:        YES
TLS handshake:       PASS
Cluster joined:      YES
Data recovery:       65%
Replication lag:     8 minutes
Role:                SECONDARY
```

Answer:

1. Is the node **live**?
2. Should startup be considered complete?
3. Should writes be routed to it?
4. Should strongly consistent reads be routed to it?
5. Could eventual reads be permitted depending on freshness SLO?
6. Which reasons should the readiness check return?
7. What happens if liveness restarts the node every 30 seconds?

---

## 42. Exercise 2: Safety Gates for a Rolling Restart

A cluster has five voting members, and only three are currently available for consensus. One of those three needs maintenance.

1. Compute majority quorum.
2. Will stopping one more voter break quorum?
3. Does a live process on a non-voting-eligible replica count?
4. Why is `systemctl is-active` insufficient?
5. Which conditions must be met before restarting?
6. If those conditions cannot be met, should you defer maintenance or weaken the consistency contract?
7. Design 10 preflight checks.

---

## 43. Exercise 3: Cassandra `UN`, `UJ`, `DN`

Given simulated output:

~~~text
UN node-a
UN node-b
UJ node-c
DN node-d
```

1. How do `U/D` flags differ from `N/J`?
2. Can joining `node-c` be considered fully ready?
3. If RF=3, can `LOCAL_QUORUM` succeed for all partitions? What else do you need to know?
4. When do you use `nodetool drain`?
5. When do you use `nodetool decommission`?
6. If `node-d` has been offline too long, which tombstone/repair horizons matter?
7. Which metrics prove compaction and streaming have stabilized?

---

## 44. Exercise 4: MongoDB Elections and Replication Lag

Replica set:

~~~text
db-1 PRIMARY
db-2 SECONDARY, lag 1 second
db-3 SECONDARY, lag 40 minutes
```

1. Should you stop `db-2` before fixing `db-3`?
2. If `db-1` dies suddenly, what can happen?
3. How do `PRIMARY`, `SECONDARY`, `RECOVERING`, and `ARBITER` differ?
4. When is a Secondary eligible for stale-tolerant reads?
5. What can you inspect via `rs.status()` and `db.hello()`?
6. Why are majority write concern and election quorum more than "TCP is alive"?
7. Design an idempotent failover canary.

---

## 45. Exercise 5: Kubernetes Probes

A StatefulSet has:

~~~text
Startup recovery requires 4 minutes.
Liveness starts at 30 seconds.
Liveness fails after 3 probes every 10 seconds.
Readiness is only TCP port open.
```

1. What is the consequence of the current probe config?
2. How should the startup probe be fixed?
3. What should readiness check without triggering full scans?
4. If one peer fails, should every node mark itself unready?
5. How does `terminationGracePeriodSeconds` affect shutdown?
6. What does a PDB help with, and what can it not do?
7. Why does readiness on a Kubernetes Service not block direct connections from native drivers?

---

## 46. Exercise 6: Redis Cluster and Failover

A Redis Cluster has multiple masters and replicas. A master owning a range of slots crashes.

1. Why does `PING` on another master not guarantee keys on the affected slots are readable?
2. What do `CLUSTER INFO` and `CLUSTER NODES` reveal?
3. How must clients handle `MOVED` and `ASK`?
4. Does a promoted replica guarantee keeping every write ACKed on the old master?
5. If Redis holds only derived cache, what is the warm-up plan?
6. If it holds the sole idempotency ledger, how do the risks change?
7. How must a maintenance stop differ from decommissioning slot ownership?

---

## 47. Exercise 7: Building a Readiness Dashboard

Design a dashboard for a 12-node NoSQL cluster showing:

- Process start/restart counts.
- Liveness/startup/readiness states.
- Role and leader changes.
- Replication lag per shard/replica.
- Quorum availability.
- Disk, compaction, and streaming status.
- TLS/certificate errors.
- Client server-selection latency.
- Query p95/p99, error rates, and retries.
- Change IDs and planned maintenance annotations.
- Time from process start to serving eligibility.
- N+1 capacity after stopping the target.

Explain why a dashboard cannot consist of a single gauge `healthy_nodes=12`.

---

## 48. Exercise 8: Writing Two Distinct Runbooks

Write:

**Runbook A:** rolling restart of one node in a production cluster with healthy quorum, backups, and replica placement.

**Runbook B:** recovering a node that has been offline past the source-log/repair horizon, with potentially stale data.

Each runbook must include:

1. Entry preconditions.
2. Accountable owner/approver.
3. Impact on read/write SLOs.
4. Evidence of membership, roles, and quorum.
5. Non-destructive observation commands.
6. Stop, drain, replace, or decommission decision criteria.
7. Protections for in-flight requests.
8. Recovery, reseed, or restore strategy.
9. Readiness gates and canary verification.
10. Rollback/escalation triggers.
11. Correctness checks.
12. Post-incident/change record.

---

## 49. Common Misconceptions

| Misconception | Accurate understanding |
|---|---|
| "Process Running means the node is ready." | It may not have joined, recovered, or become replica-eligible |
| "Open TCP port means the DB accepts reads/writes." | It may only be transport-ready |
| "TLS handshake succeeds means the role is right." | Security identity differs from cluster role |
| "`PING` returns OK means all partitions are healthy." | Ping tests only one endpoint/protocol path |
| "Node UP means quorum suffices." | Requires group, range, and consistency evidence |
| "5-node cluster with 3 up always handles all reads." | Depends on replica placement and protocol |
| "Secondaries accept writes like primaries." | Leader-based roles differ |
| "All Secondary reads are fresh." | Replica lag and read preferences vary |
| "Redis Sentinel provides consensus durable writes." | Failover does not turn async replication into durable quorum |
| "Redis Cluster PONG means all hash slots are available." | Slot coverage and owners must be checked |
| "Elasticsearch Yellow means total outage." | Primary shards may still serve with reduced redundancy |
| "Elasticsearch Green means API p99 is healthy." | Disk, cache, or indexing issues can still hurt latency |
| "Cassandra `UN` proves every CL succeeds." | Requires replica availability, consistency, and source health |
| "`nodetool drain` and `decommission` are the same." | Preparing for shutdown differs from leaving membership |
| "Deleting the VM completes decommission." | Stale ownership/metadata may remain |
| "Wiping the data directory gives a clean restart." | Can cause data loss or improper rebootstrap |
| "All NoSQL databases share the same stop command." | Engines, versions, and deployments differ |
| "An online lagging node can serve strong reads." | Only if protocol/contract guarantees freshness |
| "Read canary passes means writes work." | Read and write eligibility are separate |
| "Kubernetes liveness should check all peers." | Can trigger a cluster-wide restart loop |
| "Kubernetes readiness only needs TCP." | Can route traffic to a recovering node |
| "PDB prevents all node failures." | Covers only certain voluntary disruptions |
| "`preStop` sleep suffices to protect writes." | Requires engine-level draining and in-flight handling |
| "Graceful stop guarantees all ACKed writes are durable." | Depends on durability and replication contract |
| "Once a node joins, another can stop immediately." | Requires recovery and catch-up gates |
| "Rolling restarts one node at a time are always safe." | Must check placement and quorum every step |
| "If a node crashes, keep restarting it until it sticks." | Can corrupt recovery and overload peers |
| "Temporarily disable hostname verification during CA rotation." | Fix certs, trust, and endpoints—never weaken security |
| "Client reconnect errors mean the DB is dead." | Could be TLS, DNS, or driver topology |
| "Missing lag metric means lag is zero." | `UNKNOWN` is never `HEALTHY` |
| "Backup restore succeeded means deleted data stays deleted." | Requires deletion replay/reconciliation |
| "Managed DynamoDB has a storage-node restart command." | Outside customer operational scope |
| "Green node status means the incident is over." | Requires p99, goodput, and correctness back within SLO |

---

## 50. Operational Checklist Before Stopping or Returning a Node to Service

- [ ] Verify environment, cluster ID, node ID, and owner.
- [ ] Have a change/incident record, maintenance window, and rollback plan.
- [ ] Know node roles, voters, replication factor, and shard/slot ownership.
- [ ] Verify quorum and replica placements while the target is offline.
- [ ] Confirm no other replica/shard is already down making the stop unsafe.
- [ ] Distinguish restart, replace, bootstrap, decommission, and full restore.
- [ ] Check process, transport, TLS, membership, recovery, and read/write eligibility.
- [ ] Never use TCP/`PING` as proof of full serving readiness.
- [ ] Configure startup probes to avoid crash loops, and keep liveness independent of global cluster state.
- [ ] Align readiness criteria with the operation contract.
- [ ] Verify driver topology, discovered endpoints, and TLS identities.
- [ ] Verify disk, memory, CPU, and network headroom on the target node.
- [ ] Confirm peers have capacity to absorb traffic during the stop.
- [ ] Confirm replication lag, initial sync, and recovery meet SLO thresholds.
- [ ] Verify backup, log history, and restore paths as needed.
- [ ] Use engine-specific graceful drain and leadership transfer.
- [ ] Handle in-flight writes with idempotency and unknown-outcome logic.
- [ ] Never delete data volumes, WALs, SSTables, or oplogs arbitrarily.
- [ ] Never weaken consistency/quorum contracts to simplify maintenance.
- [ ] Never disable TLS hostname/CA verification to join a cluster.
- [ ] Wait for data ownership and slot/shard readiness after startup.
- [ ] Never stop the next node before all recovery gates pass.
- [ ] Track p95/p99, error rates, retries, and goodput.
- [ ] Track per-shard/per-node health, not only cluster averages.
- [ ] Alert on `UNKNOWN` or stale health snapshots.
- [ ] Have a playbook for nodes offline past tombstone/oplog/repair horizons.
- [ ] Test failover and DR endpoints, not just the primary node.
- [ ] Ensure recovery does not resurrect policy-deleted data.
- [ ] Document explicit pause/escalation triggers in the runbook.
- [ ] Verify business data correctness and app SLOs after restart.
- [ ] Report completion from measured evidence, not merely exit code `0`.

---

## 51. Summary

**Starting and stopping a node in a NoSQL cluster operates on a distributed system, not just an OS process.** A node can be running without having joined, joined without current data, holding data without role or quorum, or serving reads while unable to accept writes.

Core principles:

1. **Separate state layers:** process, transport, security, membership, recovery, role, ownership, and read/write eligibility.
2. **Liveness detects wedged processes; readiness gates traffic.** Startup probes protect long recovery phases.
3. **Quorum and replica placement determine real availability**, not raw online node count.
4. **Startup must verify join, recovery, catch-up, and SLOs**, not just an open TCP port.
5. **Graceful stop/drain differs from decommission**; leaving topology may require streaming and ownership shifts.
6. **Rolling restarts need preflight checks and per-iteration gates.** Never stop the next node while the cluster remains degraded.
7. **Each NoSQL engine has distinct states and tools**: Cassandra `UN/UJ/DN`, MongoDB `PRIMARY/SECONDARY/RECOVERING`, Redis roles/slots, Elasticsearch shards, and Couchbase services.
8. **Kubernetes/VM service status does not replace engine-native health**; poorly tuned probes can turn one restart into a cascading outage.
9. **Crashes and stops mid-write create unknown outcomes**; applications need idempotency and reconciliation per business contract.
10. **Success is verified end-to-end** through read/write correctness, replication/quorum, p99/goodput, and ongoing recoverability—not just a restarted process.

**Key takeaway: "A NoSQL node is ready only when it is eligible to serve the exact operation classes the application requires, with valid data, role, and quorum. Verify that before sending traffic—and before stopping the next node."**
