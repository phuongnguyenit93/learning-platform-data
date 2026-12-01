# Scheduled Maintenance and Pre-Operation Condition Checks

A NoSQL cluster has three replicas of its data. At 02:00, an on-call engineer plans to restart a node for an OS update. The dashboard shows “cluster healthy”, yet another replica recently disconnected, the latest backup has never been restore-tested, and the disk capacity on the remaining node is nearly full. If the scheduled operation proceeds, the system could lose quorum, suffer latency spikes, or stop accepting writes even though all APIs were returning results before maintenance.

This scenario demonstrates a core principle: **cluster maintenance is not merely executing the right command, but proving that the system still meets safe operating conditions before changing its state.** A single operation may be valid in a healthy cluster yet dangerous in an already degraded one.

This lesson belongs to the **Cluster Operations** chapter in the **NoSQL Database** module. Its goal is to build a repeatable scheduled maintenance workflow and **GO/NO-GO preflight**, combining topology, quorum, replica health, backup/restore, resource capacity, SLOs, background tasks, security, and recoverability. Examples reference MongoDB, Cassandra, Redis Cluster, CouchDB, LSM-based storage engines, and managed NoSQL services. Thresholds and durations in examples are **illustrative assumptions**, not standard configurations applicable to every engine or system.

> **Principle:** Only perform maintenance when you clearly understand the **current state**, the **state during the operation**, the **risk if an unexpected failure occurs**, **how to observe**, **stop conditions**, and **how to recover**.

## 1. What Does NoSQL Cluster Maintenance Include?

| Category | Common Tasks | Potential Impact |
|---|---|---|
| Software | Rolling restart, driver/database/OS upgrade | Failover, protocol compatibility |
| Infrastructure | Node/volume replacement, RAM/CPU scaling, network changes | Temporary replica loss, cold cache |
| Data | Repair, compaction, reindex, TTL cleanup | CPU/disk/network load |
| Topology | Add/remove node, rebalance shards/slots | Data movement, hotspots |
| Backup | Backup, snapshot, restore drill | Disk I/O, storage cost, RPO/RTO |
| Security | Rotate credentials/certificates, IAM/ACL review | Rejected connections, permission changes |
| Operations | Retention checks, CDC lag, log cleanup, capacity | Gaps, disk exhaustion, or observability loss |
| Application | Query/index/data model changes, backfill | Read/write contention, consistency |

Not every task can be performed rolling or online. Some schema/topology/version changes require engine-specific ordering or specialized procedures. **Do not apply a MongoDB runbook to Cassandra or Redis simply because all three are NoSQL.**

## 2. Distinguishing Periodic Inspection from Maintenance Actions

**Periodic inspection**:
- Review replica, shard, and partition health.
- Monitor storage capacity, backups, and restore drills.
- Evaluate versions and security posture.
- Verify SLO metrics, errors, and lag.
- Review retention, query plans, and resources.

**Maintenance action**:
- Restart a node.
- Change configurations or credentials.
- Upgrade database binaries.
- Run repair or rebalance.
- Rebuild indexes.
- Migrate shards/slots.
- Restore data.

Potentially disruptive actions must have a **preflight before execution**, rather than only running health checks after completion.

## 3. Maintenance Goal: Safety, Not Just “Getting the Job Done”

A technically successful task can still fail operationally.

Examples:
- A node restarts cleanly, but another replica loses quorum.
- A version upgrade completes, but an older driver is incompatible.
- Compaction completes, but disk space is nearly exhausted and API p99 breaches SLO for hours.
- A backup produces an artifact successfully, but the file cannot be restored.
- A new certificate is issued, but a service lacks the trust chain.
- Data is moved, but a shard lacks a redundant copy.

True success must be evaluated by:
1. No data loss and invariants remain intact.
2. Availability/consistency does not violate policy.
3. Recoverability remains intact.
4. SLOs during and after the maintenance window are controlled.
5. New risks are not left behind as backlog or replica lag.
6. Evidence and a handoff are documented for the next shift.

## 4. The GO/NO-GO Decision Model

~~~mermaid
flowchart TD
    A["Receive change request and objective"] --> B["Identify topology and failure domains"]
    B --> C{"Are quorum/replicas still safe if 1 node is taken out?"}
    C -->|"No"| N["NO-GO: restore redundancy first"]
    C -->|"Yes"| D{"Are backup and recovery verified?"}
    D -->|"No"| N
    D -->|"Yes"| E{"Are capacity/SLO/headroom met?"}
    E -->|"No"| N
    E -->|"Yes"| F{"Are dependencies, versions, observability ready?"}
    F -->|"No"| N
    F -->|"Yes"| G["GO: monitored canary/rolling"]
    G --> H{"Are post-step gates met?"}
    H -->|"No"| STOP["STOP / recover / declare incident"]
    H -->|"Yes"| I["Proceed to next step, postflight, and handoff"]
~~~

GO does not mean ignoring risk; it simply means **the defined preconditions are proven**. If an essential condition cannot be measured, the safe default is **NO-GO or requiring explicit exception authority**, never treating “no errors observed” as sufficient proof.

## 5. Five Layers of Preflight Conditions

1. **Topology and data:** replicas, shard coverage, consistency, quorum, replica lag.
2. **Recoverability:** backup/PITR, restore test, snapshot, rollback/rollforward.
3. **Capacity:** CPU, RAM, disk, IOPS, network, replica headroom upon node loss.
4. **Services and dependencies:** latency/error SLOs, driver compatibility, CDC, caches, downstream consumers.
5. **Change governance:** owner, approval, schedule, on-call engineer, stop conditions, monitoring, security/communication.

A checklist that only asks “can the node be pinged?” misses nearly all critical risks.

## 6. Gather Inventory Before Touching the Cluster

A manifest might look like:

~~~yaml
cluster:
  name: commerce-nosql-prod
  engine: example-engine
  engineVersion: "documented-version"
  environment: production
  region: example-region
  failureDomains:
    - zone-a
    - zone-b
    - zone-c
  topology:
    nodes: 6
    shards: 2
    replicationFactor: 3
  owner: database-platform
change:
  id: CHG-2026-503
  objective: rolling-node-maintenance
  targetNode: node-example-2
  startWindow: "2026-11-15T01:00:00Z"
  stopWindow: "2026-11-15T02:00:00Z"
~~~

These values are illustrative; actual topology must be confirmed through **authoritative sources** such as the control plane, cluster metadata, and health endpoints. Do not rely solely on a stale inventory file.

For each node, know:
- Role: leader/follower/primary/replica.
- Zone/rack/failure domain.
- Shards/partitions/slots hosted.
- Software version.
- Data volume and disks.
- Replica/catch-up state.
- Running background jobs.
- Prior maintenance state.

