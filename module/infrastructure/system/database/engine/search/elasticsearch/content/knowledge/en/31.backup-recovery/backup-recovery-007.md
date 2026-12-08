# Snapshot Compatibility Matrix Across Versions

## 1. Why check compatibility before restoring?

A snapshot may be created successfully on a source cluster yet fail to restore as-is onto a target cluster. The cause usually lies in version differences between the snapshot, the indices contained in the snapshot, and the target Elasticsearch version.

For example, an Elasticsearch 7.17 cluster creates a snapshot containing two indices: `orders-2025` created on 7.17 and `audit-legacy` created on 6.8. Snapshot version 7.17 may be compatible with an 8.18 cluster, yet the 6.8 index may require archive functionality. Looking only at the snapshot version is not enough.

When planning a restore, inspect three layers:

1. **Snapshot version**: the Elasticsearch version that created the snapshot.
2. **Index creation version**: the version that created each index inside the snapshot.
3. **Feature-state compatibility**: compatibility of system data such as Kibana saved objects, Security, Fleet, and other feature states.

This lesson belongs to the **Backup and Recovery** chapter of the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module. The module teaches indexing, full-text search, mappings, analyzers, Query DSL, relevance scoring, aggregations, vector search, shard administration, query optimization, security, backup, and Java or Spring Data Elasticsearch integration. Mastering the compatibility matrix enables planning safe data recovery and migration across versions.

After this lesson, you will be able to read the snapshot compatibility matrix, distinguish snapshot version from index creation version, recognize archive indices and searchable snapshots, choose the right restore or reindex path, and plan data migrations across major versions.

## 2. Three compatibility layers to distinguish

| Layer | Question to answer | If incompatible |
|---|---|---|
| Snapshot version | Can the target cluster read a snapshot created by the source version? | Cannot restore a snapshot onto an Elasticsearch version older than the version that created the snapshot. |
| Index creation version | Can the target cluster open the index with its internal format and mapping? | Index restore may fail or only be accessible as an archive/searchable snapshot. |
| Feature-state compatibility | Can Kibana or another feature understand the restored system data? | Elasticsearch may restore successfully, yet the application may fail to start or use that data. |

These three layers are independent. A valid snapshot version does not guarantee all indices inside the snapshot are compatible. An index compatible at the Elasticsearch layer also does not guarantee Kibana saved objects or a feature's internal data can be used immediately.

When analyzing errors, determine which layer failed before choosing a remediation path.

## 3. Snapshot version compatibility rules

Basic rule: **you cannot restore a snapshot into an Elasticsearch version older than the version that created the snapshot**.

Examples:

| Snapshot created on | Target cluster | Result at snapshot version layer |
|---|---|---|
| 7.17.0 | 8.19.x | Possible, if indices and feature states are also compatible. |
| 8.18.0 | 9.5.7 | Possible, if indices and feature states are also compatible. |
| 9.2.0 | 9.5.7 | Possible, if indices and feature states are also compatible. |
| 9.5.7 | 9.2.0 | Not possible. |
| 8.19.0 | 8.18.0 | Not possible. |
| 8.18.0 | 8.19.0 | Possible, if indices are also compatible. |

This rule applies even across patch or minor versions within the same major version. Do not treat a snapshot created on a higher version as a downgrade mechanism.

If you need to roll back after a failed upgrade, restore a snapshot created before starting the upgrade onto a cluster running the older version. Never upgrade a cluster to a newer version and then attempt to restore a newer snapshot onto an older cluster.

## 4. How does index creation version affect restores?

Every index stores metadata recording the version that created it. This metadata reflects the index format and assumptions Elasticsearch uses when reading segments, mappings, and metadata.

An index created long ago may still exist in a cluster upgraded multiple times. The current cluster version does not alter an index's creation version.

Example:

```text
Current cluster: Elasticsearch 8.19
  orders-2026       created version: 8.19
  orders-2024       created version: 7.17
  audit-archive     created version: 6.8
```

