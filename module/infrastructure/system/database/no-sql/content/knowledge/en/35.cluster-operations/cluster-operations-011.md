# Rolling Upgrades, Version Compatibility, and Rollback Plans

## 1. The Problem: Upgrading NoSQL Is Not Just Swapping Software Versions

A NoSQL cluster runs stably across six nodes, three availability zones (AZs), and millions of requests per day. The operations team wants to upgrade from an older version to a newer version to receive security fixes and query enhancements. There are two approaches:

```text
Unsafe without an alternative strategy:
  Stop all nodes
      |
      v
  Install new version everywhere
      |
      v
  Restart cluster
```

and:

```text
Controlled rolling upgrade:
  Preflight + backup + compatibility checks
                    |
                    v
       Upgrade one eligible node
                    |
                    v
        Verify health and SLO gates
                    |
                    v
          Move to next node
                    |
                    v
     Finalize cluster-wide features
```

The second approach helps keep the service running, but **does not automatically guarantee zero downtime**. If upgraded out of order, if quorum is lost, if insufficient replicas remain, if data formats change too early, or if clients are incompatible, the entire cluster can still go down even though only one node is restarted at a time.

This lesson belongs to the **Cluster Operations** chapter of **NoSQL Database**, focusing on three practical capabilities:

1. Designing **rolling upgrades** tailored to cluster topology and availability constraints.
2. Verifying **version compatibility** not only between servers, but also across protocols, storage, schemas, drivers, and integrated systems.
3. Building **rollback/recovery plans** grounded in points of no return, backups, and data written during the rollout.

The ultimate objective is moving the cluster to the target version **while preserving correctness, availability, security, and recoverability requirements**.

## 2. Distinguishing Rolling Upgrade, Rolling Restart, Migration, and Rollback

| Term | Meaning | What Must Be Checked |
|---|---|---|
| Rolling restart | Restarting nodes in stages, potentially on the same version | Quorum, replica health, client routing |
| Rolling upgrade | Changing versions per node/group, tolerating a mixed-version phase | Version path, protocol, storage compatibility |
| Canary upgrade | Upgrading one representative node/small group and observing before expanding | Blast radius, real workload, rollback |
| In-place upgrade | Upgrading software on existing nodes/disks | Is rollback/downgrade genuinely supported? |
| Blue-green migration | Standing up a new cluster then shifting traffic/data | Dual-write/CDC, cutover, consistency, and cost |
| Logical/data migration | Changing schemas, partition keys, indexes, or data | Backfill, verification, forward/backward compatibility |
| Downgrade | Running an older version against data/metadata touched by a newer version | **May be prohibited or unsafe** |
| Application rollback | Reverting app/driver/config to a previous release | Can the old app read/write the new schema? |
| Restore/failback | Returning to a backup/older cluster under a data recovery plan | RPO/RTO, newly generated writes, reconciliations |
| Roll forward | Patching bugs and continuing to a supported release instead of downgrading | Preserves data, bounds further risk |

**Do not use “rollback” as a vague blanket action.** Specify clearly whether you are reverting the **application version**, **database binary**, **feature flag**, **topology**, **schema**, or **full data state from backup**.

### 2.1. Why Does an Upgrade Differ from a Restart?

When restarting the same binary, old and new processes do not necessarily differ in schema or protocol. During a rolling upgrade, the cluster can contain **two versions simultaneously**, which must be explicitly vendor-supported in the chosen upgrade direction.

### 2.2. Why Might Backout Not Be a Downgrade?

If the new version has converted on-disk formats or feature compatibility levels, reinstalling the old binary **may fail to start** or corrupt data. Valid recovery paths may instead be patching forward on the new release, provisioning a new cluster from backup, or failing back over pre-designed replication/CDC.

## 3. What Phases Comprise a Rolling Upgrade?

General model:

```text
DISCOVER
  |
  v
PLAN / COMPATIBILITY MATRIX
  |
  v
BACKUP + RESTORE DRILL
  |
  v
PRE-FLIGHT HEALTH GATE
  |
  v
CANARY NODE / CANARY GROUP
  |
  v
MIXED-VERSION WINDOW
  |
  +-- [failure] --> PAUSE / MITIGATE / APPROVED RECOVERY
  |
  v
ROLL THROUGH TOPOLOGY
  |
  v
VERIFY ALL NODES
  |
  v
ENABLE NEW FEATURES / FORMAT (only if planned)
  |
  v
POST-UPGRADE VALIDATION + HANDOFF
```

### 3.1. Break Work into Explicit Checkpoints

Each step must have entry criteria, completion evidence, an owner/system authorized to approve the next step, and a handling path if checks fail.

### 3.2. Mixed-Version Should Not Drag On Unintentionally

Many databases only support mixed-version clusters **during a temporary upgrade window**. Running mixed-version for weeks can expose subtle incompatibilities or violate support matrices.

### 3.3. Finalization Is a Separate Phase

Some products defer enabling feature compatibility levels, raising protocol floors, updating schemas, or adopting new storage formats until the entire cluster is upgraded. This is typically the **critical boundary for rollback**.

## 4. Defining “Zero Disruption” with Concrete SLOs

Never promise “zero downtime” simply because nodes are restarted one by one.

An example SLO:

```text
During the maintenance window:
  Availability of GetOrderById >= 99.9%
  p99 read latency <= 200 ms
  p99 write latency <= 400 ms
  Successful write acknowledgements retain durability policy
  No lost confirmed writes
  No cross-tenant data access
  CDC/search freshness lag <= 2 minutes
```

These values are illustrative, not a default commitment for any NoSQL system.

### 4.1. Availability Has Multiple Scopes

- HTTP/API availability.
- Database read availability.
- Database write availability.
- Strong/transactional operation availability.
- Search/index availability.
- CDC/analytics availability.
- Quorum/consensus availability.

A cluster may still serve eventual reads while failing quorum writes; therefore, a single `healthy=true` flag cannot replace per-operation checks.

### 4.2. Post-Restart Latency

A rejoining node may experience cold caches, compaction, index warm-up, replica catch-up, and connection storms. The API does not necessarily recover p99 the moment the process reports `READY`.

### 4.3. Correctness Is a Mandatory Guardrail

Do not lower read/write concern or skip conditional checks solely to preserve throughput when business requirements forbid it. A clean p99 chart paired with contract-violating stale reads is not a successful upgrade.

## 5. Calculating How Many Nodes May Leave the Cluster

Suppose a quorum cluster has \(N\) voters and majority \(Q\):

\[
Q=\left\lfloor\frac{N}{2}\right\rfloor+1
\]

For example, with \(N=5\):

\[
Q=3
\]

When all voters are healthy, pure vote math allows losing at most two voters while three remain. **Yet that number is not automatically the safe rolling-upgrade concurrency limit**, due to:

- Another node failing unexpectedly.
- Data replicas not matching consensus voters 1:1.
- Shard leaders concentrated on a single node.
- Different replica factors/placement across zones.
- Writes requiring all replicas or something stricter than majority.
- Ongoing rebalances/repairs reducing redundancy.
- Application traffic requiring headroom while a node is absent.

### 5.1. Quorum Differs Across Systems

MongoDB replica-set voting majority differs from Cassandra `LOCAL_QUORUM` for a token range; DynamoDB as a managed service does not expose individual nodes for operators to reboot. Never apply the same formula across all engines.

### 5.2. Check Before Every Node

A conservative rule:

```text
Before taking node X offline:
  Required quorum still available if X unavailable?
  All affected shards/ranges retain required replicas?
  At least one unexpected failure margin remains?
  Remaining nodes can handle traffic?
  Recovery path of X is known?
```

### 5.3. Never Use RF=3 as Proof That Any Two Nodes Suffice

If replicas are unevenly placed or one replica is already stale/down, taking a node down for maintenance can prevent specific data ranges from meeting their consistency level. Inspect topology and health **per partition/shard/range and per datacenter**.

## 6. Capacity Headroom and Bottlenecks When a Node Leaves

A preliminary calculation:

```text
6 nodes, evenly distributed traffic:
  steady CPU per node = 50%
  1 node offline -> traffic spread across 5 nodes
  approximate CPU per surviving node = 50% × (6/5) = 60%
```

This is strictly a linear approximation, excluding load skew, cache misses, elections, compaction, or recovery overhead.

### 6.1. Near-Threshold Example

If steady CPU is already 85%, losing 1/6 of capacity yields:

\[
85\%\times\frac{6}{5}\approx102\%
\]

Even in this simplified model, zero headroom remains. Never begin a rolling upgrade assuming “it will balance out.”

### 6.2. Capacity Beyond CPU

- Network bandwidth can saturate as traffic shifts.
- Disk latency can spike during recovery.
- Connection pools can saturate as clients reconnect.
- Remaining nodes' JVM heap/GC can climb due to cache misses.
- Leader elections can temporarily concentrate writes.
- Cross-AZ traffic can rise and incur extra cost.

### 6.3. Measure Capacity Against SLOs

Do not rely solely on average CPU. Track successful goodput, p99, error/throttle rates, queue age, per-shard hotspots, and replication lag under simulated node loss.

## 7. Compatibility Is More Than “Old Server Talks to New Server”

There are at least eight compatibility axes:

| Axis | Question |
|---|---|
| Server-to-server | Can both versions exchange replication/gossip/consensus safely? |
| Wire protocol | Are encodings, opcodes, and feature negotiation compatible? |
| Client driver/SDK | Does the Java driver support both old and new servers? |
| On-disk format | Can the old binary read storage modified by the new version? |
| Cluster metadata | Are routing, shard, index, or feature flags upgraded? |
| Schema/data | Can the old app read new documents, types, indexes, and tombstones? |
| Security/transport | Are TLS, cipher suites, auth mechanisms, and cert policies still compatible? |
| Ecosystem | Do CDC connectors, backup agents, monitoring exporters, and search sinks support it? |

### 7.1. Bidirectional Compatibility vs. Unidirectional Compatibility

You can encounter cases where **the new server understands old data**, yet **the old server does not understand data written by the new server**. Such an upgrade is forward-compatible, which does not imply safe downgrade.

### 7.2. Version Matrices Must Come from the Vendor

Never assume “one minor version apart guarantees a rolling upgrade.” Some products allow skipping multiple versions, while others require intermediate hops or strict conditions for mixed-version operation.

### 7.3. “Compatible” Statements Need Scope

Writing:

```text
Server 6.x -> 7.x: supported rolling upgrade
ONLY after intermediate version, all nodes healthy,
and featureCompatibilityVersion remains old until finalization.
```

is merely an **illustrative phrasing template**; it does not assert those version numbers apply to any specific product. Populate your matrix from the official documentation for your **exact engine, edition, OS, and distribution**.

## 8. Build a Compatibility Matrix Before Starting

A table to complete for an actual cluster:

| Component | Current | Target | Mixed Supported? | Conditions |
|---|---|---|---|---|
| NoSQL server | A.B.C | A.D.E | Must verify | Official supported path |
| Storage format | F1 | F2? | Must verify | Automatic format conversion? |
| Java driver | J1 | J2 | Must verify | API/protocol/auth |
| JDK/JVM | 17 | 21? | Must verify | Driver + application support |
| CDC connector | C1 | C2? | Must verify | Log/resume token/schema |
| Backup tool | B1 | B2? | Must verify | Restore into target version |
| Exporter | E1 | E2? | Must verify | Metric names/permissions |
| Security protocol | TLS config | TLS config | Must verify | Cert/ciphers/client |
| OS/kernel/container | Base image X | Y | Must verify | Native dependencies |
| Client application | API v1 | API v2 | Must verify | Old/new schema coexistence |

