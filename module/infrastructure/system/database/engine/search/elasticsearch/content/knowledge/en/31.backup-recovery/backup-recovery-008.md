# Recovery Drills with RPO and RTO Targets

A snapshot only has operational value when the team can restore it within committed timeframes and prove that recovered data meets business requirements. Therefore, an Elasticsearch backup strategy must be designed alongside RPO (Recovery Point Objective) and RTO (Recovery Time Objective) targets and validated through periodic recovery drills.

RPO answers **how much data loss the business can tolerate** during an incident. RTO answers **how long the service may be disrupted** before it must return to operation. Both targets depend on snapshot frequency, snapshot completion duration, repository accessibility, target cluster capacity, shard recovery time, data verification steps, and application cutover procedures.

Elasticsearch Snapshot and Restore creates data copies in an external repository outside the cluster. Snapshots can be taken while the cluster remains active and are stored incrementally, yet they do not replace restore testing. A cluster with thousands of successful snapshots can still fail to meet RTO if the repository is unreachable, versions are incompatible, templates are missing, node configurations are absent, or the team has never executed a cutover.

## 1. RPO and RTO in Elasticsearch systems

### 1.1. RPO: limit on data loss

RPO is the maximum time span of data an organization tolerates losing when restoring to a pre-incident point. For example, a 15-minute RPO means that after recovery, data may lack the most recent changes, yet the data loss window must stay within 15 minutes per the agreed measurement method.

RPO is not synonymous with snapshot schedule interval. Configuring SLM to run every 15 minutes does not automatically guarantee an exact 15-minute RPO. Snapshots have start and end times; each shard is captured at some point during that window. Moreover, snapshots can fail, complete slowly, be marked partial, or remain unverified as restorable. Measure the latest actual data point present in the most recent successful snapshot.

If data is written concurrently across multiple business-related indices, capture timestamps of individual shards may differ. A single snapshot does not represent a single cluster-wide transaction point. When cross-index consistency is required, use application checkpoints, pause writes during an appropriate capture window, or design an event-log/outbox replay mechanism after restore.

### 1.2. RTO: limit on service disruption

RTO is the maximum elapsed time from an agreed incident start milestone until the service once again meets operational criteria. With Elasticsearch, do not treat the moment the `_restore` API returns as the end of RTO.

A recovery workflow typically includes:

1. Incident detection, scope confirmation, and DR activation decision.
2. Provisioning or verifying the target cluster, nodes, storage capacity, and version.
3. Connecting the repository, inspecting snapshots, and checking access permissions.
4. Restoring data, waiting for primary shard recovery and replica allocation.
5. Restoring or verifying required templates, aliases, pipelines, ILM, and feature states.
6. Verifying data, access permissions, critical queries, and write flows.
7. Switching applications, DNS, load balancers, or endpoints to the recovery cluster.
8. Post-cutover monitoring and confirming service stability.

RTO should end when selected business flows operate properly, data meets verification criteria, and operations accepts reopening traffic. Measuring shard recovery time alone understates true RTO.

### 1.3. Target example

Suppose an orders system sets a 10-minute RPO and a 60-minute RTO:

| Metric | Target | Verification method |
| --- | --- | --- |
| RPO | Lose no more than 10 minutes of data | Compare latest watermark/event ID in recovered data against write source watermark at incident time |
| RTO | Restore service within 60 minutes | Measure from incident declaration until read/write verification and cutover finish |
| Snapshot | Successful snapshots more frequent than RPO limit | Track schedule, capture duration, status, and watermark; do not just check policy existence |
| Restore | Complete within remaining time budget | Measure cluster provisioning, restore, recovery, validation, and cutover separately |

These figures are examples only. Actual targets must be agreed upon by business, operations, and security owners based on the impact of data loss or downtime.

## 2. Snapshots are not replicas or data directory copies

Replicas help a cluster continue serving when a shard copy or node fails. However, accidental deletes, erroneous updates, application bugs, or corrupted data are recorded and propagated to replicas. Replicas serve availability; snapshots serve recovery to an earlier data state.

