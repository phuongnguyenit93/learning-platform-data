# Verifying Backup/Restore and Actual Time to Service Recovery

## 1. Scenario: Backup Reports Success, Customers Still Cannot Place Orders

An e-commerce system uses MongoDB for orders, Redis for idempotency, Kafka for outbox/CDC, and Elasticsearch for search. The dashboard displays:

~~~text
Last backup job: SUCCESS
Last snapshot:   00:00 UTC
Backup size:     2.4 TiB
~~~

At 10:00, an erroneous operation deletes most of the orders. The operations team restores the snapshot in 90 minutes and marks the incident as "resolved". Yet the application still cannot operate normally because:

- The KMS key in the recovery account has not been granted decryption permissions.
- Collections are restored, but indexes have not finished building; API p99 exceeds the SLO.
- A consumer holds a Kafka checkpoint newer than the restored source data, so it skips events that need to be replayed.
- The payment provider already captured payments for several orders after the snapshot point; those orders have not been reconciled.
- Several personal data deletion requests that occurred after the snapshot have not been reapplied.
- Redis lost its idempotency keys; retries risk creating duplicate operations.
- The application team still has to update DNS, verify TLS, and wait for connection pools to stabilize before accepting traffic.

**A successful backup does not prove a restore will succeed; a successful data restore does not prove the service has recovered.** To verify recoverability, you must **conduct drills**, measure timeline milestones, reconcile data, and verify that the application operates at its committed service level.

This lesson belongs to the **Database No SQL** module, **Fault and Load Testing** chapter, with the topic **"Verifying Backup/Restore and Actual Time to Service Recovery"**.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish between a backup existing, a valid backup, a restorable backup, and actual service recovery.
2. Interpret **Recovery Point Objective (RPO)**, **Recovery Time Objective (RTO)**, and their actual measured values.
3. Choose a specific failure scenario and service scope for each restore drill.
4. Verify a backup chain consisting of snapshots, incremental changes, WAL/oplog/change logs, and metadata.
5. Confirm a consistent recovery point when data spans shards, replicas, and multiple systems.
6. Calculate bottlenecks in backup size, bandwidth, IOPS, replay, index builds, and warm-up.
7. Measure RTO from the exact incident milestone to the exact milestone where the application meets recovery criteria.
8. Verify data correctness, business invariants, idempotency, deletes, permissions, and CDC after restore.
9. Design drills tailored to MongoDB, Cassandra, DynamoDB, Redis, Elasticsearch/OpenSearch, and Couchbase.
10. Organize synthetic workloads, fault injection, runtime metrics, go/no-go gates, and evidence reports.
11. Write Java/JUnit 5 code for post-restore data checks and timeline measurement.
12. Create a runbook clear enough for someone who did not author the backup to perform recovery under proper oversight.

---

## 2. Four Levels of Backup Evidence

| Level | Evidence | What is **not** yet proven |
|---|---|---|
| **B1 — Job completed** | Scheduler reports `SUCCESS` | All artifacts can be read/decrypted |
| **B2 — Artifacts verified** | Checksums, manifest, lineage, keys, and log chain are valid | Engine can actually restore and data is correct |
| **B3 — Restore verified** | Restored into an isolated environment and verified data/schema | Application serves within target recovery time |
| **B4 — Service recovered** | API performs safe reads/writes, dependencies are correct, p99/goodput meet SLO | Failure scenarios not yet rehearsed |

A process that only has B1 should not report "RTO tested". Instead, the report should record each layer with existing evidence and what remains pending verification.

### 2.1. B1 Is Only a Job Signal

A job may have created files while missing a shard, copying to the same failure domain, or failing to retain the encryption key. A completed job does not prove all dependencies exist.

### 2.2. B2 Is Physical and Recovery-Chain Verification

Checks such as checksums and manifests help identify corrupt files or missing segments. They do not detect a snapshot containing logical errors written by the application prior to the backup point.

### 2.3. B3 Requires Using Real Restore Tools

Perform the restore on the target version/config, open the database, read data, and verify metadata and business invariants. Do not merely test archive extraction.

### 2.4. B4 Must Be Measured at the Service Layer

The application must be able to handle a defined set of operation classes, such as `GetOrder`, `CreateOrder`, `ReserveStock`, `RevokeAccess`. Seeing a node `UP` or a TCP port open is insufficient.

---

## 3. Two Key Metrics: RPO and RTO

### 3.1. RPO — How Far Back Can Data Roll Back?

RPO is the target for the **recoverable data point lag** when a given type of incident occurs.

~~~text
09:57:00  Latest verified recoverable commit position
10:00:00  Failure begins
10:30:00  Restored cluster opens
~~~

If committed state up to 09:57:00 is recovered, the **recovery-point gap** relative to the 10:00 failure is 3 minutes. The 10:30 milestone is when the cluster opened, **not the recovery point**.

### 3.2. RTO — How Long Until Committed Service Level Is Restored?

RTO is the maximum target duration from the **agreed starting milestone** until the service meets the **definition of recovery**.

~~~text
10:00  Failure starts
10:04  Alert fires
10:15  Operator chooses recovery plan
10:35  DR environment provisioned
11:20  Data restored
11:42  Log replay completed
12:00  Business invariants verified
12:12  Cutover
12:25  API p99/goodput stable and writes safe
~~~

With the recovery definition being "critical read/write APIs are safe and stable", the measured RTO is **2 hours 25 minutes**, not 1 hour 20 minutes (when the restore tool finished).

### 3.3. Distinguishing Targets from Actual Values

- `targetRpo`: maximum data loss interval accepted by the business.
- `verifiedRecoverablePoint`: latest restorable point/position under the failure scenario.
- `actualRecoveryGap`: lag relative to the failure timestamp.
- `targetRto`: committed recovery time per scope.
- `actualRto`: duration measured from fault start to the service-recovered gate.
- `observedBusinessLoss`: transactions/side effects that are missing or require reconciliation.

### 3.4. Do Not Promise RPO=0 Just Because Replicas Exist

Replicas can be asynchronous, and logical errors can propagate to all replicas. You must consider ACK/durability/replication policy and failure domains.

### 3.5. RTO Can Be Split by Capability

Illustrative targets:

| Capability | Recovery gate | Target RTO |
|---|---|---:|
| View orders | Point reads are accurate and authorized | 30 minutes |
| Create new orders | Writes commit safely and payment reconciliation works | 60 minutes |
| Search | Search index meets coverage and freshness | 4 hours |
| Historical analytics | Reports are accurate, backfill completed | 24 hours |

Do not use a single "cluster healthy" status to declare all four gates met.

---

## 4. Every Drill Must Have a Clear Failure Scenario

Different incidents lead to different procedures and RPO/RTO:

| Incident | Risk | Typical recovery path |
|---|---|---|
| Single process crash | Connection interruption | Restart/HA failover, usually no restore needed |
| Disk loss on one replica | Replica missing data | Rebuild/reseed from peers/backup |
| Loss of multiple replicas | Insufficient quorum/availability | Restore copy or seed new nodes |
| Loss of Availability Zone | One infrastructure failure domain lost | Multi-AZ failover/capacity |
| Loss of entire region | Source and many in-region backups lost | Offsite/DR region restore or failover |
| Accidental collection deletion | Deletes propagate to replicas | PITR prior to operation + reconcile |
| App writes corrupted data | Schema-valid corruption | Find clean point, partial restore, safe replay |
| Ransomware/compromised account | Source and backups at risk of deletion | Immutable/offline copies, independent credentials |
| KMS key unavailable | Cannot decrypt backup | Key recovery/custody and DR access |
| Restore from old snapshot | Deleted/revoked data may resurrect | Deletion/revocation reconciliation |

**Do not perform network partitions, volume wipes, region failovers, or key destruction on production just for drills**. Use isolated staging/DR or an approved chaos program.

### 4.1. Measure the Right Failure Domain

A backup in the same AZ may survive a process crash, but it will not help if the entire AZ fails. Tests must simulate the loss of **the resources the plan is intended to survive**, without accidentally using backups located in the assumed-lost domain.

### 4.2. One Test Does Not Prove the Entire Table

A drill restoring a table from a snapshot does not automatically test a region outage or compromised IAM. Clearly state the scope and mark uncovered areas as `NOT_COVERED`.

---

## 5. Defining Successful Recovery at the Business Level

A `Service Recovery Contract` should document:

~~~yaml
recoveryContract:
  service: orders
  scenario: full-primary-region-loss
  businessOwner: order-domain
  technicalOwner: data-platform
  clockStart: incident-failure-start
  clockStop: critical-operations-stable
  rpoObjective: PT5M
  rtoObjective: PT1H
  criticalOperations:
    - GetOrder
    - CreateOrder
    - CancelOrder
  correctnessGates:
    - no-cross-tenant-access
    - no-double-charge
    - no-unreviewed-missing-acknowledged-order
    - deleted-or-revoked-data-reconciled
  performanceGates:
    - p99-within-approved-slo
    - error-rate-within-approved-slo
    - sufficient-throughput
  evidence:
    - backup-manifest
    - verified-checkpoint
    - restore-event-timeline
    - reconciliation-report
    - application-canary
~~~

This is an **illustrative** template. Values must be approved by owners; there is no universal RPO/RTO across every NoSQL engine or every company.

### 5.1. `GetOrder` Passing Does Not Guarantee `CreateOrder` Passes

A replica or restored database may be readable without having a primary/quorum to accept writes. Operation-level canaries are required.

### 5.2. "Stable" Must Have Thresholds