## 7. Failure Domains Matter More Than Node Count

A cluster with 6 nodes where all three replicas of a shard sit on the same rack still risks data or availability loss if that rack fails.

Check:
- Replica placement across zones/racks.
- Network isolation between zones.
- Storage/shared-volume failure domains.
- Whether supporting services share a single point of failure.
- Whether a load balancer/firewall change could affect multiple nodes simultaneously.

**Do not equate “many nodes” with “many independent fault domains.”**

## 8. Pre-Operation Quorum

For a replication group with \(N\) independent voting members, the standard majority threshold is:

\[
Q=\left\lfloor\frac{N}{2}\right\rfloor+1
\]

Examples:
- \(N=3 \Rightarrow Q=2\).
- \(N=5 \Rightarrow Q=3\).

If a three-member group already has one unreachable member, taking another healthy member out of service leaves only **one available vote**, which is insufficient for majority.

However, **do not apply this majority formula blindly to every NoSQL engine**. Cassandra uses replication factor and consistency level per keyspace/datacenter; Redis Cluster has availability rules based on masters/slots/failover; managed services have their own mechanisms. Preflight must rely on the **actual quorum rules of the engine and operation**.

## 9. Safety Margin After Removing a Node

Example of a healthy 3-replica group:

~~~text
Before:
  A=healthy, B=healthy, C=healthy.
  Majority=2.

Maintenance:
  A=offline.
  B=healthy, C=healthy.
  Majority is still met, but there is no margin for another failure.
~~~

If B unexpectedly fails, only C remains and the group loses majority.

So the question is not only “does quorum hold during the operation?” but also:

> **While a node is intentionally taken out of the cluster, does the tolerance for an additional unexpected failure still meet risk policy?**

Some organizations allow a degraded margin within a short window, while others require standby capacity or disallow maintenance when a replica is already degraded. The decision must be explicitly stated and approved, not inferred from a green dashboard.

## 10. Cassandra: Consistency Level Relative to Quorum

For a keyspace with replication factor \(RF=3\) within the target datacenter, `LOCAL_QUORUM` requires the corresponding quorum in the local DC per configuration.

Simple model:
- Three available replicas: redundancy margin exists.
- One replica down: two remain, still able to satisfy local quorum.
- Maintaining another replica: one remains, no longer enough for local quorum.

In multi-datacenter deployments, check **replication strategy and the local datacenter**, rather than summing nodes across the entire cluster. Safety conditions also depend on topology, coordinator, transient replicas, repair state, and actual consistency goals.

**Do not temporarily downgrade all queries to weaker consistency just to push maintenance through** if the application relies on committed invariants.

## 11. Do Not Trust a Single “Cluster Healthy” Label

Aggregated health can hide:
- A specific shard missing a replica.
- A reachable node with large replica lag.
- A primary under very high CPU load.
- A near-full disk.
- A hot partition.
- Ongoing rebalance/repair.
- An expiring certificate.
- A backup that has not been restore-tested in a long time.

Preflight must inspect both **overall status and per-shard/replica/failure-domain status**, plus service dependencies and clients.

## 12. Replication Lag and Catch-Up

A follower may report `UP` while lacking recent writes.

~~~text
Primary latest source position: P1000.
Follower-1: P999.
Follower-2: P850.
~~~

If the primary needs to be changed, a follower at P850 may not be suitable to take over under safety/durability requirements.

Measure:
- Source write position vs. applied/durable position.
- Time lag and byte/entry lag.
- Catch-up throughput.
- Oplog/change-log retention headroom.
- Apply errors and network issues.
- Whether the replica is actually voting/eligible.

Do not rely on a delayed metric reporting “lag=0 seconds” as an absolute guarantee; verify collection timestamps and source state.

## 13. Quorum Alone Does Not Guarantee Zero Loss of Acknowledged Writes

A write acknowledged under weak durability/consistency modes may not yet have reached enough replicas or been persisted as required.

During maintenance/failover:
- Understand write concern, consistency level, and sync/async replication.
- Verify which ACK mode the application actually uses.
- Do not assume leader election preserves all writes automatically.
- Review rollback/replay behavior and client idempotency.
- Use engine-verified commit/durable conditions.

In MongoDB, for example, write concern and read concern must match durability/consistency goals, not merely the presence of three nodes.

## 14. Checkpoints and Recovery Point

Before maintenance, know:
- Is the database currently checkpointing/flushing?
- Is WAL/oplog/commit log retention sufficient for recovery?
- Can a restarted/new node replay within an acceptable time?
- How long would a restore take for the current dataset?
- Are encryption keys and credentials available to open the backup?

**A newly created snapshot is not sufficient on its own** if snapshots lack consistency, the backup chain is broken, or the decryption key is lost.

## 15. An Existing Backup Is Different from a Restorable Backup

A verification matrix:

| Check | Meaning |
|---|---|
| Recent backup job succeeded | Scheduled artifact exists |
| Backup catalog lists all shards/collections | No missing data scope |
| Integrity/checksum verification | Artifact is uncorrupted per verification check |
| Encryption keys accessible with proper permissions | Artifact can be opened |
| Restore drill succeeded | Restored in an isolated environment |
| Post-restore application validation | Business state is actually usable |
| Empirical RPO/RTO | Recovery capability meets requirements |
| PITR/log-chain continuity (if applicable) | Can recover to the target point in time |

**Seeing `backup success` alone proves neither RTO nor that data will restore correctly.**

## 16. RPO and RTO in Preflight

- **RPO (Recovery Point Objective):** the time-measured amount of data loss acceptable upon recovery.
- **RTO (Recovery Time Objective):** the time required to restore service to a defined level.

Suppose:
~~~text
Required RPO <= 5 minutes.
Required RTO <= 30 minutes.
Latest backup: 3 hours ago.
No PITR/log replay available.
~~~

This can be a **NO-GO** for a high-risk operation if the only rollback is restoring that backup.

Do not assume RPO equals the interval between backup jobs when log/PITR mechanisms exist; verify the **proven recoverability** under the actual design.

## 17. A Recovery Point Is Not a Rollback Button

Rolling back application code differs from restoring data:
- A binary rollback may fail to read new schema/metadata.
- Replica set/shard config changes may not be trivially reversible.
- Restoring a snapshot can discard valid writes made after the snapshot.
- Key rotation may cause bidirectional compatibility issues.
- Data migrations may lack an inverse transformation.

The plan should document:
- **Is it rollback-capable or roll-forward only?**
- Rollback trigger conditions.
- Point of no return.
- How new writes will be preserved.
- Who holds decision authority.
- Duration and downstream side effects.

