# Adding or Replacing Replicas Under Live Load

A NoSQL cluster handling thousands of requests per second cannot arbitrarily stop the entire system just to add a disk, upgrade a machine, or replace a failed replica. Yet **bringing a new replica into a cluster while data is actively changing** is also not as simple as copying a data directory and letting the new node receive traffic.

While copying 500 GiB of baseline data in the background, the application may keep creating orders, updating inventory, deleting login sessions, and changing access permissions. The new replica must acquire **a consistent initial state** and **every valid change that occurs during synchronization**, while existing replicas retain enough resources and quorum to serve production.

If the process is done wrong, problems can emerge:

- The new replica reads missing, stale, or inconsistent-point-in-time data.
- Logs needed for replay are purged before the copy finishes.
- Background synchronization overloads disk/network, raising p99 latency for live requests.
- Adding a voting member too early shifts the majority and reduces availability.
- Replacing an old replica with an incomplete replica temporarily removes the cluster's fault recovery margin.
- An old node returning after a partition still believes it has write authority.
- Deletes/tombstones or incomplete transactions are reconstructed incorrectly.

This lesson in the **Replication and Quorums** chapter, **NoSQL Databases** module, explains the **online replica addition / replacement** workflow, safe design under live load, and how to verify readiness before promoting a node into service. It starts with a general model and then connects to MongoDB replica sets, Cassandra, Redis, and managed NoSQL services.

> **Core principle:** a new replica only counts toward protecting the system once it has **sufficiently accurate data, sufficiently current progress, appropriate durability state, and a safely published role**. A process starting up successfully does not satisfy those four conditions.

---

## 1. Three Situations Easily Confused

### 1.1. Adding a Replica to Increase Protection

The cluster currently has three data-bearing replicas A, B, and C. We want to add D to expand read capacity or prepare for a relocation.

```text
Before: A  B  C
After:  A  B  C  D
```

Questions: Where does D copy from? When can it serve reads? Should D be a voter? Does changing the voter count alter the majority?

### 1.2. Replacing a Failed Replica

The cluster has A, B, and C; C dies or its disk fails. We provision D to take over C's data role.

```text
Before failure: A  B  C
After failure:  A  B  X
Recovery:       A  B  D
```

Questions: Might C come back? Must the old identity/logical slot be preserved? Can D get complete data from A/B? While D has not caught up yet, do A/B still maintain quorum?

### 1.3. Migrating a Replica While the Old Node Is Still Alive

We want to replace hardware, move across AZs, or upgrade the OS:

```text
Step 1: A  B  C
Step 2: A  B  C  D (D is bootstrapping)
Step 3: A  B  C  D (D catches up and is activated)
Step 4: A  B     D (C leaves safely)
```

This can be **safer than direct replacement** because redundancy is maintained for most of the window. However, the cluster and engine must support valid membership addition/removal; never alter membership manually via file edits.

### 1.4. Distinguishing Adding a Replica from Adding a Shard

| Operation | Purpose | Data on the New Node |
| --- | --- | --- |
| **Add replica** | Add a copy of an existing shard/partition | Another copy of existing data |
| **Replace replica** | Restore replica count after failure or relocate | Data owned by the old replica |
| **Add shard** | Expand capacity and distribute data by partitions | A subset of data moved from other shards |
| **Rebalance** | Even out data/load across nodes | Shards/partitions moved per placement |
| **Restore from backup** | Restore state from a historical copy | State at the chosen snapshot/point-in-time |

A cluster may run several operations together, yet **quorum guarantees, source data, and load-shifting rates** must be assessed separately.

---

## 2. Why Online Bootstrapping Is Harder Than Copying Static Files

Suppose at time T0, key `order:17` has state `PENDING`. While replica D is copying, the application changes it to `PAID`, then `REFUNDED`.

```text
Time ->
T0                  T1                    T2                 T3
|-------------------|---------------------|------------------|
Snapshot begins      order=PAID            order=REFUNDED     Copy finishes

Source A keeps receiving writes continuously
New replica D keeps reading baseline data
```

If you merely copy files folder by folder while the engine is writing:

- One file may reflect state before a transaction.
- Another file may reflect state after the transaction.
- Metadata and indexes no longer correspond to the same point in time.
- An update or a delete can be missed.
- There is no way to verify which commit point D represents.

The general solution is a **consistent snapshot + changes generated after the snapshot**.

```text
Serving source:
   [ Data at point S ] [ Log of changes S+1 ... present ]
          |                          |
          v                          v
     Copy snapshot             Replay / catch-up
          |                          |
          +----------> Replica D <---+
                           |
                           v
                    Verify readiness
                           |
                           v
                     Allow serving
```

Engines use distinct initial sync mechanisms, SSTable streaming, Raft logs, oplogs, changelogs, or snapshot protocols. **Never apply one product's copy algorithm verbatim to another product.**

---

## 3. Invariants That Must Hold Throughout the Process

Whether using MongoDB or Cassandra, operators must define clearly what cannot be broken.

### 3.1. Data Safety

- Replica D must not expose a state missing committed writes required by the read policy.
- No invalid state that never existed as a valid snapshot may appear from mixing files across points in time.
- Tombstones, versions, transaction metadata, and indexes must match the data.
- Writes from an old leader lacking authority must not be accepted.
- A write acknowledged under durability contracts must not be lost due to unsafe membership transitions.

### 3.2. Quorum Safety

- Membership must change strictly via the engine's protocol.
- Do not lose quorum during the transition under the chosen fault model.
- A member still copying data must not automatically be counted as a complete data replica.
- Election voting and data durability must not be conflated.
- Never allow two sets of nodes to simultaneously commit conflicting histories.

### 3.3. Business Safety

Accurately replicating business-corrupted data **does not make that data valid**.

For example, the invariant `availableStock >= 0` must continue to be guarded by atomic conditional writes or suitable transactions while replicas move. Adding D does not automatically fix existing races or duplicate payments.

### 3.4. User SLOs

During bootstrapping:

- Existing APIs must keep meeting latency/error SLOs.
- Disk headroom must not be exhausted, which would fail production writes.
- Background tasks may be throttled or paused if SLOs degrade.
- There must be a way to roll back/pause without corrupting serving data.

**Finishing a bootstrap faster has no value if it causes a prolonged production outage.**

---

## 4. Checking Cluster Health Before Adding or Replacing

Do not start from an `add node` command. Record a **baseline** first:

| Area | What to Record |
| --- | --- |
| Topology | Shards/replicas, regions, AZs, racks, hosts, roles, voters |
| Quorum | Current majority or read/write quorum per protocol |
| Health | Whether nodes are healthy; whether elections/recoveries are underway |
| Replication | Lag, oplog/log retention, secondary progress |
| Resources | CPU, RAM, free disk, IOPS, network bandwidth |
| Workload | Write rate, delta bytes/s, read rate, hot partitions |
| SLOs | p50/p95/p99, error rate, transaction aborts |
| Backups | Latest backup, restore capability, RPO/RTO |
| Data | Actual size, index count, tombstones, compaction backlog |
| Versions | Database version, storage format, compatibility |
| Security | TLS, credentials, encryption keys, authorization |
| Dependencies | DNS, service discovery, client routing, load balancers |

### 4.1. Conditions Where You Should Not Proceed Yet

Examples of signals requiring review before starting:

- The cluster already lacks quorum or has an unstable leader.
- Another replica already lost data or has severe replication lag.
- Oplog/change retention is too short relative to expected copy duration.
- Donor disk is nearly full or experiencing compaction/write stalls.
- Another major maintenance job is running on the same shard/AZ.
- No viable backup/restore path exists.
- It is unclear how to handle the old node if it returns.

These signals are **not an exhaustive failure list for every product**; they are risks to address in the change plan.

### 4.2. Picking Timing and Load Caps

When possible, choose a stable load window. However, "nighttime" is not automatically low load: batch ETL, compaction, backups, and TTL cleanup jobs may peak then.

Rely on **historical metrics and load forecasts**, not the wall clock.

---

## 5. Safe Lifecycle of a New Replica

A general state flow can be illustrated as follows:

```mermaid
flowchart TD
    A[PROVISIONED - create host/volume safely] --> B[INITIALIZING - verify version and membership]
    B --> C[SNAPSHOTTING - copy baseline data]
    C --> D[CATCHING_UP - replay logs/deltas]
    D --> E{Readiness conditions met?}
    E -->|Not yet| D
    E -->|Yes| F[READY_NON_SERVING - verify, no live traffic yet]
    F --> G[SERVING_READS if policy allows]
    G --> H[VOTING_OR_WRITE_ELIGIBLE if protocol allows]
    H --> I[HEALTHY - redundancy restored]
    C --> J[FAILED / ABORTED]
    D --> J
    E -->|Cannot complete| J
```

**State names are a training model**, not a unified API across databases. An engine may transition roles automatically and not manually separate "serving reads" from "voting"; in that case, follow the product's lifecycle.

### 5.1. Provisioning

- Choose AZ/rack/host matching failure-domain placement.
- Reserve sufficient disk for data, indexes, logs, compaction, and growth.
- Choose instance types and storage meeting required IOPS.
- Configure networking, TLS, DNS, secrets, and clock/time sync if required by the engine.
- Install compatible versions and avoid unsupported storage format changes.
- Ensure no unknown leftover data exists on the volume used for bootstrapping.

### 5.2. Snapshot

Copy the baseline dataset at a consistent boundary and establish the corresponding log position. This may involve transferring metadata, files, indexes, shard snapshots, or streaming data.

### 5.3. Catch-up

Replay mutations occurring after the snapshot in the order and semantics required by the engine.

### 5.4. Verify

Inspect progress, checksum errors, transaction states, queryability, and engine-declared readiness conditions.

### 5.5. Activate

Only after meeting all requirements should D join read roles, elections, write routing, or serve as a bootstrap source for other nodes.

---

## 6. Snapshots and Log Positions Must Align Precisely

Dangerous pattern:

```text
1. Start copying data.
2. Only after copying finishes, ask "where is the log offset right now?".
3. Replay from that offset.
```

This pattern creates a **gap**: changes occurring *during the copy* may exist neither in D's snapshot nor in the replayed log slice.

### 6.1. A Consistent Cut Is Required

Conceptually safe mechanism:

```text
At source:
  Establish snapshot state S at log position L
  Ensure changes after L remain accessible

At target:
  Install snapshot S
  Replay changes after L respecting ordering and transaction semantics
  Continue until current enough to activate
```

**Never build a production procedure solely from this diagram.** Engines may use epochs, terms, partition log offsets, oplog timestamps, snapshot metadata, and specialized protocols to prevent missing or duplicating changes.

### 6.2. Why Must Tombstones Be Preserved Too?

Suppose key A exists in the snapshot, then gets deleted while D is copying.

```text
Snapshot S: A = ACTIVE
Log after S: DELETE A
```

Copying only the snapshot without replaying the delete lets D **resurrect A** when queried. For a revoked account or canceled order, this bug can be severe.

In LSM-based storage, tombstones and retention also interact with compaction, repair, and long-offline replicas. Do not purge deletion metadata too early before replicas needing that delete receive it.

### 6.3. Multi-Change Transactions

If the source commits a transaction consisting of:

```text
UPDATE wallet-A: -100
UPDATE wallet-B: +100
INSERT ledger-entry
```

The new replica must never expose a snapshot containing only two of the three changes of a committed transaction. Snapshot/log protocols must respect **commit/transaction boundaries** per the engine.

### 6.4. Replay Can Repeat Entries

When networks reconnect, some entries may be resent or replayed. The engine must apply appropriate log sequences/terms/idempotency so it **never applies one logical mutation twice**.

Replication cannot be replaced by an application loop blindly re-running `$inc` or `DECR`.

---

## 7. Catch-Up Checkpoints and "Current Enough" Criteria

A new replica does not necessarily need **zero lag at every nanosecond** before being allowed to serve reads at any consistency level. Requirements depend on the API and role.

However, if D will become a **voting leader candidate** or participate in acknowledging critical writes, it must satisfy the **freshness criteria required by the protocol**.

### 7.1. Progress Checkpoints

| Checkpoint | Meaning |
| --- | --- |
| `snapshotPoint` | Logical state of baseline data |
| `copiedBytes` | Amount of baseline data transferred |
| `sourceCommittedPosition` | Committed position confirmed at the source |
| `replicaAppliedPosition` | Mutation position applied on D |
| `replicaDurablePosition` | Log/data position persisted durably on D |
| `replicationLag` | Time/offset gap remaining to close |
| `readinessState` | Whether the engine permits D to serve a given role |

These are **conceptual field names**; actual metrics depend on MongoDB, Cassandra, Redis, or the managed service.

### 7.2. Applied Differs from Durable

D may apply a mutation in memory before durable sync. When assessing whether D protects against source loss, check its log/journal durability policy.

**Timestamp lag alone is not proof of durability.**

### 7.3. Read Readiness Differs from Write/Election Readiness

A relatively current replica might serve **eventual reads** within a documented staleness bound while still ineligible to lead or serve linearizable reads.

Never route full traffic to D simply because a health endpoint returns `200 OK`.

---

## 8. Catch-Up Speed: Why Fast Copying Can Still Fail to Finish

While synchronizing baseline data, the source keeps generating writes. Let:

- \(B(t)\): mutation backlog needing replay at time \(t\).
- \(\lambda\): rate of new incoming data changes (bytes/s or entries/s).
- \(\mu\): rate at which D can replay mutations.
- \(B_0\): initial backlog when catch-up starts.

In a simple model with roughly steady \(\lambda\) and \(\mu\):

\[
B(t) \approx \max\{0,\ B_0 + (\lambda-\mu)t\}.
\]

If:

\[
\mu \le \lambda,
\]

the backlog **cannot shrink sustainably** merely by continuing replay at the current rate.

If \(\mu > \lambda\), approximate catch-up time is:

\[
T_{\text{catch-up}} \approx \frac{B_0}{\mu-\lambda}.
\]

These formulas are **approximate capacity models**, omitting compression, transactions, partition hotspots, retries, index builds, network caps, and time-varying traffic.

### 8.1. Example Calculation on a Hypothetical Workload

Suppose initial backlog is 60 GiB, the new replica replays effectively at 90 MiB/s, while the cluster generates 70 MiB/s of new mutations.

Net backlog reduction rate is only:

\[
90 - 70 = 20 \text{ MiB/s}.
\]

Thus even though "replay throughput = 90 MiB/s" sounds high, the backlog shrinks **much more slowly** than the gross replay rate.

If incoming load rises to 95 MiB/s, the backlog can **grow instead of shrink**.

### 8.2. Track Both Generation Rate and Drain Rate

Observe:

```text
New mutations -> Replication backlog -> Apply on new replica
       λ                                    μ
```

Showing only rising `copiedBytes` does not tell you whether D is closing in on current state.

### 8.3. Hot Partitions Can Create Bottlenecks

Some engines must replay mutations in order per partition/key for correctness. Even with spare network bandwidth, a single hot partition can cap apply speed.

Measure **per-shard/per-partition lag**, not only cluster-wide average lag.

---

## 9. Log Retention Windows Can Fail Initial Sync

Suppose the source keeps change logs only for a few hours. If initial snapshot copy exceeds that duration, the earliest entries right after the snapshot may already be purged.

```text
T0: Snapshot begins, requires logs from L0
T1: Copy slows due to disk/network saturation
T2: Oplog/commit log retention no longer holds entry L0
T3: Copy finishes
T4: Cannot replay completely from L0
```

At that point the new replica **has no safe path to catch up** using remaining logs alone. The engine may need to **restart initial sync**, execute a product-specific rebuild, or error out.

### 9.1. Planning the Retention Window

A preliminary check:

\[
T_{\text{log retention}}
>
T_{\text{snapshot copy}}
+
T_{\text{catch-up}}
+
T_{\text{buffer safety}}
\]

`buffer safety` must account for traffic spikes, retries, network instability, and observation time. This is a planning condition, not a substitute for engine engineering rules.