For example, requiring 5 consecutive minutes meeting error rate/p99/throughput under a synthetic workload with representative ratios, rather than a single successful request.

### 5.3. Partial Recovery

You may declare `PARTIAL_RECOVERY` if point reads work while payments/new orders are not yet safe; do not record `FULL_RECOVERY` when only one feature is up.

---

## 6. Which Data Must Move Together During Restore?

A system typically includes:

~~~mermaid
flowchart TD
    API["Java Order API"] --> ORD["Authoritative Orders NoSQL"]
    API --> INV["Inventory ledger"]
    API --> REDIS["Redis: session/idempotency"]
    ORD --> OUTBOX["Outbox / CDC"]
    OUTBOX --> KAFKA["Event broker"]
    KAFKA --> SEARCH["Search projection"]
    KAFKA --> ANALYTICS["Analytics"]
    API --> PAY["Payment provider"]
    ORD --> OBJ["Invoice objects"]
    KMS["KMS / IAM / TLS"] -.-> ORD
    SCHEMA["Schemas / index definitions / IaC"] -.-> ORD
~~~

If you restore only `ORD` while leaving Kafka offsets in the future, downstream consumers may assume they already processed events that no longer exist in Orders after restore. If you restore only the database without KMS keys, encrypted data may be unreadable.

### 6.1. Create a Recovery Dependency Inventory

Each component should record:

- Asset ID, owner, system of record.
- Regions/AZ/failure domains.
- Backup method and retention.
- Encryption keys, restore permissions, and secret references.
- Schema/index/driver version.
- Snapshot/log positions.
- Upstream/downstream connectors.
- Read/write consistency contract.
- Where derived data can be rebuilt from.
- Reconciliation oracle.
- The asset's own RPO/RTO scope.

### 6.2. A Cache May Be More Critical Than Its Name Suggests

Redis holding a derived product cache is different from Redis holding the **sole** idempotency ledger or pending jobs. Data carrying business side effects must never be arbitrarily marked disposable.

### 6.3. External Systems Are Outside DB Backups

Captured payments, sent emails, or shipping requests do not automatically roll back when NoSQL restores to the past. A reconciliation step is required.

---

## 7. Components of a Recovery Chain

A system may use:

~~~text
Full snapshot S0 (position 1000)
   +
Incremental I1 (1001..1500)
   +
Incremental I2 (1501..1900)
   +
Archived WAL/oplog/change records (1901..1950)
   =
Recoverable state through position 1950
~~~

### 7.1. The Baseline

There must be a valid snapshot/backup covering the exact source scope (collection/table/shards) with complete metadata.

### 7.2. Incremental Segments

Each segment needs valid lineage, ordering, and checksums; you cannot miss a middle segment and still claim recovery up to the final segment.

### 7.3. Continuous Logs or PITR

To stop at a point very close to the incident, there must be a log/replay source supported by the engine or tooling with appropriate retention and consistency.

### 7.4. Snapshot Position Differs from Job Completion Time

A snapshot may start at 02:00 and finish uploading at 02:14, while its logical checkpoint is 02:00 or a specific position. Do not automatically treat 02:14 as the recovery point.

### 7.5. The Recovery Point Must Survive the Failure Domain

A recent snapshot on a lost disk does not count as a recoverable point in a disk-loss test. The point must come from copies **actually still accessible** under the fault context.

### 7.6. Chain Tests Should Intentionally Drop a Segment

In an isolated test environment, simulate a missing incremental segment to verify the restore **fails closed** rather than silently skipping records.

---

## 8. Pre-Restore Verification Checks

Inventory and verify:

1. Backup job metadata.
2. Artifact path/size/checksum.
3. Snapshot/base/incremental dependency graph.
4. Database/schema version compatibility.
5. Data from all required shards/ranges.
6. Snapshot/replay consistency scope.
7. Object storage permissions.
8. KMS keys and decrypt permissions in the recovery environment.
9. Retention and legal hold.
10. Backup repository is not inside the simulated lost failure domain.
11. Restore tool version and manifest schema.
12. Valid recovery target checkpoint/time.
13. Log continuity with no gaps.
14. Recovery destination has sufficient disk, CPU, RAM, and network.
15. Restore permissions do not allow damaging production source.
16. Restore runbook has an assigned operator/approver.

If an essential item is unknown, mark `UNKNOWN`/`BLOCKER`. Do not treat an empty field as PASS.

---

## 9. Consistent Snapshots: A Hard Problem in Distributed NoSQL

For example:

~~~text
Shard A snapshot at 09:59:58
Shard B snapshot at 10:00:04
Shard C snapshot at 09:59:52

Order transfer crosses shards A and B at 10:00:01
~~~

A snapshot taken at three different timestamps can capture half of a workflow, causing resource transfers after restore to fail total-conservation invariants.

### 9.1. Local Crash-Consistent Differs from Cluster-Consistent

A volume snapshot may suffice for crash recovery of **a single node**. It does not prove consistency across multiple nodes/shards or with external event systems.

### 9.2. A Logical Cut Must Be Defined

Options depend on the engine/tooling:

- Engine-supported cluster backup/PITR.
- Coordinated consistent snapshots.
- Base snapshot + log positions per shard.
- Temporarily coordinated writes/quiesce if architecture permits.
- Reconcilable event ledger when no global snapshot exists.

### 9.3. UTC Timestamps Do Not Automatically Create Global Transactions

Node clocks can drift. Two snapshots "in the same minute" do not guarantee all causal dependencies are covered.

### 9.4. When a Consistent Cut Cannot Be Obtained

You must document the consistency gap, design reconciliation, and prove business invariants after recovery.

---

## 10. Data Recovery Must Not Omit Deletes and Revocations

A user requests deletion of their data at 10:15. A snapshot at 10:00 still contains that record. If after a region loss you restore the 10:00 snapshot and open the API, deleted data can reappear.

### 10.1. Test Deletion Replay

Create a synthetic record, take a snapshot, execute a valid delete, restore the snapshot, and apply the deletion ledger/events per policy. Check all read paths that could return that record.

### 10.2. Revoked Permissions

Restoring old credentials/permissions can re-grant access that an admin already revoked. This is a safety test, not merely a record count.

### 10.3. Tombstones and TTL

MongoDB TTL, Cassandra tombstones, DynamoDB TTL, Redis expiry, and search deletion each have different mechanisms. Restores must comply with actual expiration/deletion policies; physical deletion may be asynchronous.

### 10.4. Do Not Always Replay Every Event

If you restore to a point before a logical bug and then replay the accidental delete as well, the bug reappears. You must distinguish **legitimate deletes/updates** from **corrupting operations** and approve filters/reconciliation.

### 10.5. Retention and Compliance

Recovery must comply with data residency, retention, deletion requirements, and legal holds for each asset. Do not copy raw PII into staging outside permitted boundaries.

---

## 11. Post-Restore Data Correctness Gates

A database that opens but contains wrong data is still a failed recovery.

| Oracle | Example |
|---|---|
| **Record coverage** | Count logical IDs by tenant/range/cohort |
| **Integrity** | Checksums/canonical hashes, no missing segments |
| **Schema** | Field types, validation, indexes, and constraints |
| **Business invariant** | No overselling, no negative balances |
| **Uniqueness** | No duplicate active identifiers |
| **State transitions** | No order statuses regressing against policy |
| **Idempotency** | Retries do not double-charge or duplicate orders |
| **Security** | Tenant A cannot read Tenant B's data |
| **Deletion** | Deleted/revoked items are not resurrected |
| **External reconciliation** | DB charges match payment provider |
| **CDC/outbox** | No skipped events and no duplicated side effects |
| **Freshness** | Restored projection meets checkpoint/lag contract |

### 11.1. Equal Counts Are Not Enough

Two sets can both have 1 million records while differing by 10,000 IDs and still share the same count. You must compare identity and payload using a canonical representation.

### 11.2. Raw Byte Checksums Can Be Meaningless

Different BSON/JSON/column formats or differing field orders can produce different byte hashes even when logical values match. Define canonical data schemas, currency precision, timestamps, and null semantics.

### 11.3. Read at Appropriate Consistency

Reading from a stale replica can cause the oracle to report false errors. Read from the authoritative source or an engine-appropriate consistent snapshot/watermark.

### 11.4. Check History, Not Just Final State

If two customers both received the same ticket and the system later compensated one, the final snapshot might look "clean". You must reconcile successful receipts and audit history.

---

## 12. Unknown Write Outcomes After an Incident

An order creation request:

~~~text
Client sends CreateOrder(requestId=R42)
Database commits
Server crashes before ACK reaches Java client
Client sees timeout
~~~

After restore or failover, the client must determine whether operation `R42` committed or not. Retrying with a new ID can create a duplicate order.

### 12.1. Stable Operation ID

The idempotency key/request ID should be bound to the business operation, payload hash, and a sufficiently durable authority.

### 12.2. Verify from Independent Sources

Reconcile the record, request ledger, and external provider receipts when operations have side effects.

### 12.3. Do Not Infer Rejection from Timeout

Outcomes must be able to represent `SUCCESS`, `DEFINITELY_REJECTED`, `UNKNOWN`.

### 12.4. Restore Can Lose the Recent Ledger

If the source is restored to a point older than a payment charge, the idempotency ledger must be rebuilt/reconciled before allowing real-money retries.

---

## 13. From Which Milestone to Which Milestone Is RTO Measured?

Choose the milestones **before the drill**, and do not change them after seeing results.

A suggested timeline:

~~~mermaid
flowchart LR
    F["T0: Fault starts"] --> D["Detect"]
    D --> T["Triage / decision"]
    T --> P["Provision DR"]
    P --> R["Restore + replay"]
    R --> V["Validate data"]
    V --> C["Cutover / refresh clients"]
    C --> S["T1: Service SLO stable"]
~~~

### 13.1. Milestones to Collect

- `failureStartedAt`.
- `failureDetectedAt`.
- `incidentDeclaredAt`.
- `recoveryDecisionAt`.
- `drProvisionedAt`.
- `backupAccessReadyAt`.
- `restoreStartedAt`.
- `restoreCompletedAt`.
- `replayCompletedAt`.
- `dataVerifiedAt`.
- `applicationCanaryPassedAt`.
- `trafficCutoverAt`.
- `serviceStableAt`.

### 13.2. Measuring Business RTO

\[
RTO_{\text{actual}} = T_{\text{serviceStable}}-T_{\text{failureStarted}}.
\]

This is the measurement when the contract defines start/stop this way. If an SLA chooses a different starting point, declare it explicitly; do not silently change the formula.

### 13.3. Recovery Time and Incident Resolution Differ

Some analytics batches may continue backfilling after the critical API opens. Record `critical-service-restored` and `full-system-recovered` as two distinct milestones.

### 13.4. Do Not Subtract "Approval Wait" Time

If approval time sits between failure and service recovery, it contributes to RTO under the contract. Good runbooks reduce this duration through prior preparation.

---

## 14. Critical Path Formula and Performance Budget

A simple model:

\[
T_{\text{total}} \approx
T_{\text{detect}}+
T_{\text{triage}}+
T_{\text{provision}}+
T_{\text{transfer}}+
T_{\text{restore}}+
T_{\text{replay}}+
T_{\text{validate}}+
T_{\text{cutover}}+
T_{\text{warmup}}.
\]

In practice, some steps can run in parallel. In that case, measure the **critical path** and actual start/end timestamps rather than double-counting.

### 14.1. Budgeting by Phase

| Phase | Illustrative budget |
|---|---:|
| Detection + incident declaration | 5 minutes |
| Triage + approve recovery point | 10 minutes |
| Provisioning/keys/network | 15 minutes |
| Transfer + restore | 45 minutes |
| Replay + indexes | 20 minutes |
| Business validation | 15 minutes |
| Cutover + warm-up | 10 minutes |
| **Sequential total** | **120 minutes** |

If the target RTO is 90 minutes, this design is **not feasible sequentially**; parallelization, warm standby, or another architecture is needed before an incident happens.

### 14.2. Do Not Cut Validation to Make RTO Look Good

A restored cluster serving wrong-tenant data in 30 seconds must not be considered a success simply because it met the target duration.

### 14.3. Measure Repeatedly

A single best drill of 45 minutes does not prove every DR drill will be under 60 minutes. Report the actual distribution, max, p50/p95 when enough samples exist, and reasons for variance.

---

## 15. Calculating Restore Bandwidth by Data Size

Suppose a backup of \(S\) TiB needs to be transferred at effective transfer speed \(B\) MiB/s:

\[
T_{\text{transfer}}(\text{seconds})
=
\frac{S\times1024\times1024}{B}.
\]

With \(S=2\) TiB and \(B=400\) MiB/s:

\[
T \approx 5243\text{ seconds}\approx87.4\text{ minutes}.
\]

**Downloading the backup alone already exceeds a 60-minute RTO**, not even counting decompression, disk writes, index builds, log replay, validation, and cutover.

### 15.1. Effective Throughput Differs from Nominal

A 10 Gbps link does not mean backup restore runs at that full rate; object-storage limits, encryption, CPU, destination IOPS, and parallelism also constrain it.

### 15.2. Compressed Data

Fewer backup bytes do not necessarily restore faster if decompression is CPU-bound or generates heavy random writes.

### 15.3. Incremental Restore

A long chain of incremental segments can increase apply time and file-open overhead even when total bytes are small.

### 15.4. Search/Index Reconstruction

After data restore, building indexes/compaction can be the largest bottleneck; it must be measured.

### 15.5. Throughput Under Production Traffic

Restoring on an idle cluster can be faster than running while serving queries alongside reindexing/replay. For hot recovery, contention must be measured.

---

## 16. Scaling Test Size for Reliable RTO Measurement

A 1 GiB restore finishing in 20 seconds cannot simply be linearly extrapolated to 10 TiB.

### 16.1. Choosing a Representative Dataset

Needed attributes:

- Logical data size and physical backup bytes.
- Number of documents/items/partitions.
- Size p50/p95/p99/max.
- Hot key/tenant distributions.
- Secondary indexes.
- TTL/deleted records/tombstones.
- Historical schema cohorts.
- Change-log volume.
- Compression ratio.
- Replication/shard layout.

### 16.2. Test Tiers

- **Smoke:** a few MB/GB to catch tool/credentials/schema errors.
- **Representative:** size and distribution reflecting real workload.
- **Scale/soak:** near-production size, log backlog, and peak write rates.
- **Disaster rehearsal:** failure domain and DR topology accurately simulated.

### 16.3. Do Not Arbitrarily Move Production PII to Staging

Use synthetic data with realistic statistics or policy-compliant masked data. Key space, histograms, and mutation patterns can be representative without exposing sensitive content.

---

## 17. Catch-Up Time for Writes Occurring During Restore

If the source keeps receiving writes during backfill/copy, the target must keep up with the **change rate**.

Suppose:

- Historical restore/backfill has 2 hours remaining.
- Source produces 10,000 mutations/s.
- CDC/replay processes 12,000 mutations/s.

If the backlog has reached 72 million events, net catch-up capacity is only 2,000 events/s and ideal backlog clearance takes 10 hours, **not counting newly arriving events and variability**.

### 17.1. Backlog Formula

When arrival rate \(\lambda\) and replay capacity \(\mu\) are steady, with \(\mu > \lambda\):

\[
T_{\text{catchup}}\approx\frac{Backlog}{\mu-\lambda}.
\]

If \(\mu\le\lambda\), the backlog will not shrink under the steady-state model.

### 17.2. Avoid Uncontrolled Catch-Up

CDC replay, index builds, cache warm-up, and client retries can all compete for disk/CPU/network. Use admission control and rate limits rather than unbounded concurrency.

### 17.3. Inspect Per-Partition Lag

A few hot partitions may lag even when the global average looks fine. Cutover must account for the worst-impacted cohort if the contract requires it.

### 17.4. Stopping Criterion

Report `replay complete` only when the watermark/commit position and data oracle pass, not merely when a consumer queue temporarily reads zero.

---

## 18. Cutover Is Part of the Restore

After the database restore finishes, the application still must:

1. Verify network/DNS/private endpoints.
2. Validate TLS certificates/SAN and IAM/RBAC.
3. Update secrets/configs/connection strings.
4. Ensure drivers refresh topology.
5. Prevent split-brain/dual-primary writes.
6. Confirm the new data authority and isolate the old source.
7. Route test traffic to DR.
8. Check p99/goodput/error rate.
9. Check retries, idempotency, and CDC consumer offsets.
10. Observe a stability window before stopping the RTO clock.

### 18.1. DNS TTL Does Not Equal Client Reconnect Time

Java apps have DNS caching, driver topology caches, and connection pools; changing DNS does not guarantee every request immediately hits the right cluster.

### 18.2. Failback Differs from Failover

Once DR becomes the primary write source, returning to the old region may require reverse replication and a reconciled cut. Do not treat rollback as merely a DNS switch.

### 18.3. Block Unsafe Writes

If it is unclear which source is authoritative, temporarily restrict writes with side effects rather than letting both old and new clusters accept writes without a conflict protocol.

---

## 19. MongoDB: What Scope Should Backup/Restore Verify?

### 19.1. Replica-Set Failover Does Not Replace Backups

A replica set provides high availability; an erroneous `deleteMany` can propagate to all members. Logical-corruption drills require PITR or historical backups, not merely promoting a secondary.

### 19.2. Logical Backup

`mongodump`/`mongorestore` can fit certain purposes (dev, scoped logical export/restore). When data is actively written, an appropriate consistency mechanism and log coverage are needed. Do not treat per-collection dumps as an atomic snapshot across a sharded cluster.

### 19.3. Physical/Snapshot Backup

Storage snapshots/managed backups must follow engine protocols for consistent data, oplog coverage, and restore compatibility. Do not arbitrarily copy files on a live writing node.

### 19.4. PITR

When a backup solution supports PITR, a verified base and log sequence are needed; a finite replica oplog window **does not automatically guarantee** infinite PITR or any arbitrary timestamp.

### 19.5. Sharded Cluster

You must verify config metadata, shard topology, routing, indexes, users/roles, and the consistency point across all shards in scope.

### 19.6. After Restore

Check `hello`, `rs.status()`/cluster topology with test privileges, read/write concerns, secondary lag, transaction/canary operations, change streams, and index build progress. A `ping` command is insufficient to prove API readiness.

### 19.7. Test Scenarios

- Restore a deleted collection.
- Restore an entire replica set/cluster.
- Replay oplog up to before logical corruption.
- Reconcile writes after the selected restore point.
- Verify IDs/versions, transactions, deletion and payment ledgers.
- Run representative query load while indexes are still cold.

### 19.8. Distinguish Managed vs Self-Hosted

Backup/PITR/restore capabilities depend on the specific MongoDB deployment and management product. Document the version, tool, storage, and restore target rather than inferring from the generic name "MongoDB".

---

## 20. Cassandra: Snapshots, SSTables, Commit Log, and Repair

Cassandra stores data by token ranges and replicas. One node's snapshot cannot represent all data if that node does not own all ranges.

