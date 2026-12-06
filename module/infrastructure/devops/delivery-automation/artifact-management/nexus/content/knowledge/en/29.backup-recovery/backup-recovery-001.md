# Defining Acceptable Data Loss and Recovery Time Objectives

## 1. Why Define RPO and RTO Before Choosing a Backup Method?

Nexus Repository stores metadata and configuration in a database, while the binary contents of components/assets reside in a blob store. These components are interconnected: the database references artifacts in storage; the blob store contains metadata accompanying the binaries; and repository configuration and node identity help Nexus interpret the data after startup.

Therefore, a backup containing only the database or only the blob store is insufficient to restore a complete Nexus instance. Even when both backups exist, if they were created at incompatible points in time, the database may reference a blob that was not yet backed up, or a blob may be restored while the database no longer has the corresponding metadata.

Before choosing a backup schedule, storage replication, or disaster recovery (DR) strategy, operators must answer two questions:

- **Recovery Point Objective (RPO):** What is the maximum amount of data or changes occurring prior to an incident that the organization can accept losing?
- **Recovery Time Objective (RTO):** How long can the organization accept the service taking to recover to a business-usable level?

These two objectives are business requirements, not metrics automatically guaranteed by Nexus. Backup/replication technology, database/blob store size, network bandwidth, restore procedures, operational capability, and verification time all determine the actual outcome.

This lesson belongs to the **Backup and Recovery** chapter, in the module on operating Sonatype Nexus Repository to manage, distribute, and control artifacts in build and release pipelines. It focuses on how to define measurable RPO/RTO targets, translate requirements into backup architecture, calculate a recovery time budget, and verify readiness through restore drills.

### Learning Objectives

After this lesson, learners will be able to:

1. Distinguish between RPO, RTO, MTD/MAO, and backup retention.
2. Identify critical data and business workflows that need protection in Nexus.
3. Calculate RPO from backup/replication frequency and potential data loss.
4. Calculate RTO as the sum of detection, decision, recovery, verification, and traffic restoration times.
5. Distinguish consistency requirements across database, blob store, and file-system data.
6. Select backup/DR tiers appropriate for H2, PostgreSQL, File store, S3, and Azure.
7. Write service tiers, a recovery matrix, and acceptance criteria.
8. Prove RPO/RTO through restore tests rather than relying solely on backup job status.

> **Scope:** Nexus Repository 3 self-hosted. Procedures depend on database, blob store, deployment pattern, and version. The 15-minute/5-minute/1-hour targets published by Sonatype apply to a specific AWS Cross-Region DR architecture; they are not default guarantees for every Nexus deployment.

## 2. Precise Definitions of Objectives

### 2.1. Recovery Point Objective (RPO)

RPO is the maximum period of data loss acceptable when recovering from an incident. It can be expressed as:

~~~text
RPO = maximum time interval between the incident occurrence
      and the last valid recovery point the system can use
~~~

For example:
- RPO = 24 hours: the business accepts losing up to one day of changes.
- RPO = 4 hours: the recovery point must be recent enough to limit lost changes to within four hours.
- RPO = 15 minutes: data must be protected/replicated frequently enough to cap the data loss window at this level.

RPO does not mean that running a backup every four hours automatically achieves a four-hour RPO. Backups can fail, take many hours to run, be inconsistent between the database and blob store, or fail to restore. You must calculate based on a **complete, verified recovery point**, not the planned schedule.

### 2.2. Recovery Time Objective (RTO)

RTO is the maximum time from service disruption until the defined service level is restored.

~~~text
RTO = detection time
    + confirmation and recovery decision time
    + environment preparation time
    + database restore time
    + blob store and file-system data restore/attach time
    + Nexus startup and inspection time
    + artifact/client verification time
    + traffic reopening time
~~~

If an organization measures only until the Nexus process transitions to Running, RTO will be underestimated. Consumers may still fail to resolve components, the registry may not serve the right digests yet, or search/browse metadata may still be inconsistent.

**Service restored** must be clearly defined. For example: users can log in, consumers can resolve packages, critical artifacts can be downloaded, a test publisher can publish to an appropriate repository, the request error rate returns to an acceptable threshold, and monitoring is operational.

### 2.3. Related Concepts

| Concept | Question Answered | Example |
|---|---|---|
| RPO | How much data loss is acceptable? | Up to 30 minutes of changes |
| RTO | How long of a service outage is acceptable? | Service returns within 2 hours |
| MTD/MAO | Maximum tolerable downtime before business impact becomes unacceptable | 8 hours |
| Backup retention | How long are recovery points kept? | 35 days daily, 12 months monthly |
| Backup frequency | How often are recovery points created? | Every 4 hours |
| Replication lag | How far behind primary is secondary data? | p95 8 minutes |
| Restore time | How long does it take to restore one component? | PostgreSQL 25 minutes |
| Service recovery | How long until consumers can use the service? | 95 minutes |