### 8.1. Record Sources and Verification Dates

In production runbooks, every critical row should cite the vendor document URL/title, version, and date verified. Compatibility can change in patch releases or managed service policies.

### 8.2. Test Instead of Only Reading the Matrix

A support matrix is necessary but insufficient; staging tests with realistic data and drivers remain essential to uncover applications relying on legacy behavior or invalid configs.

### 8.3. Do Not Over-Trust Semver

Some NoSQL products do not follow semantic versioning in the way application teams assume. Vendor-documented upgrade steps matter far more than guessing from version digits.

## 9. Feature Compatibility Levels and “Points of No Return”

An important model:

```text
Old binaries + old feature level
             |
             v
Mixed old/new binaries + old feature level
             |
             v
All new binaries + old-compatible behavior
             |
             v
Enable new feature level / new storage format
             |
             v
Potentially cannot return to old binaries
```

### 9.1. Benefit of Deferring Feature Activation

It narrows behavioral differences during the mixed-version phase and preserves a rollback path on products that support it.

### 9.2. Not Every Product Uses the Same Mechanism

MongoDB has Feature Compatibility Version (FCV) across releases. Other engines use cluster feature flags, protocol floors, cluster-state versions, serialization/schema versions, or **have no equivalent toggle**.

### 9.3. Mark Points of No Return Explicitly

Example:

```text
Decision point:
  All nodes target version: yes
  24h soak: passed
  Backups: verified
  Clients/connectors: compatible
  Enable new storage feature: approved

After this:
  Binary downgrade may be unsupported
  Recovery may require restore/forward fix
```

### 9.4. Do Not “Enable Early to Get All Features”

One node running the new version does not mean the cluster is ready for data/metadata that old nodes cannot parse. Turning on new features during the mixed-version window can block rollback or crash old nodes.

## 10. On-Disk Formats and Hard-to-Reverse Metadata

Databases may alter:

- SSTable/segment/storage file formats.
- WAL/oplog/commitlog encodings.
- Index formats and compaction metadata.
- Catalog/index definitions.
- Cluster membership metadata.
- Encryption-at-rest metadata and key identifiers.
- Feature flags or schema versions.
- Snapshot/backup manifests.
- Checksums/compression algorithms.

### 10.1. Why Swapping Back the Old Binary Alone Is Dangerous

The old binary may fail to recognize new file headers or metadata. Starting it against disk state written by the new release can fail or enter an unsupported state.

### 10.2. Pre-Upgrade Backups Also Have Boundaries

A backup from an older version can generally be restored onto a newer version via supported steps, but a backup created by a newer version is not automatically restorable onto an older version.

### 10.3. Watch Data Mutations After Cutover

Even when the old binary can run again, data written while the new version operated may violate the old schema or app logic. Binary rollback and **data rollback** are separate problems.

### 10.4. Operational Rule

**Never attempt an in-place downgrade on a production data directory based on guesswork.** Only proceed when explicitly vendor-supported, preconditions remain intact, and the runbook has been rehearsed.

## 11. Wire Protocols, APIs, and Java Client Versions

Java applications may use:

- MongoDB synchronous/reactive Java Driver.
- DataStax/Apache Cassandra Java Driver for CQL.
- AWS SDK DynamoDB client.
- Elasticsearch/OpenSearch Java client.
- Redis clients such as Lettuce/Jedis.
- Neo4j Java Driver.
- Couchbase Java SDK.
- Cosmos DB Java SDK.

### 11.1. Drivers Must Support Both States

During a rolling upgrade, Java clients may connect to old and new nodes depending on routing and replication. Test the driver under:

```text
all-old
mixed-version
all-new
failover during mixed-version
```

### 11.2. Protocol Negotiation

Servers may change wire protocols or command capabilities. A newer driver might issue features unknown to an old server; an old driver might choke on response types from a new server.

### 11.3. Avoid Upgrading Everything at Once When Separate Phases Are Possible

An ordering that often isolates issues cleanly:

1. Upgrade client/driver to a version supporting both old and new servers.
2. Deploy the application and verify against old servers.
3. Upgrade server nodes in stages.
4. Enable new features after the cluster stabilizes.
5. Clean up compatibility shims once no old clients remain.

This is a common pattern, **not a replacement for mandatory product-specific ordering**.

### 11.4. Timeouts, Retries, and Pool Defaults

Driver upgrades can alter default retryability, connection pools, TLS, or server selection. Record effective configurations and test unknown-write-outcome and idempotency handling.

## 12. TLS, Authentication, Authorization, and Certificate Compatibility

An upgrade can change:

- Minimum/maximum TLS versions and cipher suites.
- X.509 certificate validation rules.
- Authentication protocols/mechanisms.
- Role names/permissions required by monitoring/backups.
- Token/session formats.
- Default authorization enforcement.
- Client certificate trust roots.
- FIPS/crypto provider constraints.

### 12.1. Never Lower Security Just to “Succeed the Upgrade”

If older clients fail on newer TLS/ciphers, prioritize upgrading drivers, configuring trust stores, and rotating certificates per plan. Never disable TLS or enable insecure auth in production just to pass a health check.

### 12.2. Mixed-Version Handshakes

Test TLS/auth between Java drivers and both old and new nodes. For some cluster protocols, inter-node encryption/authentication also needs its own compatibility matrix.

### 12.3. Certificate Expiration Mid-Maintenance

A prolonged rolling upgrade can intersect scheduled certificate rotations; monitor expiration dates and verify the CA chain before restarting nodes.

### 12.4. Least Privilege

Backup and upgrade tools often need broader permissions than read-only telemetry. Do not grant permanent admin privileges to every exporter simply because one migration step required admin rights.

## 13. Schemas and Data During the Mixed-Version Window

In NoSQL, schema changes extend well beyond adding a column. They include:

- Document fields and nested shapes.
- BSON/JSON/Avro/Protobuf schema versions.
- CQL column types, materialized views, and index definitions.
- Partition/shard keys.
- Search mappings/analyzers.
- Graph labels and relationship properties.
- Redis key schemas.
- TTL and tombstone behavior.
- New numeric/decimal/date field formats.
- Index rebuilds or backfills.

### 13.1. Expand–Migrate–Contract

A safe sequence when applications and databases run multiple versions concurrently:

```text
EXPAND:
  Readers accept old and new shapes
  Writers continue emitting compatible data

MIGRATE:
  Backfill/dual-read where necessary
  Observe source and projection parity

CUTOVER:
  New readers/writers enabled after health gates

CONTRACT:
  Remove old fields/code only after all consumers moved
```

### 13.2. Dual-Write Is Not Automatically Safe

Writing old and new schemas to two separate databases or partitions without a shared transaction can produce partial commits. Use outbox/CDC/reconciliation/idempotency suited to the system.

### 13.3. Unknown Fields

An old app may silently ignore a new field on read, yet strip it when writing back the full document. Test **read old data → modify one field → write back** with old application code against the new schema.

### 13.4. Irreversible Operations

Dropping fields, changing key formats, upgrading index formats, or writing records unreadable by the old decoder can all become rollback blockers.

## 14. Consistency, Quorum, and Write Acknowledgements During Upgrades

A request can succeed in more than one sense:

```text
Client sends write
       |
       v
Coordinator accepts
       |
       v
Replica(s) persist according to consistency/durability
       |
       v
ACK returned
       |
       v
Other replicas catch up later
```

### 14.1. Preserve the Read/Write Contract

Document before and after the upgrade:

- Replica factor and placement.
- Write concern/consistency level.
- Read concern/consistency level.
- Commit/durability/journaling settings.
- Transaction semantics.
- Failover behavior.
- Timeout/retry settings.

Changing any of these for throughput is a **correctness change** that requires separate evaluation.

### 14.2. Cassandra `LOCAL_QUORUM` Is Not a Cluster-Wide Majority

Quorum is calculated over the replicas for that partition and datacenter, not total cluster node count. Rolling nodes within one DC must respect RF and healthy replica count in that DC.

### 14.3. Elections in Replica Sets

In leader/primary systems, maintaining the primary can trigger an election. Services may see transient write errors or connection resets; account for these in SLOs and test plans.

### 14.4. Timeouts After Commit

A client timeout does not prove the write failed to commit. Applications must use operation IDs, idempotency, or authoritative status lookups before retrying side effects.

## 15. Leaders, Primaries, and Upgrade Ordering

In consensus/leader-based engines, when supported by vendor docs, a typical sequence is:

1. Confirm the cluster is healthy and voters are sufficient.
2. Upgrade followers/secondaries first.
3. Verify upgraded followers catch up.
4. Step down/drain the primary using the supported procedure.
5. Upgrade the former primary once leadership has transferred.
6. Verify elections, routing, and client retries.

### 15.1. Do Not Apply Mechanically to Every NoSQL Engine

Cassandra lacks a global primary like a MongoDB replica set; Elasticsearch uses shard primaries plus a cluster-manager role; Redis Cluster assigns masters/replicas per slot range. Match ordering to the product's architecture.

### 15.2. Leader Step-Down Can Cause Brief Disruption

Even a graceful handoff involves an election interval, in-flight operations, and cache/pool reconnects. Rehearse in staging and budget for transient errors and latency spikes.

### 15.3. Draining Alone May Not Be Enough

Once new traffic stops arriving, still monitor in-flight operations, shutdown hooks, WAL flushes, and replica catch-up. Never kill the process merely because the load balancer stopped routing to it.

## 16. Shard Placement, Rebalancing, and Zonal Capacity

Sharded deployments run multiple independent groups:

```text
Cluster
  |-- Shard A: primary + replicas
  |-- Shard B: primary + replicas
  |-- Shard C: primary + replicas
  |-- Routing/control-plane nodes
```

### 16.1. Watch Out When Upgrading Two “Different” Nodes

Two distinct hostnames may belong to the same replica set/shard group or the same AZ; losing both simultaneously breaks majority or replica availability. Plan around **failure domains and shard placement**.

### 16.2. Avoid Major Rebalances Mid-Upgrade

Adding/removing nodes while changing versions mixes disk, network, metadata, and failure root causes. Some systems trigger mandatory shard reallocation on restart; measure and throttle it rather than assuming it will not occur.

### 16.3. Post-Node Placement Checks

- Required replicas are healthy.
- Unassigned/under-replicated shards equal zero or stay within approved thresholds.
- Token/range/slot coverage is complete.
- No unbounded recovery backlog is accumulating.
- Hot partitions are not saturated.
- Read/write routing stays aligned with region/tenant policies.

### 16.4. Cross-Region / Multi-DC Upgrades

Datacenter/region ordering must follow vendor docs and traffic topology. Some engines upgrade DC by DC; others impose control-plane constraints. Never assume “secondary DC first” is universally valid.

## 17. Repair, Compaction, Snapshots, and Background Jobs

After a node restarts on the new binary, the system may:

- Replay commit logs/WAL.
- Rebuild/recover indexes.
- Catch up replica changes.
- Start or resume compaction.
- Rebalance shards/ranges.
- Execute storage upgrade tasks.
- Rescan security/config metadata.
- Resume backup/CDC streams.

### 17.1. “Process Up” Is Not Enough

If a node reports `RUNNING` before it is ready to serve partitions, do not mark the upgrade step complete. Require data-plane health and catch-up gates.

### 17.2. Compaction Pressure

A new version may read/write a new format or trigger background rewrites. Upgrading nodes back-to-back without pauses can elevate disk I/O and p99 latency for extended periods.

### 17.3. Repair Scheduling

Avoid kicking off unnecessary repairs or full compactions mid-upgrade. If the engine requires a repair/rebuild at a specific step, schedule it into the plan and capacity budget.

### 17.4. Progress Checkpoints

