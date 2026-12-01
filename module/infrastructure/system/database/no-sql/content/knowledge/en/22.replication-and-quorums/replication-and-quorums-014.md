# Verifying Data-Loss Exposure When a Failure Domain Fails

A NoSQL cluster has three replicas, a dashboard reports "healthy", and the application just received a write success response. Immediately afterward, a machine, an Availability Zone (AZ), or an entire region goes offline. **Which data actually survives?** Are the three replicas placed across three independent failure domains or sitting on the same physical host? Does "write acknowledged" mean processed in RAM, written to a durable journal, or replicated across a quorum? If writes fail over to another region, could an older replica be selected as the new source of truth?

This is the challenge of **verifying data-loss exposure** in the **Replication and Quorums** chapter of NoSQL Databases. The goal is not merely learning how to configure a replication factor, but establishing a **data protection contract** and verifying it through measurements, version markers, controlled fault injection, and real recovery tests.

This lesson covers:

- Distinguishing processes, nodes, racks, AZs, regions, providers/accounts, and shared failure domains.
- Understanding that acknowledged, committed, replicated, journaled, durable, visible, and backed up are distinct milestones.
- Identifying data-loss risks under synchronous/asynchronous replication and different quorum levels.
- Measuring data-loss windows by **write markers** and time, rather than looking solely at replica counts.
- Testing leader failures, AZ losses, region outages, network partitions, failovers, and restores.
- Designing controlled experiments and separating data that was **ACKed yet lost**, **received without ACK**, **diverged on replicas**, and **external side effects**.
- Selecting RPO-reduction controls tailored to each business domain.

**Note:** The MongoDB, Cassandra/ScyllaDB, Redis, and DynamoDB examples below illustrate questions framed around each engine's traits; exact guarantees depend on product, version, deployment, storage engine, driver, consistency level, write concern, and replication mode. All test numbers are illustrative assumptions. Never test hypotheses by killing nodes, blocking networks, or deleting data in production.

## 1. "Data Loss" Must Be Defined Precisely

Do not start with "If an AZ dies, do we lose data?" without specifying **which data** and **which milestone serves as the boundary**.

There are at least six distinct sets of data:

| Set | Example | Could losing it violate a contract? |
|---|---|---|
| Request newly arrived at the app | HTTP POST reached the load balancer | Cannot tell yet: no transaction may have started |
| Write accepted for processing | Server received the command but not yet committed | Depends on contract; needs retry/outcome lookup |
| Write ACKed by the database | Driver received success under a specific write concern | Losing it may breach promised RPO/durability |
| Write applied on another replica | A follower holds the newer version | Not guaranteed durably flushed or eligible to lead |
| Write visible on reads | GET returns the new version | Visibility alone never proves long-term persistence |
| Write captured in backup/PITR | Restore point includes the data | Restore capability still depends on retention, logs, and consistency |

Unacknowledged data that later surfaces after recovery **is not a bug**: the server may have committed and lost the response. Conversely, a request that received a success ACK yet vanishes after recovery requires serious investigation.

### 1.1. Units for Measuring Data Loss

- **Record/operation count:** how many business intents were ACKed yet disappeared?
- **Byte count:** total lost payload or logical deltas; do not confuse with physical log bytes.
- **Time window:** interval between crash/failover and the latest recoverable commit.
- **Log markers:** LSN, operation time, sequence number, stream offset, or engine-supported version.
- **Business value:** for example, 20 page-view events differ sharply from 1 lost payment confirmation.
- **Scope:** a key, partition, shard, tenant, collection, cluster, or region.

In this lesson, **loss exposure** is the set of intents or mutations that met the chosen commitment milestone yet are absent from the recovered authoritative source under the contract. Pick the commitment boundary before testing; never redefine ACK after seeing test results.

## 2. RPO, RTO, and Read Freshness Are Three Separate Questions

**Recovery Point Objective (RPO)** specifies maximum acceptable data loss during an incident, commonly expressed in time. **Recovery Time Objective (RTO)** is maximum acceptable time to restore service functionality. **Read freshness** describes how stale a copy returned to a read may be.

| Property | Question | Hypothetical Target Example |
|---|---|---|
| RPO | If a region fails, at most how much recent data may be lost? | No more than 30 seconds of committed data |
| RTO | How long until service resumes? | Restore checkout within 10 minutes |
| Staleness | How stale may reads from secondary replicas be? | Catalog stale at most 60 seconds when healthy |
| Durability | Which faults must an ACKed write survive? | Single-node loss without losing ACKed writes |
| Availability | During a fault, which requests still succeed? | Catalog reads succeed; checkout may reject writes |

Never equate **20 seconds of replication lag** with **a proven 20-second RPO**. Lag measures one replication stream at a single instant. Real RPO also depends on which replica wins failover, whether logs are durable, unmonitored partitions, metric reporting lag, and in-flight operations.

### 2.1. RPO = 0 Requires Clear Scope

A promise of "RPO equals 0" cannot mean "never lose any request that entered the network." It must specify:

- **Write success milestone:** which ACK counts?
- **Data scope:** one transaction/key/partition or all business events?
- **Incident class:** process crash, node loss, AZ loss, region loss, full provider outage?
- **Failure assumptions:** how many domains can fail simultaneously, and can the network partition?
- **External state:** are payment providers, queues, or caches included in scope?
- **Recovery procedure:** who becomes the authoritative source, and which records replay?

If every ACKed replica lives inside a single geographic region and that region suffers permanent loss, replica count inside that region proves nothing about RPO=0 for whole-region loss.

## 3. What Is a Failure Domain?

A **failure domain** is a group of components that can fail together from a common cause. Two replicas with distinct PIDs on the same host are **not** independent host failure domains. Two different VMs in the same AZ are **not** independent AZ failure domains.

A system may span these layers:

~~~text
Application / process
  └── Container / VM / node
       └── Host / rack / power/network segment
            └── Availability Zone / datacenter
                 └── Region
                      └── Cloud provider / account / control plane
~~~

This hierarchy is a reference model: real failure domains **do not always nest cleanly**. For instance, a key management service, DNS, backbone network, cloud account, IAM permissions, or deployment pipeline can create a **shared dependency across multiple regions**.

### 3.1. Failure Classes to Separate

| Failure domain | Incident example | What to verify |
|---|---|---|
| Process | Database process crash/restart | Journal, checkpoint, local recovery |
| Node/VM | Host holding a replica lost | Do other replicas hold the data and stay servable? |
| Rack/power | Multiple hosts lose power/switch | Do replicas share a rack? |
| AZ/datacenter | Whole availability zone unreachable | Does quorum survive outside the AZ? |
| Region | Loss of a cloud region / metro area | How durable is the cross-region copy? |
| Network partition | Subsets cannot talk while still running | Can split-brain or minority ACKs happen? |
| Control plane/credentials | Shared account/keys/config fault | Do copies exist yet cannot be decrypted/used/recovered? |
| Logical/operator error | Accidental DELETE, bad schema/script, corruption | Replicas propagate bugs; need backups/PITR |

**Replica placement** gives a concrete geometric answer: which domains store copies of each key/shard, and which domains share power, networking, control planes, encryption keys, or operational pipelines.

## 4. Three Replicas Do Not Automatically Survive Every Failure Domain