When creating a snapshot on 8.19, the snapshot version is 8.19, yet each index retains its own creation version. Consequently, a single snapshot can contain both modern indices and legacy indices.

Before a major upgrade or moving snapshots to another cluster, build an index creation version inventory. Never infer creation version from index names, creation dates, or the current cluster version.

## 5. Index compatibility matrix during restore

The table below reflects the official matrix in Elastic documentation current at the time of writing, covering target version ranges up to Elasticsearch 9.5.7. Columns represent the target cluster version; rows represent the version that created the index.

| Index created in | Target 9.0.0–9.5.7 | Target 8.3–8.19 | Target 8.0–8.2 | Target 7.2–7.17 | Target 7.0–7.1 | Target 6.8 |
|---|---:|---:|---:|---:|---:|---:|
| 5.0–5.6 | ✓¹ | ✓¹ | ✗ | ✗ | ✗ | ✓ |
| 6.0–6.7 | ✓¹ | ✓¹ | ✗ | ✓ | ✓ | ✓ |
| 6.8 | ✓¹ | ✓¹ | ✗ | ✓ | ✗ | ✓ |
| 7.0–7.1 | ✓¹ ² | ✓ | ✓ | ✓ | ✓ | ✗ |
| 7.2–7.17 | ✓¹ ² | ✓ | ✓ | ✓ | ✗ | ✗ |
| 8.0–8.19 | ✓ | ✓ | ✓ | ✗ | ✗ | ✗ |
| 9.0.0–9.5.7 | ✓ | ✗ | ✗ | ✗ | ✗ | ✗ |

Legend:

- **✓**: can be restored as a regular index.
- **✓¹**: supported via **archive indices**; legacy indices are read-only.
- **✓¹ ²**: supported via archive indices or **searchable snapshots**.
- **✗**: incompatible with the target cluster in this matrix.

The matrix changes as Elastic releases new versions. Before executing a production restore, verify the Snapshot compatibility documentation for the exact target version running.

## 6. How to read the matrix: practical examples

**Example A — 8.18 index restored into 9.5.7**

Row `8.0–8.19`, column `9.0.0–9.5.7` is ✓. The index can be restored as a regular index if the snapshot version and other restore conditions are valid.

**Example B — 6.8 index restored into 8.18**

Row `6.8`, column `8.3–8.19` is ✓¹. Archive functionality is required. Attempting to restore as a regular index may fail.

**Example C — 7.17 index restored into 9.5.7**

Row `7.2–7.17`, column `9.0.0–9.5.7` is ✓¹ ². Archive indices or searchable snapshots can be used. This does not mean the index opens as a regular writable index.

**Example D — 8.18 index restored back to 8.15**

There is no backward-version restore path. An index created by 8.18 cannot be restored into an 8.15 cluster, even within the same major version.

## 7. A 7.17 snapshot may be compatible while a 6.8 index is still rejected

This is the most easily misunderstood scenario.

Suppose an Elasticsearch 7.17 cluster contains:

- `orders-v7`, created by 7.17.
- `audit-v6`, created by 6.8.

The 7.17 cluster creates snapshot `pre-upgrade-717`. Snapshot version 7.17 is lower than 8.18, so it does not violate the snapshot version rule.

However:

- `orders-v7`: row 7.2–7.17, column 8.3–8.19 is ✓, and can be restored as a regular index.
- `audit-v6`: row 6.8, column 8.3–8.19 is ✓¹, requiring archive functionality.

If you restore the entire snapshot without handling the legacy index, one incompatible index can cause the restore request to fail. Inventory each index and separate restore batches.

## 8. Archive indices on Elasticsearch 8 and 9

Archive indices allow accessing old data when an index creation version is no longer supported as a regular index.

Key characteristics:

- Data is accessed in **read-only** mode.
- Used for compliance, auditing, investigations, or infrequent historical lookups.
- Does not support the Get API or write APIs.
- Can run the Search API and Field Capabilities API.
- Queries and aggregations work only on supported field types.
- `_source` can be used to reindex data into a new regular index.