Snapshots are stored in a snapshot repository outside the cluster. Elasticsearch copies needed Lucene segments to the repository and reuses immutable segments across snapshots, so subsequent snapshots typically write only new data. Each snapshot can still be managed as a logically independent copy; deleting a snapshot via API removes only data no longer referenced by other snapshots.

Never directly copy a running Elasticsearch node's data directory as a substitute for Snapshot and Restore. That approach does not guarantee consistency of shards, cluster state, or repository metadata. Always use the Snapshot API or supported Snapshot and Restore tools.

### 2.1. What does a snapshot contain?

A typical cluster snapshot can contain selected indices, data streams, and cluster state. Cluster state can include persistent cluster settings, index templates, ingest pipelines, ILM policies, and stored scripts. Snapshots can also include feature states, such as internal configuration data for Elasticsearch Security, Kibana, Fleet, or Watcher, depending on version and creation options.

Certain items require separate backups because they are not inside snapshots:

- Node configuration files such as `elasticsearch.yml`, JVM options, keystores, and logging configurations.
- External security config files, such as file realms and organization-managed certificate/key files.
- Snapshot repository registration details on the cluster.
- Transient cluster settings.
- Infrastructure configurations such as DNS, load balancers, firewalls, service accounts, secret managers, and deployment manifests.

Accordingly, a DR plan must back up both snapshots and deployment configurations as Infrastructure as Code or a secured config store. Do not assume restoring a snapshot automatically rebuilds servers and networks.

### 2.2. Feature states and system indices

In Elasticsearch 8 and newer, system indices and system data streams are backed up/restored via feature states. System indices cannot be arbitrarily restored like regular business indices. Use `GET _features` to view the feature states supported by the running version.

The `security` feature state can hold system data used for users, roles, and security settings stored in Elasticsearch. Restoring this feature state can overwrite current authentication system indices and invalidate active login credentials. Before restoring, prepare an appropriate break-glass method: out-of-band admin access, a temporary file-realm user on self-managed clusters, or API Console access per managed-environment capabilities.

### 2.3. Snapshots include only open indices

Snapshots back up only open indices. Closed indices are excluded from snapshots and cannot have their data recovered from a snapshot taken while closed. Before finalizing backup scope, identify any indices closed by ILM or operational actions and inspect snapshot contents to prevent data gaps.

## 3. Designing a snapshot repository for DR

The repository must reside outside the cluster being protected. You can use object storage such as S3, Azure Blob, or Google Cloud Storage, or a shared filesystem properly configured across all relevant nodes. The repository must provide consistency, concurrent access support, capacity, security, and durability aligned with recovery objectives.

### 3.1. Shared filesystem repository example

Example self-managed cluster using a filesystem repository. The path must be mounted with identical contents on eligible nodes and declared in `path.repo` on nodes requiring repository access:

```yaml
# elasticsearch.yml on relevant nodes
path.repo:
  - /mnt/es-snapshots
```

After applying node-level configuration per deployment procedures, register the repository:

```http
PUT _snapshot/dr_repository
{
  "type": "fs",
  "settings": {
    "location": "/mnt/es-snapshots/orders-prod",
    "compress": true
  }
}
```

The path must lie beneath one of the declared `path.repo` directories. This example illustrates only a shared filesystem; for object storage, install/configure the matching repository plugin, grant access via secure settings or workload identity, and follow deployment guidelines.

### 3.2. Never let multiple clusters write to one repository

A single repository must not be registered with write permissions by multiple clusters simultaneously. If both production and DR clusters need access to one repository, the primary cluster gets write permissions while the other registers the repository in read-only mode:

```http
PUT _snapshot/dr_repository
{
  "type": "fs",
  "settings": {
    "location": "/mnt/es-snapshots/orders-prod",
    "readonly": true
  }
}
```

Registering the repository on the DR cluster must use the same repository type and location while enabling `readonly: true`. This avoids multiple clusters modifying repository metadata simultaneously and reduces the risk of repository corruption.

### 3.3. Verifying the repository