Retention and RPO are not the same. Keeping backups for 90 days allows rolling back to older points in time, but if backups are only created once a day, the scheduled RPO can still be close to 24 hours.

### 2.4. RPO and RTO Are Two Independent Axes

A system can have:
- Low RPO but high RTO: near-continuous replication, yet failover/restore takes several hours.
- High RPO but low RTO: a recent snapshot is available and recovers quickly, yet data created after the snapshot may be lost.
- Both low: requires carefully designed and rehearsed replication/failover architecture.
- Both high: suitable for less critical or easily reproducible data, but must be approved by the owner.

~~~mermaid
quadrantChart
    title Evaluating Options by RPO and RTO
    x-axis Low RPO --> High RPO
    y-axis Low RTO --> High RTO
    quadrant-1 Low data loss, long downtime
    quadrant-2 Strong recovery objectives
    quadrant-3 High data loss, long downtime
    quadrant-4 High data loss, fast recovery
~~~

## 3. Defining the Scope of Data to Recover

Before choosing RPO/RTO numbers, build a component inventory. Nexus is not just a database or an artifact directory.

| Component | Contents | Impact if Missing |
|---|---|---|
| Database | Component/asset metadata, repository config, security/configuration state, and references | Nexus does not fully know about artifacts or configuration |
| Blob store | Binary artifacts, related metadata files, package/image contents | Downloads fail or database references non-existent blobs |
| Application/data configuration | Deployment config, required plugins/configuration, keystores/certificates per design | Fails to start properly or behaves differently than before the incident |
| Node ID | Identity of the Nexus instance | Blob storage metrics and certain reports may malfunction after restore/move |
| External secrets | Credentials, tokens, encryption material, and certificates managed outside Nexus | Clients/proxies/integrations cannot connect |
| DNS/ingress/load balancer | URL, TLS, and routing to the instance | Service is running but consumers cannot reach it |
| CI/CD and automation config | Pipelines, publisher identities, deployment URLs | Cannot publish/release as before |
| Monitoring/logging | Metrics/log shipping, alert rules, dashboards | Difficult to verify full service recovery |

Sonatype requires considering the database, blob stores, and file-system data in the backup plan. The Node ID resides in the data directory:

~~~text
$data-dir/keystores/node/
~~~

When restoring or moving servers, place the node ID files back in the correct location before starting Nexus per the corresponding documentation. Protect the application directory and data directory according to the deployment model; verify actual paths rather than assuming every installation uses defaults.

### 3.1. Classifying Data by Reproducibility

Not all repositories have the same business value:

- **Proxy cache:** some content can be re-downloaded from upstream, but upstream does not always retain old versions or remain available. Critical dependencies must be identified.
- **Hosted release:** released internal artifacts may not be exactly reproducible if source/build environments or old dependencies are missing. Usually has high protection requirements.
- **Snapshot/incoming:** can be rebuilt from source and pipelines, though data loss can disrupt QA or investigations.
- **Container images:** digests, manifests, and layers already referenced by production can be very difficult to reproduce once deleted.
- **Metadata/configuration:** cannot be fully inferred from binary files alone; database backup is essential.

Classify by owner, criticality, reproducibility, and actual consumers. Do not assume proxy caches can be skipped from backups in every system.

## 4. Measuring the Business Criticality of Nexus

Identify consumers and downtime costs before proposing RPO/RTO.

### 4.1. Questions for the Owner

1. How many teams/pipelines depend on Nexus?
2. Do production deployments pull artifacts directly from Nexus?
3. How long can release builds stop before impacting release schedules?
4. Can hosted artifacts be rebuilt from source? Do external dependencies still exist?
5. Are any repositories used in regulated/audited environments?
6. Can consumers be switched to a standby instance/region?
7. Who has authority to decide on failover and who executes the restore?
8. What actions do consumers need to confirm that Nexus has recovered?

### 4.2. Impact Matrix

| Level | Characteristics | Example Starting Requirements |
|---|---|---|
| Critical | Production runtime or multiple release pipelines depend directly; no workaround | RPO in minutes, RTO in hours or lower based on business case |
| High | Multiple build/release teams halted; short-term workaround exists | RPO under a few hours, RTO within the same business day |
| Standard | Primarily affects development/test; cache/alternate sources can be used | Same-day RPO, same-day or next-day RTO |
| Low | Easily reproducible data, low disruption impact | Longer RPO/RTO as agreed |

This classification is a starting point for discussion, not a default SLA or universal recommendation for every organization. The business owner must confirm the acceptable risk level.

### 4.3. Choosing Service Tiers by Consumer, Not a Single Blanket Number

If both production images and Maven releases depend on Nexus, different targets may be needed by data type or repository:
- Database metadata may be replicated with its own RPO.
- Blob stores may have a different replication lag than the database.
- Release repositories require higher integrity/retention than re-downloadable caches.
- Monitoring, DNS, and ingress must be recovered alongside the service.

