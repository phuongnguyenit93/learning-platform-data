# Defining RPO, RTO, and the Scope of Data to Recover

> **Chapter:** Backup and Recovery  
> **Module:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB  
> **Scope:** Defining acceptable data loss and downtime targets; classifying recovery scope; mapping those targets to backup/restore mechanisms across InfluxDB 1.x, 2.x, 3 Core, and 3 Enterprise.

## 1. Why Define RPO and RTO Before Choosing a Backup Method?

The existence of a backup does not mean the system meets recovery requirements. A copy may be too old, missing metadata, lacking recent writes, impossible to restore onto the target version, or too slow to bring applications back online.

Two business questions must be answered first:

- **RPO (Recovery Point Objective):** how much data loss can the organization tolerate, measured backward from the time of an incident?
- **RTO (Recovery Time Objective):** how long can the organization tolerate service downtime before committed usability must be restored?

RPO and RTO are service objectives, not automatic properties of a backup command. They must be determined by data criticality, whether the data source can be replayed/regenerated, user impact, and operational capacity.

Examples:
- A temperature monitoring dashboard might tolerate losing 10 minutes of metrics if sensors buffer data locally for backfill.
- A production event logging system or equipment state audit log may require an RPO near 0 because the data cannot be regenerated.
- An internal analytics service might tolerate an RTO of several hours.
- An active production-line monitoring platform may require an RTO under 30 minutes.

Do not apply a single number to the entire cluster if different databases/buckets serve different business workloads.

## 2. Defining RPO by Actual Recovery Point

RPO is the maximum tolerable data loss, measured as the time interval between the incident and the newest data point that can be consistently restored.

\[
RPO_{actual} = T_{incident} - T_{recovery\ point}
\]

Where:
- T_incident is the timestamp when the incident renders current data unreliable or inaccessible.
- T_recovery_point is the newest timestamp of a consistent data state that the recovery procedure can actually bring back.

Example: an incident occurs at 10:19:30. The latest backup completed at 10:05, but upon inspection, the newest consistent data point inside the backup is 10:04:50.

\[
RPO_{actual} = 10{:}19{:}30 - 10{:}04{:}50 = 14\ minutes\ 40\ seconds
\]

If the target RPO is 10 minutes, this backup fails the requirement even though the backup job reported success.

**Do not use job start time or job completion time as a substitute for the recovery point.** A job can take a long time, copy only persisted data, or capture a consistent snapshot older than its completion time.

### 2.1. RPO Is Not Synonymous with Backup Frequency

Backup frequency is the interval between copy creations. Actual RPO also depends on:
- Whether the backup runs on schedule.
- How long the job takes to complete.
- The consistency point the engine includes in the backup.
- Whether newly written data has been flushed/persisted or remains in buffers.
- Whether replication or object copying introduces lag.
- Whether the backup passes verification and remains accessible.

If the RPO requirement is 15 minutes, a 15-minute backup schedule usually lacks sufficient safety margin. A slow job, a single failure, or unpersisted data can breach the target. Choose a schedule shorter than the RPO and monitor the age of the newest recovery point.

### 2.2. Example Schedule Selection for Telemetry

A factory records temperature every 10 seconds. The operations team requires an RPO of no more than 10 minutes.

| Component | Illustrative Value |
| --- | ---: |
| Write interval | 10 seconds |
| Planned backup interval | 5 minutes |
| p95 backup completion duration | 90 seconds |
| Flush/persist latency buffer | 30 seconds |
| Target RPO | 10 minutes |

A 5-minute interval provides headroom for runtime and persistence. However, only benchmarking and drills confirm whether the target is met. If backups fail consecutively for 20 minutes, the recovery point age will exceed the RPO despite the 5-minute schedule.

Configure alerts when:
- The age of the latest successful backup exceeds a warning threshold.
- A backup job fails to complete or cannot be verified.
- An incremental chain is missing a link.
- Destination storage runs out of space or becomes unreachable.
- The newest data point in the recovery point is older than the committed limit.

## 3. Defining RTO by Actual Service Recovery Time

RTO is the maximum duration from the time the service becomes disrupted, as defined by the organization, until the service is restored to a usable level.

Finishing a restore command does not necessarily mean the service has recovered. Actual recovery time may include:

1. Incident detection and blast-radius assessment.
2. Incident declaration and recovery point selection.
3. Provisioning replacement servers, volumes, object storage, or clusters.
4. Restoring data and metadata.
5. Starting InfluxDB, waiting for recovery/replay, and verifying health.
6. Reconnecting Telegraf, SDKs, Grafana, and applications.
7. Verifying queries, writes, alerts, and data completeness.
8. Reopening traffic and announcing system availability.

Example with a 60-minute target RTO:

| Phase | Estimated Time |
| --- | ---: |
| Detection and triage | 5 minutes |
| Recovery point decision | 3 minutes |
| Replacement infrastructure provisioning | 10 minutes |
| Data and metadata restore | 22 minutes |
| Data, query, and write verification | 12 minutes |
| Application reconnect and traffic cutover | 5 minutes |
| **Total** | **57 minutes** |