After registration, Elasticsearch verifies the repository across relevant nodes. You can proactively call the verify API:

```http
POST _snapshot/dr_repository/_verify
```

This API checks that nodes can reach the repository. For S3-compatible storage or alternative storage systems, also verify consistency and behavior under concurrent multi-node access. The Repository Analysis API can run read/write operations to evaluate storage behavior and performance:

```http
POST _snapshot/dr_repository/_analyze
```

Run repository analysis in planned windows because the API generates read/write load. If repository corruption is suspected, stop all writes to the repository, switch it to read-only, and follow integrity verification guidance for your version. The `_verify_integrity` API can read large amounts of metadata/blobs and is marked experimental in current versions; do not treat it as a lightweight continuous health check.

### 3.4. Protecting the repository

- Use storage encryption at rest and TLS in transit.
- Grant least-privilege permissions for Elasticsearch nodes to read/write the exact bucket or path.
- Separate snapshot deletion permissions from snapshot creation permissions if your operating model allows.
- Enable versioning, object lock, or immutable retention at the storage layer when policies require anti-tampering/deletion protection.
- Monitor capacity, upload errors, throttling, request rates, and snapshot duration.
- Never delete or edit blob files inside the repository using standard filesystem/object storage tools.
- Document repository details, credential references, and access recovery steps in a security runbook.

## 4. Automating backups with Snapshot Lifecycle Management

Snapshot Lifecycle Management (SLM) creates scheduled snapshots and manages retention. An SLM policy requires a pre-registered repository. The schedule must be chosen from RPO and actual snapshot durations, while retention must last long enough to recover from late-detected errors.

### 4.1. Creating a frequent data snapshot policy

Example policy snapshotting order and customer indices every 10 minutes, retaining up to 7 days:

```http
PUT _slm/policy/orders-dr-10m
{
  "schedule": "10m",
  "name": "<orders-dr-{now/d}>",
  "repository": "dr_repository",
  "config": {
    "indices": ["orders-*", "customers-*"],
    "ignore_unavailable": false,
    "include_global_state": false,
    "partial": false
  },
  "retention": {
    "expire_after": "7d",
    "min_count": 4,
    "max_count": 1008
  }
}
```

On a 10-minute schedule, one week has at most 1,008 scheduled runs excluding manual executions. `min_count` keeps a minimum number of successful snapshots even after they exceed age limits; `max_count` caps retained successful snapshots. This is an example for one dataset and must be tuned for storage size, cost, and audit needs.

`partial: false` causes the snapshot to fail if one or more selected indices lack all primary shards. This prevents treating a shard-missing snapshot as a complete recovery point. If a workload needs partial snapshots to continue backing up available data, explicitly track `PARTIAL` status and exclude it from recovery points satisfying full-dataset RPO.

### 4.2. Backing up cluster state and feature states

You can create a separate policy to back up platform configuration and required indices with cluster state:

```http
PUT _slm/policy/platform-state-daily
{
  "schedule": "0 15 1 * * ?",
  "name": "<platform-state-{now/d}>",
  "repository": "dr_repository",
  "config": {
    "indices": "*",
    "ignore_unavailable": false,
    "include_global_state": true,
    "partial": false
  },
  "retention": {
    "expire_after": "90d",
    "min_count": 7,
    "max_count": 90
  }
}
```

When `include_global_state` is enabled for a snapshot, cluster state and applicable feature states can be included. Verify actual snapshot contents and feature states rather than relying solely on policy settings. If the organization wants to back up specific feature states separately, use `GET _features` and the `feature_states` field per current version documentation.

### 4.3. Monitoring SLM

Common APIs to check policies and SLM status:

```http
GET _slm/status
GET _slm/stats
GET _slm/policy/orders-dr-10m
GET _snapshot/dr_repository/*?verbose=false
```

To execute a policy immediately during a drill:

```http
POST _slm/policy/orders-dr-10m/_execute
```

SLM runs snapshots in the background. After a policy executes, inspect the specific snapshot, `SUCCESS`/`PARTIAL`/`FAILED` status, successful/failed shard lists, and completion time. Monitor SLM history and alert on consecutive policy failures or when no new successful snapshot completes within threshold windows.

