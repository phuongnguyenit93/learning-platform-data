# Managing Upgrade Order When Services Have Leader or Quorum Roles

> **Chapter: VMs and Servers.** In the `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY` module, learners compare Recreate, Rolling Update, Blue-Green, and Canary by downtime requirements, resources, and risk; practice shifting traffic, health checking, observing releases, ensuring data compatibility, and rolling back on Kubernetes or cloud. This lesson focuses on stateful services running on VMs/servers with leaders, followers, and quorums: determining upgrade order, performing controlled leadership transfer, maintaining a majority of members, and avoiding split-brain or data loss.

## 1. Why Does Upgrade Order Matter?

For stateless applications, multiple instances can be replaced as long as the load balancer retains enough healthy backends. For a database cluster, consensus service, or distributed storage system, each node may hold a shard of data, participate in leader election, or vote to commit operations. Stopping the wrong node or upgrading too many members concurrently can cause the cluster to lose quorum.

Consider a three-voter cluster:

- One node currently serves as leader.
- The other two nodes are followers holding data replicas.
- The cluster requires at least two active voters to maintain a majority.

Stopping one follower for an upgrade leaves two voters, preserving quorum. If the leader or the remaining follower is also stopped during that window, only one voter remains and the cluster cannot continue quorum-dependent operations. A "quick restart" on each machine can therefore escalate into a cluster-wide outage if order and timing are not controlled.

The goals of ordered upgrades are:

- Maintain quorum throughout the entire process.
- Keep unavailable members strictly within fault tolerance limits.
- Preserve at least one valid leader capable of committing writes when required by the cluster.
- Ensure a returning node catches up on data before stopping the next node.
- Prevent two leaders from writing to the same data domain simultaneously.
- Maintain version compatibility while the cluster runs mixed versions.
- Have a verified recovery path if an upgrade fails.

## 2. Distinguishing Leader, Follower, Voter, and Quorum

Different systems use different terminology, yet commonly share these roles:

| Component | Role | Upgrade Implications |
| --- | --- | --- |
| Leader/Primary | Coordinates writes, replication, or state decisions | Requires controlled leadership transfer before maintaining the host holding this role |
| Follower/Replica | Receives log/data copies from the leader and may serve reads | Typically upgraded before the current leader if mixed-version operation is supported |
| Voter | Member with a vote in the consensus algorithm | Must maintain enough votes for a majority |
| Non-voting replica | Holds a data copy without participating in quorum | Can be upgraded more independently, though replication/capacity must still be checked |
| Witness | Member that votes or acts as a tie-breaker per product design | Counts toward quorum only if configured as a voter; a witness may not hold full data copies |
| Observer/learner | Observes or syncs without voting yet | Does not count toward required voters unless formally promoted |

A leader is usually also a voter, though not all systems follow identical models. Do not infer quorum solely from the number of running machines or replicas shown on a dashboard. Always determine the product's actual membership and voting configuration.

### 2.1. What Is Quorum?

In a consensus cluster using a simple majority, with \(N\) voters, the minimum votes required for quorum are:

\[
Q = \left\lfloor \frac{N}{2} \right\rfloor + 1
\]

Number of voters that can be lost while retaining a majority:

\[
F = N - Q = \left\lfloor \frac{N-1}{2} \right\rfloor
\]

Examples:

| Configured Voters | Required Quorum | Unavailable Voters Tolerated | Notes |
| ---: | ---: | ---: | --- |
| 2 | 2 | 0 | Losing one voter loses quorum |
| 3 | 2 | 1 | Tolerates one failed voter |
| 4 | 3 | 1 | Adding one voter over a 3-node cluster does not increase fault tolerance |
| 5 | 3 | 2 | Tolerates two failed voters |
| 6 | 4 | 2 | Tolerates two failed voters |

Quorum is strictly a vote-count condition in membership configuration; it does not automatically guarantee remaining nodes have enough CPU, disk, network, or data copies to carry the load. A cluster with quorum can still violate SLAs if overloaded.