Track last-progress time, backlog age, completed bytes/ranges/shards, retries, and errors—not just `isRunning`.

## 18. Backups, Snapshots, and Verified Restorability

Before upgrading, you need a trustworthy recovery point. “Backup job succeeded” is insufficient without a restore test.

### 18.1. Mandatory Questions

- Is the backup consistent as expected?
- Is it a cluster-wide, per-shard, or per-node snapshot?
- Must WAL/oplog/commitlogs be captured alongside it?
- Are backup encryption keys and restore credentials verified?
- Which versions can the snapshot restore onto?
- Does it preserve required schemas and index/catalog metadata?
- What is the actual measured restore RTO?
- Does RPO tolerate losing writes made after the snapshot?
- Are storage access and network paths to the recovery region verified?

### 18.2. Restore Drill

Run a test restore in an isolated environment:

```text
Create backup
      |
      v
Restore into isolated cluster
      |
      v
Verify schema, indexes, key counts,
sample queries and business invariants
      |
      v
Record duration, capacity and missing dependencies
```

### 18.3. Do Not Treat Live Data-Directory Copies as Generic Backups

Copying raw files while a database is accepting writes often breaks consistency. Use engine-supported backup/snapshot mechanisms.

### 18.4. Pre-Upgrade Backups Do Not Capture Subsequent Writes

Restoring back to T0 after processing orders at T1–T3 risks losing confirmed writes unless paired with log replay/CDC capture and a reconciliation workflow.

## 19. RPO, RTO, and Rollback Planning

Two key metrics:

- **RPO — Recovery Point Objective:** how much data loss (by time or volume) is acceptable?
- **RTO — Recovery Time Objective:** how long can recovery take before service resumes?

Illustrative example:

```text
RPO = 0 for confirmed payments
RTO = 30 minutes for order read/write
```

If the sole fallback is restoring a snapshot taken an hour ago, it **fails RPO=0** once confirmed writes occurred after the snapshot.

### 19.1. Account for Detection Overhead

A plan's true RTO includes not only restore duration, but also detection, decision-making, provisioning, data transfer, validation, DNS/routing cutover, and client recovery.

### 19.2. If RPO=0 Is Truly Required

You may need parallel cluster replication/CDC, a durable transactional event log, carefully engineered dual-writes, or roll-forward fixes. Each option carries consistency, ordering, and gap risks that must be proven.

### 19.3. Never Just Write “We Have Backups”

A rollback plan may satisfy RPO yet blow past RTO if restoring tens of TiB takes many hours. Measure restore throughput and resource prerequisites.

## 20. Four Types of Rollback and Their Limits

| Type | Example | When Appropriate | Risk |
|---|---|---|---|
| Revert app/driver | Roll Spring service back to prior release | Old app is compatible with new DB/schema | Old app corrupts/strips new fields |
| Revert config/feature flag | Disable new feature/query path | Flag is reversible, no format change | Already emitted side effects remain |
| Supported binary downgrade | Reinstall old binary via vendor procedure | Compatibility boundary not yet crossed | Storage/metadata unreadable |
| Restore/failback | Rebuild old cluster from backup/replication | Downgrade unsupported or data corrupted | RPO/RTO, new writes, cutover divergence |

### 20.1. Roll Forward Is a Fifth Option

Once past an irreversible format boundary, applying a hotfix/patch forward on the new version while keeping the live data state is often safer than attempting to restore backwards.

### 20.2. Do Not Confuse Application Rollback with Database Downgrade

With a backward-compatible schema, rolling back the application takes minutes **without touching the database**—often the highest-leverage way to shrink blast radius.

### 20.3. Reverting Binaries Does Not Revert Data

Even when the old binary restarts cleanly, data written under the new schema may confuse old application logic. Data migration requires its own plan.

### 20.4. Side Effects Cannot Be “Rolled Back” by a Restore

Dispatched orders, sent emails, captured payments, and emitted cache invalidations are not undone by a DB restore. Handle them with business-level reconciliation or compensation.

## 21. Decide Rollback Criteria Before Starting

Sample decision table:

| Scenario | Recommended Action |
|---|---|
| Canary node fails to join; no new format written | Halt rollout, diagnose; downgrade only if vendor-supported |
| Driver fails after deploy, DB untouched | Revert app/driver if schema remains compatible |
| p99 spikes 3× on one node, data safety intact | Pause, inspect cache/GC/compaction/config; decide rollback vs. fix |
| Mixed-version replication errors | Halt immediately, protect quorum; recover per docs/support |
| New incompatible feature already enabled | Do not blindly downgrade; follow roll-forward/restore plan |
| Index/schema divergence detected | Freeze cutover, reconcile, and recover safely |
| Confirmed writes lost or invariant broken | Trigger data incident, stop unsafe writes, inspect authoritative logs |

### 21.1. Threshold-Based Triggers

Example:

```text
PAUSE if:
  API error rate > agreed SLO for 5 minutes
  OR p99 > 2x baseline for sustained window
  OR under-replicated shard count > threshold
  OR replica lag grows without bound
  OR disk free falls below recovery budget
  OR any correctness invariant fails
```

Thresholds are **samples** that must be calibrated to real SLOs and telemetry. Quorum loss or corruption may demand immediate action.

### 21.2. Who Decides?

Designate the primary operator, reviewer, incident commander/on-call, and data owner. Never allow automated rollouts to silently advance when a validation gate lacks data.

## 22. Preflight: What Must Be Known Before Upgrading the First Node

A preflight should answer:

1. What are the current/target versions and the supported upgrade path?
2. How long is the mixed-version window supported?
3. Are server/client/connector compatibilities verified?
4. What is the state of feature compatibility levels and new storage features?
5. Cluster health: sufficient replicas/quorum, no suspect nodes?
6. Free disk, CPU, network, replication lag, and cache headroom?
7. Are competing repairs, rebalances, compactions, or restores running?
8. Do the latest backup and restore drill meet RPO/RTO?
9. Are schema migrations expanded and rollback-compatible?
10. Are monitoring, alerting, logging, and health gates operational?
11. Does the rolling order account for AZ/DC/shard/leader roles?
12. Who owns execution, approvals, and communications?
13. Does the maintenance window fit traffic patterns?
14. Was a staging rehearsal performed, and what were the results?
15. Is there a runbook if a node fails to join or rollback is needed?
16. Are concurrency limits and automatic stop triggers configured?

### 22.1. Never Start on an Already Degraded Cluster

If a replica is down before the upgrade starts, taking another node offline for maintenance can break quorum. Repair or thoroughly justify existing degradation before adding rollout risk.

### 22.2. How Much Free Disk Is Enough?

No single percentage fits every engine. Recovery, compaction, index builds, and data copies can demand temporary disk space several times the incremental delta. Model based on actual data size and operation requirements.

### 22.3. Staging Should Mirror Topology

A single-node staging instance cannot test elections, quorum, cross-zone routing, shard ownership, or mixed-version replication.

## 23. Building a “Node-by-Node” Execution Sequence

For each eligible node:

```text
1. Acquire maintenance lock / prevent concurrent upgrades
2. Record baseline health, metrics and current versions
3. Confirm target node is eligible and enough redundancy remains
4. Drain client traffic / leadership when supported
5. Stop/replace/upgrade using vendor-supported procedure
6. Start node with intended config, TLS, permissions, data path
7. Wait for process + membership + data readiness
8. Wait for replication/shard/streaming catch-up
9. Verify client read/write operations and correctness
10. Hold soak window; compare SLO to baseline
11. Record node version and outcome
12. Release maintenance lock and proceed only if all gates pass
```

### 23.1. No Single Command Fits Every NoSQL Engine

`systemctl restart`, container rolling restarts, or Kubernetes StatefulSet updates only orchestrate processes. You still need engine-specific wrappers, health gates, leader elections, and ordering.

### 23.2. Multi-Layer Health Checks

- **Process:** binary running, port listening.
- **Membership:** node rejoined cluster with compatible metadata.
- **Data plane:** node can serve its assigned partitions.
- **Replication:** caught up within thresholds.
- **Application:** driver requests succeed with verified correctness.
- **Operations:** p99, error rates, and disk/CPU within SLO.

### 23.3. Stop on Missing Signal

A dead metrics exporter must never be interpreted as `replicationLag=0`. Whenever a safety gate cannot be verified, treat its state as `UNKNOWN` and default to **PAUSE**.

## 24. Canary: How to Pick the First Node

Canaries are valuable, but do not pick an unused node at random.

### 24.1. Avoid Picking the Wrong Role

A canary serving only low-traffic read replicas may fail to catch bugs in write coordinators, shard primaries, query planners, or index paths. Ensure meaningful workload coverage.

### 24.2. Balance Blast Radius and Learning Value

Choose a node that provides real traffic signal without risking quorum or critical shards if lost. If leader semantics must be tested, do so in staging or under strict maintenance runbooks.

### 24.3. Canaries Do Not Isolate Cluster-Wide Changes

Cluster-wide feature flags or schema/catalog updates affect the entire cluster even when only one node is upgraded. A binary canary does not isolate metadata migrations.

### 24.4. Soak Time

A handful of passing requests does not prove stability. Observe mixed workloads, replication catch-up, GC/compaction, CDC lag, and realistic traffic patterns.

## 25. Mixed-Version Window: A Phase with Its Own Rules

While some nodes run the new version and others run the old version:

```text
               Cluster metadata / protocol
                   (compatible baseline)
                            |
                +-----------+-----------+
                |           |           |
                v           v           v
             Old A       New B       Old A
                |           |           |
                +-----------+-----------+
                            |
                    Java client traffic
```

### 25.1. Operations to Defer

Depending on the product, you may need to avoid:

- Enabling cluster-wide features requiring all nodes on the new version.
- Switching to non-rollback-safe storage/index/transaction formats.
- Applying breaking schema changes or keyspace format upgrades.
- Issuing new queries/commands unknown to older nodes.
- Running specialized repairs/rebuilds/compactions incompatible with mixed versions.
- Upgrading connectors/backup tools in ways that break source compatibility prematurely.
- Changing TLS/auth protocols before older clients support them.

These are **risk categories**, not a universal blacklist; official documentation may mandate or permit specific exceptions.

### 25.2. Verify Running Version Rather Than Desired Deploy Spec

An orchestrator may report binary B rolled out while a pod is still restarting or running an old image. Query the **live server version on each node**, not just Helm values or container manifests.

### 25.3. Watch for Compatibility Errors

Log signatures may reveal unknown opcodes, unsupported features, failed handshakes, schema version mismatches, election incompatibilities, or serialization errors. Capture log baselines beforehand to distinguish new errors.

### 25.4. Bound the Mixed-Version Duration

Define a maintenance window and stop trigger if convergence stalls. Long-lived mixed clusters complicate incident response, backup recovery, and vendor support boundaries.

## 26. Cassandra: Rolling Upgrade Specifics

Apache Cassandra uses a peer-to-peer architecture distributing data across token ranges and datacenters with configured replication factors.

```text
DC1:
  C1 (old)   C2 (old)   C3 (old)

Upgrade C1, validate -> C2, validate -> C3
```

This is a simplified topology illustration, not a mandatory ordering for every cluster.

### 26.1. Check the Upgrade Path

Depending on Cassandra major/minor release and distribution, **intermediate hops** may be mandatory; storage formats, CQL protocols, and schema features impose strict constraints. Never jump straight across distant major releases just because the package manager allows it.

### 26.2. Maintain the Required Consistency Level

With RF=3 and `LOCAL_QUORUM`, stopping one replica generally permits valid reads and writes—unless another replica for the same token range/DC is already down. Decide using `nodetool status` and actual placement/replication details, not just total live nodes.