In this example, only 3 minutes of buffer remain. If the restore is projected to take 40 minutes instead of 22 minutes, the current architecture does not meet the 60-minute RTO and requires optimization or a strategy change.

### 3.1. Measuring RTO Through Drills

Measure from the agreed-upon incident start definition, not merely from when an operator starts running the restore command.

Record at least:
- Detection timestamp and incident declaration timestamp.
- Provisioning start timestamp and infrastructure-ready timestamp.
- Restore start/completion timestamps.
- Timestamp when InfluxDB reports ready.
- Timestamp when query and write smoke tests pass.
- Timestamp when applications and dashboards become usable again.

RTO measured during drills must include commonly overlooked steps such as retrieving credentials, restoring configurations, DNS, certificates, network rules, object storage permissions, and dashboard checks. If manual intervention from a single individual is required, waiting time for that person is also part of RTO.

## 4. RPO, RTO, Retention, and Backup Are Distinct Concepts

| Concept | Answers the Question | Does Not Mean |
| --- | --- | --- |
| RPO | How much data time can be lost at most? | Retention period or backup interval |
| RTO | How long is the service allowed to be down at most? | Duration of the restore command alone |
| Retention | How long is online data kept? | Ability to recover data past its retention |
| Backup frequency | How often is a recovery copy created? | Every write between backups is guaranteed protected |
| Replication | Are data copies kept on another node/zone? | Ability to recover from accidental deletion or corrupted writes that were replicated |
| Archive | Storing long-term data on a lower-cost tier | Ability to query or restore immediately within a short RTO |

For example, a bucket has a 90-day retention, while the latest backup is 3 hours before the incident. A 90-day retention does not make the RPO 3 hours or 0 minutes; it only dictates that online data is retained for 90 days.

Replication does not replace backups either. If an accidental deletion, data corruption, or bad write is replicated, replicas may reflect the same error. An independent recovery copy isolated from the primary data source is required.

## 5. Classifying Incidents Before Selecting Restore Scope

Not every incident requires a full cluster restore.

| Incident Type | Likely Recovery Target | Decision Question |
| --- | --- | --- |
| Accidental deletion of a database/bucket | The database/bucket or related data | Do metadata and resource names still exist? |
| Bad data written during a time window | Affected data range or point-in-time rollback | Can the start timestamp of the bad writes be identified? |
| Loss of a node or volume | Node/cluster state depending on architecture | Where are the catalog, WAL, and data files stored? |
| Full object store corruption | Cluster or entire object-store namespace | Is there a backup in another account/bucket? |
| Region/site loss | Standing up the service in a DR site/region | Are network, license, secrets, and alternate endpoints ready? |
| Credential leak or compromise | Clean data from a recovery point prior to compromise | Is the backup isolated from attacker delete permissions? |
| Deleted dashboard/alert | Separate dashboard/alert/config | Are these resources backed up outside InfluxDB? |
| Telegraf or app stopped writing | Recovering the ingest pipeline | Can data be replayed from the source? |

For bad writes, restoring an older backup may lose valid data written afterward. Compare the scope of data loss against the scope that needs to be purged. If the engine does not support suitable selective restore, you may need to restore to a staging environment, filter the data, and reload it under a verified plan.

## 6. Defining the Scope of Data to Recover

Before creating backups, inventory all resources and dependencies. An InfluxDB system consists of more than time-series points.

### 6.1. Time-Series Data

Specify explicitly:
- Which databases or buckets need protection.
- Which measurements/tables are critical.
- The time range that must be recovered.
- Required tag sets and fields for queries/alerts to function.
- The newest timestamp that must be preserved.
- Retention policies or bucket retentions.
- Raw data, aggregated/rollup data, and derived data.
- Whether data can be replayed from sensors, brokers, or business systems.

Do not assume every database has the same criticality. Host CPU metrics can resume collecting after recovery; production-line events, alert states, or unbuffered sensor data may be irrecoverable.

### 6.2. Metadata and Catalog

Metadata governs how data is identified and accessed. Scope may include:
- Database, bucket, organization, or namespace.
- Retention policies and related configurations.
- Measurement/table definitions, schemas, tag/field types, and catalog.
- DBRP mappings in InfluxDB 2.x environments using InfluxQL compatibility.
- Shard metadata in InfluxDB 1.x.
- Catalog checkpoints and catalog logs in InfluxDB 3.
- Metadata supporting authorization and client connectivity.

A copy containing only data files without the required metadata may fail to bring data back into a queryable state.

### 6.3. Configuration, Identity, and External Resources

The following components may reside outside InfluxDB data backups:
- Server configuration files, environment variables, service definitions, and container manifests.
- Tokens, users, organizations, credentials, and secret stores.
- TLS certificates, private keys, and CAs.
- Telegraf configurations, plugins, secret-store references, and agent state.
- Grafana datasources, dashboards, folders, alert rules, and contact points.
- Kapacitor tasks or integrations if still in use.
- DNS, load balancers, firewalls, IAM roles, and object-store policies.
- Enterprise licenses and configurations.
- Runbooks, automation, and deployment scripts.

