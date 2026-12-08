# Failover, Failure Domains, and Availability on Node Loss in Redis Cluster

## 1. The Problem: If One Redis Node Disappears, Can the Application Keep Serving?

A Java learning platform uses Redis to store lesson caches, profile Strings/Hashes, temporary permission Sets, leaderboard Sorted Sets, Streams, TTLs, and counters. Initially, the system ran one Redis primary and one replica. As data and QPS outgrew a single primary, the team deployed **Redis Cluster** to shard keys across multiple primaries with replicas per primary.

During peak hours, a server loses power. The questions to answer go well beyond "Does Redis automatically promote a primary?":

- Was the failed node a **primary** or a **replica**? Which hash slots did it hold?
- Are replicas of that primary still alive in **another failure domain**?
- Does the Cluster still have a **majority of voting primaries** to run an election?
- Will affected slots be served again by a new primary?
- Can Java clients refresh their slot maps promptly and handle `MOVED`/`ASK`/timeouts?
- Could writes that returned `OK` right before the node died be lost?
- If an entire availability zone fails, do services still meet SLOs and RPO?

**This lesson directly covers "Failover, Failure Domains, and Availability on Node Loss" in the Redis Cluster chapter**, part of module `DATABASE_ENGINE_KEY_VALUE_REDIS`. It connects knowledge of Strings, Hashes, Sets, Sorted Sets, Streams, TTLs, persistence, replication, clustering, Java clients, and performance diagnostics to solve a real distributed incident.

### Learning Objectives

After this lesson, you can:

1. Read primary–replica topologies, slot ownership, and failure domains.
2. Explain `PFAIL`, `FAIL`, node failure timing, and failover voting mechanics.
3. Distinguish replica loss, primary loss, full shard loss, network partitions, and full AZ loss.
4. Place replicas so a primary and its replica do not die together when a single failure domain fails.
5. Analyze `cluster-require-full-coverage`, minority partitions, and serving remaining live slots.
6. Separate **failover availability** from **replication durability**; understand async replication, RPO, and write loss risk.
7. Use `CLUSTER INFO`, `CLUSTER NODES`, `CLUSTER SHARDS`, `INFO replication`, and monitoring metrics.
8. Build a Java Cluster-aware client with topology refresh, retry classification, and end-to-end recovery checks.
9. Design bounded lab/chaos tests and safe incident-response runbooks.

## 2. Redis Cluster: 16,384 Hash Slots and Multiple Primaries

Redis Cluster partitions the keyspace into **16,384 hash slots**, numbered 0 to 16,383. For an ordinary key:

\[
\text{slot}=\operatorname{CRC16}(\text{key})\bmod 16384
\]

Each slot is assigned at any given time to one **primary** per cluster topology. That primary's replica stores a copy of data belonging to that primary. Unlike standalone+Sentinel, Cluster combines **sharding** with **replication and failover** inside every primary–replica group.

```text
                                  Redis Cluster
                    16,384 slots divided across 3 primaries

             +-------------------+-------------------+
             |                   |                   |
         Primary A           Primary B           Primary C
        slots 0..5460      slots 5461..10922    10923..16383
             |                   |                   |
         Replica A           Replica B           Replica C
        (other AZ)          (other AZ)          (other AZ)
             |                   |                   |
             +---------- cluster gossip/bus ----------+

Java Cluster client:
  key -> CRC16 slot -> primary currently holding slot
  failover/reshard -> refresh routing topology
```

In this three-primary, three-replica example, losing primary B can recover if replica B is eligible for promotion and the cluster retains a majority of voting primaries. **A new primary** then takes over slots 5461..10922.

### 2.1. Replicas Do Not Split a Primary's Data in Half

Adding Replica A **does not** split Primary A's slots in two. Replica A keeps a backup copy of Primary A's dataset for redundancy and optionally routed reads. If Primary A is a hot shard due to a hot key, a replica can offload some read load, yet **cannot take over writes for the hot key**.

### 2.2. Cluster Has No Single Primary for All Keys

A Java service cannot point a static URI at A and expect `SET course:42 ...`, `HSET profile:42 ...`, and `XADD stream:42 ...` across all slots to succeed. Clients need **Cluster-aware routing** or redirect handling from Redis.

| Deployment | Data ownership | Primary switch on error | Typical client |
|---|---|---|---|
| Standalone Redis | One server | No auto-failover | RedisClient/Jedis standalone |
| Plain Primary + replicas | One primary, copies | Not automatic via REPLICAOF alone | Custom topology client |
| Redis Sentinel | One primary per Sentinel-monitored group | Sentinel-coordinated | Sentinel-aware |
| **Redis Cluster** | **Multiple primaries, each holding a slot set** | **Per-shard Cluster election** | **Cluster-aware** |

**Never use a Redis Sentinel master name to solve routing across 16,384 slots.** They are two distinct topology models.

## 3. What Is a Failure Domain?

A failure domain is a group of resources that can **fail together from one root cause**: same physical machine, rack, network switch, power supply, hypervisor, Kubernetes node, availability zone (AZ), datacenter, or shared config.

Two Redis processes on different ports of the same VM are **two processes**, not two independent failure domains.

### 3.1. Four Failure Layers and Blast Radius

| Layer | Typical incident | If primary and replica share the layer |
|---|---|---|
| Process | Redis process crashes | Can lose only one process |
| Host/VM | Machine/OS/hypervisor dies | **Simultaneously loses** primary and replica on that host |
| Rack/network | ToR switch or uplink drops | All nodes behind the switch lose connectivity |
| AZ/datacenter | Regional power, network, or cloud service outage | **Loses every node in the AZ** |

For a six-node Cluster spread across three AZs, the goal is usually surviving **a total single-AZ loss** while retaining a majority of primaries and a surviving replica for each lost primary.

### 3.2. Anti-Pattern: Primary and Replica in the Same AZ

```text
AZ-A: Primary A + Replica A
AZ-B: Primary B + Replica B
AZ-C: Primary C + Replica C
```

If AZ-A goes down, both Primary A and Replica A die together. The Cluster has no live copy to take over A's slots, even though AZ-B/C remain healthy. This is a **correlated failure** placement mistake, not a `CLUSTER FAILOVER` syntax bug.

### 3.3. Cross-AZ Staggered Placement Across Three AZs

With three primaries (A/B/C) and three replicas (Ra/Rb/Rc), place them as:

```text
AZ-1: Primary A  + Replica C
AZ-2: Primary B  + Replica A
AZ-3: Primary C  + Replica B

If AZ-1 is lost: A dies, Replica A survives in AZ-2.
If AZ-2 is lost: B dies, Replica B survives in AZ-3.
If AZ-3 is lost: C dies, Replica C survives in AZ-1.
```

After losing any single AZ, **two of the three original primaries** and a replica of the lost primary remain alive in another AZ; in principle, the cluster can elect a replacement primary for that shard if other failover conditions hold.

**This is a placement design, not a zero-RTO/RPO promise.** Surviving nodes must still have enough CPU/RAM/network capacity after promotion, Sentinel/Cluster links must work, and clients must refresh topology.

### 3.4. Quorum Cannot Fix Bad Placement

A cluster can retain voting majority yet **have zero surviving replicas for the lost shard**. Without a candidate, those slots cannot be served. Conversely, a replica holding data yet stranded in a network partition without election conditions met cannot safely self-promote.

Availability requires simultaneously:

\[
\text{Availability}
\Rightarrow
\text{replica alive}
\land \text{majority voting}
\land \text{reachable clients}
\land \text{sufficient resources}
\]

This is an illustrative condition model, not a formal probability formula. Verify via failure injection per failure domain.

## 4. Failure Detection: PFAIL First, FAIL Second

Redis Cluster nodes communicate over the **cluster bus**, exchanging gossip and peer states. When a node stops responding within a threshold, an observing node marks it:

- **`PFAIL`** (possible failure): a **local** judgment that a node may have failed.
- **`FAIL`**: a cluster-recognized failure state reached after exchanging failure reports and meeting the majority-of-masters criteria per protocol.

### 4.1. cluster-node-timeout

In cluster configuration:

```conf
cluster-enabled yes
cluster-node-timeout 15000
```

`cluster-node-timeout` is measured in **milliseconds**. For instance, 15,000 ms sets the baseline threshold before a node treats an unresponsive peer as possibly failing, also affecting failover logic and related timers.

**Never infer "a new primary is guaranteed ready in exactly 15 seconds."** From physical failure to application recovery, there is detection, propagation, election, promotion, gossip, client refresh, and reconnect. Actual recovery time can be longer.

### 4.2. One Node Thinking PFAIL Is Not Enough to Reassign Slots

```text
T0   Primary A loses network
T1   Primary B suspects A: PFAIL
T2   Primary C also reports A unreachable
T3   Eligible primaries confirm failure state: FAIL
T4   Replica A becomes eligible to start an election
T5   Replica A wins majority primary votes: promoted
T6   Slot ownership/topology spreads to peers and clients
```

PFAIL/FAIL states can be observed with:

```bash
redis-cli -p 7000 CLUSTER NODES
```

In output, flags like `fail?` (possible fail/PFAIL) or `fail` represent state observed by the responding node, not necessarily an instantaneous global fact across all nodes.

### 4.3. Network Partitions Differ from Process Crashes

A primary can remain running yet lose contact with most of the cluster due to a network partition. Nodes on the majority side see it as PFAIL/FAIL and fail over under quorum. That is why Redis Cluster uses majority voting and prevents every isolated partition from serving writes indefinitely.

**Never use PING against a single node as proof the cluster is healthy.** A node may reply PONG to Java while having lost quorum/slot authority to accept writes safely.

## 5. Election and Replica Promotion: Who May Replace a Primary?

In Redis Cluster, **primaries hold voting rights**, and replicas are **candidates** for promotion. Once a primary is confirmed failed, an eligible replica initiates a failover election and must win a majority of votes from voting primaries in the cluster configuration.

Candidate eligibility typically involves:

- Actually being a replica of the failed primary.
- Having replication data fresh enough within configured limits.
- Being permitted to fail over (not disabled via replica-no-failover).
- Being able to reach surviving primaries to request votes.
- Satisfying priority/offset/rank and epoch requirements of the algorithm.

### 5.1. Majority of Primaries Differs from Majority of Total Nodes

In a cluster with **3 primaries + 3 replicas**:

- Majority of **3 primaries** is **2**.
- It is not "any 3 out of 6 Redis nodes alive is enough."
- A replica holding data cannot unilaterally declare itself primary if automatic election rules are not satisfied.