Some engines do not manage logs by a "fixed number of hours"; retention may depend on size, segments, pressure, or other policies. Use **actual observed log retention**, not guesses from a single config file.

### 9.2. Adding a Replica Can Increase Log Pressure

A new or lagging replica may force the system to retain logs longer or turn log retention into a limiting factor. If log size hits disk limits, production writes can be impacted.

Monitor **log disk usage, log growth rate, and actual retention window** throughout bootstrapping.

---

## 10. Choosing a Donor/Source for Synchronization

A replica typically pulls data from a healthy node holding complete data that can serve streaming without exhausting resources.

### 10.1. Donor Selection Criteria

- Holds valid data/snapshots and suitable log positions.
- Does not suffer unacceptable replication lag.
- Has spare CPU, disk I/O, and bandwidth.
- Is not overloaded by foreground requests.
- Has suitable network locality; avoids unnecessary WAN traffic.
- Runs a compatible version and data format.
- Is permitted by the engine as a sync source.

### 10.2. Do Not Pick a Donor Just Because It Is "Nearby"

A donor in the same AZ may have lower network latency, yet if it is also the primary serving hot writes, initial sync load can degrade application p99.

Sometimes picking a healthy secondary as the bootstrap source is preferable; sometimes the engine selects automatically and does not allow manual choice. **Always follow the product's sync-source selection mechanism.**

### 10.3. Donor Failure Mid-Copy

Understand whether the engine can:

- Switch to another donor and resume from a checkpoint.
- Restart part or all of initial sync.
- Wait for the donor to return.
- Report an error requiring recovery steps.

Never manually copy remaining files from a different node without consistent metadata: two sources may sit at different points in time and histories.

---

## 11. Bootstrapping Is Background Load Competing Directly with Production

Adding a replica consumes:

- **Read I/O at the donor:** scanning baseline data, indexes, metadata.
- **Network:** transferring snapshots and deltas.
- **Write I/O at the target:** writing files, WAL, indexes, compaction.
- **CPU:** compression, checksums, serialization, replay.
- **RAM:** buffers, caching, sorting, compaction.
- **Quorum/metadata overhead:** membership transitions and progress tracking.

Resource contention diagram:

```text
Foreground production queries -----+
                                   |
Bootstrap snapshot reads ----------+--> Donor disk I/O
                                   |
Background compaction -------------+

New mutations ---------------------+
                                   +--> Network + Replica D apply
Snapshot transfer -----------------+
```

### 11.1. Bootstrapping Can Trigger Write Stalls

In LSM storage, initial sync or file streaming can spike I/O, trigger compaction, and compete with flushes. When flush throughput falls behind foreground writes, the system can suffer **write stalls** or latency spikes.

In B-tree/cache-oriented engines, heavy reads can also induce cache churn and disk I/O.

**No storage engine copies data for free.**

### 11.2. Sizing Concurrency to Your Budget

Avoid running initial sync for multiple replicas in the same shard/AZ concurrently when cluster headroom is tight.

You can bound:

- Number of concurrently bootstrapping replicas.
- Number of parallel streams.
- Replication/copy bandwidth.
- Concurrent I/O operations.
- Index rebuild/compaction rates where supported.
- Which donor sources are used.
- Scheduling relative to other batch jobs.

Tuning parameter names **vary by engine and version**; do not assume a universal `bootstrapRateLimit` flag across every NoSQL database.

---

## 12. Rate Limiting and Conditional Backpressure

Static throttling (e.g., capping transfers at X MiB/s) can help, yet a system with shifting load benefits from SLO-reactive controls.

### 12.1. A Conceptual Controller

```text
If production p99 exceeds threshold:
    reduce snapshot transfer rate
If write concern errors rise:
    pause membership changes / cut background load
If donor disk utilization gets too high:
    reduce stream concurrency
If SLOs are healthy with ample headroom:
    increase bootstrap rate cautiously
If log retention approaches exhaustion:
    re-evaluate the bootstrap plan instead of running blindly
```

This is **operational policy pseudocode**, not safe automation to execute directly.

### 12.2. Avoiding Unstable Control Loops

Aggressively raising or lowering rates every second based on a noisy metric causes oscillating load. Include:

- Suitable observation intervals.
- Hysteresis (different step-up and step-down thresholds).
- Rate-of-change caps.
- Cooldown periods after a decision.
- Emergency stop thresholds.
- Timestamped decision logging.

### 12.3. Do Not Sacrifice Ability to Catch Up

Throttling snapshot speed too low can prevent finishing before needed replay logs age out. Balance **foreground SLOs** against **log retention and completion probability**.

If both cannot be satisfied simultaneously, **scale resources, safely expand retention, switch donors, or reschedule**, rather than pushing a doomed sync.

---

## 13. Planning Storage and Network Capacity Upfront

A rough target capacity estimate:

\[
D_{\text{required}}
\approx
D_{\text{live data}}
+
D_{\text{index}}
+
D_{\text{log}}
+
D_{\text{temporary}}
+
D_{\text{future headroom}}.
\]

Never provision merely the exact logical dataset size. Engines may require temp files, index builds, SSTable compaction space, or space holding multiple versions concurrently.

### 13.1. Minimum Copy Time by Bandwidth

To transfer 1 TiB at 100 MiB/s effective throughput:

\[
T_{\text{minimum}}
\approx
\frac{1{,}048{,}576\ \text{MiB}}{100\ \text{MiB/s}}
\approx 2.91\ \text{hours}.
\]

This is a **theoretical baseline-data estimate**, omitting:

- Network overhead and throttling.
- Disk read/write contention.
- Compression/decompression, checksums, and retries.
- Index creation/validation.
- Log deltas generated during the copy.
- Compaction or non-sequential scans.

If retention does not cover this duration plus catch-up and a safety margin, change the plan.

### 13.2. Capacity After Losing a Node

While replacing C, only A/B serve the workload. After one node fails, each surviving node absorbs higher read/replication load.

Even with quorum intact, lacking CPU/IO/network headroom leaves the cluster **protocol-available yet missing real SLOs**.

---

## 14. Adding Voting Members: Membership Changes Can Alter Majority

Suppose a consensus-style replica set has 3 voters:

\[
N=3,\quad Q=\lfloor 3/2\rfloor+1=2.
\]

If you add a fourth voter:

\[
N=4,\quad Q=\lfloor 4/2\rfloor+1=3.
\]

In the simple majority model, **going from 3 to 4 voters raises the majority from 2 to 3**. If the new node is still slow, unavailable, or ineligible, prematurely changing voting membership reduces fault headroom.

### 14.1. Add as a Non-Voting Data Replica First

A strategy on engines that support it:

```text
Phase 1:
  A voter
  B voter
  C voter
  D non-voting / non-electable, running initial sync

Phase 2:
  D catches up, reaches readiness, verified

Phase 3:
  Update D's membership/role safely per protocol
```

This gets data onto D before D participates in quorums or elections. However, **not every engine supports non-voting data members**, and even where supported, role transitions must obey product config limits.

### 14.2. Membership Reconfiguration Must Preserve Safety Between Old and New Configs

A dangerous bug:

```text
Old group believes config C_old.
New group believes config C_new.
Two distinct groups both believe they hold a majority.
```

Consensus protocols use safe membership transitions, such as joint consensus or dedicated single-step reconfiguration protocols, to prevent split majorities.

**Never perform membership changes by editing config files independently on each node** when the database provides a reconfiguration API.

### 14.3. Election Quorum Differs from Data Replicas

A witness/arbiter can hold a vote without storing application data. Therefore:

- Adding a witness can affect election availability.
- It **does not create a new data replica** you can restore from.
- It does not replace syncing snapshots, indexes, and logs.
- Durability risk must be evaluated by **data-bearing members** and the engine's write concern/commit semantics.

---

## 15. Distinguishing Adding a Replica from Replacing a Completely Lost Replica

### 15.1. Adding While the Cluster Has Full 3/3

```text
A  B  C (healthy)
       |
       +----> D bootstrapping
```

Usually you can keep A/B/C redundancy intact while D copies, provided membership operations and background load do not overload the cluster.

### 15.2. Replacing While the Cluster Has Only 2/3