Suppose partition `orders:p1` has three replicas. Consider three placements:

~~~text
Option A:
  Node-1, Node-2, Node-3 all inside AZ-1

Option B:
  Node-1 in AZ-1
  Node-2 in AZ-2
  Node-3 in AZ-3
  yet all three reside in Region-R1

Option C:
  Node-1 in Region-R1/AZ-1
  Node-2 in Region-R1/AZ-2
  Node-3 in Region-R2/AZ-1
~~~

Under Option A, losing AZ-1 can wipe out all three copies despite `replicationFactor=3`. Option B can survive one AZ outage better if quorum/recovery protocols allow it, yet has **no copy outside Region-R1** if the whole region fails. Option C puts a copy outside the region, yet **whether it holds every ACKed write to become the new source** depends on sync/commit protocols, not placement alone.

### 4.1. Build a Failure-Domain Matrix per Dataset

| Dataset | Owner/leader | Replicas | Independent failure domains | Off-region copy? |
|---|---|---|---|---|
| Order shard 0 | Node-A1 | A1, A2, A3 | AZ-1/2/3 in R1 | No |
| Inventory shard 7 | Node-B1 | B1, B2, B3 | AZ-1/2/3 in R1 | No |
| Audit log stream | Node-C1 | C1, C2, D1 | 2 AZs in R1, 1 AZ in R2 | Yes |
| Backup/PITR | Service storage | Snapshot + change log | Depends on policy | Needs verification |

This table is illustrative only. Never deduce from "3 replicas cluster-wide" that **every partition** currently maintains 3 healthy copies across target failure domains. Inspect placement **per shard/partition** and track per-shard replication progress.

## 5. Why ACK, Replicate, Persist, and Visible Differ

A conceptual timeline:

~~~text
T0: Client sends write W1001.
T1: Primary/owner receives and validates conditions.
T2: Mutation is applied to memory and/or log.
T3: Primary returns ACK per policy.
T4: Replica B receives or applies mutation.
T5: Replica C receives or applies mutation.
T6: Replicas reach durable sync/checkpoint per engine.
T7: Cross-region replica/search/backup catches up.
~~~

This ordering is **illustrative only**, not fixed across all storage engines. Some policies wait for durable logs/quorums before ACKing, some ACK early, and some steps run concurrently.

Distinct milestones:

- **Accepted:** server received the request or queued it.
- **Applied in memory:** runtime state changed.
- **Committed/ACK:** write satisfied its published completion rule and client saw success.
- **Replicated:** another replica received/applied the log or record.
- **Persisted/durable:** recovery data survives the target crash class.
- **Visible:** a read under a specific consistency mode observes the new version.
- **Backed up:** data is recoverable from an independent snapshot/log within retention.

Seeing a record via GET **does not prove** that replica fsynced its log. Having data inside a snapshot **does not prove** users can query it rapidly during a live outage. Whether an ACK is strong or weak must be explicit in your test contract.

## 6. Synchronous and Asynchronous Replication Create Different Loss Windows

**Synchronous replication** under a contract may require confirmation from specific replicas/domains before returning write success. **Asynchronous replication** may allow the primary source to ACK first and ship data to replicas afterward.

Conceptual flow:

~~~text
Synchronous at commitment boundary:
  Client -> R1 owner -> R2 replica
         <- required ACKs
  Client <- Success

Asynchronous:
  Client -> R1 owner
  Client <- Success
  ... afterward ...
  R1 owner -> R2 replica
~~~

| Property | Synchronous with ACKs from required domains | Asynchronous |
|---|---|---|
| Write latency | May rise with network RTT and slow replicas | Often returns faster |
| Source loss right after ACK | Can reduce ACKed write loss if ACKing replicas are truly durable and independent | Unreplicated tail writes may be lost |
| Availability on link break | May block commits if mandatory ACK domains are unreachable | Source may still accept writes if policy permits |
| Recovery | Needs protocol to pick valid source | Target may miss the recent tail |
| Scope of guarantee | Governed by quorum/sync policy and fault class | Governed by replica progress and copy durability |

**Never cite the word "sync" alone as proof of RPO=0.** Know whether sync hits **RAM or durable log**, how many independent domains participate, whether ACK follows commit, whether leader elections honor committed indexes, and which failure modes fall inside the contract.

## 7. What Does Quorum Decide?

In a simple partition model with `N=3` replicas, `W=2` replicas acknowledging writes, and `R=2` replicas consulted on reads, the intersection rule:

\[
R+W>N
\]

shows that under matching replica sets and assumptions, read and write sets overlap. Yet **set intersection does not automatically guarantee linearizable reads, fsynced durability, or zero loss on region failure**.

In practice, also examine:

- Which replicas ACKed, and whether they share an AZ or sit in separate ones.
- Whether ACKs mean in-memory receipt, synced commit log, or something else.
- How concurrent writes compare versions/ordering.
- Whether the system uses leader/consensus commit indexes or multi-leader conflict resolution.
- Whether transient owners, hinted handoff, or sloppy quorums exist.
- Whether a replica lacking committed entries can ever win an election.
- Whether reads use matching consistency levels and authoritative sources.

### 7.1. Numerical Examples, Not Product Guarantees

| N | W | Illustrative State | Key Caveat |
|---:|---:|---|---|
| 3 | 1 | One replica can return ACK | Losing that exact replica before replication can lose the write |
| 3 | 2 | Needs two ACKs | Fault tolerance holds only if placement and ACK durability align |
| 3 | 3 | Needs all three ACKs | One unavailable replica can stall writes |
| 5 | 3 | Majority in the model | Survives some node faults, not loss of a region holding quorum |

Never assume "W=2 survives an AZ loss" if both ACKs came from the same AZ. Similarly, never assume "W=3" survives whole-region loss if all three replicas sit inside that region.

## 8. When a Failure Domain Drops, Identify Usable Surviving Replicas

Let:

- `S(k)`: set of replicas storing or eligible to hold key/partition `k`.
- `F`: replicas or dependencies knocked out by a specific failure domain outage.
- `S(k)\F`: surviving replicas available to serve or participate in recovery.

A key verification question:

\[
\text{Does any source in } S(k)\setminus F
\text{ contain every write ACKed under the contract?}
\]

This is a **necessary condition for data survival reasoning**, yet still insufficient if survivors cannot be elected/recovered, keys cannot be accessed, metadata vanished, or copies are corrupted.

Verify across **every critical partition**, not just one collection with high row counts. A 20-shard cluster where 19 shards retain all data while 1 shard loses tail writes cannot claim RPO=0 for the Order service.

## 9. Measured RPO: Use Write Markers Instead of Watching Dashboards

Suppose a writer sequentially submits events carrying IDs and sequences:

~~~json
{
  "partitionKey": "tenant:t01",
  "eventId": "evt-000042",
  "sequence": 42,
  "operation": "ORDER_CREATED",
  "createdAt": "2026-11-14T09:10:00Z"
}
~~~

Upon every database ACK, the test harness writes to an **ACK ledger stored outside the tested failure domain**. After crash/failover/restore, read back from the designated authoritative source and reconcile against the ledger.

Example:

~~~text
Pre-fault ACK ledger:
  evt-000001 ... evt-000100

Recovered source:
  evt-000001 ... evt-000094