### 20.1. Verify Artifact Coverage

Confirm all keyspaces/tables/ranges needing protection, schema/roles, and replication configuration. Each cluster topology requires a tailored backup/restore plan.

### 20.2. `nodetool snapshot`

Cassandra takes SSTable snapshots. To fully recover to a recovery point, you must know the snapshot scope and uncovered writes; incremental backup and commit log archiving/PITR require proper tooling and procedures, not merely running a snapshot command.

### 20.3. Restore Is More Than Copying Files

You may need engine-supported procedures to prepare data directories, schema, token placement, startup, streaming, compaction, repair, or rebuild depending on version. Do not arbitrarily copy SSTables from any node to another and start it.

### 20.4. Tombstones and Resurrected Data

An old replica or restored snapshot may lack tombstone/delete history. Check the repair horizon and committed deletes to prevent zombie data.

### 20.5. Consistency Requirement

A node in `UN` state does not prove `LOCAL_QUORUM` queries can all succeed; sufficient replicas/availability are needed per partition and DC.

### 20.6. Restore Performance

Measure data streaming, compaction pressure, hints/repair backlog, read p99, and coordinator timeouts under load. It can take hours after a node comes up before SLOs are met.

### 20.7. Valuable Drills

Recover one node from snapshot+rebuild and measure time to serving; run another DR drill restoring cluster/data scope in an isolated topology, verifying all token ranges and deleted rows.

---

## 21. DynamoDB: PITR/Restore Tests Must Include Reconfiguration

DynamoDB is a managed service; users do not manually stop/start storage nodes. Within authorized AWS scopes, you can rehearse on-demand backup/PITR and restore to a new table.

### 21.1. Determine the True PITR Window

Query earliest/latest restorable time from the service API/console for the current table. Do not infer from `ACTIVE` that PITR is enabled.

### 21.2. Restore to a New Target Table

A standard restore flow creates a new table; verify table status, items, keys/indexes, and additional settings, without overwriting a running source via uncontrolled actions.

### 21.3. Do Not Assume All Table Settings Are Preserved

Verify the actual components required by the application: GSIs, TTL, Streams, IAM/resource policies, encryption, autoscaling/capacity, tags, alarms, global-table relationships, and backup policy. Include reconfiguration work in RTO.

### 21.4. GSI Consistency

Do not use an eventually consistent GSI read as an immediate oracle for newly written data if the contract requires read-your-writes. Use the base table/authoritative read path when appropriate.

### 21.5. Read-Only Preflight Example

~~~bash
aws dynamodb describe-continuous-backups \
  --table-name orders-dr-test

aws dynamodb describe-table \
  --table-name orders-dr-test
~~~

These commands assume AWS CLI is configured against the **test account and region**. They only observe state and perform no restore. Do not run create/delete/restore operations with side effects without verifying account/region/resource.

### 21.6. Measuring Service-Ready

The table becoming `ACTIVE` does not prove the application has cut over, SDK endpoints/IAM are correct, Streams consumers are healthy, hot partitions are not throttling, or business logic will not double-charge.

### 21.7. Global Tables

Cross-region replication does not replace historical backups against logical deletion. Test global-table conflicts/failover separately if included in the recovery contract.

---

## 22. Redis: Persistence Recovery and Cache/State Correctness

### 22.1. RDB and AOF

RDB snapshots and AOF have durability/restore behaviors depending on configuration, fsync policy, failover, and storage. Do not infer from a `PONG` after restart that all ACKed writes were recovered.

### 22.2. Is Redis Only a Derived Cache?

If all keys are recomputable cache, you may choose not to retain Redis RPO, but you must test **cache cold-start** and the resulting load surge on the NoSQL source.

### 22.3. Does Redis Hold Critical State?

If it holds idempotency, sessions, rate-limit, queue, or lock tokens, separate RPO/RTO rules are needed. Losing an active idempotency ledger can cause duplicate side effects.

### 22.4. Cluster/Sentinel

Restoring one master's snapshot is insufficient if slot ownership, Sentinel discovery, replication/failover topology, and client routing are incorrect.

### 22.5. TTL/Expiration After Restore

Do not restore an expired session and allow it to authorize requests. Application contracts should verify `expiresAt` rather than relying solely on physical removal.

### 22.6. Cache Stampede

Test warm-up with bounded representative load, single-flight/circuit breakers/rate limiting; do not let all clients refetch the catalog simultaneously.

---

## 23. Elasticsearch/OpenSearch: Index Restore and Search Service Recovery

### 23.1. Repository/Snapshot

Use engine- and version-appropriate snapshot APIs/repositories; copying live index directories is not an equivalent backup.

### 23.2. Restore Scope

Check index mappings, templates, analyzers, aliases, pipelines, metadata, security context, and data streams if used.

### 23.3. Snapshots May Not Share the Source NoSQL Checkpoint

If Orders has updated to version 8 while the search snapshot is only at version 6, rebuild/replay from the authoritative source and CDC watermark.

### 23.4. Health Colors Are Not a Business Oracle

Cluster `green`/`yellow`/`red` helps inspect shard allocation, but does not automatically confirm search results are accurate or latency meets SLO.

### 23.5. Measuring Search RTO

Include repository restore, shard recovery, index warm-up, query canaries, alias cutover, search freshness, and p99 under representative traffic.

### 23.6. Separate Search RTO from Order Write RTO

You can prioritize restoring critical order writes first while search rebuilds afterward; transparently record a `DEGRADED` state.

---

## 24. Couchbase and Other NoSQL Engines: Avoid a One-Size-Fits-All Playbook

For Couchbase, evaluate buckets/scopes/collections, data/index/query services, CAS/transaction semantics, vBucket ownership, rebalance, backups, and metadata specific to the product/version.

A proper restore test must:

- Choose a supported backup/restore tool for the installation.
- Identify data, indexes, users/roles, and service configs that must stay aligned.
- Measure restore duration per service.
- Verify ownership/replica placements and rebalancing.
- Verify SDK reconnect and query/KV readiness.
- Measure cluster goodput/p99 after warm-up.
- Reconcile exact versions/CAS and business invariants.

Similarly, Neo4j, ScyllaDB, FoundationDB-based products, or RocksDB state stores require **dedicated runbooks and semantics**; do not assume snapshots/backups are interchangeable across engines.

---

## 25. Recovering from Logical Corruption Requires a "Clean Point" Oracle

If an application writes wrong prices for 100,000 products at 10:10:

~~~text
10:00  Clean snapshot
10:05  Legitimate orders continue to be written
10:10  Bug begins corrupting prices
10:17  Bug detected
10:20  Writes stopped/quarantined
~~~

If you restore the entire database to 10:00, you may lose legitimate orders from 10:05. If you replay the entire log to 10:20, you re-apply the bug.

### 25.1. Strategies That May Be Needed

- Identify the set of affected entities.
- Restore into an **isolated environment** at a point before the bug.
- Compare against authoritative data/ledger.
- Selectively apply valid changes after that point.
- Rebuild projections and indexes.
- Reconcile outside the database.
- Approve cutover/repair with supporting evidence.

### 25.2. Do Not Delete the Corrupted Source Before Investigation

Preserve logs/backup manifests/affected IDs and audit evidence per retention/security policy.

### 25.3. Time-to-Detect Affects PITR Feasibility

If corruption is discovered after 30 days while PITR retains only 7 days, no clean recovery point may remain. Recovery tests should exercise appropriate detection-delay scenarios.

---

## 26. Backup Integrity Differs from Business Correctness

A file with a matching SHA-256, successful decryption, and valid parsing can still contain:

- Duplicate active emails.
- Negative inventory.
- Unreconciled payments.
- Records with a wrong `tenantId`.
- Rounded `amount` fields.
- An older event version overwriting a newer version.
- Sensitive deleted data resurrected.

### 26.1. Three Verification Layers

1. **Physical:** bytes, checksums, manifest, file decryptability.
2. **Logical:** schema, IDs, constraints, counts, index/query outputs.
3. **Business:** invariants, external receipts, tenant isolation, authorization, deletion, side effects.

### 26.2. An Oracle Should Be Independent

Do not rely solely on `deserialize(serialize(x)) == x` using the same buggy converter. For critical data, use canonical logical comparisons, independent ledgers, and domain owner reviews.

### 26.3. Consistent Observation Point

Do not compare a live source and a restored target at two different timestamps without accounting for intervening changes. Pick a logical cut/commit checkpoint and reconcile subsequent updates.

---

## 27. Java 17: Recording RTO Timeline with Order Validation

A class using `Instant`/`Duration` enables objective milestone reporting. `Clock` must be synchronized or have documented clock sources when collectors are distributed.

~~~java
import java.time.Duration;
import java.time.Instant;
import java.util.Objects;

public final class RecoveryTimeline {

    public record Result(
        Duration detectionTime,
        Duration restorePhaseTime,
        Duration endToEndRto,
        boolean objectiveMet
    ) {}

    public static Result evaluate(
            Instant failureStart,
            Instant failureDetected,
            Instant restoreStarted,
            Instant restoreFinished,
            Instant serviceStable,
            Duration rtoTarget) {

        Objects.requireNonNull(failureStart);
        Objects.requireNonNull(failureDetected);
        Objects.requireNonNull(restoreStarted);
        Objects.requireNonNull(restoreFinished);
        Objects.requireNonNull(serviceStable);
        Objects.requireNonNull(rtoTarget);

        if (rtoTarget.isNegative()) {
            throw new IllegalArgumentException("Negative target");
        }

        if (failureStart.isAfter(failureDetected)
                || failureDetected.isAfter(restoreStarted)
                || restoreStarted.isAfter(restoreFinished)
                || restoreFinished.isAfter(serviceStable)) {
            throw new IllegalArgumentException(
                "Invalid ordered timeline"
            );
        }

        Duration detect = Duration.between(
            failureStart, failureDetected);
        Duration restore = Duration.between(
            restoreStarted, restoreFinished);
        Duration rto = Duration.between(
            failureStart, serviceStable);

        return new Result(
            detect,
            restore,
            rto,
            rto.compareTo(rtoTarget) <= 0
        );
    }
}
~~~