```text
A  B  X(C dead)
      |
      +----> D bootstrapping
```

The cluster is in a **degraded fault-tolerance state**. Losing A or B next can deprive the system of quorum. Creating D is therefore both more urgent and **riskier**, because the donor is also one of the surviving members needed for live traffic.

You may need to:

- Shed unnecessary background jobs.
- Prioritize restoring data redundancy.
- Throttle bootstrap concurrency so A/B stay responsive.
- Avoid concurrent upgrades.
- Monitor write concerns and failovers closely.

### 15.3. When Quorum Is Already Lost for Writes

Never arbitrarily "force a node to become primary" or "write to an old disk" just to end downtime. Doing so can violate commit history.

Use the engine's **official disaster recovery / quorum-loss recovery procedure**, including steps to verify durable data, establish new authority, assess potentially lost writes, and guard against split brain.

---

## 16. Old Nodes Returning: Handling Identity and Fencing

Suppose C loses network connectivity, operators assume C is dead, and stand up D to replace C. Later C reappears.

```text
A ---- B ---- D (active cluster)
       |
       +---- C reappears after partition
```

Two issues:

1. C may carry **stale state** and no longer be a valid member.
2. If C can still accept writes or clients route to it as the old primary, **split brain** can occur.

### 16.1. Node Identity Is Not Just a Hostname

Depending on the database, identity can include:

- Replica set member ID or host membership.
- Node ID, host ID, token ownership.
- Raft member ID, term, and log history.
- Cluster ID and data directory metadata.
- Epoch or lease/fencing token.

**Never randomly reuse an old node's identity or data directory.** Systems may require formal replace procedures to avoid duplicate identities or conflicting token ranges.

### 16.2. Fencing

*Fencing* ensures an old entity **can no longer execute valid writes** once leadership/ownership transfers.

Examples:

- Leader term/epoch increments; writes from older terms are rejected.
- Quorum elections prevent an old leader from committing.
- Storage/client routing points only to the newly authorized source.
- Ownership leases or tokens are strictly validated.

Merely "shutting down old client apps" is insufficient if the old node can still accept writes from another path.

### 16.3. When Must You Wipe/Reseed?

If an old node holds diverged data or invalid membership metadata, the engine may require it to **rejoin as a fresh member** after clearing invalid state and bootstrapping anew.

Never wipe a production volume merely because you see high `lag`; consult product runbooks first and protect backups/unconfirmed writes.

---

## 17. When to Let the New Replica Serve Reads

A replica undergoing initial sync **is not automatically fit for reads**. It may lack required data, indexes, or versions.

### 17.1. Three Read Types Have Different Needs

| Read Path | Usually Required Conditions |
| --- | --- |
| **Eventual read** | Replica in valid serving state, staleness bounded per contract |
| **Read-your-writes** | Already reflects the client/session's write or routed to an appropriate source |
| **Linearizable/snapshot read** | Uses engine-supported APIs and guarantees; never simply "nearest node" |

Never let a load balancer send traffic to D **just because the database port is open**.

### 17.2. Ramping Read Traffic Safely

A gradual traffic shift might step through:

```text
0% read traffic -> D
1% canary reads -> D
10% -> D
25% -> D
50% -> D
```

Percentages are an **illustrative rollout strategy**, not a universal rule.

At each step monitor:

- Error rate and timeouts.
- p95/p99 latency.
- Read concern/freshness SLOs.
- Cache warm-up and disk I/O.
- Replication lag.
- Impact on remaining replicas.

If the engine or topology does not support per-replica canary weighting, use equivalent supported readiness/routing controls.

### 17.3. Query Indexes Must Be Ready

A new replica may need to build/copy indexes. Before indexes are ready, ordinary queries can degrade into expensive full scans.

Check **index definitions, build progress, and query readiness** rather than only counting documents before shifting reads.

---

## 18. Order of Removing the Old Replica After D Is Ready

A conceptually safe migration sequence:

1. Ensure D finished bootstrapping and caught up.
2. Verify D satisfies the target role.
3. Shift read traffic as appropriate.
4. Confirm membership/quorum stays intact when C leaves.
5. **Drain** active sessions/connections on C per engine rules.
6. If C is leader, perform a controlled **leadership transfer/step-down**.
7. Remove C via the official reconfiguration mechanism.
8. Confirm target topology and cluster health.
9. Revoke old credentials/routes and log the change.
10. Retire/clean old volumes per policy only after recovery is clearly unnecessary.

Not every engine supports the same `add-before-remove` order, especially with voter limits or token ownership rules. Some require a **replace** workflow rather than **add then remove**.

### 18.1. Rolling Upgrades Do Not Replace Everything at Once

Updating one node, waiting for health/catch-up, and then moving to the next preserves redundancy. Replacing nodes back-to-back before earlier ones catch up shrinks the pool of truly current replicas.

### 18.2. Rebalancing Can Shift Failure Domains

When D joins, shard placement may move. Verify the end state **still distributes replicas across target failure domains**. Adding a node in another AZ does not guarantee AZ fault tolerance if one shard still keeps two replicas in the same AZ.

---

## 19. MongoDB: Adding a Secondary While a Replica Set Accepts Writes

A MongoDB replica set uses a **primary**, **secondaries**, oplog/initial sync, and elections. You can add a new secondary to sync data and then adjust roles where allowed.

> **Practice only on a test replica set.** Never run membership commands in production without a change plan, quorum checks, and a runbook. Exact commands and constraints depend on your MongoDB version.

### 19.1. Inspecting State Before Changes

In `mongosh`:

```javascript
const status = rs.status();

printjson({
  set: status.set,
  members: status.members.map(member => ({
    name: member.name,
    stateStr: member.stateStr,
    health: member.health,
    optimeDate: member.optimeDate
  }))
});
```

Inspect membership configuration:

```javascript
const conf = rs.conf();

printjson(
  conf.members.map(m => ({
    id: m._id,
    host: m.host,
    votes: m.votes,
    priority: m.priority
  }))
);
```

Purpose: record member counts, voters, roles, and health before touching anything. `rs.status()` fields vary by version; never assume a missing field proves a node failed without checking further.

### 19.2. Introducing the New Node with a Conservative Role

Suppose we have a clean lab host:

```text
mongo-d.example.test:27017
```

This host must start `mongod` with the matching replica set name, networking/auth/TLS, disk, and compatible version before being added.

One approach in supported environments is adding the member initially as **non-voting, non-electable**:

```javascript
rs.add({
  host: "mongo-d.example.test:27017",
  votes: 0,
  priority: 0
});
```

Idea: let D sync data **without altering voting membership count** initially. MongoDB enforces specific rules around non-voting members, write concerns, reconfigurations, and versions; consult official docs for your exact version before applying.

### 19.3. Tracking Initial Sync and Replication

```javascript
const s = rs.status();

for (const member of s.members) {
  print(
    member.name,
    member.stateStr,
    member.health,
    member.optimeDate
  );
}
```

Combine multiple signals rather than reading one status line:

- Whether initial sync is running or failing.
- Progress and errors in server logs.
- Whether the oplog retention window stays wide enough.
- Replication lag and optime advancement.
- Disk, CPU, network, and query latency.
- Write concern or connection errors.
- Whether the node reached valid secondary state.

### 19.4. Do Not Promote D Just Because `rs.add` Succeeded

`rs.add` returning success does not mean D holds complete data. Initial sync takes time.

If D is meant to vote/run in elections eventually, adjust votes/roles via a **version-appropriate safe reconfiguration procedure** after D qualifies. This lesson omits a generic `rs.reconfig` snippet to avoid encouraging unsafe majority changes under live load.

### 19.5. Replacing a Failed Secondary

If C is lost, a plan may include:

1. Confirm C truly cannot recover or must be replaced.
2. Verify A/B remain healthy enough to serve with valid data.
3. Provision D in the right failure domain.
4. Use MongoDB membership add/remove mechanisms cleanly to avoid conflicting membership.
5. Wait for D initial sync and catch-up.
6. Verify quorum and write concern under the final configuration.

**Never allow clients to treat two nodes as primary simultaneously just because an old node might return after a partition.**