Explicitly document which resources are backed up by InfluxDB, which are managed by the deployment platform, and which require separate export. Do not assume a bucket backup includes Grafana dashboards, Telegraf files, or certificates.

## 7. Tiered Recovery Scope Matrix

| Level | Scope | When to Use | Components to Verify |
| --- | --- | --- | --- |
| Level 1 | Point/measurement/table or time range | Fixing localized data issues if supported by tooling | Schema, timestamps, tags/fields, and affected queries |
| Level 2 | Database/bucket | Accidental deletion or corruption of a data scope | Retention, mappings, access permissions |
| Level 3 | Instance/node | Loss of host, volume, or local state | WAL, data files, catalog, config, and identity |
| Level 4 | Cluster/object store | Region loss, object-store corruption, or widespread outage | All nodes, catalog, storage, license, network, and secrets |
| Level 5 | Entire telemetry service | Loss of both InfluxDB and ingest/visualization pipeline | InfluxDB, Telegraf, Grafana, broker, source replay, and runbook |

Granular restore capabilities depend on the version. For example:
- InfluxDB 1.x supports selecting database, retention policy, shard, and time range; however, time-based backup operates at the shard level, not per point.
- InfluxDB 2.x supports full or per-bucket backup/restore; restoring into an existing bucket has restrictions.
- InfluxDB 3 Core uses object-storage copy procedures by node state; do not assume a built-in command exists to restore an individual table.
- InfluxDB 3 Enterprise on the upgraded storage engine supports full/incremental backup and cluster-level point-in-time restore.

If recovery is required at a finer granularity than the tool supports, plan for a staging environment to perform a broader restore, then extract and reload the required scope.

## 8. Defining Scope by InfluxDB Generation

| Version | Primary Data Unit in Backup/Restore | Key Considerations |
| --- | --- | --- |
| InfluxDB 1.x | Database, retention policy, shard, and metadata | Portable/legacy format; time range selects shards |
| InfluxDB 2.x | Bucket and metadata; full restore can replace time-series and KV data | Restoring to an existing bucket requires bucket naming handling; token hashing affects full restore |
| InfluxDB 3 Core | Per-node object-store state: catalog, WAL, snapshots, Parquet data | No built-in backup/restore commands; copy in strict order |
| InfluxDB 3 Enterprise, upgraded storage engine | Full/incremental backup and cluster point-in-time restore | CLI only runs on a node running compaction |
| InfluxDB 3 Enterprise, legacy Parquet engine | Object-store files by cluster and node | Uses manual object-storage procedure |

Record the exact edition and storage engine, not just "InfluxDB 3". Enterprise has two distinct backup paths depending on whether the cluster has completed the storage engine upgrade.

## 9. InfluxDB 1.x: Database, Retention Policy, Shard, and Time Range

InfluxDB 1.x provides `influxd backup` and `influxd restore`. For InfluxDB 1.5–1.13, the portable format is generally the better choice when compatibility across 1.x and Enterprise is needed.

Portable backup example:

~~~bash
influxd backup -portable /backups/influxdb-$(date +%Y%m%d-%H%M%S)
~~~

Backing up a single database:

~~~bash
influxd backup -portable \
  -db telemetry \
  /backups/telemetry
~~~

You can narrow the scope by retention policy or shard. If no database is specified, the utility can back up all databases; if no retention policy is specified, the scope can include all retention policies.

### 9.1. Time-Based Backup Is Not Point-Level Backup

When using `-start` and `-stop`, InfluxDB 1.x selects shards containing data within the time range. If a shard contains any point falling within the selected range, the entire shard is included in the backup. Upon restore, data outside the desired range may appear.

Example:
- Requirement is to recover data from 10:00 to 11:00.
- The shard spans the entire day and has points within 10:00–11:00.
- The backup can include that entire shard, not just that single hour.

Therefore, do not commit to point-resolution RPO/RTO solely based on `-start`/`-stop`. If a bad time window must be excluded, inspect shard boundaries and plan post-restore filtering.

### 9.2. WAL and In-Memory Cache

InfluxDB 1.x documentation states that `influxd backup` skips the WAL and data in the in-memory cache. Therefore, do not treat the command execution time as a guarantee for the newest protected write. Monitor snapshot/flush behavior and verify the last timestamp in a test restore.

Portable restore into an existing database is not a simple data merge. A safer approach is to restore into a temporary database name, verify, and then decide whether to migrate data or rename according to procedure.

### 9.3. Version Compatibility

Source and target must run the same version or differ within the minor-version limits supported by the documentation. Do not treat an InfluxDB 1.x backup as directly restorable into InfluxDB 2.x or 3.x. Upgrade/migration is a separate process from disaster recovery.

## 10. InfluxDB OSS 2.x: Bucket and Full Restore

InfluxDB OSS 2.x uses `influx backup` to back up data and metadata. Example:

~~~bash
influx backup /backups/influxdb-2 \
  -t "$INFLUX_ROOT_TOKEN"
~~~

The CLI requires a token with sufficient permissions for backup operations; protect the token with a secret manager and do not log it to shell history or logs.