In Elasticsearch 9, archive functionality can import old indices created by Elasticsearch 5, 6, or 7. Old mappings are converted on a best-effort basis; if automatic import fails, the original mapping can be stored in `_meta` for operators to inspect and adapt.

An archive index is unsuitable as a live transactional index. If the application needs updates, deletes, the Get API, or full field/query capabilities, reindex into a regular index.

## 9. Field capabilities of archive indices

Archive indices do not guarantee that all legacy mappings behave like new regular indices. Field types listed by Elastic documentation for general query support include:

- Numeric types.
- `boolean`, `ip`, `geo_point`.
- `date` with compatible formats.
- `keyword` with compatible normalizers.
- `text` with scoring limitations; queries return a constant score of 1.0.
- Multi-fields, field aliases, and object fields.
- Certain basic metadata fields.
- Runtime fields and `_source`.

Old mappings are imported as closely as possible. If a mapping is unsupported or automatic conversion fails, Elasticsearch may create the archive index without applying the old mapping, while saving the original mapping in `_meta`.

When investigating legacy data, check actual mappings and field capabilities before relying on analyzers, normalizers, scoring, or aggregations.

## 10. Searchable snapshots for legacy indices

Searchable snapshots allow mounting data from a snapshot repository as a searchable read-only index.

In the current matrix, indices created by Elasticsearch 7.x can be accessed on Elasticsearch 9.x via searchable snapshots. This is an option when you need to query legacy data without converting all data into regular indices.

Key points to remember:

- Searchable snapshots require an Enterprise license.
- The index is mounted in read-only mode.
- The repository containing the original snapshot must be registered and accessible.
- Do not delete the original snapshot while any index mounted on that snapshot still exists.
- Can use fully mounted or partially mounted tiers depending on storage and performance goals.
- Searchable snapshots do not replace backup procedures; the snapshot repository remains the complete data copy.

If you need to modify documents or use the index as live data, rehydrate the searchable snapshot into a regular index or reindex into a new index.

## 11. Reindexing to convert legacy data into a regular index

When an archive index or searchable snapshot provides only read access, you can create a new index on the target version and reload the documents.

General workflow:

1. Restore or mount the legacy index on a cluster capable of reading it.
2. Confirm `_source` is enabled and required data is readable.
3. Create a new regular index on the target cluster with redesigned mappings/settings.
4. Use Reindex from remote or a data migration pipeline to read documents from the source cluster and write into the target index.
5. Compare document counts, sample data, mappings, aggregations, and query results.
6. Switch aliases or applications to the new index after verification.
7. Retain the source snapshot per retention policy.

Example creating the target index before reindexing:

```http
PUT /orders-v2
{
  "settings": {
    "number_of_shards": 3,
    "number_of_replicas": 1
  },
  "mappings": {
    "properties": {
      "order_id": {
        "type": "keyword"
      },
      "created_at": {
        "type": "date"
      },
      "status": {
        "type": "keyword"
      },
      "amount": {
        "type": "scaled_float",
        "scaling_factor": 100
      }
    }
  }
}
```

Reindex from remote requires `_source` on the source index. It can take much longer than a snapshot restore; test with a subset to estimate duration, bandwidth, and cluster load.

## 12. Snapshot compatibility is not upgrade compatibility

Restoring snapshots and upgrading clusters are two different processes.

- **Restore compatibility** answers whether data from a snapshot can be loaded into the target cluster.
- **Upgrade path** defines which source versions are permitted to upgrade directly to the target version and the mandatory preparation steps.

For example, the matrix shows indices created by 8.x can be restored into Elasticsearch 9.x. That does not mean every 8.x cluster is allowed to upgrade directly to every 9.x release.

Per current upgrade guidance:

- Major upgrades from 8.x to 9.1 or newer require the source cluster to be on 8.19.x.
- For target 9.0.x, 8.18.x is the supported path.
- Before upgrading, resolve indices created before 8.0.0 per Upgrade Assistant requirements; legacy indices must be reindexed, deleted, or archived before upgrading to 9.x.

Do not use snapshot restore as a way to bypass upgrade procedures or mandatory migration steps.

## 13. Kibana and feature-state compatibility

Elasticsearch may accept a snapshot while Kibana still refuses to start after restore. Kibana enforces its own compatibility rules for saved objects and system indices.

Example:

- A snapshot was created on an Elasticsearch/Kibana 8.1 cluster.
- Restoring to Elasticsearch 9.2 may succeed at the Elasticsearch layer.
- Kibana 9.x may fail to run migrations if `.kibana` and `.kibana_task_manager` were last written by a version older than 8.18.

To move Kibana state from 8.x to 9.x, use an intermediate cluster:

1. Restore the snapshot onto a cluster running Kibana 8.19.x. If the target is 9.0.x, guidance may allow 8.18.x.
2. Start Kibana and wait for saved object migrations to finish.
3. Take a new snapshot from the migrated intermediate cluster.
4. Restore the new snapshot onto the 9.x cluster.
5. Start Kibana 9.x and wait for subsequent migrations to complete.

If you only need business data and accept a fresh Kibana setup, you can restore without restoring the `kibana` feature state.

## 14. Feature states and system indices starting in Elasticsearch 8.0

Starting in Elasticsearch 8.0, system indices and system data streams may only be backed up/restored through their corresponding feature states. Do not restore them as regular indices.

A feature state holds data and configurations used by an Elastic feature, such as:

- Security.
- Kibana.
- Fleet.
- Watcher.
- Other features depending on version.

List feature states:

```http
GET /_features
```

During restore, use the `feature_states` parameter to choose which features to recover. General example:

```http
POST /_snapshot/backup_repo/pre_upgrade/_restore
{
  "include_global_state": false,
  "feature_states": [
    "kibana"
  ]
}
```

Restore feature states only with a clear plan. The Security feature state may hold authentication and authorization data; the Kibana feature state holds saved objects and management data. Restoring mistakenly onto a live cluster can overwrite or alter application state.

## 15. Global state affects the target cluster

By default, a snapshot can include cluster state comprising persistent cluster settings, index templates, ingest pipelines, ILM policies, stored scripts, and feature states (for snapshots created from 7.12.0 onward).

When restoring into an existing cluster, set `include_global_state` intentionally:

- `false`: do not replace cluster global state with state from the snapshot; this is the default of the Restore API.
- `true`: restore global state and feature states per API rules; can replace existing persistent settings, composable templates, ingest pipelines, and ILM policies.

Example restoring a business index without changing cluster configurations:

```http
POST /_snapshot/backup_repo/nightly_2026_11_29/_restore
{
  "indices": "orders-2026",
  "include_global_state": false
}
```

Snapshots do not include transient cluster settings, registered snapshot repositories, node configuration files, or security configuration files. Save external configurations via infrastructure management procedures.

## 16. Checking snapshot and repository before restore

First, confirm the repository is registered and accessible. Restore only runs on a live cluster with an elected master; cluster global metadata must be writable with no cluster blocks preventing metadata changes. Snapshots only back up open indices; indices closed at snapshot time have no data in the snapshot to restore.

The target cluster also needs sufficient disk space for restored indices/data streams. When restoring a data stream, prepare a matching index template as described in Section 19. When transferring a repository from source to target cluster, use read-only mode if the source cluster still has write access to the repository.

```http
GET /_snapshot
```

List snapshots:

```http
GET /_snapshot/backup_repo/_all?verbose=false
```

Inspect metadata for a specific snapshot:

```http
GET /_snapshot/backup_repo/pre_upgrade_2026_11_29
```

Check these fields:

- `version`: Elasticsearch version that created the snapshot.
- `state`: snapshot status.
- `indices`: list of indices in the snapshot.
- `feature_states`: feature states present in the snapshot.
- `start_time` and `end_time`: time window when the snapshot ran.
- Shard counts and failure details.