### 26.3. Observation Commands

Read-only status commands where supported:

```bash
nodetool status
nodetool netstats
nodetool tpstats
nodetool compactionstats
nodetool describecluster
```

`nodetool` communicates over JMX and requires proper credentials and network access. Output and fields vary by version and distribution.

### 26.4. Preparing to Stop a Node

Supported procedures often require `nodetool drain`, waiting for flushes, and stopping the service cleanly before swapping binaries. **Consult the runbook for your exact version** to know which steps are mandatory and which operations are prohibited mid-upgrade.

### 26.5. SSTable Format and Compaction

Upgrading binaries does not immediately rewrite every SSTable format. Some versions provide explicit rewrite steps like `upgradesstables`; this is I/O-intensive and can make **downgrades impossible**, so do not run it prematurely while keeping a rollback option open.

### 26.6. Repair and Tombstones

After extended node downtime, synchronization via hints, repair, or supported mechanisms may be necessary. Never shrink tombstone grace periods just to save disk space mid-upgrade, as doing so risks resurrecting deleted data if a replica missed tombstones.

### 26.7. Cassandra Success Gates

- Upgraded node is healthy (`UN`).
- Gossip/membership and schema agreement match across nodes.
- Reads/writes succeed at required consistency levels.
- No spike in dropped messages or blocked thread pools.
- Streaming/compaction/repair metrics stabilize within bounds.
- Java driver discovers nodes and executes prepared statements cleanly.
- Disk/CPU/latency maintain headroom for the next node.

## 27. MongoDB Replica Set: Primary–Secondary Ordering and FCV

A MongoDB replica set consists of a primary and secondaries with voting/election semantics. A common plan when **supported by version docs**:

```text
Healthy replica set
       |
       v
Upgrade eligible secondary
       |
       v
Wait secondary startup and replication catch-up
       |
       v
Upgrade next eligible secondary
       |
       v
Step down primary using supported procedure
       |
       v
Upgrade former primary
       |
       v
Verify elections, replication and majority write concerns
       |
       v
Adjust Feature Compatibility Version only at approved gate
```

### 27.1. Why Upgrade Secondaries First?

It minimizes write disruption while a primary continues serving traffic and lets you observe the new binary on replicas before shifting leadership.

### 27.2. Majority Votes Do Not Always Equal Majority Data

Replica sets may include arbiters or non-standard voter weights; do not assume arbitrary host counts provide enough data-bearing replicas for write durability or read concern.

### 27.3. FCV and Rollback

MongoDB provides Feature Compatibility Version, yet conditions for raising/lowering FCV and binary downgrade paths **depend on the exact release**. Never treat “lowering FCV” as an unconditional guarantee that every piece of data/metadata can be downgraded afterwards.

### 27.4. Sharded MongoDB

Beyond shard replica sets, there are config server replica sets and `mongos` routers. **Component upgrade ordering in a sharded cluster must follow the target version's official documentation**; do not apply a standalone replica set sequence blindly across a sharded cluster.

### 27.5. Observation

```javascript
db.adminCommand({ hello: 1 })
db.adminCommand({ replSetGetStatus: 1 })
db.adminCommand({ getParameter: 1, featureCompatibilityVersion: 1 })
```

Commands, versions, and privileges vary; these are illustrative checks rather than a full upgrade script. Track election events, replication lag, driver server selection failures, query p99, and write concern errors.

### 27.6. Change Streams / Oplog

CDC consumers must resume from valid resume tokens without losing events across elections or restarts. Long downtime or an undersized oplog window can invalidate tokens, forcing a resnapshot and reconciliation.

### 27.7. Query Planner and Indexes

New releases can alter query planning and execution. Inspect `explain` output, keys/docs examined, index usage, and latency on representative queries. A completed replica set upgrade with degraded p99 is a real regression.

## 28. MongoDB Sharding: Do Not Confuse Migration with Upgrade

A sharded cluster adds:

- Config servers storing metadata.
- `mongos` routers.
- Shard replica sets.
- Balancer and chunk/range migrations.

### 28.1. Upgrade Components in Supported Order

Releases can mandate specific ordering among config servers, shards, and routers along with constraints during mixed-version states. **Do not generalize one fixed sequence** across all major versions.

### 28.2. Balancer and Chunk Migrations

Running background balancer/range migrations during an upgrade pits metadata/data movement against disk and network headroom. Verify whether pausing and resuming the balancer is recommended or required in your exact upgrade path.

### 28.3. Routing Compatibility

`mongos` and drivers must understand shard routing metadata across transitional states. When `StaleConfig` or routing errors appear, distinguish transient retryable refreshes from true incompatibility.

### 28.4. Acceptance Checks

- Every shard and config server runs the target version.
- `mongos` routers show healthy state and compatible versions.
- No unfinished data migrations exceed thresholds.
- Cluster schema/config metadata is valid.
- Read/write latency, shard balance, and errors meet SLOs.
- New FCV is enabled only after final compatibility approval.

## 29. Elasticsearch/OpenSearch: Shard Recovery, Cluster-Manager, and Index Formats

Elasticsearch and OpenSearch have version-specific rolling upgrade guides. Clusters distribute shards and replicas alongside cluster-manager/master-eligible nodes.

```text
Indices -> Primary/replica shards -> Data nodes
                                  \
                                   Cluster-manager/control plane
```

### 29.1. Do Not Just Swap Pod Images Everywhere

Rolling process restarts without cluster health gates can leave shards unassigned, build massive recovery backlogs, and spike search p99 for hours.

### 29.2. Role/Tier Ordering

Releases often specify exact ordering across data tiers and master-eligible nodes. Follow the target release docs rather than reusing an ordering checklist from an older release.

### 29.3. Index Format Compatibility

Indices created on much older versions may be **incompatible** with the target release, requiring pre-upgrade reindexing, snapshot restore, or official migration assistants. Always **inventory the creation versions of all indices**, not only the server version.

### 29.4. Read-Only Observation

```http
GET /_cluster/health
GET /_cat/nodes?v
GET /_cat/shards?v
GET /_cat/recovery?v
GET /_cluster/pending_tasks
```

These APIs cover different facets and require proper auth/permissions. Never infer total cluster health solely from HTTP 200.

### 29.5. Shard Relocation / Recovery

Some supported procedures temporarily adjust shard allocation settings or flush indexes to prevent redundant shard copying, then revert them; **never copy commands blindly from old guides**, as misapplied allocation settings can block recovery.

### 29.6. Downgrade Is Often Unavailable In-Place

When data, index, or cluster-state formats change, in-place binary downgrades are typically unsupported. Practical fallback paths rely on restoring snapshots to a compatible cluster, shifting query traffic back, or rolling forward.

### 29.7. Search Correctness and Latency

Verify mappings, analyzers, vector index settings, query DSL/client compatibility, and index-refresh behavior. A green cluster does not prove relevance, hit counts, or search freshness remain unchanged.

## 30. Redis Cluster/Sentinel: Modules, Persistence, and Slot Ownership

Redis spans standalone, Sentinel-managed primary/replica, and Redis Cluster partitioning keyspace by hash slots.

### 30.1. Redis Cluster Lacks a Single Global Quorum Like MongoDB

Evaluate masters and replicas per slot coverage and topology rather than applying a global voter-majority formula. Failure behavior also depends on persistence, replication, and client routing.

### 30.2. Role-Aware Ordering

A pattern supported in **version/vendor docs** may upgrade replicas first, verify sync, execute controlled primary/master failovers, and then upgrade the former masters. Exact failover/switchover mechanics must match your version and topology.

### 30.3. Redis Module Compatibility

Modules depend on Redis APIs/ABIs. A new Redis binary may boot while failing to load a module or parse serialized module state. Include modules, scripts, and Redis Functions in the compatibility matrix.

### 30.4. Persistence / RDB / AOF

Upgraded RDB/AOF formats or metadata may be unreadable by older versions. Test restore paths explicitly and do not count on swapping back binaries as a safe rollback.

### 30.5. Redis Cluster Clients

Java Lettuce/Jedis clients handle `MOVED`/`ASK` redirects and refresh slot caches. Verify client reconnection behavior during node restarts and role switches so stale topology does not trigger mass timeouts.

### 30.6. Read-Only Status

```text
INFO server
INFO replication
INFO persistence
CLUSTER INFO
CLUSTER NODES
CLUSTER SLOTS
```

Cluster commands apply only in cluster mode. Ephemeral caches versus authoritative Redis data stores also carry very different durability and recovery requirements.

## 31. Couchbase: Service-Aware Upgrades and Rebalance

Couchbase is a distributed NoSQL engine combining KV, Query, Index, and other services depending on deployment topology.

### 31.1. Upgrading a Node Affects More Than KV

If a node hosts Index or Query services, restarting it impacts query execution even if KV replicas remain intact. Inventory per-node service roles.

### 31.2. Rebalance and Failover

Some deployments recommend or require coordinating rebalance operations alongside node upgrades. Never assume `kubectl rollout restart` replaces supported Couchbase upgrade procedures.

### 31.3. Storage Engines and Backup Tools

Storage/index formats and backup utility compatibility vary by version; check supported upgrade paths, edition constraints, cluster encryption, and restore tools beforehand.

### 31.4. DCP and Connectors

Changes to feed protocols, vBucket ownership, or index services can disrupt Kafka connectors/CDC; test resume, checkpointing, and rollback.

### 31.5. Health Gates

Track KV read/write p99, bucket readiness, active/replica vBuckets, Index/Query availability, rebalance progress, DCP lag, disk/memory headroom, and SDK retries.

## 32. Neo4j and HBase: Characteristics Distinct from Cassandra/MongoDB

### 32.1. Neo4j

Neo4j clusters use leader/follower roles under RAFT/replication models depending on version and edition. Upgrades must evaluate:

- Cluster protocol compatibility.
- Store format / database upgrade finalization.
- Server/driver compatibility over Bolt.
- APOC/procedure/extension versions.
- Transaction logs and leader election.
- Backup/restore compatibility.
- Graph indexes and Cypher query behavior.

Some major upgrades require **offline migration** or strict preconditions; never assume rolling upgrades are always supported.

### 32.2. HBase

HBase relies on region assignment, RegionServers, HMaster, WAL, and HDFS/ZooKeeper (or the equivalent architecture for its version). Upgrades require checking:

- HBase/Hadoop/Java compatibility.
- WAL/HFile formats.
- Region assignment / regions in transition.
- Master/RegionServer coordination.
- Replication and compaction backlogs.
- Per-region table availability.

HBase imposes specific rolling upgrade restrictions and major-version migration requirements; rely on the official matrix.

### 32.3. Do Not Force Every Engine Into One Orchestration Script

A generic “stop one pod, swap image, wait for ready” loop ignores role-aware elections, storage migrations, and engine-specific index recovery.

## 33. Managed NoSQL: DynamoDB, Cosmos DB, and Others

In managed NoSQL, users typically **cannot upgrade underlying node binaries**. The cloud provider handles internal patching; customers still manage:

- SDK/driver and API versions.
- IaC/schema/index changes.
- Throughput/capacity tiers.
- Feature/consistency settings.
- Regional topology/replication.
- CDC feeds/change streams.
- Backups/PITR and data migrations.
- Query patterns and service quotas.

### 33.1. DynamoDB

You do not plan `nodetool` or rolling worker restarts in DynamoDB. When changing GSIs, table capacity modes, Global Tables, TTL, Streams, or application SDKs, monitor index builds, replication, throttling, latency, and feasible rollback of **schemas and features**.

### 33.2. Azure Cosmos DB