In a cluster with **5 primaries**:

- Majority is 3 out of 5.
- Losing three primaries in one partition prevents the remaining side from electing failovers regardless of how many replicas live there.

### 5.2. Newer-Offset Replicas Usually Have an Advantage

Two replicas of the same primary may hold different replication offsets:

```text
Primary A offset=2000000 (before failure)
Replica A1 offset=1999900
Replica A2 offset=1970000
```

Replica A1 is typically the fresher candidate; failover election considers rank/priority and replication offset. Still, never claim the highest offset is **guaranteed** to win: voting reachability, networking, replica priority, and other conditions also apply.

### 5.3. Slot Ownership Epochs and Fencing

Redis Cluster uses **configuration epochs** to resolve conflicting slot ownership info after elections/failovers. When a new primary wins, epoch/slot updates propagate so nodes converge on the valid owner.

This is a crucial internal mechanism, yet **does not replace fencing in systems outside Redis**. For example, if an old worker held a lease and keeps writing to an external database after losing its slot/primary, the application still needs tokens/versions/idempotency.

### 5.4. When There Are No Candidates

If primary A dies and **all replicas of A also die**, the cluster cannot reconstruct A's data from replicas in shards B/C: those replicas do not store A's slot data. You must restore nodes or recover via backups/topology procedures with admin authority.

If replica A is alive yet stranded in a **minority partition** lacking connectivity/votes, it also cannot safely guarantee automatic promotion at that moment.

## 6. Timeline from Machine Failure to Client Recovery

```mermaid
sequenceDiagram
    participant App as Java Cluster client
    participant PA as Primary A (fails)
    participant PB as Primary B (voter)
    participant PC as Primary C (voter)
    participant RA as Replica A
    App->>PA: SET key in slot A
    Note over PA: A disconnects / crashes
    PA--xApp: Timeout / connection reset
    PB->>PB: Marks PFAIL then FAIL on enough reports
    PC->>PC: Confirms A failure
    RA->>PB: Requests election vote
    RA->>PC: Requests election vote
    PB-->>RA: Votes if eligible
    PC-->>RA: Votes if eligible
    RA->>RA: Promotes to primary
    RA-->>PB: Broadcasts slot ownership and epoch
    RA-->>PC: Broadcasts slot ownership and epoch
    App->>PB: Request for slot A (stale topology)
    PB-->>App: MOVED to new primary (once known)
    App->>RA: Retries per routing/idempotency policy
```

This is a **conceptual timeline**, not a guarantee that exact messages, timings, or internal ordering match across every Redis version. Client errors may include timeouts, `CLUSTERDOWN`, `TRYAGAIN`, `READONLY`, or redirects depending on timing and topology.

### 6.1. Measurement Milestones

```text
t0: Primary A stops serving writes
t1: Peers observe PFAIL
t2: Peers confirm FAIL
t3: Replica A wins enough votes and promotes
t4: Topology for slot A converges
t5: Java client writes successfully again to slot A
```

\[
\mathrm{FailoverTime}=t_3-t_0
\qquad
\mathrm{ClientRecoveryTime}=t_5-t_0
\]

**Client recovery usually matters more than when the election ended.** If clients hold stale slot caches, unreachable endpoints, or unrefreshed connection pools, Redis may already have a new primary while the application keeps returning 5xx errors.

### 6.2. What Can Still Keep Working While A Is Down?

When the cluster retains majority, primaries B/C still hold their own slots. Depending on **full coverage** config, commands for those slots may:

- be blocked by cluster-wide policy even though B/C are healthy; or
- keep serving the remaining covered slots if partial availability is permitted.

This policy is analyzed later. **Never equate one lost shard with every primary stopping**, and never promise healthy slots keep serving regardless of configuration.

## 7. Failure Matrix: Losing One Node vs. Losing an Entire Shard

Assume a Cluster with Primaries A/B/C and replicas Ra/Rb/Rc placed across AZs. Accurate assessment separates **single-process loss**, **slot ownership loss**, **quorum loss**, and **client connectivity loss**.

| Incident | Data/slot status | Can auto-failover? | Client impact |
|---|---|---|---|
| Replica A dies, Primary A healthy | A's slots still have a primary | No promotion needed | Primary reads/writes continue; lost one redundancy layer |
| Primary A dies, Replica A healthy with quorum | Live copy of A's slots exists | **Can** promote Ra | Requests to A's slots fail briefly; recover after election/refresh |
| Primary A and Replica A both die | No live copy for A's slots | No candidate for A | A's slots unavailable until data-backed recovery |
| Primary A dies, Replica A in minority partition | Ra has data but lacks votes | May **not** promote | A's slot slice stays interrupted |
| One AZ lost with staggered placement, 2/3 primaries left | Each lost primary has replica in another AZ | Can recover if election conditions met | Temporary outage on affected shards |
| AZ holding both Primary A + Replica A lost | No live copy left for A | Cannot promote A | A's slots unavailable; may impact whole cluster per policy |
| Majority of primaries lost | Lacks voting majority | Auto-failover blocked | Cluster may reject writes even on surviving nodes |
| Only client loses network to primary, cluster healthy | Cluster does not see primary down | No failover expected | Client timeouts; no automatic promotion |
| One primary overloaded yet still responsive | Failover likelihood unclear | Not guaranteed | High latency/timeouts; locate hot shard |

**Never claim "losing a node produces zero interruption."** Redis Cluster provides **automatic recovery**, yet during failure detection, election, and route updates there is an interruption window. SLAs must measure and budget for this gap.

### 7.1. Replica Loss Is a Redundancy Alert

When Ra dies while A lives, requests to A still have a primary. Still, risk rises **sharply**: if A subsequently dies before another caught-up replica exists, that shard has no live copy left. Operations must prioritize rebuilding the replica and never ignore alerts just because `cluster_state:ok`.

### 7.2. Primary Loss with a Surviving Replica

Before Ra finishes promotion, clients hitting A time out or receive redirects/cluster errors from unconverged peers. After election succeeds, Ra owns A's former slots. The Java cluster client must:

1. Refresh its slot map.
2. Connect to the new primary.
3. Handle in-flight commands per idempotency rules.
4. Ensure old pools/sockets stop writing to A if it rejoins as a replica.

### 7.3. Complete Shard Loss

When both primary and replica of one shard die, other nodes do not magically "copy" those slot keys from elsewhere. If policy permits serving surviving slots, that is **partial availability**, not recovery of the lost slots. Restoring that shard requires backup/source-of-truth data.

## 8. cluster-require-full-coverage: Does One Missing Slot Stop the Whole Cluster?

Redis Cluster has configuration:

```conf
cluster-require-full-coverage yes
```

With this default, the cluster stops serving **normal queries** whenever any hash slots lack coverage/service, preventing applications from mistaking partial data for the entire dataset.

If set to:

```conf
cluster-require-full-coverage no
```

Redis can keep serving hash slots that **still have a valid node** even during **partial coverage**, instead of failing the entire cluster over a subset of unavailable slots.

### 8.1. Two Distinct Policies

| Policy | When A's slots lack a primary yet B/C are healthy with majority |
|---|---|
| `cluster-require-full-coverage yes` | Marks cluster failed and rejects queries even on healthy slots due to incomplete coverage |
| `cluster-require-full-coverage no` | Continues serving requests on healthy B/C slots; requests to A's slots still error |

**Conditions to understand accurately:** switching to `no` does not conjure a primary for A's slots, does not fix **quorum loss or network partitions**, and does not guarantee remaining slots accept traffic if the cluster is marked down for another reason.

### 8.2. When to Prefer Full Coverage?

- Systems needing every slot reachable to finish a workflow: partial success leaves hard-to-explain business states.
- An app scattering keys by user where transactions cross users/slots; one missing slice produces wrong totals or business inconsistency.
- Products preferring to fail closed rather than serve incomplete datasets.

### 8.3. When Is Partial Availability Acceptable?

- Per-user sharded caches; losing cache for 1/3 of users should not block the remaining 2/3.
- Read-heavy services with a backing database fallback for missing slots.
- Systems accepting bounded errors on one segment with clear handling for `CLUSTERDOWN`/unreachable slots.

**This choice is a product decision**, not a "trick to make Redis more HA." Setting `no` without per-shard isolation or fallbacks turns partial failures into silent bugs.

### 8.4. cluster-allow-reads-when-down Is a Separate Setting

Redis also includes options like:

```conf
cluster-allow-reads-when-down no
```

On supporting deployments/versions, allowing reads when the cluster is down lets nodes serve reads when the cluster would normally reject queries, yet **increases stale/inconsistent read risks**. It does not allow safe writes without majority and cannot revive a wiped shard.

Never confuse:

- `cluster-require-full-coverage`: policy when some slots lack coverage.
- `cluster-allow-reads-when-down`: policy on reads when the entire cluster is marked down.
- Quorum: prerequisite for elections and stopping minority partitions from taking writes indefinitely.

### 8.5. Test, Don't Just Read Config Files

One line in a config file proves nothing until tested. In an isolated lab:

1. Verify runtime configs on relevant nodes.
2. Pick key K_A in A's slots and K_B in B's slots.
3. Take down A **and replica A** cleanly (lab only).
4. Try GET/SET on K_B and GET/SET on K_A.
5. Compare full-coverage `yes` vs. `no` while keeping quorum/network intact.
6. Record `CLUSTER INFO`, error codes per slot, and client latency.

Changing production settings or deleting replicas "just to see what happens" is never safe practice.

## 9. Network Partitions: Why Can't the Minority Keep Accepting Writes?

Consider three primaries A/B/C and replicas. A network fault splits the cluster in two:

```text
Partition 1                 Partition 2
  Primary A                   Primary B
  Replica A (?)               Primary C
  a few replicas              other replicas

       X  network severed  X
```

If A lands on the **minority** side and B/C on the **majority** side, the system must avoid letting both sides serve writable primaries for the same slots indefinitely. Redis Cluster uses failure detection, majority elections, and slot configuration epochs to reduce split-brain risk.

### 9.1. The Majority Side Can Recover

If Replica A sits on the B/C side with sufficiently up-to-date data, it can gather votes and become the new primary for A's slots. Clients on the B/C side converge and route A's slot requests to the promoted Replica A.

### 9.2. The Minority Side Must Not Be Treated as a Safe Writable Primary

A may keep running and answer PING briefly while cut off from the majority. Cluster mechanisms stop a node lacking peer reachability/quorum from accepting writes indefinitely. Within the finite detection window, an unreplicated write window can still occur.

