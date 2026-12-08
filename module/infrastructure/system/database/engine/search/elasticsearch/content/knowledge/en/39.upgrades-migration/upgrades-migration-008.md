# Recovery Planning When Direct Downgrade Is Not Possible

Elasticsearch does not support downgrading a cluster once an upgrade has started. Once a node runs the target version, the cluster may write metadata or data formats that older versions do not understand. Therefore, swapping old binaries back onto a data path already used by a newer version is not a supported rollback option.

A recovery plan must provision a new cluster at the pre-upgrade version, restore a snapshot created before that upgrade, and then catch up changes occurring after the snapshot from the original data source or event log. If no compatible snapshot remains, data must be rebuilt from external sources outside Elasticsearch or fixed forward on the new version; there is no in-place downgrade command that can safely restore an entire cluster.

## 1. Understanding Downgrade Limitations

During a rolling upgrade, a cluster can temporarily contain nodes on both old and new versions. That is a supported transitional state during the upgrade workflow. It is not a long-term operating mode and does not permit reverting upgraded nodes back to the old version.

Once the upgrade process begins:

- Never replace newer Elasticsearch binaries with older binaries on an upgraded node.
- Never rejoin an old-version node to a newer cluster to create a mixed-version cluster outside a rolling upgrade.
- Never start an older version against a data path opened and updated by a newer version.
- Never copy a node's data directory to an older cluster to attempt recovery.
- If the upgrade cannot finish, stand up an empty cluster at the pre-upgrade version and restore the pre-upgrade snapshot.

Elastic recommends creating a snapshot before starting an upgrade. Upgrade documentation also states that if an upgrade cannot complete, you must restore the snapshot taken prior to the upgrade. Snapshots are the supported cluster backup method; filesystem copies of data directories are not a supported backup/restore method.

## 2. Classifying Scenarios and Choosing a Recovery Path

Before taking action, determine how far the cluster progressed and what data changed after the recovery point.

| Scenario | Remediation Path |
| --- | --- |
| No nodes upgraded yet | Halt the change, keep the old cluster, and resolve the root cause before retrying |
| Mid rolling upgrade; some nodes already on new version | If possible, resolve the blocker and finish the upgrade properly; otherwise, stand up a new old-version cluster and restore the pre-upgrade snapshot |
| Entire cluster upgraded, but application fails | Prefer forward-fix if the bug can be safely fixed; if rollback is mandatory, create a new old-version cluster and restore a compatible snapshot |
| Pre-upgrade snapshot exists at same version as rollback cluster | Restore snapshot into a new cluster at that version; replay post-snapshot data |
| Only post-upgrade snapshots exist | Do not restore that snapshot into an older-version cluster; use source of truth, event logs, or logical data export |
| No suitable snapshot, but original data source exists | Stand up a new old-version cluster, recreate mappings/templates/pipelines, and reload data from source |
| No snapshot and Elasticsearch is the sole data copy | No full supported cluster rollback path exists; keep the new cluster for forward-fix or evaluate tested logical data export |

Do not decide to roll back solely because Kibana or one application endpoint fails. Isolate whether the failure lies in Elasticsearch, plugins, clients, mappings, saved objects, connectors, or deployment configuration. If a forward-fix restores service without risking data integrity, it usually incurs less data loss.

## 3. Which Snapshots Can Be Used for Rollback?

Snapshot version and index creation version are two independent conditions:

1. **Snapshot version:** a snapshot cannot be restored into an Elasticsearch version older than the version that created the snapshot.
2. **Index compatibility:** each index/data stream inside the snapshot must also be compatible with the target cluster version.

For example, a snapshot created by Elasticsearch 9.x cannot be restored into an 8.x cluster. Likewise, an index created in 9.x cannot be restored into 8.x even if contained in a snapshot. A pre-upgrade snapshot from 8.19 to 9.x, taken while the source still ran 8.19, can serve as a recovery point for an equivalent 8.19 cluster, provided every index in the snapshot is target-compatible.

Elastic's compatibility matrix evolves by release. In documentation referenced for Elasticsearch 9.5.7, indices created in 8.0–8.19 can restore into 8.3–8.19 or 9.0–9.5.7 clusters; indices created in 9.0–9.5.7 restore only into 9.0–9.5.7. This is the index matrix—it does not override snapshot version rules and does not guarantee all Elastic Stack apps can read every restored feature dataset.