Retention tasks run on a separate schedule from snapshot creation. Synchronize clocks across nodes so retention does not miscalculate snapshot age. Never set retention shorter than incident detection, investigation, and recovery approval timelines.

## 5. Calculating RPO from snapshots and data sources

### 5.1. Snapshot frequency is only one factor

To estimate RPO, review at least:

- Interval between scheduled snapshots.
- Actual snapshot duration from start to completion.
- Delay before the snapshot is confirmed `SUCCESS` and accessible.
- Time until data is durably written into Elasticsearch.
- Capture timestamps of individual shards.
- Replay capability from CDC, Kafka, transactional outboxes, or original data sources.

Because each shard is captured at a point within the snapshot start/end window, you cannot mechanically treat snapshot completion time as the data watermark. If the application tracks event sequences or checkpoints, store the latest checkpoint covered by the snapshot. That measures RPO far more reliably than comparing snapshot file timestamps alone.

### 5.2. Combining snapshots with event replay

If the RPO target is shorter than snapshots alone can satisfy, consider combining periodic snapshots with a replayable data source. For example, a snapshot restores the index up to checkpoint `orders-offset-890000`, and consumers then replay subsequent events from a durable log. Ensure replays are idempotent, properly ordered or versioned, and have an accurate checkpoint determination mechanism.

Timestamp-only replay is unsafe if events can arrive late, duplicate, or process out of order. Store committed source offsets, event IDs, or sequences in application metadata and reconcile against restored data.

### 5.3. RPO measurement example

Suppose a snapshot starts at 10:10 and finishes at 10:13. The system fails at 10:17. During the drill, the team determines the latest watermark present in recovered data is 10:12. The measured data loss window is roughly 5 minutes relative to the incident time.

If the RPO target is 10 minutes, this drill meets the target. However, repeat under heavy load, slow snapshots, recovering shards, and throttled repositories to find worst-case bounds. Passing RPO once does not prove every recovery will meet it.

## 6. Preparing the recovery cluster

RTO is frequently underestimated when only measuring the restore call. A DR cluster can take substantial time to provision, receive configurations, mount repositories, and recover replicas.

Before a drill, prepare:

- Target cluster on a version compatible with the snapshot and indices to restore.
- Sufficient disk, RAM, CPU, and network bandwidth for restored data plus replicas.
- Suitable node roles and topology; check allocation filtering or tier preferences that might block shards.
- Repository registered read-only on the DR cluster.
- Credentials, TLS certificates, keystores, and node configs sourced from secured stores.
- Required index templates for data streams, ingest pipelines, ILM policies, stored scripts, and aliases.
- Application access permissions, API keys, users, and roles needed for test flows.
- Endpoints, DNS, load balancers, and cutover/rollback procedures.
- Reference data sources to reconcile document counts, business totals, and source checkpoints.

When restoring a data stream, the target cluster needs a matching data stream index template. Without the template, the data stream may fail to roll over or create new backing indices properly.

### 6.1. Checking version compatibility

A snapshot can only be restored when snapshot version, target cluster version, and index creation versions are compatible. Never restore a snapshot onto an Elasticsearch version older than the version that created the snapshot. When planning DR for upgrades, inspect official compatibility tables and drill recovery paths for the exact source/target versions.

Do not assume snapshots serve as an arbitrary post-upgrade rollback tool. If returning to an older version is needed, retain a suitable pre-upgrade snapshot and a target cluster on that matching version, confirming the repository remains accessible.

### 6.2. Cluster state and node configuration

When restoring into an existing cluster, explicitly decide whether to restore cluster state. `include_global_state: true` can replace persistent cluster settings, composable index templates, ingest pipelines, and ILM policies on the target cluster; legacy templates follow separate merge rules. This can alter the configuration of a running DR cluster.

For business data recovery drills on a pre-configured DR cluster, typically use `include_global_state: false`, restore only needed indices, and apply configurations through IaC pipelines. Restore global state only when the scenario requires it and the team understands its impact on existing settings.

