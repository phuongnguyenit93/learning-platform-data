# Role Changes, Restarts, and Connection Recovery

## 1. Context: What Happens When a Primary Disconnects?

In the key-value Redis module, Java applications can store caches, counters, sessions, Streams queues, or temporary state. When higher availability and data copies are needed, Redis supports **replication**: a **primary** node receives write operations, while **replicas** synchronize data from the primary to serve reads or stand by for promotion.

Suppose the system is running:

~~~text
Java application
       |
       | writes SET/INCR/XADD
       v
Primary A (:6379)
       |
       +--- replication --> Replica B (:6380)
       |
       +--- replication --> Replica C (:6381)
~~~

Key failure scenarios:

- Replica B loses TCP connectivity for 10 seconds and reconnects.
- Redis B restarts after its process stops.
- Primary A loses power, and B is promoted to become the new primary.
- Old primary A returns after failover, still thinking it is primary.
- Java clients keep trying to write to the old endpoint or read from a lagging replica.
- A replica exceeds the backlog and needs **full synchronization**, spiking bandwidth and memory.

The focus of this lesson is **the lifecycle of role changes, restarts, and connection recovery**. It is not merely "the replica reconnects automatically," but also how Redis chooses **partial vs. full resynchronization**, how topology managers decide who is primary, and how applications avoid data loss or duplicate writes during network disruptions.

### Learning Objectives

After this lesson, learners will be able to:

1. Read Redis role and replication status via `ROLE` and `INFO replication`.
2. Explain replication ID, offset, replication backlog, and `PSYNC`.
3. Distinguish brief reconnects leading to **partial resync** from longer reconnects forcing **full resync**.
4. Understand the impact of primary/replica restarts on data and replication links.
5. Distinguish manual role changes, Sentinel failovers, and Redis Cluster failovers.
6. Design Java clients to handle `READONLY`, primary switches, timeouts, and unknown outcome states.
7. Evaluate eventual consistency, replication lag, `WAIT`, and split-brain risks.
8. Create checklists and safely test failovers in a Redis lab environment.

## 2. Terminology to Standardize

| Term | Meaning |
|---|---|
| **Primary** | Node acting as the replication source, usually accepting writes |
| **Replica** | Node following the primary, receiving the change stream and syncing dataset |
| **Replication link** | Connection and sync state between primary and replica |
| **Replication offset** | Logical position in the replication stream |
| **Replication ID** | Identity of a replication history; paired with offset for comparison |
| **Backlog** | Circular buffer holding a recent segment of replication history |
| **PSYNC** | Protocol for requesting synchronization by history ID/offset |
| **Partial resync** | Transfers only the missing segment of changes |
| **Full resync** | Supplies a dataset snapshot followed by subsequent changes |
| **Failover** | Replacing the primary after a failure or planned switchover |
| **Promotion** | Elevating a replica to primary |
| **Reparenting** | Pointing a replica to follow a new primary |
| **Split-brain** | Multiple sides believing they are primary or accepting writes during a network partition |

Redis still uses field names such as `role:master`, `role:slave`, `master_link_status`, `slave_repl_offset`, or `SLAVEOF` in older versions/documentation. This lesson uses **primary/replica**, while noting legacy strings you will encounter in outputs and operational tools.

## 3. Redis Replication Is Asynchronous by Default

Write command to primary:

~~~redis
SET lab:repl:cart:42 ready
~~~

The primary can return `OK` **before** one or all replicas have received/applied the update. Process:

~~~mermaid
sequenceDiagram
    participant J as Java Client
    participant A as Primary A
    participant B as Replica B
    J->>A: SET key value
    A-->>J: OK
    A->>B: Replication stream (async)
    B->>B: Apply update
~~~

This is a conceptual diagram, not a guarantee that every response follows exact step-by-step network timing. Remember: **a primary ACK does not mean all replicas have updated or fsynced data to disk**.

### Consequences of Asynchronous Replication

- Reading immediately after writing from a replica may see **stale values**.
- A lagging replica may lack the latest writes when promoted.
- An isolated primary may accept writes on the old side that never reach the new primary.
- Failover restores service availability; **it does not automatically yield RPO = 0**.

When Redis acts as a cache rebuildable from a database, this risk may be acceptable. When Redis holds irreplaceable transactional state, pair it with transactional data sources and matching durability policies.

## 4. Observing Actual Roles with ROLE and INFO replication

On the primary of a standalone Redis replication setup:

~~~redis
ROLE
INFO replication
~~~

Common fields encountered:

~~~text
role:master
connected_slaves:2
slave0:ip=...,port=6380,state=online,offset=...,lag=...
slave1:ip=...,port=6381,state=online,offset=...,lag=...
master_replid:...
master_repl_offset:...
repl_backlog_active:1
repl_backlog_size:...
~~~

On a replica:

~~~redis
ROLE
INFO replication
~~~

You may see:

~~~text
role:slave
master_host:...
master_port:6379
master_link_status:up
master_sync_in_progress:0
slave_read_repl_offset:...
slave_repl_offset:...
master_last_io_seconds_ago:...
slave_priority:...
slave_read_only:1
~~~

**Never parse by line position**: field counts and metric names can vary by version. Watch the relevant fields for **role**, **link status**, **offset**, **sync in progress**, **online replica count**, and **lag**.

### How Does ROLE Differ from INFO replication?

`ROLE` returns a structured reply of the current role. `INFO replication` provides many detailed status fields. Both reflect the **moment of query**, not a promise that the node retains that role for subsequent Java requests.

## 5. Configuring a Replica to Follow a Primary

For **standalone/lab** Redis, a replica can follow a primary via:

~~~redis
REPLICAOF 127.0.0.1 6379
~~~

Or static configuration:

~~~conf
replicaof 127.0.0.1 6379
~~~

In older Redis versions, `SLAVEOF` and `slaveof` still appear in legacy examples; use `REPLICAOF` in modern documentation.

### Distinguish Runtime Configuration from Post-Restart Persistence

The `REPLICAOF` command changes the **running** replication relationship, yet do not assume every runtime change is saved automatically to config files or orchestration policies across restarts. Check:

- Which `redis.conf` or CLI arguments/env vars start Redis?
- Is `CONFIG REWRITE` used and permitted?
- Does Sentinel/Cluster/Operator automatically control topology on node restart?
- Does configuration management overwrite runtime changes?

**Never run `REPLICAOF` manually on nodes managed by Sentinel/Cluster/Kubernetes operators** as a routine fix; the control plane may revert the role or treat it as a topology fault.

## 6. REPLICAOF NO ONE and Manual Promotion

In a replication setup not coordinated by Sentinel/Cluster, you can detach a replica from its current primary:

~~~redis
REPLICAOF NO ONE
~~~

Once executed, the node no longer follows the previous primary and becomes an independent primary. This is an **operation capable of altering the write path and creating two primaries** if the old node continues serving.

### Do Not Use Arbitrarily to "Rescue Production"

Risk example:

~~~text
Primary A is still accepting writes.
Replica B has not caught up with A.
Operator runs REPLICAOF NO ONE on B.
Java starts writing to B while some clients still write to A.
=> Two data branches diverge.
~~~

If B later becomes the replication source for A, writes exclusive to A can vanish from the system's official view. There must be a **clear decision on who owns write authority**, fencing/client routing, and a recovery plan for diverged data.

`REPLICAOF NO ONE` is a role-control tool, **not a consensus leader election mechanism**.

## 7. Simplified Replica State Model

A replica can transition through these states:

~~~mermaid
stateDiagram-v2
    [*] --> Connecting
    Connecting --> FullSync: No shared history / cannot PSYNC
    Connecting --> PartialSync: Valid replid + offset + backlog
    FullSync --> Online: Receive snapshot and follow-up stream
    PartialSync --> Online: Catch up missing segment
    Online --> Disconnected: Link failure / timeout / primary changed
    Disconnected --> Connecting: Attempt reconnect
    Online --> Promoted: Coordinated role switchover
    Promoted --> [*]
~~~

This diagram is conceptual; detailed state names in Redis and restart behavior vary by version.

### Useful Questions When a Link Drops