Do not promise “we will restore from backup if it fails” without accounting for newly generated data and business consistency.

## 18. Capacity Headroom When One Node Stops

Suppose three nodes handle traffic relatively evenly:

~~~text
Each node uses roughly 55% capacity on a bottleneck resource.
One node leaves the cluster.
The two remaining nodes must absorb the redistributed load.
~~~

In a simplified model:
\[
\mathrm{LoadPerRemainingNode}
\approx\frac{3\times55\%}{2}=82.5\%
\]

This is only an approximation assuming balanced load and linear capacity. In practice, cold caches, hotspots, compaction, replication, and network limits can make the outcome much worse.

If remaining nodes would hit 85% or were already at 85% before maintenance, losing one node cannot be deemed safe based on quorum alone.

## 19. Disk Headroom and Compaction

Preflight must check:
- Free disk space, plus inode/filesystem limits where relevant.
- Disk read/write latency and saturation.
- WAL/commit log usage.
- Temporary disk needed for compaction/reindex/repair.
- Snapshot or local backup footprint.
- Data growth during the window.
- Recovery/rebalance data copy size.

An LSM engine may need **temporary disk headroom** when rewriting SSTables; a node below 100% full can still run out of space for the operation.

Do not set a single free-disk percentage for every engine. Calculate based on **operation peak usage** and empirical alerts.

## 20. RAM, Caches, and the Cold-Node Effect

After a restart, a node often loses:
- JVM JIT cache/warm code paths.
- Driver/internal connection pools.
- Database buffer/block cache.
- Part of the filesystem cache.
- Loaded indexes/metadata.

Even after the replica catches up on data, p99 may stay elevated due to a cold page cache. Preflight must account for **capacity during post-restart warm-up**, not just steady state across long-running nodes.

If the two remaining nodes are already overloaded, bringing back a cold node may not immediately restore SLOs.

## 21. Network and Fault Domains

Operations such as:
- Partition rebalancing.
- Replica resync.
- Backups to object storage.
- Multi-node repair.
- Building new indexes.

can consume very high bandwidth.

Check:
- Available bandwidth and network error rates.
- Cross-AZ/region traffic costs and limits.
- TLS/certificate trust when connections shift.
- Latency between replicas.
- Other data transfer jobs currently running.

Do not schedule full backups, repairs, and large rebalances simultaneously when they share a network/disk bottleneck without capacity modeling.

## 22. Background Tasks That Commonly Conflict with Maintenance

| Background Task | Overlap Risk |
|---|---|
| Compaction | Disk saturation, write stalls |
| Flush/checkpoint | I/O spikes |
| Repair/anti-entropy | Network/disk load, locks/queues |
| Snapshot/backup | Disk reads and network |
| Reindex | Read scans/CPU/temp disk |
| TTL cleanup | Disk writes, tombstones |
| Shard migration | Replication/copy load |
| CDC catch-up | Log retention/consumer lag |
| Encryption rekey | CPU, key access |
| Large batch import | Hot partitions and backpressure |

Not every job should be stopped; some are required to maintain data safety. **Arbitrarily disabling repair/compaction can be more dangerous than letting them run.** Preflight decides whether to avoid overlap or adjust rates/schedules according to a validated engine runbook.

## 23. Establish an SLO Baseline Before Making Changes

Example:
~~~yaml
slo:
  apiP99Millis: 200
  maxErrorRatePercent: 0.1
  maxReplicationLagSeconds: 15
  maxCdcLagSeconds: 60
  minHealthyReplicasPerShard: "per-engine policy"
baseline:
  sampledWindowMinutes: 30
  workload: "production traffic"
~~~

Thresholds are purely illustrative. Metrics to capture:
- Client latency p50/p95/p99 by operation.
- Success/error/timeout rate.
- Offered/completed QPS.
- Per-node CPU, RAM, disk I/O, network.
- Replica/leader health and lag.
- Write stalls/backlog.
- Cache hit/miss, connection pool pending.
- CDC/exporter lag, retry queues.

**If SLOs are already violated before maintenance, document why GO is still justified**, rather than blaming a subsequent incident on the operation without a baseline.

## 24. Change Freezes and Maintenance Windows

A change request should include:
- Purpose, risk, and urgency.
- Affected clusters/shards/nodes.
- Owner/operator and approver.
- Observers and incident contacts.
- Window start/end times and timezone.
- Change freeze policy (sales events, payday, campaigns).
- Communication plan if impact is expected.
- Step-by-step sequence and maximum duration.
- Stop conditions and rollback/rollforward.
- Ticket links and snapshot/backup references.
- Postflight and handoff plan.

An overnight window does not automatically mean an idle system: backups, ETL, compaction, or traffic from other regions may be peaking.

## 25. Stop Conditions and Decision Authority

Define in advance:
- Who has authority to call STOP?
- Which metrics breaching thresholds trigger a stop?
- If reliable metrics are unavailable, is continuing allowed?
- If a step exceeds expected duration, can the next step proceed?
- If a node has not caught up on replication, can another node be taken down?
- Once past the point of no return, how do we handle it?

**The on-call engineer should not have to invent stop criteria while p99 and replication lag are climbing.**

## 26. Sample Preflight Checklist

~~~text
[ ] Verified target cluster, environment, and node/partition.
[ ] Clear change ticket, approval, owner, and maintenance window.
[ ] Current topology and fault domains confirmed.
[ ] Sufficient replicas/voting members per shard/partition.
[ ] No degraded nodes or lag exceeding thresholds.
[ ] Quorum/consistency remains satisfied if target leaves cluster.
[ ] Headroom for an additional failure meets risk policy.
[ ] Recent backup and restore drill align with RPO/RTO.
[ ] Disk/CPU/RAM/IOPS/network sufficient when node is removed.
[ ] No unassessed conflicting background tasks.
[ ] Driver/protocol/version compatibility verified.
[ ] CDC/log retention/replication catch-up headroom intact.
[ ] Credentials/certificates/roles ready.
[ ] Baseline SLOs and dashboards operational.
[ ] Stop/rollback/rollforward plan has a clear owner.
[ ] Handoff and incident communication channels clear.
~~~

Checkboxes only have value when backed by **verification evidence**, such as query/metric timestamps and internal links. “Checked” does not replace metrics.

## 27. Preflight Must Run Close to Execution Time

If checks run at 09:00 for a 23:00 maintenance window, state may have changed:
- A replica began lagging.
- A backup failed.
- Free disk dropped.
- A node auto-failed over.
- Configuration changed.
- A large migration started.