### 27.1. What This Function Does

It computes durations and guards against invalid milestone ordering. It **does not prove** that the `serviceStable` timestamp is genuine. That must come from canary/load/business correctness gates.

### 27.2. Timezones and Monotonic Clocks

`Instant` yields comparable timestamps if machines are synchronized and sources are trustworthy. For internal latency measurement, `System.nanoTime()` is monotonic within one process; do not directly compare `nanoTime()` values across two hosts.

### 27.3. RTO Is Not Backup Age

Do not pass the snapshot timestamp into `restoreStarted`; they are distinct quantities.

---

## 28. Java JUnit 5: Validating Computed Durations

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.time.Duration;
import java.time.Instant;
import org.junit.jupiter.api.Test;

public class RecoveryTimelineTest {

    @Test
    void endToEndExceedsRestoreOnly() {
        var result = RecoveryTimeline.evaluate(
            Instant.parse("2026-11-14T10:00:00Z"),
            Instant.parse("2026-11-14T10:04:00Z"),
            Instant.parse("2026-11-14T10:35:00Z"),
            Instant.parse("2026-11-14T11:20:00Z"),
            Instant.parse("2026-11-14T12:25:00Z"),
            Duration.ofHours(2)
        );

        assertEquals(
            Duration.ofMinutes(45),
            result.restorePhaseTime()
        );
        assertEquals(
            Duration.ofMinutes(145),
            result.endToEndRto()
        );
        assertFalse(result.objectiveMet());
    }

    @Test
    void invalidTimelineCannotReportPass() {
        assertThrows(
            IllegalArgumentException.class,
            () -> RecoveryTimeline.evaluate(
                Instant.parse("2026-11-14T11:00:00Z"),
                Instant.parse("2026-11-14T10:59:00Z"),
                Instant.parse("2026-11-14T11:10:00Z"),
                Instant.parse("2026-11-14T11:20:00Z"),
                Instant.parse("2026-11-14T11:30:00Z"),
                Duration.ofHours(1)
            )
        );
    }
}
~~~

### 28.1. A Unit Test Is Not a Restore Drill

JUnit verifies timeline validation/formulas; it creates no backup, restores no database, and tests no canaries. Do not report `RTO VERIFIED` merely because this Java test passes.

### 28.2. Clocks Recording Drill Milestones

Use instrumentation/an incident controller recording events from trustworthy sources while saving logs to trace timestamps. Never manually adjust timestamps just to fit a target.

---

## 29. Java: Verifying RPO from a Verified Recoverable Point

Do not use the backup job completion time as the recovery point.

~~~java
import java.time.Duration;
import java.time.Instant;
import java.util.Objects;

public final class RecoveryPointCheck {

    public record Result(
        Duration recoveryGap,
        boolean objectiveMet
    ) {}

    public static Result evaluate(
            Instant failureStart,
            Instant latestVerifiedRecoverablePoint,
            Duration rpoTarget) {

        Objects.requireNonNull(failureStart);
        Objects.requireNonNull(latestVerifiedRecoverablePoint);
        Objects.requireNonNull(rpoTarget);

        if (rpoTarget.isNegative()) {
            throw new IllegalArgumentException("Negative RPO");
        }

        if (latestVerifiedRecoverablePoint.isAfter(failureStart)) {
            throw new IllegalArgumentException(
                "Recovery point after failure start"
            );
        }

        Duration gap = Duration.between(
            latestVerifiedRecoverablePoint,
            failureStart
        );

        return new Result(
            gap, gap.compareTo(rpoTarget) <= 0
        );
    }
}
~~~

### 29.1. Inputs Must Be Verified

`latestVerifiedRecoverablePoint` is valid only if baseline + logs + keys + scope can be recovered under the failure scenario. Do not return `Instant.now()` when backup metadata is missing.

### 29.2. One Point per Shard?

If each shard has a different latest restorable point, tooling/logic is needed to determine a **cluster-consistent cut** or declare a partial scope. Do not use the best shard's maximum point as cluster-wide RPO.

### 29.3. Unknown Data Loss

If there is a gap in log/commit history, the outcome should be `UNKNOWN`/`UNRECOVERABLE`, not a pass based on a decorative timestamp.

---

## 30. Java: Post-Restore Business Canary Checks

A restore integration test program must read the **real database** via the real repository/driver and compare against data seeded prior to the fault.

Define a simple contract:

~~~java
import java.util.Optional;

public interface RestoredOrderStore {
    Optional<OrderRecord> findByTenantAndId(
        String tenantId, String orderId
    );

    boolean createIfAbsent(
        String tenantId,
        String orderId,
        long amountMinor
    );

    record OrderRecord(
        String tenantId,
        String orderId,
        long amountMinor,
        String status
    ) {}
}
~~~

An acceptance test suite usable with a production adapter:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

public abstract class RestoreContractTest {

    protected abstract RestoredOrderStore restoredStore();

    // Records must be seeded in the snapshot/source
    // according to an approved pre-restore scenario.
    protected abstract String survivingOrderId();
    protected abstract String deletedOrderId();

    @Test
    void committedOrderIsRecoveredExactly() {
        var order = restoredStore()
            .findByTenantAndId(
                "tenant-A", survivingOrderId()
            ).orElseThrow();

        assertEquals("tenant-A", order.tenantId());
        assertEquals(10020L, order.amountMinor());
        assertEquals("PAID", order.status());
    }

    @Test
    void wrongTenantCannotSeeOrder() {
        assertTrue(
            restoredStore()
                .findByTenantAndId(
                    "tenant-B", survivingOrderId()
                ).isEmpty()
        );
    }

    @Test
    void deletedOrderIsNotVisibleAfterReconciliation() {
        assertTrue(
            restoredStore()
                .findByTenantAndId(
                    "tenant-A", deletedOrderId()
                ).isEmpty()
        );
    }

    @Test
    voidNewOrderCanBeWrittenSafely() {
        String id = "dr-canary-unique-id";
        assertTrue(
            restoredStore().createIfAbsent(
                "tenant-A", id, 2000L
            )
        );
        assertFalse(
            restoredStore().createIfAbsent(
                "tenant-A", id, 2000L
            )
        );
    }
}
~~~

### 30.1. Conditions for Suite Validity

`RestoredOrderStore` must connect to the restored target in an **isolated environment**, not a mock. IDs/canary data must be seeded and recorded in a manifest before the fault; do not use arbitrary production data.

### 30.2. Deletion and Idempotency

The `deletedOrderIsNotVisibleAfterReconciliation` test checks the final outcome; add ledger/receipt tests when side effects or complex deletion histories exist.

### 30.3. Write Canaries Must Be Safe

Create data only within an approved test tenant/namespace, with cleanup/idempotency, and without triggering real invoices, payments, or emails.

### 30.4. Illustrative Code

The example does not supply a concrete driver implementation; each team needs a real MongoDB/Cassandra/DynamoDB adapter and test fixtures with appropriate identities. This is a contract layer, not an executed test.

---

## 31. Measuring Service Stability Rather Than a Single Canary

Example 5-minute gate requirement:

~~~text
Critical read success rate:       >= 99.9%
Critical write success rate:      >= 99.9%
p99 GetOrder:                     <= approved limit
p99 CreateOrder:                  <= approved limit
Error rate excluding valid 4xx:  <= approved limit
Cross-tenant violations:         0
Duplicate charge effects:        0
Reconciliation blockers:         0
Required replica/quorum:         satisfied
CDC lag:                         within approved window
~~~

Thresholds must follow business SLOs; do not assume these illustrative numbers fit every application.

### 31.1. Traffic Volume Must Be Meaningful

A 5-minute window with zero requests yields an unmeasurable success rate; there must be sufficiently representative canary/synthetic load.

### 31.2. Liveness Differs from Readiness

A database process being alive does not guarantee read/write eligibility. In a quorum system, reads may work while writes cannot commit under the consistency policy.

### 31.3. Do Not Quietly Relax Consistency to Pass

Lowering write concern or switching to stale reads so canaries pass can violate the recovery contract.

### 31.4. Tiered Recovery Is Possible

A service can temporarily be `READ_ONLY_RECOVERED`, then `CRITICAL_WRITES_RECOVERED`, then `FULLY_RECOVERED`; record milestones explicitly and do not conflate them.

---

## 32. Running Restore Under Background Load and Retry Bursts

RTO on an idle system can be lower than in reality.

### 32.1. Sources of Load During Recovery

- Database log replay.
- Index/shard rebuilding.
- Anti-entropy/repair/compaction.
- Warm caches.
- Retry storms from Java clients.
- CDC consumer catch-up.
- Analytics/batch jobs.
- Connection pool ramp-up.
- Cross-region network transfer.

### 32.2. Load Control

Prioritize critical paths, throttle batch/repair/reindexing, use bounded queues/admission control, apply backoff+jitter, and avoid retry amplification.

### 32.3. Two-Phase Testing

1. Restore in isolation to measure raw capability.
2. Restore/cutover with a **representative workload** to measure user-visible RTO.