If the source cluster still writes to the repository, register the repository on the target cluster as read-only. Never let two clusters write to one repository simultaneously; operations outside Elasticsearch can corrupt the repository.

## 17. Inventorying index creation versions

If you still have access to the source cluster, retrieve the creation version of each index before snapshotting or upgrading:

```http
GET /orders-*/_settings?filter_path=*.settings.index.version.created
```

The output contains the internal version ID in `index.version.created`. Save this inventory with snapshot metadata and the restore plan.

If only the snapshot repository remains, snapshot metadata shows the index list and snapshot version, but do not assume the snapshot version equals each index's creation version. You may need to restore into a compatible intermediate cluster to inspect index settings or read index metadata.

Create an inventory table:

| Index | Creation version | Data type | Planned recovery method |
|---|---|---|---|
| `orders-2026` | 8.x | Live business data | Regular restore |
| `orders-2024` | 7.17 | Frequently queried history | Archive or searchable snapshot; reindex if writes needed |
| `audit-legacy` | 6.8 | Long-term audit | Archive; reindex if regular index needed |

This is an illustrative example. Always retrieve actual creation versions from each index.

## 18. Restoring an index and renaming to avoid conflicts

When the target cluster already has an index with the same name, restore may fail. Do not restore over an open index.

A safe way to inspect historical data is restoring with a new name:

```http
POST /_snapshot/backup_repo/nightly_2026_11_29/_restore
{
  "indices": "orders-2026",
  "include_global_state": false,
  "rename_pattern": "(.+)",
  "rename_replacement": "recovered-$1"
}
```

Then check:

```http
GET /_cat/indices/recovered-*?v
GET /recovered-orders-2026/_count
```

Rename restores are useful when comparing data before and after a change or performing partial recovery without deleting existing data.

If you must restore onto an existing index name, the target index must be closed and have the same number of primary shards as the index in the snapshot. Restore automatically opens the index upon completion. Pause indexing or coordinate writes to avoid the application recreating the index during restore.

## 19. Specific requirements when restoring data streams

When restoring a data stream, the snapshot also contains the stream's backing indices.

Before restoring, the target cluster must have an index template matching the data stream with `data_stream` enabled. Check templates:

```http
GET /_index_template/*?filter_path=index_templates.name,index_templates.index_template.index_patterns,index_templates.index_template.data_stream
```

Without a matching template, the data stream may restore yet fail to roll over or create new backing indices properly.

You can restore an individual backing index, but doing so does not automatically add it to an existing data stream. Manually adding a backing index requires using the Modify Data Streams API and carefully verifying order, generation, and write index.

## 20. Searchable snapshots and the original repository

When restoring a snapshot containing a searchable snapshot index, the index is restored as a searchable snapshot and still references the original snapshot.

Before restoring:

- Register the repository containing the original snapshot.
- Confirm the original snapshot still exists.
- Ensure the repository is accessible from the target cluster.
- Do not delete the snapshot or unregister the repository while mounted indices depend on it.
- Verify license and nodes/data tiers support searchable snapshots.

A backup snapshot of a searchable snapshot index mainly stores metadata pointing to the original snapshot rather than copying all data of the mounted index. If the original snapshot is gone, restoring the searchable snapshot may fail or data may be unrecoverable.

## 21. Choosing a strategy by recovery goal

| Goal | Approach |
|---|---|
| Recover regular index on same version or newer compatible version | Restore index directly. |
| Recover legacy index solely for lookup | Use archive index if allowed by the matrix. |
| Query 7.x data on Elasticsearch 9.x with data kept in repository | Use searchable snapshot if license and deployment support it. |
| Need updates/writes or full API support for legacy data | Restore/mount on an intermediate version, then reindex into a new regular index. |
| Migrate Kibana saved objects across major versions | Use an intermediate cluster for Kibana to run migrations, then re-snapshot. |
| Roll back after a failed upgrade | Use a pre-upgrade snapshot and start the cluster on the pre-upgrade version. |
| Recover entire cluster after disaster | Select global state and feature states per DR plan; handle node/repository config separately. |