1. Does the replica know the primary host/port?
2. Can it re-establish TCP/auth/TLS?
3. What replication ID and offset does the replica currently have?
4. Does the primary's backlog still contain the bytes the replica missed?
5. If not, are RAM/disk/network sufficient for a full resync?
6. During resync, should clients read from the replica or not?

## 8. Replication ID and Offset Are Not Per-Key Versions

Redis tracks replication history using **replication ID (replid)** and **offset**. The offset increases as new replication data flows through the stream; it is a **position in the transmission history**, not:

- number of write commands,
- number of modified keys,
- timestamp of the last write,
- per-object version,
- or total HTTP requests.

Example:

~~~text
Primary A:
  master_replid      = aaaa...
  master_repl_offset = 105000

Replica B:
  master_replid / cached history = aaaa...
  slave_repl_offset             = 104000
~~~

If the history matches and the primary still has bytes after B's offset, it can transmit the missing segment. If the replid mismatches or needed bytes were pushed out of the backlog, a **full sync** is required.

### Why Does replid Matter When Primary Changes?

Two nodes with identical offsets yet **different replication histories** cannot be assumed to hold identical datasets. Redis uses replid together with offset to identify a valid shared history segment during sync.

## 9. Replication Backlog Is a Circular Buffer for Partial Resync

The primary maintains a circular buffer (*replication backlog*) containing a **recent segment of the replication stream**. Configuration may include:

~~~conf
repl-backlog-size 16mb
repl-backlog-ttl 3600
~~~

Meaning:

- `repl-backlog-size`: backlog capacity, limiting total recent history bytes retained.
- `repl-backlog-ttl`: duration governing backlog deallocation when no replicas are attached, per Redis mechanics/version.

**The backlog is not a queue guaranteeing replay of all changes since the beginning of time**; it has finite size and suffices only for interruptions short relative to mutation rate.

### Budget Calculation Example

If the replication stream averages `2 MiB/s` and needs to survive a link outage of roughly `10 s`, estimated missed bytes:

\[
2\ \mathrm{MiB/s}\times10\ \mathrm{s}=20\ \mathrm{MiB}.
\]

A 16 MiB backlog **may be insufficient** for partial resync. This is a simplified example excluding bursts, replication traffic variations, reconnect delays, and overhead; to size with headroom, measure **actual byte rates, peaks, and desired disconnect windows**.

## 10. PSYNC: Catching Up Changes on Reconnect

Replicas using sync protocols can ask Redis to resume from a known replid/offset via `PSYNC`. This is part of the replication protocol, not a Java application API to call per `GET`.

Concept:

~~~text
Replica B:
    "I have history aaaa... up to offset 104000"

Primary A:
    "I also have aaaa... and backlog holds bytes after 104000"

=> partial resynchronization:
   transfers only missing portion, no full dataset snapshot needed
~~~

If conditions fail:

~~~text
Replica B:
    "I need an offset that is too old / invalid history"

Primary A:
    "Backlog overwrote that portion / different replid without shared history"

=> full resynchronization
~~~

### Partial Sync Does Not Guarantee Zero Data Loss in Every Scenario

Partial resync helps a replica catch up to the **current primary** while sharing history. It cannot recover a write that occurred solely on an old primary removed from the topology. After failover, the official history can shift; distinguish technical sync success from **zero loss of business-ACKed writes**.

## 11. Full Resynchronization: Costlier Than Brief Reconnects

When partial `PSYNC` is impossible, the primary must supply dataset state to give the replica a fresh baseline, then apply changes generated during sync.

~~~text
Replica B loses link for too long.
         |
         v
PSYNC cannot use backlog.
         |
         v
Primary builds/streams snapshot to replica (possibly diskless per config).
         |
         v
Replica loads dataset.
         |
         v
Replica receives subsequent change stream.
         |
         v
master_link_status:up; sync complete
~~~

### Costs

- Primary may need to fork/`BGSAVE` or use configured diskless sync.
- CPU, I/O, network, and memory increase.
- Copy-on-write memory can grow as the primary continues taking writes.
- Replica may have to load a large dataset and remain unready for reads per policy.
- Simultaneous full syncs across many replicas can cause severe load spikes.

**Never intentionally kill/restart multiple replicas simultaneously** in production just to "refresh data"; perform rolling operations and monitor full-sync pressure.

## 12. Partial Resync vs. Full Resync: Comparison

| Criterion | Partial Resync | Full Resync |
|---|---|---|
| Prerequisite | Compatible history/offset; sufficient backlog | No shared history or state requires full sync |
| Data transferred | Missing stream portion | Dataset snapshot plus intervening changes |
| Speed | Usually fast when gap is small | Can be slow for large datasets |
| Bandwidth | Proportional to missed bytes | Close to dataset size plus buffered delta |
| CPU/RAM/I/O | Usually lower | Can spike sharply from snapshot/load/CoW |
| Service impact | Lower | Can degrade p95/p99 and load |
| Guarantees zero write loss? | No | No |

Selection depends not solely on "30 seconds of network loss," but also on **write rate, backlog size, replid, and role changes**.

## 13. Connection Errors That Force Replicas to Resync

Common causes:

1. TCP link dropped or reset.
2. Primary DNS/host/port no longer accurate.
3. Replication authentication/ACLs changed.
4. TLS certificate/SNI or protocol version mismatch.
5. Replica blocked by firewall, routing, or security groups.
6. Primary overloaded, delaying heartbeats/replication replies.
7. OS/network packet loss or long VM pauses.
8. Primary restarted or promoted/demoted.
9. Replica restarted, losing state/cache needed for `PSYNC`.
10. Backlog too small for write rate or disconnect duration.

### Do Not Blindly Increase Every Timeout

Parameters like `repl-timeout` or `repl-ping-replica-period` govern how Redis detects silent links. Increasing timeouts reduces false positives yet delays real failure detection. Measure network jitter, CPU stalls, disk stalls, and failover SLAs before modifying configs.

## 14. Reading Replication Lag: Multiple Measurements Are Not Identical

Commonly inspected:

~~~redis
INFO replication
~~~

Fields:

- `master_repl_offset`: offset on primary.
- `slave_repl_offset` / replica offset: offset synced by replica per respective field.
- `lag`: acknowledgement/heartbeat timing inside `slaveN` on primary, not a "lost writes count."
- `master_last_io_seconds_ago`: seconds since most recent link I/O on replica.
- `master_link_status`: connection up/down.
- `master_sync_in_progress`: whether sync is currently running.

### Offset Lag Example

~~~text
Primary offset:  2,000,000
Replica offset:  1,990,000
Gap:                10,000 bytes of replication history (approx.)
~~~

Do not infer "exactly 10,000 unreplicated transactions." Offsets measure **byte positions in the stream**, not business events.

If a replica shows link `up` yet its offset stays far behind without catching up, it may be unsuitable for read-after-write or critical failover.

## 15. Replica Restarts: When Can It Partially Resume?

A restarted replica normally:

1. Loads persistence data if configured.
2. Reads role/configuration applied by service manager, Sentinel, or Cluster.
3. Identifies the current primary.
4. Establishes the replication connection.
5. Attempts to resume sync via replid/offset if valid state survived.
6. Performs full sync if history cannot be verified or baseline data is incompatible.

Never promise "replica restart always full syncs" or "replica restart always partial resyncs." Modern Redis versions can retain replication metadata inside RDB for certain **restart `PSYNC`** cases, though success depends on persistence settings, valid history, and remaining primary backlog.

### Two Contrasting Scenarios

**A — Brief restart with matching metadata:** Replica restores usable dataset/replid/offset; primary still retains backlog; partial resync may occur.

**B — Restart after wiping local data or losing backlog:** Replica lacks a valid checkpoint/history; full resync is the typical outcome.

Always check actual logs and state rather than relying solely on restart duration.

## 16. Primary Restarts: More Than Just a TCP Reconnect

Primary A restarting can impact:

- Replicas losing their link and starting reconnect attempts.
- Replication ID/history and backlog state after restart.
- AOF/RDB persistence determining how much dataset A restores.
- Sentinel/Cluster potentially executing failover while A was offline.
- Java clients needing to identify **who is currently primary**, not merely reconnecting to the old address.

If A restarts with a dataset **older** than replicas or the new primary, never let A accept writes and overwrite official topology. In Sentinel/Cluster systems, recovery workflows align A with the current leader.