### 2.2. Not Every Replica Is a Voter

A database may have one primary and multiple asynchronous replicas. A Raft system has voters, learners, and members. A cluster with a witness can achieve quorum with fewer data-bearing nodes. Use the product's exact terminology and tooling to verify:

- Who holds voting rights?
- Who currently holds leadership?
- Which replicas have caught up on logs?
- Which nodes are eligible for promotion?
- Is joint-consensus or reconfiguration currently underway?

Never blindly sum all running VMs as quorum members.

## 3. Core Rules for Upgrading Quorum-Based Clusters

1. Verify the cluster is healthy and quorum is stable before starting.
2. Check the product's version-skew policy.
3. Maintain only one voter at a time unless product documentation and fault-domain design prove a wider batch is safe.
4. Wait for the node to rejoin membership, sync data, and reach healthy status before moving to the next node.
5. Never upgrade the active leader without first performing a graceful leadership transfer or supported failover procedure.
6. Never arbitrarily force a stale or partitioned node to become leader via manual overrides.
7. Never remove members, alter voting configuration, or bootstrap a new cluster without an explicit procedure.
8. Preserve software rollback capability while schemas/on-disk formats remain compatible.

These are general operational principles, not a mandatory sequence for every product. Certain products require upgrading the leader first, upgrading the control plane in a specific order, or following specialized rolling-upgrade steps. Vendor guidance for your exact version and topology is always mandatory.

## 4. Mapping the Cluster Before Choosing an Order

Before maintenance, compile an inventory for every node:

| Field | Required Details |
| --- | --- |
| Node identity | Hostname, VM ID, IP, rack/zone/region |
| Cluster role | Leader, follower, voter, learner, witness, observer |
| Software version | OS, runtime, cluster software, database engine |
| Data state | Log index/term, replication position, lag, snapshot state |
| Capacity | CPU, memory, disk, IOPS, network, connection pools |
| Dependencies | Storage, DNS, load balancer, KMS, broker, monitoring |
| Maintenance method | Live migration, drain, service stop, reboot, package upgrade |
| Recovery | Snapshots/backups, rejoin procedure, rebuild procedure, fencing |

Topology diagrams must also capture failure domains. Three voters sharing the same host or rack can fail simultaneously even though they are three distinct logical nodes. Distributing across hosts/racks/zones and verifying anti-affinity ensures quorum remains meaningful during infrastructure failures.

### 4.1. Identifying Leader and Membership at Execution Time

Leadership can shift right before maintenance due to an election or failover. Never rely on a stale diagram to pick which node to upgrade. Record:

- Current leader and term/epoch/lease if provided by the product.
- List of participating voters.
- Current quorum requirement.
- Nodes lagging, degraded, or recovering.
- Members currently joining/leaving or reconfiguring.

If the cluster is degraded, missing members, or showing abnormal replication lag, deferring the upgrade is usually safer than forcing the schedule.

## 5. Verifying Version Compatibility Before a Rolling Upgrade

During sequential upgrades, the cluster runs old and new versions concurrently. This is safe only if the product supports that version skew.

Verify:

- Can old versions communicate with new versions?
- Are replication/consensus protocols bidirectionally compatible?
- Can new nodes read logs or snapshots created by old nodes?
- Can old nodes read data formats written by new nodes?
- Is there a maximum step of one minor version at a time?
- Is an intermediate upgrade version required?
- Are there feature flags or protocol features that must stay disabled until every node is upgraded?
- Are there non-downgradable on-disk/schema migrations?

### 5.1. Illustrative Compatibility Matrix