Do not choose archive or searchable snapshots merely because the matrix shows a ✓. Base the decision on how applications will read and use data after restore.

## 22. Common errors and troubleshooting

| Error or symptom | Cause | Resolution |
|---|---|---|
| Snapshot newer than target cluster | Violates snapshot version compatibility. | Use a target cluster at the same version or newer than the snapshot source. |
| One index causes restore to fail | Incompatible index creation version. | Check matrix row/column; use archive, searchable snapshot, or reindex. |
| 7.17 snapshot with 6.8 index fails to restore on 8.18 | Snapshot version valid, but 6.8 index needs archive functionality. | Separate legacy indices and use archive or migrate via intermediate cluster. |
| 8.18 index fails to restore on 8.15 | Restoring indices backward to older versions is unsupported. | Use snapshot/indices compatible with target version; do not downgrade via restore. |
| Kibana fails to start after restore | Saved objects/system indices too old for target Kibana. | Restore into an intermediate Kibana version and complete migrations before re-snapshotting. |
| System index restore rejected | Starting in Elasticsearch 8.0, system indices restore only via feature states. | Select the corresponding feature state instead of restoring as regular indices. |
| Data stream fails to roll over after restore | Missing matching data stream index template. | Restore or create a template with `data_stream` enabled. |
| Target index already exists and is open | Restore does not overwrite existing open indices. | Restore with rename; or handle the target index per plan then restore. |
| Searchable snapshot fails to mount | Original repository unregistered or original snapshot missing. | Register the correct repository, verify snapshot, and check permissions. |
| Global state restore alters current configuration | `include_global_state: true` replaces some cluster settings/templates/pipelines/policies. | Use `false` when restoring data only; restore global state in controlled DR. |
| Remote reindex missing documents | `_source` disabled or source query did not read all data. | Verify `_source`, query filter, counts, and reconciliation results. |

## 23. Decision workflow before restoring

Follow this sequence:

1. Identify the cluster version that created the snapshot.
2. Identify the target cluster version.
3. If target is older than snapshot, halt the restore plan and pick a compatible target.
4. List all indices and feature states in the snapshot.
5. Collect creation versions of each index if possible.
6. Check each index against the compatibility matrix.
7. Categorize indices into regular restore, archive, searchable snapshot, and reindex.
8. Determine whether feature states or global state must be restored.
9. Check repository, license, permissions, disk capacity, and data stream templates.
10. Test restore on staging, verifying data and applications.
11. Execute production restore in sequence following an approved rollback plan.
12. Reconcile document counts, mappings, aliases, templates, feature states, and query outputs.

Record source/target versions, snapshot name, repository, index list, creation versions, restore method, and verification results. This provides essential evidence for DR drills and audits.

## 24. Practice exercises

**Exercise 1 — Snapshot version.** Can a snapshot created by Elasticsearch 9.2 be restored into a 9.1 cluster?

*Answer:* No. A snapshot cannot be restored into an Elasticsearch version older than the version that created the snapshot.

**Exercise 2 — Index creation version.** A snapshot created on 7.17 contains a 6.8 index. Will restoring onto 8.18 succeed automatically for both indices?

*Answer:* No. The snapshot version may be compatible, but the 6.8 index requires archive functionality on 8.18.

**Exercise 3 — Matrix.** In what form can an index created by 8.18 be restored into 9.5.7?

*Answer:* Regular index restore, provided snapshot version and other conditions are compatible.

**Exercise 4 — Archive.** Can a 6.8 index restored into 9.5.7 be used as a regular writable index?

*Answer:* No, per the matrix. The supported path is an archive index, which is read-only; if writes are needed, reindex into a new regular index.

**Exercise 5 — Searchable snapshot.** Through which options can a 7.17 index be accessed on Elasticsearch 9.5.7?