Partitioning and patching are service-managed; applications may still need SDK, consistency, indexing policy, or throughput updates. Test RU consumption, request latency, HTTP 429 rates, physical partition splits, multi-region behavior, and Change Feed Processor leases.

### 33.3. Firestore / Other Serverless NoSQL

Focus on API/schema/index migrations, SDK compatibility, security rules, export/import/recovery, and quotas. Never assume the vendor lets you roll back service binaries.

### 33.4. Change Advisories

Even when providers upgrade automatically, track maintenance notices, API deprecations, scheduled changes, and potential SLO impact. Recovery paths generally live at the configuration, application, and backup layers rather than package downgrades.

## 34. CDC, Search, Cache, and Backup Agents During a Cluster Upgrade

A cluster never operates in isolation:

```text
Java application
       |
       v
Source NoSQL Cluster ----> CDC Connector ----> Kafka
       |                                          |
       v                                          v
    Redis Cache                              Search Index
       |
       v
Backup/Monitoring/Restore Tools
```

### 34.1. CDC Source Format

Oplog, commitlog, change feed, or protocol details can change behavior/metadata after a server upgrade. Test connectors relying on resume tokens or offsets beforehand.

### 34.2. Are Checkpoints Still Valid?

Do not assume checkpoints from an older version always work with a new connector or after snapshot/index migrations. If a source retention gap occurs, connectors must detect it and resnapshot/reconcile.

### 34.3. Search Sinks

Changes to BSON/JSON field types, timezones, decimals, or null handling can make Elasticsearch mappings reject documents. Monitor indexing failures and DLQs, not just source DB QPS.

### 34.4. Cache Format

New Java DTOs may fail to deserialize older cached documents or raw bytes. Use versioned cache keys/schemas or safe transitions; avoid wiping the entire cache and causing a stampede onto the freshly upgraded NoSQL cluster.

### 34.5. Backup Agents

An older agent may not support the new server or restore artifacts produced by the new version. Test post-upgrade backups and restores targeting the exact environment.

## 35. Java Application Compatibility: The Critical Test Matrix

A Spring Boot application can run across at least four states:

| Database State | Old App/Driver | New App/Driver |
|---|---|---|
| All-old server | Baseline | Must work if driver-first rollout |
| Mixed-version cluster | Only within supported window | Must work if released first |
| All-new server, old-compatible features | Must work until app cutover | Expected |
| All-new + new features/schema | May be unsupported | Target state |

### 35.1. Test Beyond `ping()`

Validate:

- Point reads/writes across varied payload sizes.
- Conditional updates and conflict handling.
- Transactions and commit retries.
- Indexed queries, pagination, and continuation tokens.
- Batch operations.
- Change Stream/CDC subscriptions.
- Authentication/TLS.
- Failover/reconnect/resume behavior.
- Reading and writing old/new schemas.
- Timeouts and unknown write outcomes.
- Health metrics and trace propagation.

### 35.2. Prepared Statements / Query Plans

CQL prepared statement metadata or server-side plan caches can invalidate across schema or server version changes. Ensure the driver reprepares/refreshes schemas cleanly rather than mistaking query errors for infinite transient retries.

### 35.3. Backward Read Compatibility

Old application instances must read documents containing new fields without stripping them on update. Otherwise, an app rollback causes silent data loss even while the database binary remains compatible.

### 35.4. Connection Surges

After a leader election, thousands of JVM instances may reconnect simultaneously. Configure pool backoff/jitter and driver retries to prevent connection storms.

## 36. Java: Defining the Measurement Boundary for Upgrade Gates

Measure from **right before invoking the repository/driver** until a result or error returns:

```java
import java.util.concurrent.Callable;

public final class TimedCall {

    public static <T> T invoke(
            Callable<T> action,
            TimingSink sink
    ) throws Exception {
        long startedAt = System.nanoTime();
        String outcome = "success";

        try {
            return action.call();
        } catch (Exception error) {
            outcome = "error";
            throw error;
        } finally {
            long elapsedNanos =
                    System.nanoTime() - startedAt;

            sink.record(elapsedNanos, outcome);
        }
    }

    public interface TimingSink {
        void record(long durationNanos, String outcome);
    }
}
```

### 36.1. Usage

Wrap representative repository operations rather than timing only a `health ping`. For correctness, verify response content and the consistency contract before counting goodput.

### 36.2. Never Compute p99 from a Single Sample

Use a proper histogram/timer to aggregate over windows while separating successes, timeouts, and conflicts. Do not average per-minute p99s.

### 36.3. `nanoTime` Only Measures Duration Within One JVM

Do not subtract `System.nanoTime()` across two processes. For cross-service CDC freshness, use correlation IDs, source versions, and clock-skew-aware metrics.

### 36.4. Code Sample Only Illustrates Timing

It omits retries, request IDs, cancellation, histograms, and warm-up handling. Production systems should use Micrometer/OpenTelemetry with bounded-cardinality labels.

## 37. Java Micrometer: Rollout-Version-Aware Gates

Assuming per-operation API instrumentation:

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.util.concurrent.Callable;

public final class UpgradeGateMetrics {
    private final MeterRegistry registry;
    private final String appRelease;

    public UpgradeGateMetrics(
            MeterRegistry registry,
            String appRelease
    ) {
        this.registry = registry;
        this.appRelease = appRelease;
    }

    public <T> T observe(
            String operation,
            Callable<T> action
    ) throws Exception {
        Timer.Sample sample = Timer.start(registry);
        String outcome = "success";

        try {
            return action.call();
        } catch (Exception ex) {
            outcome = "error";
            throw ex;
        } finally {
            sample.stop(
                Timer.builder("nosql.client.operation")
                    .tag("operation", operation)
                    .tag("release", appRelease)
                    .tag("outcome", outcome)
                    .publishPercentileHistogram()
                    .register(registry)
            );
        }
    }
}
```

### 37.1. Release Tags Must Be Bounded

Use canonical release labels (v1/v2 or retention-bounded digests)—never attach per-request IDs or document keys as metric tags.

### 37.2. Do Not Treat One Canary Instance's Metrics as Cluster-Wide Truth

Ensure adequate operation mix, tenant/operation distribution, shard participation, and sample volume. Compare against baselines under equivalent conditions.

### 37.3. Missing Telemetry Means Failed Gate

If Prometheus scraping breaks or histograms lack samples, report `UNKNOWN/PAUSE` rather than defaulting to green.

## 38. Kubernetes StatefulSets Do Not Replace Engine Upgrade Protocols

Many NoSQL clusters run on Kubernetes. Key primitives include:

- StatefulSet ordinals / Pod identities.
- PersistentVolumes / PVCs.
- PodDisruptionBudgets (PDBs).
- Readiness/liveness/startup probes.
- RollingUpdate partitions.
- Operators/controllers.
- Affinity and topology spread constraints.
- Graceful termination.

### 38.1. `maxUnavailable=1` Is Not Always Safe

A single Pod belonging to a shard group that already lost another replica may be the last member maintaining quorum. Nor do PDBs replace cluster-specific data health gates.

### 38.2. PVCs Retain the New Storage Version

Rolling a Pod image from B back to A keeps the PVC already modified by B. If formats are incompatible, the old Pod fails to start. **Rolling back a Helm chart does not equal safely downgrading the database.**

### 38.3. Operator-Aware Workflows

A dedicated database operator orchestrates readiness, maintenance modes, role handoffs, and version checks. Avoid running `kubectl delete pod` manually in parallel if doing so corrupts the operator's state machine.

### 38.4. Control Plane Outages

A kube API outage can stall automation visibility or progress while the DB continues serving traffic. Plans should enter `PAUSED` safely rather than triggering destructive retries.

## 39. Checkpointed Automation Workflows

An upgrade orchestrator should persist state:

```text
UpgradePlan
  targetVersion
  allowedVersionPath
  approvedStart
  currentPhase
  nextEligibleNode
  lastSuccessfulNode
  changedFeatureFlags
  backupReference
  lastGoodMetricsWindow
  pausedReason
  incidentReference
```

A state machine:

```text
PREFLIGHT
  |
  v
CANARY
  |
  v
VALIDATING
  |
  +---- failed ----> PAUSED
  |
  v
ROLLING_NODE_N
  |
  v
CATCH_UP
  |
  v
VERIFY_GATE
  |        |
  |        +---- unknown/failed --> PAUSED
  v
NEXT_NODE or FINALIZE
```

### 39.1. Automation Idempotency

Restarting a worker must never apply non-idempotent upgrade actions twice to the same node. Read **actual cluster state** alongside the job record before every step.

### 39.2. Distributed Locking / Fencing

Two operators or automation jobs must never upgrade different nodes concurrently in ways that break redundancy. Locks require ownership/lease semantics and fencing, not just a local flag file on a runner host.

### 39.3. Never Hardcode `sleep 30`

A node may recover in 10 seconds or 20 minutes. Wait on **health/replication state** with timeouts, exponential backoff checks, and human escalation.

### 39.4. Safe Interruption Boundaries

Between nodes is the cleanest pause boundary. Interrupting a node mid-way through an on-disk format conversion carries different consequences; follow vendor recovery guidance.

## 40. Health Gates: Quantitative and Non-Negotiable

A policy template:

```yaml
upgradeGate:
  cluster:
    requiredReplicasHealthy: true
    requiredQuorumPresent: true
    unknownDataHealthAllowed: false

  foreground:
    successfulGoodputMinRatioToBaseline: 0.95
    readP99MsMax: 200
    writeP99MsMax: 400
    errorRateMax: 0.001

  background:
    replicationLagWithinBudget: true
    criticalShardUnassigned: false
    backlogNotGrowingWithoutBound: true

  capacity:
    diskHeadroomWithinPolicy: true
    networkWithinPolicy: true
    cpuWithinPolicy: true

  observation:
    stableForSeconds: 600
    metricDataFresh: true