Needs investigation:
  evt-000095 ... evt-000100
~~~

Initial finding: **six ACKed events were missing** along the inspected read/recovery path. Before declaring permanent loss, rule out stale read replicas, filter/index lag, permission changes, or incomplete restores.

### 9.1. Four Sets to Reconcile

- `A`: writes confirmed ACKed by the client/harness.
- `C`: writes evidenced as committed in source logs/metadata.
- `D`: writes present in authoritative data after recovery.
- `U`: writes sent pre-fault whose client outcome remained unknown.

The core reconciliation is `A - D`, while also investigating `C - D` and all of `U`. Avoid treating `U` as "lost acknowledged writes": an un-ACKed request might never have committed.

Loss count per the ACK ledger:

\[
L_{\mathrm{ack}}=|A\setminus D|
\]

This formula defines **how to count**, not why records disappeared. If the harness's own ACK ledger sat inside the destroyed failure domain, counts can be wrong; the ledger also needs independent durability, timestamps, and re-readability.

## 10. Lost Time Window Differs from Lost Record Count

An **illustrative** timeline:

~~~text
09:00:00  Last recoverable snapshot/recovery point
09:02:50  Last ACKed write safely present in standby region
09:03:00  Source region fails
09:03:05  Failover completes to standby region
~~~

If every ACK after `09:02:50` existed only on the lost source, **pre-fault exposure time** is roughly 10 seconds. Still, be careful:

- Measure RPO from a verified **recovery point**, not lagged dashboard timestamps.
- If the workload produced zero writes in those 10 seconds, record loss is 0 despite 10-second time exposure.
- At 1,000 writes/second, record loss in that window can be large.
- Partitions carry different lag, so system-wide recovery point may be older than one key's point.
- Unsynchronized clocks across machines invalidate naive timestamp subtraction.
- Multi-record transactions may need whole-group recovery rather than inspecting only the last record.

A rough volume estimate under steady arrival rate:

\[
\text{Exposed writes} \approx \lambda_{\mathrm{writes}} \times \Delta t_{\mathrm{lag}}
\]

For example, 200 writes/s and 5 s lag gives roughly 1,000 exposed writes **in an illustrative model**. This is not a reliable upper bound under bursty traffic, omits un-ACKed writes, and never replaces real ledger reconciliation.

## 11. Distinguishing "Data Loss" from "Not Yet Visible on Read"

Post-failover, a client queries and misses a recent record. At least five possibilities exist:

1. **Truly missing in the recovered source** due to un-replicated writes or non-durable logs.
2. **Read hit a stale replica** even though an authoritative replica holds the record.
3. **Search index/cache projection has not caught up** with the source.
4. **Recovery is still running**: WAL replay, compaction/index rebuild, or catch-up is mid-flight.
5. **Query targeted the wrong scope** (tenant, partition key, time range, deleted/TTL flags) or hit changed permissions.

Tests must query via the **documented path confirming authoritative state**, not arbitrary CDN/search/secondary reads. With multi-leader or replica systems, specify the consistency mode used and its limits.

A version appearing late in cache does not prove "the DB lost data and magically found it again"; it may simply be replication/index visibility lag.

## 12. Designing an Independent ACK Ledger to Prove Results

Serious experiments must never rely solely on "application logs said success," because logs themselves may buffer or die in the same failure domain as the database.

~~~mermaid
flowchart TD
    A["Generator creates eventId and request"] --> B["Database primary/owner"]
    B --> C["ACK per write policy"]
    C --> D["Harness writes independent ACK ledger"]
    B --> E["Replica / standby / backup"]
    F["Fault injection: node/AZ/region"] --> B
    G["Post-fault: read recovered source"] --> H["Compare against ACK ledger"]
    D --> H
    E --> G
~~~

An ACK ledger entry:

~~~json
{
  "runId": "drill-2026-11-14-01",
  "eventId": "evt-000084",
  "tenantId": "t01",
  "partition": "p7",
  "attempt": 1,
  "clientSendTime": "2026-11-14T10:00:01.050Z",
  "ackObservedTime": "2026-11-14T10:00:01.085Z",
  "ackKind": "WRITE_CONCERN_CONFIRMED",
  "commitToken": "source-specific-token",
  "payloadDigest": "sha256:<digest>"
}
~~~

This schema is illustrative, not a specific database API. Mark `ACKED` only once the driver receives success matching the agreed ACK contract. If a request times out, record `UNKNOWN`; never toss it into `ACKED`.

### 12.1. Reliable Ordering Markers Have Scopes

Prefer ordering markers issued by the authoritative write source: commit index, operation time, LSN, log offset, or aggregate version. Keep in mind:

- Client-generated sequences across multiple writers may not reflect **global commit order**.
- Client-measured timestamps suffer clock skew.
- Kafka offsets of outbox events are not automatically DB commit positions.
- Multiple shards maintain separate logs; never assume a single cluster-wide LSN.
- A sequence gap may stem from an un-ACKed request rather than lost data.
- Legitimately updated or deleted records may not appear in latest state; immutable event ledgers help separate updates/deletes from loss.

To prevent confusion, test datasets should use **immutable append-only records, unique IDs, and payload digests**. Protect the ACK ledger from the tested failure domain while keeping it readable and reconcilable.

## 13. Escalating Fault Scope from Process to AZ

A sudden process crash differs from losing an entire storage volume. Never cite a clean restart as proof against region outages.

| Test | What It Can Verify | What It Does Not Prove |
|---|---|---|
| Clean restart | Normal startup and checkpointing | Sudden crash behavior |
| Database process crash | WAL/journal replay, election | Disk loss survival |
| Kill VM/node | Replica failover and off-node copies | AZ outage survival |
| Node and storage unreachable | Independent copy off-node | Rack/AZ loss survival |
| AZ unreachable | Placement/quorum outside AZ | Whole-region outage survival |
| Region unreachable | Cross-region standby and failover | Provider/control plane/key loss survival |

In a **process crash**, local WAL remains on disk for replay. In **disk loss**, that disk's WAL disappears too. In an **AZ outage**, multiple nodes and shared dependencies vanish simultaneously. Document the exact fault injected rather than guessing from a test name.

## 14. Does Quorum Survive Losing an AZ?

Suppose a three-node consensus group has majority quorum 2:

~~~text
AZ-1: Node A
AZ-2: Node B
AZ-3: Node C
Majority of 3 = 2
~~~

If AZ-1 drops, B and C leave two nodes able to maintain majority and elect a new leader **if protocol rules and log state permit**. Yet if both A and B sit in AZ-1, losing AZ-1 leaves only C with no 2/3 majority.

| Placement | Loss of Highest-Node AZ | 2/3 Majority Remains? |
|---|---|---|
| A, B, C across 3 AZs | 2 nodes remain | Possibly |
| A/B in AZ-1, C in AZ-2 | 1 node remains | No |
| A/B/C in AZ-1 | 0 remain | No |
| A/B/C in 3 AZs inside one region | Whole-region loss: 0 remain | No |

**Quorum survival** primarily measures protocol liveness. Proving zero loss of ACKed writes also requires verifying **ACK durability, committed entries, and election safety**.

### 14.1. Inspect Placement per Partition

A 20-shard cluster can have 19 well-placed shards and one shard missing an out-of-AZ replica or mid-rebalance. If that one shard loses data, the Order service as a whole fails its RPO target.