Before selecting a snapshot, verify:

- The snapshot was taken before the first node began upgrading.
- Snapshot state is `SUCCESS`, not partial or missing critical shards.
- Snapshot version is compatible with the recovery cluster version.
- Critical indices have creation versions compatible with the target.
- The snapshot contains necessary business data, data streams, aliases, and feature states.
- The recovery cluster has repository access and can read the snapshot.
- Target capacity is sufficient to restore and handle workload post-recovery.

A snapshot does not represent the entire cluster at a single atomic instant: each snapshot has a start/end window, and each shard is captured at a point within that window. If strict cross-index business consistency is needed, stop or drain writers for the final snapshot, or maintain an event log/checkpoint to reconcile changes.

## 4. What Snapshots Include and Exclude

By default, snapshots can contain cluster state, regular indices, regular data streams, aliases, and included feature states. Cluster state can hold persistent cluster settings, index templates, ingest pipelines, ILM policies, and stored scripts.

Snapshots do not contain everything needed to rebuild a full deployment. Save or reconfigure these items via infrastructure workflows:

| Component | Recovery Handling |
| --- | --- |
| Regular indices/data streams | Restore from compatible snapshot or reload from source |
| Index templates, ingest pipelines, ILM, stored scripts | Restore cluster state if appropriate or reapply from managed configs |
| Kibana saved objects, Fleet, Watcher, and feature data | Restore corresponding feature states; verify exact feature version compatibility |
| Elasticsearch security system indices | Restore `security` feature state if needed; prepare emergency access since auth data may be overwritten |
| Node configuration (`elasticsearch.yml`) | Redeploy via configuration management/IaC |
| Keystore, secure settings, TLS certificates, file realm | Reinstall from secret manager/secure backup |
| Snapshot repository registration | Re-register on the new cluster |
| Transient cluster settings | Reapply after restore if needed |
| Plugins and custom extensions | Install exact builds compatible with target version |
| Deployment topology, node roles, disk, JVM, and network | Recreate via infrastructure/IaC; not stored inside snapshots |

Since Elasticsearch 8.0, feature states are the supported way to back up/restore system indices and system data streams. Never restore a system index directly like a regular index. If Kibana, security, Fleet, or Watcher states are required, identify relevant feature states and restore matching exact feature versions.

## 5. Preparing Before an Incident Occurs

A rollback plan is only useful when dependencies are validated ahead of time.

### 5.1. Maintaining Recovery Points

- Configure Snapshot Lifecycle Management (SLM) or snapshot schedules matching your RPO.
- Store snapshots in an external repository with explicit retention policies.
- Include both cluster state and necessary feature states in the recovery plan.
- Monitor snapshot failures, shard failures, repository capacity, and age of the latest successful snapshot.
- Test restores periodically on a separate cluster rather than checking only that snapshot names appear in lists.
- Record Elasticsearch, Kibana, plugin, and application config versions alongside change records.

Snapshots do not back up node configuration files, security configuration files, or repository registrations. Keep these in IaC/secret managers so a new cluster can be stood up without guesswork.

### 5.2. Keeping Data Sources Replayable

If Elasticsearch is a read model, keep the source of truth outside Elasticsearch. If data streams via Kafka/CDC, retain event logs long enough to replay after a snapshot. Each event should carry an event ID, aggregate ID, sequence/version, and schema version so consumers process idempotently.

Do not rely on an older-version cluster pulling data back from a newer-version cluster via the Reindex API during a major-version rollback. Reindex-from-remote does not support forward compatibility across major versions—for example, you cannot reindex from a 7.x cluster into a 6.x cluster. For data held on a newer cluster, safer options are reading from the source of truth or exporting logical data via a tested application/intermediate format and ingesting into the old cluster.

### 5.3. Recording Essential Information

Store:

- Pre- and post-upgrade Elasticsearch/Kibana versions.
- Snapshot repository, snapshot name, timestamp, status, and feature states.
- Critical indices/data streams, index creation versions, aliases, and templates.
- Plugins, custom analyzers, ingest pipelines, ILM policies, transforms, and ML jobs.
- Endpoints, DNS/load balancers, TLS, authentication, and client compatibility.
- Source checkpoints, broker offsets, event watermarks, and replay steps.
- RPO, RTO, approving owners, and cutover order.

## 6. Standard Rollback Procedure: Provision Old Cluster and Restore Snapshot