A single bucket can be restored:

~~~bash
influx restore /backups/influxdb-2 \
  --bucket telemetry
~~~

If the target bucket already exists, `influx restore` will not restore directly into it. You can restore under a new name using `--new-bucket`, then inspect and switch applications to the new bucket or follow an approved replacement procedure.

Example:

~~~bash
influx restore /backups/influxdb-2 \
  --bucket telemetry \
  --new-bucket telemetry_recovered
~~~

### 10.1. What Does Full Restore Include?

`influx restore --full` restores all time-series data and InfluxDB key-value data such as tokens, users, dashboards, and corresponding metadata in the backup. This is a broader scope than restoring a single bucket.

A full restore can replace the current state. Confirm:
- Whether all organizations/buckets need to be restored.
- Whether current tokens/users should be preserved or reverted to the backup state.
- Which tokens applications are currently using.
- Whether any bucket or resource name conflicts exist.
- Whether a copy of the current state has been taken before replacement.

### 10.2. Token Hashing Since InfluxDB 2.9.0

InfluxDB OSS 2.9.0 and later enable token hashing by default. Backups from token-hashed systems do not contain the plaintext operator token. Full restore requires supplying the operator token via `--operator-token` with a supported CLI (documentation notes influx CLI v2.8.0+).

Example command syntax:

~~~bash
influx restore --full \
  --operator-token "$INFLUX_OPERATOR_TOKEN" \
  /backups/influxdb-2
~~~

Store the operator token needed for recovery before upgrading to 2.9.0. If the original token is lost after hashing, plaintext cannot be recovered from the backup; credentials must be reissued and updated per procedure.

InfluxDB OSS 2.x `influx backup` does not back up InfluxDB Cloud data. Cloud backup/restore capabilities follow the provider's service and policies—do not mechanically apply OSS commands.

## 11. InfluxDB 3 Core: Recovering by Object-Storage State

InfluxDB 3 Core stores data and metadata in object storage. Core does not have built-in backup/restore commands like 2.x `influx backup`. Backup/restore is performed by copying object-storage components in a specific order to preserve a consistent state.

Documented supported backends include:
- File system / local directory.
- AWS S3 and S3-compatible storage such as MinIO.
- Azure Blob Storage.
- Google Cloud Storage.

This procedure does not apply to memory-based object stores.

### 11.1. Components to Include in Scope

InfluxDB 3 Core node state includes these components:

| Relative Path | Role | Needs Attention? |
| --- | --- | --- |
| node_id/_catalog_checkpoint | Catalog state checkpoint | Yes |
| node_id/catalog/ | Catalog logs | Yes |
| node_id/wal/ | Write-ahead log containing writes | Yes |
| node_id/snapshots/ | Snapshots summarizing persisted Parquet files | Yes |
| node_id/dbs/{db}/{table}/{date}/ | Parquet data files | Yes |
| node_id/table-snapshots/ | Table snapshots recreated on restart | Can be excluded from backup per docs |

Do not copy only the `dbs` directory. Catalog, checkpoint, WAL, and snapshots work together to determine which data is valid and queryable.

### 11.2. Backup and Restore Order

Recommended backup copy order per Core documentation:

1. snapshots/
2. dbs/
3. wal/
4. catalog/
5. _catalog_checkpoint

Restore order:

1. _catalog_checkpoint
2. catalog/
3. wal/
4. dbs/
5. snapshots/

This can be performed with storage-provider native tools, such as local filesystem copy or `aws s3 sync`, provided the node structure and documented order are preserved.

Backups should run during downtime or low load. Copying files while the database is active can produce an inconsistent state. If using filesystem/storage snapshots, verify the consistency of that snapshot.

### 11.3. Recovery Point and Newly Written Data Limits

According to InfluxDB 3 Core documentation, successful recovery lands on a consistent point corresponding to the newest snapshot in the backup. Writes occurring after that snapshot may not appear if the corresponding WAL was deleted after backup. Parquet files without a snapshot reference are ignored.

Therefore:
- RPO must be based on the timestamp of the actual snapshot/recovery point.
- Do not use the timestamp of the last copied file as the recovery point.
- Record backup state and verify data timestamps after restore.
- Do not assume every acknowledged write is guaranteed to be in the copy if the backup process did not capture a consistent state per documentation.

### 11.4. Restore Is an Overwrite Operation

Core's manual restore procedure overwrites existing data. Before executing:
- Verify the exact node ID, backup prefix, and object-store target.
- Preserve current state if investigation is needed.
- Stop the service/node per deployment instructions.
- Clear the target only after backup verification and approval.
- Restore with the exact structure and order.
- Ensure owner/permissions match the service account.
- Restart and verify catalog, databases/tables, queries, and timestamps.

Do not delete directories or buckets in production just to test. Practice in an isolated recovery environment.

### 11.5. Versioning Does Not Replace Backups

Object-store versioning/soft delete can help recover accidentally deleted files over a short window. Core documentation suggests a short versioning window, typically 1–2 days, depending on cost and requirements. Versioning does not replace periodic backups to an independent bucket/container/account, especially when:
- The primary object store is corrupted or compromised.
- Numerous files are deleted or altered.
- Bad data is written to the primary source.
- Recovery to a different environment is required.