Therefore **never treat PING to an isolated primary as proof writes sent to it will survive after the network heals**.

### 9.3. Partition Healing and Old Primary Rejoin

When the network heals, A discovers the cluster elected Replica A as the new primary and reconfigures as a replica of the valid primary. Any isolated writes ACKed on A that never replicated to the promoted side **can be lost** during resync.

Cluster does not merge conflicting records using business semantics. If a system needs exact ledgers/orders across failovers, it needs an authoritative data store, idempotency, and reconciliation.

### 9.4. Never Force Multi-Primary via Admin Commands

Commands like forcing slot ownership, `CLUSTER FAILOVER TAKEOVER`, or altering node configs bypass safeguards when misused. **Never run them during an unanalyzed outage** to "clear CLUSTERDOWN," as you risk two nodes believing they own the same slots.

## 10. Failover Does Not Guarantee Zero Write Loss

Redis Cluster replicates primary → replica mostly **asynchronously**. A primary can apply a write and return `OK` before the replica receives/applies it.

```text
T1 Java -> Primary A: INCR views:{42}             (100 -> 101)
T2 Primary A -> Java: (integer) 101
T3 Primary A suddenly dies before Replica A gets the write
T4 Replica A is promoted: still holds views:{42} = 100
```

Java saw "101," yet the new primary sees "100." Redis Cluster failover restores slot availability; **it does not guarantee synchronous replication by default**.

### 10.1. RPO and RTO Must Be Defined

- **RPO (Recovery Point Objective):** amount/duration of data changes tolerable to lose.
- **RTO (Recovery Time Objective):** acceptable duration to restore service after failure.

A cache rebuildable from a database tolerates a much larger RPO than a payment ledger. Read RTO can also differ from write RTO for slots whose primary died.

### 10.2. WAIT and WAITAOF Raise Confirmation Checks, Not Transactions

Redis offers `WAIT numreplicas timeout`, letting clients wait for a number of replicas to ACK prior writes **on the same Redis connection**. Supporting versions also offer `WAITAOF` to wait for AOF persistence conditions.

```text
On connection to Primary A:
  SET order:{42}:preview ready
  WAIT 1 1000

WAIT reply = 1: one replica ACKed per command semantics.
WAIT reply = 0: insufficient ACKs within timeout/current conditions.
```

**WAIT does not guarantee**:

- Every replica fsynced data to disk.
- The ACKed replica is definitely the one elected later.
- Zero data loss across every failover/network partition.
- Joint commit across Redis and an external database.
- That a timeout/connection reset means the write never executed.

In Redis Cluster, applications must ensure `WAIT` runs on the exact connection/node of the write—never fire it blindly to a different slot/primary. With writes spanning multiple slots, one `WAIT` on one node never confirms all shards.

### 10.3. min-replicas-to-write Is a Write Guard, Not Synchronous Commit

Redis supports:

```conf
min-replicas-to-write 1
min-replicas-max-lag 10
```

This makes a primary reject writes when fewer than the threshold of healthy replicas are attached, reducing the chance of accepting writes without viable copies. Still, the primary **does not wait for replica ACKs on every write** just because this guard is enabled.

In a multi-shard Cluster, the guard applies per primary and impacts each shard's write availability. Missing replicas can stall API writes, so weigh SLOs and test during node maintenance.

### 10.4. Data Can Be Lost or Duplicated

Suppose an app sends:

```text
INCR attempts:{user42}
```

The primary executes it, yet the response drops during failover. Java retries on the new primary:

- If the first write replicated: the counter increments **twice**.
- If the first write did not replicate: the counter increments **once**, though a timeout alone cannot reveal which occurred.
- If the retry also errors: outcome remains unknown.

Workflows needing exactness require **idempotency keys/ledgers/unique constraints**, unique business transaction IDs, and reconciliation against an authoritative store. Cluster itself does not deduplicate HTTP requests.

### 10.5. Replication, Persistence, and Backups Are Three Separate Layers

| Layer | Solves | Does not solve by itself |
|---|---|---|
| Replication | Replicas hold copies for failover/reads | Lost unshipped writes, accidental deletes |
| RDB/AOF persistence | Recovers Redis data from disk per policy | Replica failover/routing |
| Backup/restore | Recovers from accidental deletes/logic bugs/major disasters | Automatic real-time serving |
| Application ledger/outbox | Reconciles transaction state across systems | Switching Redis primaries/slots |

If a client accidentally `DEL`s a key on the primary, that DEL replicates too: **having replicas does not mean having backups**.

## 11. Auto-Failover, CLUSTER FAILOVER, and Dangerous Options

### 11.1. Auto-Failover Is the Preferred Path

When a primary genuinely fails, an eligible replica promotes automatically. When a cluster is stabilizing and self-healing, **never manually force roles** just over a few seconds of `CLUSTERDOWN`: doing so adds epoch conflicts and complexity.

### 11.2. Planned Role Switch: CLUSTER FAILOVER

Redis Cluster provides (sent to the target replica to promote):

```text
CLUSTER FAILOVER
CLUSTER FAILOVER FORCE
CLUSTER FAILOVER TAKEOVER
```

| Variant | General purpose | Risk |
|---|---|---|
| `CLUSTER FAILOVER` | Planned switchover coordinating with current primary when possible | Must monitor replication and client routing |
| `CLUSTER FAILOVER FORCE` | Requests failover when primary is unreachable, still requires election | Can lose unreplicated writes |
| `CLUSTER FAILOVER TAKEOVER` | Forces takeover in extreme cases, bypassing consensus checks | **Very dangerous** if old primary or another partition stays alive |

**Never practice FORCE/TAKEOVER on production or shared labs.** They are emergency recovery tools, not ways to make a cluster "higher availability." Disaster recovery across partitions demands fencing runbooks and data audits first.

### 11.3. Manual Failover Is Not a Workaround for Broken Clients

If Redis already promoted a new primary while Java clings to a stale slot map, the bug is **client topology refresh**, not Redis failing to fail over. Triggering `CLUSTER FAILOVER` again only causes extra disruption.

### 11.4. Comparing with Redis Sentinel

Redis Sentinel manages failover for primary–replica groups by logical master name. Redis Cluster manages **multiple primary–replica groups and slots**. In Cluster, clients must handle `MOVED`/`ASK` and refresh slot maps—never just call `SENTINEL get-master-addr-by-name` once.

## 12. AZ Placement Must Account for Both Network and Capacity

Good AZ design solves **two problems**: isolating replicas from their primary's failure domain and ensuring surviving AZs hold enough capacity after one AZ fails.

### 12.1. Initial Topology

```text
AZ-A                         AZ-B                         AZ-C
Primary A                    Primary B                    Primary C
Replica C                    Replica A                    Replica B

Slots A                      Slots B                      Slots C
Server load ~40%             Server load ~40%             Server load ~40%
```

When AZ-A dies, Replica A in AZ-B becomes the new primary for Slots A. AZ-B already hosts Primary B; total CPU/RAM/network/connections in AZ-B can jump sharply. A candidate replica cannot merely stay alive—it must **withstand full primary write load**.

### 12.2. Overlapping Failure Domains

Three distinct AZs can still share dependencies:

- A single control plane or DNS provider without fallback.
- A shared NAT gateway or transit link.
- Simultaneous expiration of Redis credentials or TLS certificates.
- A service-discovery bug publishing the same wrong address for all nodes.
- Insufficient capacity quotas in surviving zones upon promotion.

Hence AZ spread is **necessary yet not sufficient** for HA. Audit single points of failure in applications, networks, certificates, secrets, and monitoring.

### 12.3. Replica Migration and Redundancy Coverage

Redis Cluster supports **replica migration** in appropriate cases, letting a replica on a shard with spare copies move to follow another primary lacking replicas. Governed by settings like `cluster-allow-replica-migration` and `cluster-migration-barrier`, this can restore redundancy after failures.

**Do not treat migration as an instant savior**:

- Cannot instantly restore data of a shard that already lost every copy.
- Needs time for the reassigned replica to run full/partial sync.
- During migration, topology and failover priorities shift.
- Migration does not fix flawed initial AZ placement when an AZ dies.

### 12.4. Avoid All Replicas Co-Residing on One Host

In Kubernetes, Redis pods do not magically land in separate AZs just because you name them primary and replica. Use **node affinity, pod anti-affinity / topology spread constraints**, verify zone labels, and inspect real placement. Also watch PersistentVolume/StorageClass AZ bindings—an AZ-pinned volume prevents a pod from rescheduling into another zone during a zone outage.

## 13. Redis Cluster Settings Affecting Failover and Availability

Sample config snippet for **one Cluster node** (illustrative only; never apply verbatim to production):

```conf
port 7000
bind 127.0.0.1
protected-mode yes

cluster-enabled yes
cluster-config-file nodes-7000.conf
cluster-node-timeout 15000
cluster-require-full-coverage yes
cluster-allow-reads-when-down no

appendonly yes
```

Each Cluster node requires its own directory and **writable** runtime config file; `cluster-config-file` stores Redis-managed node/topology state, **not operator-edited slot assignments**. With six processes on one host, each process needs its own port, directory, and cluster config file.

### 13.1. Key Configuration Options

| Option | Core meaning | What to avoid |
|---|---|---|
| `cluster-enabled yes` | Enables Cluster mode | Enabling accidentally on a standalone server holding live data |
| `cluster-config-file` | Redis-managed cluster state file | Sharing one file across multiple processes |
| `cluster-node-timeout` | Baseline failure detection and related timers | Treating it as an exact failover completion deadline |
| `cluster-require-full-coverage` | Policy when slots lack coverage | Setting `no` when app cannot handle partial success |
| `cluster-allow-reads-when-down` | Policy for reads when cluster is down (supported versions) | Confusing read allowance with write consensus |
| `cluster-replica-validity-factor` | Limits how stale a failover-candidate replica may be | Setting 0 / huge values without assessing RPO |
| `cluster-replica-no-failover` | Bars a replica from auto-failover in configured cases | Accidentally disqualifying every candidate on a shard |
| `cluster-migration-barrier` | Minimum replica threshold protecting against replica migration | Arbitrary tuning causing loss of redundancy |
| `min-replicas-to-write` | Primary write guard based on healthy replicas | Trading availability for unintended write downtime |
| `cluster-announce-ip/port/bus-port` | Address/ports node advertises to Cluster | Advertising unreachable container/private addresses |

**Setting names and valid ranges vary by Redis version.** Before modifying production, check your exact version, docs, and live values via `CONFIG GET` when authorized.

### 13.2. Replica Validity and the Availability–Freshness Trade-Off