| Component | Old Reads New Data | New Reads Old Data | Old & New Communicate in Cluster |
| --- | --- | --- | --- |
| Binary/protocol | Must verify | Must verify | Must verify per version-skew policy |
| Database schema | Must verify fields/types/enums | Must verify backward compatibility | May co-write during migration window |
| Replication log | Check record formats and feature markers | Check old logs | Check protocol and capability negotiation |
| Snapshot/backup | Test restore with old binary | Test restore with new binary | Never assume snapshot format compatibility |
| Client/API | Can old clients parse new responses? | Can new clients use old APIs? | Verify mixed-client support |

If the new version automatically upgrades on-disk formats in a way the old binary cannot read, keeping the old image does not enable rollback. Defer irreversible steps until the rollback window closes or a restore/forward-fix plan is ready.

## 6. Pre-Maintenance Preparation

### 6.1. Entry Criteria

- [ ] Cluster is healthy and quorum has enough active voters.
- [ ] Leader is stable with no election loops.
- [ ] Replication lag is within acceptable bounds.
- [ ] No node is rebuilding, rebalancing, or recovering.
- [ ] Disks have enough free space for logs, snapshots, packages, and rollback.
- [ ] Capacity suffices with one node absent.
- [ ] No concurrent incidents or overlapping major changes.
- [ ] Version-skew and upgrade path confirmed.
- [ ] Backups/PITR completed with verified restore test evidence.
- [ ] Operator, approver, and communication channels ready.

### 6.2. Backups and Recovery Points

For stateful services, backups must be consistent according to the product's mechanism:

- Databases: physical/logical backups and point-in-time recovery if supported.
- Consensus stores: snapshots via supported tooling preserving membership metadata.
- File/object data: snapshots/versioning and checksums.
- VMs: application-consistent disk snapshots if the product requires quiescing or flushing.

A raw VM snapshot is not always equivalent to an application-consistent backup. Snapshots taken across cluster nodes at different instants may produce an unbootable state if restored together. Never restore a single member snapshot into a live cluster unless product docs instruct doing so.

### 6.3. Maintenance Plan

The release plan should document:

- Node order and rationale.
- Leader transfer target.
- Person monitoring quorum/replication.
- Timeouts for stop/start/rejoin/catch-up.
- Pause criteria between nodes.
- Actions if leadership cannot transfer.
- Rollback packages and downgrade limits.
- Criteria to proceed or abort maintenance.

## 7. Common Order: Upgrade Followers First, Leader Last

When the product supports mixed versions and followers can upgrade first, a common rolling upgrade pattern is:

1. Upgrade one follower.
2. Wait for the follower to rejoin, catch up on replication, and report healthy.
3. Upgrade the next follower using the same steps.
4. Select an upgraded, fully synced follower as the leadership transfer target.
5. Gracefully transfer leadership to that target.
6. Verify the new term/leader, quorum, and read/write paths.
7. Upgrade the former leader (now a follower).
8. Complete remaining members per product rules.
9. Verify the entire cluster and enable new protocol/schema features only when supported.

This pattern avoids restarting an active leader serving writes. However, certain products mandate a different order; never apply this mechanically if the upgrade guide specifies leader or control-plane nodes first.

### 7.1. Order Diagram

~~~text
Initial:
  Node A = LEADER (old)
  Node B = FOLLOWER (old)
  Node C = FOLLOWER (old)

Step 1: Upgrade B
  A = LEADER (old)
  B = FOLLOWER (new, caught up)
  C = FOLLOWER (old)

Step 2: Upgrade C
  A = LEADER (old)
  B = FOLLOWER (new, caught up)
  C = FOLLOWER (new, caught up)

Step 3: Graceful transfer to B
  A = FOLLOWER (old)
  B = LEADER (new)
  C = FOLLOWER (new)

Step 4: Upgrade A
  A = FOLLOWER (new, caught up)
  B = LEADER (new)
  C = FOLLOWER (new)

Final:
  All members upgraded; quorum and business checks pass.
~~~

In a three-voter cluster, while one node is offline, the two remaining voters barely satisfy quorum. During that interval, the cluster cannot tolerate another voter failure. Therefore, always wait for the upgraded node to return and catch up before touching the next node.