**An old Redis endpoint returning online does not mean it regained valid primary status.**

## 17. Role Changes and Replication IDs

When a replica is promoted to primary, Redis must handle transitioning **replication history** so other replicas recognize their shared pre/post-promotion history.

Redis uses:

- `master_replid`: main replication ID of the current primary.
- `master_replid2`: secondary replication ID used to recognize prior history before ID change in certain scenarios.
- `second_repl_offset`: offset boundary up to which the secondary ID history remains valid.

Conceptual example:

~~~text
Before promotion:
  Primary A history = replid_A
  Replica B followed replid_A up to offset N

After promotion:
  B becomes new primary with replid_B
  B retains reference to history replid_A up to boundary N

Replica C reconnects:
  if request falls within accepted shared history
  and backlog suffices, C has a chance for partial resync.
~~~

This is an optimization for **post-failover `PSYNC`**. It does not mean every replica definitely partial resyncs or every write on the old primary survived.

## 18. Manual Failover in Standalone Replication

In a standalone test setup, role switching can be simulated:

~~~text
Primary A (:6379) -> Replica B (:6380)
~~~

Architectural steps:

1. **Halt/restrict writes** to A via application controls or authorized coordination.
2. Ensure B catches up to as much of A's state as possible.
3. Switch roles in a controlled manner.
4. Update Java's write path to the new primary.
5. Re-point A to follow B once A returns.
6. Verify offsets, check keys, reconcile inconsistencies, and resume writes.

Manual `REPLICAOF NO ONE` on B followed by `REPLICAOF hostB portB` on A establishes the new relationship, **yet is not a complete safe failover procedure** when concurrent clients are writing. You need fencing and an authoritative primary registry.

### FAILOVER Command for Controlled Primary Switchover

Redis 6.2+ offers the `FAILOVER` command to support coordinated role changes in eligible topologies/versions. Options such as `TO host port`, `TIMEOUT`, and `FORCE` have semantics that must be read carefully before use. **Never treat `FORCE` as a "safe speed-up button"**; bypassing checks increases write-loss risk.

In Sentinel/Cluster deployments, prefer **the orchestrator's native failover mechanism** instead of mixing ad-hoc manual commands.

## 19. Redis Sentinel Orchestrates Failover

Sentinel monitors standalone primary–replica groups, detects outages, and coordinates **failover** when quorum/majority and Sentinel state rules pass.

~~~mermaid
flowchart TB
    J["Java + Sentinel-aware client"] --> S["Sentinel instances"]
    S --> A["Primary A"]
    A --> B["Replica B"]
    A --> C["Replica C"]
    S -.->|"failover when A fails"| B
    B -.->|"promoted to new primary"| D["Primary B"]
    D --> E["Replicas A/C upon reconnecting"]
~~~

The diagram depicts orchestration logic; it does not imply data moves transactionally across all nodes.

### What Does Sentinel Do?

- Monitors primary and replicas.
- Distinguishes one Sentinel's failure observation from a quorum failover decision per rules.
- Picks an eligible replica to promote when necessary and permitted.
- Reconfigures remaining replicas to follow the new primary.
- Provides **current primary discovery** to clients.

Sentinel **does not** turn asynchronous replication into durable per-write consensus. Losing recent writes can still happen.

## 20. Observing Sentinel and Discovering the Primary

On a Sentinel endpoint, e.g., lab master group `mymaster`:

~~~redis
SENTINEL MASTERS
SENTINEL MASTER mymaster
SENTINEL REPLICAS mymaster
SENTINEL GET-MASTER-ADDR-BY-NAME mymaster
SENTINEL CKQUORUM mymaster
~~~

`GET-MASTER-ADDR-BY-NAME` returns the primary address Sentinel knows **at the moment of the call**, not an immutable address. If Java queries it once at startup and hardcodes the IP/port for the service's lifetime, it will fail to track failovers.

### Multiple Sentinel Endpoints Are Required

If a client configures only **one** Sentinel, that Sentinel becomes a discovery single point of failure when unreachable. Normally configure multiple Sentinel endpoints aligned with topology and access controls. Check address resolution, DNS/NAT, and ACLs on both Sentinel paths and Redis data nodes.

### When Is SENTINEL FAILOVER Appropriate?

`SENTINEL FAILOVER mymaster` triggers a manual failover through Sentinel; it is a **topology-changing operation** requiring ops approval in the respective lab/production environment. Never use it casually to experiment on systems holding live data.

## 21. Redis Cluster Has Its Own Role Mechanism

Redis Cluster manages hash slots and primaries/replicas via Cluster mechanics. Never mix Sentinel coordination into Cluster node roles as if the two systems were interchangeable.

On a Cluster node:

~~~redis
CLUSTER INFO
CLUSTER NODES
CLUSTER REPLICAS <primary-node-id>
~~~

`CLUSTER NODES` shows node IDs, addresses, legacy `master`/`slave` flags, link state, and hash-slot ranges reflecting current topology.

### Failover in Redis Cluster

A replica is elected/promoted per Cluster failover rules, and other primaries exchange cluster bus gossip to update slot ownership. Cluster-aware clients must handle `MOVED`/`ASK` and slot-map updates—not just swap a single primary hostname like Sentinel.

### Never Use REPLICAOF as a Cluster Procedure

Cluster commands and states must be managed via Cluster primitives. Attempting to override roles using standalone replication commands may be rejected or clash with topology. Prefer Cluster APIs and supported workflows.

## 22. CLUSTER FAILOVER and the Risks of Force Modes

In Redis Cluster, on a replica you can issue:

~~~redis
CLUSTER FAILOVER
~~~

This requests a role switch following the supported Cluster handshake. Variants such as:

~~~text
CLUSTER FAILOVER FORCE
CLUSTER FAILOVER TAKEOVER
~~~

serve special purposes and carry different risks from a normal switchover. **`TAKEOVER`** bypasses standard coordination safeguards and can produce divergence, split-brain, or data loss in partition scenarios.

Never treat `FORCE` or `TAKEOVER` as "fixes for a disconnected replica." They are admin operations **only for operators who understand Cluster state, quorum/slot ownership, and recovery plans**.

## 23. Split-Brain Incident: Old Primary Still Accepts Writes

Suppose:

~~~text
Network splits into two sides:
   Side 1: Primary A still accepts SET x=old-side.
   Side 2: Replica B is promoted -> SET x=new-side.
~~~

If clients reach both sides, two write branches form. Once the network heals, **only one branch becomes official history** and the other side may be demoted to replica, discarding writes exclusive to the dropped branch.

### Why Does Replication Alone Not Prevent Split-Brain?

Replication **is not** a synchronous commit protocol across all replicas. Sentinel/Cluster enforce quorum/majority rules to limit invalid failovers, yet in some network partitions an old primary can accept writes briefly before realizing it lacks quorum or replicas.

Therefore:

- Clients write only through supported discovery/topology mechanisms.
- When primary identity is uncertain, prefer **halting or rejecting sensitive writes**.
- Use fencing/leases/versions where external side effects happen.
- Maintain an authoritative source and reconcile ambiguous outcomes after partitions.

## 24. Replicas Serving Reads and Stale Data

Replicas are normally configured read-only, replying:

~~~redis
SET lab:repl:replica:demo value
# (error) READONLY ...
~~~

Actual behavior depends on `replica-read-only` and Redis product. Some setups permit special local operations on replicas, yet **replicas must never be used as independent write targets expected to sync back to the primary**.

### Reading from Replicas Requires Accepting Lag

~~~text
Java:
  SET order:42=paid -> primary ACK
  GET order:42      -> replica may return pending
~~~

If read-your-writes or auth/financial logic is needed, read the primary or use a verified consistency model. Never use a stale replica read as a reason to retry non-idempotent writes.

### replica-serve-stale-data

In standalone replication, `replica-serve-stale-data` governs how a replica responds when disconnected from its primary or syncing. When enabled, the replica may serve **stale data**; when disabled, many data commands are rejected while out of sync.

Never treat a successful `GET` from a replica as proof the replica caught up to the primary.

## 25. WAIT Reduces Last-Write Loss Risk Without Absolute Guarantees

After a write:

~~~redis
SET lab:repl:wait x
WAIT 1 1000
~~~