## 7. Safe restore procedure

### 7.1. Listing snapshots and confirming the recovery point

On the recovery cluster, confirm the repository is registered and snapshots are readable:

```http
GET _snapshot
GET _snapshot/dr_repository/*?verbose=true
```

Inspect snapshot name, status, start/end timestamps, included indices/data streams, shard failures, feature states, and checkpoint metadata. Select the latest `SUCCESS` snapshot covering the required data scope. If a snapshot is `PARTIAL`, identify the exact missing shards and determine whether an alternative recovery source exists.

### 7.2. Restoring to a new name for testing

During drills, prefer restoring to a new name to preserve existing data on the target cluster. Example:

```http
POST _snapshot/dr_repository/orders-dr-snapshot/_restore?wait_for_completion=true
{
  "indices": "orders-*,customers-*",
  "ignore_unavailable": false,
  "include_global_state": false,
  "include_aliases": false,
  "partial": false,
  "rename_pattern": "(.+)",
  "rename_replacement": "drill-$1"
}
```

This request illustrates restoring selected indices with prefix `drill-`. If the snapshot contains data streams, renaming a data stream also renames its backing indices. Check target names to prevent collisions; if multiple renamed targets collide, the restore fails. For renamed data streams, an index template matching the new name pattern is needed so the stream continues rolling over and creating backing indices. Because `include_aliases` is `false`, aliases in the snapshot are not restored; recreate required aliases after validating the target indices.

### 7.3. Restoring in place during a real incident

Restoring directly onto existing index names requires tight control. Elasticsearch will not overwrite an open index. You may need to close the current index and ensure the target index's primary shard count matches the snapshot; in some situations, you must delete the target index before restoring.

If deleting an index, pause write streams that could auto-create the index during restore. Target only explicitly identified index names; avoid wildcard commands capable of deleting system indices or out-of-scope data. For data streams, handle both the data stream and its backing indices properly.

### 7.4. Restoring feature states

System indices are not restored like regular business indices. Use `feature_states` per API. Example recovering a specific feature state without restoring cluster state:

```http
POST _snapshot/dr_repository/platform-snapshot/_restore
{
  "indices": "-*",
  "include_global_state": false,
  "feature_states": ["kibana"]
}
```

This example illustrates syntax only and must be adapted to feature states supported by your actual version. For `security`, prepare break-glass access first because existing authentication data may be overwritten.

## 8. Monitoring the recovery process

Restore uses shard recovery. After primary shards recover, replicas are built and allocated across eligible nodes. The cluster may stay `yellow` while replicas finish; final status must be evaluated against the system's topology and readiness criteria.

Useful APIs:

```http
GET _cluster/health?pretty
GET _cat/recovery?v&active_only=true
GET _cat/shards?v
GET _cluster/pending_tasks
GET _nodes/stats/fs,process,jvm
```

Monitor:

- Number of primary/replica shards initializing, recovering, started, or unassigned.
- Recovery completion percentage and data transfer rates.
- Free disk space, I/O latency, CPU, heap/GC, and network throughput.
- Allocation errors, shard failures, and pending cluster tasks.
- Node restarts, repository throttling, or storage authentication errors.

If a shard stays unassigned, use allocation explain to diagnose why:

```http
POST _cluster/allocation/explain
{
  "index": "drill-orders-2026.11",
  "shard": 0,
  "primary": true
}
```

Example index/shard values must be replaced with the actual unassigned shard. Causes may include low disk space, allocation filtering, tier preferences, shard limits, missing node roles, or failed snapshot recovery.

Restore API completion does not mean the service is ready. Verify zero failed shards in responses, cluster health, aliases, templates, access permissions, and business queries before cutover.

## 9. Verifying data after restore

A passing drill must prove recovered data is accurate and usable by the application. Do not merely check the number of started shards.

### 9.1. Checking index structure

Inspect indices, mappings, settings, aliases, and data streams:

```http
GET _cat/indices/drill-*?v
GET drill-orders-*/_mapping
GET drill-orders-*/_settings
GET _alias
GET _data_stream/*
```