### 19.6. Fixing an Undersized Oplog Window

If the source mutates too fast, initial sync may outrun the oplog window. Evaluate oplog capacity, mutation rate, donor load, and copy duration using the tools supported by your running version.

Never enlarge oplog retention blindly without checking disk headroom: larger retention consumes storage and impacts operations.

---

## 20. Cassandra: Bootstrapping, Streaming Data, and Replacing Nodes

Cassandra differs from MongoDB by organizing replication around token ranges, datacenters/racks, and consistency levels. Adding a node may trigger **bootstrapping/streaming** of the token ranges the new node owns.

### 20.1. Topology and RF

Example keyspace:

```sql
CREATE KEYSPACE IF NOT EXISTS live_replicas_lab
WITH replication = {
  'class': 'NetworkTopologyStrategy',
  'dc1': 3
};
```

Meaning: the keyspace uses RF3 in `dc1` per Cassandra's topology view. It does not mean every node stores the entire keyspace.

Before proceeding, confirm:

- Datacenter and rack labels reported by the snitch are accurate.
- The new node sits in the intended failure domain.
- Token ownership and vnode/placement counts match version rules.
- Source nodes have capacity to stream data.
- Keyspace replication strategy aligns with goals.

### 20.2. Basic Inspection Commands

On a properly configured Cassandra environment:

```text
nodetool status
nodetool netstats
```

`nodetool status` displays node states and ownership per version formatting. `nodetool netstats` shows active network/streaming transfers.

These commands are **observational only** and do not perform node replacement themselves.

### 20.3. Bootstrapping When Adding a Node

Concept:

```text
New node D starts with valid configuration
    |
    v
Cluster computes token/replica placement
    |
    v
Source nodes stream data ranges owned by D
    |
    v
D syncs mutations arriving during the transition
    |
    v
D becomes a serving cluster member per protocol
```

Cassandra also involves hints, streaming, repair, and tombstones. **Hinted handoff must not be treated as an infinite backup of every mutation**, especially if a node is offline past retention limits.

### 20.4. Replacing Differs from Ordinary Node Addition

Replacing a dead Cassandra node may require **node-replace mode** and handling identity/token ownership per version rules. Exact startup flags/commands vary by Cassandra release and config; follow your running version's runbook.

Never manually spin up D and copy C's host ID/tokens outside the protocol, as this can create ownership conflicts.

### 20.5. Consistency Levels When Replica Count Degrades

With RF3 and one failed replica, operations using `LOCAL_QUORUM` require the corresponding datacenter ACKs. If the two surviving replicas stay healthy, operations can continue per engine semantics.

However, if another surviving node slows or drops, writes/reads may fail for lack of replicas. While D is still bootstrapping and incomplete, never assume D counts toward proving quorum.

### 20.6. Post-Replacement Repair

Inspect range states, tombstones, any long-offline replicas, and repair schedules per version.

In particular, a stale node returning after a long absence risks **resurrecting deleted data** if tombstone retention and repair policies were breached.

---

## 21. Redis: Adding Replicas and Limits of Asynchronous Replication

Redis deployments may use primary–replica, Redis Sentinel, or Redis Cluster depending on architecture.

### 21.1. How Does a New Replica Sync?

A node configured as a replica connects to the primary and may perform full synchronization or partial resynchronization per Redis replication rules, backlog state, and replication IDs.

Conceptual view:

```text
Redis primary
      |
      +-- Existing replica B
      |
      +-- New replica D:
              connect -> sync -> catch up -> serve
```

### 21.2. Inspection Commands

In the Redis CLI:

```redis
INFO replication
INFO persistence
```

These help assess roles, replication offsets/links, and persistence state depending on version.

### 21.3. Changing Roles Cautiously

Redis supports configuring an instance as a replica of a primary, such as via `REPLICAOF` in supported versions. **Turning an instance already holding data into a replica can overwrite/replace its dataset**, so never run it casually on a server holding data you need to keep.

Illustration in a **clean lab environment**:

```redis
REPLICAOF 10.0.0.10 6379
```

This is not a copy-paste production command; addresses are illustrative. Authentication/TLS, roles, and real topology must be configured properly.

### 21.4. Sentinel Voting Is Not Data Replica Write Quorum

Sentinel manages monitoring and failover via its own quorum. Sentinel consensus to fail over **does not guarantee** data replicas already persisted the latest writes.

A primary can ACK a client before an asynchronous replica receives the mutation. If the primary fails in that gap, recent writes can be lost across failover.

### 21.5. Redis Cluster and Hash Slots

In Redis Cluster, data is partitioned across hash slots with primaries and replicas assigned per slot owner. Adding a replica to an existing primary differs from **migrating hash slots to another primary**.

When replacing or scaling, verify:

- Slot ownership.
- Master/replica mapping.
- Replica placement across hosts/AZs.
- Slot migration or resharding status, if active.
- Client redirection/routing.
- Replication lag and failover readiness metrics.

Never infer the whole cluster "has enough replicas" from total Redis process count alone; check **every slot group**.

---

## 22. Managed NoSQL: When the Provider Manages Replicas

DynamoDB and many managed NoSQL services may not expose a command to "add a single replica node" like MongoDB or Cassandra.

Instead, users typically:

- Enable multi-region replication features.
- Scale or adjust capacity/throughput.
- Add read/write regions supported by the service.
- Adjust routing and failover policies.
- Monitor feature sync/backfill status.
- Use backup/PITR within service boundaries.

### 22.1. Adding a Region Differs from Adding a Machine

Adding a region to a global table typically involves:

1. Initializing the regional replica or backfilling existing data.
2. Synchronizing changes occurring during backfill.
3. Tracking replication lag and resource health.
4. Adjusting application routing once ready.
5. Reviewing write conflicts and cross-region transaction semantics.

**Never assume local transactions automatically extend into cross-region transactions**; verify exact global table/replication modes and documented capabilities for your provider version.

### 22.2. "Managed" Does Not Eliminate Runbooks

Even when the provider handles physical node replacement, the application still needs to:

- Verify freshness of the new region.
- Avoid routing critical requests prematurely.
- Carry operation IDs/idempotency across timeouts.
- Track RPO/RTO and regional failover behavior.
- Test dependency failures such as DNS, IAM, and KMS.
- Manage cross-region data transfer/replication costs.

Never invent internal physical replica counts or AZ layouts unless officially documented by the service.

---

## 23. Multi-Region Bootstrapping: WAN Latency and Write Conflicts

Cross-region bootstrapping adds challenges:

- Higher latency and packet loss than intra-AZ or intra-region links.
- Cross-region data transfer costs.
- Data residency and compliance boundaries.
- Cross-region encryption and key management.
- DNS/app routing toward the new region.
- Write conflicts if both regions accept writes.
- Potential network partitions between writers.

### 23.1. Active-Passive

One region holds write authority; another receives replicas/DR copies.

```text
Region A: writes -> replication -> Region B standby
```

Pros: clearer write ordering. Cons: region B may lag, and failover requires strict fencing.

### 23.2. Active-Active

Both regions accept writes simultaneously:

```text
Region A writer <---- sync/merge ----> Region B writer
```

If both regions confirm assigning **the exact same single seat**, the system needs a single authority, escrow/reservation, or strong distributed protocol to avoid double booking.

**Eventual replication and conflict resolution never enforce hard invariants by themselves.**

### 23.3. Do Not Cut Over Write Traffic Just Because Backfill Finished

Confirm that:

- The new region caught up on required writes.
- Membership/authority transferred validly.
- The old region is fenced if single-writer semantics apply.
- Client routing is synchronized.
- Retries use stable operation IDs.
- Read-your-writes and consistency SLOs hold.
- Rollback/failback plans are ready.

---

## 24. Large Datasets: Logical vs. Physical Copying

Different synchronization strategies exist.