`WAIT 1 1000` waits up to 1,000 ms for one replica to confirm the replication offset covering preceding writes **on the same connection**. The result is the count of confirmed replicas, not a generic `OK`.

### Limits to Remember

- No replica fsync is guaranteed by `WAIT`.
- Waiting on one replica does not ensure that exact replica gets promoted.
- An ACKed replica can still fail.
- `WAIT` returns fewer than requested on timeout; always inspect the count.
- Does not create distributed transactions or durable business ledgers.

Supported Redis versions also offer `WAITAOF` to wait for AOF fsync confirmation under proper contracts. Even then, storage loss, failovers, and external state still require evaluation.

## 26. Old Primary Returns After Failover: Rejoining Is Not Reclaiming Role

One of the easiest mistakes to make:

~~~text
T0: Primary A; Replica B follows A.
T1: A loses connectivity with majority of system.
T2: Sentinel/Cluster promotes B to primary.
T3: Java client switches to B, writes new values.
T4: A returns to the network.
~~~

**What must not be done:** routing Java writes back to A solely because the old hostname responds to ping. A may hold a dataset with **writes outside B's official history**.

In a coordinated rejoin:

1. Topology manager confirms **current primary** is B.
2. A is reconfigured as a replica following B.
3. A syncs with current replication history, potentially needing a full resync.
4. Clients keep writing to primary B; A is considered a read replica only once state stabilizes.
5. Writes that existed only on A and were unrecognized by B need **separate reconciliation** if business-significant.

When A becomes B's replica, A's local dataset can be **overwritten** by B's dataset during full sync. Hence, if important diverged data is suspected, **capture evidence/backups per runbook** before allowing rejoin to wipe old history.

## 27. Sentinel Modifies Runtime Config: Avoid Overwriting It Backward

Sentinel does not merely say "B is primary"; it also sends directives instructing replicas to follow the new primary. Hence:

~~~text
original redis.conf:
   replicaof A

after failover:
   actual topology:
   A -> B (A replica, B primary)
~~~

If a service manager restarts node A with a **stale** config file or pinned template, it may point at the wrong address or cause churn if incompatible with Sentinel's config rewriting.

### Configuration Principles

- Manage config files and writable directories properly for Sentinel/Redis per deployment.
- Never overwrite runtime topology with stale static configs on every container restart.
- Verify Sentinel-updated configs and how operators persist them.
- With Helm/Kubernetes Operators, clarify which fields the operator owns.
- Do not issue `CONFIG REWRITE`/`REPLICAOF` arbitrarily when management layers enforce their own rules.

**Do not conflate Redis data nodes and Sentinel nodes**: each has distinct endpoints, commands, metrics, and config lifecycles.

## 28. When Primary Fails, Which Replica Does Sentinel Pick?

Replica promotion is not based simply on whichever replica has the fastest-responding IP. Sentinel weighs candidate health, replication data, priority settings, and failover conditions.

A config may include:

~~~conf
replica-priority 100
~~~

`replica-priority` influences Sentinel candidate selection; a replica with priority `0` is normally never promoted by Sentinel. Beyond priority, synchronization history and offset/lag affect selection.

### Why Not Pick a Lagging Replica?

Suppose:

~~~text
A primary: offset = 10,000,000
B replica: offset =  9,999,900
C replica: offset =  9,000,000
~~~

All else equal, B's history is closer to A than C's. Promoting C could lose far more writes even if C is online. Still, **never use a simple offset comparison as a complete simulation of Sentinel's replica-selection algorithm**.

### Priority Differs from "Guaranteed Promotion"

Setting high priority does not promise a replica will be promoted: networking, replication state, quorum, configuration, and peer node states can still prevent or alter failover.

## 29. Redis Cluster: Resharding and Failover Are Not the Same Operation

Redis Cluster has two topology changes Java clients must distinguish:

**Failover:** a replica becomes primary for a hash-slot range previously served by a primary.

**Resharding:** a subset of hash slots migrates from one primary to another to rebalance data distribution.

Both can produce routing replies like `MOVED` or `ASK` in relevant contexts, yet their causes and operations differ.

~~~text
Cluster before:
  A (primary slots 0..5000)
  B (primary slots 5001..10000)

Reshard:
  Subset of slots moves from A -> B

Failover A:
  A-replica promoted to serve slots formerly on A
~~~

Cluster-aware clients must refresh slot maps and execute bounded retries rather than holding a single connection to a fixed address. Moving keys across slots/nodes does not automatically enable multi-key operations spanning different slots.

## 30. Recovering a Disconnected Replica: Diagnostic Sequence

Suppose `master_link_status:down` on a replica:

~~~redis
INFO replication
ROLE
PING
~~~

Conceptual procedure:

1. **Verify roles:** which primary is the replica actually following?
2. **Check connectivity:** host/port, firewalls, routing, DNS, TLS, auth.
3. **Read logs:** why did the link drop or handshake fail?
4. **Check primary:** is it running, valid primary, and permitting replication?
5. **Check offsets/backlog:** does reconnecting still qualify for partial sync?
6. **Observe sync:** `master_sync_in_progress`, throughput, lag, and load state.
7. **Verify post-recovery:** link up, replica offset caught up, reads behave properly.
8. **Watch for recurrence:** if full sync repeats every few minutes, fix the deeper root cause.

### Do Not Start with FLUSHALL

Wiping a replica to "resync cleanly" triggers an expensive full sync and destroys forensic evidence. Never run `FLUSHALL`, delete RDB/AOF, or change roles without identifying the root cause.

## 31. Authentication and TLS on the Replication Link

Several reconnect failures stem from **connection security**, not the backlog:

- Primary password/auth token rotated.
- Replica uses a username lacking proper ACL rights.
- Primary moved to a TLS-only port while replica still uses plaintext TCP.
- TLS certificate expired or hostname verification failed.
- Redis replica booted with stale secret config.

Replication settings may include:

~~~conf
masteruser repl-user
masterauth <secret-configured-via-secret-manager>
~~~

This illustrates **parameter names**, not putting passwords into docs or source control. With Redis ACLs, the replication account must hold appropriate permissions per version/server.

### Operational Rules

- Manage secrets via secret management; never hardcode credentials in Java code or repos.
- Rotate secrets in stages to avoid cutting all replicas simultaneously.
- Synchronize TLS configs across Sentinel/Cluster and clients on endpoint changes.
- Validate server certificates/hostnames and CAs in real deployment environments.
- Never disable auth or TLS just to "fix replication" in production.

## 32. Primary Host/Port and Announced Addresses Across NAT, Docker, Kubernetes

A replica may know a primary endpoint that is **unreachable from the replica's network namespace**:

~~~text
Primary Redis container:
  internal listen: 6379
  host mapping: 16379

Replica container:
  uses 127.0.0.1:16379
  => 127.0.0.1 is the replica container itself, not primary
~~~

Addresses announced by Redis/Sentinel/Cluster must suit the **network scope of clients and peer nodes**. Announce IP/port settings, DNS, service discovery, and NAT must match the actual topology.

### Never Copy Localhost from Lab Examples into Production

On a single local host, `127.0.0.1:6379` works. Across multiple containers/pods, each has its own network namespace. When a replica fails to connect, verify routing **from inside the replica container/pod** rather than testing `PING` from a developer laptop.

## 33. repl-timeout and Heartbeats: Balancing Failure Detection

A replication link can go silent due to:

- Network outages.
- A node experiencing long CPU pauses under load.
- Unresponsive machine I/O/resources.
- Delays during snapshot synchronization.

Redis provides parameters such as:

~~~conf
repl-timeout 60
repl-ping-replica-period 10
~~~

These are common illustrative values in Redis configs, **not** universal recommendations. Their exact interaction depends on Redis version and link state.

### Trade-Offs

| Change | Potential Benefit | Risk |
|---|---|---|
| Shorter timeout | Detects silent links faster | False disconnects on jitter/CPU pauses |
| Longer timeout | Tolerates brief slowdowns | Slower detection of real outages |
| More frequent pings | Regular heartbeat signal | Slightly higher traffic and overhead |
| Larger backlog | Improves partial resync chance post-disconnect | Consumes RAM on primary |

Replication timeout settings **are not the entire failover duration of Sentinel/Cluster**. Orchestrators have their own failure-detection, quorum, and role-switch intervals.