```

This is a **policy documentation example**, not live config for any specific Cassandra cluster or operator. Calibrate thresholds to real SLOs, operational baselines, and capacity risk.

### 40.1. Hard Gate Conditions

Quorum loss, replication corruption, widespread authentication failures, or lost confirmed writes require immediate halt—do not wait for a 10-minute rolling p99 average.

### 40.2. Soft Gate Conditions

Brief p99 spikes during an expected election window may stay within budgeted SLOs; weigh duration, error budget, and recovery trend.

### 40.3. Stale Metric Data

If an exporter crashes, dashboards may appear blank. Gates must validate the timestamp of the most recent sample; never convert missing metrics into zero errors or zero lag.

### 40.4. Use Comparable Baselines

Compare identical operations, payload shapes, regions, consistency levels, and traffic profiles. Peak-hour upgrades require time-of-day normalization or controlled traffic comparisons rather than yesterday's daily mean.

## 41. Emergency Runbook: Upgraded Node Fails to Join the Cluster

Scenario:

```text
Node C3 stopped cleanly
Binary target B installed
Process starts but C3 fails membership/join
Other nodes currently healthy
```

### 41.1. Preserve State

- **Halt rollout expansion.**
- Do not attempt to upgrade additional nodes.
- Preserve quorum and traffic on surviving nodes.
- Capture logs, versions, configs, exit codes, and cluster membership.
- Never delete the data directory or metadata to force a join.

### 41.2. Layered Investigation

1. Process startup: OS/JVM/library permissions.
2. Network/TLS: ports, certificates, peer authentication.
3. Compatibility: missed intermediate upgrade hop or mismatched cluster metadata version?
4. Storage: SSTable/index/WAL format, free disk, corruption.
5. Cluster state: decommission/replace flow vs. normal rejoin.
6. Clocks, time sync, auth configs, and resource limits.
7. Peer logs showing rejections or handshake errors.

### 41.3. Recovery Decision

- If purely a config mismatch: fix config and restart per runbook.
- If a new incompatible data format was written: apply a forward-compatible fix release or vendor-supported recovery rather than blindly downgrading.
- If node data is unusable: rebuild/rejoin from healthy replicas/backups per plan while verifying quorum and capacity.
- If redundancy margin is critically low: escalate to an incident and consider throttling writes/traffic per business policy.

### 41.4. Verify

Check membership, replicas, application operations, replication lag, and background recovery—not just process `RUNNING`.

## 42. Emergency Runbook: Prolonged Primary Election

When upgrading a primary/leader, clients may see:

```text
Server selection timeout
NotPrimary/NotLeader
Connection reset
Write concern timeout
Unknown commit result
```

Exact error names depend on the driver and database.

### 42.1. Do Not Retry Blindly

A write may have committed right before failover. For orders, payments, or inventory, check idempotency keys, conditional versions, or authoritative status before re-issuing business side effects.

### 42.2. Diagnostics

- Election logs and quorum health.
- Primary/voter reachability.
- Replica lag and disk/network pressure.
- TLS/auth/version handshakes.
- Driver topology refresh and connection pools.
- Client retry/backoff settings and timeouts.

### 42.3. Avoid Repeated Forced Elections

Repeated step-downs or failovers can extend outages and exhaust headroom. Leadership transitions must strictly follow the runbook and cluster safety checks.

### 42.4. Post-Election Validation

Verify durable writes, consistent reads, client retries, p99/timeouts, and data correctness. Hold a soak period before touching the next node.

## 43. Emergency Runbook: Incompatible Data or Indexes

A new version may begin writing indexes or documents using schemas unreadable by the old app or cluster.

### 43.1. Detection

- Deserialization/codec errors.
- Query planner or index mapping errors.
- CDC converter rejections / DLQ growth.
- Old app release fails to parse new events.
- New binary writes metadata unsupported by old binaries.
- Backup restore target rejects the format.

### 43.2. Preserve Evidence and Stop Destructive Edits

Do not run ad-hoc “fix” scripts dropping fields/indexes or forcing compactions before understanding the cause. Pinpoint the version/feature responsible and the affected data scope.

### 43.3. Options

1. Disable the feature flag if reversible.
2. Roll forward application code to read both old and new formats.
3. Perform data migration via a verified procedure.
4. Rebuild projections from the authoritative source.
5. Restore/failback if RPO/RTO permit and reconciliation exists.
6. Engage vendor support if binary/storage compatibility is in doubt.

### 43.4. Special Note for Search

A search index is a rebuildable projection; index errors rarely justify rolling back the authoritative NoSQL store. However, if search sits on a critical user path, prepare graceful fallbacks or spare capacity.

## 44. Emergency Runbook: CDC Consumers Falling Behind

During upgrades, CDC connectors may:

- Disconnect and reconnect.
- Replay duplicates.
- Lose resume positions if retention expires.
- Reject new schemas.
- Encounter shard/partition assignment changes.

### 44.1. Observation

- Source current position vs. connector checkpoint.
- Oldest retained source history.
- Publish and sink lag.
- DLQ volume and errors by schema version.
- Search-visible freshness.
- Duplicate or stale event rejections.

### 44.2. Never Skip Over Gaps

When a checkpoint falls behind retention, restarting from “now” silently **drops UPDATE/DELETE events**, leaving projections permanently inconsistent. Perform a snapshot+tail or full reconciliation instead.

### 44.3. Separate Source Faults from Sink Faults

The NoSQL source may be healthy while connectors lag due to sink saturation. Do not blame a DB upgrade failure solely on Kafka lag, though freshness remains a valid business guardrail.

### 44.4. Post-Recovery Verification

Reconcile counts, source versions, deletes/tombstones, and end-to-end freshness—never rely solely on `consumer lag=0`.

## 45. Observability: Metrics to Track Over Time

| Layer | Metrics | Purpose |
|---|---|---|
| Cluster control plane | Node versions, membership, elections | Mixed-version state and quorum |
| Replication | Lag, health, under-replicated ranges/shards | Data availability and durability |
| Client | Driver errors, retries, pool wait, p95/p99 | User-visible impact |
| Query | Per-operation latency, index plans, scanned docs | Query regression |
| Storage | Disk I/O, free space, compaction, WAL replay | Capacity and format impact |
| JVM | Heap, GC pauses, CPU, threads | Load from new binary/driver |
| Network | RTT, errors, bandwidth, TLS handshakes | Inter-node and client connectivity |
| Maintenance | Repair, relocation, index build, backlog | Recovery progress |
| CDC | Source checkpoint, retained window, sink lag | Projection correctness |
| Business | Lost/duplicate operations, oversell, authorization | Invariant safety |
| Security | Auth errors, permissions, TLS failures | Client/peer compatibility |
| Cost | Extra replicas, backups, transfers, compute | Migration economics |

### 45.1. Break Down by Node and Region

Cluster-wide averages can look healthy while one shard is hot or one zone lacks replicas. Slice by roles, replica groups, and tenant paths as needed.

### 45.2. Behavior Changes Before Version Metrics Show It

A new feature flag or server default can affect the entire cluster before every node finishes upgrading; annotate timelines with all config and feature changes.

### 45.3. Never Drop Synthetic Probes

A basic `ping` health probe misses transaction failures, query plan regressions, and stale reads. Probe critical operations using dedicated test keys and safe data.

## 46. Deployed Version and Configuration Report

An upgrade report should record:

```yaml
change:
  id: nosql-cluster-upgrade-2026-11
  objective: "Apply security/stability fixes"
  owner: "data-platform"
  approvedWindow: "record exact timezone and UTC interval"
  vendorGuide: "record version-specific official reference"

versions:
  source: "exact version/build"
  target: "exact version/build"
  intermediateVersions: []
  driverVersions: []
  connectorVersions: []

topology:
  cluster: "orders-prod"
  regions: ["region-a"]
  availabilityZones: ["az-a", "az-b", "az-c"]
  nodes: "record per node, role, shard and version"
  replicaSettings: "record exact"

compatibility:
  serverToServer: "verified"
  driver: "verified"
  storageFormat: "verified"
  authenticationTls: "verified"
  schema: "verified"
  cdc: "verified"

recovery:
  backupId: "actual backup reference"
  restoreDrill: "date, result, duration"
  rpo: "business requirement"
  rto: "business requirement"
  rollbackBoundary: "feature/storage format change"
  fallbackMethod: "documented and rehearsed"

rollout:
  maxUnavailable: "engine-specific constraint"
  initialCanary: "selected node/role"
  nodeOrder: "approved sequence"
  gatePolicy: "health + SLO + correctness"
  stopTrigger: "unknown, failed or threshold exceeded"

artifacts:
  configHash: "actual hash"
  appRevision: "actual git commit"
  metricsDashboard: "actual reference"
  operationLog: "actual reference"
  postmortem: "if needed"
```

This is a documentation template, not live YAML controlling a cluster.

### 46.1. Capture Configuration Diffs

Record actual changes to JVM flags, encryption, pool sizes, TTL/compaction, indexes, GC, and network parameters. `image tag changed` does not capture everything.

### 46.2. Document Unknowns Explicitly

If rollback compatibility was not verified, state `UNKNOWN/BLOCKER` rather than `probably supported`.

### 46.3. Protect Sensitive Metadata

Never include secrets, credentials, private keys, or raw customer payloads in reports. Use secret references and restricted read permissions.

## 47. Before/After Data Verification: Look Beyond Record Counts

Every upgrade needs evidence that data and invariants remain intact.

### 47.1. Core Checks

- Record/item counts per collection/table/partition.
- Partition/shard sizes and distribution.
- Index counts and usable state.
- Sample reads across stable keys.
- Order/row counts by tenant and status.
- Version/ETag/last-update values per key.
- Quorum and replication health.
- Delete/TTL/tombstone behavior.
- Search projection `sourceVersion` compared against source DB.
- Counts of failed writes and unknown outcomes.

### 47.2. Matching Counts Are Not Enough

Two datasets can each contain 10 million documents while one lost a record and duplicated another. Combine key verification, sampled content hashes, and business invariant checks.

### 47.3. Scoped Checksums

Computing checksums across live mutating data naturally yields differences across two timestamps. Use point-in-time snapshots, version watermarks, per-range checks, or appropriate reconciliation algorithms.

### 47.4. Business Invariants

Examples:

```text
A confirmed payment has exactly one authoritative order.
An inventory reservation never makes available count negative.
A deleted user must not reappear in search projection.
Tenant U can only access data owned by U.
An idempotency key maps to at most one committed operation.
```

These invariants matter more than every node displaying the target version string.

## 48. Pre-Production Incident Drills

In a topology-matched staging environment, rehearse:

1. Stopping a non-leader node under heavy write load.
2. Stopping the primary and observing elections/retries.
3. Blocking select inter-node connections to verify quorum and timeouts.
4. Restarting a newly upgraded node with a cold cache.
5. Throttling disk I/O to observe compaction/recovery backlogs.
6. Placing a lagging replica under maintenance.
7. Inducing CDC lag before upgrading.
8. Restarting connectors mid-change-stream.
9. Executing expand–migrate–contract schema changes and testing old app reads/writes.
10. Applying a roll-forward patch when binary downgrade is unsupported.
11. Restoring a backup into an isolated target.
12. Rolling back the application against data just written by the new version.
13. Simulating a client reconnect storm.
14. Sustaining peak traffic with one node unavailable.
15. Disconnecting the monitoring exporter to verify the `UNKNOWN` gate stops the rollout.

### 48.1. Never Run Unapproved Destructive Drills in Production

Execute fault injection only in authorized environments with synthetic data or bounded scope, clear recovery plans, and dedicated on-call owners.

### 48.2. Measure Failure Recovery

- Detection time.
- Election/unavailability duration.
- Backlog drain time.
- Error, timeout, and unknown-write-outcome counts.
- p99/p99.9 during and after the fault.
- Replication catch-up duration.
- Data integrity mismatches.
- Observed RTO and RPO.

### 48.3. Test the Exact Target Version

A staging upgrade on a different version does not validate the exact binaries, configs, and drivers going into production.

## 49. Failure and Response Matrix

| Symptom | Causes to Verify | First Action | Actions Requiring Extreme Caution |
|---|---|---|---|
| New node fails to join | Protocol/TLS/config/storage mismatch | Pause and collect logs | Deleting data directory, ad-hoc downgrade |
| Rising replica lag | I/O, network, replay, write burst | Hold next node, measure catch-up | Restarting multiple replicas |
| Missing quorum | Node down, election, network split | Trigger safety incident, halt rollout | Forcing leaders or unsafe writes |
| Read p99 spike | Cold cache, query planner, hot shard | Correlate client/server metrics | Weakening consistency for speed |
| Write p99 spike | Quorum, index work, WAL, retries | Check write concern and disk pressure | Disabling durability without approval |
| Incompatible index | Old index format/mapping | Pause, check supported reindex/restore | Force-opening files with wrong binary |
| CDC lag/gap | Connector incompatibility/retention | Measure source position and gap | Skipping directly to latest |
| Backup fails restore | Tool/version/keys/format | Stop at gate, fix recoverability | Enabling irreversible features |
| Disk nearing full | Recovery copies/compaction/rewrites | Pause, protect headroom | Manually deleting SSTables/WAL |
| Client auth errors | TLS version, certs, driver | Check trust/auth configs | Disabling TLS or access controls |
| Rolled-back app parse errors | New schema not backward-compatible | Halt rollout, migrate/dual-read | Blindly overwriting data |
| Managed service throttling | Capacity/RUs/hot keys | Analyze quotas and capacity | Blaming vendor binary |

### 49.1. The “First Action” Is Almost Always Halting Expansion

Upon spotting anomalies, **never push forward to the next node** simply to finish inside the maintenance window.

### 49.2. Switch to Incident Mode When Invariants Break

For payments, inventory, or access-control data, correctness divergence is a business/security incident needing formal ownership and investigation—not merely a performance regression.

## 50. Sample Rollback Plan: Phased App and NoSQL Upgrade

Suppose an organization runs:

```text
Order API (Java)
      |
      v