Compare critical fields, analyzers, normalizers, routing, shard counts, replica settings, index lifecycles, and alias write indices. For data streams, verify backing indices and rollover templates. If restored with `include_aliases: false`, confirm aliases have been recreated and point to the right indices or data streams before switching applications.

### 9.2. Checking business integrity

Choose repeatable checks:

- Compare document counts by date, tenant, or status against original data sources.
- Check min/max timestamps and latest source offsets/watermarks.
- Compare revenue totals, order counts, customer counts, or key aggregations.
- Fetch a set of known IDs and verify required fields and valid versions/sequences.
- Check whether documents deleted or updated near the snapshot window show the expected state.
- Run critical queries with filters, sorts, aggregations, and pagination matching the application.

Never rely on `_count` alone to conclude all data is correct. Two indices with identical document counts can still differ in content or lack critical documents. Validate across multiple dimensions using an independent reference dataset.

### 9.3. Checking permissions and application flows

Run smoke tests using a service account equivalent to the application:

1. Read authorized indices.
2. Confirm access to out-of-scope indices is denied.
3. Run business queries and check response shapes.
4. Perform test writes into a test index or separate namespace.
5. Verify ingest pipelines, alias write targets, and refresh/read-after-write behavior per requirements.
6. Confirm dashboards, alerts, monitoring, and log shippers work.

Do not use a `superuser` account to prove application permissions were restored properly. Test both positive and negative cases to detect overly broad permissions.

## 10. Designing an RPO/RTO drill

A drill should have a scenario, facilitator, pass/fail criteria, and evidence. Do not simply run a restore command and declare success.

### 10.1. Drill scenarios

| Scenario | Objective | Success criteria |
| --- | --- | --- |
| Accidental index deletion | Recover specific data | Restore exact index, verify data and aliases, meet RPO/RTO |
| Erroneous data overwrite | Return to pre-error state | Select right snapshot, reconcile documents, and identify events needing replay |
| Loss of a node or shard copy | Distinguish HA from DR | Cluster self-heals via replicas; do not restore snapshots while valid shard copies exist |
| Loss of entire cluster | Recover onto a new cluster | Provision, register repository, restore data/feature states, and cut over within RTO |
| Unreachable repository | Test storage dependency | Detect failure, alert accurately, execute fallback repository/credential plan |
| Partial or failed snapshot | Test recovery point selection | Never mark a shard-missing snapshot as complete; pick another recovery point or replay source |
| Failed upgrade | Test rollback path | Restore snapshot compatible with target cluster version and pre-upgrade config |

### 10.2. Pre-drill preparation

- Choose an isolated environment sized close to the protected cluster.
- Lock down RPO, RTO, index scope, feature states, and data criteria.
- Pick a specific snapshot and record its state, timestamp, and watermark.
- Confirm read-only repository, access permissions, and compatible versions.
- Prepare templates, secrets, certificates, endpoints, and deployment manifests.
- Generate a set of reference IDs and aggregations from an independent source.
- Assign facilitator, executor, business verifier, and timekeeper.
- Prepare a halt plan in case actions could impact production.

### 10.3. Timing each phase

Record start/end timestamps for every step:

| Phase | Milestone to record |
| --- | --- |
| Detection/declare | Incident confirmed and DR activated |
| Provisioning | Target cluster ready to accept restore |
| Repository access | Repository registered and snapshots listed |
| Restore | Restore request starts and primary shard recovery completes |
| Replica recovery | Cluster reaches shard state per chosen criteria |
| Validation | Structure, data, permission, and query checks complete |
| Cutover | Application switches endpoints and production-like smoke test passes |
| Stable | System passes post-cutover stability monitoring window |

Total RTO is the duration from the agreed incident milestone to service restored. Record each phase separately to pinpoint whether bottlenecks lie in provisioning, repository, shard recovery, validation, or cutover.

### 10.4. Example result report

Suppose a drill measured:

| Phase | Duration |
| --- | ---: |
| Incident confirmation and DR decision | 4 minutes |
| Target cluster provisioning | 9 minutes |
| Repository connection and snapshot selection | 3 minutes |
| Primary shard restore | 18 minutes |
| Replica recovery | 5 minutes |
| Validation and smoke tests | 6 minutes |
| Cutover and stability confirmation | 4 minutes |
| **Total** | **49 minutes** |

If the RTO target is 60 minutes, this drill passes with an 11-minute buffer. Still, repeat under varying loads and data volumes; do not treat one best-case result as a guarantee for all scenarios.

## 11. Sample recovery runbook

A runbook should contain full commands, owners, stop criteria, and rollback paths. The sequence below illustrates recovering order data into a DR cluster.

### Step 1: Confirm incident and scope

Record incident timestamp, affected indices/data streams, write sources, acceptable data loss, and DR approver. Determine whether this is a shard/node failure with surviving replicas or an incident requiring snapshot restore.

### Step 2: Select recovery point

Inspect SLM, snapshot status, index scope, feature states, capture time, and watermark. Never select a `PARTIAL` snapshot if missing shards lie within mandatory scope without a data compensation plan.

### Step 3: Prepare target cluster

Confirm version compatibility, node roles, disk capacity, networking, security, templates, and endpoints. If recovering to a new cluster, deploy node configurations from approved IaC sources.

### Step 4: Register repository read-only

Register the repository on the DR cluster with `readonly: true`, then call `_verify`. Never allow the DR cluster to write into a production repository actively used by the primary cluster.

### Step 5: Restore data

Prefer restoring to a dedicated prefix during drills. In real incidents, choose in-place restore or restoring to new indices per an approved cutover plan. Always specify exact indices/data streams to recover.

### Step 6: Monitor recovery

Check restore responses, shard failures, `_cat/recovery`, `_cat/shards`, cluster health, and allocation explain. Record primary recovery time and replica recovery time separately.

### Step 7: Restore application configurations

Apply required templates, pipelines, ILM, aliases, credentials, and role mappings. If restoring global state or the security feature state, follow separate procedures to avoid overwriting live configs or losing access.

### Step 8: Verify data and permissions

Run counts, aggregations, ID checks, watermarks, business queries, positive/negative authorization tests, and test writes to a test namespace.

### Step 9: Replay post-snapshot data

If event-log sources allow, replay events from the saved checkpoint. Ensure operations are idempotent, check for duplicates, and verify the latest watermark after replay.

### Step 10: Cutover

Switch application endpoints, DNS, or load balancers per procedure. Monitor connection errors, rejected requests, latency, shard states, and security logs. Retain a rollback option to the old endpoint if conditions allow.

### Step 11: Confirm and close incident

Business owners confirm data, operations confirms cluster stability, and security confirms access permissions. Record actual RPO/RTO, snapshot used, discrepancies, and follow-up actions.

## 12. Common recovery failures

### Repository unreachable on the DR cluster

Check storage permissions, networking, TLS, credentials, `path.repo` for filesystem repositories, and read-only status. For shared repositories, confirm the DR cluster did not register write access alongside the production cluster.

### Restore reports index already exists

An open index with the same name blocks restore. In drills, use `rename_pattern`/`rename_replacement`. In real incidents, pause relevant write streams and close/delete only specific indices after confirming the recovery plan.

### Data stream fails to operate after restore

Check for a matching index template with `data_stream`, restored backing indices, and correct alias/data stream names. Restoring an individual backing index does not automatically attach it to an existing data stream.

### Missing snapshot or shards

Inspect snapshot state and shard failures. If a snapshot is partial, shards absent from the snapshot cannot have their data reconstructed by restore alone; they may be created empty during a partial restore. Find another snapshot, surviving replicas/source systems, or event replay to compensate.

### Version incompatibility

Compare snapshot version, target cluster version, and index creation versions. Never restore a snapshot onto an Elasticsearch version older than the version that created the snapshot. Provision a target cluster on the right version or follow supported upgrade/migration procedures.

### Restoring security feature state causes loss of access