## 8. Upgrading a Follower Step by Step

### Step 1 — Select an Eligible Follower

Select a node that:

- Is healthy with low replication lag.
- Is not the leader.
- Is not running backups, rebalances, or other maintenance.
- Can leave the cluster temporarily while preserving quorum.
- Has sufficient capacity and networking to rejoin.

Do not pick the sole follower holding a complete/in-sync copy if other nodes lack equivalent data.

### Step 2 — Drain or Enter Maintenance Mode

Actions depend on workload type:

- Stop accepting new read connections via the load balancer if the node serves read traffic.
- Wait for in-flight requests to complete or time out per policy.
- Pause consumers/jobs if the node processes queues.
- Enable maintenance mode using the database/cluster manager's mechanism.
- Confirm the node is no longer targeted by schedulers or health-based routing.

Draining application traffic does not substitute for maintaining quorum. The node may still need to vote up until it stops; verify membership state before stopping the process.

### Step 3 — Stop and Upgrade the Node

Follow the product's upgrade guide:

- Stop services in the documented dependency order.
- Upgrade packages/runtime/OS or cluster software within approved scope.
- Preserve data directories and permissions as required.
- Never delete WALs, Raft logs, transaction logs, or member metadata to "clean up".
- Verify configurations, certificates, file ownership, and disk mounts.

For VMs, if host or guest reboots are required, confirm remaining nodes preserve quorum and capacity before rebooting.

### Step 4 — Rejoin and Catch Up

After starting:

- The node must appear with its proper identity/member ID.
- The node must be recognized in the right follower/replica or learner state.
- Replication lag/commit index must catch up within thresholds.
- No format, permission, disk, certificate, or network errors appear.
- Readiness and health checks pass continuously across the observation window.

Do not proceed to the next node merely because the service process started. A follower replaying logs or snapshots may not yet be fit to carry load or vote.

### Step 5 — Return the Node to Service

Once caught up:

- Allow the node to receive read traffic if its role supports it.
- Resume consumers/schedulers per ownership policy.
- Confirm request, replication, and error rates are stable.
- Record the actual version and completion timestamp.

Only then move to the next node.

## 9. Controlled Leadership Transfer

Leader transfer (graceful switchover) proactively moves leadership to a qualified member. It differs from abruptly killing the leader and waiting for an election.

### 9.1. Criteria for Selecting the Target

The target should:

- Be a valid voter/member under the protocol.
- Be synced up to the required log/commit position.
- Run a compatible version eligible to become leader.
- Have healthy capacity, disk, and network.
- Not be scheduled for the next maintenance window.
- Show no replication or health errors.

A heavily lagging follower should never be promoted merely because it was upgraded first.

### 9.2. Transfer Sequence

1. Verify quorum and target health.
2. Confirm the target has caught up on data as required.
3. Invoke the product's official switchover/election mechanism.
4. Wait for the new leader to be elected and term/epoch/lease to advance properly.
5. Verify the old node stepped down and no longer holds write authority.
6. Check client endpoints, connection pools, and write transactions.
7. Monitor election stability before maintaining the old node.

Never edit metadata directly to force a target into leadership if the protocol has not confirmed the transfer. The new leader must be recognized by quorum.

### 9.3. Fencing and Split-Brain

During a network partition, the old node might believe it is still leader while the majority elected a new leader. If both accept writes, split-brain occurs.

Fencing prevents the old node from continuing to write after losing ownership:

- Lease/term/epoch validation before writes.
- Storage reservations or fencing tokens if supported by the product.
- Power fencing/STONITH in appropriate cluster managers.
- Revoking the old node's network/storage access when required.
- Ensuring clients write only to the valid endpoint/leader.

Do not rely merely on "DNS updated" or "service stopped" if the old node could restart or retain a write path to storage. Until the old node is proven fenced, avoid placing a new node into conflicting write status.