Never look solely at total healthy node count. Audit replica placement, recovery status, and commit progress **per shard/partition/replica group**, especially for business-critical partitions.

## 15. Region Loss and the Asynchronous Replication Window

Suppose source R1 replicates asynchronously to R2:

~~~text
R1 primary                        R2 standby
ACK W101
ACK W102       --->               Applied through W100
ACK W103
REGION R1 LOST

Failover R2:
  Last applied = W100
~~~

Writes W101–W103 risk being missing on R2. Reconcile via the ACK ledger; a chart saying "lag = 3" alone cannot identify which exact writes went missing.

If RPO=0 is required against **total source region loss**, policies must ensure write ACKs wait until data persists durably in suitable independent domains and failover chooses a replica preserving committed history. Such policies increase write latency, hurt availability when inter-region links break, and raise cost.

### 15.1. Lag Varies by Partition

~~~text
Partition P1: standby applied through seq=1000
Partition P2: standby applied through seq=980
Partition P3: standby applied through seq=1005
~~~

If source ACKed up to seq=1030 on P2, P2 has far larger exposure than P1 even if average cluster lag looks healthy. Track **max/tail lag per shard or stream**, not cluster-wide averages alone.

## 16. A Network Partition Differs from Permanent Region Loss

During a network partition, both sides may stay alive while unable to exchange messages. Premature failover without blocking the old owner risks **split-brain**:

~~~text
T0: R1 owns Order O42, version=7.
T1: R1-R2 link partitions.
T2: R2 gets promoted without fencing.
T3: R1 accepts update O42 -> version=8A.
T4: R2 accepts update O42 -> version=8B.
T5: Link heals.
~~~

Keeping whichever version has a higher timestamp cannot fix all consequences: 8A may have deducted quota while 8B updated payment. You need **fencing/owner terms/epochs/consensus** or domain-valid conflict reconciliation.

### 16.1. What to Test Against the Old Owner

- Can the old owner keep committing after losing authority?
- Does the new owner serve only after meeting log/commit safety conditions?
- Can client retries inspect unknown outcomes by business ID?
- Once networking heals, do committed histories converge per protocol?
- Are DNS/routing cutovers paired with **blocking writes from the old owner**?

An expiring lease TTL is not always sufficient protection; a stalled worker may wake up and write after its lease lapsed. Authoritative storage/sources must enforce fencing checks.

## 17. Elections and Rollbacks: Not Every Visible Write Was Committed

When a leader dies, another replica wins election. In many protocols, entries short of required commit/ACK levels may fail to survive in committed history or roll back when authority shifts.

| Situation | What to Verify |
|---|---|
| Un-ACKed request | May or may not have committed; outcome unknown |
| Write ACK weaker than quorum commit | May be lost across leader failover per contract |
| Write ACK tied to quorum commit | Expected to survive fault classes covered by the protocol |
| Logs written only to RAM on ACKing nodes | Durability depends on sync/replication policy |
| Old leader accepts writes post-loss | Split-brain risk if unfenced |

Ask explicitly:

1. Did the write reach the commit index/majority commit, or only sit on the primary?
2. Which milestone did the driver ACK wait for?
3. Must elected replicas hold the committed prefix?
4. How are uncommitted log entries handled post-election?
5. Which changes does recovery replay or roll back?
6. Can a client losing its response look up outcome via business intent ID?

A single replica holding bytes of W1001 does not prove W1001 belongs to the **committed history** a new cluster generation must keep. Commit rules and election safety outweigh reading a record once off a single node.

## 18. Replication Does Not Replace Backups and PITR

Replication maintains multiple copies of current state, yet also **propagates bad changes**. If an operator accidentally drops a collection, the DELETE replicates to all nodes. Three identical copies of deleted state cannot restore pre-delete data.

| Mechanism | Typical Protection | Does Not Automatically Protect Against |
|---|---|---|
| Synchronous replication | Some node/AZ losses per ACK & placement | Replicated accidental deletes |
| Async standby | Source loss up to lag-dependent RPO | Unshipped tail writes |
| Local WAL/journal | Process crashes prior to data-page flush | Complete node disk failure |
| Snapshot | Point-in-time snapshot state | Post-snapshot writes without logs |
| Independent backup | Corruption/operator error within retention | Tight RTO unless drilled |
| PITR | Restore within available log window | Outside retention / lost logs |
| Business event log | Rebuild projections if stream is complete | Data living outside the stream |

Questions to ask:

- Are backups stored **outside the target failure domain**?
- Are snapshots transaction-consistent across shards?
- Does PITR retain logs covering the target recovery window?
- Do IAM, encryption keys, metadata, and control planes remain usable post-incident?
- Have restore drills proven data readability and app health after index rebuilds?
- For accidental deletes, can you restore before the delete and how many valid subsequent writes would be lost?

Taking Shard A's snapshot at 10:00 and Shard B's at 10:02 can break multi-shard transaction invariants. Never treat raw live file copies during active writes as consistent backups.

## 19. Data-Loss Exposure Across Multiple Application Components

An app combines Order DB, Inventory DB, outbox, event broker, search projection, and payment provider. If the Order DB region fails, exposure differs across components.

~~~mermaid
flowchart LR
    A["Order database"] --> B["Transactional outbox"]
    B --> C["Event broker"]
    C --> D["Search/Analytics projection"]
    A --> E["Inventory source"]
    A --> F["Payment provider"]
    G["Backup/PITR"] --> A
~~~

Common cases:

1. Order committed yet outbox sat outside the atomic transaction: events may be missing.
2. Broker received an event without durable offset/log contract: broker failure drops messages.
3. Search index lacks documents: rebuildable if source + change log survived.
4. Payment provider charged externally while Order restored pre-charge: needs reconciliation by `paymentAttemptId`.
5. Stock hold persisted while Reservation mapping record vanished: quota release may break.
6. Entire Redis cache lost: acceptable if all keys reconstruct cleanly from authoritative sources.

Never lump every component under one RPO number if business effects differ. Above all, **losing authoritative source data** differs from **losing rebuildable derived views**.

## 20. MongoDB: Write Concern and Rollback Risk

MongoDB replica sets distinguish **write concern**, **read concern**, **read preference**, and deployment durability. Different ACK levels provide different guarantees.

Example:

~~~javascript
db.getCollection("orders").insertOne(
  {
    _id: "order-1001",
    tenantId: "t01",
    status: "CREATED",
    version: 1
  },
  { writeConcern: { w: "majority" } }
);
~~~

Never claim every `w:1` write survives leader failover like a majority-acknowledged write. Likewise, do not equate "majority" with "every node," nor assume specific journal sync behavior without checking version, configuration, and engine docs.

Experiments should:

1. Map which AZ holds each node/replica of each shard.
2. Write immutable records with `runId, eventId, sequence, payloadDigest`.
3. Capture an independent ACK ledger distinguishing `w:1` vs. `w:"majority"` in allowed tests.
4. Observe primary terms, elections, replication progress, and log events.
5. In lab, inject process/node failure or isolate one AZ.
6. Wait for protocol recovery; query authoritative state.
7. Reconcile the ACK ledger and record missing/unknown writes.
8. Inspect rollback/recovery evidence rather than relying on one GET.