At minimum, establish:
1. **Planning preflight** ahead of the window to identify remediation work.
2. **Immediate preflight** right before the action.
3. **Per-step preflight** between nodes in a rolling process.

Do not use results from hours earlier as proof that the cluster is still healthy.

## 28. Preflight Should Fail Closed for Critical Conditions

Pseudocode:

~~~text
function assessMaintenance(cluster, target):
    topology = fetchFreshTopology()
    health = fetchFreshReplicaHealth()
    backup = fetchVerifiedRecoveryEvidence()
    capacity = fetchResourceHeadroom()
    baseline = fetchCurrentSLO()
    dependencies = fetchVersionAndJobStatus()

    if anyRequiredEvidenceMissingOrStale():
        return NO_GO("insufficient evidence")

    if not canRemoveTargetWithoutBreakingRequiredQuorum():
        return NO_GO("quorum risk")

    if not meetsRecoveryObjectives(backup):
        return NO_GO("recovery not proven")

    if not capacityEnoughDuringTargetAbsence(capacity):
        return NO_GO("capacity risk")

    if not baselineWithinAllowedConditions(baseline):
        return NO_GO("SLO already degraded")

    if dependenciesConflictOrJobsUnbounded():
        return NO_GO("unsafe overlap")

    return GO_WITH_GATES
~~~

**This is an illustrative algorithm, not a production script.** Engine-specific rules, telemetry correctness, override authorization, and concurrent state changes must be designed and tested separately. Even after GO, continuous observation is required because state can change immediately.

## 29. Do Not Build “One-Click Upgrades” Without Guardrails

Safe automation should:
- Default to dry-run.
- Require explicit environment/cluster/target specification.
- Require approval for production changes.
- Verify freshness of health evidence.
- Never run in parallel across multiple replicas in the same fault domain.
- Persist checkpoints for each step.
- Auto-stop if SLOs, quorum, or telemetry degrade.
- Hold a lock to prevent conflicting maintenance jobs.
- Audit operation/owner/result.
- Never silently accept broad wildcard targets.

Do not confuse `--force` or `ignore_errors` with a solution when preflight fails; it only turns risk into a harder-to-resolve incident.

## 30. Rolling Maintenance Is a State Machine

~~~mermaid
flowchart TD
    P["PRECHECK: GO"] --> C["CANARY / one suitable node"]
    C --> D["DRAIN / remove from traffic if supported"]
    D --> M["MAINTAIN: restart/upgrade"]
    M --> R["REJOIN: health and replica catch-up"]
    R --> V{"POST-STEP gates passed?"}
    V -->|"No"| STOP["STOP + incident/recovery"]
    V -->|"Yes"| N{"More nodes to maintain?"}
    N -->|"Yes"| C
    N -->|"No"| FINAL["POSTFLIGHT + handoff"]
~~~

Drain/rejoin/leader handling steps vary by engine and cluster role. Do not treat a service process being “UP” as passing the gate; verify **replication, query correctness, latency, and capacity**.

## 31. Node Ordering and Leader Role

In many leader–follower models, operators typically handle followers/secondaries first and the primary/leader last **according to the version-specific runbook**.

Reasons:
- Reduce premature primary switches.
- Allow each follower to catch up after restarting.
- Avoid overly reducing voting availability.
- Verify application driver compatibility with mixed versions during an upgrade.

However, do not apply this automatically to every system. Some operations require stepping down/changing leader first; some managed services control ordering themselves. **Always consult the official compatibility and upgrade order for your running deployment.**

## 32. Per-Step Checkpoint Before Moving to the Next Node

A node should only be marked `REJOINED` if:
- Process/service health passes.
- Replica membership and role are valid.
- Data catch-up meets threshold.
- No sustained errors occur.
- Cache/CPU/disk pressure is stable per policy.
- Cluster still holds required redundancy.
- No abnormal background backlog exists.
- Timestamp, operator, and metric snapshot are audited.

If unmet, **halt the rolling sequence**—do not press ahead just because the maintenance window is nearly over.

## 33. Planned Stop vs. Abrupt Failure

Some systems support graceful drain/step-down:
- Block/reroute new traffic.
- Wait for in-flight queries to finish per policy.
- Flush/commit durable data.
- Transfer leadership if needed.
- Deregister the node from service discovery.

Graceful actions lower risk, but **do not replace backups and quorum checks**. Power loss or kernel crashes behave differently; failure drills expose weaknesses that rolling maintenance does not reveal.

Do not apply one generic `drain` command across all NoSQL engines because MongoDB, Cassandra, and Redis have different semantics.

## 34. MongoDB Replica Set: Specific Preconditions

For a replica set deployment:
- Check each member, primary/secondary state, and voting eligibility.
- Check replication lag and oplog headroom.
- Check majority availability after temporarily removing the target.
- Check the application's actual write concern/read concern.
- Check driver failover handling, retries, and connection pools.
- Check FCV/compatibility during upgrades.
- Ensure backups/restore and sharded components if present.

A common read-only probe run from an authorized environment:

~~~javascript
rs.status();
~~~

This example is **only for checking status**, not a substitute for a full preflight. Follow the step-down/restart order for your exact MongoDB version and topology, and avoid inadvertently stepping down the primary when secondaries are not ready.

## 35. MongoDB Sharded Clusters Have Additional Layers

Beyond each shard's replica set:
- Config servers and their quorum.
- Routers (`mongos`) and routing health.
- Shard placement and chunk movement.
- Active balancer/migrations.
- Distributed transaction impact.
- Sharded indexes/compatibility.
- Backup coverage across all shards and config metadata.

Healthy shard replicas are not enough if the config server group is degraded. When rebalancing or replacing a shard, inspect source/destination capacity, migration throttling, and consistency/cutover behavior.

Do not stop the balancer, modify config servers, or move chunks using a generic runbook without understanding version/operation requirements.

## 36. MongoDB Drivers and Application-Side Failover

A replica set may elect a new primary while the application still suffers:
- Stale connection pools.
- Server selection timeouts.
- Retry storms.
- Unsupported driver/version interactions.
- Unsuitable query/read preferences.
- Changes in read-your-writes/freshness behavior.

Post-step checks must measure end-to-end operations and errors, not just `rs.status()`.

Example safe smoke test in an authorized environment:
~~~text
Read known test document.
Perform idempotent test write in dedicated namespace.
Read back with required consistency settings.
Delete dedicated test artifact per policy.
~~~

Do not write test data directly into real customer accounts just to prove a node is alive.

## 37. Cassandra: Node Drain, Repair, and Compaction