### 32.4. Do Not Push Load to Destructive Levels

Chaos/load tests need bounded budgets. Do not use a backup drill as an excuse to create a load spike on production dependencies.

---

## 33. Essential Metrics for a Restore Drill

| Metric | Purpose |
|---|---|
| `backup_last_success_timestamp` | When the backup job finished |
| `verified_recoverable_point_age_seconds` | Age of the actual restorable point |
| `backup_chain_missing_segments` | Detects PITR gaps |
| `backup_artifact_checksum_failure_total` | Corrupted artifacts |
| `backup_offsite_copy_lag_seconds` | Exposure during region loss |
| `restore_elapsed_seconds` | Raw restore phase |
| `restore_transfer_mib_per_second` | Actual data transfer throughput |
| `restore_replay_lag_seconds` | Backlog |
| `restore_index_rebuild_duration_seconds` | Index bottleneck |
| `dr_recovery_end_to_end_seconds` | RTO measured per contract |
| `dr_data_invariant_failures_total` | Correctness failures |
| `dr_unreconciled_transactions` | Side effects needing reconciliation |
| `dr_deleted_records_resurrected_total` | Deletion safety |
| `dr_canary_read_write_success` | Application service |
| `dr_api_p99_seconds` | Post-cutover SLO |
| `dr_client_retries_total` | Retry pressure |
| `dr_last_successful_drill_timestamp` | Freshness of DR evidence |

Metric names are **suggested examples**, not a claim that every engine's exporters provide them out of the box.

### 33.1. A Single `backup_success=1` Metric Is Very Weak

It does not tell you up to what point data is covered, whether it can restore in another region, or how long it takes to enter production service.

### 33.2. Avoid High Cardinality

Do not use order ID, email, request ID, or arbitrary tenant ID as Prometheus labels. Use scope/tier/scenario and keep detailed evidence in secure artifacts.

### 33.3. Monitor Failures of the Harness Itself

If a checker fails to run or loses traces, the result must not be marked `PASS`.

---

## 34. Reporting Drill Results: `PASS`, `FAIL`, `UNKNOWN`

| Result | When to use |
|---|---|
| `PASS` | RPO/RTO and correctness gates met within tested scope |
| `FAIL` | An objective or invariant was violated |
| `UNKNOWN` | Insufficient data to conclude |
| `NOT_RUN` | Test was not executed |
| `NOT_REPRESENTATIVE` | Environment does not simulate the claimed failure/load |
| `PARTIAL_RECOVERY` | Some operation classes recovered, short of full contract |
| `SKIPPED_INFRA` | Missing cluster/account/key/runner prevented execution |

### 34.1. Reporting a Green Test with Incomplete Confidence

> "Restoring 200 GiB of data on staging succeeded, measured RTO 38 minutes, zero invariant violations in test data. Not yet tested: 6 TiB production-size restore, region-loss failure domain, managed IAM restrictions, and index warm-up under peak traffic."

That is an **actionable** report, not a failure.

### 34.2. Passing Once Is Not Enough

Passing today does not prove the DR runbook remains valid after schema changes, indexes, topology changes, key rotation, or a 10x data growth.

### 34.3. Accountability Is Required

Business owners approve recovery objectives and correctness; SRE/data teams provide evidence; security/privacy teams review sensitive data handling; the incident commander decides cutover per the runbook.

---

## 35. Sample Recovery Report

~~~yaml
drillId: DR-ORDERS-2026-11-14
scenario: region-primary-unavailable
scope: order-read-and-write
environment: isolated-dr-staging
faultStartedAt: "2026-11-14T10:00:00Z"
faultDetectedAt: "2026-11-14T10:04:00Z"
restoreStartedAt: "2026-11-14T10:35:00Z"
restoreCompletedAt: "2026-11-14T11:20:00Z"
serviceStableAt: "2026-11-14T12:25:00Z"
recoverablePointAt: "2026-11-14T09:57:00Z"
objectives:
  rpoSeconds: 300
  rtoSeconds: 7200
observed:
  recoveryGapSeconds: 180
  endToEndRtoSeconds: 8700
  restorePhaseSeconds: 2700
  businessInvariantFailures: 0
  missingEvidenceCount: 0
result: FAIL
reason: "RTO exceeded; RPO and correctness checks met"
bottlenecks:
  - index-build-after-replay
  - application-cache-warmup
artifacts:
  - backup-manifest-with-verified-checkpoint
  - redacted-restore-timeline
  - reconciliation-report
  - api-canary-summary
limitations:
  - synthetic scale smaller than production
owner: data-platform
~~~

The numbers in the sample match the illustrative timeline: 10:00→12:25 = 145 minutes vs 120-minute target → `FAIL` even though the 3-minute RPO meets the 5-minute target.

### 35.1. Do Not Populate Reports with Guessed Numbers

The test runner must record observed timestamps and artifact metadata. Leave unknown fields as UNKNOWN rather than filling in `0`.

### 35.2. Conclude per Objective

Output `rpoPass`, `rtoPass`, `dataCorrectnessPass`, `serviceSloPass`, and `securityPass` separately. Overall status is `PASS` only when all required gates succeed.

---

## 36. Runbook A: Routine Restore Drill

### Phase 0 — Approval and Guardrails

1. Choose a specific scenario, e.g., primary region loss.
2. Document owner, RPO/RTO objectives, and failure-domain assumptions.
3. Select an isolated test account/region/cluster.
4. Confirm no unauthorized access or modification to production data.
5. Prepare synthetic canary records and unique operation IDs.
6. Declare stop conditions, rollback, and cleanup.
7. Assign operator, reviewer, and incident commander roles.

### Phase 1 — Baseline and Backup Chain

8. Capture source checkpoint and reconcilable committed transaction IDs.
9. Verify full snapshot/incremental/log manifests.
10. Verify the offsite copy has arrived in the right failure domain.
11. Test KMS decryption permissions and reading backup artifacts.
12. Check source/target engine/schema/tool compatibility.
13. Record source data size, mutation rate, indexes, and CDC positions.

### Phase 2 — Fault and Clock Start

14. Inject the fault **only in the authorized environment**.
15. Record `failureStartedAt` via an independent controller.
16. Monitor detection and escalation.
17. Select an available clean recovery point.
18. Record the decision to avoid choosing the point after inspecting outputs.

### Phase 3 — Actual Restore

19. Provision network, storage, compute, and IAM/keys.
20. Restore baseline and segments.
21. Replay logs up to the target point per engine protocol.
22. Verify cluster metadata/shards/indexes/roles.
23. Restore CDC/outbox offsets consistently.
24. Rebuild/reconcile search/cache and business dependencies.
25. Monitor CPU/IOPS/network/log replay/index progress.

### Phase 4 — Data and Application

26. Run physical/logical/business integrity checks.
27. Verify deletes/revocations/retention.
28. Reconcile external payment/fulfillment effects.
29. Run read/write canaries in the test namespace.
30. Apply realistic load and monitor error rate/p99/goodput.
31. Shift test traffic per plan.
32. Record `serviceStableAt` when all gates pass.

### Phase 5 — Reporting and Improvement

33. Compute actual RPO/RTO from designated milestones.
34. Record PASS/FAIL/UNKNOWN for each contract.
35. Store manifests, timelines, logs, source versions, and oracle results.
36. Analyze bottlenecks, manual delays, and untested failure domains.
37. Create corrective actions with owners and re-test criteria.
38. Clean up resources per approval while retaining valid evidence.
39. Update documentation and the next drill schedule.

---

## 37. Runbook B: Node Crash Without Full Restore

Do not default to a full restore when one node is lost while the replica set/cluster remains healthy.

### 37.1. Triage

- Process crash or host/network partition?
- Does quorum/leader still exist?
- Are writes ACKed under the contract still being served?
- Is the data volume truly lost or can it rejoin?
- Has the replica been offline past the history/tombstone window?

### 37.2. Choosing the Recovery Path

- Automatic failover.
- Restart from local WAL/journal.
- Replica rebuild/resync from healthy peers.
- Snapshot restore if local data is gone.
- Full DR only if the failure domain is larger.

### 37.3. Measuring Separate Targets

RTO for a node failure can be time from loss until API traffic stabilizes, rather than when background replica rebuild completes, **if the recovery contract permits serving with degraded redundancy**. However, record degraded/repair debt separately along with conditions to resume maintenance.

### 37.4. Do Not Stop the Next Node

If replicas/quorum are insufficient or repair lag is not decreasing, postpone the next rolling restart.

---

## 38. Runbook C: Recovering from Accidental Deletion

### 38.1. Contain and Preserve Evidence

Stop the offending writer, record delete operation IDs, affected collections/tables, and timestamps/positions. Preserve logs per policy.

### 38.2. Select a Clean Point

Identify a point prior to the logical deletion without **blindly discarding valid writes after that point**. A selective restore or reconciliation strategy is needed.

### 38.3. Isolated Restore

Restore into a separate namespace/table/cluster; do not habitually run `--drop` style commands on production. Confirm the exact target.

### 38.4. Reconcile

Extract clean records; re-apply required legitimate changes; protect user deletions/revocations and external side effects.

### 38.5. Cutover

Update the serving source only after the business oracle and authorization pass. Watch for late-arriving old events so they do not overwrite newer data.

### 38.6. Measuring RTO

Measure from incident/fault start per the contract, including time spent investigating when corruption occurred and deciding the recovery point.

---

## 39. Runbook D: Loss of Region or Cloud Account

### 39.1. Specific Conditions