| Strategy | Core Idea | Key Caveats |
| --- | --- | --- |
| **Physical/file-level snapshot** | Copy SSTables/DB pages/valid snapshots | Compatibility, metadata, checksums, consistent cut |
| **Logical export/import** | Read records and insert at target | Rebuilds indexes differently; needs change capture and idempotency |
| **Streaming ranges** | Transfer partitions/token ranges needed by the node | Ownership/topology, source health, post-repair |
| **Log-only catch-up** | Replay WAL/oplog after snapshot | Log retention and sequencing |
| **Incremental snapshot** | Send deltas relative to a baseline | Must validate matching baseline |
| **Backup restore + roll forward** | Restore snapshot then replay continuous logs | RPO/log window and metadata consistency |

### 24.1. Never Mix Files from Incompatible Snapshots

Copying data files from time T1 and metadata from T2 rarely produces a valid state. Physical snapshots must be created/locked through database-supported mechanisms.

### 24.2. Indexes Are Part of Readiness

With logical imports, indexes often need rebuilding. If the new node takes read traffic before indexes finish building, queries degrade to full scans and breach SLOs.

### 24.3. Schema Changes During Bootstrapping

Applications may deploy new fields or index updates while copying runs. Ensure donor and new node share compatible schemas/storage formats and replay accepts new versions.

Avoid pairing incompatible schema changes with storage engine replacements in the same change window unless a dedicated migration plan covers both.

---

## 25. Verifying Data Once the New Node Catches Up

A replica may report `healthy` while data integrity still requires engine-level validation.

### 25.1. Verification Layers

1. **Membership:** D belongs to the right cluster, role, and placement.
2. **Progress:** D reached required log/commit positions.
3. **Durability:** D persists durably per policy without journal/storage errors.
4. **Metadata:** indexes, schemas, and shard/token ownership align.
5. **Consistency:** read behavior on D meets expected consistency levels.
6. **Data integrity:** checksums or product-supported validation/repair tools pass.
7. **Workload readiness:** latency and throughput on D satisfy SLOs.
8. **Fault readiness:** losing another node does not immediately violate availability goals.

### 25.2. Why Is Document Count Insufficient?

Two replicas may both hold 1 million documents while:

- One replica misses a critical update.
- One replica retains a deleted document.
- One replica has missing/broken indexes.
- One replica holds stale document versions.
- One replica lacks some committed transactions.

Equal document counts **never prove identical data and ordering**.

### 25.3. Checksums and Point-in-Time Comparisons

When comparing checksums/reconciling, compare at **the same logical watermark**. Comparing A at T1 against D at T2 under live writes naturally shows **legitimate differences**.

Use engine validation tools, watermarked snapshots, or consistent partition comparisons in test environments.

### 25.4. Do Not Run Heavy Full Scans Blindly in Production

Excessive validation drives heavy I/O, cache churn, and bootstrap delays. Choose suitable tools, rate limits, and windows.

---

## 26. Handling Failures During Replica Addition/Replacement

| Failure | Possible Meaning | Response |
| --- | --- | --- |
| Snapshot copy timeout | Network/donor/target unresponsive | Inspect metrics, cut concurrency, or switch source per protocol |
| Oplog/log window exhausted | Needed mutations aged out | Rebuild/restart initial sync per engine; adjust retention |
| D out of disk | Insufficient space for files/logs/temp | Expand capacity, stop safely before disk fills |
| Checksum mismatch | Corrupted data or transfer fault | Stop, locate clean source, use standard recovery/repair |
| Replication lag keeps growing | Apply throughput below change rate | Fix bottleneck, shed load, or scale target |
| Quorum lost | Membership/host/network failure | Do not force unbacked writes; follow quorum-loss runbook |
| Old node returns | Possibly stale or duplicate identity | Fence/replace/rejoin per protocol |
| Canary reads fail | D lacks freshness/indexes/query readiness | Pull D from read routing, investigate |
| Write concern timeout | Requested ACKs unmet | Reconcile outcome, idempotent retry |
| Failover during sync | Donor/leader changed | Let engine coordinate catch-up/restart on valid history |

### 26.1. Timeouts Do Not Prove an Operation Never Committed

For example, a client sends an `insert` and disconnects during failover. The database may have committed without the response reaching the client.

If the client immediately submits a new document under a fresh ID, business duplicates arise. Use **operation IDs, unique keys, and retry/reconciliation** per contract rather than simply raising timeouts.

### 26.2. Pause vs. Abort

- **Pause:** temporarily throttle/halt data transfer if supported, keeping state to resume.
- **Abort:** abandon the attempt and clean up state/metadata per protocol.
- **Rollback membership:** return to prior configuration via safe APIs; never restore raw config files manually.
- **Decommission:** formally remove an old node from the cluster via official procedures.

Never assume restarting a crashed process after an error automatically finishes mid-flight transitions safely.

---

## 27. Recommended Runbook: Adding a New Replica Under Load

This is a **template workflow** to adapt to your specific product/version.

### Phase A — Preparation

1. State the goal: read capacity, fault tolerance, AZ migration, or pre-upgrade.
2. Map real topology and failure domains.
3. Record quorum/voters/data replicas per shard.
4. Capture baseline SLOs, load, free disk, and replication lag.
5. Verify backup/restore paths.
6. Estimate copy time, delta rates, and retention windows.
7. Select donor and rate limits.
8. Prepare rollback plans and alert thresholds.

### Phase B — Initialization

1. Provision D in an independent target location.
2. Configure compatible version, networking, TLS, secrets, and volumes.
3. Keep D out of read routing/leader eligibility per protocol.
4. Add D using supported membership APIs.
5. Observe D starting initial sync.

### Phase C — Synchronization

1. Track snapshot bytes, log backlog, and errors.
2. Cap bootstrap concurrency to protect production SLOs.
3. Monitor donor disk/network and log retention.
4. Adjust throttles per plan if background load creates contention.
5. Block sensitive reads on D until fully eligible.

### Phase D — Verification

1. D finishes initial sync.
2. D catches up to required log positions.
3. Health, durability, and index readiness metrics meet requirements.
4. Validate consistency via standard tooling.
5. Run canary reads if permitted by product/role.
6. Verify quorum/placement of the target configuration.

### Phase E — Activation

1. Update roles/voting via safe reconfiguration.
2. Ramp read traffic gradually or per policy.
3. Check p95/p99, error rates, and freshness.
4. Verify practical fault tolerance after the change.
5. Record outcomes and update runbooks/asset inventory.

### Phase F — Post-Change Observation

1. Measure workload across a representative traffic period.
2. Check replication lag and write concerns.
3. Check disk headroom, compaction, and network.
4. Confirm no stale configs, routes, or backup targets remain.
5. Declare completion only after verifying original objectives.

---

## 28. Recommended Runbook: Replacing a Failed Replica

This is not a blind copy of the "add node" runbook because the cluster may already lack redundancy.

### 28.1. Classifying Scenarios

| Scenario | Primary Risk |
| --- | --- |
| Node C died, A/B healthy with quorum | Bootstrapping overloads the two surviving nodes |
| C merely partitioned and may return | Duplicate identity / stale writer |
| C suffered corruption | Never use C as a donor |
| Whole AZ down | D may temporarily land in the wrong failure domain |
| Quorum lost | Never force unbacked commit histories |
| Oplog/log retention too short | Cannot catch up incrementally via logs |
| C holds unique un-ACKed data | Requires separate forensics/recovery; never wipe casually |

### 28.2. Suggested Sequence

1. Identify whether the fault is node, disk, network, or control plane.
2. Inspect remaining **quorum and data state**.
3. Decide whether to recover or replace C per runbook.
4. Fence C or confirm it can no longer accept writes if needed.
5. Provision D with valid identity/metadata per protocol.
6. Bootstrap from a healthy donor under strict rate limits.
7. Monitor quorum-loss exposure throughout the replacement window.
8. Wait for catch-up, verify readiness, and transition membership.
9. Restore target placement and redundancy.
10. Verify business invariants, retry outcomes, and client state after failover.

**When a failure already erased one-third of redundancy, protecting the surviving two-thirds takes priority** over maximizing copy speed at all costs.

---

## 29. Controlled Fault-Injection Tests in Safe Environments

### 29.1. Donor Failure Mid-Snapshot