Redis Cluster prevents overly stale replicas from **being prioritized/promoted automatically**. Config such as:

```conf
cluster-replica-validity-factor 10
```

ties allowed replication staleness to `cluster-node-timeout` per Redis's formula. Setting it to 0 in supporting versions **bypasses the age check**, raising failover likelihood at the risk of promoting a very stale replica and losing many writes.

Therefore never claim "raising/bypassing validity factor is always better": rebuildable caches may prioritize availability, whereas critical business data must respect RPO and use an external authoritative transaction log.

### 13.3. When You Do Not Want a Replica to Participate in Failover

A replica dedicated to backups/analytics might be unsuitable for taking full primary write load. Redis allows disabling automatic failover for a replica in such cases. Yet if it is the **only replica of that primary**, disabling failover leaves the shard with zero automatic replacement candidates when the primary dies.

Before enabling it, ask:

1. Which remaining replicas can replace the primary?
2. Are those remaining replicas in different AZs?
3. Would losing the primary render those slots completely unavailable?
4. Is the goal blocking promotion or provisioning enough resources so it can promote safely?

### 13.4. Cluster Bus and Firewalls

Redis Cluster nodes exchange cluster bus messages separately from regular Redis command traffic. In default layouts, the cluster bus uses **data port + 10000** (e.g., data 7000, bus 17000); Redis supports explicit bus port configuration where applicable.

In real networks, allow **data port** connections between clients and nodes, and **cluster bus port** connections between cluster nodes per topology. Opening 7000 while blocking 17000 lets nodes answer PING over Redis protocol while breaking cluster gossip and failover.

### 13.5. Never Hand-Edit nodes.conf to Fix CLUSTERDOWN

Node IDs, config epochs, slots, peers, and roles must change only via **the Redis Cluster protocol and controlled admin commands**. Opening `nodes.conf` and editing slots or node IDs by hand risks conflicting states, unrecoverable topology, or data corruption.

Restarting a node with an outdated volume containing an old `cluster-config-file` can also make it broadcast stale topology; follow proper join/rejoin runbooks and storage identity practices, never copying identity files between nodes.

## 14. CLUSTER INFO: Evaluating Whole-Cluster Health

Command:

```bash
redis-cli -p 7000 CLUSTER INFO
```

Illustrative output on a cluster with 3 primaries + 3 replicas:

```text
cluster_state:ok
cluster_slots_assigned:16384
cluster_slots_ok:16384
cluster_slots_pfail:0
cluster_slots_fail:0
cluster_known_nodes:6
cluster_size:3
cluster_current_epoch:12
cluster_my_epoch:10
cluster_stats_messages_ping_sent:12345
cluster_stats_messages_pong_received:12340
```

Numbers are illustrative and continuously change in live systems.

### 14.1. Fields to Read Accurately

| Field | Question | Caveat |
|---|---|---|
| `cluster_state` | Does this node view Cluster as `ok` or `fail`? | One node `ok` is insufficient health check for every client/shard |
| `cluster_slots_assigned` | How many slots have assigned owners? | Ideally 16,384 for a full cluster |
| `cluster_slots_ok` | How many slots does the node see as healthy? | Any drop signals data availability impact |
| `cluster_slots_pfail` | Slots tied to suspected-failing nodes? | Investigate PFAIL |
| `cluster_slots_fail` | Slots tied to FAIL nodes? | Shard availability may be lost |
| `cluster_known_nodes` | How many nodes does this node know? | Not the count of healthy nodes |
| `cluster_size` | Number of primary groups serving slots per this node | Not total primaries + replicas |
| `cluster_current_epoch` | Global configuration epoch | Useful when investigating elections |
| `cluster_my_epoch` | Epoch of the queried node | Not a client request ID |

During a network partition, each node can hold a **temporarily different view**. Poll `CLUSTER INFO` from multiple seed nodes/quorum perspectives, never just a single address.

### 14.2. cluster_state:ok Does Not Prove Redundancy Remains

When Replica A dies while Primary A stays up, the cluster may still report:

```text
cluster_state:ok
cluster_slots_ok:16384
```

Even so, shard A has zero standby replicas left. Dashboards must track:

- replica counts per primary;
- AZ placement of every replica;
- replica link/offset lag;
- node flags in `CLUSTER NODES`;
- count of shards down to **one live copy**.

Operational targets go beyond "every slot has a primary" to **preserving enough redundancy for the next failure**.

### 14.3. Cluster State Can Flip Rapidly

A `cluster_state:ok` snapshot at T0 can look totally different at T1 when an AZ drops. Observe continuously (monitoring + alerts), paired with GET/SET probes touching representative shards under clear deadlines and policies.

## 15. CLUSTER NODES, CLUSTER SHARDS, and Slot Ownership

### 15.1. CLUSTER NODES

```bash
redis-cli -p 7000 CLUSTER NODES
```

General line structure:

```text
<node-id> <host:port@bus-port> <flags> <master-id> <ping> <pong> <epoch> <link-state> <slots>
```

Abbreviated example (**not full valid node IDs**), solely for structural recognition:

```text
aaaa... 127.0.0.1:7000@17000 myself,master - ... connected 0-5460
bbbb... 127.0.0.1:7001@17001 master - ... connected 5461-10922
cccc... 127.0.0.1:7002@17002 master - ... connected 10923-16383
dddd... 127.0.0.1:7003@17003 slave aaaa... ... connected
eeee... 127.0.0.1:7004@17004 slave bbbb... ... connected
ffff... 127.0.0.1:7005@17005 slave cccc... ... connected
```

Fields report node ID, Redis+cluster bus address, flags, upstream master ID, ping/pong timestamps, config epoch, link state, and primary slots.

### 15.2. Common Flags

| Flag | Interpretation |
|---|---|
| `myself` | Queried node identifying itself |
| `master` | Primary |
| `slave` | Replica (legacy protocol name) |
| `fail?` | PFAIL/possible failure |
| `fail` | Cluster-confirmed failure |
| `handshake` | Node mid-handshake/introduction |
| `noaddr` | No usable address known for node |
| `nofailover` | Replica barred from auto-failover under config |

Never rely on line order to assume "the fourth node is a replica of the first node." Use master IDs, slots, flags, and structured topology commands.

### 15.3. CLUSTER SHARDS and CLUSTER SLOTS

On modern Redis versions, run:

```bash
redis-cli -p 7000 CLUSTER SHARDS
redis-cli -p 7000 CLUSTER SLOTS
```

- `CLUSTER SHARDS` returns shards, slot ranges, and nodes with role/health where supported by version.
- `CLUSTER SLOTS` provides slot-range routing info traditionally consumed by clients.
- `CLUSTER NODES` helps diagnose node IDs, flags, epochs, and cluster links.

`CLUSTER SHARDS` arrived in Redis 7.0; for older servers, use the corresponding legacy API. RESP replies are deeply nested; in Java, **prefer a cluster client library** over ad-hoc parsers.

### 15.4. CLUSTER KEYSLOT for a Key

```bash
redis-cli -p 7000 CLUSTER KEYSLOT 'course:{42}:status'
redis-cli -p 7000 CLUSTER KEYSLOT 'course:{42}:views'
redis-cli -p 7000 CLUSTER KEYSLOT 'course:{43}:status'
```

Both keys sharing hash tag `{42}` hash only the braced content and land in the **same slot**; `{43}` can land in another slot.

Hash tags help when keys need atomic operations within one shard, yet **never tag all keys with `{all}`** as that funnels all writes into one slot/hot shard.

## 16. Java Cluster-Aware Client: Slot Map, MOVED, and ASK

Redis Cluster requires clients to know which slot a key maps to. When slot ownership shifts due to failover/resharding, requests sent to an old node receive redirects:

```text
-MOVED 1234 10.0.1.20:6379
-ASK 1234 10.0.1.21:6379
```

### 16.1. MOVED vs. ASK

| Response | Usually occurs when | Client action |
|---|---|---|
| `MOVED` | Queried node does not own the slot under current topology | Send command to indicated node, refresh slot map |
| `ASK` | Slot is actively **migrating/importing** during resharding | Send `ASKING` to target node for **this specific request** then run command; do not treat as permanent ownership |
| `CLUSTERDOWN` | Cluster refuses command per state/policy | Backoff, health check; do not retry infinitely |
| `TRYAGAIN` | Transient condition such as migrating/unavailable command state | Bounded retry, check business idempotency |
| `READONLY` | Write sent to non-writable node | Refresh routing/roles, verify prior command outcome |
| Network timeout | No reply received | Execution outcome may be **unknown** |

A redirect **does not mean** a write already succeeded; yet never generalize that every exception is safe to retry. Separate explicit Redis error replies from **lost connections after sending commands**.

### 16.2. Never Write Infinite Redirect Loops

```text
for (;;):
    sendCommand()
    if MOVED or ASK:
        retry()
```

This is an anti-pattern: during failover, slot maps can shift multiple times while target nodes warm up; unbounded retries amplify load and trigger cascading failures. Enforce:

- request deadlines and max redirect/retry counts;
- exponential backoff + jitter on transient errors;
- adaptive/periodic topology refresh;
- circuit breakers when cluster health drops;
- concurrency limits toward newly recovered shards;
- idempotency logic for non-idempotent writes.

### 16.3. Lettuce RedisClusterClient

Java example using Lettuce's Cluster API:

```java
import java.time.Duration;
import java.util.List;
import io.lettuce.core.RedisURI;
import io.lettuce.core.cluster.RedisClusterClient;
import io.lettuce.core.cluster.ClusterClientOptions;
import io.lettuce.core.cluster.ClusterTopologyRefreshOptions;
import io.lettuce.core.cluster.api.StatefulRedisClusterConnection;

public final class RedisClusterFailoverDemo {
    public static void main(String[] args) {
        List<RedisURI> seeds = List.of(
                RedisURI.create("redis://127.0.0.1:7000"),
                RedisURI.create("redis://127.0.0.1:7001"),
                RedisURI.create("redis://127.0.0.1:7002"));

        RedisClusterClient client = RedisClusterClient.create(seeds);
        ClusterTopologyRefreshOptions refresh =
                ClusterTopologyRefreshOptions.builder()
                        .enableAllAdaptiveRefreshTriggers()
                        .enablePeriodicRefresh(Duration.ofSeconds(30))
                        .build();
        client.setOptions(ClusterClientOptions.builder()
                .topologyRefreshOptions(refresh)
                .autoReconnect(true)
                .build());

        try (StatefulRedisClusterConnection<String, String> connection =
                     client.connect()) {
            String key = "course:{42}:status";
            connection.sync().set(key, "published");
            String status = connection.sync().get(key);
            System.out.println(status);
        } finally {
            client.shutdown();
        }
    }
}
```