This is the recommended procedure when a pre-upgrade snapshot exists and is compatible with the recovery version.

### Step 1: Declare Incident and Preserve Evidence

Assign an incident commander and an Elasticsearch owner. Record versions, cluster UUID, health, node list, application errors, logs, upgrade timestamp, and actions taken. Do not delete the new cluster's data paths or snapshot repositories during investigation.

### Step 2: Prevent Further Data Divergence

Pause or redirect ingest per plan. If the original data source remains active, retain post-snapshot events/CDC for replay. Record the last processed watermark. If no replay source exists, quantify the data loss window before approving rollback.

Do not delete or overwrite the new cluster before confirming the recovery point and recovery decision. Keep the new cluster intact for diagnostics or data export if needed.

### Step 3: Verify the Snapshot

Inspect the repository and snapshot details:

```http
GET _snapshot
GET _snapshot/rollback_repo/pre_upgrade_2026-11-29?verbose=true
```

`rollback_repo` and the snapshot name are illustrative. Verify version, state, start/end times, indices, data streams, feature states, and shard failures. If created with `partial: true`, inspect missing shards; never treat a partial snapshot as a complete recovery point for that data.

### Step 4: Provision an Empty Cluster at the Pre-Upgrade Version

Create a new cluster running the exact Elasticsearch version that took the pre-upgrade snapshot—or another target version only if compatibility docs confirm the snapshot and all indices are compatible. For rollbacks, using the exact pre-upgrade patch version is typically easiest to control.

Restore topology, node roles, capacity, networking, TLS, keystores, and compatible plugins from IaC. The target cluster needs enough capacity to restore and serve workload; topology need not be identical to the old cluster, as long as operational requirements are met.

Never reuse the upgraded cluster's data paths. Never launch old binaries against the new cluster's data directories.

### Step 5: Register the Snapshot Repository on the New Cluster

Repository registrations are not inside snapshots. Re-register the repository using settings matching the storage provider. If the source cluster still holds write access to the repository, register the repository on the recovery cluster with `readonly: true` to prevent two clusters writing to one repository.

Example for a filesystem repository on a self-managed cluster:

```http
PUT _snapshot/rollback_repo
{
  "type": "fs",
  "settings": {
    "location": "/mnt/es-snapshots",
    "readonly": true
  }
}
```

The path must be listed in `path.repo` and mounted consistently across required nodes. For S3, GCS, Azure, or Cloud-managed repositories, use configs and credentials matching your deployment type; do not copy filesystem examples into Cloud environments.

On Elastic Cloud Hosted, the default `found-snapshots` repository only restores to deployments within the same organization and region; cross-region/org moves require a custom repository per platform guidelines. ECK requires separate snapshot repository configuration. Cloud Hosted, ECE, ECK, and Serverless have different deployment workflows than self-managed; use platform operations rather than self-managed node-stop/config-copy steps.

### Step 6: Select Restore Scope

Two main approaches exist:

**Selective business data restore:** suitable when the new cluster already has IaC-managed configuration or only certain indices/data streams need recovery.

```http
POST _snapshot/rollback_repo/pre_upgrade_2026-11-29/_restore?wait_for_completion=true
{
  "indices": "orders-*,products-*,customers-*",
  "include_global_state": false,
  "include_aliases": true
}
```

**Full cluster restore:** use only when intentionally restoring both cluster state and feature states onto a new, empty, compatible cluster. The snapshot must include the required cluster state and feature states.

```http
POST _snapshot/rollback_repo/pre_upgrade_2026-11-29/_restore?wait_for_completion=true
{
  "indices": "*",
  "include_global_state": true
}
```

Never pass `include_global_state: true` casually onto a cluster holding configurations you want to keep. Restoring global state replaces persistent settings, non-legacy index templates, ingest pipelines, and ILM policies on the target with snapshot contents; legacy templates merge by name. Restoring feature states may also close and overwrite corresponding system indices.

If restoring the `security` feature state, current authentication data may be overwritten. Prepare emergency access—such as a temporary file-realm user with required privileges on self-managed/ECK, or ensure API Console access on Elastic Cloud Hosted/ECE—before executing.

### Step 7: Restore Non-Snapshot Configurations

Cross-check items excluded from snapshots and reapply them:

- `elasticsearch.yml`, node roles, discovery, network, and paths.
- Keystores, secure settings, TLS certificates, and file realms.
- Matching versions of plugins and extensions.
- Repository registrations and credentials.
- Monitoring, alert destinations, proxies, and load balancers.
- Client/application secrets and endpoints for the new cluster.

If restoring only user indices with `include_global_state: false`, recreate required index templates, component templates, ingest pipelines, ILM policies, stored scripts, and aliases from managed configs.

### Step 8: Monitor the Restore Process

Restores rely on shard recovery. While primary shards recover, the cluster may appear `yellow`; once replicas allocate, it typically turns `green` if topology permits.

```http
GET _cluster/health
GET _cat/recovery?v&active_only=true
GET _cat/shards?v&h=index,shard,prirep,state,node,unassigned.reason&s=state
GET _cluster/pending_tasks
```

If shards fail to allocate, use Allocation Explain to find the reason. Never open traffic just because the restore API returned; confirm primary shards, mappings, aliases, and critical data are ready.

## 7. Catching Up Data Written After the Snapshot

The pre-upgrade snapshot is a recovery point. Writes made after the snapshot timestamp do not automatically appear in the recovered cluster.

### 7.1. When an External Source of Truth Exists

Rebuild the read model from the owning database/service using Logstash, application clients, CDC pipelines, or batch exports. This is usually the best option when post-upgrade snapshots are incompatible with the old cluster.

Procedure:

1. Identify the watermark or transaction/log position at snapshot time.
2. Load current state from the source of truth into the recovered index.
3. Replay post-watermark events in proper order.
4. Use event IDs and `source_version` to prevent duplicate/stale writes.
5. Reconcile document counts, versions, aggregates, and business records.

If the source of truth holds complete current state, backfill latest state and replay versioned events so updates cannot regress. If event history is required, replay from the event log rather than snapshotting current state alone.

### 7.2. When Only the New-Version Cluster Remains

Never restore a snapshot taken on a newer version into an older cluster. Never assume the Reindex API from a new cluster to an old cluster works backward across major versions.

If logical data in the new cluster is the sole remaining copy, evaluate an application-level export/import pipeline:

- Read `_source` via Search/Scroll/PIT or a compatible export tool.
- Transform fields/mappings/analyzers unsupported by the older version.
- Create new indices and mappings on the old cluster.
- Ingest via the Bulk API with retries and per-item checks.
- Reconcile document counts, checksums/samples, and business queries.

This is a tested data migration project, not a snapshot rollback. It does not automatically restore cluster state, feature states, Kibana saved objects, security configs, ingest pipelines, ILM, or internal metadata. If safe export/import is infeasible, keeping the new cluster and forward-fixing is more practical.

### 7.3. When Neither Event Logs Nor Source of Truth Exist

Changes after the snapshot may be lost when reverting to that snapshot. Quantify the data gap, identify impacted business flows, and obtain incident-process sign-off before cutover. Never declare rollback successful without reconciling potential data loss.

## 8. Recovering Kibana and Elastic Feature States

Elasticsearch may restore an older index while Kibana or corresponding features still fail to start. Elasticsearch compatibility does not guarantee every Elastic Stack application accepts internal data from another version.

When rolling back to the exact pre-upgrade version, restore Kibana/feature states from the immediate pre-upgrade snapshot. If a snapshot came from a much older version and the goal is moving forward to a newer version, follow Elastic's intermediate upgrade and saved object migration procedures; never use forward migration procedures as a rollback.

Check feature states inside the snapshot:

```http
GET _features
GET _snapshot/rollback_repo/pre_upgrade_2026-11-29?verbose=true
```

To restore specific feature states independently, use `feature_states` and exclude regular indices if you do not want them restored:

```http
POST _snapshot/rollback_repo/pre_upgrade_2026-11-29/_restore
{
  "indices": "-*",
  "include_global_state": false,
  "feature_states": ["kibana", "security"]
}
```

This feature state list is illustrative. Inspect snapshot metadata and feature dependencies before selecting; a UI like Fleet may require multiple related feature states. Restoring `security` overwrites authentication system indices, so prepare emergency access beforehand.

## 9. Cutover to the Recovered Cluster

Shift traffic only after the recovered cluster passes data and application checks.

### 9.1. Technical Checks

- Cluster health and primary shards are in expected state.
- Critical indices/data streams exist with accurate mappings.
- Read/write aliases point to the right indices.
- Ingest pipelines, templates, ILM, and stored scripts are present.
- Security roles, API keys/service accounts, and TLS work.
- Kibana and feature states start at compatible versions.
- Snapshot repositories and backup schedules are reconfigured.