- D is 60% through copying data.
- Disconnect the donor.
- Does the cluster pick a new source?
- Does recovery resume at the right watermark/log?
- Can mixed data from two snapshots occur?
- Is D exposed to read routing prematurely?

### 29.2. Leader Failure Mid-Catch-Up

- D is replaying logs.
- Leadership moves to a new node.
- Does D rebase/replay properly against the new term/history?
- Do contract-committed writes remain intact?
- Do client retries create duplicate business operations?

### 29.3. Exceeding Oplog Retention

- Generate write rates higher than forecast.
- Throttle/delay copying in the test lab.
- Confirm the engine detects missing logs and **refuses to publish incomplete data**.
- Measure sync restart duration and recovery behavior.

### 29.4. Losing Another Replica During Replacement

- C is already down, D is bootstrapping, only A/B run.
- Inject A failure in a disposable lab.
- Confirm writes requiring majority do not commit against protocol.
- Check recovery/durability after A returns.

### 29.5. Stale Old Node Returns

- Old C is partitioned before D replaces it.
- D becomes an active valid member.
- Reconnect C to the network.
- Confirm C cannot continue writing under stale authority.
- Verify data reconciles or C is forced to rejoin cleanly.

### 29.6. Read Routing Canary

- Send a small slice of reads to D once declared engine-ready.
- Measure latency, index readiness, and staleness.
- Compare against watermarks or contracts.
- Pull D from traffic if SLOs fail.

**Never intentionally fault production without proper authorization and safe test controls.**

---

## 30. Critical Metrics During Bootstrapping/Replacement

| Group | Metric/Observation | Question Answered |
| --- | --- | --- |
| **Bootstrap** | Bytes copied, percent progress | How much baseline data transferred? |
| **Replication** | Applied/durable log position | Where does D sit right now? |
| **Lag** | Backlog bytes/entries/seconds | Is D closing the gap? |
| **Log retention** | Oldest retained position, free space | Are we risking replay window exhaustion? |
| **Donor** | Disk read IOPS, CPU, network | Is the source overloaded? |
| **New replica** | Disk writes, index build, compaction | Is the target keeping pace? |
| **Foreground SLOs** | Read/write p95/p99 | Are users impacted? |
| **Errors** | Timeouts, write concern, auth/network errors | Are operations ending in unknown states? |
| **Quorum** | Healthy/voting members, leader status | Can commits still satisfy contracts? |
| **Readiness** | Role state and health | Is D allowed to serve yet? |
| **Placement** | Replicas per shard/AZ | Is failure-domain spread maintained? |
| **Capacity** | Free disk, RAM, CPU headroom | Enough room for deltas and rebuilds? |
| **Integrity** | Checksum/validation errors | Is source/target data corrupted? |
| **Repair** | Anti-entropy/repair progress | Are replicas converging properly? |

### 30.1. A Dashboard Showing Only "99% Progress" Is Not Enough

99% baseline bytes copied can coexist with:

- Replay backlog **growing**.
- Oldest oplog entries about to purge.
- D building indexes very slowly.
- Donor p99 spiking sharply.
- Another replica dropping quorum.
- D sitting in the wrong AZ vs. target placement.

Always monitor **overall cluster health**, not just copy percentage.

### 30.2. Signals to Pause or Throttle Down

- Foreground error rate breaches SLO.
- Write concern timeouts spike abnormally.
- Remaining nodes drop to dangerous resource headroom.
- Free disk approaches protection thresholds.
- Lag fails to shrink over an extended observation window.
- Log retention sufficiency is no longer certain.
- The new node reports checksum/data corruption.
- The cluster hits unexpected elections or reconfigurations.

Correct action depends on the runbook; sometimes you throttle down, sometimes you abort and rebuild.

---

## 31. Comprehensive Scenario: Migrating from Two AZs to Three AZs

Current placement:

```text
AZ A: Replica A, Replica B
AZ B: Replica C
Majority 2/3
```

New requirement: **survive losing any single AZ while keeping majority write availability**.

Initial layout **fails this goal**, because losing AZ A leaves only C (1/3).

Target state:

```text
AZ A: Replica A
AZ B: Replica C
AZ C: Replica D
Majority 2/3
```

### 31.1. Phased Plan

1. Verify A/B/C health, lag, log retention, and capacity.
2. Provision D in AZ C.
3. Add D under a supported role/membership without degrading quorum initially.
4. Snapshot and catch up D within resource limits.
5. Verify D holds complete data/readiness.
6. Shift voting/role from B to D **using a safe reconfiguration workflow**.
7. Remove B after confirming the new topology maintains majority.
8. Validate fault matrix across losing AZ A/B/C.
9. Measure failover RTO/p99 and verify post-fault data integrity.

### 31.2. A Dangerous Step

Removing B too early:

```text
AZ A: A
AZ B: C
AZ C: D (not yet synced)
```

Process count looks like three nodes, yet D is not ready as an effective voter/data replica. The cluster risks missing targets or losing redundancy.

**Counting running processes does not equal protocol-ready replicas.**

### 31.3. Post-Migration Validation

| Simulated Fault | Remaining Replicas | Majority Achievable? |
| --- | --- | --- |
| Lose AZ A | C + D | Yes, under valid 2/3 assumption |
| Lose AZ B | A + D | Yes, under assumption |
| Lose AZ C | A + C | Yes, under assumption |
| Lose two AZs | Only 1 voter left | No |
| WAN/internal partition splitting quorum | Depends on connected members | Verify per protocol |

"Yes" further assumes surviving nodes **can communicate, hold proper roles/votes, and retain enough capacity**.

---

## 32. Common Misconceptions

### 32.1. "The node started up, so the replica is ready"

False. It may still copy snapshots, replay logs, build indexes, and remain ineligible to serve.

### 32.2. "Snapshot copy finished means fully synchronized"

False. Foreground writes continued during the copy. Deltas and transaction metadata must still catch up.

### 32.3. "Wait until copy finishes, then grab the log offset"

This risks missing changes between the snapshot boundary and log start point. A consistent cut protocol is required.

### 32.4. "More voters always means higher availability"

False. Moving from 3 to 4 voters raises majority from 2 to 3. Adding an unready voter shrinks fault headroom.

### 32.5. "No rate limits needed because sync runs in the background"

Background work consumes I/O, network, CPU, and disk, easily pushing production past p99 SLOs.

### 32.6. "A few seconds of lag qualifies a node to be leader"

Lag alone never suffices. Durability, commit position, role eligibility, and protocol rules all apply.

### 32.7. "If a donor dies, splice remaining files from another donor"

False. Sources may differ in snapshot/log history. Use the engine's sync protocol.

### 32.8. "Just let an old returning node back into the cluster"

This risks duplicate identities, stale histories, or split brain. Proper fencing/rejoin is required.

### 32.9. "Same document count proves identical data"

False. Values, versions, deletes, indexes, or transaction states may still differ.

### 32.10. "With one replica down, push copy speed to the max"

If the donor also serves production quorum, overloading it can drop availability. Balance recovery speed with headroom.

### 32.11. "Replicas on separate hosts survive AZ loss"

False. Verify real failure domains and per-shard placement.

### 32.12. "New read replicas can serve traffic before catching up"

They can return missing data or run expensive scans without indexes. Route only after readiness and contract checks.

### 32.13. "Replacing a node guarantees RPO=0"

False. RPO depends on ACK timing, write concern, log durability, fault models, and commit protocols.

### 32.14. "Three Redis Sentinels equal three data replicas"

False. Sentinel voters/monitors differ from data-bearing Redis instances.

### 32.15. "Cassandra hinted handoff replaces backups and repair indefinitely"

False. Hints have limits and never replace repair or backups under the fault model.

### 32.16. "Managed databases handle all consistency automatically"

Providers manage physical nodes; applications still govern routing, idempotency, region failover, and business invariants.

### 32.17. "Aborted bootstrap? Immediately wipe the data directory"

Not necessarily safe. You might lose diagnostic/recovery metadata or wipe the wrong volume. Use the engine's abort/rebuild workflow.

### 32.18. "Replace multiple nodes together to finish faster"

That risks losing quorum or running concurrent bootstraps that saturate donors and network links.