## 10. Upgrading the Former Leader

After leader transfer succeeds, the old node is now a follower. At this point:

1. Confirm the new leader is stable and quorum is intact.
2. Drain read/client traffic if the old node still receives any.
3. Check the old node's replication lag.
4. Stop and upgrade the node per the upgrade guide.
5. Restart with existing membership/identity.
6. Wait for the node to rejoin and catch up.
7. Verify the node does not unexpectedly reclaim leadership or trigger an election loop.

If the old node boots with a stale data directory or mismatched member ID, do not wipe data and re-add it blindly. Determine the official rejoin/rebuild procedure before modifying state.

## 11. Upgrading Witnesses, Learners, and Non-Voting Replicas

Non-voting roles may not directly impact quorum when stopped, yet remain vital for recovery, read capacity, or replication.

- **Learner:** upgrade via procedures allowing it to catch up before promotion; never promote while lagging.
- **Witness:** verify whether it sits in voting configuration and how stopping it impacts quorum.
- **Non-voting replica:** check whether it serves read traffic, backups, or failover targets.
- **Observer:** useful for verifying versions/protocols, but never treat it as a replacement voter until formally promoted.

Do not upgrade all non-voting replicas simultaneously if they represent the sole recovery copy or are needed to sustain read capacity.

## 12. Upgrading OS or Hypervisors on VM/Server Clusters

OS/kernel/hypervisor upgrades can trigger node reboots or temporary network/storage loss. For clusters with leaders/quorums, handle cluster roles before host maintenance:

1. Identify all VMs/services on the host and their roles.
2. If a node is leader, transfer leadership first.
3. Confirm remaining voters maintain quorum and capacity.
4. Drain workloads/traffic using application mechanisms.
5. Live-migrate VMs if supported by the platform and permitted by the application.
6. Patch/reboot hosts one at a time; never reboot across multiple failure domains concurrently.
7. Verify VMs, networking, storage paths, and service membership after the host returns.
8. Wait for replication catch-up and steady health.
9. Advance to the next host.

Live migration reduces VM downtime but does not eliminate quorum checks. A VM can still lose network, storage paths, or clock sync during host migration. For stateful databases, monitor replication and fencing just as during a normal reboot.

### 12.1. Do Not Maintain Strictly by Rack Order

If two voters sit on the same rack/zone, rebooting that rack breaks quorum even if each individual host upgrades cleanly. Schedule by failure domain and membership, not alphabetically by hostname.

## 13. Upgrade Order Depends on Service Type

| Service Type | Key Components | Common Order When Supported by Product |
| --- | --- | --- |
| Raft/consensus store | Voters, learners, leader, log/term | One follower/voter at a time; wait for catch-up; transfer leader; upgrade former leader |
| Primary/replica database | Primary, sync/async replicas, replication lag | Replicas first; switchover primary; upgrade old primary; verify replication mode |
| Message broker cluster | Controllers/brokers, partition leaders, ISR/quorum replicas | Follow rolling-upgrade guide; ensure sufficient replicas and partition quorum before each broker |
| Distributed storage | Metadata leader, monitors/voters, data nodes | Metadata/quorum members per guide; data nodes per rebalance/capacity |
| Hypervisor/VM host cluster | Hosts, VM placement, HA manager | Drain/migrate one host; patch/reboot; verify workloads; proceed to next host |
| Active-passive service | Active node, standby, shared storage | Verify standby; switchover; upgrade passive node; fail back per plan |

These are planning patterns, not universal upgrade commands. Exact role names, quorum rules, and required order vary by product, version, and topology.

## 14. What Not to Do During a Quorum Rolling Upgrade