In Cassandra, distinguish:
- Node status/membership.
- Token ranges, datacenter, rack.
- Keyspace replication strategy and per-DC RF.
- Consistency level used by the application.
- Pending compaction/flush and disk pressure.
- Repair schedules and anti-entropy status.
- Bootstrap/streaming/decommission progress.
- Tombstone/TTL workload.

Common read-only observation command:

~~~text
nodetool status
~~~

Do not treat `UN` on all nodes as sufficient for maintenance: you must also evaluate repair, disk, write pressure, and token/keyspace distribution. Operations such as drain, restart, repair, or decommission serve very different purposes; apply the exact engine/version runbook.

## 38. Cassandra Has No Single Cluster-Wide “Primary” Like Leader–Follower

Cassandra generally uses multiple replicas per partition rather than a single cluster-wide primary like a MongoDB replica set. Therefore:
- Preflight is governed by RF and consistency level per datacenter.
- Check each keyspace/partition assignment.
- Avoid maintaining replicas needed to serve the same partition concurrently.
- Understand read/write behavior when a coordinator or replica goes down.
- Account for streaming/repair load when the node returns.

Do not apply MongoDB's “secondaries first, primary last” ordering to Cassandra.

## 39. Redis Cluster: Check Slot Coverage and Replicas

Redis Cluster distributes hash slots across masters and replicas. During maintenance:
- Verify all slots are covered per policy.
- Verify master/replica mapping.
- Check failover state and cluster bus/network health.
- Check persistence (AOF/RDB) and durability expectations.
- Check replication offset/lag and backlogs.
- Verify client slot-map refresh/redirect handling.
- Never take down a master and the sole replica for the same slots simultaneously.

Read-only commands may include:

~~~text
CLUSTER INFO
CLUSTER NODES
INFO replication
INFO persistence
~~~

Depending on topology/version/ACL, commands require appropriate privileges. Do not assume six Redis nodes means you can arbitrarily stop two nodes: **what matters is which nodes own which slots and their replicas**, not just total live node count.

## 40. Redis Sentinel and Standalone Differ from Redis Cluster

With Redis Sentinel, master election and primary/replica monitoring work differently from Redis Cluster; standalone Redis has no equivalent automatic multi-node failover.

Do not run a generic checklist that skips:
- Do Sentinels have configured quorum?
- Are replicas fresh enough for failover?
- How does application reconnect/failover behave?
- Are AOF/RDB persistence and RPO acceptable?
- What is the memory/eviction impact of TTL-heavy workloads?

Do not run `FLUSHALL`, clear caches, or reset persistence as a standard maintenance step without explicit change scope; doing so can trigger a cache miss storm on the source database.

## 41. CouchDB: Replication, Quorum, and Revision Conflicts

In CouchDB or similar distributed document stores:
- Check node membership, shard placement, and replication health.
- Evaluate consistency/write quorum under the actual topology.
- Monitor replication backlog and conflict revisions.
- Check `_changes` checkpoints and retention/replay.
- Distinguish document deletion, tombstones, and purge.

After an operation, do not just test whether a document is readable: check **replication convergence**, conflict policy, update visibility, and access permissions.

Engine semantics differ; do not map MongoDB oplog or Cassandra repair mechanics directly onto CouchDB.

## 42. DynamoDB and Managed NoSQL Services

With DynamoDB and similar managed services, users do not directly restart underlying storage nodes the way they do in self-managed clusters.

What users **still control**:
- Table/index changes, capacity modes, and autoscaling.
- Global table replication/access strategy.
- PITR/backup/restore tests.
- Streams and consumers/checkpointing.
- IAM/KMS policies.
- TTL, export/import, backfill.
- SDK retries and client connection pools.
- Service quotas, throttling, and alarms.

Preflight before changing indexes, bulk imports, capacity, or security settings still requires checking:
- Expected workload and quotas.
- Backup recovery.
- Table/index status.
- Cost budget.
- Replication/stream lag.
- Rollout/rollback/rollforward.

Do not assume a managed service eliminates all maintenance risk or automatically provides application-level workflow consistency.

## 43. Do Not Change Consistency/Durability Just to “Pass the Gate”

When a node is degraded, a team may be tempted to:
- Lower write concern.
- Use a weaker consistency level.
- Disable fsync/durability.
- Temporarily skip read-repair/repair.
- Increase timeouts indefinitely.

These changes may raise request success counts, but they **alter the very data contract** the application depends on.

If a formal degraded mode is unavoidable, it must be designed, tested, approved, and communicated beforehand—never improvised just to turn a checklist green.

## 44. Compatibility Before Rolling Upgrades

Confirm:
- Current and target database versions.
- Whether the upgrade path supports skipping multiple major versions.
- Whether mixed-version clusters are allowed during the rolling window.
- Driver/client library compatibility.
- Protocol/schema compatibility.
- Downgrade restrictions and feature activation.
- Security ciphers, certificates, and IAM changes.
- Backup tool and monitoring connector compatibility.
- Node OS/filesystem/storage constraints.

Some cluster-level feature activations can render **downgrading back to the old binary unsupported**. Call out the **point of no return** explicitly in the plan.

Do not use “last week's staging upgrade worked” as sole proof if production differs in version, topology, or data size.

## 45. Index Builds and Schema/Data Migrations

Preflight for indexing/reindexing:
- Which query workload will use the new index?
- Expected index size?
- CPU/RAM/disk and write I/O headroom?
- Is the build online or blocking in this engine/version?
- Can it be paused/canceled? Side effects?
- How does the build affect replication/CDC?
- Any overlap with background compaction/backup?
- Plan cache/query behavior after the build?
- Application rollout compatible with old/new schemas?

For large data migrations, consider **expand–migrate–contract**, dual-read/dual-write if needed, idempotent backfill, and progressive cutover. Do not assume reverting schema changes rolls back transformed data.

## 46. Backfills and Batches Need Bounds

A sound backfill includes:
- Stable cursors/checkpoints.
- Bounded batch size/concurrency.
- Throttling based on source CPU/disk/latency.
- Idempotent updates.
- Processed/skipped/failed metrics.
- Retry budgets and dead-letter/reconciliation handling.
- Semantics for DELETE/TTL during the backfill.
- Stop conditions when SLOs or replica lag rise.

A bulk job can cool caches, amplify reads, or overwrite newer versions if source version guards are missing.

**Backfills are cluster operations just as risky as restarts**, especially when executed on live data.

## 47. CDC Consumers and Retention Headroom

Before maintaining a source or relay:
- Know stored cursors/resume tokens and checkpoints.
- Check lag against current source log retention.
- Calculate maximum tolerable offline duration.
- Have a snapshot/bootstrap strategy if cursors expire.
- Evaluate connector/SDK schema compatibility.
- Check outbox backlogs and consumer idempotency.