An overall service-level RPO is only achieved when all data parts required for the same recovery point are recovered consistently. Do not claim a 5-minute database RPO as the overall RPO if the blob store lags by 30 minutes.

## 5. Determining RPO from Backup and Replication

### 5.1. Scheduled Backups

With periodic full backups, a simple RPO estimate is the interval between two successful recovery points. If a backup runs every 6 hours and every run succeeds, the latest backup point before an incident may be nearly 6 hours old.

In reality, there are also:
- Backup duration.
- Delayed or failed tasks.
- Skew between database and blob store backups.
- Replication lag.
- Incident detection time.
- Restore and verification capability.

Do not use `backup frequency = RPO` as a commitment. Measure the age of a **complete recovery set**.

Example:
- Database backup completes at 01:00.
- Corresponding blob store snapshot/backup completes at 01:18.
- Incident occurs at 04:50.
- The latest confirmed matching recovery set starts at 01:00.

The data loss window may be nearly 3 hours 50 minutes, and you must account for the consistency window and data created during the 18-minute backup skew. Only when the backup method supports the corresponding recovery point can RPO be published as a reliable value.

### 5.2. Continuous Replication

Replication can lower RPO by continuously or near-continuously transferring changes to a standby region/target. However, you must monitor:
- Database replication lag.
- Blob/object replication lag.
- Replication failures/retries.
- Backlog and catch-up time.
- Newly uploaded objects whose metadata has not yet synced, or vice versa.
- The point in time that can safely be chosen as a recovery point.

With Nexus, the database and blob store can have different RPOs. During failover, both sides must be audited/reconciled; replication does not equal perfect consistency.

### 5.3. Formulas for Tracking Actual RPO

Definitions for monitoring:

~~~text
backup_age = now - timestamp_of_latest_verified_recovery_set

RPO_observed = time_of_incident - timestamp_of_latest_recoverable_consistent_point
~~~

For replication:

~~~text
replication_lag = source_latest_committed_time - target_latest_confirmed_time
~~~

These are operational metrics. Timestamps must be determined from the backup catalog/replication watermark, not from when files finish copying if the database/blobs have not reached a consistent point.

## 6. Calculating RTO Using a Time Budget

RTO must cover the entire process from detection until consumers are operational.

Illustrative budget example:

| Phase | Planned Time |
|---|---:|
| Detect and declare incident | 5 minutes |
| Select restore/failover and approve | 10 minutes |
| Prepare compute/network/secrets | 10 minutes |
| Restore database | 20 minutes |
| Attach/restore blob store and file-system data | 25 minutes |
| Start Nexus and wait for startup | 10 minutes |
| Data consistency check and repair if needed | 15 minutes |
| Smoke test package/container clients | 10 minutes |
| Reopen traffic and confirm consumers | 5 minutes |
| **Total** | **110 minutes** |

If the committed RTO is 2 hours, a 110-minute budget leaves only 10 minutes of margin. If actual restore times vary widely, this design lacks sufficient buffer.

### 6.1. Factors That Make RTO Longer Than Expected

- Large database or low restore throughput.
- Multi-TB blob store, very high object count, or millions of small files.
- Limited cross-region bandwidth.
- Cloud API throttling or replication not caught up.
- Missing compute/network/permissions in the DR region.
- TLS, DNS, load balancer, or secrets not ready.
- Time-consuming Nexus startup/reindex/repair.
- Metadata and blob store out of sync, requiring Data Repair.
- Approvers unavailable.
- Smoke tests starting only after full traffic is opened instead of being prepared in parallel.

### 6.2. Breaking RTO into Milestones

To manage incidents, define milestones:
- T0: alert/incident detected.
- T1: decision to restore or failover.
- T2: database and storage ready.
- T3: Nexus started without critical startup errors.
- T4: metadata/blob consistency checks passed.
- T5: representative clients resolve/download successfully.
- T6: production traffic opened and owner confirmed.

A dashboard tracks the time for each milestone; after every drill, compare against the budget. This pinpoints which step causes RTO to exceed the target.

## 7. Backup Consistency: Database and Blob Store Must Go Together

The database and blob store are two interrelated data sources. Sonatype requires scheduling database and repository data backups close together in time to minimize state differences.

In PostgreSQL-backed deployments, Nexus does not provide a global read-only mode. Even certain download requests can update metadata in the database. If the strongest consistency between PostgreSQL and the blob store is required, Sonatype documentation recommends stopping Nexus during the backup window.

Three common strategies exist:

### 7.1. Quiesce/Stop Nexus Then Back Up

- Put clients/pipelines into maintenance or read-only at the appropriate ingress layer.
- Stop Nexus per the runbook.
- Back up PostgreSQL and blob stores/file-system data within the same window.
- Back up configuration and node ID.
- Verify backup artifacts/metadata.
- Restart and verify requests.

The advantage is creating a stronger consistency boundary. The disadvantage is downtime, and the backup window can be long for large blob stores.