- Never stop two voters concurrently in a three-voter cluster.
- Never stop the leader and another follower in the same window without checking quorum.
- Never proceed to the next node while a recently returned node still has replication lag.
- Never repeatedly force elections to "try to make it work".
- Never bootstrap a new cluster from an old node while the existing cluster is recoverable.
- Never delete logs/snapshots/member metadata to fix join errors without understanding the root cause.
- Never alter voting membership at the same time as binary upgrades unless explicitly planned.
- Never let two nodes share the same identity/member ID.
- Never skip fencing when an old node might still write.
- Never downgrade binaries once on-disk formats or protocols exceed compatibility bounds.

## 15. Observability Throughout the Process

Dashboards and alerts must display at least:

| Indicator | What to Monitor | Stop Signal |
| --- | --- | --- |
| Voter availability | Healthy voters vs. required quorum | Healthy voters hit or drop near quorum minimum |
| Leader stability | Leader ID, term/epoch, election count | Frequent leader flips or no valid leader |
| Replication | Lag, log index, commit index, replay rate | Rising lag or node failing to catch up |
| Write availability | Commit success, rejected writes, transaction latency | Spike in write failures or commit timeouts |
| Network | RTT, packet loss, partitions, DNS | Unreachable nodes or unstable heartbeats |
| Storage | Free disk, IOPS, fsync latency, queue depth | Disk nearing full or rising write latency |
| Host | CPU, memory, steal, kernel errors | Host overload or reboot loops |
| Client | Connection resets, retries, p95/p99 | Retry storms or clients writing to wrong endpoint |
| Data integrity | Checksums, transaction consistency, invariants | Mismatches or invalid records |

Segment metrics by node, role, version, and failure domain. An aggregate "cluster healthy" status can hide a lagging follower or a voter about to lose voting capability.

### 15.1. Gate Before Upgrading the Next Node

Advance only when all required conditions pass:

- Quorum is intact with no pending reconfiguration.
- Leadership is stable.
- The recently upgraded node rejoined with proper membership.
- Replication/log catch-up completed within thresholds.
- Requests/transactions and data invariants pass.
- Resource headroom suffices for the next maintenance step.
- No unresolved critical alerts exist.

Allow a minimum stabilization period suited to the workload. Simply seeing a node appear in membership does not mean it is safe to continue.

## 16. Handling Step Failures During Upgrades

### 16.1. Follower Fails to Rejoin

- Halt upgrades for subsequent nodes.
- Inspect version, config, certificates, network, disk, and member identity.
- Check logs/replication position and snapshot state.
- Confirm remaining quorum is intact.
- Use the product's official rollback/rejoin procedure.
- If rebuilding the replica is required, seed data from a valid leader/quorum and verify before promotion.

Never force-add a node with stale state if doing so could create duplicate members or log conflicts.

### 16.2. Leader Transfer Fails

- Leave the current leader in place if it remains healthy.
- Do not stop the leader node just to force an election.
- Inspect target lag, voting membership, version compatibility, and networking.
- Pick an alternate target only if eligible and supported by the protocol.
- If safe transfer fails, pause leader upgrade and request a different maintenance window/upgrade path.

### 16.3. Quorum Is Lost

- Stop all upgrade and restart actions immediately.
- Do not boot all nodes simultaneously with new configurations.
- Do not force-bootstrap a new cluster or delete member metadata.
- Preserve data directories, logs, and snapshots.
- Identify network partitions, the node with the latest state, and fencing status.
- Execute the product-supported disaster recovery/restore procedure.

Quorum recovery is a high-risk stateful operation. Identify the authoritative data source and block old nodes from writing before restoring membership.

### 16.4. Split-Brain Detected

- Isolate or fence the node lacking valid leadership authority.
- Block clients and writers from reaching the invalid endpoint.
- Inspect terms/epochs/leases and committed logs on all sides.
- Never merge divergent write histories without a formal conflict-resolution procedure.
- Reconcile data and downstream side effects.
- Return only one authoritative leader to service after a recovery decision.

## 17. Software Rollback and Downgrade Limits

Rolling a node back to an old binary may be unsafe if:

- The new node upgraded the on-disk format.
- New protocol features were enabled cluster-wide.
- New logs/snapshots cannot be read by the old binary.
- Schemas dropped fields or changed semantics.
- Membership metadata changed.

Before upgrading, verify downgrade support and the point of no return. When downgrading is unsupported, recovery must use a forward-fix, controlled restore, or node rebuild per official guidance.

### 17.1. Rolling Back One Node vs. Rolling Back the Entire Cluster

If one newly upgraded follower fails while quorum remains healthy, that node can be rebuilt or reverted to a supported version per procedure. Never downgrade the leader or all nodes concurrently without guidance. Once a cluster-wide protocol upgrade commits, older nodes may be barred from rejoining.

### 17.2. Never Restore Data Directories from Arbitrary Snapshots

VM/disk snapshots can hold stale terms, log positions, and membership metadata. Booting an old snapshot as an active member can cause conflicts or split-brain. Use official restore/rejoin flows; if restoring the entire cluster, isolate old nodes and follow disaster recovery procedures.

## 18. Combining with Recreate, Rolling Update, Blue-Green, and Canary

For quorum-based services, application-layer deployment strategies do not automatically resolve stateful member upgrade order.

| Strategy | Usage with Leader/Quorum Services | Primary Risk |
| --- | --- | --- |
| Recreate | Use only when full-cluster downtime is acceptable with clear offline recovery/maintenance steps | Quorum loss and full service outage |
| Rolling Update | Upgrade one member at a time, waiting for catch-up before the next | Exceeding unavailable voter tolerance or invalid version skew |
| Blue-Green | Provision an independent cluster, sync data, and switch client endpoints cleanly | Never let two clusters write to one logical dataset; requires fencing and replication/cutover plan |
| Canary | Canary the API/client tier or a non-voting replica; admit new-version voters into quorum only when skew is supported | Mixed-version consensus/protocol issues or unintended canary side effects |

### 18.1. Blue-Green Does Not Mean Running Two Leaders in One Cluster

Never run two independent leaders writing to the same database or shared storage and call it Blue-Green. Parallel clusters must maintain separate identities/memberships and explicit replication/cutover mechanisms. At write cutover, designate one authoritative writer and fence the other side.

### 18.2. Be Cautious with Canary Voters

Canarying a stateless API can constrain traffic by cohort. Canarying a voter inside a consensus cluster alters protocol participants. Proceed only if the vendor supports version skew and per-voter upgrades; never use HTTP traffic ratios as a proxy for quorum safety.

## 19. Lab Exercise: Upgrading a Three-Voter Cluster on VMs

### Context

A metadata service runs across three VMs:

| VM | Role | Version | Status |
| --- | --- | --- | --- |
| vm-a | Leader, voter | 4.8 | Healthy |
| vm-b | Follower, voter | 4.8 | Healthy |
| vm-c | Follower, voter | 4.8 | Healthy |

Quorum requires two votes. The team plans to upgrade to 4.9. Release notes confirm 4.8 and 4.9 can coexist during a rolling upgrade; 4.9 nodes can read 4.8 logs; binary rollback is supported only before enabling the new protocol feature.

### Tasks

1. Calculate the minimum active voters and how many voters may be stopped concurrently.
2. Choose the upgrade order for the three VMs.
3. Define preconditions before upgrading `vm-b` and `vm-c`.
4. Select the target for transferring leadership off `vm-a`.
5. Determine when `vm-a` may be upgraded.
6. List metrics and business checks to observe.
7. Identify the condition after which binary rollback becomes unsafe.

### Suggested Solution

With three voters, quorum is two and only one voter may be unavailable at a time. Start with `vm-b`: stop/upgrade, then wait for rejoin and catch-up. Proceed to `vm-c` once `vm-b` is healthy and quorum is stable. Once `vm-b` or `vm-c` is upgraded, fully synced, and eligible for leadership, perform a graceful leadership transfer from `vm-a` to that node. Verify the new leader and write path before upgrading `vm-a`, which is now a follower.