## 12. InfluxDB 3 Enterprise: Identify the Storage Engine First

InfluxDB 3 Enterprise has two backup/restore paths depending on the storage engine:

- **Upgraded storage engine:** new clusters use this by default; older clusters must complete the storage engine upgrade. Built-in `influxdb3` backup/restore commands are available.
- **Legacy Parquet engine:** clusters launched on 3.10 or earlier that have not run the storage engine upgrade. Uses the manual object-storage copy procedure.

Failing to identify the engine beforehand can result in commands returning 404 or selecting the wrong procedure.

### 12.1. Full and Incremental Backups on the Upgraded Storage Engine

Example creating a full backup:

~~~bash
influxdb3 create backup --name base
~~~

The command returns when the process starts, which does not mean the backup has finished. Check status:

~~~bash
influxdb3 status backup --name base
~~~

Create an incremental backup only when the parent backup has status `completed`:

~~~bash
influxdb3 create backup \
  --name inc-1 \
  --incremental \
  --parent base
~~~

The incremental chain can continue:

~~~bash
influxdb3 status backup --name inc-1

influxdb3 create backup \
  --name inc-2 \
  --incremental \
  --parent inc-1
~~~

When restoring from `inc-2`, the engine automatically traverses the parent chain back to the full backup. You do not need to manually restore each link in the chain.

Do not delete an incremental parent arbitrarily: deleting a backup with the incremental option can also delete all dependent incremental backups.

### 12.2. What Enterprise Backups Capture

Backups include only data persisted to object storage. Writes still in memory and not yet flushed to the WAL are not included in the backup.

Documentation recommends keeping the default behavior `no_sync=false`, under which writes are acknowledged after WAL persistence completes, to minimize the window of unpersisted data before a backup. Even so, measure the actual recovery point and verify `completed` backup status.

Built-in backup/restore commands must run on a node with the compactor role, including `mode=all` nodes, and require an admin token or admin user. Query-only and ingest-only nodes do not fulfill the role to run backup/restore.

### 12.3. Enterprise Restore Is a Point-in-Time Rollback

Example:

~~~bash
influxdb3 create restore --backup base
~~~

Restoring from an incremental:

~~~bash
influxdb3 create restore --backup inc-2
~~~

Restore runs asynchronously on a live cluster without requiring a restart; only one restore may run cluster-wide at a time. Monitor status:

~~~bash
influxdb3 status restore
influxdb3 show restores
~~~

Restore is a point-in-time rollback, not an additive merge. It restores the backup's catalog and files and truncates the WAL back to the backup's watermark. Do not assume writes made after the backup will be preserved.

Current documentation also notes limitations: row-delete state files are not yet backed up, so row deletions may remain in effect after restore. When designing recovery scope for data-deletion incidents, verify this limitation and do not promise row recovery solely from standard backups.

### 12.4. Disaster Recovery to a Different Object Store

In Enterprise, licenses may be tied to the object store configuration and cluster ID. Restoring to a different bucket, storage account, endpoint, or cluster may require a new DR license. Prepare the DR license and configuration prior to an incident; do not assume copying the backup to a new bucket is all that is needed for the cluster to run.

For legacy Parquet engine clusters, manual backup/restore has a specific order for the compactor node, data nodes, catalog/checkpoint, and license. Follow the exact documentation for that engine; do not apply Core ordering or upgraded engine commands.

## 13. Selecting Scope Based on Tooling Capabilities

| Business Requirement | InfluxDB 1.x | InfluxDB 2.x | InfluxDB 3 Core | InfluxDB 3 Enterprise |
| --- | --- | --- | --- | --- |
| Full data recovery | Portable/legacy backup by version | `influx restore`, `full restore` if metadata needed | Manual object-store state restore | Full backup/restore or manual if legacy Parquet engine |
| Database/bucket recovery | Database/RP/shard | Bucket-selective restore | No equivalent built-in table/database restore command | Full/incremental cluster backup; selective recovery requires custom workflow |
| Time-range recovery | Selects shards; may include extra data outside range | Usually requires targeted bucket/export/import | Manual full-state procedure; custom selective handling | Point-in-time rollback at backup level; not point-level merge |
| Metadata recovery | Metadata in backup format | Full restore includes KV data | Catalog/checkpoint in object-store state | Catalog in backup |
| Dashboard/Telegraf recovery | Separate export if outside backup components | Full restore includes dashboard metadata, but Telegraf/config are external | Separate export | Separate export or via configuration management system |

This table is a scoping guide and does not replace detailed compatibility requirements for the deployed version/edition.

## 14. Prioritizing Data Recovery Order

When a cluster holds multiple telemetry types, rank them by business impact and regenerability.