MongoDB replica set
      |
      +---- Change Streams ---> Kafka ---> Search index
      |
      +---- Backup/PITR
```

Goal: upgrade the driver and MongoDB server in an observable sequence.

### 50.1. Phase A — Pre-Change

- Confirm supported upgrade path, FCV rules, and driver compatibility.
- Take a backup and rehearse restoring into an isolated cluster.
- Record source versions, configs, node roles, and baseline metrics.
- Record CDC checkpoints and retention windows.
- Verify the new app runs cleanly against old MongoDB.
- Verify the old app can still read data written by the new app if an app rollback is anticipated.

### 50.2. Phase B — Driver / Application First

- Deploy a driver supporting both old and new servers.
- Keep schemas and write shapes backward-compatible.
- Canary the app and verify transactions, queries, watches, and resume behavior.
- On regression: revert the application build while the database remains unchanged.
- When stable: proceed to the database rollout.

### 50.3. Phase C — Rolling Database Binaries

- Upgrade one secondary, wait for catch-up, and soak.
- Upgrade the next secondary, wait for catch-up, and soak.
- Step down the primary via supported procedure, then upgrade it.
- Confirm all members run the target version and majority writes succeed.
- Verify CDC source resume and search freshness.

### 50.4. Phase D — Compatibility Finalization

- Raise FCV or enable new features only after confirming old binary rollback is no longer needed.
- Document the rollback strategy shift: from **possible supported downgrade** to **roll forward / restore** once features/formats become irreversible.
- Validate query plans, index/read-model consistency, backup tools, and updated restore tests.

### 50.5. Phase E — Phase-Specific Failure Handling

| Failure Point | Preferred Action |
|---|---|
| After app deploy, before DB | Revert app and tune driver settings |
| Secondary canary fails, no format change | Pause, fix config; supported recovery/downgrade per docs |
| Mid mixed-version window | Halt rollout, preserve quorum and protocol compat; do not bump FCV |
| After all-new, before irreversible feature | Vendor-supported backout path if available, or forward fix |
| After irreversible feature / storage rewrite | Roll forward, or failback/restore with reconciliation |
| CDC sink fails while source is healthy | Rebuild projection/connector, preserve source data, do not roll back DB needlessly |

### 50.6. Data Writes Occurring Prior to Rollback

Restoring to T0 after confirmed orders arrived at T1 violates RPO=0. If failback is required, design a mechanism to reconcile/replay post-T0 writes and resolve external side effects. Document **who owns any data-loss decision** before an incident happens.

## 51. Blue-Green Cluster Rollback Plan

When binary downgrades are unsupported, running a parallel cluster can offer a stronger backout option—though not automatically.

```text
Old Cluster (source) -------> CDC/replication -------> New Cluster
      |                                                |
   Old App                                          New App
      |                                                |
      +-------------- Traffic router -------------------+