At each step, watch voter availability, leader/term, replication lag, commit progress, write success, disk latency, network, and data invariants. Do not advance to the next node while the previous node lags or elections are unsettled. Once all three nodes reach 4.9, verify membership, client behavior, and backups. Retain the rollback window before enabling the new protocol feature if needed; once incompatible features or on-disk formats are enabled, never downgrade to 4.8 unless the release guide explicitly supports it.

## 20. Lab Exercise: Failed Leader Transfer

### Context

After both followers are upgraded, `vm-a` remains the old leader. `vm-b` has caught up while `vm-c` still lags. The graceful transfer command to `vm-b` returns a timeout error. The cluster still holds quorum and accepts writes.

### Tasks

1. Should you stop `vm-a` to force `vm-b` to become leader?
2. What conditions should be checked on `vm-b`?
3. How should lagging `vm-c` be handled?
4. When must maintenance stop?

### Suggested Solution

Do not stop `vm-a` merely to force an election. Keep the current leader because the cluster remains healthy with quorum. Verify whether `vm-b` has matching commit/log position, valid voter membership, compatible version, stable networking, and leadership eligibility. Inspect logs for transfer timeout causes and check election/term state. Resolve replication lag on `vm-c` per runbook without restarting it concurrently. If transfer still fails after verification, defer the leader upgrade and halt maintenance in a stable state.

## 21. Leader/Quorum Service Upgrade Checklist

### Before Upgrade

- [ ] Identified leaders, voters, learners, witnesses, and non-voting replicas.
- [ ] Calculated quorum from actual voting configuration.
- [ ] Checked failure domains, hosts/racks/zones, and capacity.
- [ ] Cluster healthy, leader stable, replication lag within bounds.
- [ ] Confirmed product version-skew and upgrade path.
- [ ] Verified backups/snapshots/PITR and restore procedures.
- [ ] Defined node order, leader transfer target, timeouts, and stop conditions.
- [ ] Prepared fencing/recovery plan and on-call owner.

### For Each Node

- [ ] Selected node matches planned role and is not an active leader needing preservation.
- [ ] Quorum remains satisfied while this node is unavailable.
- [ ] Traffic/consumers drained or paused appropriately.
- [ ] Stopped/upgraded per product documentation.
- [ ] Node rejoined with the proper member identity.
- [ ] Replication/log catch-up completed.
- [ ] Health, resources, and data invariants stabilized.
- [ ] Only then proceed to the next node.

### Leader Transfer

- [ ] Target is an eligible voter fully caught up on data.
- [ ] Used supported graceful transfer/election procedure.
- [ ] New leader/term/epoch verified.
- [ ] Old node lost write authority and fenced if needed.
- [ ] Client endpoints and write transactions verified.

### Completion and Recovery

- [ ] All nodes run the target version.
- [ ] Quorum, replication, and leader stability verified.
- [ ] Business transactions, backups, and restore paths verified.
- [ ] No old nodes or maintenance jobs running unexpectedly.
- [ ] Downgrade/rollback boundaries documented.
- [ ] Release record, audit logs, and maintenance report archived.

## Key Takeaways

For services with leaders or quorums, upgrade order is part of the data-protection mechanism. Identify exact voters and quorum, upgrade one member at a time per version-skew policy, wait for rejoin/catch-up before advancing. Where the product supports follower-first upgrades, upgrade followers first, perform a controlled leadership transfer to a synced follower, and only then upgrade the former leader.

Never restart multiple voters simultaneously, never force elections or arbitrarily bootstrap clusters, and never allow an old node to keep writing after losing leadership. Monitor quorum, terms, replication lag, write success, storage, and data integrity at every step. Application-layer Blue-Green/Canary never replaces consensus cluster membership rules. Close maintenance only once the whole cluster is healthy, data is reconciled, and rollback/downgrade boundaries are clear.