### 9.2. Business Checks

- Run search, index, update, and delete smoke tests on test data.
- Reconcile key IDs between source of truth and Elasticsearch.
- Verify total order counts, statuses, revenue, or business aggregates.
- Confirm event watermarks/CDC lag and DLQs.
- Run representative application queries and verify latency/error rates.

### 9.3. Shifting Traffic

Update endpoints via DNS, load balancers, service discovery, or application configs. Roll out by client group if possible. Keep the newer failed cluster read-only or isolated during observation so two clusters do not receive unsynchronized writes.

After cutover, watch connection errors, 401/403s, 429s, 5xxs, search latency, indexing failures, and freshness. Permit production writes on the recovered cluster only once ingest paths point consistently and no rogue writers hit the old cluster.

## 10. Rolling Back the Recovery Itself

The recovered cluster can encounter issues too. Before cutover, preserve the newer cluster and original snapshots for diagnostics. Once the recovered cluster accepts new writes, never flip endpoints back blindly; identify where post-cutover changes live and synchronize them first.

Safeguards:

- Keep the upgraded new cluster isolated without wiping data.
- Take a snapshot of the recovered cluster once verified stable.
- Keep event logs/CDC running or record explicit watermarks.
- Cut over incrementally with observation windows.
- Record old/new endpoints, switch timestamps, and operators.
- Delete old clusters or old snapshots only after the approved rollback window expires.

## 11. RPO and RTO for the Recovery Plan

RPO and RTO must be derived from real workloads and rehearsals, not assumed from snapshot duration alone.

- **RPO (Recovery Point Objective):** maximum acceptable data loss. If restoring solely from a pre-upgrade snapshot, minimum RPO spans from the data point in the snapshot to the incident/cutover time; snapshots have start/end windows and shards do not freeze at one exact instant.
- **RTO (Recovery Time Objective):** elapsed time from declaring an incident until service is verified running on the recovered cluster. Includes cluster provisioning, repository access, restore, feature-state recovery, replay, validation, and cutover.

Example: the latest snapshot finished at 01:00, and an incident hits at 03:30. Without event replay, data created in that interval may be lost. If source event logs remain available for replay, RPO shrinks, yet RTO grows by backfill and reconciliation time.

Time provisioning, restore, replay, validation, and cutover individually during rehearsals. Commit RTO using realistic p95 or worst-case rehearsal timings, not a single best-case run.

## 12. Example Timeline Plan

| Time | Action | Evidence to Save |
| --- | --- | --- |
| T-1 day | Confirm pre-upgrade snapshot, repository, feature states, and replay source | Snapshot metadata, versions, index list, event retention |
| T0 | Begin upgrade and log change ID | Cluster version, node upgrade status, logs |
| T+N | Detect issue that cannot be forward-fixed immediately | Incident ID, symptom, impact, evidence |
| T+N+10m | Stop or drain ingest per incident decision | Source watermark, broker offset, writer status |
| T+N+20m | Provision new cluster at old version | Deployment ID, node roles, config version |
| T+N+30m | Register read-only repository and verify snapshot | Repository response, snapshot state |
| T+N+40m | Restore required indices/feature states | Restore response, recovery status |
| T+N+60m | Replay events/backfill and reconcile | Event watermark, DLQ, mismatch report |
| T+N+90m | Smoke tests and traffic cutover | Test results, endpoint change, approver |
| Post-cutover | Monitor, take fresh snapshot, and close incident | SLOs, snapshot ID, post-incident actions |

Milestones are illustrative for planning. Actual timings depend on data volume, repository/network throughput, shard count, topology, and replay speed.

## 13. Mistakes to Avoid