A single `w:1` test losing zero records **does not prove** safety against all node losses; a follower may simply have caught up fast before the fault.

## 21. Cassandra/ScyllaDB: Evaluate RF and Consistency Levels by Failure Domain

In Cassandra-family systems, check **replication factor**, replication strategy, datacenter/rack topology, and per-operation write/read consistency levels.

~~~text
RF = 3 in DC1
Write CL = ONE or LOCAL_QUORUM
Read CL  = ONE or LOCAL_QUORUM
~~~

Key questions:

- Do the three replicas of **each partition** sit on independent racks/AZs?
- When one AZ drops, does `LOCAL_QUORUM` still have enough nodes?
- Under `ONE` ACKs, did that node sync its commit log per policy?
- Do hints/repair reconcile replicas once nodes return?
- Could long-absent replicas and expired tombstones resurrect deleted data if repair hygiene fails?
- Across datacenters, do local consistency levels wait on remote DCs?
- For LWTs, what serial consistency/quorum and conditional update scope apply?

**RF=3 does not guarantee three AZs** unless replication strategy and placement match. A read at `ONE` can return stale data from a lagging replica; never confuse "missed on read" with "lost after recovery."

With multi-partition data models, per-partition quorums never turn separate Order and Inventory updates into one ACID transaction.

## 22. DynamoDB: Distinguishing Source Region from Global Replication

DynamoDB is a managed service: its API exposes items/keys, read consistency modes, transactional operations, backups/PITR, and multi-region modes, without exposing internal file or physical replica layouts.

Points to examine:

- Durability of a **single-region table** differs from cross-region copies.
- Strongly consistent vs. eventual read paths have distinct scopes across tables, indexes, and features.
- GSIs have separate indexing/replication semantics and are not authoritative truth when strict freshness is needed.
- Global Tables/cross-region replication carry specific contracts; never assume every write ACK commits synchronously across all regions by default.
- Backups/PITR create policy recovery points distinct from live serving replicas.

A scenario worth testing: an ACK returns in R1, then R1 fails before standby R2 receives that item. Under **cross-region async** config, that exposure window exists; verify per your configured mode and inspect post-failover data. If a service offers synchronous/stronger multi-region modes, examine participant regions, ACK rules, and latency trade-offs.

Never infer RPO=0 across region outages simply from `PutItem`, `Query`, GSIs, or the word "Global."

## 23. Redis: Atomic Does Not Mean Durable Across Failover

Redis offers atomic server commands plus persistence/replication options like RDB and AOF depending on config. However:

- Atomic `INCR` alone does not survive node or storage loss.
- A replica receiving a write has not necessarily fsynced durably under your failure model.
- `WAIT` waits for a target number of replicas to acknowledge receipt per Redis semantics; **it does not turn Redis into consensus or guarantee RPO=0**.
- Redis Cluster slot ownership, failover behavior, and multi-key limits must be evaluated separately.
- Eviction/TTL policies can drop keys even with zero infrastructure faults.

Observation commands:

~~~redis
INCR order-counter
WAIT 1 1000
INFO replication
INFO persistence
~~~

If Redis acts purely as a rebuildable cache, losing keys in an AZ outage may be acceptable; if Redis holds non-reconstructible quotas or payment states, prove ACK, replication, persistence, and recovery honor business invariants.

## 24. Search, Graph, and Analytics: Separating Source from Projection

Search/vector indexes or graph projections are often derived from transactional sources. Losing a search shard may not lose the Product source of truth, yet makes search unavailable until rebuilt.

Verify:

1. What is the **source of truth** for each document, edge, or embedding?
2. Does an up-to-date snapshot/source sit outside the failed domain?
3. Can outbox/CDC/event logs replay every post-snapshot mutation?
4. Are index mappings, model versions, and transformation logic reproducible?
5. How long does rebuilding take, and how does it impact RTO?
6. Are any fields stored **only in the index**?
7. Can stale search trigger wrong payments or quota allocations?

A fast search index **is not automatically a backup**. When rebuildable from source, separate logical data loss from search downtime.

## 25. Illustrative Matrix of ACK Milestones vs. Failure Domains

| Chosen ACK Boundary | Process Crash | Node/Disk Loss | AZ Loss | Region Loss |
|---|---|---|---|---|
| ACK in single-node RAM | Can lose if unlogged | Risky if unreplicated | Depends on placement | Depends on off-region copy |
| ACK after local durable log | Can replay locally | Disk failure loses without copy | Needs off-AZ copy | Local log ignores region loss |
| ACK across two nodes in same AZ | Survives single process/node | Off-node copy exists | Single AZ remains shared fate | No region-loss protection |
| ACK durable across multiple AZs in one region | Can reduce AZ risk | Independent off-node copy | Needs commit/election safety | Insufficient for whole-region loss |
| ACK durable in independent region | Stronger contract possible | Off-node copy exists | Off-AZ copy exists | Verify failover and committed history |
| Off-region backup/PITR | Restore to recovery point | Can restore | Can restore | RPO tied to backup/log window |

"Possible" is mandatory: **whether data survives** depends not just on copy counts, but on commit protocols, ACK durability, network partitions, recovery source selection, and access to metadata/keys.

## 26. Preparing a Safe and Reproducible Experiment

Run tests only in an **isolated environment authorized for disruption**; never partition networks, wipe storage, or force production failovers merely to "test a hunch."

Document beforehand:

- Version/edition, topology, shard count, RF, and per-partition placement.
- Nodes/racks/AZs/regions and shared dependencies.
- Write concern/consistency level, read mode, journal/commit-log policies.
- Workload: arrival rate, payloads, transaction size, hot/cold keys.
- How the external ACK ledger runs in an independent failure domain and its durability.
- Exact fault-injection mechanism and how you confirm the fault took effect.
- Protocol selecting authoritative state after failover.
- Pre-declared **RPO/RTO acceptance criteria**.

Test sequence:

~~~text
Baseline -> Seed immutable data -> Record ACKs
         -> Inject controlled fault -> Observe reads/writes
         -> Recover/failover -> Read authoritative source
         -> Reconcile by business IDs -> Report outcome
~~~

Zero lost records in one run proves **that run only**; never treat it as a substitute for failure-assumption docs and replication protocol guarantees.

## 27. Capture Multiple Timestamps, Not Just One

~~~text
T_send       Client dispatches write
T_ack        Driver receives policy ACK
T_fault_cmd  Controller issues fault command
T_fault_obs  Fault actually takes effect
T_recover    Recovery/failover starts
T_usable     Authoritative API serves again
T_verify     Ledger reconciliation finishes
~~~

Never assume `T_fault_cmd = T_fault_obs`; cloud APIs, firewall rules, process shutdowns, and leader leases add lag. Client/DB clocks can skew, so determine **commit boundaries** primarily via log positions/commit tokens and client ACK evidence.

Separate writes into four groups:

1. ACKed before the fault per required commitment level.
2. In-flight with unknown outcome.
3. Rejected once the fault took effect.
4. Retried/replayed during recovery.

Counting group 2 as "lost acknowledged data" exaggerates loss; counting only HTTP 200 post-failover misses group 1 records absent from standby.

## 28. Analyzing RPO with an ACK Set and a Recovered Dataset

To avoid hand-waving, suppose a lab sends 12 append-only writes:

~~~text
ACK ledger:
  W001 W002 W003 W004 W005 W006
  W007 W008 W009 W010 W011 W012

Post-failover authoritative dataset:
  W001 W002 W003 W004 W005 W006
  W007 W008 W009

Missing from recovered dataset:
  W010 W011 W012
~~~

If all of W001–W012 ACKed under the contract, record:

- **Acknowledged writes missing:** 3.
- **Last contiguous ACKed sequence observed:** W009.
- **Time exposure window:** requires commit timestamps/positions plus failure timing; sequence numbers alone cannot establish time.
- **UNKNOWN set:** empty here, yet always separated in real drills.
- **Business impact:** depends on whether those three writes were page views, inventory moves, or Order confirmations.

A test **cannot prove permanent loss** if it queried only caches, search, or eventual replicas. Finish protocol recovery/catch-up first and query authoritative paths under the chosen consistency mode.

## 29. Sample Simple CSV Reconciliation Script

A verification harness can export two files:

`ack.csv`:

~~~csv
run_id,event_id,partition,status,payload_digest
drill01,W001,p1,ACKED,hash001
drill01,W002,p1,ACKED,hash002
drill01,W003,p2,ACKED,hash003
drill01,W004,p2,UNKNOWN,hash004
~~~

`recovered.csv`:

~~~csv
run_id,event_id,partition,payload_digest
drill01,W001,p1,hash001
drill01,W003,p2,hash003
~~~

The Python snippet below **compares only already-collected CSV exports**; it neither connects to a database, simulates partitions, nor verifies durability of the exporter:

~~~python
import csv
from collections import defaultdict


def rows_by_key(path):
    with open(path, encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))

    result = {}
    for row in rows:
        key = (row["run_id"], row["event_id"])
        if key in result:
            raise ValueError(f"Duplicate ID in {path}: {key}")
        result[key] = row
    return result


ack = rows_by_key("ack.csv")
recovered = rows_by_key("recovered.csv")

missing = []
unknown = []
mismatch = []
counts = defaultdict(lambda: {
    "acknowledged": 0, "missing": 0, "unknown": 0
})

for key, recorded in ack.items():
    part = recorded["partition"]
    status = recorded["status"]
    if status == "UNKNOWN":
        unknown.append(key)
        counts[part]["unknown"] += 1
        continue
    if status != "ACKED":
        continue

    counts[part]["acknowledged"] += 1
    restored = recovered.get(key)

    if restored is None:
        missing.append(key)
        counts[part]["missing"] += 1
    elif (
        restored["partition"] != recorded["partition"]
        or restored["payload_digest"] != recorded["payload_digest"]
    ):
        mismatch.append(key)

print("Missing ACKed:", missing)
print("Unknown outcome:", unknown)
print("Digest/partition mismatch:", mismatch)
print("By partition:", dict(counts))
~~~

Sample output:

~~~text
Missing ACKed: [('drill01', 'W002')]
Unknown outcome: [('drill01', 'W004')]
Digest/partition mismatch: []
By partition: {
  'p1': {'acknowledged': 2, 'missing': 1, 'unknown': 0},
  'p2': {'acknowledged': 1, 'missing': 0, 'unknown': 1}
}
~~~

**Tool limitations:** records may have been legitimately deleted/updated, `eventId` may not map 1:1 to an atomic commit, exports might omit partitions, and results remain subject to the recovered source's read consistency. In production, reconcile against authoritative business intent/transaction history and check duplicate IDs, delete reasons, and source metadata before declaring data loss.

### 29.1. Why Check Digests Beyond IDs?

Record ID W002 might exist yet contain wrong payload bytes or the wrong tenant. Checking only "does ID exist" misses silent corruption or misrouting.

Compare at minimum:

- Run ID, tenant, partition/shard.
- Business/event ID.
- Payload digest or core invariant fields.
- Final state/version or transaction outcome.
- Commit/ACK evidence and ACK type.
- For grouped transactions, **whole-group integrity**.

Keep raw secrets, passwords, and sensitive payment fields out of lab ACK ledgers. Hash canonicalized payloads so equivalent JSON with reordered fields never produces false mismatches.

## 30. Measure Real RPO from Recovery Points, Not Guessed Timestamps

Suppose a source ACKed its latest write at 12:00:00 while standby holds state synced only through 11:59:42. If the source fails right after 12:00:00, **illustrative exposure time** is 18 seconds.

\[
\Delta t = t_{\mathrm{source\ ACK\ cutoff}} -
           t_{\mathrm{last\ recoverable\ point}}
\]

Conditions for valid subtraction:

1. Both timestamps share a clock domain or rely on sufficiently synchronized clocks.
2. `last recoverable point` represents a **genuinely recoverable milestone**, not merely "replica received a packet."
3. Source ACK cutoff reflects the write contract you intend to protect.
4. Across multiple shards, recovery points stay consistent if business logic demands multi-shard atomicity.
5. With zero writes during those 18 seconds, lost write count may still be 0.
6. Under high concurrent traffic, even brief lag can expose major business volume.

### 30.1. Never Use Average Lag Instead of Worst-Case Shard Lag

Suppose three partitions report observed lag:

| Partition | Illustrative Lag | Business Importance |
|---|---:|---|
| Search projections | 120 s | Rebuildable |
| Order shard P1 | 3 s | Critical |
| Order shard P2 | 25 s | Critical |

An average hides P2. If the Order RPO goal is 10 seconds, alert on P2 even when cluster averages look small. Measure only relevant partitions and separate **lag metrics** from **true recoverability**.

## 31. Write Throughput Scales Risk at Identical Lag

Suppose an async replica trails by 5 seconds when a fault hits:

| Hypothetical Workload | Writes/sec | Potentially Exposed Writes in 5 s |
|---|---:|---:|
| Catalog updates | 2 | Approx. 10 |
| Order events | 100 | Approx. 500 |
| Telemetry | 10,000 | Approx. 50,000 |

`rate × lag` estimates exposure scale and **is not an upper bound**. Traffic bursts, multi-record writes, clock skew, and un-ACKed writes all shift counts. One lost payment event is also never equivalent to 1,000 telemetry events in business impact.

Report together:

- Count of missing/lost **ACKed intents**.
- Missing **committed bytes/records** (when measurable).
- Measured **time-based RPO**.
- **Business severity** of missing items.
- Fraction of recovered partitions and remaining uncertainty.

## 32. RPO for Grouped Transactions and Multiple Partitions

Suppose an Order creation workflow updates:

~~~text
Order O1001        -> CREATED
Reservation R1001  -> HELD
StockPool SKU-A    -> available -= 2
Outbox E1001       -> ORDER_CREATED
~~~

If the source **committed all four atomically**, a transaction-consistent restore returns coherent state per protocol. When updates span systems lacking a single atomic transaction, rely on Sagas/outbox/ledgers to repair partial effects.

Post-fault, check:

1. Does Order exist while Reservation vanished?
2. Did Stock decrement without a matching record for release/cancel workflows?
3. Did the Outbox entry disappear, suppressing downstream events?
4. Did Payment capture succeed while Order restored to PENDING?
5. Do partial records show in search while missing from source?

"Zero missing isolated document IDs" never proves **end-to-end workflow invariants**. Multi-shard transactions require transaction-consistent restore points; Sagas require recovering state machines and running conditional compensation/reconciliation.