**Requirements:** a Lettuce version supporting these methods and a lab Redis Cluster running on ports 7000–7005. Seed URLs serve only for **bootstrap** and do not guarantee subsequent nodes are reachable if announced IPs/NAT/TLS are misconfigured.

Production recommendations:

1. Provide multiple seed endpoints across failure domains, never just one IP.
2. Enable topology refresh tuned for your Lettuce version/deployment.
3. Never treat a 30-second periodic refresh interval as an RTO promise; adaptive refresh reacts to events.
4. Configure TLS/ACL and timeouts across both seeds and discovered nodes.
5. Never use standalone `RedisClient` to dispatch arbitrary keys.
6. Test `MOVED`/failover/resharding with your exact framework, connection pool, and transaction setup.

### 16.4. JedisCluster and Spring Data Redis

Jedis offers Cluster-aware clients (e.g., `JedisCluster` on supported versions), and Spring Data Redis supports cluster node configs. Spring Boot 3.x example:

```yaml
spring:
  data:
    redis:
      cluster:
        nodes:
          - 127.0.0.1:7000
          - 127.0.0.1:7001
          - 127.0.0.1:7002
```

**Verify your exact Spring Boot/Spring Data Redis version**; older releases may use different property prefixes. Never mix Sentinel and Cluster configs simultaneously without knowing which mode the connection factory picks.

A RedisTemplate starting up cleanly does not prove it handles failover: run integration tests killing a primary, verifying route refresh, post-election reads/writes, and in-flight command retries.

### 16.5. Does ReadFrom.REPLICA_PREFERRED Make Reads Consistent?

Cluster-aware clients can route certain reads to replicas based on read preference. Replicas replicate asynchronously; GETs from replicas can be **stale**, even when a replica just became the new primary and pre-crash writes never replicated.

If business logic demands read-your-writes, prefer primary reads or use version fences/authoritative stores. Selecting "replica preferred" dictates only the **read path**, not data consistency.

## 17. Six-Node Redis Cluster Lab on Localhost

**Goal:** observe three primaries, three replicas, hash slots, and measure what happens when one primary stops. The lab runs six Redis processes on **the same machine**, so it **does not simulate real AZ/host HA**. Everything in this section is valid only in an isolated learning environment holding zero production data.

### 17.1. Preparation Requirements

- `redis-server` and `redis-cli` installed with Redis Cluster support.
- Ports `7000..7005` and corresponding cluster bus ports `17000..17005` are free.
- Six separate data directories, pointing nowhere near production Redis.
- Enough RAM/CPU/loopback capacity for six processes.
- Acceptance that lab data is **ephemeral** and may vanish upon stopping processes.

Create directories on Linux/macOS/WSL:

```bash
mkdir -p /tmp/redis-cluster-lab/node-7000
mkdir -p /tmp/redis-cluster-lab/node-7001
mkdir -p /tmp/redis-cluster-lab/node-7002
mkdir -p /tmp/redis-cluster-lab/node-7003
mkdir -p /tmp/redis-cluster-lab/node-7004
mkdir -p /tmp/redis-cluster-lab/node-7005
```

On Windows or other OSes, substitute six distinct writable directories. Lab config binds localhost only—never use `bind 0.0.0.0` or expose Redis to the Internet.

### 17.2. Start Six Redis Processes

In **six separate terminals**, start one process per terminal with distinct ports/dirs. Example for node 7000:

```bash
redis-server --port 7000 --bind 127.0.0.1 --protected-mode yes --dir /tmp/redis-cluster-lab/node-7000 --cluster-enabled yes --cluster-config-file nodes.conf --cluster-node-timeout 5000 --save "" --appendonly no
```

Node 7001:

```bash
redis-server --port 7001 --bind 127.0.0.1 --protected-mode yes --dir /tmp/redis-cluster-lab/node-7001 --cluster-enabled yes --cluster-config-file nodes.conf --cluster-node-timeout 5000 --save "" --appendonly no
```

Similarly start nodes 7002, 7003, 7004, 7005 by **changing both** `--port` and `--dir`. The filename `nodes.conf` can match because each process has a **distinct data directory**. Never point two processes at the same directory; Redis writes node state to that file automatically.

The `--save "" --appendonly no` flags are strictly for disposable labs. Redis may still create temporary snapshots during replication. Never use this combination for important data, and never copy lab configs straight to production.

Verify all six instances are reachable:

```bash
redis-cli -p 7000 PING
redis-cli -p 7001 PING
redis-cli -p 7002 PING
redis-cli -p 7003 PING
redis-cli -p 7004 PING
redis-cli -p 7005 PING
```

Six PONGs only confirm processes are running; **there is no formed Redis Cluster yet** until topology/slots are created.

### 17.3. Create the Three-Primary, One-Replica-Per-Primary Cluster

In a separate terminal:

```bash
redis-cli --cluster create \
  127.0.0.1:7000 127.0.0.1:7001 127.0.0.1:7002 \
  127.0.0.1:7003 127.0.0.1:7004 127.0.0.1:7005 \
  --cluster-replicas 1
```

The interactive tool prompts to **confirm the node/slot assignment plan**. Confirm only once sure all six endpoints are your newly created empty lab processes and not production servers.

Redis CLI assigns slots and replicas per current algorithms/constraints. Never assume "7003 is definitely 7000's replica" without inspecting the actual output.

### 17.4. Check Slot Coverage and Roles

```bash
redis-cli --cluster check 127.0.0.1:7000
redis-cli -p 7000 CLUSTER INFO
redis-cli -p 7000 CLUSTER NODES
redis-cli -p 7000 CLUSTER SHARDS
```

Expect `cluster_state:ok` and all 16,384 slots assigned. Read `CLUSTER NODES` to verify real primaries/replicas rather than guessing from port numbers.

### 17.5. Test Client Routing

```bash
redis-cli -c -p 7000 SET 'course:{42}:status' published
redis-cli -c -p 7001 GET 'course:{42}:status'
redis-cli -c -p 7002 INCR 'course:{42}:views'
redis-cli -c -p 7000 CLUSTER KEYSLOT 'course:{42}:views'
```

`-c` enables `redis-cli` to follow Cluster redirects automatically. Thus regardless of whether you connect initially to 7000, 7001, or 7002, key commands route to the slot-owning primary.

**Both `course:{42}:status` and `course:{42}:views` share hash tag `{42}`**, so they share a slot. Having a hash tag does not make Redis transactions span primaries; it simply co-locates keys designed to move together.

### 17.6. Record a Baseline Before Inducing Faults

Before stopping any node, capture:

```text
timestamp0
cluster_state
cluster_slots_ok
primary nodes and slot ranges
replica -> primary IDs
replication offsets / lag
client GET/SET p95, p99 per slot group
```

Without a baseline, it is very hard to tell failover outages apart from Java code bugs or misconfigured lab clusters.

## 18. Controlled Fault Lab: Losing a Replica and Losing a Primary

### 18.1. Testing Single-Replica Loss

1. Using `CLUSTER NODES`, find a node flagged `slave` and note its upstream primary ID.
2. **Only in that lab replica's terminal**, press `Ctrl+C` to stop the process.
3. On a surviving node, inspect `CLUSTER NODES` and `CLUSTER INFO`.
4. Run GET/SET on keys belonging to the killed replica's primary.
5. Observe most requests continue working, yet that shard **no longer has a standby replica**.
6. Restart that exact lab replica using its existing data directory/config state and verify it rejoins its primary and syncs.

This demonstrates that **replica loss is primarily a loss of redundancy**, not necessarily a loss of slot ownership.

### 18.2. Testing Loss of a Primary with a Replica

1. Confirm all nodes are healthy and replicas are synced.
2. Read `CLUSTER NODES` to identify the **actual primary** owning a slot group and its replica; never guess from ports.
3. Pick a key `lab:cluster:failover:{n}` whose slot maps to that primary.
4. Start a bounded Java/CLI workload sending GET/SET to that key.
5. **Stop only the lab primary process in its terminal** via Ctrl+C.
6. Watch peers transition `PFAIL`/`FAIL`, trigger replica election, promote the replica, and update slot maps.
7. Record the window during which requests to that slot see timeouts/CLUSTERDOWN/redirects.
8. After failover, continue using `redis-cli -c` or a cluster-aware Java client to verify writes succeed again.

Success means the client **recovers once topology converges**, not "zero failed requests."

### 18.3. What Must Be Recorded After Failover

```text
primaryBefore = old node ID, AZ/host, slots
primaryAfter  = new node ID, AZ/host, slots
failDetectedAt
replicaPromotedAt
firstJavaWriteSuccessAt
redirectsByType = MOVED/ASK
errorsByType    = CLUSTERDOWN/TRYAGAIN/timeout/READONLY
staleOrLostWriteEvidence
retryAttempts
RTOObserved
```

When writes had uncertain replies and learners retried them, separate **duplicate side effects** from writes lost in replication—never just count successful HTTP responses.

### 18.4. Never Run Destructive Actions "Just to Test" in Shared Systems

Commands like `CLUSTER FAILOVER TAKEOVER`, `CLUSTER RESET HARD`, `FLUSHALL`, or firewall cuts/process kills can split data or disrupt an entire cluster. Execute only with **an approved plan, authorization, and rollback in an isolated lab**.

Never simulate an AZ outage by severing production networks or powering down a rack without an approved chaos engineering process.

### 18.5. Cleaning Up the Lab

When finished, stop only the six Redis processes you started. Never delete data directories until confirming they reside strictly inside `/tmp/redis-cluster-lab`. In this learning setup, cluster node configs and disabled persistence are treated as disposable.

## 19. How Should Network Partitions Be Simulated?

Losing a process is completely different from a network partition:

- Process crash: node serves neither clients nor cluster peers.
- Network partition: node may still serve some clients while isolated from peers/majority.
- Asymmetric connectivity: A reaches B while B struggles to reach A, causing divergent observations.
- Datacenter outage: multiple primaries/replicas and clients drop simultaneously.

In an **approved** chaos test in an isolated environment, define failure scenarios and invariants instead of running arbitrary firewall rules:

```text
Scenario: partition AZ-A from AZ-B and AZ-C
Precondition: 3 primaries, replicas staggered across AZs
Expected: majority side can elect a replacement primary
Invariant: app never uses two active primaries simultaneously for the same slot
Check: per-slot request success/errors, epochs, roles, offsets
Stop: error budget exceeded or any sign non-lab data is affected
Recovery: restore network, allow topology convergence, reconcile writes
```