### 7.2. Near-Simultaneous Snapshots/Backups with Infrastructure Consistency Mechanisms

Database and storage snapshots can be used following provider-supported procedures. You must clearly understand:
- Whether the snapshot is crash-consistent or application-consistent.
- Whether the database requires WAL/PITR.
- How new/in-flight blob uploads are handled.
- Replication lag between database and object storage.
- The ability to restore both to corresponding recovery points.

Do not call two snapshots "simultaneous" just because they were created in the same hour. Record timestamps/watermarks and verify consistency.

### 7.3. Multi-Region Replication with Reconciliation

A DR scenario may use PostgreSQL replication and blob storage replication. During failover, the secondary may receive the database and blob store at different recovery points. You must:
- Record replication watermarks.
- Determine the outage window.
- Preserve evidence to trace potentially lost assets.
- Run Sonatype-supported data repair/reconciliation workflows.
- After reconciliation, run necessary metadata/index rebuild tasks per version documentation.

Do not reopen access to all consumers before understanding the consistency impact.

## 8. RPO/RTO by Database Backend

### 8.1. PostgreSQL

PostgreSQL is Sonatype's recommended choice for production deployments. Database backups are performed outside Nexus using PostgreSQL-native tools or the infrastructure provider's backup service.

The plan must:
- Define RPO/RTO before choosing a backup method.
- Choose physical backup, snapshot, WAL archiving/PITR, or managed database backup as appropriate.
- Synchronize the database recovery point with blob store/file-system data.
- Test the restore procedure on the target PostgreSQL version.
- Identify the failover endpoint/credentials/network.
- Measure database restore and recovery time at near-production size.

There is no general PostgreSQL backup task inside Nexus equivalent to the H2 Backup task. Do not look for a Nexus UI button to replace DBA/provider backup responsibilities.

### 8.2. H2

Nexus provides the `Admin - Backup H2 Database` task. While the task runs, database write access is temporarily suspended; therefore, the task should run during off-hours. The task creates a database backup file, but does not automatically back up blob stores.

Sonatype also recommends regular offline backups of H2 database files while Nexus is stopped:
1. Stop Nexus.
2. Back up the entire database directory per procedure.
3. Back up custom configurations and corresponding blob stores.
4. Back up other required data.
5. Save everything as a single backup set.
6. Start Nexus again.

When restoring an offline H2 backup, restore all database files from the same point-in-time; do not mix files from multiple backups. Restore the corresponding blob stores and node ID before starting up.

### 8.3. Legacy Databases

If an instance uses a legacy database no longer in the support path of the current version, consult the corresponding upgrade/migration and backup matrix. Do not apply H2/PostgreSQL procedures directly to another database engine. Verify the actual database backend before calculating RPO/RTO.

## 9. RPO/RTO by Blob Store Type

| Blob Store | Content Protection | Metrics to Measure |
|---|---|---|
| File-based | Filesystem or volume snapshot/backup per consistency procedure | Snapshot age, copy throughput, volume restore time |
| AWS S3 | Bucket backup/replication and versioning per design | Replication lag, object count, bytes, restore/copy time |
| Azure Blob | Provider backup/versioning/replication per architecture | Replication lag, retention, soft-delete/restore time |
| Blob store group | Back up all members with exact mapping preserved | Member state, repository mapping, restore order |

Do not simply write "S3 replication enabled." Measure lag under heavy load, catch-up time, IAM permissions, destination access, and object readability after failover.

Sonatype notes that for S3 replication, both the source and destination buckets must have versioning enabled. AWS-specific procedures must be verified against current provider documentation.

## 10. Defining Service Tiers and Appropriate Targets

Example tiering table for discussion with the business owner:

| Tier | Business Impact | Example RPO Target | Example RTO Target | Patterns to Evaluate |
|---|---|---:|---:|---|
| Tier 0 | Nexus directly serves critical release/production | 5–15 minutes | 1–2 hours | DB replication + blob replication + tested failover |
| Tier 1 | Multiple build/release teams depend on it | 1 hour | 4 hours | Frequent DB/blob backups or replication |
| Tier 2 | Development/test can tolerate delays | 4–8 hours | 1 business day | Scheduled backup + same-site restore |
| Tier 3 | Easily reproducible content, low impact | 24 hours | 2 days | Daily backup and documented rebuild/restore |

The numbers only illustrate tiering. A system cannot select Tier 0 merely by setting a 5-minute cron; it must have sufficient replication, capacity, operators, runbooks, permissions, and tests to prove it.

### 10.1. Example of Sonatype's AWS Cross-Region DR Architecture

Sonatype published new Cross-Region Disaster Recovery guidance starting in Nexus Repository 3.83.0 for AWS environments. In the documented pattern, the stated targets are:
- Blob store RPO of approximately 15 minutes.
- PostgreSQL database RPO of approximately 5 minutes when using RDS replication.
- Full-service availability RTO of approximately 1 hour.
- Maintaining an audit list of assets lost during failover.