## 33. When Source Data Is Lost Yet Downstream Traces Remain

Sometimes event brokers or payment providers still hold records missing from the database source. They support **reconciliation**, yet never count automatically as complete recovery of every source field.

Example:

~~~text
Order DB recovered up to 12:00.
Event broker still retains OrderConfirmed at 12:00:05.
Payment provider holds successful charge at 12:00:06.
~~~

A runbook should:

- Validate event/payment IDs, amounts, currency, tenant, and signatures.
- Read current authoritative business state.
- Check whether the event reflects a valid commit or an unfinished side effect.
- Rebuild/reconcile via idempotency keys and state machines.
- Avoid blind replay causing duplicate charges or double decrements.
- Log audit trails documenting manual repairs and reasons.

Never blindly "replay every message after the snapshot timestamp" when duplicates, reordering, or prior compensations can exist. External traces are **valuable evidence**, requiring business-logic verification.

## 34. Post-Fault Recovery Must Enforce Write Authority

Failover risk is not limited to losing older writes. **New writes** can continue hitting the wrong cluster or the deposed old owner.

A conceptual controlled recovery flow:

1. Identify the failed failure domain and impacted data owners.
2. Locate surviving sources/replicas and their commit positions.
3. Ensure old owners are **fenced** or stripped of write permission.
4. Select/promote the authoritative source per database protocol.
5. Recover journals/logs/replication to a verifiable boundary.
6. Route clients to the new owner with retries/idempotency.
7. Read back records via authoritative paths and reconcile the ACK ledger.
8. Audit business invariants and external side effects.
9. Reopen writes once safety/availability checks pass.
10. When the old domain recovers, never auto-promote it back to primary until log divergence resolves per protocol.

This is a **discussion template runbook**, not copy-paste product commands. Real failover/restore procedures depend on provider and release version and may require operator coordination and managed tooling.

## 35. Observing and Alerting Before a Failure Domain Actually Drops

A dashboard should track:

| Group | Metric / Question |
|---|---|
| Placement | Which AZs/regions hold each shard's replicas? |
| Replica health | Healthy/missing replicas; is replication stalled? |
| Commit progress | Leader terms, committed positions, applied positions |
| Durability | Journal/commit-log sync lag, fsync failures |
| Async lag | Max/p95/p99 lag per partition and destination region |
| Elections | Leader changes, rollbacks, unexpected failovers |
| Quorum | Do replica groups keep quorum if one AZ fails? |
| Recovery | Snapshot age, PITR window, last backup restore test age |
| Data correctness | Missing ACKed events, digest mismatches, invariant breaches |
| Business | Pending/unknown intents, stale payment reconciliations |
| RPO/RTO | Drill-measured RPO, time to usable authoritative API |
| Operational | Disk pressure, compaction, rebalances, config drift |

An alert like "region standby lag > 30 s" signals **risk of exceeding the RPO budget**, not "30 s of data already lost" while the source stays healthy. Distinguish **risk exposure** from **confirmed loss**.

### 35.1. Alert on Risk Rather Than Waiting for Outages

If Order targets near-zero RPO under AZ outages, alert early whenever any shard loses multi-AZ placement or quorum headroom. When an async regional standby has a 60 s RPO budget, lag climbing to 45 s should trigger investigation, pipeline inspection, or write throttling per policy. Never wait until the region dies to alert.

## 36. Sample Fault-Injection Report

Reports should say far more than "PASS: 3 replicas, failover OK." Example:

~~~yaml
experimentId: drill-order-region-loss-2026-11-14
environment: isolated-test
dataset: orders
failureDomain: region-R1
topology: "2 AZ in R1, standby in R2"
writeAckPolicy: "specified by tested deployment"
referenceSet: "durable external ACK ledger"
faultType: "controlled loss of R1 connectivity"
startOfFault: "observed by test controller"
recoverySource: "R2 standby"
acknowledgedOperations: 12000
unknownOutcomeOperations: 27
missingAcknowledgedOperations: 18
digestMismatches: 0
lastVerifiedRecoveryPoint: "source-specific commit token"
observedRpo: "derived from verified commit markers"
observedRto: "measured until authoritative API usable"
limitations:
  - "Partition P7 generated most missing writes"
  - "One test run; not a universal guarantee"
decision: "investigate / compare against predefined target"
~~~

All numbers above are **hypothetical**. If a single drill could not simulate true physical loss of storage/region infrastructure, state that limitation explicitly. Simulating a network partition does not prove survival when regional storage and encryption keys vanish permanently.

## 37. Misconceptions to Avoid

| Misconception | Why It Fails | How to Verify |
|---|---|---|
| "RF=3 survives losing a region" | All three replicas may sit in one region | Check placement per shard |
| "Three nodes means three failure domains" | May share rack/AZ/network | Map dependencies |
| "Replica received write means durable" | RAM receipt differs from durable sync | Check ACK/log contract |
| "Quorum guarantees zero data loss" | Still needs committed history, placement, elections, sync | Audit protocols & fault drills |
| "R+W>N automatically guarantees linearizability" | Versioning/protocol assumptions may break | Check actual consistency model |
| "ACK success means write sits in backup" | Backup/PITR uses a separate pipeline | Inspect restore points |
| "Global replication means multi-region RPO=0" | May replicate asynchronously | Check cross-region mode/ACKs |
| "5-second dashboard lag = 5 seconds certain loss" | Lag measures exposure, not confirmed loss | Reconcile ACK ledger vs. recovered |
| "Process loss equals full disk loss" | Local WAL survives process crash | Test distinct fault classes |
| "AZ loss equals network partition" | Both running without messaging differs from destroyed nodes | Separate isolation vs. destruction |
| "Secondary read missed data so data is lost" | Replica may simply lag | Authoritative read post-catch-up |
| "One lossless failover proves safety forever" | Timing luck hides races | Multiple runs & protocol guarantees |
| "Every shard shares one RPO when cluster is healthy" | Lag/placement skew per shard | Check max lag & per-shard placement |
| "Un-ACKed writes definitely never committed" | Response may drop after commit | Perform UNKNOWN outcome lookup |
| "Electing a new leader suffices" | Also requires committed-log safety and fencing | Inspect term/commit index |
| "Changing DNS blocks the old leader" | Old owner can still process writes | Enforce fencing/term checks |
| "Replication protects against accidental DELETE" | DELETE replicates across all copies | Maintain independent backups/PITR |
| "Clock-aligned snapshots across shards are consistent" | Transactions can straddle clock cuts | Use consistent backup protocols |
| "Search index holds enough data to rebuild Orders" | Indexes often omit fields/history | Audit source/CDC coverage |
| "If DB survived, payments are right" | Payment providers sit outside DB transactions | Reconcile by payment ID |
| "More replicas are always cheaper and faster" | Quorum, coordination, storage, network costs climb | Benchmark SLOs and cost |
| "RPO=0 means zero lost requests ever" | Un-ACKed/uncommitted differs from committed | Define clear ACK boundary |

## 38. Exercise A — Three Placements and an AZ Loss

Examine the same dataset under three placements:

~~~text
A. Replica1, Replica2, Replica3 all in AZ-1.