A consumer offline for too long may **be unable to resume from its old checkpoint** if source logs were purged. Do not blindly resume from `latest` and assume projections remain complete; rebuild/reconcile instead.

CDC is not a substitute for backups, and backups may not hold all the history consumers require.

## 48. Backups and Security Must Not Be Separated

Backups may contain sensitive documents in full. Before creating or moving them:
- Check KMS/keys/certificates validity.
- Least-privilege IAM roles.
- Encryption in transit and at rest.
- Data residency/scope compliance.
- Access auditing for exports/restores.
- Retention/legal hold/deletion policies.
- Never copy unprotected production PII into staging.

When rotating credentials or encryption keys, confirm **older backups can still be decrypted/restored per policy**; revoking keys prematurely can render backups unusable.

## 49. Security Preflight for Permission/Certificate Changes

Example TLS certificate rotation:
- Check certificate validity/SAN/CA chain.
- Verify older clients trust the new CA.
- Check expiration timestamps and rotation overlap.
- Check clock drift.
- Verify mTLS identities/ACLs.
- Verify secret deployment to the exact target nodes.
- Have a rollback plan if handshake errors spike.
- Never log private keys into logs or tickets.

Example DB credential rotation:
- Identify all services/consumers/jobs using the credential.
- Support old/new identities concurrently for an overlap period if policy allows.
- Roll over consumers with a canary.
- Monitor connection errors and access denied events.
- Revoke the old credential after verification.
- Fully audit permission changes.

## 50. Schedule Maintenance Around Business Impact

Do not look solely at low CPU. You may need to avoid:
- Peak traffic in other time zones.
- Billing/settlement windows.
- Campaigns, sales, releases, imports.
- Data warehouse/ETL batches.
- Reconciliation/backup runs.
- Periods when primary on-call staff are unavailable.

A good maintenance window has **an accountable owner and open communication lines**, not just a period when nobody is watching.

## 51. Canaries and Blast Radius Limits

When a change can be applied per node:
1. Pick a representative yet low-risk canary node/unit.
2. Run immediate preflight.
3. Apply one unit of change.
4. Wait for full rejoin/catch-up and check SLOs.
5. Evaluate metrics/alerts.
6. Expand step by step if conditions hold.

If a change cannot be canaried (cluster-wide config or an irreversible schema feature), run **equivalent staging tests and stricter risk reviews**. Do not force a fake canary when semantics do not allow it.

## 52. Concurrency Limits

Rolling does not mean patching batches of nodes simultaneously.

Check:
- Do two nodes hold replicas of the same shard?
- Would one node per AZ go down concurrently?
- Is there already a fault in the same group?
- How many shards would lose quorum if an automation job runs faster than expected?
- Has the previous node's rejoin lag returned to acceptable bounds?

An example policy:
~~~text
maxUnavailablePerReplicaGroup = 1
```

This is purely conceptual; the actual limit depends on RF, quorum, engine semantics, failure domains, SLOs, and risk tolerance.

## 53. Failure Injection and Drills

Before high-risk operations, gather evidence from test environments:
- A replica dies unexpectedly while another node restarts.
- Brief network partition.
- Near-full disk during compaction.
- Backup source I/O throttling.
- CDC relay checkpoint loss.
- Client reconnect after failover.
- Binary/version rollback.
- Isolated snapshot restore.

**Do not inject destructive faults into production just to tick a checklist** unless there is an approved chaos testing program with dedicated scope and safety controls.

## 54. Monitoring During Maintenance

A useful dashboard covers:

| Layer | Metric/Condition |
|---|---|
| API client | Completed QPS, p95/p99, timeout/error |
| Database | Read/write latency, queue, locks/stalls |
| Replica | Member state, lag, role, voting/quorum |
| Shards/partitions | Coverage, hotspots, distribution |
| Resources | CPU, memory, disk free, IOPS, network |
| Background | Compaction/repair/rebalance/backup backlog |
| Security | Auth failures, TLS errors, role changes |
| Data pipeline | CDC/outbox consumer lag |
| Application | Cache misses, driver pool pending/retry |
| Business | Known invariant checks, test transaction outcomes |

Use **predefined alert thresholds**, rather than eyeballing one chart and making gut decisions.

## 55. Do Not Look Only at Average Latency

Maintenance can cause:
- Normal p50.
- Sharp p99 spikes during failover.
- Timeouts for a subset of users/tenants.
- Localized failures on a hot shard.

Break down metrics by operation/cluster/shard with bounded cardinality, while watching **tail latency, error rates, and per-node/per-tenant impact** subject to privacy constraints.

An API returning success for most requests can still breach SLO if a small subset experiences sustained errors.

## 56. Sample Stop Conditions

Example—**not standard thresholds**:

~~~text
STOP if:
  - required quorum or replica coverage is no longer met.
  - any write-ack consistency guarantee is violated.
  - p99 or error rate breaches limits over defined windows.
  - replication/CDC lag exceeds threshold or grows unboundedly.
  - disk approaches the operation safety threshold.
  - previous node has not fully rejoined.
  - backup/recovery evidence is invalidated by the change.
  - critical telemetry is lost or untrustworthy.
  - a security incident occurs.
```

Upon STOP:
1. Halt the next step.
2. Preserve evidence/metrics.
3. Evaluate rollback vs. rollforward.
4. Page owners/incident channel.
5. Do not run ad-hoc “force” commands without a runbook.

## 57. A Successful Restart Does Not Mean Recovery Is Complete

A service process coming back UP does not guarantee:
- The replica has caught up.
- All shards/slots are adequately served.
- Caches are warm.
- Application drivers have reconnected.
- SLOs have stabilized.
- CDC consumers have not missed events.
- Backups and observability still function.

Post-step validation therefore tracks **time-to-first-success**, **time-to-SLO**, **time-to-replication-caught-up**, and **background backlog**. The first HTTP 200 is not enough to conclude recovery.

## 58. Postflight Checklist

~~~text
[ ] All expected nodes/shards/replicas are in the proper state.
[ ] Quorum and fault tolerance have returned to target levels.
[ ] Data catch-up completed within thresholds.
[ ] Real-path API read/write smoke tests pass.
[ ] p95/p99/error rates returned to SLO/baseline.
[ ] Driver pools, retry counts, and cache health are normal.
[ ] Disk/CPU/network show no sustained backlog.
[ ] Compaction/repair/backup schedules remain active.
[ ] CDC/outbox/stream consumers kept valid checkpoints.
[ ] TLS/credentials/IAM operate within approved scope.
[ ] Backups/PITR continue on schedule.
[ ] Application invariants and data counts are sound.
[ ] Change ticket records timestamps, actual outcomes, and exceptions.
[ ] Monitoring/alerts restored and handoff completed.
~~~