These are targets for that specific AWS pattern under the documented and tested replication conditions and procedures; they do not apply as guarantees to File stores, Azure, on-premises, or deployments lacking the corresponding infrastructure. Also review the post-failover synchronization tasks and recovery tasks sections.

### 10.2. Do Not Choose an RTO Lower Than Physical Restore Time

If a 10 TB blob store must be copied over a 1 Gbps link, the theoretical transfer time alone is tens of hours before overhead. Choosing a 1-hour RTO in this scenario requires storage already staged in the DR region or a replication/pre-provisioned architecture; it cannot be solved by raising ticket priority.

## 11. Examples of RPO/RTO Calculations

### 11.1. Scenario A — Backups Every 4 Hours

Assume:
- PostgreSQL backup scheduled every 4 hours.
- Blob store backup taken around the same time.
- Backups are verified and restore tests succeed.
- No additional WAL/PITR or replication.

If an incident occurs just before the next backup, the latest recovery point can be nearly 4 hours old. Actual RPO must also factor in backup lag, the consistency window, and failed backups. The initial published target may be roughly a 4-hour RPO, but it must be verified using timestamps of actual recovery sets.

### 11.2. Scenario B — Database Faster Than Blob Store

Assume:
- PostgreSQL replication lag is at most 5 minutes.
- Observed S3 replication lag reaches 25 minutes.
- Failover selects the latest database recovery point.

An overall 5-minute RPO cannot be claimed. The blob store is the bottleneck at around 25 minutes, and recovery may require reconciliation to handle the gap. Set RPO per component and explain potential component/metadata loss according to the recovery design.

### 11.3. Scenario C — Calculating an RTO Budget

Assume:
- Detect/decision: 15 minutes.
- Prepare target: 10 minutes.
- Database recovery: 20 minutes.
- Blob store available/attach: 15 minutes.
- Nexus startup: 10 minutes.
- Reconcile/repair: 20 minutes.
- Smoke test and open traffic: 10 minutes.

Total:

~~~text
RTO = 15 + 10 + 20 + 15 + 10 + 20 + 10
    = 100 minutes
~~~

If the target is 90 minutes, the design fails on paper. You must reduce the time of some steps, parallelize safely independent steps, pre-provision infrastructure, or adjust the RTO via business approval.

### 11.4. Example Post-Incident Report

| Metric | Target | Actual | Result |
|---|---:|---:|---|
| Database RPO | 15 minutes | 8 minutes | Met |
| Blob store RPO | 15 minutes | 22 minutes | Missed |
| Service RTO | 120 minutes | 108 minutes | Met |
| Artifact integrity test | 100% critical sample pass | 100% | Met |
| Consumer smoke test | 5 clients pass | 5/5 | Met |

Meeting RTO does not mean all recovery objectives were met. The report must identify which component RPO exceeded target and the business impact of the lost data.

## 12. Designing Backup and DR Options

| Pattern | Expected RPO | Expected RTO | Cost/Complexity | When Suitable |
|---|---|---|---|---|
| Scheduled backup, same-site restore | Based on backup/consistency frequency | Depends on size and restore workflow | Low to medium | Data can tolerate downtime and losing a window of changes |
| Frequent snapshot + tested restore | Based on snapshot/consistency window | Can be shorter if restore is fast | Medium | Needs better recovery points without continuous failover |
| Cross-zone HA + database/blob redundancy | Depends on replication semantics | Lower when only one zone fails | High | Availability within the same region |
| Cross-region replication/failover | Based on each system's lag | Can be reduced if secondary is ready | Very high | Regional disaster/mission-critical |
| Rebuild from source + restore release artifacts | Depends on reproducibility and release retention | Can be long | Lower storage cost but high build effort | Only suitable for reproducible data accepted by the business |

Do not confuse HA with backup. HA reduces downtime for certain failure types; backup protects the ability to return to a recovery point when data is deleted or corrupted. Replication can copy deletions or corruption as well, so independent backups are required.

## 13. Recovery Workflow and Consistency Validation

### 13.1. General Recovery Sequence

~~~mermaid
flowchart TD
    A["Declare incident and freeze risky changes"] --> B["Choose recovery point within RPO"]
    B --> C["Prepare isolated target infrastructure"]
    C --> D["Restore database"]
    C --> E["Restore or attach corresponding blob stores"]
    C --> F["Restore required config and node ID"]
    D --> G["Start Nexus in controlled mode"]
    E --> G
    F --> G
    G --> H["Check startup and logs"]
    H --> I["Check DB/blob consistency"]
    I --> J{"Consistent?"}
    J -->|"No"| K["Recovery Mode / Data Repair workflow"]
    K --> L["Review and execute approved repair plan"]
    J -->|"Yes"| M["Critical artifact/client smoke tests"]
    L --> M
    M --> N["Enable ingress and consumer traffic"]
    N --> O["Record RPO/RTO and close recovery"]