B. Replica1 in AZ-1,
   Replica2 in AZ-2,
   Replica3 in AZ-3.

C. Replica1 in AZ-1/Region-R1,
   Replica2 in AZ-2/Region-R1,
   Replica3 in AZ-1/Region-R2.
~~~

For each option, answer:

1. Losing one node leaves how many independent copies?
2. Losing AZ-1 leaves which replicas?
3. Losing Region-R1 leaves which replicas?
4. Under three-node majority, does quorum survive?
5. Does one surviving replica prove ACKed writes are durable? What else must you check?
6. If write ACKs require durable confirmation in R2, how does latency shift?
7. If the R1–R2 link partitions, can R1 keep writing under the same contract?
8. Which source should recovery choose, and what fencing is required?

**Note:** Option C does not gain RPO=0 for region loss simply by placing one node off-region; if it never received recent ACKed writes, tail data can still vanish.

## 39. Exercise B — Computing Data Exposure Window

An application writes events to R1 with async replication to R2. Hypothetical timestamps:

~~~text
12:00:00.000  Standby R2 verified through event 900
12:00:04.000  Standby R2 verified through event 940
12:00:05.000  Region R1 fails
12:00:05.300  Failover promotes R2
~~~

Pre-fault client ACK ledger:

~~~text
ACK event 901 ... 980
UNKNOWN outcome event 981 ... 985
~~~

Tasks:

1. Identify the potentially missing set of ACKed events when R2 reached only 940.
2. Count how many ACKed events require reconciliation after R2 recovers.
3. Explain why 981–985 must not be counted as "lost ACKed data."
4. If some IDs in 941–980 were legitimately updated or retried, what criteria govern reconciliation?
5. Compute time-based exposure from verified markers; explain why commit timestamps/positions are required rather than event IDs alone.
6. If the RPO target is 1 second, does ~1 second observed lag **prove** compliance?
7. Does another shard P2 lagging behind 920 change the conclusion?
8. Draft a report covering missing ACK count, unknown count, last recoverable point, and limitations.

## 40. Exercise C — Distinguishing Lost Data from Unseen Data

Post-failover, a user queries Order O1001 across three paths:

~~~text
GET /orders/O1001            -> FOUND
GET /search?q=O1001          -> NOT_FOUND
GET /orders-replica/O1001    -> NOT_FOUND
~~~

Questions:

1. Can you conclude Order O1001 is lost?
2. Which read path is authoritative?
3. If search/index replication lags 20 seconds, does that violate Order DB RPO?
4. If Order exists yet OutboxEvent vanished, what downstream symptoms appear?
5. If the payment provider captured a charge yet Order is missing in source, what must be checked?
6. Is a test querying only the search API valid for proving Order DB RPO?
7. Which commit tokens, source digests, or broker event IDs should you collect?
8. After reconciling authoritative state, how do you verify projection convergence?

## 41. Exercise D — Designing a Disaster Recovery Drill

Imagine a NoSQL system holding three data classes:

| Class | Hypothetical Business Goal |
|---|---|
| Catalog | Tolerates losing 10 minutes of updates if re-syncable |
| Order/Reservation | Must not lose ACKed writes on single-AZ loss |
| Payment reconciliation log | Must reconcile every captured payment |

Build a plan specifying:

1. Target failure domain (process, node, AZ, region, operator error).
2. ACK policy and write/read consistency per data class.
3. Replica map per shard and AZ/region.
4. RPO and RTO per dataset.
5. Durable external ACK ledger outside the tested failure domain.
6. Immutable workload with unique IDs and payload digests.
7. Disruptive lab test steps and rollback procedure.
8. Authoritative post-failover source definition.
9. Reconciliation steps for `ACKED - RECOVERED` and `UNKNOWN` outcomes.
10. Fencing safeguards preventing split-brain when old owners return.
11. Recovery plan for caches/search indexes and outboxes.
12. Reporting template for measured RPO/RTO, outcomes, and limitations.

After completing the exercise, evaluate whether saying "RF=3 is configured" covers any substantial fraction of that plan.

## 42. Self-Check Questions

1. What is a failure domain? Are three replicas on three VMs in one AZ independent against AZ outages?
2. How do ACKed, applied, journaled, visible, and backed up differ?
3. Why is a process crash not equivalent to losing a full disk?
4. How does RPO differ from RTO and read freshness?
5. When can RPO=0 be claimed, and within what scope?
6. Why does RF=3 not inherently protect against region outages?
7. Does surviving quorum alone prove every ACKed write persisted durably?
8. Why is `R+W>N` insufficient to prove linearizability in every engine?
9. How can synchronous cross-region ACKs raise latency and lower availability?
10. Does a 10-second lagging async replica mean 10 seconds of data is already lost?
11. Why must the ACK ledger live outside the tested failure domain?
12. Do multi-client sequence numbers reflect global commit ordering?
13. Why must `UNKNOWN` writes be handled separately from `ACKED` writes?
14. During failover, how can reading from a stale secondary create false loss reports?
15. How does an unfenced old owner create split-brain?
16. Why does one replica holding a log entry fail to prove that entry committed?
17. How do you verify replica placement per shard?
18. Which different failure classes do replication and PITR protect against?
19. Why do multi-shard backups require transaction-consistent boundaries?
20. When restoring Orders to an earlier point after payment capture occurred, how should you reconcile?
21. Which failure classes should test MongoDB `w:1` vs. `w:"majority"`?
22. How do Cassandra RF/CL/replica placement affect read/write survival after AZ loss?
23. Why might DynamoDB cross-region replication expose different contracts?
24. Why is Redis `WAIT` not an automatic RPO=0 guarantee?
25. When a search projection is lost, which sources rebuild it?
26. How should RPO count, time exposure, and business impact be reported together?
27. Should average replication lag represent every partition?
28. Which metrics warn of **RPO risk exposure** before an outage happens?
29. Does one successful drill prove zero future data loss?
30. Why define pass/fail criteria prior to fault injection?

## 43. Summary: Data Protection Must Be Proven by Failure Domain

In NoSQL, **replication is more than replica counts**, and **quorum is more than counting ACKs**. Whether data survives node, AZ, or region failures depends on **replica placement and independence, real commit/ACK boundaries, log durability, election/fencing conditions, replication progress, recovery source selection, and backups/PITR**.

A sound design-and-verification workflow summarizes cleanly:

~~~text
1. Identify business data and sources of truth.
2. Classify target failure domains to survive.
3. Choose RPO/RTO and exact ACK boundaries.
4. Map placement per partition/shard.
5. Define quorum, durable logs, and replication semantics.
6. Record immutable IDs + external ACK ledger.
7. Inject controlled faults in a test environment.
8. Recover per protocol and fence old owners.
9. Reconcile ACKed writes against authoritative recovered state.
10. Report missing, unknown, lag, RPO/RTO, and business impact.
11. Re-drill after topology, config, or version changes.
~~~

Conclusions should never stop at "the cluster failed over cleanly." A meaningful finding states: **"Under failure domain X, write acknowledgment Y, placement Z, and recovery procedure R, whether every ACKed event ID survived; if any vanished, precisely what was lost, across how long a window, why, and which assumptions bound the result."**

Asking and verifying with hard evidence is what turns **hoping replication protects your data** into **verifying exact data-loss exposure when a failure domain fails**.