| Data Group | Regenerability | Recommended Priority | Question |
| --- | --- | --- | --- |
| Business/production events | Low if no other source exists | High | Is this audit or process-control data? |
| Critical sensor telemetry | Depends on device buffer | High | Do devices retain data during disconnects? |
| System metrics | Usually re-collectable from recovery point onward | Medium | Is history required for incident analysis? |
| Aggregated/rollup data | Regenerable from raw data if complete | Medium/Low | Can aggregations be rerun? |
| Dashboard cache or derived views | Rebuildable | Lower than source data | Are definitions exported separately? |

Do not treat regenerable data as needing no backup. Regeneration may be slow, depend on external sources, or fail to preserve original timestamps.

## 15. Setting RPO/RTO by Tier

Services can be divided into tiers:

| Tier | Example | Illustrative RPO | Illustrative RTO | Appropriate Strategy |
| --- | --- | ---: | ---: | --- |
| Tier 0 | Irreplaceable operational events | Near 0 | 15 minutes | Durability/replication, continuous or very frequent backup, DR standby ready |
| Tier 1 | Factory operational telemetry | 5 minutes | 30 minutes | Frequent backup, rehearsed restore, ingest replay if available |
| Tier 2 | Internal monitoring metrics | 30 minutes | 2 hours | Periodic backup, standby recovery environment |
| Tier 3 | Regenerable analytics data | 24 hours | 1 day | Less frequent backup, archive and replay |

These figures only illustrate tiering. Data owners, operations, security, and business stakeholders must agree on real targets based on data loss and downtime impact.

A single cluster may host multiple tiers. If partial backup or restore cannot operate independently, the entire cluster's RPO/RTO may be dictated by the most critical workload or shared tooling constraints.

## 16. Building a Reliable Recovery Point

A backup becomes an accepted recovery point only when there is evidence that:
- The job completed, not merely started.
- All files/objects exist completely at the destination storage.
- Manifest, catalog, checkpoint, or parent chain remain intact.
- Version and edition are compatible with the target.
- Required tokens, licenses, keys, and access permissions are ready.
- Integrity checks or test restores have been performed.
- The newest data timestamp is recorded to measure actual RPO.

Example status to record in a backup inventory:

~~~yaml
backup_name: telemetry-2026-12-07T010000Z
engine: influxdb3-enterprise
storage_engine: upgraded
backup_type: incremental
parent: telemetry-2026-12-07T000000Z
started_at: 2026-12-07T01:00:00Z
completed_at: 2026-12-07T01:03:20Z
status: completed
recovery_point_time: 2026-12-07T00:59:40Z
scope:
  databases:
    - telemetry
  metadata: catalog
verification:
  object_copy: passed
  restore_test: 2026-12-07
~~~

This is an illustrative manifest managed by operational processes, not a mandatory InfluxDB file format. Never record plaintext tokens or secrets in the inventory.

### 16.1. Measuring Recovery Point Age

An operations dashboard can track:

~~~text
recovery_point_age_seconds = now - newest_verified_recovery_point
backup_completion_age_seconds = now - newest_successful_backup_completion
backup_job_duration_seconds = completed_at - started_at
~~~

Alerting on `recovery_point_age_seconds` directly reflects proximity to RPO. `backup_completion_age_seconds` is a secondary indicator because completion time does not always equal recovery point time.

## 17. Designing RTO for the Recovery Environment

Short RTOs generally require pre-provisioning components rather than building from scratch during an incident.

Preparation checklist:
- DR servers/clusters or automatically provisionable infrastructure.
- Compatible InfluxDB version and storage engine.
- Volumes, object-store buckets/containers, and network routes.
- IAM roles, access keys, or workload identities.
- Tokens/admin credentials and secret manager.
- TLS certificates, DNS, load balancers, and firewall rules.
- Telegraf, Grafana, client applications, and connection endpoints.
- Enterprise license matching DR storage/cluster.
- Version-specific runbooks and approvers.
- Test data to verify queries/writes.

Cold standby has lower cost, but provisioning and restore times are typically longer. Warm standby has pre-built infrastructure and configs to shorten RTO. Hot standby can minimize switchover time at higher cost and complexity; independent backups are still required for accidental deletion, corruption, and ransomware.

## 18. Verifying Data After Restore

Do not judge recovery solely by a service returning HTTP 200 or a CLI reporting completion.

### 18.1. Structural Checks

- Required databases/buckets exist.
- Expected measurements/tables and schemas are queryable.
- Retention and namespace configurations are accurate.
- Tag/field types have not changed unexpectedly.
- Catalog or metadata reports no errors.
- Required tokens, users, roles, and permissions work.
- Telegraf and applications can connect.

### 18.2. Time-Series Completeness Checks

For each critical measurement/table:
- Check the earliest and latest timestamps.
- Compare point or row counts across representative windows.
- Check for abnormal gaps.
- Verify critical tag sets and fields.
- Run dashboard queries and alert rules.
- Inspect data before/after the recovery point.
- Verify retention is not deleting data that must be kept.

SQL example checking timestamps in InfluxDB 3:

~~~sql
SELECT
    MIN(time) AS first_seen,
    MAX(time) AS last_seen,
    COUNT(*) AS point_count
FROM sensor_readings
WHERE time >= now() - INTERVAL '24 hours'
~~~

InfluxQL example in InfluxDB 1.x/2.x compatibility:

~~~sql
SELECT COUNT("temperature_c")
FROM "sensor_readings"
WHERE time > now() - 24h
~~~

Queries must be adjusted for the active schema and query dialect. Do not use the exact same query across every InfluxDB generation.

### 18.3. Post-Recovery Ingest Checks

After recovery:
- Check Telegraf outputs and write errors.
- Check broker/queue backlog if the pipeline uses a message broker.
- Decide whether to replay missing data.
- Define how duplicate points or events are handled.
- Compare event timestamps against ingest timestamps.
- Confirm alerts are not false-firing due to missing data.
- Monitor write throughput, query latency, and disk/object-store pressure.

If replaying from a source, determine the cursor/offset or time range to replay. Do not resend the entire history without evaluating write semantics and duplicate-write risks.

## 19. Independent Backups for Components Outside InfluxDB

A telemetry service recovery plan should include a dedicated matrix:

| Component | Data/Configuration to Protect | Protection Method |
| --- | --- | --- |
| Telegraf | `telegraf.conf`, plugin config, secret references, service config | Private Git, secret manager, configuration management |
| Grafana | Dashboards, datasource provisioning, alert rules, contact points | Grafana provisioning/export and appropriate database backup |
| Kapacitor | Tasks, TICKscripts, state/config if still in use | Task export and storage protection |
| Broker | Topic/queue config, retention, consumer offsets if replay needed | Config backup and broker snapshot/replication |
| Object storage | Bucket policy, IAM, versioning, lifecycle | Infrastructure as code and separate backup account |
| Secrets | Tokens, keys, certificates, CAs | Secret manager with versioning and recovery procedure |
| Infrastructure | DNS, firewalls, VM/container specs, volume mappings | IaC, image/version pinning, and runbooks |
| Documentation | Runbooks, schemas, data ownership, RPO/RTO | Access-controlled repository and independent copy |

Do not store plaintext secrets in the same repository as dashboards or Telegraf configs. Configuration backups also require access control and encryption.

## 20. Backup Scheduling and Backup Retention

Backup retention is the policy for keeping recovery copies, distinct from bucket/database retention.

Illustrative policy:
- Frequent backups to meet short RPOs.
- Daily recovery points retained for 30 days.
- Weekly recovery points retained for 8–12 weeks.
- Monthly archives retained per audit requirements.
- One copy stored in an independent account/region.
- Object lock/immutability if protection against deletion or ransomware is required.

Retention design must account for:
- Full backup size.
- Data churn rate and incremental sizes.
- Number of dependency links across incremental backups.
- Required business/audit retention duration.
- Storage, retrieval, and egress costs.
- Ability to restore onto compatible versions.
- Backup deletion permissions and administrative separation of duties.

Periodically test older backups as well. A backup retained for 12 months with no remaining tool/version capable of restoring it is not a reliable recovery point.

## 21. Runbook for Selecting a Recovery Point

During an incident, follow this decision sequence:

1. Identify when data first became unreliable.
2. Classify the incident type: infrastructure loss, accidental deletion, corruption, bad writes, or compromise.
3. Identify affected databases/buckets/tables and time windows.
4. Identify the version, edition, and storage engine.
5. List successful recovery points, verified integrity, and data age.
6. Select a recovery point that meets business goals and avoids reintroducing corrupted data.
7. Calculate projected actual RPO from the recovery point timestamp.
8. Estimate provisioning, restore, validation, and cutover durations against RTO.
9. Verify licenses, tokens, keys, networking, and external dependencies.
10. Approve restore scope and announce downtime.
11. Restore into the chosen environment or cluster.
12. Verify data, queries, writes, and applications before reopening traffic.

If no recovery point meets RPO, clearly report the expected data loss and request a business decision. Never silently pick the oldest backup or restore the entire cluster when the incident scope is limited to a single bucket.

## 22. Recovery Drills and Target Refinement

Conduct drills across multiple scenarios:

- Loss of a single database/bucket.
- Loss of a node or volume.
- Primary object store inaccessible.
- Accidental deletion or bad writes.
- Loss of tokens, licenses, or secrets.
- Recovery to a new host/region.
- Full pipeline recovery: Telegraf → InfluxDB → Grafana.

Each drill must:
- Choose a recovery point with a clear timestamp.
- Measure actual RPO after restore.
- Measure RTO from agreed incident start until the service is usable.
- Record which step took the longest.
- Record errors caused by missing credentials, permissions, networking, or versions.
- Update runbooks and automation.
- Re-verify backup chains and access permissions.
- Create remediation action items with owners and deadlines.

A backup process is only considered passing when restore evidence exists. A green job in a scheduler only proves the task ran, not that the data is usable.

## 23. Practice Exercises with Answers

**Exercise 1 — RPO.** An incident occurs at 14:30; the newest verified recovery point has data up to 14:18. What is the actual RPO?

**Answer:** 12 minutes. Compare 12 minutes against the workload's target RPO.

**Exercise 2 — RTO.** A restore command runs for 20 minutes, but 10 more minutes are needed for query checks and 5 minutes for application reconnection. If the target RTO is 30 minutes, does the system meet it?