- Source region/account may be completely unavailable.
- DNS, KMS, IAM, or the control plane may be impacted.
- Offsite backups must be independent of the failure domain.
- The DR account must have restore permissions pre-configured.
- Compute/network capacity and quotas in the target region must be sufficient.

### 39.2. Recovery

Provision with pinned IaC, attach encryption keys/roles, restore all supported datasets/cuts, replay logs, and configure endpoints.

### 39.3. Prevent Dual Writers

If the old region comes back online, do not allow it to automatically accept writes before authority/fencing/failback protocols are decided.

### 39.4. Account for All Time

IAM/KMS approval, network policies, quota increases, DNS propagation, cache warm-up, and client reconnects all contribute to RTO.

### 39.5. Security Drill

Do not expose sensitive backups on public endpoints or unprotected staging. Separate accounts/immutable copies help when primary admin credentials are compromised.

---

## 40. Matrix of 40 Backup/Restore and Recovery Time Test Cases

| ID | Scenario | What must be proven |
|---|---|---|
| DR01 | Backup job succeeds but artifact is missing | Do not falsely report backup recoverable |
| DR02 | One segment checksum is wrong | Restore fails closed |
| DR03 | Middle incremental segment missing | PITR does not skip history |
| DR04 | Backup repo in lost failure domain | Offsite copy actually survives |
| DR05 | KMS decrypt denied in DR | Report blocker, no false PASS |
| DR06 | Source schema newer than restore binary | Compatibility is checked |
| DR07 | Snapshot completes after logical checkpoint | RPO measured from checkpoint |
| DR08 | One shard has older backup than others | Do not use best shard to represent cluster |
| DR09 | Restore has indexes but different mappings | Query correctness checked |
| DR10 | Source restored has logical corruption | Pick clean point, do not replay bug |
| DR11 | Restore finishes but DB TCP not ready | Do not stop RTO clock |
| DR12 | DB ready but writes lack quorum | Write gate not yet met |
| DR13 | API read succeeds, write fails | Accurate partial recovery |
| DR14 | Cold cache triggers backend burst | Admission/rate limit, measure p99 |
| DR15 | Stream replay lags after restore | Backlog and watermark measured |
| DR16 | Consumer offset newer than restored source | Do not skip logical events |
| DR17 | Event retry/redelivery | No duplicate side effects |
| DR18 | Payment captured after snapshot | Ledger reconciliation catches it |
| DR19 | Idempotency ledger lost after restore | No double charges |
| DR20 | Legitimate delete occurred after snapshot | Data is not resurrected |
| DR21 | Revoked permission resurrected from snapshot | Security gate rejects |
| DR22 | MongoDB single collection restore | IDs/indexes/business data accurate |
| DR23 | MongoDB sharded PITR | Cluster-consistent scope |
| DR24 | MongoDB restored transaction history | No partial commits/wrong unknown outcomes |
| DR25 | Cassandra SSTable snapshot + schema | Correct ranges and schema |
| DR26 | Cassandra stale replica/tombstone | No zombie rows |
| DR27 | Cassandra compaction/streaming under load | p99 and capacity still met |
| DR28 | DynamoDB restore new table | IAM, indexes, TTL/streams/cutover checked |
| DR29 | DynamoDB PITR cutoff | Timestamp within earliest/latest support |
| DR30 | DynamoDB hot partition after restore | Throttles and SDK retries bounded |
| DR31 | Redis RDB restore | Keys/expiry/persistence match contract |
| DR32 | Redis AOF failover | ACKed write loss measured per policy |
| DR33 | Redis lost cache | Warm-up does not overload source DB |
| DR34 | Elasticsearch snapshot restore | Alias/query/analyzer/read index accurate |
| DR35 | Elasticsearch shard recovery | Readiness is more than `green` |
| DR36 | Couchbase KV/index services | Rebalance/warmup and data correctness |
| DR37 | 1 GiB smoke passes but 3 TiB test fails | Scale test exposes RTO gap |
| DR38 | Slow object storage/network | Transfer bottleneck recorded |
| DR39 | DR cluster healthy but Java clients use stale DNS | RTO includes reconnect/cutover |
| DR40 | Restore passes but incomplete trace collected | UNKNOWN, do not mark PASS |

Each test has an environment/permissions/retention/cleanup plan and owner. Do not induce destructive failures on production outside an approved program.

---

## 41. A Strong Set of Acceptance Criteria

For each restore drill, require:

### 41.1. Data Gates

- Backup chain valid.
- Recoverable point within RPO budget.
- All required source entities/shards present to serve.
- No unreviewed data corruption.
- No duplicated critical business effects.
- Deletes/revocations reconciled.
- All security/tenant checks pass.

### 41.2. Service Gates

- Database cluster has proper roles/quorum.
- Java apps connect over proper TLS and IAM.
- Critical read/write operations succeed.
- p99/error rate/goodput meet thresholds across the stability window.
- Search/CDC/indexes/cache meet scoped service levels.
- No retry amplification or uncontrolled throttling.

### 41.3. Time Gates

- Actual RPO calculated from verified checkpoint.
- Actual RTO calculated from fault to service stable.
- All manual approval/wait/cutover times included.
- Any gaps/UNKNOWN transparently reported.

### 41.4. Process Gates

- Operator can execute via the runbook.
- Artifacts sufficient to review and reproduce.
- No side effects outside the approved environment.
- Corrective actions have owners when criteria are missed.

---

## 42. Difference Between Actual RTO and a "DR Estimate"

A spreadsheet may project 45 minutes without a restore ever having been run.

### 42.1. Common Estimation Errors

- Using theoretical bandwidth instead of effective throughput.
- Ignoring download time from archive tiers.
- Ignoring time to locate the right backup/keys.
- Ignoring IAM/network prerequisites.
- Omitting index builds, compaction, or reindexing.
- Omitting replay backlog while writers remain active.
- Not testing client cutover.
- Checking only a single row/point read.
- Omitting approvals, validation, and warm-up.

### 42.2. Measure, Do Not Guess

Report `estimated` and `observed` separately. When a test misses RTO, identify the critical-path stage rather than redefining "recovered".

### 42.3. Repeat After Changes

Changes in data size, schema/indexes, drivers, database version, cloud quotas, keys, or network topology can invalidate previous drill results.

---

## 43. Drill Schedule and Frequency

No single cadence fits every system. Design by risk:

- **On every release with major backup/restore/schema changes:** smoke restore.
- **Short intervals:** representative restore and correctness checks.
- **Longer intervals:** full-size restore/DR region rehearsal.
- **After an incident or architecture change:** re-test the scenario that occurred.
- **After key rotation, account/IAM migration, or storage tier change:** verify recovery access.

### 43.1. Evidence Freshness

Record the last successful drill by scenario/version/size. A drill from 3 MongoDB versions ago may no longer suffice for the current cluster.

### 43.2. Someone Else Must Be Able to Run It

A drill that only succeeds when the script's author is present is operationally insufficient. Tabletop exercises, handoffs, and runbooks must be tested with other on-call engineers.

### 43.3. Game Days with Guardrails

Define blast radius, fault boundaries, kill switch, recovery owner, communication plan, and maximum cost.

---

## 44. Common Pitfalls When Running Backup/Restore Tests

| Misconception | Correct verification |
|---|---|
| "Cron backup success means we have DR." | Restore + app canaries |
| "Valid checksum means business data is valid." | Business invariants |
| "Latest backup is definitely clean." | Logical corruption cutoff |
| "RPO is measured from restore completion." | From failure to recoverable point |
| "RTO is how long the restore command runs." | End-to-end service stable |
| "Node UP means the app has recovered." | Read/write/quorum/SLO |
| "Replicas are enough, no backups needed." | Operator error/ransomware |
| "PITR always covers every timestamp." | Verified window/log chain |
| "The newest shard represents the cluster." | Consistent cut across full scope |
| "Restoring in the same account protects against compromise." | Failure-domain isolation |
| "KMS key is unrelated to the backup file." | Decryptability test |
| "If 1 GB restores fast, multi-TB is fast too." | Representative scale |
| "Smaller compressed backups definitely restore faster." | CPU/IOPS/index/replay |
| "DynamoDB table ACTIVE means cutover is done." | IAM/SDK/Streams/GSI/canary |
| "MongoDB secondary is a historical backup." | Deletions can replicate |
| "Cassandra one-node snapshot equals whole cluster." | Token ranges/replica coverage |
| "Redis PONG means no idempotency was lost." | Ledger/data reconciliation |
| "Search green means search is accurate." | Mapping/alias/query/watermark |
| "Kafka offsets can stay unchanged after DB rewind." | Checkpoint reconciliation |
| "Restarting cache is harmless." | Cold-start source overload |
| "Old deleted PII can wait for cleanup." | Deletion/revocation safety gate |
| "Timeout means the write definitely failed." | Unknown outcome handling |
| "One canary success means SLO is met." | Stability window and load |
| "Approval wait time does not need recording." | End-to-end RTO |
| "Write concern can be lowered to pass." | Preserve durability contract |
| "One green drill lasts forever." | Repeat per data/version/topology |
| "Untested cases can be marked PASS." | NOT_RUN/UNKNOWN |
| "No bugs because counts match." | IDs/versions/business history |
| "Switch traffic immediately once DR finishes." | Reconciliation/security gates |
| "Failback is just changing DNS." | Authority/reverse sync |

---

## 45. Checklist Before Declaring Recovery Capability Satisfactory