*Answer:* Archive index or searchable snapshot. Searchable snapshots require an Enterprise license and an available original repository.

**Exercise 6 — Downgrade.** Can an index created by 8.18 be restored into an 8.15 cluster?

*Answer:* No. Indices cannot be restored to an older Elasticsearch version.

**Exercise 7 — Upgrade path.** The matrix shows 8.x indices can restore into 9.x. Does that mean an 8.10 cluster can upgrade directly to 9.5?

*Answer:* No. Restore compatibility and supported upgrade paths are separate rules; upgrading to 9.1+ requires an 8.19.x source per current guidance.

**Exercise 8 — Kibana.** Why might restoring an 8.1 snapshot into Elasticsearch 9.2 succeed while Kibana 9.2 fails to start?

*Answer:* Kibana enforces its own saved-object migration rules. You must restore into a compatible intermediate Kibana cluster, run migrations, re-snapshot, and then restore to 9.x.

**Exercise 9 — System indices.** Starting in Elasticsearch 8.0, is it valid to recover system indices by putting `.kibana` in `indices`?

*Answer:* No. System indices and system data streams must be recovered via feature states.

**Exercise 10 — Data streams.** What critical prerequisite is needed before restoring a data stream to a new cluster?

*Answer:* A matching index template with `data_stream` enabled so the stream can roll over and create backing indices.

**Exercise 11 — Reindex.** What critical requirement applies to the source when using reindex-from-remote?

*Answer:* `_source` must be enabled and the required data must be readable from the source cluster.

**Exercise 12 — Global state.** When restoring only business indices into a running cluster, how should `include_global_state` be set?

*Answer:* Typically `false`, to avoid replacing existing cluster settings, templates, pipelines, and lifecycle policies.

## 25. References

- [Elastic — Snapshot compatibility](https://www.elastic.co/docs/deploy-manage/tools/snapshot-and-restore#snapshot-compatibility): snapshot version rules, index compatibility matrix, archive/searchable snapshots, and Kibana compatibility.
- [Elastic — Reading indices from older Elasticsearch versions](https://www.elastic.co/docs/deploy-manage/upgrade/deployment-or-cluster/reading-indices-from-older-elasticsearch-versions): archive indices, field types, read-only APIs, and migrating legacy indices.
- [Elastic — Searchable snapshots](https://www.elastic.co/docs/deploy-manage/tools/snapshot-and-restore/searchable-snapshots): licensing, mount options, repository dependencies, and restoring searchable snapshots.
- [Elastic — Restore a snapshot](https://www.elastic.co/docs/deploy-manage/tools/snapshot-and-restore/restore-snapshot): restoring indices/data streams, feature states, renaming, and global state.
- [Elastic — Restore snapshot API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-snapshot-restore): request parameters, `include_global_state`, `feature_states`, `indices`, and rename options.
- [Elastic — Prepare to upgrade Elasticsearch](https://www.elastic.co/docs/deploy-manage/upgrade/prepare-to-upgrade): 8.x to 9.x upgrade paths and legacy index handling requirements.
- [Elastic — Upgrade Assistant issues](https://www.elastic.co/docs/troubleshoot/elasticsearch/troubleshooting-upgrade-assistant): index compatibility blockers before a major upgrade.
- [Elastic — Restore from snapshot troubleshooting](https://www.elastic.co/docs/troubleshoot/elasticsearch/restore-from-snapshot): procedures for recovering missing or damaged indices/data streams.
- [Elastic — Reindex from remote](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/reindex-indices): transferring documents between clusters and `_source` requirements.

**Remember:** Snapshot version only indicates whether the target cluster can read the snapshot container. Every index must also be checked by its creation version; a compatible snapshot can still contain indices requiring archive or searchable snapshots. Feature states like Kibana follow separate rules. Always use the matrix for your exact versions, inventory every index, distinguish restore from upgrade paths, and test recovery on staging before touching production.