**Answer:** No. Total recovery time is at least 35 minutes, not even counting detection and provisioning if included in the RTO definition.

**Exercise 3 — Retention.** A bucket retains data for 90 days. Does this guarantee the ability to restore back 90 days ago?

**Answer:** No. Retention governs how long online data is kept; restore capability depends on surviving backups/archives and recovery points.

**Exercise 4 — InfluxDB 1.x.** Does a backup with `-start` and `-stop` extract only individual points inside the time range?

**Answer:** No. InfluxDB 1.x selects shards containing data in the range and backs up whole shards; data outside the range may appear upon restore.

**Exercise 5 — InfluxDB 2.x.** Is restoring directly into a bucket with an existing name supported?

**Answer:** No. Use `--new-bucket` to restore under a new name or follow a controlled bucket replacement procedure.

**Exercise 6 — InfluxDB 2.9+.** Why does a full restore require saving the operator token before upgrading?

**Answer:** Default token hashing means backups do not contain the plaintext operator token; full restore requires supplying the token via `--operator-token`.

**Exercise 7 — InfluxDB 3 Core.** Can `influx backup` be used as in InfluxDB 2.x?

**Answer:** No. Core currently has no built-in backup/restore commands; object-storage state must be copied in the documented order.

**Exercise 8 — InfluxDB 3 Enterprise.** Does incremental backup `inc-2` require restoring `base`, `inc-1`, and `inc-2` separately with three commands?

**Answer:** No. Restoring from the latest incremental automatically follows the parent chain back to the full backup.

**Exercise 9 — Scope.** Are Grafana dashboards and Telegraf configurations guaranteed to be inside an InfluxDB 3 Core object-storage backup?

**Answer:** No. These are external resources and must be exported/backed up by their respective configuration management systems.

**Exercise 10 — Verification.** The CLI reports restore complete. Can traffic be reopened immediately?

**Answer:** Not yet. Databases/tables, timestamps, point counts, queries, writes, permissions, Telegraf, dashboards, and alerts must be verified before considering the service usable.

## 24. Checklist for Defining RPO, RTO, and Scope

| Item | Question | Acceptance Criterion |
| --- | --- | --- |
| Owner | Who owns the data and recovery decisions? | Business and technical owners assigned |
| Criticality | What business function does the data serve? | Tiered classification assigned |
| RPO target | What is the maximum tolerable data loss duration? | Approved numeric target |
| Recovery point | What is the newest verified timestamp? | Actual RPO measured |
| RTO target | Within how long must the service be usable? | Approved time limit |
| RTO measurement | Does it cover detection, provisioning, validation, and cutover? | Clear start/end definitions |
| Data scope | Which databases/buckets/tables/time ranges? | Explicit inventory list |
| Metadata | Which catalogs, retentions, mappings, shards, and permissions are needed? | Inventoried |
| External assets | Are Telegraf, Grafana, broker, secrets, TLS, and licenses backed up separately? | Recovery sources available |
| Version | What are the InfluxDB edition, version, and storage engine? | Correct backup procedure chosen |
| Compatibility | Are CLI/backup formats compatible with the target? | Verified before restore |
| Consistency | Is the backup point consistent and `completed`? | Status evidence recorded |
| Independence | Is the backup isolated from the primary source? | Separate account/region or independent storage |
| Restore behavior | Does restore overwrite, roll back, or add data? | Post-backup data impact understood |
| Validation | Are timestamps, counts, queries, and writes checked? | Test script/runbook ready |
| Replay | Can missing data be retrieved from sources? | Cursor, duplicate handling, and replay path clear |
| Drill | Have drills been run and RPO/RTO measured? | Results and action items documented |

## 25. Official Reference Documentation

1. [InfluxDB 1.x — Back up and restore data](https://docs.influxdata.com/influxdb/v1/administration/backup_and_restore/) — backup formats, database/RP/shard, time-range backup, shard limits, and restore.
2. [InfluxDB OSS 2.x — Back up data](https://docs.influxdata.com/influxdb/v2/admin/backup-restore/backup/) — `influx backup`, data/metadata, and token hashing.
3. [InfluxDB OSS 2.x — Restore data](https://docs.influxdata.com/influxdb/v2/admin/backup-restore/restore/) — bucket restore, full restore, `--new-bucket`, and `--operator-token`.
4. [InfluxDB 3 Core — Back up and restore](https://docs.influxdata.com/influxdb3/core/admin/backup-restore/) — manual object-storage backup/restore, copy order, recovery point, and versioning.
5. [InfluxDB 3 Enterprise — Back up and restore](https://docs.influxdata.com/influxdb3/enterprise/admin/backup-restore/) — upgraded storage engine, full/incremental backup, restore, legacy Parquet engine, and DR licensing.

> **Decision principle:** derive RPO from the business tolerance for data loss; derive RTO from maximum tolerable service downtime; then specify the exact databases/buckets/tables, metadata, configurations, and dependencies to recover. Evaluate against consistent recovery points and drill outcomes, not backup schedules or job-success status alone.