~~~

### 13.2. Selecting a Recovery Point

Select the corresponding database and blob store backup/replica. Record:
- Database recovery timestamp/LSN/backup ID per technology.
- Blob store snapshot/replication watermark.
- File-system data timestamp.
- Node ID/configuration version.
- Replication lag or backup completion time.
- Components created/deleted during the skew window.

Do not independently pick the newest version of each component if they do not form a consistent recovery set.

### 13.3. Recovery Mode and Data Repair

When the database and blob storage are out of sync after a restore or failover, Sonatype provides Recovery Mode and Data Repair Tasks for a documented recovery workflow.

Starting in Nexus Repository 3.84.0, UI task names changed:
- Verify and Repair Data Consistency → Repair - Data Repair Plan.
- Execute Plan Data Repair → Repair - Execute Data Repair Plan.

These tasks compare database rows, blob metadata, and binary content, helping to plan and resolve discrepancies. Review the scope, blob timeframe, and repositories before executing.

**Data Repair is not a substitute for consistent backups.** It is a step for resolving inconsistencies during recovery per Sonatype guidance; it can detect/add metadata for data remaining in storage without a database row. Do not run it as a routine task and do not execute an unreviewed plan.

### 13.4. Smoke Tests Before Reopening Traffic

Select tests matching the formats in use:
- Maven: resolve a critical release coordinate and download its POM/JAR.
- npm: package metadata/tarball accessible via the registry endpoint.
- NuGet/PyPI/Helm: test package restore/pull.
- Docker: pull critical images by tag and digest.
- Raw: download a bundle and compare checksums.
- REST: repository/component API returns expected results.
- Publish: execute only in a test repository or per approved runbook; do not create fake releases in production.

Verify:
- Authentication and repository permissions.
- TLS certificate/hostname.
- Component/asset paths.
- Checksums/digests.
- Error rate/latency.
- Backup/monitoring/alert pipelines after restore.

## 14. Defining Recovery Success

An incident must not be closed simply because the Nexus process has started. Define acceptance criteria:

| Layer | Criteria |
|---|---|
| Compute/network | Instance running, DNS/ingress/TLS routing correct |
| Database | Reachable, integrity/consistency verified per backup method |
| Blob store | Required stores mounted/accessible, no missing critical blobs |
| Repository | Hosted/proxy/group statuses correct |
| Artifact | Critical components/assets downloadable and checksums match |
| Client | Maven/npm/NuGet/PyPI/Helm/Docker/Raw tests pass within scope |
| Security | Identities, roles, certificates, secrets, and anonymous policies correct |
| Observability | Metrics/logs/alerts shipping to the monitoring system |
| Backup | Backup jobs resume and new recovery points are recorded |
| Business | Owners confirm critical pipelines/consumers are working |

Recovery levels can be tiered:
- **Technical up:** process and endpoint health.
- **Repository usable:** metadata and downloads working.
- **Business restored:** critical consumers and publish/release workflows operational.

RTO should be measured up to the milestone defined by the SLA; usually **business restored** is required, not just **technical up**.

## 15. Restore Drills: Proving RPO and RTO

### 15.1. Frequency

Choose drill frequency based on criticality, architectural changes, and audit requirements. A plan may include:
- Quarterly tabletop exercises.
- Monthly component restore tests.
- Quarterly full Nexus restores into an isolated environment or after major changes.
- Periodic cross-region failover drills for DR deployments.

These are governance examples. Actual frequency is determined by business continuity policy and risk.

### 15.2. Test Scenarios

1. **Database corruption:** restore DB to a valid recovery point; verify metadata.
2. **Blob store unavailable:** restore or attach blob backup; verify assets.
3. **Site/region failure:** fail over to DR region; record replication lag and consistency.
4. **Accidental delete:** recover deleted components from an appropriate recovery point; check data repair if needed.
5. **Credential/config loss:** restore config, certificates/secrets, and node ID through secure management procedures.

### 15.3. Measuring Time and Data Points

| Milestone | Timestamp | Duration | Evidence |
|---|---|---:|---|
| Incident declared | | | Alert/ticket |
| Recovery approved | | | Approval |
| Target ready | | | Infrastructure event |
| Database restored | | | DB log/backup ID |
| Blob store ready | | | Storage metrics |
| Nexus started | | | nexus.log/health |
| Consistency passed | | | Repair/validation report |
| Client smoke tests passed | | | Test report |
| Business service restored | | | Owner sign-off |

Calculate RTO as the elapsed time from incident start to service restored. Calculate RPO from incident time to actual recovery point, separately for database and blob store if they differ.

### 15.4. Pass Criteria

- Recovery point does not exceed approved RPO.
- Service restored before RTO.
- Critical components/assets have valid checksums/digests.
- No missing blobs outside the accepted list.
- Critical consumers resolve/download successfully.
- Secrets/config/node identity functional.
- Post-restore observability and backups operational.
- Runbooks and contacts/escalation updated.