## 34. Replication Backlog: Using Real Measurements to Size Capacity

Approximate sizing formula:

\[
\text{BacklogBudget}
\ge
\text{PeakReplicationBytesPerSecond}
\times
\text{ReconnectWindowSeconds}
\times
\text{SafetyFactor}.
\]

Example:

~~~text
Peak replication traffic: 5 MiB/s
Target link-down window:  30 s
Safety factor:            2

Estimated budget: 5 × 30 × 2 = 300 MiB.
~~~

This is a **preliminary design formula**, not an absolute Redis guarantee. If the primary restarts and loses backlog history, or failover alters `replid` without shared history, a huge backlog still cannot enable partial resync.

### Four Metrics to Watch

- `repl_backlog_size`: configured capacity.
- `repl_backlog_histlen`: length of retained history.
- `master_repl_offset`: primary's current offset.
- Replica offset and link-down duration.

When replicas repeatedly full sync after brief disconnects, **check both backlog and replid continuity**, rather than increasing backlog size by gut feel.

## 35. Full Sync and Memory: Avoiding Resource Bottlenecks

When a replica needs a full sync, the primary may generate a snapshot and transfer it. On large datasets:

- Fork/COW can inflate RAM usage.
- Write buffering during sync consumes additional memory.
- Disk I/O spikes if using disk-backed RDB.
- CPU and network spike while serializing/streaming the snapshot.
- Replica must load the dataset, affecting its ability to serve `GET`s.

### Disk-Based vs. Diskless Replication

Redis provides `repl-diskless-sync`, allowing the primary to stream RDB directly to replicas in supported scenarios instead of always writing an intermediate file on primary disk. Other parameters, like `repl-diskless-load` and batching delays, affect behavior depending on version.

~~~conf
repl-diskless-sync yes
~~~

**Never assume diskless is always better**: CPU load, network, replica RAM, replica count, disk speed, and full sync frequency must be benchmarked. Diskless replication still streams an RDB snapshot; "diskless" does not mean replication takes zero RAM or has zero latency impact.

## 36. Reading Replicas During Reconnect or Full Resync

A Java app may read from replicas to offload the primary. Yet when a link drops:

~~~text
Primary A: order:42 = shipped
Replica B: order:42 = pending (due to lag)
Java GET from B: pending
~~~

During full sync, a replica may be loading/replacing its dataset, unable to serve normal reads or returning errors depending on state/config/version.

### Read Policy Must Match Data Sensitivity

| Data | Is Reading a Lagging Replica Acceptable? |
|---|---|
| Infrequently changing content cache | Possibly, if TTL/delay tolerated |
| Near real-time metrics dashboard | Depends on acceptable delay |
| Auth status / permission revocation | Dangerous if stale read is sole source |
| Transactional inventory | Must enforce guarantees against overselling |
| Payments and balances | Usually requires authoritative transactional source |

When routing reads to replicas, enforce a required `max lag` and **fall back/deny** when replicas are unhealthy. A `link up` flag does not prove zero lag.

## 37. Java Clients After Failover: Static DNS Is Insufficient

Suppose Java connects directly:

~~~java
RedisClient client = RedisClient.create("redis://primary-a:6379");
~~~

After failover A → B:

- Old connections may drop.
- When A returns as a replica, old connections might reconnect yet `SET` returns `READONLY`.
- Clients will not know B is primary without Sentinel-aware/Cluster-aware discovery or platform-updated routing.

### Three Cases

**Standalone + manual:** the app needs a mechanism to update endpoints and enforce owner fencing when primaries swap.

**Sentinel:** use a Sentinel-aware Redis client configured with **multiple Sentinel nodes** and the master group name.

**Redis Cluster:** use a Cluster-aware client supporting slot maps, redirects, and topology refresh.

**Never** give a standalone `RedisClient` a static list of primary/replica IPs and round-robin writes across them. That ignores ownership and readily triggers `READONLY` or stale reads.

## 38. Java Lettuce: Discovery via Sentinel

Java 17+ example using Lettuce:

~~~java
import io.lettuce.core.RedisClient;
import io.lettuce.core.RedisURI;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;

import java.time.Duration;

public class SentinelDiscoveryDemo {
    public static void main(String[] args) {
        RedisURI uri = RedisURI.Builder
            .sentinel("sentinel-a.example.net", 26379, "mymaster")
            .withSentinel("sentinel-b.example.net", 26379)
            .withTimeout(Duration.ofSeconds(3))
            .build();

        RedisClient client = RedisClient.create(uri);
        try (StatefulRedisConnection<String, String> connection =
                 client.connect()) {
            RedisCommands<String, String> redis = connection.sync();

            String key = "lab:repl:sentinel:demo";
            String result = redis.set(key, "ready");
            System.out.println("write: " + result);

            String value = redis.get(key);
            System.out.println("read: " + value);
        } finally {
            client.shutdown();
        }
    }
}
~~~

**Example limits:** the two Sentinel hosts are placeholders and will not connect without a real environment. Java clients need Redis and Sentinel/TLS auth configs matching your actual deployment, plus reconnect/retry/timeout policies. Exact builder APIs depend on Lettuce version; verify against your dependency.

### Sentinel Discovery Does Not Solve Post-Failover Lost Writes

Finding B as the new primary keeps the service running, **yet does not prove B holds every write A ACKed**. Separate **discovering the new endpoint** from **data reconciliation**.

## 39. Java Lettuce: Redis Cluster Client and Topology Handling

Cluster-aware pattern:

~~~java
import io.lettuce.core.RedisURI;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.cluster.RedisClusterClient;
import io.lettuce.core.cluster.api.StatefulRedisClusterConnection;
import io.lettuce.core.cluster.api.sync.RedisAdvancedClusterCommands;

public class ClusterTopologyDemo {
    public static void main(String[] args) {
        RedisClusterClient client = RedisClusterClient.create(
            "redis://cluster-seed.example.net:6379"
        );

        try (StatefulRedisClusterConnection<String, String> connection =
                 client.connect()) {
            RedisAdvancedClusterCommands<String, String> redis =
                connection.sync();

            redis.set("lab:repl:cluster:key1", "v1");
            System.out.println(redis.get("lab:repl:cluster:key1"));
        } finally {
            client.shutdown();
        }
    }
}
~~~

This is a **Cluster routing API sample**, not production-ready code:

- A seed endpoint can die; configure multiple discovery seeds properly.
- Check topology refresh, adaptive refresh, and `MOVED`/`ASK` handling per version.
- Use ACLs/TLS and strict timeouts.
- Never send multi-key transactions/ops across different hash slots if unsupported.
- During topology changes, in-flight commands may fail or leave unknown outcomes.

Do not mistake `RedisAdvancedClusterCommands` for SQL transactions: it routes commands by slot rather than making the entire cluster atomic.

## 40. Automatic Reconnect Does Not Mean Safe Retry

Lettuce and many Redis clients auto-reconnect. That **does not** mean commands sent during a fault automatically execute exactly once.

Timeline:

~~~text
T0 Java sends INCR orders:count to Primary A.
T1 A executes INCR.
T2 Response lost due to network disconnect.
T3 Sentinel promotes B.
T4 Client reconnects to B.
T5 Application retries INCR.
~~~

Two possibilities:

- First write **replicated** to B → retry increments **twice**.
- First write existed **only on A** and was lost on failover → retry is the first increment on B.

A client seeing only a timeout **cannot distinguish** those two cases. Hence you need **application-level idempotency** and the ability to query authoritative state.

### Do Not Retry "Every RedisException"

| Command / Operation | Behavior When Retried After Unknown Outcome |
|---|---|
| `GET` | Read-only; can retry if concurrent changes are tolerable |
| `SET key fixedValue` | Value-idempotent, though check TTL/versions/races |
| `INCR`/`DECR` | Can double-count |
| `LPUSH`/`RPUSH` | Can append duplicate items |
| `XADD *` | Can generate **two IDs** on retry |
| `SADD sameMember` | Set-member idempotent, yet check other side effects |
| Lua check-and-update | Atomic per run, **not automatically** idempotent across two runs |

For important writes, pass a `requestId` and store a result marker inside the same Redis operation if possible, or use a database transaction/outbox to identify logical operations.

## 41. Java: Designing Timeouts, Backoff, and Idempotent Retries