### 19.1. Active Testing by Fault Matrix

| Scenario | What to measure | Stop criteria |
|---|---|---|
| Single replica loss | Replica redundancy and alerting | Backup replica fails to recover within planned time |
| Single primary loss | Election RTO, client redirects | Failed requests exceed error budget |
| Full single-AZ loss | Quorum, replica placement, capacity | Unexpected loss of quorum or multi-shard availability |
| Lost cluster bus while data TCP stays open | Failure gossip and topology | Prolonged divergent cluster state |
| Replica lag before failover | RPO, write loss | Data loss exceeds policy |
| App cannot reach advertised primary | Client recovery | No writable data endpoint available |
| Node loss mid-resharding | ASK/MOVED, slot transitions | Redirect storms or breached request deadlines |

There is no need to force worst-case disasters in basic exercises; the goal is verifying invariants and knowing **exactly which component failed**, not "breaking everything until CLUSTERDOWN."

### 19.2. Test Per Slot, Not Just One Key

If a test only sends `GET healthy:key` on B's slots, it might report 100% success while A's slots are dead. Measuring real Cluster availability requires workloads spanning **representatives of every shard**, covering reads/writes where policy allows.

An aggregate QPS metric where 70% of traffic hits B/C can hide a 100% outage for the 30% of users mapped to A's slots. Dashboards should break down by shard/slot group without exploding metric cardinality.

## 20. Observability and SLOs: Measuring Failover from Redis to Java

### 20.1. What Belongs on a Redis Cluster Dashboard?

| Metric group | Indicators | Diagnostic value |
|---|---|---|
| Cluster coverage | `cluster_state`, `cluster_slots_ok/fail/pfail` | Whether all slots are served |
| Membership | `cluster_known_nodes`, `fail`/`fail?` flags | Lost or newly joined nodes |
| Election | `cluster_current_epoch`, primary IDs | Failovers / slot ownership shifts |
| Replication | offsets, `master_link_status`, lag | Replica readiness/freshness |
| Topology | AZ/host/rack of each primary and replica | Correlated failure risk |
| System | CPU, RSS, network, disk I/O, fork/copy-on-write | Load spikes upon promotion |
| Client | MOVED/ASK/TRYAGAIN/CLUSTERDOWN/timeouts | Real client servability |
| Business | Error rate, p95/p99, unknown writes, reconciliation lag | Application SLO |

### 20.2. Don't Look Only at cluster_state

```text
cluster_state:ok
cluster_slots_ok:16384
```

does not rule out:

- Shard A's replica is dead, leaving **zero standby redundancy**.
- Applications in AZ-D cannot reach the announced primary endpoint.
- One hot shard sits at 95% CPU causing request timeouts.
- Keys/streams lost data during the previous failover.
- Java clients keep hitting an old node due to missing slot map refreshes.

Health must be evaluated **end-to-end**, from user requests through Java down to the right Redis data node.

### 20.3. Suggested Application Metrics

```text
redis_cluster_primary_change_total{shard="A"}
redis_cluster_slot_unavailable_seconds{shard="A"}
redis_cluster_redirect_total{type="MOVED"}
redis_cluster_redirect_total{type="ASK"}
redis_cluster_error_total{type="CLUSTERDOWN"}
redis_cluster_error_total{type="READONLY"}
redis_cluster_error_total{type="TRYAGAIN"}
redis_cluster_unknown_write_outcome_total
redis_cluster_client_reconnect_total
redis_cluster_topology_refresh_total{reason="adaptive"}
redis_cluster_failover_to_first_success_seconds
```

*Names above are suggested series; Redis does not emit all of them natively.* Avoid labels with high-cardinality keys, userIds, or requestIds to protect monitoring memory and prevent data leaks. Stick to bounded shard/node/zone labels and classify errors by operation type.

### 20.4. Example Budget

Suppose an API has a p99 SLO of 100 ms and 99.95% monthly availability. When a primary dies, requests targeting its slots can fail for several seconds. Even with Redis auto-failover, repeated crashes can blow the error budget.

Measure:

```text
RTO (first successful write) =
  failure detection
  + election/promotion
  + topology propagation
  + Java routing refresh
  + connect/auth/retry
```

Summing phases is a **conceptual** breakdown, not strictly sequential steps—several phases overlap. In reports, prioritize timestamps actually measured across application and Redis metrics.

### 20.5. Alerts to Prioritize

1. Any shard loses **all replicas** even while its primary lives.
2. `cluster_slots_fail` or `cluster_slots_pfail` rises.
3. A primary stays marked FAIL with no replacement past budget.
4. Abnormal spikes in failover/primary changes.
5. Rising replica lag or stalled offsets.
6. Rising Java CLUSTERDOWN/READONLY/redirect loops.
7. Sustained p99 degradation on any slot group.
8. Insufficient Redis memory/CPU/network in surviving AZs post-promotion.

Never trade alert fatigue for silencing replica-loss alerts: that means **blindly losing protection against the next failure**.

## 21. Runbook for Handling CLUSTERDOWN or Primary Loss in Production

### 21.1. Tier 1: Read-Only Diagnosis

Prioritize status-reading commands:

```bash
redis-cli -h <healthy-seed-host> -p <port> CLUSTER INFO
redis-cli -h <healthy-seed-host> -p <port> CLUSTER NODES
redis-cli -h <healthy-seed-host> -p <port> CLUSTER SHARDS
redis-cli -h <healthy-seed-host> -p <port> INFO replication
```

Replace placeholders with verified endpoints; never run literal `<...>` in shells. In TLS/ACL environments, use organization-approved secret authentication—never leave passwords in shell history.

Identify:

1. Which node failed? Primary or replica? ID and AZ?
2. Which slots are PFAIL/FAIL/uncovered?
3. Does an eligible replica of the lost primary survive, and in which AZ?
4. Does the majority side still have quorum to elect?
5. Is `cluster-require-full-coverage` `yes` or `no`?
6. Are client errors cluster-wide or isolated to one slot group?
7. Are Redis-announced endpoints reachable from applications?

### 21.2. Tier 2: Verify Clients and Blast Radius

- Check Java seed endpoints, `MOVED`/`ASK` replies, and topology refresh.
- Break down requests by slot/shard, not just aggregate HTTP status.
- Halt or throttle automatic retries for non-idempotent commands.
- If a cache has a DB fallback, engage bounded degraded mode.
- If write correctness cannot be guaranteed, fail cleanly rather than writing blindly to replicas.

### 21.3. Tier 3: Verify Election and New Capacity

If the cluster promoted a new primary:

- Compare before/after `CLUSTER NODES` to verify the new node truly owns the slots.
- Check `INFO replication` and node role.
- Measure CPU/memory/network in the surviving AZ.
- Track Java first-success time; never declare recovery from `CLUSTER INFO ok` alone.

If **no new primary** appeared, investigate quorum, replica validity, replica link/offset, node timeout, and placement before taking admin action.

### 21.4. Tier 4: Recover Data/Topology

If all live copies of a shard were lost, restore/rehydrate from backups or the authoritative store. **Never** use `CLUSTER FAILOVER TAKEOVER` carelessly to promote an empty replica as a "rescue primary" and pretend keys survived.

When the old node returns, ensure it rejoins topology properly through cluster mechanics rather than serving independent writes. Writes possibly lost or duplicated during failover must be **reconciled via business event IDs or ledgers**.

### 21.5. Things Never to Do

| Wrong action | Why dangerous |
|---|---|
| Restarting all nodes immediately | Destroys more data/replication state and erases root-cause clues |
| Running `CLUSTER RESET HARD` | Wipes node identity/slot config, corrupts topology |
| Running `FLUSHALL` to "clear stuck slots" | Deletes valid data |
| Hand-editing `nodes.conf` | Introduces node ID/epoch/slot conflicts |
| Forcing TAKEOVER while old primary lives | Causes split-brain/slot ownership conflicts |
| Letting writes retry indefinitely | Duplicate side effects and retry storms |
| Unbounded connection/output buffers | Triggers OOM or overloads new primary |
| Flipping `cluster-require-full-coverage no` mid-incident blindly | Masks missing slots and creates unintended partial success |

**A good runbook reads, assesses, and bounds impact before mutating topology.** Forced failovers or restores require explicit stop conditions, rollback plans, and authorized operators.

## 22. Security and Operations: Cluster Bus, ACLs, TLS, and Topology Permissions

Redis Cluster automatically broadcasts topology to nodes and clients, so security is more than putting a password on one seed node.

### 22.1. Two Connection Paths Requiring Protection

```text
Data path:
  Java client -> Redis primary/replica data port
  GET, SET, CLUSTER SLOTS/SHARDS, redirects

Cluster node path:
  Redis node <-> Redis node cluster bus
  Gossip, failure detection, configuration/election
```

On TLS-enabled Redis, deployments may need TLS on **both client-facing traffic and cluster bus traffic** (via options like `tls-cluster`). Exposing the bus port to the Internet or leaving transport unencrypted against policy is a major risk.

### 22.2. Announced Addresses After Failover

```text
Cluster returns: MOVED 1234 10.12.0.5:6379
Java actually runs outside the private VPC
```

Java cannot connect if `10.12.0.5` is unreachable, even if Redis nodes talk cleanly among themselves. Fix network architecture, hostnames, routing, `cluster-announce-ip/port/bus-port`, and TLS certificates. Never "quick-fix" by disabling TLS hostname verification or exposing every node publicly.

### 22.3. Least Privilege

- Application Redis users should only run required business commands; never grant `CLUSTER FAILOVER`, `CLUSTER RESET`, or `CONFIG SET`.
- Separate operator admin credentials from app credentials; restrict access and audit-log topology changes.
- Manage and rotate replication/cluster credentials and certificates on schedule.
- Never leak secrets or sensitive internal network topology in routine client logs.
- Avoid wildcard ACL key rules enabling cross-tenant reads when keys encode tenant scope.
- Never return `CLUSTER NODES` lists directly to public HTTP clients.

### 22.4. Business Boundaries Do Not Equal Hash Slot Boundaries

A tag `{customer42}` groups related keys into one slot for scripts/transactions, yet **is not a security boundary**. Applications must still verify caller permissions for customer42; Redis Cluster has no concept of API tenant/user ownership.

### 22.5. Danger of Automated Topology Mutations