### 32.19. "Write timeout means the database never committed"

False. The outcome is unknown; reconcile the logical operation before retrying.

### 32.20. "Replication replaces backups"

False. Accidental deletes and corruption replicate to every node; maintain independent backups/PITR and restore drills.

---

## 33. Practice Exercises

### Exercise 1: Start from Snapshot or Log?

Replica D must copy data while the source accepts writes. Why can you not copy the dataset first and check the log offset afterward?

**Hint:** Mutations occurring mid-copy can be missed. You need a consistent snapshot point tied to log changes from the matching mark.

### Exercise 2: Missing Tombstone

Snapshot holds `user-17=ACTIVE`, but the account is deleted right after. D misses replaying the DELETE and starts serving reads.

**Question:** What is the risk?

**Hint:** Deleted values reappear; this can cause data or authorization failures.

### Exercise 3: Non-Shrinking Backlog

New mutations arrive at 80 MiB/s while D replays at 70 MiB/s. What happens to the backlog?

**Hint:** It grows by roughly 10 MiB/s in a simple model. You need more apply capacity, lighter load, or a revised plan.

### Exercise 4: Catch-Up Time

Backlog is 20 GiB, replay rate is 100 MiB/s, and new mutations run at 60 MiB/s. Estimate net backlog drain rate and catch-up duration.

**Hint:** Net drain rate is 40 MiB/s; convert 20 GiB to MiB and divide by 40. Treat strictly as an estimate.

### Exercise 5: Retention Window

Source retains only 2 hours of logs while initial copy takes at least 3 hours. Why might bootstrap restart?

**Hint:** Earliest post-snapshot log entries can be purged before D replays them.

### Exercise 6: Quorum from 3 to 4

Three voters give a majority of 2. What is the majority when adding a fourth voter?

**Hint:** 3. Promoting an unready voter reduces availability headroom.

### Exercise 7: Non-Voting Secondary

Why do some engines let you add a data node as non-voting initially?

**Hint:** So it can bootstrap and verify data before altering election quorum.

### Exercise 8: Node C Returns

C was network-partitioned, D replaced C, and then C reconnects. What must you guard against?

**Hint:** Duplicate identity, stale logs, old writer authority, fencing, and split brain.

### Exercise 9: Overloaded Donor

Donor p99 triples during snapshot copying. What should you do?

**Hint:** Check headroom/metrics, throttle bootstrap/concurrency, or use another donor option per protocol.

### Exercise 10: "99% Completed" Indicator

D copied 99% of bytes, yet backlog is growing and oplog retention is nearly exhausted. Should you activate D?

**Hint:** Never rely solely on copy percentage; require true catch-up and readiness.

### Exercise 11: Add Shard or Replica?

The system needs higher write throughput by splitting data across independent partitions. Why might adding another replica to the same shard fail to help?

**Hint:** Replication primarily adds copies; sharding/repartitioning changes data scope and write ownership.

### Exercise 12: MongoDB Write Concern

A client gets a write concern timeout during failover. Can it assume the insert definitely did not persist?

**Hint:** No. The write may have applied without meeting the ACK threshold. Use reconciliation/idempotency.

### Exercise 13: MongoDB `rs.add`

An `rs.add` command returned success. Can D become a primary candidate immediately?

**Hint:** Not yet. D still needs initial sync, catch-up, verification, and proper membership configuration.

### Exercise 14: Cassandra Bootstrap

Cassandra node D is added while writes run. What must you monitor beyond `nodetool status`?

**Hint:** Streaming/`netstats`, partition ranges, RF, rack placement, consistency levels, hints/repair, disk/network, and workload.

### Exercise 15: Redis Replication

Redis primary ACKs a client before a new replica receives the write, then dies. What can happen?

**Hint:** Recent writes may be lost on failover depending on replication/durability semantics.

### Exercise 16: Multi-Region

D caught up on snapshot backfill in region B. Can you enable active-active writes immediately?

**Hint:** No. Conflict resolution, authority, uniqueness/escrow, routing, and idempotency must be established first.

### Exercise 17: Overlapping Maintenance

C is bootstrapping, B runs heavy compaction, and A is primary. Should you upgrade A right now?

**Hint:** Very risky; redundancy is still unrecovered and donors/headroom are under load.

### Exercise 18: Reading from a New Node

D reports healthy while indexes are incomplete. How do scan queries impact the node?

**Hint:** Higher read latency and disk/CPU load; do not route full read traffic yet.

### Exercise 19: Migrating 2 AZs to 3 AZs

Originally A/B sit in AZ1 and C sits in AZ2. You want to survive losing any AZ with a 2/3 majority. Propose final voter placement.

**Hint:** One data voter each in AZ1, AZ2, and AZ3, transitioned via safe membership reconfiguration.

### Exercise 20: Document Count

A and D both hold 100,000 documents. Why does that not prove D is an exact replica?

**Hint:** Values, versions, tombstones, indexes, or transaction metadata may differ; reconcile at a shared watermark.

### Exercise 21: Unknown Outcome and Retries

During failover a client times out creating an order, then retries with a new `orderId`. What risk appears?

**Hint:** Creating two orders for one logical operation. Use stable idempotency keys and reconciliation.

### Exercise 22: Backups

Replica C failed with corruption; D replaced it and synced from A/B. Are backups still needed?

**Hint:** Yes. Logic bugs or shared corruption can strike all replicas.

### Exercise 23: Readiness

List five prerequisites before D serves eventual reads, and three additional conditions before D counts as a commit-protecting data replica.

**Hint:** Health, data sync, indexes, read SLOs, routing; plus durable logs, membership/commit semantics, and fault-domain placement.

### Exercise 24: Controlled Fault Test

Design a test where C is dead, D is bootstrapping, and then A loses connectivity. State expected behavior for majority writes and metrics to capture.

**Hint:** Writes must not commit without quorum; capture errors, latency, log positions, replication state, and recovery behavior.

---

## 34. Final Checklist Before Declaring a New Replica Ready

1. **Addition/replacement goal stated clearly:** availability, read capacity, host/AZ migration, or DR.
2. **Baseline recorded:** shard map, voters, healthy nodes, lag, SLOs, disk, and backups.
3. **Failure domains valid:** new replica introduces no shared fate breaking protection targets.
4. **Capacity sufficient:** data, indexes, WAL, temp files, compaction, and headroom.
5. **Log retention sufficient:** snapshot copy + catch-up + safety buffer.
6. **Donor validly chosen:** source is current, healthy, and has spare headroom.
7. **Membership follows protocol:** no arbitrary voting quorum shifts.
8. **Snapshot anchored consistently:** zero gap between file copy and log replay.
9. **Tombstones and transaction metadata preserved.**
10. **Lag trending down or met:** never trust copy percentage alone.
11. **Durability verified:** applied not confused with durable.
12. **Index/schema/query readiness met:** avoid surprise full scans.
13. **Read policy clear:** D serves eventual/causal/snapshot/linearizable reads strictly within supported bounds.
14. **Old-node fencing and identity controlled.**
15. **Production SLOs intact:** p95/p99, errors, write concerns, and throughput.
16. **No competing abnormal bootstraps draining resources.**
17. **Quorum still holds across chosen single failure-domain losses.**
18. **Client routing updated safely:** DNS/drivers never hit invalid nodes.
19. **Retries/idempotency verified:** timeouts never cause double payments/bookings.
20. **Independent backups and restores remain operational.**
21. **Rollback/failback runbook ready and tested.**
22. **Post-change metrics actively monitored:** never declare victory and stop watching.

**Conclusion:** Adding or replacing replicas under live NoSQL load is a **coordinated data and membership state transition**, not merely copying files or booting a machine. A safe workflow binds a **consistent snapshot to change logs**, ensures **catch-up before log retention expires**, throttles I/O to protect production, and activates the replica only when it is **current enough, durable enough, properly assigned a role, and placed in the right failure domain**. When replacing a failed replica, pay special attention to **degraded quorum, surviving donor load, and returning stale nodes**. Good engineering delivers a process you can **observe, pause, recover, and verify under real faults** without trading data correctness for faster bootstrapping.