Postflight also requires a **stability observation period**, not merely an immediate post-restart snapshot.

## 59. Smoke Tests Must Be Properly Scoped and Safe

Examples:
- GET a test document in a dedicated namespace.
- Conditional update with expected version on a test object.
- Read-after-write per consistency policy.
- Verify TTL/CDC events for test data if applicable.
- Verify a critical indexed query.
- Verify `AUTHORIZATION_DENIED` for invalid access when authorized to test.

Do not modify or delete production customer records as an improvised probe. Smoke tests need cleanup, idempotency, and explicit authorization.

## 60. Tracing Data Correctness After Migration

A data backfill/migration should include:
- Before/after record counts with deltas explained.
- Business invariant sampling.
- Hash/checksum/aggregate reconciliation where appropriate.
- Source version guards.
- Handling of deletes/TTL/updates during copy.
- Error/dead-letter queues.
- Per-partition/per-tenant canaries.
- Dual-read/dual-write state if applicable.

**Matching record counts alone do not prove two datasets contain identical data**, especially under concurrent updates and denormalization.

## 61. Rollback, Rollforward, and Recovery

Three distinct paths:

| Approach | When Appropriate | Risk |
|---|---|---|
| Config/binary rollback | Version still supports reversal | Schema/feature compatibility |
| Rollforward fix | Past an irreversible step | Must deploy a new fix |
| Data restore/rebuild | State corrupted or lost | May lose post-snapshot writes; needs reconciliation |

The plan must specify **who makes the call**, blast radius, downstream impact, and timing. If RPO/RTO cannot be met via restore, stronger preventive safeguards must be in place before GO.

## 62. Common Mistakes

| Mistake | Why It Is Dangerous | Right Approach |
|---|---|---|
| Looking only at a green dashboard | Hides shard/replica lag | Per-group checks |
| Pre-restart quorum alone is enough | Ignores post-removal state | Failure simulation |
| Many nodes means safe | May share a failure domain | Placement review |
| Backup success = restorable | Restore never tested | Recovery evidence |
| Checking only 10% disk free | Compaction needs temp space | Peak operation headroom |
| Last upgrade succeeded | Topology/data/version differ | Fresh preflight |
| Stopping two replicas at once | Loses quorum/slot coverage | Rolling gated |
| Process UP means healthy | Lag/cache/clients unrecovered | Post-step gates |
| Skipping CDC checks | Consumers lose resume cursor | Retention/catch-up |
| Disabling compaction/repair for relief | Builds consistency/debt risk | Risk assessment |
| Forcing past preflight failure | Bypasses safeguards | NO-GO and escalation |
| Weakening consistency to avoid errors | Alters data contract | Pre-approved degraded mode |
| Backup restore is a simple rollback | Loses newer writes | RPO/reconciliation |
| Forgetting config servers/routers | Sharded clusters are multi-layered | Full topology |
| Using MongoDB order for Cassandra | Different replication models | Engine-specific runbook |
| Stopping a random Redis node | Loses slots/replicas | Slot/role mapping |
| Managed DB needs no preflight | Index/IAM/capacity risks remain | User-controlled changes |
| Yesterday's checklist is enough | State drifts | Immediate preflight |
| No STOP conditions | On-call guesses in panic | Explicit gates |
| Not saving evidence | Hinders incident investigation | Change logs/metrics |
| Measuring only mean latency | Hides p99 spikes | Tail/error metrics |
| Night windows are always idle | Backups/ETL/global traffic | Full schedule check |
| Flushing production cache to “rewarm” | Cache miss storm | Throttled prewarm |
| Security changes untested on clients | TLS/IAM breaks connections | Canary/dual-key |
| Ignoring backup/spool privacy | Exposes sensitive data | IAM/encryption/retention |
| “Once GO, run everything” | State changes at every step | Recheck after each |
| Running automation without locks | Colliding changes | Exclusive maintenance lease |

## 63. A Typical Maintenance Runbook

~~~text
PHASE 0 — PLAN
  Define change, target, window, owner, SLO, rollback, point-of-no-return.
  Review topology, versions, dependencies and failure domains.
  Verify recovery objectives and permissions.

PHASE 1 — IMMEDIATE PREFLIGHT
  Fresh topology, replica/quorum/slot coverage.
  Replica lag, disk/CPU/network headroom.
  Recovery evidence, no conflicting jobs.
  Baseline SLO, alerts, CDC/stream headroom.
  GO/NO-GO decision recorded.

PHASE 2 — CANARY / ONE UNIT
  Drain/stepdown only by engine-specific runbook.
  Apply maintenance to one safe target.
  Rejoin, catch up, warm.
  Check correctness and SLO; STOP on gate failure.

PHASE 3 — ROLL
  Recompute safety margin before every next target.
  Never proceed with unresolved degraded state.
  Record steps, metrics and decisions.

PHASE 4 — POSTFLIGHT
  Validate topology, data, SLO, background queues.
  Verify backups/streams/security.
  Handoff, debrief and update runbook.
~~~

This is a **mental framework**, not a substitute for official commands and guidance per engine and version.

## 64. Practice Exercises

### Exercise 1 — Three-Replica Quorum State

A group of 3 voting replicas requires a majority of 2. One node is already down, and the operator wants to reboot a healthy node. Explain the GO/NO-GO decision, the impact of proceeding anyway, and what must be restored first.

### Exercise 2 — Second-Failure Risk

All three replicas are healthy and one node needs a reboot. After removing that node, the system retains 2/3 quorum. Assess tolerance for an additional failure and propose a risk policy for the maintenance window.

### Exercise 3 — Failure Domains

A shard has three replicas, but all three reside in the same AZ. What preflight checks expose this risk, and what new placement should you propose?

### Exercise 4 — Cassandra LOCAL_QUORUM

With RF=3 in a DC, one replica is down and another is scheduled to drain. Explain the impact on `LOCAL_QUORUM` without mixing replica counts from other DCs.

### Exercise 5 — Redis Slots

A Redis Cluster has three masters, each with one replica. One replica of master A is already down. What happens if master A is rebooted? What must be checked first?

### Exercise 6 — Replication Lag

The primary is at position P1000, and two followers are at P999 and P850. Propose leader failover/maintenance criteria, data catch-up checks, and why zero write loss cannot be promised under weak write concern.

### Exercise 7 — Backup vs. Restore

A backup job reports success, yet no restore has ever been run. Build a checklist proving artifact integrity, encryption keys, RPO/RTO, and application data validity.