Never let application request handlers modify `cluster-node-timeout`, trigger `CLUSTER FAILOVER TAKEOVER`, or alter slot ownership upon seeing a few timeouts. Control-plane mutations belong to operators and vetted runbooks, not request handlers.

## 23. Case Study: Learning Platform Across Three AZs

### 23.1. Problem Statement

System specs:

- 30 million Redis keys covering lesson caches, session states, leaderboards, and sharded data.
- 3 primary shards, one replica per shard, spread across AZ-A/AZ-B/AZ-C.
- 15,000 GET/s and 2,000 SET/HSET/ZADD/s at peak.
- Relational database serves as the authoritative store for lessons, accounts, and critical transactions.
- Redis Cluster acts as high-speed cache/state plus selected Streams with separate durability policies.

Goal: survive single host/AZ loss with bounded outage; **never equate** "auto-electing a primary" with "zero prior writes can be lost."

### 23.2. Initial Placement

```text
AZ-A                    AZ-B                    AZ-C
P1 (slots group 1)      P2 (slots group 2)      P3 (slots group 3)
R3 (replica of P3)      R1 (replica of P1)      R2 (replica of P2)

Java API instances across 3 AZs:
  Cluster-aware client, cross-AZ seed endpoints
  Read/write routing by data criticality
  DB fallback for reconstructable caches
```

Suppose AZ-A fails:

1. Primary P1 is lost.
2. P3's replica R3 is also lost, so P3 **drops in redundancy** while still serving.
3. Primaries P2 and P3 stay alive (2/3 majority).
4. Replica R1 in AZ-B can be promoted to serve P1's slots.
5. Redis Cluster propagates new slot ownership; Java clients refresh topology.
6. AZ-B now runs P2 and newly promoted R1; it needs enough CPU/network headroom for the extra load.
7. Restore replicas for P3 and the newly promoted shard per placement policy before the next failure.

### 23.3. What Must Be Verified After Losing AZ-A

| Item | Acceptance criteria |
|---|---|
| Cluster election | New primary holds P1 slots with no prolonged split-brain |
| Slot health | Unavailable slots return within policy threshold |
| Client routing | Java no longer routes to dead primary P1 |
| Business outage | Measure request errors/latency on P1 slots, not just global QPS |
| Replication safety | Account for potentially lost/duplicated writes |
| Capacity | AZ-B/C retain headroom |
| Security | TLS/ACL valid for new primary |
| Backups | Non-reconstructable data backed up/ledgered independently of replicas |
| Redundancy | Lost replicas replaced before next failure |

### 23.4. When to Use Partial Availability?

Suppose per-user lesson cache can reload from DB if a shard cannot recover immediately. You might set `cluster-require-full-coverage no` so healthy slots keep serving **while majority and cluster conditions hold**, while APIs for users in lost slots fall back to DB.

Conversely, if a workflow checks a permission Set in shard A and updates quota in shard B, "B is alive" does not guarantee **the whole business flow** can proceed safely. The application needs its own transaction/compensation/fail-closed rules.

### 23.5. Lessons on SLOs

Never set "cluster fails over automatically" as your sole SLO. SLOs should include:

- p99 latency and success rate per API/shard.
- Rate of unknown-outcome writes.
- Time-to-first-success after primary loss.
- Replica redundancy per AZ.
- RPO/reconciliation rates for critical data.
- Time to restore fault tolerance for a subsequent failure after failover.

## 24. Guided Hands-On Exercises

All exercises use commands strictly in an **isolated Redis Cluster lab**; never run destructive commands in production.

### Exercise 1 — Identifying Slot Ownership

```bash
redis-cli -p 7000 CLUSTER INFO
redis-cli -p 7000 CLUSTER NODES
redis-cli -p 7000 CLUSTER SHARDS
```

**Task:** name the three primaries, each primary's slots, corresponding replicas, and explain why `cluster_known_nodes:6` does not mean `cluster_size:6`.

**Answer:** `cluster_known_nodes` counts nodes known to the queried node; `cluster_size` reflects primary groups holding slots in the cluster view. With three primaries + three replicas, cluster_size is normally 3, not 6.

### Exercise 2 — Choosing Same-Slot Hash Tags

```bash
redis-cli -p 7000 CLUSTER KEYSLOT 'quiz:{42}:score'
redis-cli -p 7000 CLUSTER KEYSLOT 'quiz:{42}:attempts'
redis-cli -p 7000 CLUSTER KEYSLOT 'quiz:{43}:score'
```

**Task:** explain why the two `{42}` keys share a slot. Can we conclude tag 43 lands in a different slot?

**Answer:** CRC16 of the braced substring matches, placing both tag-42 keys in one slot. Two different tags **usually** differ in slot yet can hash-collide; verify with `CLUSTER KEYSLOT` rather than assuming they always differ.

### Exercise 3 — Single Replica Loss

Primary A has Replica A. Stop Replica A in the lab while A remains healthy.

**Task:** are A's slots still served? What is the most important change?

**Answer:** normally still served via Primary A; shard A's redundancy dropped. Trigger a redundancy alert and restore the replica.

### Exercise 4 — Primary Dies with Eligible Replica

Cluster has 3 primaries; primary A dies, B/C remain alive, Replica A shares the partition with B/C and is sufficiently caught up.

**Task:** how many primary votes are needed for majority, who is the candidate, and can clients briefly error?

**Answer:** majority of 3 primaries is 2. Replica A can be elected. During detection/election/topology-refresh, requests to A's slots can fail briefly.

### Exercise 5 — Losing Both Primary and Replica in One AZ

```text
AZ-A: Primary A + Replica A
AZ-B: Primary B + Replica B
AZ-C: Primary C + Replica C
```

**Task:** if AZ-A dies, can Cluster reconstruct A's slot dataset from Replicas B/C?

**Answer:** no. Replicas B/C do not hold A's data. Losing both copies of A leaves no live candidate; the dataset must be restored properly.

### Exercise 6 — Propose Placement Tolerating Single-AZ Loss

**Task:** arrange P1/P2/P3 and R1/R2/R3 across 3 AZs so no replica shares an AZ with its shard's primary and losing any single AZ leaves two original primaries alive.

**Answer:** AZ-A: P1+R3, AZ-B: P2+R1, AZ-C: P3+R2 is one valid layout. Capacity and networking/quorum must also be verified.

### Exercise 7 — PFAIL or FAIL?

One node marks peer A as `fail?`; another node still sees A as normal.

**Task:** is this enough to auto-promote a replica and declare the cluster down?

**Answer:** `PFAIL` is a local suspicion, not equivalent to majority-confirmed `FAIL`. Requires failure reports/consensus per cluster protocol.

### Exercise 8 — Calculating Majority for 5 Primaries

Cluster has five primaries, excluding replicas.

**Task:** what is the minimum number of primary votes for majority?

**Answer:** 3 out of 5. Do not take a majority of total node processes when counting primary election votes.

### Exercise 9 — cluster-require-full-coverage Trade-Off

Cluster retains majority, yet 1,000 slots lack a serving primary.

**Task:** contrast `yes` vs. `no`; does `no` restore those 1,000 slots?

**Answer:** `yes` causes the whole cluster to reject queries on incomplete coverage; `no` allows healthy slots to keep serving under cluster rules. It neither recovers missing slots nor bypasses majority requirements.

### Exercise 10 — Minority Partition Still Answers PING

Primary A is cut off from B/C, yet Java in the same AZ still PINGs A successfully.

**Task:** can A be treated as a safe writable primary?

**Answer:** no. PING only confirms the process is alive; it may lack quorum/slot authority. Route writes via cluster-aware topology and guard against duplicate/lost writes.

### Exercise 11 — WAIT and Data Loss

Client SETs on A, `WAIT 1 1000` returns 1, A dies, and cluster promotes another replica.

**Task:** does that guarantee zero write loss?

**Answer:** no. WAIT does not force fsync, does not guarantee the promoted replica was the one that ACKed, and does not replace durable transactions.

### Exercise 12 — MOVED and ASK

```text
-MOVED 1234 10.0.1.20:6379
-ASK   1234 10.0.1.21:6379
```

**Task:** which implies ownership changed in routing, and which is a temporary redirect during resharding?

**Answer:** MOVED indicates the authoritative owner per topology; ASK is a per-request temporary redirect during slot migration, requiring ASKING on that specific request without overwriting the slot map like a permanent MOVED.

### Exercise 13 — Why Refresh Topology Yet Still Time Out?

Redis promoted Replica A, yet Java connects to seed B and fails connecting to the newly announced node A.

**Task:** identify two possible causes.

**Answer:** announced IP/port valid only inside Redis VPC, missing firewall/TLS hostname match, mistaken container loopback, or client pool holding stale connections. Not every post-failover error is a Redis election bug.

### Exercise 14 — Java Retries INCR After Lost Reply

Primary A ran `INCR rate:{42}` and lost the reply; Java reconnects to the new primary.

**Task:** should it retry unconditionally?

**Answer:** no. Can double-increment if the write replicated; if not replicated, retrying gives a different result. Use idempotency/business policies.

### Exercise 15 — Measuring Application RTO

Illustrative timeline:

```text
t0 = 00.000 s: node A fails
t1 = 05.000 s: PFAIL observed
t2 = 08.000 s: FAIL confirmed
t3 = 10.000 s: Ra promoted
t4 = 11.500 s: new topology gossiped
t5 = 14.000 s: Java writes successfully
```

**Task:** compute failover-to-promotion time and client recovery time.

**Answer:** promotion took ~10 seconds, client recovery 14 seconds. Never substitute 14 with `cluster-node-timeout=5000`.

### Exercise 16 — Capacity After AZ Loss

Before failure, AZ-B uses 65% CPU and 65% network. Losing AZ-A forces AZ-B to run a newly promoted primary adding 25% capacity load.

**Task:** is merely seeing "machines are alive" enough to confirm sufficient headroom?

**Answer:** no. Baseline load climbs near 90%, and bursts/forks/TLS/network can breach limits; plan resource headroom, load tests, and autoscaling/rebalancing.

### Exercise 17 — Stale Reads vs. Write Safety

Cluster lacks write quorum, yet is configured to allow reads while down.

**Task:** can that data justify debiting funds or granting new permissions?

**Answer:** not by default; reads can be stale, while authorization/transactions require an appropriately consistent source and fail-closed policies.

### Exercise 18 — Old Node Rejoining After Failover

Old Primary A held unreplicated `order:42=confirmed`. New promoted Replica A holds `order:42=pending`. Old A boots back up.

**Task:** does Redis Cluster automatically merge both values? What must be done?