```

### 51.1. One-Way Data Path

If writes hit Old and mirror to New, cutover proceeds once New catches up. After cutover, however, new writes on New will not flow back to Old unless you engineer reverse sync or accept failback with data reconciliation.

### 51.2. Dual-Write Risks

Separate databases usually lack shared atomic transactions. If a write succeeds on New yet fails on Old, rolling back risks losing updates. Require idempotency, ordering, conflict resolution, and reconciliation.

### 51.3. Read Shadowing

You can shadow **reads** to the candidate cluster to compare results and latency without splitting write authority. Never duplicate live payments/orders/shipments merely for benchmarking.

### 51.4. Cutover Gates

- Reconciliation achieves near-zero or zero mismatches per policy.
- CDC lag stays within bounds.
- Schema and clients are compatible.
- New cluster holds verified capacity.
- Rollback routing and data-divergence handling are ready.
- Routing/DNS connection draining has been tested.

### 51.5. Never Call “Blue-Green” Zero-Risk

Costs double, and replication lag, ordering, duplicate updates, and cutover split-brain must all be engineered away—it is a deliberate architectural tradeoff, not a magic undo button.

## 52. Pre-Upgrade Checklist

- [ ] Business/security purpose of the upgrade finalized.
- [ ] Exact source, target, and intermediate build versions documented.
- [ ] Official supported upgrade path and support matrix verified.
- [ ] Mixed-version support scope and time window defined.
- [ ] Cluster roles, shards, replica sets, and AZs/DCs inventoried.
- [ ] Consistency, replication, quorum, and capacity budgets established.
- [ ] No nodes missing redundancy or in unexplained states.
- [ ] Storage, index, and catalog format constraints documented.
- [ ] All irreversible feature/format gates marked.
- [ ] Driver/SDK/JVM/connector/backup/exporter compatibility verified.
- [ ] TLS/auth/certificate/permission compatibility verified.
- [ ] Expand–migrate–contract schema plan and app rollback compatibility tested.
- [ ] Datasets, backups/snapshots, and restore drills verified.
- [ ] RPO/RTO signed off by business owners.
- [ ] Strategy defined for confirmed writes occurring after backup.
- [ ] Baseline HTTP/driver/server p99, goodput, and error rates captured.
- [ ] Metrics ready for replication lag, quorum, shard allocation, and disk headroom.
- [ ] Alerts ready for backup/CDC/search freshness and DLQs.
- [ ] Node eligibility, ordering, and maintenance windows clear.
- [ ] Staging rehearsal covering failover and mixed-version completed.
- [ ] Owners, approvals, escalation paths, and runbooks assigned.
- [ ] Automation lock/fencing and pause-on-unknown safeguards enabled.
- [ ] Contingency plan documented where binary downgrade is unsupported.

## 53. During Rolling Upgrade Checklist

- [ ] Verify the maintenance lock is held by one owner.
- [ ] Confirm the actual running version on each node.
- [ ] Upgrade only one eligible node/replica group at a time.
- [ ] Verify quorum and replica redundancy before draining a node.
- [ ] Use vendor-supported drain and leader handoff steps.
- [ ] Wait for membership and data readiness, not just process startup.
- [ ] Confirm replication/shard streaming catch-up.
- [ ] Soak under real traffic and background workloads.
- [ ] Track errors, p95/p99, goodput, timeouts, and retries.
- [ ] Verify read/write/conditional transaction correctness.
- [ ] Monitor disk, compaction, GC, network, and headroom.
- [ ] Monitor CDC checkpoints and search freshness.
- [ ] Do not enable incompatible features/formats during mixed-version.
- [ ] Log per-node upgrade status, timestamps, and gate decisions.
- [ ] Pause immediately if telemetry goes stale, gates fail, or safety is unknown.
- [ ] Never upgrade the next node to “fix” a node failing to rejoin.
- [ ] Execute only runbook-backed recovery steps with understood rollback impact.
- [ ] Never delete raw data files or force unsupported binary downgrades.

## 54. Post-Upgrade Checklist

- [ ] All nodes and roles run the exact target version.
- [ ] No mixed-version nodes remain outside policy.
- [ ] Quorum, replica placement, and shards/ranges are healthy.
- [ ] No pending critical recoveries or unreconciled divergence.
- [ ] Read/write/query/index/transaction workloads meet SLOs.
- [ ] Zero confirmed data lost, duplicated, or violating invariants.
- [ ] Java drivers/SDKs pass mixed and all-new integration tests.
- [ ] CDC source-to-sink fidelity and delete propagation verified.
- [ ] Cache, schema, cursor, and continuation token compatibility confirmed.
- [ ] Query plans and index behavior show no major regressions.
- [ ] Backup agents work against the new version and restore drills are updated.
- [ ] Feature compatibility / storage migrations enabled only after approval.
- [ ] Rollback/roll-forward plan updated past the new format boundary.
- [ ] Before/after p99, goodput, errors, disk, CPU, and cost recorded.
- [ ] Post-rollout monitoring schedule assigned to clear owners.
- [ ] Upgrade logs, config diffs, version hashes, and incident notes archived.
- [ ] Runbooks, alert thresholds, and recovery procedures updated.
- [ ] Maintenance modes, temporary permissions, and flags cleanly reverted per plan.

## 55. Common Misconceptions That Derail Upgrades

**“Restarting one node at a time can never lose quorum.”** False if another replica is already down or placement lacks redundancy.

**“Five nodes with majority 3 means we can always upgrade two nodes at once.”** No; failure margins, data replicas, and traffic SLOs still constrain concurrency.

**“Rolling out the StatefulSet image is the whole upgrade procedure.”** No; you still need version compatibility, data health checks, and leader/replication gates.

**“The node is running the new binary, so it is serving normally.”** Not necessarily; it may still be rebuilding or catching up.

**“All nodes healthy means the application has no errors.”** False; query planners, drivers, and schemas can still regress.

**“As long as the latest server reads old data, we're fine.”** Insufficient; mixed-version windows and rollback introduce additional compatibility axes.

**“Reinstalling the old binary guarantees rollback.”** False once on-disk or catalog formats have changed.

**“Having a snapshot guarantees RPO=0.”** False unless writes made after the snapshot are replayed or reconciled.

**“Backup succeeded means restore succeeds.”** Unproven without a restore drill.

**“Temporarily disabling TLS helps upgrade clients cleanly.”** Unacceptable under security requirements.

**“Upgrading drivers and all DB nodes at once is faster.”** It makes isolating incompatibility causes far harder.

**“Mixed-version can run indefinitely while the cluster looks green.”** Unsafe once outside the vendor's support window.

**“Cassandra has a global primary.”** False; replication is per token range and datacenter.

**“Upgrading the MongoDB replica set primary first is always best.”** It can trigger unnecessary elections and write outages; follow the documented sequence.

**“Elasticsearch green means every query is guaranteed right.”** No; mappings, queries, stale data, and freshness still need validation.

**“Redis master/replica ACK gives the same transactional durability as any DB.”** False; persistence and replication semantics differ substantially.

**“DynamoDB requires operators to reboot nodes to upgrade.”** False; the backend is fully managed.

**“FCV is an absolute undo button.”** False; binary downgrades still depend on release rules and data/feature state.

**“Rebalance and compaction don't affect performance.”** They contend for CPU, disk, and network and elevate tail latency.

**“CDC lag=0 means all search indexes are accurate.”** False; deletes, schema rejections, or sink errors can break consistency.

**“Idempotent retries mean we can ignore unknown write outcomes.”** You still must verify whether each `operationId` actually committed.

**“Old app reading new fields makes schema rollback safe.”** Old apps can strip new fields when saving full documents.

**“All metric gauges at 0 means zero errors.”** Telemetry may be missing or stale.

**“Checking p50 is enough.”** Tail latency and timeouts often spike sharply during leader elections.

**“We picked a low-traffic canary, so blast radius is zero.”** Cluster metadata and feature changes affect the entire cluster.

**“Rolling back the DB cancels sent emails and payments.”** External side effects cannot be undone by restoring database state.

**“Once the upgrade finishes, monitoring can stop.”** Cache warm-up, compaction, index rebuilds, and peak load can expose delayed regressions.

## 56. Exercises and Practical Scenarios

### Exercise 1 — How Does a Rolling Upgrade Differ from a Rolling Restart?

A cluster swaps images one node at a time using the exact same software version.

**Question:** Is this a version rolling upgrade?

**Hint:** No, if the version did not change; it is a rolling restart and still requires health checks.

### Exercise 2 — Quorum Math

A 5-voter group requires a majority of 3.

**Question:** How many votes can be lost while preserving majority in a simplified model?

**Hint:** Two; ignoring data placement and unexpected failure margins.

### Exercise 3 — Quorum Does Not Equal Availability

With RF=3 and `LOCAL_QUORUM`, one replica is already down. A team wants to upgrade another replica in the same DC.

**Question:** Why shouldn't they proceed blindly?

**Hint:** Affected partitions could lose quorum.

### Exercise 4 — Capacity Calculation

With 6 nodes each running at 85% steady CPU, one node leaves the cluster temporarily.

**Question:** Estimate average CPU on the surviving nodes if traffic splits evenly.

**Hint:** \(85\%\times6/5\approx102\%\), leaving zero headroom in the simplified model.

### Exercise 5 — Mixed-Version

One old server and two new servers are running simultaneously.

**Question:** Should you enable a feature unsupported by the old server?

**Hint:** No, if documentation requires deferring until finalization.

### Exercise 6 — Version Compatibility

A Java driver supports the new server but does not support the old server.

**Question:** Can you upgrade the driver before upgrading the cluster?

**Hint:** Not in that order; you need a bridge version or compatibility contract.

### Exercise 7 — On-Disk Format

The new release writes an SSTable/segment format unreadable by the old release.

**Question:** Is reinstalling the old binary safe?

**Hint:** No, unless the vendor explicitly supports downgrading that format.

### Exercise 8 — Backup vs. Data Loss

A snapshot is taken at 10:00, and the upgrade fails at 11:00 after 1,000 confirmed writes.

**Question:** Does restoring the 10:00 snapshot satisfy RPO=0?

**Hint:** No, unless subsequent writes have a recovery/replay mechanism.

### Exercise 9 — RTO

Restoring takes 90 minutes, while the SLO RTO is 30 minutes.

**Question:** Is the recovery plan sufficient?

**Hint:** Not yet; you need a faster recovery path or formally approved exception.

### Exercise 10 — Application Revert

App v2 writes `payment.state`, while App v1 only reads `status`.

**Question:** Is rolling back to App v1 automatically safe?

**Hint:** No; backward read/write compatibility is required.

### Exercise 11 — Canonical Auth

A database upgrade raises the minimum TLS version, breaking handshakes from older clients.

**Question:** Should TLS be disabled temporarily?

**Hint:** No; upgrade drivers/trust configurations per security policy.

### Exercise 12 — Cassandra Tools

You want to inspect node status and active data streaming.

**Question:** Which read-only commands are useful?

**Hint:** `nodetool status`, `nodetool netstats`; never run repair just to “inspect.”

### Exercise 13 — Cassandra Compaction

After upgrading one node, pending compactions climb and free disk drops.

**Question:** Should you upgrade the next node immediately when the process reports `UP`?

**Hint:** Not yet; verify disk headroom and stability gates first.

### Exercise 14 — Cassandra Consistency

Prolonged node downtime puts stored hints close to expiration.

**Question:** Do hints replace scheduled repair?

**Hint:** No; follow anti-entropy repair per runbook.

### Exercise 15 — MongoDB Upgrade Order

A replica set has one primary and two secondaries.

**Question:** Why do supported docs usually upgrade secondaries first?

**Hint:** It limits disruption to the write leader and validates the new binary on replicas first.

### Exercise 16 — MongoDB FCV

All cluster binaries are upgraded, while FCV remains unchanged.

**Question:** Why does finalization need its own decision gate?

**Hint:** Raising FCV or enabling new features can close off binary rollback compatibility.

### Exercise 17 — MongoDB Change Streams

After failover, a listener's old resume token has fallen out of the oplog.

**Question:** Can you simply resume from `now` and declare sync intact?

**Hint:** No; perform gap detection plus resnapshot/reconciliation.

### Exercise 18 — Elasticsearch Index Format

An old index was created many releases before the target version.

**Question:** What must happen before a rolling upgrade?

**Hint:** Verify index compatibility and complete required reindex/restore steps per docs.

### Exercise 19 — Elasticsearch Yellow

After restarting one data node, the cluster reports yellow.

**Question:** Does yellow mean source data was lost?

**Hint:** Not necessarily; inspect replica assignment, shard allocation, and SLOs.

### Exercise 20 — Redis Persistence

The new Redis binary writes an RDB file incompatible with the old binary.

**Question:** Can you roll back the Pod binary while keeping the same PVC?

**Hint:** No, if the old binary cannot read the storage format.

### Exercise 21 — Redis Cluster

A Java client fails to follow `MOVED` redirects after a switchover.

**Question:** What errors can result?

**Hint:** Routing failures and timeouts even while cluster nodes are healthy.

### Exercise 22 — Couchbase KV vs. Query

Upgrading a Query-service node leaves KV healthy while SQL++ queries fail.

**Question:** Why might some health dashboards stay green?

**Hint:** Health checks must inspect per-service status, not KV alone.

### Exercise 23 — Neo4j Extensions

The Bolt driver connects cleanly, yet an APOC procedure fails to load.

**Question:** What was missing from the compatibility matrix?

**Hint:** Extensions/procedures and end-to-end query-path tests.

### Exercise 24 — Managed NoSQL

DynamoDB handles underlying node upgrades automatically.

**Question:** What must customers still verify?

**Hint:** SDKs, GSIs/Streams/APIs/schemas, quotas, backups, and query behavior.

### Exercise 25 — Kubernetes

StatefulSet reports rollout complete while one replica is still catching up.

**Question:** Should you declare the upgrade finished?

**Hint:** Not yet; database data-plane and replication gates have not passed.

### Exercise 26 — Driver Retries

A payment write timed out during election yet actually committed.

**Question:** Is retrying with a brand-new operation ID safe?

**Hint:** No; use idempotency keys and authoritative outcome checks.

### Exercise 27 — Stale Metrics

The monitoring exporter stops scraping during the canary phase.

**Question:** Should the health gate pass or pause?

**Hint:** Unknown → pause.

### Exercise 28 — Disk Headroom

The new release begins rewriting indexes with only 7% disk free.

**Question:** Should you proceed with upgrading the remaining nodes?

**Hint:** No, if below the recovery/temporary-space budget; pause and investigate.

### Exercise 29 — Quorum vs. Shards

In a 9-node cluster, two replicas belonging to the same shard group are queued to restart together.

**Question:** Why is reasoning from total node count wrong here?

**Hint:** Quorum and availability depend on per-shard replication placement.

### Exercise 30 — CDC Pipeline

Source DB upgrades cleanly and the Kafka connector runs, yet DLQ errors spike due to schema mismatch.

**Question:** Should you mark the entire upgrade successful?

**Hint:** No; cross-system correctness and freshness guardrails failed.

### Exercise 31 — Blue-Green Writes

After cutting over to the New cluster, the Old cluster receives no new writes.

**Question:** Does failing back to Old maintain RPO=0?

**Hint:** No, unless reverse replication or reconciliation captures the delta.

### Exercise 32 — Side Effects

A database restore rolls back state prior to a `ShipmentCreated` event that was already dispatched.

**Question:** Does the restore cancel the shipment?

**Hint:** No; external systems require compensation or reconciliation.

### Exercise 33 — Canary Coverage

The canary node handles minimal read traffic while production runs heavy writes and transactions.

**Question:** Is canary validation sufficient?

**Hint:** No; ensure workload operation and role coverage.

### Exercise 34 — Query Regression

All nodes run the new version and cluster status is green, yet aggregation p99 jumps 4×.

**Question:** What analysis steps are needed?

**Hint:** Inspect query plans, index usage, CPU/disk, data distribution, and SLOs.

### Exercise 35 — Feature Enablement

Right after reaching all-new binaries, the team wants to turn on a new feature without testing app rollback.

**Question:** How should you decide?

**Hint:** Require separate approval for the irreversible gate and verify clients, backups, and restores first.

### Exercise 36 — Complete Runbook Design

A Java/Spring Boot service uses MongoDB for Orders, Redis Cluster for caching, and CDC into Elasticsearch. Operations plans to upgrade both MongoDB and Redis in the same month.

**Requirements:** Specify the version matrix, node order, canary scope, driver tests, health/SLO gates, backup/RPO/RTO checks, CDC monitoring, cache compatibility, unsupported-downgrade recovery, and post-upgrade acceptance.

**Hint:** Separate the two changes into distinct windows; upgrade Java drivers early if a bridge version is needed; check MongoDB replica set ordering, FCV, and Change Streams; verify Redis slots, replicas, persistence, and Lettuce routing; plan search rebuilds on CDC gaps; keep application rollback independent and account for post-snapshot writes.

## 57. One-Page “Go / No-Go / Pause” Decision Sheet

```text
Upgrade: NoSQL orders-prod, source -> target version
Window: UTC + local time explicitly recorded
Owner: primary operator + reviewer

GO only when:
  [ ] Upgrade path officially supported
  [ ] Mixed-version matrix approved
  [ ] Data-plane health and quorum pass
  [ ] SLO headroom with one node unavailable
  [ ] Restore drill and RPO/RTO accepted
  [ ] Driver/CDC/backup compatibility verified
  [ ] No unknown security/storage format blocker
  [ ] Canary and irreversible feature gates defined

PAUSE immediately when:
  [ ] Quorum/data safety unknown or violated
  [ ] Node fails to rejoin or catch up
  [ ] Replication/recovery backlog grows unchecked
  [ ] Critical client auth/protocol errors
  [ ] p99/error/goodput SLO gate failed
  [ ] CDC gap or correctness mismatch
  [ ] Disk/temp-space budget breached
  [ ] Telemetry unavailable/stale

FINALIZE only when:
  [ ] All nodes target version
  [ ] No unhealthy replica/shard/partition
  [ ] Business invariants and end-to-end SLO pass
  [ ] Post-upgrade backups and restore path confirmed
  [ ] Feature flag / FCV enablement separately approved
  [ ] Rollback strategy updated for new format boundary
```

Do not treat this template as an automated script; it is a **review checklist** before each decision gate.

## 58. Summary

**Rolling** NoSQL upgrades reduce risk by transitioning one node or small group at a time, yet remain safe only when **cluster topology, quorum/replica placement, surviving load capacity, clients, and data state** all meet target-version requirements.

Keep three concerns strictly separate:

1. **Cluster operability:** surviving nodes maintain quorum and replicas, shard routing works, and p95/p99/goodput/error rates meet SLOs.
2. **Compatibility:** server-to-server, Java drivers, TLS/auth, protocols, storage formats, schemas, CDC, backups, indexes, and downstream integrations. Vendor support for a mixed-version window does not imply new features can be enabled right away.
3. **Rollback capability:** application/config rollback, supported binary downgrade, roll forward, and restore/failback are distinct mechanisms. Once storage, catalog, or schema crosses an incompatible boundary, **in-place downgrades may be prohibited**; backups only protect you when restores are tested and writes created mid-upgrade are safeguarded against RPO/RTO.

A production-ready plan requires **an official upgrade path, compatibility matrix, staging rehearsal, backup/restore drill, capacity/quorum preflight, node-by-node health gates, canary validation, telemetry, stop conditions, app/CDC correctness checks, and a version-specific recovery runbook**. Finalizing new features or storage formats must be its own gated decision, never just the trailing line of a script.

**Core principle:** *Advance to the next node only after proving the upgraded node and cluster still honor their contract. Cross the point of no return only after proving recovery paths for data, applications, and business state—never out of hope that reinstalling an old binary will always work.*