A Redis access layer in Java should implement:

- Distinct connection timeouts and command timeouts.
- Maximum retry budgets bounded by the overall HTTP request deadline.
- Jittered backoff on transient errors to prevent **thundering herds** after failover.
- Error classification: `READONLY`, `MOVED`, `ASK`, network errors, timeouts, `WRONGTYPE`, `NOPERM`.
- Separating **connection reconnect** from **retrying a business operation**.
- Correlation IDs and idempotency keys for non-idempotent writes.
- Circuit breakers/overload policies while Cluster/Sentinel stabilizes.
- Never blocking Lettuce's event loop with heavy waiting or recovery logic.

Pseudocode:

~~~java
Result executeWrite(Operation operation, RequestId id) {
    for (int attempt = 1; attempt <= MAX_ATTEMPTS; attempt++) {
        try {
            // Operation must detect whether the logical request already ran.
            return operation.executeIdempotently(id);
        } catch (RedisTopologyTransientException e) {
            refreshTopology();
            sleepWithBoundedJitter(attempt);
        } catch (RedisOutcomeUnknownException e) {
            // Do not blindly re-run INCR/XADD without deduplication.
            return reconcileOrReportUnknown(id);
        }
    }
    return Result.RETRY_EXHAUSTED;
}
~~~

**This is pseudocode, not built-in Lettuce classes.** It illustrates the contract and error branches; `RedisTopologyTransientException`, `RedisOutcomeUnknownException`, and `executeIdempotently` must be defined by your application around the client's exceptions.

### With Real Commands, You Cannot Always Know If the Old Command Ran

If a connection drops before receiving a reply, reconnecting cleanly does not tell you whether the prior command ran. Business writes that forbid duplication require **invariant contracts** or an authoritative source for investigation.

## 42. Distinguishing Topology Incidents from Data Errors

Post-role-change errors may reflect:

| Symptom | Possibility | Resolution |
|---|---|---|
| `READONLY You can't write against a read only replica` | Client still sending writes to demoted node | Refresh discovery, connect to new primary |
| `MOVED <slot> <host:port>` | Cluster slot owner changed | Cluster-aware redirect and slot-map refresh |
| `ASK <slot> <host:port>` | Slot actively migrating | Handle `ASK` per Cluster protocol |
| Connection refused / timeout | Node down, routing/DNS/firewall, or failover | Backoff/reconnect, monitoring |
| `NOAUTH`/`WRONGPASS` | Wrong credentials or unauthenticated | Check secrets/ACLs; never retry infinitely |
| `WRONGTYPE` | Wrong data/key schema | Failover won't fix it; fix data schema |
| Stale read after `SET` | Reading from lagging replica | Read primary or adjust consistency policy |
| Repeated full syncs | Backlog/history too small or unstable link | Root-cause diagnostics, capacity planning |
| `LOADING` on replica | Loading dataset/snapshot | Wait for ready state; avoid routing sensitive reads |

**Never run `REPLICAOF NO ONE` at every Redis error.** Many errors stem from networking, auth, stale topology caches, or application data bugs.

## 43. Case Study A: 5-Second Replica Network Outage

Suppose:

~~~text
Primary A: replication stream averages 500 KiB/s
Replica B: link down 5 s
Backlog A: 16 MiB
~~~

Backlog needed for the gap is approximately:

\[
500\ \mathrm{KiB/s}\times5\ \mathrm{s}=2500\ \mathrm{KiB}\approx2.44\ \mathrm{MiB}.
\]

If `replid` did not change in a way breaking shared history and the backlog still retains B's offset, Redis **has a good chance** of partial resync without transferring the full dataset.

### Verification Steps

1. Read `master_link_status` on B before/after the outage.
2. Track A's `master_repl_offset` and B's `slave_repl_offset`.
3. Inspect server logs for `PSYNC` or full resync.
4. Watch B catch up on offsets and `master_sync_in_progress` return to 0.
5. Measure Redis and Java p95/p99 during recovery.

Never rely solely on `link=up` as proof B already holds every write at that instant.

## 44. Case Study B: 20-Minute Replica Outage and Full Sync

Suppose:

~~~text
Primary A: stream 3 MiB/s
Replica B: link down 20 minutes
Backlog A: 64 MiB
~~~

Missed bytes at average throughput:

\[
3\ \mathrm{MiB/s}\times1200\ \mathrm{s}=3600\ \mathrm{MiB}.
\]

A 64 MiB backlog **cannot retain the full gap** in this hypothetical scenario. B normally needs a full resync:

~~~text
Partial PSYNC cannot be satisfied
  -> snapshot dataset
  -> transfer to B
  -> B loads snapshot
  -> replay changes generated during sync
  -> link online
~~~

### Capacity Preparation

- Ensure enough memory headroom for CoW and buffering.
- Verify bandwidth between A and B and whether QoS/rate limits apply.
- Avoid launching multiple huge full syncs simultaneously.
- Evaluate `repl-diskless-sync` against storage/config.
- Verify B is safe to re-enter the read pool only after completion.

**Do not conclude that raising backlog to 3,600 MiB is always optimal.** RAM cost may outweigh the benefit; weigh incident frequency, network capacity, and HA strategy.

## 45. Case Study C: Failover Succeeds Yet Loses an ACKed Write

Timeline:

~~~text
T0: A primary, B replica.
T1: Java SET payment:42=paid -> A returns OK.
T2: B has not received SET yet.
T3: A loses connectivity with failover voters.
T4: Sentinel/Cluster promotes B.
T5: Java GET payment:42 on B -> old value / missing.
~~~

Failover restored service availability, yet **a write ACKed by the old primary vanished from the history clients now see**.

### Right Perspective

- Do not treat this as a "contradiction in replication"—async replication allows lag.
- Do not assume `WAIT 1` eliminates all risk; replica ACKs are not durable guarantees across all nodes.
- If `payment:42` is an authoritative business record, the architecture placed too much risk on async Redis.
- Keep ledgers/transactions in an appropriately guaranteed store; Redis can act as a synced cache.

### Investigation

Compare request IDs and business commit results, primary/replica offsets, failover logs, persistence state, and source of truth. Never manually treat returning old A as the "newest truth" while ignoring post-failover integrity.

## 46. Case Study D: Old Primary Restarts After Sentinel Promoted Another

Suppose while A was down, B received 100 new write commands. When A returns:

~~~text
Old A:
  data from before failover

New B:
  new data after failover
~~~

Under proper coordination, A is detected and reconfigured as **B's replica**, potentially needing a full sync to match the new history. A must not reclaim primary status merely because it used to be the endpoint.

### Issue with Static Clients

If Java still holds a URI pointing to A:

~~~text
redis://old-primary-a:6379
~~~

after rejoin, A returns `READONLY`. The real fix is Sentinel-aware discovery or managed endpoint updates; never turn off `replica-read-only` just to temporarily write to A.

## 47. Case Study E: Redis Cluster Failover and Stale Client Topology Cache

Suppose slots belonged to primary A, and A's replica B is promoted. The Java Cluster client still caches the old slot map:

~~~text
Java command -> A (no longer serves old slot)
  -> error / MOVED / connection failure
Java refreshes topology -> B
  -> new requests route to B
~~~

A capable Redis Cluster client handles redirects and updates slot owners. However:

- A valid redirect does not prove the earlier command failed to run.
- If the client retries an `INCR` after timeout, double increments can happen.
- During concurrent failover/resharding, enforce bounded retries and topology refresh.
- With multi-slot pipelines, result ordering and retries follow client contracts.

Never use a standalone socket client against a Cluster and silently ignore `MOVED`.

## 48. Observing Role Churn and Reconnect Risks

Useful metrics:

~~~text
redis_replication_role
redis_replication_link_up
redis_primary_replication_offset
redis_replica_replication_offset
redis_replication_offset_gap_bytes
redis_replication_full_sync_total
redis_replication_partial_sync_total
redis_replication_reconnect_total
redis_failover_total
redis_replica_sync_duration_seconds
redis_client_readonly_errors_total
redis_client_redirects_total
redis_client_command_timeouts_total
redis_client_retries_total
~~~

These names are **design suggestions** for your metric schema, not mandatory Redis Exporter field names. On Redis servers:

~~~redis
INFO replication
INFO stats
INFO persistence
ROLE
~~~

In `INFO stats`, some versions expose counters like `sync_full`, `sync_partial_ok`, and `sync_partial_err` to track resynchronization history; verify exact field names in your version.

### Alert Signals

- Prolonged replication link down.
- Growing offset gap; replica failing to catch up.
- Multiple full syncs within an hour.
- Promotion/failover counts higher than expected.
- Rising client `READONLY` errors post-failover.
- Continuous `MOVED`/`ASK` spikes outside planned resharding.
- Replication reconnect loops from bad auth/TLS.
- Steep snapshot/CoW memory spikes during full resync.

Scrape metrics from **all involved nodes**, not solely the current primary.

## 49. Runbook: Replica Loses Link While Primary Remains Healthy

**Goal:** recover the replica without unnecessarily switching primaries.

**Step 1 – Verify nodes and roles.** Use `ROLE`, `INFO replication` on both A and B.

**Step 2 – Verify network.** DNS, firewall, port, TLS, and auth from B's perspective to A.

**Step 3 – Check link status.** `master_link_status`, `master_last_io_seconds_ago`, offsets.

**Step 4 – Check backlog.** Stream rate × downtime, whether backlog history remains.

**Step 5 – Observe reconnect.** Partial vs. full resync, sync duration, and resource usage.

**Step 6 – Check data-read readiness.** Has B caught up and is it safe for read traffic?

**Step 7 – Investigate root cause.** Network flapping, credential rotation, overcommitted CPU, disk latency, OOM.

**Step 8 – Prevent recurrence.** Update alerts, capacity, and playbooks instead of restarting to mask bugs.

Do not swap primary roles if only a single replica lost its link and the system is serving normally, unless specifically warranted operationally.

## 50. Runbook: Primary Fails and Orchestrator Begins Failover

**Step 1 – Isolate scope:** is the primary truly dead or unreachable by only one client?

**Step 2 – Identify mechanism:** Sentinel, Redis Cluster, or manual standalone?

**Step 3 – Prevent multiple primaries:** avoid impulsive `REPLICAOF NO ONE` / `CLUSTER FAILOVER TAKEOVER`.

**Step 4 – Observe election/switchover:** inspect Sentinel or Cluster status per authorized ops tooling.

**Step 5 – Watch clients:** discovery, reconnects, `READONLY`, `MOVED`, and timeouts.

**Step 6 – Assess write loss:** offsets, replication lag, AOF/RDB, and business sources.

**Step 7 – Verify new primary:** read/write a dedicated **lab/health-check** key rather than altering business keys.

**Step 8 – Rejoin old primary:** per topology workflow; never auto-promote the old node.

**Step 9 – Reconcile:** resolve logical writes that timed out or vanished after failover.

**Step 10 – Post-incident log:** actual RPO/RTO, failover timestamps, client errors, root cause.

For sensitive systems, never declare "failover succeeded" from `PING` alone; verify **accurate roles, data integrity, and write routing**.

## 51. Exercise A — Identifying Primary and Replica

Prepare a **lab** Redis with one primary and one replica, e.g.:

~~~text
Primary: 127.0.0.1:16379
Replica: 127.0.0.1:16380
~~~

Never use production Redis ports; launch isolated instances dedicated to the lab.

On primary:

~~~redis
ROLE
INFO replication
~~~

On replica:

~~~redis
ROLE
INFO replication
~~~

**Questions:** how many replicas are connected to the primary? Which host/port does the replica follow? What is `master_link_status`?

**Answer:** read actual output rather than assuming from port numbers. When healthy, the primary sees the replica online and the replica reports the right primary with `master_link_status:up`. Fix any lab misconfiguration before practicing failover.

## 52. Exercise B — Simulating a Brief Replica Disconnect

In the lab:

1. Write several test keys to the primary.
2. Induce a brief **reversible** network disruption to the replica without touching production.
3. Observe `master_link_status:down` on the replica if the outage lasts long enough for detection.
4. Restore networking.
5. Observe the replica reconnecting and sync logs.

**Question:** how do you tell it was a partial resync?

**Answer:** inspect replication logs and counters `sync_partial_ok`/`sync_full` if supported by your version, along with replid/offset/backlog. Never treat `GET` returning the right value alone as proof of "guaranteed partial sync."

## 53. Exercise C — Sizing Backlog and Analyzing Trade-Offs

Given:

~~~text
Peak replication stream = 4 MiB/s
Expected link down      = 20 s
Current backlog         = 32 MiB
~~~

**Questions:**

1. Roughly how much replication history is needed for the gap?
2. Is a 32 MiB backlog guaranteed sufficient?
3. When raising backlog to 128 MiB, what is the cost?

**Answer:**

\[
4\times20=80\ \mathrm{MiB}.
\]

A 32 MiB backlog is likely insufficient, forcing a full sync. Increasing to 128 MiB improves partial sync chances when histories match, yet consumes extra RAM and cannot solve replid/history mismatches or longer outages.

## 54. Exercise D — Primary Crash and Manual Promotion

Strictly in a lab **not coordinated by Sentinel/Cluster**, set up:

~~~text
A primary -> B replica
~~~

**Analysis tasks:**

1. Write test keys to A and verify B catches up.
2. Simulate A becoming unavailable and block writes to A.
3. Describe promoting B to primary using `REPLICAOF NO ONE`.
4. Describe rejoining A as B's replica when A returns.
5. Explain why clients must pause/re-route and reconcile writes.

**Answer:** manual promotion lacks automatic consensus, and A/B may have divergent histories. Clients must write only to the system-confirmed primary; the old primary or replicas must sync to the right history.

## 55. Exercise E — Distinguishing Sentinel from Cluster

Compare two setups:

~~~text
Environment 1:
  Redis standalone primary + replicas + Sentinel ensemble

Environment 2:
  Redis Cluster with 3 primaries + 3 replicas
~~~

**Questions:**

1. With Sentinel, how do clients discover the new primary?
2. With Cluster, how do clients know which node owns a key?
3. Is `REPLICAOF NO ONE` the standard failover operation for both?

**Answer:**

1. Sentinel discovery by master group name across multiple Sentinel endpoints.
2. Cluster-aware clients maintain a slot map and handle redirects/topology changes.
3. No; each topology uses its own role-change workflow to prevent conflicting manual writes.

## 56. Exercise F — Client Receives READONLY After Failover

Timeline:

~~~text
Primary A fails.
B is promoted.
A returns as B's replica.
Java still connects to redis://A:6379.
Java SET x 1 -> READONLY.
~~~

**Question:** should you disable `replica-read-only` on A so the app can keep writing?

**Answer:** no. Fix discovery/write routing to point to B and prevent split-brain. Allowing local writes on a replica will not replicate back to the primary and leads to confusing state.

## 57. Exercise G — Stale Read from a Replica

Suppose:

~~~text
Primary A accepts SET stock:42=0 -> OK
Replica B hasn't received the write, still holds stock:42=1
Java GET stock:42 from B -> 1
~~~

**Question:** does B reporting `master_link_status:up` prove `GET` is always fresh?

**Answer:** no. Link up does not eliminate replication lag. Sales decisions require atomic operations on an authoritative source; never decide to sell based solely on a stale read.

## 58. Exercise H — WAIT and Failover Risk

On a lab Redis with replicas:

~~~redis
SET lab:repl:exercise:wait value
WAIT 1 1000
~~~

**Questions:**

1. Why use the same connection after `SET`?
2. Does `WAIT` returning `1` mean the replica fsynced?
3. If replica B ACKed, then B dies and a third replica C is promoted, what happens to the data?

**Answer:** `WAIT` tracks replication offset per connection without confirming fsync; another promoted replica C might lack the write. Never turn `WAIT` results into an absolute durability guarantee across all failures.

## 59. Exercise I — Unknown Outcome with INCR

~~~text
Java sends INCR counter:orders.
Primary A runs it.
Reply drops.
Client fails over to primary B.
Java wants to retry.
~~~

**Question:** is automatic retry safe?

**Answer:** no, because B might already have received the first increment or might not have. Design logical request IDs, atomic idempotency markers/transactions, or reconcile against business sources. Never assume library retries know the exact outcome.

## 60. Exercise J — Planning a Rolling Restart

A group has:

~~~text
Primary A
Replica B
Replica C
Large dataset, finite backlog
~~~

**Task:** describe a restart order minimizing service disruption.

**Suggested Answer:**

1. Check health/lag and verify enough healthy replicas exist.
2. Restart **replicas one at a time** in a controlled fashion, never simultaneously.
3. Wait for the restarted replica to catch up and check resync/CPU/RAM.
4. To restart the primary, run a controlled failover via Sentinel/Cluster (never just kill it casually).
5. Verify client rediscovery and write paths.
6. When the old primary returns, verify its rejoin role and replication link.
7. Reconcile a few lab/health-check keys and monitor replication errors.

**Never** treat rolling restarts as a cure-all; they can trigger heavy full syncs and heighten under-replication risk if performed while a cluster is already degraded.

## 61. Exercise K — Classifying Errors and Writing a Runbook

Given three symptoms:

~~~text
1. Replica B: master_link_status:down, auth error in logs.
2. Java: MOVED after Redis Cluster resharding.
3. Java: READONLY after Sentinel failover.
~~~

**Question:** which symptom requires fixing replication credentials, topology refresh, or primary discovery?

**Answer:**

1. Fix auth/ACL/TLS on the **replication link**, not enlarging the backlog first.
2. Use Cluster-aware redirects / slot-map refresh.
3. Use Sentinel-aware discovery or updated endpoints; never write to replicas.

Never lump all symptoms together as "Redis is slow" or "needs a restart."

## 62. Common Misconceptions

| Myth | Accurate Fact |
|---|---|
| "A readable replica has caught up with primary." | Replicas can serve stale data. |
| "Primary returning OK means all replicas have the write." | Replication is asynchronous by default. |
| "A disconnected replica always needs full sync." | With matching replid/offset and sufficient backlog, partial resync works. |
| "The backlog is unlimited history." | It is a finite buffer; old bytes are overwritten. |
| "Backlog size = number of keys stored." | Backlog counts replication stream bytes, not keys. |
| "Offset is the number of processed transactions." | Offset is a byte position in the replication stream. |
| "Two nodes with equal offsets hold identical datasets." | Requires matching replication history ID/lineage. |
| "Replica restarts always full sync." | May partial sync if restart `PSYNC` metadata aligns. |
| "Restarting the old primary reclaims primary role." | Role is governed by active topology and orchestration. |
| "`REPLICAOF NO ONE` is safe leader election." | It is a role-change operation, not consensus. |
| "`SENTINEL FAILOVER` means zero data loss." | Failover improves availability; async lag still exists. |
| "Sentinel and Redis Cluster use the same slot/role mechanics." | Sentinel manages standalone groups; Cluster adds hash slots/redirects. |
| "`CLUSTER FAILOVER TAKEOVER` is always safe." | Force mode skips checks and raises consistency risks. |
| "`READONLY` after failover means disable `replica-read-only`." | Route writes to the current primary instead. |
| "`MOVED`/`ASK` means corrupted data." | Normally reflects Cluster slot/topology routing. |
| "`WAIT 1` = replica fsynced write to disk." | `WAIT` checks replication ACKs, not durable fsync. |
| "`WAITAOF` is a cross-system transaction." | Does not replace backups, failover, or SQL transactions. |
| "Auto-reconnect means `INCR` retries run exactly once." | Pre-disconnect outcome may be unknown. |
| "One Sentinel endpoint suffices for HA clients." | Avoid single points of failure in discovery. |
| "When old primary returns, switch to it because it looks newer." | It may hold a discarded branch; rejoin under the official primary. |
| "Measuring lag seconds alone reveals exact write loss." | Need offsets, write patterns, and authoritative sources. |
| "Just raising timeouts eliminates disconnects." | Masks network/auth/resource bugs and slows failure detection. |
| "Restarting all replicas at once saves time." | Triggers multiple simultaneous full syncs and HA risk. |

## 63. Checklist Before Handling Role Changes and Reconnects

- [ ] Identified topology: standalone, Sentinel, or Redis Cluster?
- [ ] Application separates primary and replica on write/read paths?
- [ ] Monitoring `ROLE` and `INFO replication` across all nodes?
- [ ] Tracking replication IDs, offsets, backlog, and link status?
- [ ] Backlog sized for byte throughput and desired downtime window?
- [ ] Clear understanding of when partial sync vs. full sync occurs?
- [ ] RAM/disk/network headroom reserved for full resync and CoW?
- [ ] Rolling restart policy preventing simultaneous multi-replica full syncs?
- [ ] Config persists the right primary role across restarts after failover?
- [ ] Old primary rejoins following new primary without accepting rogue writes?
- [ ] Permissions restricted on `REPLICAOF`/`FAILOVER`/`CLUSTER FAILOVER`?
- [ ] Sentinel quorum, multiple endpoints, and master-name discovery verified?
- [ ] Cluster-aware client handles `MOVED`/`ASK` and refreshes slot maps?
- [ ] Auth/ACL/TLS configured consistently for replication and Sentinel/Cluster?
- [ ] Announce addresses/DNS/NAT accurate across all network namespaces?
- [ ] Sensitive reads prevented from routing to lagging replicas?
- [ ] Reconciliation planned for writes ACKed on old primary yet missing on new primary?
- [ ] Unknown-outcome timeouts and idempotency handled for `INCR`/`XADD`?
- [ ] `WAIT`/`WAITAOF` used with accurate semantics if required?
- [ ] RPO/RTO defined and measured in failover drills?
- [ ] Full/partial resync counts and reconnect loops monitored?
- [ ] Network partition and failover drills tested in lab?
- [ ] Post-incident verification runbook and authoritative data source in place?

## 64. Summary

**Role changes, restarts, and connection recovery** are routine operational events in Redis replication. When a replica loses its link, it attempts to reconnect using **replication ID and offset**: if the primary still holds the missing stream segment in its **replication backlog**, **partial resynchronization** can run; if compatible history is gone, **full resynchronization** transmits a snapshot plus subsequent changes. Full sync consumes far more CPU, RAM, I/O, and bandwidth than partial resumption.

When a primary fails, **Sentinel** or **Redis Cluster** can orchestrate promoting a replica and updating topology, yet replication remains **asynchronous** by default. A write that returned `OK` on the old primary can still vanish on the new primary. `WAIT` checks replica offset confirmations without proving fsync; `WAITAOF` on supported versions adds AOF persistence confirmation. Never invoke `REPLICAOF NO ONE`, `CLUSTER FAILOVER FORCE/TAKEOVER`, or write to an old primary arbitrarily.

For Java, **primary rediscovery**, reconnect handling, Cluster slot-map refresh, handling `READONLY`/`MOVED`/`ASK`, bounded retries, and **idempotency** matter just as much as replication itself. When an old primary returns, it must rejoin the official topology rather than reclaiming writes. Reliable platforms monitor **role/link/offset/lag/full syncs**, maintain headroom and rolling restarts, practice failover runbooks, measure RPO/RTO, and rely on a business data source with durability matching requirements.

## References

- [Redis — Replication](https://redis.io/docs/latest/operate/oss_and_stack/management/replication/) — replication IDs, offsets, PSYNC, backlog, full/partial resynchronization.
- [Redis — REPLICAOF](https://redis.io/docs/latest/commands/replicaof/) — switching upstream primary and stopping replication.
- [Redis — ROLE](https://redis.io/docs/latest/commands/role/) and [INFO](https://redis.io/docs/latest/commands/info/) — role, link, sync, and offset state.
- [Redis — Redis Sentinel](https://redis.io/docs/latest/operate/oss_and_stack/management/sentinel/) — discovery, failover, primary–replica monitoring config.
- [Redis — Redis Cluster](https://redis.io/docs/latest/operate/oss_and_stack/management/scaling/) — hash slots, topology, and failover.
- [Redis — CLUSTER FAILOVER](https://redis.io/docs/latest/commands/cluster-failover/) — manual role switchover in Cluster.
- [Redis — WAIT](https://redis.io/docs/latest/commands/wait/) and [WAITAOF](https://redis.io/docs/latest/commands/waitaof/) — replication and AOF fsync confirmation.
- [Redis — FAILOVER](https://redis.io/docs/latest/commands/failover/) — coordinated primary switchover in supported topologies.