**Answer:** does not merge by business semantics. Old primary reconfigures as a replica and drops changes absent on the new primary. Reconcile from ledger/database/outbox, evaluate RPO, and apply idempotency.

### Exercise 19 — Lost Cluster Bus

Clients still connect on data port 7000, yet nodes cannot communicate on the bus port.

**Task:** why doesn't PING PONG prove the cluster is healthy?

**Answer:** gossip/failure reports/elections/slot state require the cluster bus. Live data TCP is insufficient; inspect `CLUSTER INFO`, `CLUSTER NODES`, and inter-node bus connectivity.

### Exercise 20 — Capstone: Choosing Policies for Cache and Orders

An app has two flows:

1. Lesson list cache, rebuildable from DB.
2. Paid orders, needing lossless transactions and auditing.

**Task:** decide partial availability policies, read paths, retries, idempotency, and source of truth when a primary dies.

**Answer:** cache can use `cluster-require-full-coverage no` with DB fallback/rebuild when workload and majority remain suitable; orders/money must live in DB transactions/ledgers/outboxes rather than relying solely on async Redis replication; retry by request ID and reconcile.

## 25. Self-Check Questions

1. Into how many hash slots does Redis Cluster divide the keyspace?
2. What does a primary hold, and what does its replica copy?
3. Why doesn't adding replicas split a hot write key across primaries?
4. What is the fundamental difference between Redis Sentinel and Redis Cluster?
5. What is a failure domain? Why are two Redis pods on the same host unsafe for HA?
6. If Primary A and Replica A sit in AZ-A, how does losing AZ-A impact A's slots?
7. Propose a staggered layout for 3 primaries + 3 replicas across 3 AZs.
8. Why does an AZ retaining primary majority still need an eligible replica for a lost shard?
9. How does PFAIL differ from FAIL?
10. Is `cluster-node-timeout` a hard failover completion deadline or a baseline threshold?
11. If a node in a minority partition still answers PING, are writes to it durable?
12. With 3 primaries, how many primary votes form a majority?
13. With 5 primaries, how many votes form a majority?
14. When a shard loses its primary and **all replicas**, does Redis Cluster reconstruct data from other shards?
15. Does a higher replication offset guarantee winning primary election?
16. What role does configuration epoch play in slot ownership after failover?
17. What condition does `cluster-replica-validity-factor` govern?
18. Setting validity factor to 0 raises availability while introducing what data risk?
19. How can `cluster-replica-no-failover` deprive a shard of self-healing?
20. What does `cluster-require-full-coverage yes` prioritize?
21. Does `cluster-require-full-coverage no` recover slots lacking a primary?
22. Can a cluster that lost majority continue accepting writes across remaining healthy slots?
23. How does `cluster-allow-reads-when-down` differ from `cluster-require-full-coverage`?
24. When can a cache API tolerate partial availability?
25. When should a service fail closed instead of returning stale data while cluster is down?
26. Why can Replica A still miss writes ACKed by Primary A?
27. Does Redis `WAIT` guarantee an elected replica fsynced the write?
28. Can `WAITAOF` replace an application transaction ledger?
29. Does `min-replicas-to-write` make Redis synchronously replicate every write?
30. When Java times out after `INCR`, how can unconditional retries go wrong?
31. How do `CLUSTER FAILOVER`, `FORCE`, and `TAKEOVER` differ in risk?
32. Why should `nodes.conf` never be hand-edited?
33. How does the cluster bus port differ from the data port in network topology?
34. If only data ports are open and the cluster bus is firewalled, what fails?
35. Which fields in `CLUSTER INFO` report slot coverage?
36. Does `cluster_state:ok` prove every primary still has at least one healthy replica?
37. What does `CLUSTER NODES` reveal that `CLUSTER INFO` leaves unclear?
38. How does `CLUSTER SHARDS` differ from `CLUSTER SLOTS` in output structure?
39. How do two keys sharing hash tag `{42}` land in the same slot?
40. Why are hash tags not an authorization boundary?
41. What does `MOVED` tell a client?
42. On receiving `ASK` during resharding, what must the client send to the destination for that request?
43. Why must clients never retry `CLUSTERDOWN` or `TRYAGAIN` infinitely?
44. What must Lettuce `RedisClusterClient` do when a node is promoted?
45. Does connecting to a seed node prove the client can reach every announced node?
46. Why might users outside a VPC fail to connect to the IP in a MOVED reply?
47. Upon primary loss, up to what milestone must client RTO be measured?
48. If AZ-B sits at 90% network load, what can happen when promoting an extra primary there?
49. When an old primary rejoins, does Redis merge conflicting writes by business semantics?
50. Why does "Cluster auto-failover" not give financial apps RPO=0?

## 26. Checklist for Design, Deployment, and Post-Incident Verification

### 26.1. Pre-Production Checklist

| Item | What to verify |
|---|---|
| **Slots** | All 16,384 slots fully assigned per desired topology |
| **Primaries** | Sufficient primary shards; no abnormal hot slots |
| **Replicas** | Each shard has enough replicas per SLO |
| **Failure domains** | No replica shares host/rack/AZ with its primary |
| **AZ majority** | Losing one AZ leaves majority primaries intact per design |
| **N-1 capacity** | Surviving zones have enough RAM/CPU/network post-promotion |
| **Cluster bus** | Data and bus ports reachable in required directions, secured |
| **Node identity** | Separate data directory, `nodes.conf`, and Redis node ID per node |
| **Config** | Clear `cluster-node-timeout`, coverage policy, replica validity, migration |
| **Write guard** | `min-replicas-to-write` if suited to durability/availability trade-off |
| **Persistence** | RDB/AOF/backup/restore policies and tested drills |
| **Clients** | Cluster-aware Lettuce/Jedis/Spring Data Redis, multiple seed endpoints |
| **Routing** | MOVED/ASK, adaptive refresh, topology reconnect, redirect caps |
| **Networking** | Announced Redis endpoints reachable from all Java deployments |
| **TLS/ACL** | User permissions, CA/hostname verification, secret rotation |
| **Read policy** | Explicit endpoints allowed to read potentially stale replicas |
| **Retries** | Clear separation between GET and idempotent/non-idempotent writes |
| **Business** | Ledger/outbox/idempotency where lost/duplicate events matter |
| **Metrics** | Slot health, PFAIL/FAIL, replica loss, p95/p99, redirects, failover RTO |
| **Chaos tests** | Replica loss, primary loss, AZ loss, network partitions in lab/staging |
| **Runbook** | Ownership matrix, investigation steps, fencing, and reconciliation |

### 26.2. Immediate Post-Failover Checklist

```text
[ ] Recorded old and new primary node IDs
[ ] CLUSTER NODES/SHARDS confirms slots shifted to right owner
[ ] cluster_slots_ok returned to expected target
[ ] No two write endpoints used simultaneously by app for same slot
[ ] Java cluster client refreshed slot map and first write succeeded
[ ] Timed-out/unknown-outcome requests reconciled
[ ] Per-shard p95/p99 back within budget
[ ] New primary CPU/RAM/network not overloaded
[ ] Replica redundancy and placement restored
[ ] Observed RPO/RTO logged in incident report
[ ] Backups/persistence remain healthy
[ ] Stale old primary no longer routed writes
```

### 26.3. Quick Decision Table

| What happened? | Check first | Next action |
|---|---|---|
| Lost one replica, slots OK | Replica count/AZ placement | Rebuild replica and measure lag |
| Lost primary, healthy replica exists | Quorum, election, CLUSTER NODES | Allow cluster auto-promotion, refresh clients |
| Lost primary and all shard replicas | Slot coverage, backup/source of truth | Restore data; never fake a primary |
| Continuous MOVED | Slot map, routing, advertised IP | Enable/check topology refresh |
| ASK during reshard | Migrating/importing states | Client sends ASKING per command, bounded retry |
| CLUSTERDOWN on all slots | Majority, cluster_state, full-coverage | Diagnose cluster-wide before changing config |
| Only some slots error | Primary/replica group, full-coverage policy | Isolate blast radius, per-shard fallback |
| Node answers PING yet writes fail | Role, quorum, cluster bus | Never judge health from PONG |
| Client SET times out after failover | Outcome unknown | Never replay blindly; verify/idempotency |
| AZ loss overloads another AZ | N-1 capacity | Shed/throttle load and scale out once data is safe |
| Missing business data post-promotion | Replication RPO, event IDs | Reconcile from authoritative transaction store |

**Conclusion:** Redis Cluster can **automatically detect failures and replace a shard's primary** when election, replica, and majority conditions hold. Yet one node's survival does not dictate total availability. What matters is **slot ownership, remaining copy count, failure-domain placement, full-coverage policy, network partitions, surviving zone capacity, and Java client behavior after topology shifts**. For data needing strict accuracy, asynchronous replication and failover never replace persistence, backups, idempotency, and transaction ledgers. Design so losing a node or AZ is a measured, rehearsed event—not something you merely hope works.

### Official Redis References

- [Redis Cluster specification](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/) — slots, elections, failure detection, epochs, and consistency.
- [Redis Cluster tutorial / scaling](https://redis.io/docs/latest/operate/oss_and_stack/management/scaling/) — creating Clusters, replication, failover, and resharding.
- [CLUSTER INFO](https://redis.io/docs/latest/commands/cluster-info/) — cluster state and slot coverage.
- [CLUSTER NODES](https://redis.io/docs/latest/commands/cluster-nodes/) — nodes, flags, roles, slots, and configuration epochs.
- [CLUSTER SHARDS](https://redis.io/docs/latest/commands/cluster-shards/) and [CLUSTER SLOTS](https://redis.io/docs/latest/commands/cluster-slots/) — routing topology.
- [CLUSTER KEYSLOT](https://redis.io/docs/latest/commands/cluster-keyslot/) — determining a key's hash slot.
- [CLUSTER FAILOVER](https://redis.io/docs/latest/commands/cluster-failover/) — planned failover and special options.
- [Redis replication](https://redis.io/docs/latest/operate/oss_and_stack/management/replication/) — async replication and PSYNC.
- [WAIT](https://redis.io/docs/latest/commands/wait/) / [WAITAOF](https://redis.io/docs/latest/commands/waitaof/) — waiting on replication/persistence with noted limits.
- [Redis persistence](https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/) — RDB/AOF and recovery.
- [Lettuce Redis client](https://redis.io/docs/latest/develop/clients/lettuce/) — Java client and Cluster topology.
- [Jedis Redis client](https://redis.io/docs/latest/develop/clients/jedis/) — Java client and Cluster support.