If failed, clearly record which step exceeded the budget, the root cause, and the action owner. Do not adjust reported figures to "pass" targets.

## 16. Runbook for Defining and Approving RPO/RTO

### Step 1 — Gather Requirements

Interview service owners, release managers, platform operations, security, and consumer teams. Determine:
- Business impact by outage duration.
- Critical artifacts/repositories.
- Runtime/build/release consumers.
- Maximum duration workarounds can be used.
- Reproducible vs. non-reproducible data.
- Audit/retention/legal hold requirements.

### Step 2 — Define Service Tiers

Classify as Critical/High/Standard/Low. Clearly state which scope belongs to which tier; do not assign a single generic tier to all of Nexus if repositories serve very different roles.

### Step 3 — Propose RPO/RTO

- RPO for the database.
- RPO for each blob store or replication domain.
- Overall RPO of the recovery set.
- RTO to technical up, repository usable, and business restored.
- Retention window and number of recovery points.

### Step 4 — Select Backup/DR Pattern

Choose methods suited to the backend:
- PostgreSQL native/managed backup, WAL/PITR, or replication.
- H2 offline backup or Backup H2 Database task and corresponding blob backups.
- File snapshot/volume backup.
- S3/Azure object backup/replication and provider retention.
- Configuration/node ID backup.
- Same-site restore or cross-region DR.

### Step 5 — Prove Through Testing

Run restore drills with near-production data and scale. Measure:
- Backup completion.
- Recovery point age/lag.
- Database restore.
- Blob store restore/attach.
- Data repair/validation.
- Nexus startup.
- Client smoke tests.
- Business sign-off.

### Step 6 — Approve and Review

Record owner, approver, approval date, RPO/RTO targets, test results, and exceptions. Review again after:
- Blob store/database growth.
- Database/backend changes.
- Cloud region or replication topology changes.
- Critical repository changes.
- Nexus upgrades impacting backup/repair.
- Restore drills failing to meet targets.

## 17. RPO/RTO Record Template

| Field | Value to Record |
|---|---|
| Service / Nexus instance | |
| Owner / approver | |
| Nexus version / edition | |
| Database backend | |
| Blob store IDs/types | |
| Critical repositories/consumers | |
| Business impact / MTD | |
| Database RPO target | |
| Blob store RPO target(s) | |
| Overall consistent recovery RPO | |
| Service RTO target | |
| Definition of service restored | |
| Backup frequency / replication | |
| Backup retention | |
| Consistency method | |
| Node ID/configuration protection | |
| Restore target/site | |
| Last restore drill | |
| Actual RPO / actual RTO | |
| Exceptions / action owner | |
| Next review date | |

Do not record secrets, passwords, or private keys in the record.

## 18. Troubleshooting

| Symptom | Possible Cause | Action |
|---|---|---|
| Backup frequency met but RPO missed | Backup job failed, backup set unsynchronized, or restore unusable | Measure verified recovery set age, not just cron |
| DB RPO lower than blob store | Different replication/backup lag | Publish component-level RPOs; reconcile before opening traffic |
| RTO exceeded despite fast DB restore | Blob copy, startup, repair, or smoke tests took too long | Measure each milestone, optimize bottlenecks, and pre-stage storage |
| Nexus starts but downloads return 404/5xx | Metadata/blob mismatch or wrong repository mapping | Check logs, blob store availability, and data repair guidance |
| DB has component but blob is missing | Database recovery point is newer than blob backup or storage object lost | Halt cleanup, preserve evidence, evaluate recovery/reconciliation |
| Blob exists but component does not appear | Database metadata older than blob state | Run Data Repair Plan per supported guidance |
| H2 backup causes request latency | Database write access temporarily suspended | Schedule off-hours and measure impact |
| RTO inconsistent across drills | Data growth, network/cloud throttling, manual human dependencies | Measure percentiles, add automation and capacity |
| Secondary failover succeeds but clients cannot access | DNS/TLS/secrets/ingress not switched | Add network/security checklist to RTO |
| Newly restored node missing metrics/reports | Node ID not restored to the right path | Restore `data-dir/keystores/node` per docs |
| RPO broken due to replication backlog | Destination cannot keep up with source | Alert on lag, reduce load/investigate, and choose a safe recovery point |
| Backup succeeds but restore test fails | Backup missing data/config or wrong restore procedure | Treat backup as unusable; fix pipeline and retest |

## 19. Objective Approval Checklist

### Business Requirements
- [ ] Service owner and consumer list exist.
- [ ] Business impact and MTD are defined.
- [ ] RPO/RTO are approved, not inferred from tools.
- [ ] Clear definition of "service restored."
- [ ] Critical artifacts/repositories and reproducibility are identified.