### Exercise 8 — RPO/RTO

Required RPO is 5 minutes and RTO is 30 minutes; the latest backup is 3 hours old with no PITR. Analyze GO/NO-GO for an irreversible migration.

### Exercise 9 — Disk Headroom

A node has 12% free disk left, and compaction/reindexing is expected to require substantial temporary bytes. Describe how to estimate peak usage and define stop conditions without using arbitrary percentage rules.

### Exercise 10 — Capacity on Node Loss

Three nodes each run at roughly 55% load. Assuming load distributes evenly across two nodes during maintenance, estimate the new utilization percentage and state assumptions that could make real-world results diverge.

### Exercise 11 — Cold Cache After Restart

The replica has caught up, yet p99 remains high because page caches are cold. Propose warm-up/canary steps and metrics to decide when to proceed to the next node.

### Exercise 12 — Background Overlap

Backup, repair, and compaction all run at 02:00. Design a disk/network risk matrix and rescheduling strategy without arbitrarily disabling data-protection jobs.

### Exercise 13 — Immediate Preflight

A checklist was completed 12 hours before the window. Why is that insufficient? Design checks that must be captured right before execution.

### Exercise 14 — GO/NO-GO Automation

Write fail-closed pseudocode for when topology, backup evidence, replica lag, or SLO metrics are missing/stale. Describe how overrides should be audited.

### Exercise 15 — Rolling State Machine

Diagram PRECHECK → DRAIN → MAINTAIN → REJOIN → VALIDATE → NEXT, defining STOP conditions and checkpoints.

### Exercise 16 — MongoDB Replica Set

Create a preflight for a 3-node replica set with one lagging secondary. Distinguish `rs.status()`, actual write concern, and upgrade/stepdown conditions.

### Exercise 17 — MongoDB Sharding

A sharded cluster has healthy shard replicas, but the config server group is degraded. Why shouldn't you look only at the shard dashboard?

### Exercise 18 — MongoDB Application Behavior

After a primary switch, the driver generates elevated timeouts and retries. What postflight checks are needed at the Java application layer?

### Exercise 19 — Cassandra Repair

Why shouldn't you disable repair and shrink tombstone grace periods just to keep I/O low during maintenance? Explain the consistency consequences.

### Exercise 20 — Redis Sentinel vs. Cluster

Compare failover/quorum/slot preflight checks for Redis Sentinel, Redis Cluster, and standalone. Do not use a single shared command across all three.

### Exercise 21 — Managed Databases

A team uses DynamoDB and does not restart nodes directly. List the index, capacity, backup, Global Tables, IAM, KMS, and Streams operations that still require preflight.

### Exercise 22 — CDC Lag

A consumer will be offline during an upgrade while its checkpoint nears source log retention limits. Design a strategy to avoid data loss or re-bootstrap via snapshot/catch-up.

### Exercise 23 — Version Compatibility

A cluster on version X wants to upgrade to Z, skipping Y. What questions must be verified regarding mixed versions, FCV, drivers, and downgrade restrictions?

### Exercise 24 — Certificate Rotation

Design a preflight/canary and rollback plan for a new TLS certificate, covering CA trust, expiry, clock drift, and un-updated applications.

### Exercise 25 — Schema Migration

A migration renames/moves a field and backfills 20 million live documents. Design idempotent batches, source version guards, stop conditions, and reconciliation.

### Exercise 26 — Failure Drill

During a rolling node restart, another node fails abruptly. What cluster behavior do you expect, who calls STOP, and when is an incident escalated?

### Exercise 27 — Runbook Stop

After the second step, replication lag climbs continuously and p99 breaches thresholds. Write the exact sequence to halt, preserve evidence, diagnose root cause, and decide rollback vs. rollforward.

### Exercise 28 — Recovery Time

A restarted node returns HTTP 200 after 15 seconds, yet takes 12 minutes to return to p99 SLO. Which recovery time do you report and what metrics are required?

### Exercise 29 — Data Correctness

Reindexing finishes with matching record counts. Why must you still check source versions, deletes/TTLs, and sample business invariants?

### Exercise 30 — Maintenance Governance

Draft a change request specifying owner, approval, scope, window, affected tenants, stop conditions, backup refs, and handoff.

### Exercise 31 — Audit and Security

Credentials were rotated, yet a batch consumer still uses the old key. Design overlap, failure checks, revocation, and auditing.

### Exercise 32 — Rollback vs. Restore Differences

After a migration, 45 minutes of new data have been written. Why can restoring a pre-migration snapshot violate RPO and cause downstream divergence? Propose a reconciliation approach.

### Exercise 33 — Multi-Platform Maintenance Design

A platform runs MongoDB replica set/sharded data, a Cassandra activity store, a Redis Cluster cache, DynamoDB managed tables, and Java services. Plan:

1. Topology inventory, shard/partition/slot coverage, and failure domains.
2. Quorum/consistency safety per engine.
3. Backups, PITR, restore drills, and RPO/RTO.
4. Disk/CPU/memory/network headroom.
5. Compaction/repair/backup/CDC interference.
6. Version/driver/TLS/IAM compatibility.
7. Rolling/canary sequence and per-step gates.
8. SLO/error/lag/capacity dashboards.
9. Stop criteria, rollback/rollforward, and incident escalation.
10. Postflight integrity checks and handoff.

### Exercise 34 — Critiquing a Flawed Plan

A team writes:

~~~text
Cluster is green so we can restart two nodes at the same time.
No backup needed because cloud disks already have automatic snapshots.
If follower lag is high, lower consistency to the weakest level.
Turn off compaction and repair to reduce load.
If the CDC cursor is lost, resume from latest.
Once the process is UP after restart, consider it done.
No need to check client drivers or p99.
Roll back by restoring a snapshot from three days ago.
```

Identify each flawed assumption, its impact, the corresponding GO/NO-GO condition, and rewrite a safe maintenance plan.

---

**Conclusion:** Scheduled maintenance for a NoSQL cluster must be treated as **a controlled state change on a live stateful system**, not a checklist of scheduled commands. Before each operation, verify **topology/failure domains, post-removal quorum and replica coverage, data/replication lag, restorable backups, RPO/RTO, capacity headroom, SLOs, background tasks, compatibility, security, and decision authority**. During execution, use **checkpointed canaries or rolling steps**, stop immediately if any gate fails, and evaluate rollback/rollforward based on actual engine capabilities. Afterward, verify **data integrity, applications, CDC, backups, security, and tail latency**, not merely process health. **GO/NO-GO grounded in fresh evidence and engine-specific runbooks** keeps maintenance on schedule while protecting availability, data durability, and recoverability when an unexpected failure strikes.