The Security feature state can overwrite authentication system indices. Use prepared break-glass access, follow version-specific feature-state restore guidance, and verify accounts/roles post-restore. Never attempt this for the first time in production.

### RTO exceeds target despite successful snapshots

Analyze each phase: provisioning, storage throughput, shard recovery, replica allocation, validation, and cutover. Increasing snapshot frequency will not fix RTO if the bottleneck is an under-resourced target cluster or slow manual runbooks.

## 13. Improving after every drill

After each drill, publish a variance report comparing targets with actual results. For RPO, examine snapshot duration, watermarks, indexing lag, and replay capability. For RTO, examine provisioning, restore, recovery, validation, and cutover durations.

Prioritize improvements with measurable impact:

- Increase snapshot frequency or add event replay if RPO falls short.
- Increase repository/network throughput or maintain a warmer DR cluster if restores take too long.
- Pre-provision templates, pipelines, roles, certificates, and endpoints to cut manual steps.
- Eliminate unnecessary shards and size shards appropriately for efficient recovery.
- Automate data checks, smoke tests, and per-phase timing capture.
- Alert on failed snapshots, stopped SLM policies, unreachable repositories, and missing recent recovery points.
- Separate snapshot creation/deletion privileges and keep immutable copies to guard against tampering.
- Update runbooks after major changes to versions, topology, mappings, data streams, or storage.

Drills should run on a cadence determined by risk and organizational policy, and repeat after changes impacting backup/restore. A drill is complete only when evidence proves data accuracy, service operation, measured RPO/RTO, and identified issues have assigned owners.

## 14. Implementation and drill checklist

- [ ] RPO and RTO are approved by business owners with concrete measurement methods.
- [ ] Snapshot repository resides outside the cluster with proper durability, capacity, and permissions.
- [ ] Repository is verified on required nodes; storage compatibility is checked periodically.
- [ ] Only one cluster has write permission on shared repositories; DR cluster registers read-only.
- [ ] SLM policies have clear schedules, retention, index scopes, and partial-snapshot handling.
- [ ] A recent successful snapshot exists within the RPO limit with alerts on policy failures.
- [ ] Snapshots include required indices/data streams, cluster state, and feature states.
- [ ] Node configs, security files, certificates, secrets, and infrastructure are backed up separately.
- [ ] A DR cluster exists with a compatible version, sufficient disk/CPU/RAM, and network throughput.
- [ ] Runbooks clearly specify prefix restore, in-place restore, data streams, and security feature state.
- [ ] Source checkpoint/event replay is available if snapshots cannot meet required RPO.
- [ ] Business data, access permissions, aliases, templates, pipelines, and write flows are checked.
- [ ] At least one index-loss scenario and one cluster-loss scenario have been drilled per risk level.
- [ ] Provisioning, restore, shard recovery, validation, and cutover times have been measured.
- [ ] Drill results are compared against RPO/RTO with evidence and action owners.

## References

- [Elastic Docs: Snapshot and restore](https://www.elastic.co/docs/deploy-manage/tools/snapshot-and-restore)
- [Elastic Docs: Create, monitor and delete snapshots](https://www.elastic.co/docs/deploy-manage/tools/snapshot-and-restore/create-snapshots)
- [Elastic Docs: Restore a snapshot](https://www.elastic.co/docs/deploy-manage/tools/snapshot-and-restore/restore-snapshot)
- [Elastic Docs: Register a snapshot repository](https://www.elastic.co/docs/deploy-manage/tools/snapshot-and-restore/register-repository)
- [Elastic API: Snapshot repository verification](https://www.elastic.co/docs/api/elasticsearch/operation/operation-snapshot-verify-repository)
- [Elastic API: Snapshot repository analysis](https://www.elastic.co/docs/api/elasticsearch/operation/operation-snapshot-repository-analyze)

A DR strategy is only trustworthy when snapshots are readable, restored data is verified, and the entire service returns to operation within committed limits. Use RPO/RTO as measurement criteria for every drill, then improve snapshot schedules, repositories, target cluster capacity, and runbooks based on actual results.