### Technical Design
- [ ] Database backend and backup method are defined.
- [ ] Blob stores/file-system data are protected.
- [ ] Database and blob store recovery points match.
- [ ] Node ID and configuration are protected.
- [ ] External secrets/certificates have a recovery path.
- [ ] Replication lag/backup age have monitoring.
- [ ] Data repair/reconciliation runbook has an owner.

### Validation
- [ ] Full restore drill executed.
- [ ] Actual RPO measured for DB and blobs.
- [ ] RTO measured up to business restored.
- [ ] Critical artifact downloads and checksums pass.
- [ ] Client smoke tests pass.
- [ ] Actual results compared against targets.
- [ ] Action plan exists for any missed objective.

## 20. Self-Check Questions

**Question 1.** What two questions do RPO and RTO answer?

*Hint:* RPO is the maximum acceptable data/change loss; RTO is the maximum time to restore the service to a defined usable level.

**Question 2.** Does running a backup every 4 hours automatically prove a 4-hour RPO?

*Hint:* No. You must account for backup completion/failure, DB/blob consistency, replication lag, and restore capability.

**Question 3.** Why shouldn't database RPO be used as overall RPO when the blob store has longer replication lag?

*Hint:* Components require both metadata and binaries. The consistent recovery set is constrained by all required components and the recovery design.

**Question 4.** Does RTO end when the Nexus process transitions to Running?

*Hint:* No. You must reach the defined service restored milestone, including metadata/blob consistency and consumer smoke tests.

**Question 5.** Why does Sonatype recommend backing up the database and repository data at close points in time?

*Hint:* To minimize discrepancies between database references and blob contents upon restore.

**Question 6.** Does PostgreSQL-backed Nexus have a global read-only mode for backups?

*Hint:* Sonatype documentation states there is no global read-only mode. For the strongest consistency between DB and blob store, stop Nexus during the backup window.

**Question 7.** Does the H2 Backup Database task back up blob stores?

*Hint:* No. The task backs up the database; blob stores, node ID, and required data must be backed up separately.

**Question 8.** Under what circumstances did Sonatype publish a 15-minute RPO for blobs, 5-minute for PostgreSQL, and 1-hour RTO?

*Hint:* In the AWS Cross-Region DR pattern documented starting in Nexus 3.83.0, under the corresponding replication conditions; it is not a default SLA for every deployment.

**Question 9.** When the database and blob store are out of sync after a restore, what should the operator do?

*Hint:* Follow the Sonatype-supported Recovery Mode/Data Repair workflow; review the plan and scope before executing, and do not modify storage files manually.

### Key Takeaways

RPO defines **acceptable data loss**; RTO defines **how quickly the service must recover**. Derive both targets from business impact and consumers, then design backup/replication for the database, blob stores, file-system data, node ID, and configuration. Measure the complete recovery point rather than just counting cron schedules; measure RTO until artifacts and consumers actually work. For Nexus, the database and blob store must be restored to corresponding recovery points; any discrepancies must be handled through supported recovery/data repair workflows. Only a restore drill can prove that approved RPO/RTO targets are achievable in practice.

## 21. Official References

1. [Sonatype – Backup and Restore](https://help.sonatype.com/en/backup-and-restore.html): principles for backing up database and repository data close together, distinguishing PostgreSQL/H2, and DR.
2. [Sonatype – Backup and Restore a PostgreSQL-Backed Deployment](https://help.sonatype.com/en/back-up-and-restore-postgresql-backed-deployments.html): defining RPO/RTO, coordinating backups, global read-only limitations, and restore order.
3. [Sonatype – Prepare a Backup](https://help.sonatype.com/en/prepare-a-backup.html): database, blob stores, node ID, and file-system data requiring protection.
4. [Sonatype – Backup and Restore H2 Database](https://help.sonatype.com/en/configure-and-run-the-backup-task.html): offline H2 backup, Backup H2 Database task, write suspension, and restore.
5. [Sonatype – Backup/Same-Site Restore](https://help.sonatype.com/en/backup-same-site-restore.html): role of RPO/RTO, cost, downtime, and restore testing.
6. [Sonatype – Cross-Region Disaster Recovery](https://help.sonatype.com/en/cross-region-disaster-recovery.html): AWS-specific DR pattern from Nexus 3.83, replication RPO, RTO, and asset loss audit.
7. [Sonatype – Data Repair Tasks](https://help.sonatype.com/en/verify-and-repair-data-consistency-tasks.html): reconciliation when database and blob store have different recovery points; task names from 3.84.
8. [Sonatype – Resiliency and High Availability](https://help.sonatype.com/en/resiliency-and-high-availability.html): database failure, recovery, and post-restore consistency.
9. [Sonatype – Storage Guide](https://help.sonatype.com/en/storage-guide.html): repository/blob store relationship and binary data protection principles.
10. [Sonatype – Nexus Repository System Requirements](https://help.sonatype.com/en/sonatype-nexus-repository-system-requirements.html): database backends, H2 limits, and PostgreSQL recommendation.