- [ ] Recovery scenario and failure domain defined.
- [ ] Business owner approved RPO/RTO and recovery gates.
- [ ] Authoritative data, derived data, and dependencies identified.
- [ ] Backup manifest/snapshot lineage/checkpoints present.
- [ ] Complete baseline and incremental/log chain present.
- [ ] Checksums and artifact availability verified.
- [ ] Backup copy located outside the tested failure domain.
- [ ] Restore credentials, IAM, and KMS keys work in DR.
- [ ] Schema/index/engine/driver compatibility checked.
- [ ] Isolated recovery destination with sufficient capacity available.
- [ ] Data is not copied anywhere violating PII/residency policy.
- [ ] Clear `failureStartedAt` milestone recorded.
- [ ] Scoped `latestVerifiedRecoverablePoint` recorded.
- [ ] `backup job completedAt` is not substituted for recovery point.
- [ ] Timeline covers detect/triage/provision/restore/replay/validate/cutover.
- [ ] Effective transfer/replay/index throughput measured.
- [ ] Representative dataset covers size, hot keys, and shard distributions.
- [ ] Read/write canaries and business invariant checks executed.
- [ ] ID-based reconciliation used, not just counts.
- [ ] Unknown writes and idempotency ledger handled.
- [ ] Reconciled with external payments/fulfillment.
- [ ] Deletion/revocation reconciliation performed.
- [ ] CDC consumer offsets/watermarks aligned with restored source.
- [ ] Logical corruption not replayed into restored data.
- [ ] Index/search projections and stale-read contracts tested.
- [ ] TLS/IAM/DNS/driver connections properly configured.
- [ ] Quorum/replication/roles verified per engine.
- [ ] Load/stability window executed to measure p99/error/goodput.
- [ ] `PARTIAL_RECOVERY` and `FULL_RECOVERY` clearly defined.
- [ ] Actual RPO/RTO from measured milestones, not just estimates.
- [ ] Distinct PASS/FAIL/UNKNOWN/NOT_RUN statuses reported.
- [ ] Logs/traces/manifests/synthetic seeds archived and redacted.
- [ ] Owners assigned for all corrective actions and re-tests.
- [ ] Failback plan exists without creating dual-primary.
- [ ] Security/durability not disabled to make drills pass.
- [ ] Production not disrupted during testing.
- [ ] Re-test schedule established for schema, version, size, and key changes.
- [ ] Runbook clear enough for another on-call engineer to execute.

---

## 46. Exercise 1 — Calculating RPO and RTO from a Timeline

Given:

~~~text
Latest verified recoverable point: 08:56:30
Failure starts:                  09:00:00
Alert:                           09:05:00
Restore starts:                  09:28:00
Restore finishes:                10:36:00
Data checks finish:              10:59:00
Traffic cutover:                 11:09:00
Service stable:                  11:22:00

RPO objective: 5 minutes
RTO objective: 2 hours
~~~

1. Compute the recovery point gap.
2. Compute the restore-only duration.
3. Compute the end-to-end RTO.
4. Which objective passes and which fails?
5. Why should `cutover` not be taken as the RTO endpoint if the SLO only stabilizes at 11:22?
6. If the latest recoverable copy in the **target region** is only 08:40, how does the region-loss RPO result change?
7. Propose three improvements to shorten the critical path.

---

## 47. Exercise 2 — Forecasting Restore Speed

Backup transfer size is 4 TiB, effective throughput is 600 MiB/s. Post-transfer:

~~~text
Decompression + storage ingest: 35 minutes
Index rebuild:                  50 minutes
Validation:                     20 minutes
Cutover + warm-up:              15 minutes
~~~

1. Calculate transfer time.
2. Estimate the sequential total.
3. With a 120-minute RTO, is this feasible?
4. If index rebuild runs partially in parallel with ingest, how should the critical path be measured?
5. When increasing parallel streams while disk IOPS are already saturated, what happens?
6. Design a load test to measure performance after cutover.

---

## 48. Exercise 3 — MongoDB Restore After Accidental Deletion

Scenario:

~~~text
10:00 Clean snapshot
10:05 Customer A places a valid order
10:07 Customer B completes payment
10:10 Admin runs an erroneous deleteMany
10:13 Detected
~~~

Tasks:

1. Choose a clean recovery point.
2. If restoring the whole DB to 10:00, what is missing?
3. How do you reconcile using the authoritative payment ledger?
4. Design selective repair or filtered replay.
5. Choose schema/index/role tests.
6. Create three negative tests for privacy deletion.
7. Measure RTO until `CreateOrder` serves safely.
8. Identify which steps require manual approval.

---

## 49. Exercise 4 — Cassandra Restore and Tombstones

A node has been offline for a long time; its old snapshot lacks delete events. Remaining cluster peers have already garbage-collected tombstones.

1. Why can blind rejoining cause zombie data?
2. Which repair/tombstone horizon must be checked?
3. What is the difference between `nodetool snapshot`, rebuild, and repair?
4. How do you confirm data across all token ranges is complete?
5. Design a staging restore test containing deleted rows.
6. Measure streaming/compaction duration.
7. When is `UN` insufficient to open writes?
8. Write an RPO/RTO report with caveats.

---

## 50. Exercise 5 — DynamoDB PITR to a New Table

A table has PITR enabled and needs to be restored to a point before an application bug.

1. Check earliest/latest restorable timestamps.
2. Create the target table in a test account.
3. Record the restoration timeline.
4. Check GSI, TTL, Streams, policies, and autoscaling/capacity against actual restore settings.
5. Design an idempotent cutover.
6. Test SDK/IAM connectivity.
7. Check consistency of list queries via GSI.
8. Reconcile writes after the selected restore point.
9. Set a service-stable gate including p99/throttling.
10. Document what remains unproven if using only DynamoDB Local.

---

## 51. Exercise 6 — Redis Cold-Start and Side Effects

Redis contains:

~~~text
product-cache:*       Derived cache
session:*             Authentication sessions
idempotency:*         Payment request IDs
ratelimit:*           Abuse-control counters
~~~

1. Which namespace can be rebuilt from the source?
2. Which namespaces, if lost, violate correctness/security?
3. If idempotency keys are lost, how do you test for double charges?
4. Create an RDB/AOF restore drill for a test environment.
5. Create controlled cache warm-up and measure load on the source MongoDB.
6. Test that expired tokens remain denied even if the key still exists.
7. Verify primary/replica failover if using Redis Cluster/Sentinel.
8. Document the application's partial recovery state.

---

## 52. Exercise 7 — Designing a DR Drill Report

You have these results:

~~~text
Backup job: SUCCESS
Checksum: PASS
Restore: SUCCESS after 55 minutes
Source checkpoint: 17 minutes before fault
Order API read: PASS
Order API write: FAIL
Search: 40% documents still rebuilding
Idempotency ledger: UNKNOWN
RPO objective: 5 minutes
RTO objective: 90 minutes
~~~

1. Was RPO met?
2. Can RTO be declared met if only restore duration was measured?
3. Which data is still unsafe?
4. When is the status `PARTIAL_RECOVERY`?
5. Why is `Idempotency ledger: UNKNOWN` not a PASS?
6. Create corrective actions and assign owners.
7. Draft a report with limitations and evidence links.
8. State the exact conditions to declare the full service recovered.

---

## 53. Exercise 8 — Planning a Service Recovery Game Day

The system has:

~~~text
5 Java API instances
MongoDB primary replica set
Redis Cluster
Kafka outbox consumers
Elasticsearch search indexes
Payment provider sandbox
Cross-region backup repository
~~~

Design the game day:

1. Choose a failure scenario: logical deletion or region outage.
2. Lock in start/stop clocks and RPO/RTO objectives.
3. Generate a synthetic dataset with deletes/idempotency/transactions.
4. Verify the backup chain and encryption-key access.
5. Measure restore/replay/index/cutover times.
6. Define authorization, inventory, and payment oracles.
7. Verify CDC offsets and search projections.
8. Create bounded representative API load.
9. Provide a safe fault-injection schedule.
10. Record PASS/FAIL/UNKNOWN and repro artifacts.
11. Design failback and cleanup.
12. Plan re-testing when data doubles.

---

## 54. Summary

**Backup/restore verification is a measured operational experiment with oracles, not a single glance at `SUCCESS` in a scheduler.** A system can restore bytes of data without restoring serving capability, can serve quickly while missing committed transactions, or can have complete data while accidentally resurrecting revoked access rights.

Key principles:

1. **Start from the failure scenario, data authority, and business contract.** RPO/RTO are meaningless without a clear incident type and operation scope.
2. **Backup file existence differs from restorability.** Check chains, consistency, checksums, encryption keys, and failure-domain independence.
3. **Being restored differs from service recovery.** Include index builds, log replay, reconciliation, application cutover, and warm-up.
4. **RPO must be measured from the verified recoverable point** in the target failure domain, not from when the backup job finished.
5. **RTO must be measured end-to-end from incident start to service stable**, not by stopping the clock when the database process starts.
6. **Recovered data must be business-correct:** uniqueness, inventory, payments, tenant isolation, deletes/revocations, and CDC checkpoints.
7. **Realistic load affects RTO:** transfer bandwidth, destination IOPS, backlog, cold caches, and retries can dominate total duration.
8. **Procedures depend on engine/topology:** MongoDB, Cassandra, DynamoDB, Redis, and search indexes each have distinct tools, metadata, and limits.
9. **Without evidence, record UNKNOWN/NOT_COVERED**, never turning a green backup job into a green recovery report.
10. **Drill periodically in representative environments and sizes**, preserving timelines/artifacts and improving runbooks based on measured results.

**Key takeaway: "A backup is only valuable when you can restore the right data; recovery is only valuable when customers can use the service accurately and safely again. RPO, RTO, and real test evidence must prove both together."**