| Mistake | Consequence | Solution |
| --- | --- | --- |
| Swapping old binaries onto new data path | Corruption or cluster fails to start; unsupported | Stand up a new old-version cluster and restore pre-upgrade snapshot |
| Restoring a 9.x snapshot into an 8.x cluster | Incompatible snapshot version | Use a pre-upgrade snapshot or rebuild from source |
| Checking snapshot state without checking index compatibility | Certain indices still fail restore | Check creation version of every index/data stream |
| Treating a partial snapshot as a full recovery point | Missing shards/documents | Inspect shard failures and capture a full snapshot whenever possible |
| Restoring `include_global_state: true` into an active cluster | Overwrites persistent settings, templates, pipelines, ILM, and feature states | Use an empty cluster or restore selectively |
| Ignoring feature states | Loss of Kibana, security, Fleet, or feature configs | Identify required feature states and restore properly |
| Not preparing emergency access before restoring security state | Risk of losing login access | Prepare temporary access/console before restoring |
| Restoring snapshot without replaying new changes | Post-snapshot data loss | Replay from source of truth/event log and reconcile |
| Remote reindexing backward across major versions | Unsupported due to forward compatibility rules | Export logical data or ingest from external source |
| Copying node data directories as backups | No supported restore path | Use snapshot repositories |
| Cutting over before validation completes | Data/app bugs impact users | Enforce technical and business gates before cutover |

## 14. Recovery Rehearsal Checklist

- [ ] Pre-upgrade snapshot exists with state `SUCCESS`.
- [ ] Snapshot version verified compatible with rollback cluster.
- [ ] Creation versions checked for critical indices/data streams.
- [ ] Snapshot contains required cluster state and feature states.
- [ ] Repository can be mounted/registered read-only from the new cluster.
- [ ] IaC can stand up an empty old-version cluster with required node configs.
- [ ] Node configs, keystore, TLS, file realm, and plugins backed up separately.
- [ ] Lists of aliases, templates, pipelines, ILM, transforms, and scripts ready.
- [ ] Procedures ready for restoring security/Kibana feature states and temporary access.
- [ ] Source of truth or event log can replay post-snapshot data.
- [ ] Consumers enforce idempotency/version guards and handle duplicates.
- [ ] Data reconciliation and smoke tests exist prior to cutover.
- [ ] RPO/RTO measured in at least one rehearsal.
- [ ] Owners, approvers, incident commander, and communication plan assigned.
- [ ] Upgraded new cluster retained until recovery is verified.

## 15. Active Incident Checklist

- [ ] Record current version and status of each node.
- [ ] Confirm whether upgrade started and any node already ran the target version.
- [ ] Never attempt binary downgrade or reuse new data paths.
- [ ] Select pre-upgrade snapshot and verify compatibility.
- [ ] Determine whether post-snapshot writes can be replayed.
- [ ] Provision new old-version cluster, register repository, and restore chosen scope.
- [ ] Restore feature states, security, and non-snapshot configs.
- [ ] Monitor shard recovery and resolve unassigned shards.
- [ ] Replay data, reconcile, and run smoke tests.
- [ ] Shift traffic safely and monitor SLOs.
- [ ] Archive evidence, new snapshot, and post-incident action items.

## References

- [Elastic Docs: Prepare to upgrade Elasticsearch](https://www.elastic.co/docs/deploy-manage/upgrade/prepare-to-upgrade)
- [Elastic Docs: Upgrade Elasticsearch](https://www.elastic.co/docs/deploy-manage/upgrade/deployment-or-cluster/elasticsearch)
- [Elastic Docs: Snapshot and restore in Elasticsearch](https://www.elastic.co/docs/deploy-manage/tools/snapshot-and-restore)
- [Elastic Docs: Snapshot version and index compatibility](https://www.elastic.co/docs/deploy-manage/tools/snapshot-and-restore#snapshot-compatibility)
- [Elastic Docs: Restore a snapshot](https://www.elastic.co/docs/deploy-manage/tools/snapshot-and-restore/restore-snapshot)
- [Elastic Docs: Restore a snapshot to a different cluster](https://www.elastic.co/docs/deploy-manage/tools/snapshot-and-restore/restore-snapshot#restore-to-a-different-cluster)
- [Elastic Docs: Migrate your Elasticsearch data](https://www.elastic.co/docs/manage-data/migrate)
- [Elastic Docs: Migrate system indices](https://www.elastic.co/docs/manage-data/migrate/migrate-internal-indices)
- [Elastic Docs: Reindex from remote](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/reindex-indices#reindex-from-remote)
- [Elastic Docs: Troubleshoot upgrades](https://www.elastic.co/docs/troubleshoot/elasticsearch/troubleshooting-upgrades)

When direct downgrade is impossible, recovery must rely on a compatible fresh cluster and a verified recovery point. The pre-upgrade snapshot restores saved state; the source of truth or event log fills in post-snapshot changes. Shift traffic only when data, feature states, configurations, and application behavior are all verified.
