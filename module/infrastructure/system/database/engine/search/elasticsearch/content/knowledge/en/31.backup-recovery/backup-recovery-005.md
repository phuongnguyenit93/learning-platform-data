# Restoring Indices with a New Name or Adjusted Settings

Snapshots allow restoring Elasticsearch indices to their state at the time of backup. In operations, restoring directly over the old index name is not always advisable. You may need to keep the running index for comparison, restore a separate copy for investigation, migrate data to a new cluster, or adjust certain settings to fit the resources of the target environment.

Elasticsearch supports two common approaches:

- **Restoring with a new name:** use `rename_pattern` and `rename_replacement` to rename indices during restoration. This avoids name conflicts and lets you verify data before switching aliases or putting the index into service.
- **Restoring with adjusted settings:** use `index_settings` and `ignore_index_settings` to override or ignore specific index settings from the snapshot. If you need to change mappings, field types, or the number of primary shards, restore first and then reindex into a newly created index with the target configuration.

The workflow should keep the source snapshot intact, restore under a separate name, verify data and queries, and only then switch aliases or applications to the verified index. This establishes a clear checkpoint before data returns to live traffic.

## 1. Understanding the restore operation accurately

A snapshot is a consistent backup of index data and related metadata managed by Elasticsearch inside a snapshot repository. During restore, Elasticsearch recreates the index from the snapshot and runs shard recovery to bring the shards online.

Restoring is not an operation that merges documents from a snapshot into an existing index. The target index name must not already be in use in the cluster. If an index with the same name already exists, the restore request will encounter a conflict; you must choose a new name or handle the existing index under a controlled plan.

A snapshot can be restored on a different cluster if the target cluster can access the repository and the Elasticsearch version satisfies snapshot compatibility rules. Check version compatibility beforehand, especially when restoring across major version boundaries. Never assume a snapshot created by a newer version can be restored backward to an older version.

When restoring an index, the key components typically restored include:

- Documents and committed data across shards.
- Index mappings, analyzers, and metadata.
- Index settings present in the snapshot, except those overridden or ignored in the request.
- Aliases attached to the index if `include_aliases` is enabled.

Cluster-wide state is a separate scope. `include_global_state: true` can restore cluster-level metadata such as persistent settings, index templates, ingest pipelines, stored scripts, and related supported policies. When restoring only an index into an active cluster, it is usually best to set `include_global_state: false` to avoid unintended effects on shared settings.

## 2. Preparing the repository and snapshot

### 2.1. Ensuring the target cluster can access the repository

The repository is where Elasticsearch stores snapshot metadata and segments. The target cluster must register the corresponding repository before restoring.

For a filesystem repository, the path must be inside `path.repo` configured on all relevant nodes. `path.repo` is a static node setting; if you change this setting, follow the configuration and node restart procedure per operational guidelines. Nodes must access the same shared storage area.

Example registering a filesystem repository mounted at `/mnt/es-backups`:

```http
PUT /_snapshot/dr_repo
{
  "type": "fs",
  "settings": {
    "location": "/mnt/es-backups",
    "compress": true
  }
}
```

For repositories on S3, Azure, Google Cloud, or other storage services, install the corresponding plugin and configure credentials via secure settings per the deployment's documentation. Never write access keys, secrets, or credentials directly in sample requests, mapping files, or operational docs.

If a repository is used by a source cluster to write snapshots and the target cluster only needs to restore, register the repository on the target cluster in read-only mode when appropriate. Never allow multiple clusters to write to the same shared repository simultaneously. Concurrent writes from multiple clusters can corrupt repository metadata.

### 2.2. Verifying the repository

After registration, verify that nodes can access the repository:

```http
POST /_snapshot/dr_repo/_verify
```

If verification fails, check the repository name, access permissions, mount or bucket, plugins, credentials, and configuration on each node. Do not start a restore until the repository is verified.

### 2.3. Inspecting the snapshot to restore

Read the snapshot metadata to confirm the snapshot exists, succeeded, and contains the required indices:

```http
GET /_snapshot/dr_repo/snap-2026.11.29?verbose=true
```

Verify the following details:

- The snapshot `state` is `SUCCESS`.
- The `indices` list contains the index to restore.
- The snapshot timestamp matches the system's Recovery Point Objective (RPO).
- The snapshot was created by an Elasticsearch version compatible with the target cluster.
- Neither the repository nor the snapshot is deleted or modified during the restore.

Do not use a `PARTIAL` snapshot for a standard recovery. A partial snapshot may be missing data from one or more primary shards. Only consider restoring a partial snapshot when the goal is salvaging remaining data and the operations team clearly understands which shards are missing.

### 2.4. Defining the restore scope

You do not have to restore the entire snapshot. You can select one specific index, multiple indices, or an appropriate pattern. In production environments, prefer naming exact indices to recover rather than using broad wildcards.

For example, suppose a snapshot contains:

| Index in snapshot | Purpose |
|---|---|
| `orders-2026.11.29` | Order data to recover |
| `customers-2026.11.29` | Customer profiles |
| `audit-2026.11.29` | Audit data |

If you only need to investigate orders, restore only `orders-2026.11.29`. Limiting the scope reduces recovery time, I/O resources, and the risk of affecting other indices.

## 3. Restoring an index with a new name

### 3.1. Why use a new name?

Restoring under a new name is useful in the following scenarios:

- Comparing snapshot data against the current index.
- Investigating an incident or retrieving deleted data.
- Testing queries and mappings before returning the index to production.
- Recovering data from another cluster into a cluster that already has an index with the same name.
- Preparing a new index and switching the alias after verification.

`rename_pattern` is a regular expression applied to the restored index name. `rename_replacement` specifies the new name. If the pattern has capture groups, you can use `$1`, `$2`, etc. in the replacement to retain parts of the original name.

### 3.2. Example renaming a single index

Suppose the snapshot contains index `orders-2026.11.29`. To restore it as `restore-orders-2026.11.29`, call:

```http
POST /_snapshot/dr_repo/snap-2026.11.29/_restore?wait_for_completion=true
{
  "indices": ["orders-2026.11.29"],
  "ignore_unavailable": false,
  "include_global_state": false,
  "include_aliases": false,
  "rename_pattern": "^orders-(.+)$",
  "rename_replacement": "restore-orders-$1",
  "partial": false
}
```

In this example:

- Only index `orders-2026.11.29` is selected.
- `include_global_state: false` avoids restoring cluster-level configuration.
- `include_aliases: false` avoids bringing old aliases onto the temporary index, allowing controlled verification and alias switching later.
- The pattern retains the date portion of the old name and adds the `restore-` prefix.
- `partial: false` requires full shard data restoration per the snapshot.

`wait_for_completion=true` makes the request wait until the restore completes. For large indices or many shards, omit this parameter so the request returns early, then monitor recovery and cluster status. Either way, only proceed to cutover after verifying that the restore has completed.

### 3.3. Renaming multiple indices

If you need to restore multiple indices with the same naming rule, a general pattern can add a prefix:

```http
POST /_snapshot/dr_repo/snap-2026.11.29/_restore
{
  "indices": [
    "orders-2026.11.29",
    "customers-2026.11.29"
  ],
  "ignore_unavailable": false,
  "include_global_state": false,
  "include_aliases": false,
  "rename_pattern": "(.+)",
  "rename_replacement": "recovered-$1",
  "partial": false
}
```

The result is `recovered-orders-2026.11.29` and `recovered-customers-2026.11.29`. Before sending the request, check that the target names do not already exist. If a target name already exists, choose another prefix or resolve the conflict under a separate plan.

### 3.4. When the target name already exists

Elasticsearch does not overwrite an existing index during a restore operation. There are three common approaches:

1. Choose a different restore name to keep both the existing index and the recovered copy.
2. If you must restore directly to the original name, verify the existing copy is no longer needed, ensure a valid snapshot/backup exists, then delete the old index and restore again.
3. Restore to a new name, verify the data, then switch the alias so the application uses the new index.

The third approach is usually easier to control in systems serving live traffic. Never delete a production index solely to resolve a name-conflict error without a rollback plan and confirmation that the source snapshot is restorable.

## 4. Adjusting index settings during restore

A snapshot stores the index settings of the source index. The target cluster may have a different number of nodes, tiers, or resources. The Restore API lets you specify `index_settings` to override certain settings and `ignore_index_settings` to omit listed settings from the snapshot.

### 4.1. Example adjusting replicas and refresh interval

Suppose the source index had one replica, but the recovery environment has only one data node. You can restore with zero replicas and a longer refresh interval during testing:

```http
POST /_snapshot/dr_repo/snap-2026.11.29/_restore
{
  "indices": ["orders-2026.11.29"],
  "include_global_state": false,
  "include_aliases": false,
  "rename_pattern": "^orders-(.+)$",
  "rename_replacement": "restore-orders-$1",
  "index_settings": {
    "index.number_of_replicas": 0,
    "index.refresh_interval": "30s",
    "index.blocks.write": true
  },
  "partial": false
}
```

Here:

- `index.number_of_replicas: 0` avoids waiting for replicas on a single-node environment. This is suitable for some test environments; production requires setting replicas per availability requirements.
- `index.refresh_interval: 30s` reduces refresh frequency during validation or supplemental ingestion. Reset it to an appropriate operational value before serving queries that require high data freshness.
- `index.blocks.write: true` blocks writes to the recovered copy during verification to prevent unintended data modifications.

`index_settings` only adjusts index settings that Elasticsearch permits applying during restore. It does not alter mappings or field structures already indexed in the snapshot.

### 4.2. Ignoring settings incompatible with the target cluster

An index may carry allocation preferences from the source cluster. If the target cluster uses different data tiers or node attributes, you can ignore the old setting and let the target cluster apply appropriate allocation settings.

Example:

```http
POST /_snapshot/dr_repo/snap-2026.11.29/_restore
{
  "indices": ["orders-2026.11.29"],
  "include_global_state": false,
  "rename_pattern": "^orders-(.+)$",
  "rename_replacement": "restore-orders-$1",
  "ignore_index_settings": [
    "index.routing.allocation.include._tier_preference"
  ],
  "partial": false
}
```

`ignore_index_settings` accepts a list of setting names to exclude from the configuration taken from the snapshot. Use exact setting names and inspect allocation after restore. Ignoring a setting does not automatically guarantee proper shard allocation; the target cluster must still have suitable nodes, tiers, and capacity.

### 4.3. Changing settings after restore

Certain dynamic settings can be updated after the index is open. For example, once verification completes and you are ready to put the index into service:

```http
PUT /restore-orders-2026.11.29/_settings
{
  "index": {
    "blocks": {
      "write": false
    },
    "number_of_replicas": 1,
    "refresh_interval": "1s"
  }
}
```

This example removes the write block, enables one replica, and sets the refresh interval to one second. Only do this if the cluster has enough nodes and storage to allocate replicas. For systems with different refresh requirements, use the standardized value for that workload.

Not every index setting can be changed after index creation. If Elasticsearch rejects changing a static setting, create a new index with the desired settings and reindex the data into it.

## 5. When a different mapping or primary shard count is needed

Restoring with `index_settings` works when only supported settings need adjustment. If the goal is changing mappings, analyzers, field types, or the number of primary shards, use a restore-then-reindex workflow.

### 5.1. Why reindex?

A snapshot contains data already indexed under the original mapping and shard structure. Restore does not re-analyze all documents to build an inverted index under a new mapping. Therefore:

- You cannot change `text` to `keyword` solely via `index_settings`.
- You cannot change the analyzer used to index existing terms solely by editing settings.
- You cannot change the primary shard count of an existing index via a dynamic setting.
- You cannot add a new index structure for old data merely by changing mapping metadata.

Create the target index with the desired mapping and settings, then use `_reindex` to read `_source` from the restored index and reindex into the new structure.

### 5.2. Example creating a new index with a different primary shard count

Suppose the recovered copy has one primary shard, while the target workload requires three primary shards. Create the new index first:

```http
PUT /orders-v2
{
  "settings": {
    "number_of_shards": 3,
    "number_of_replicas": 1,
    "refresh_interval": "30s"
  },
  "mappings": {
    "properties": {
      "order_id": {
        "type": "keyword"
      },
      "customer_id": {
        "type": "keyword"
      },
      "status": {
        "type": "keyword"
      },
      "created_at": {
        "type": "date"
      },
      "total_amount": {
        "type": "scaled_float",
        "scaling_factor": 100
      }
    }
  }
}
```

The mapping is only an example; the target index must declare all fields to retain with data types compatible with the source documents. If you need to change analyzers or field types, design the target mapping around actual queries.

### 5.3. Reindexing from the restored index

Once the target index is ready:

```http
POST /_reindex?wait_for_completion=true
{
  "source": {
    "index": "restore-orders-2026.11.29"
  },
  "dest": {
    "index": "orders-v2"
  }
}
```

Reindex reads documents from `_source` in the source index and indexes them into the target index under the new mapping. If `_source` was disabled or necessary fields were pruned, that data cannot be fully rebuilt via `_reindex`; you must retrieve it from the source system or another backup.

For large datasets, omit `wait_for_completion=true` to run asynchronously and receive a task ID. Monitor the task via the Tasks API, checking `failures`, `version_conflicts`, created/updated document counts, and timeout status. Reindex can consume significant CPU, disk I/O, and network; tune `requests_per_second` or split into batches when throttling load is needed.

### 5.4. Verifying reindex results

Do not merely check that the task finished. Compare document counts, mappings, settings, query results, and business metrics:

```http
GET /restore-orders-2026.11.29/_count
GET /orders-v2/_count

GET /orders-v2/_mapping
GET /orders-v2/_settings?flat_settings=true

POST /orders-v2/_search
{
  "size": 5,
  "query": {
    "match_all": {}
  },
  "sort": [
    { "created_at": "desc" }
  ]
}
```

Matching document counts are a necessary check but not sufficient. Verify critical fields, filter queries, sorting, aggregations, authorization, and data across different time ranges. If reindex uses a script or transform, verify that transformation rules did not drop data.

## 6. Monitoring the restore process and shard recovery

Restore can complete quickly for small indices but take substantial time for large indices or remote repositories. During restore, monitor cluster status and recovery progress.

Check index health:

```http
GET /_cluster/health/restore-orders-2026.11.29?pretty
```

Check recovery:

```http
GET /_cat/recovery/restore-orders-2026.11.29?v
```

Check shard allocation:

```http
GET /_cat/shards/restore-orders-2026.11.29?v
```

If a shard remains unassigned, use allocation explain to diagnose why:

```http
POST /_cluster/allocation/explain
{
  "index": "restore-orders-2026.11.29",
  "shard": 0,
  "primary": true
}
```

Common causes:

| Symptom | Possible cause | How to resolve |
|---|---|---|
| Repository unreachable | Wrong mount, bucket, credentials, plugin, or permissions | Fix the repository and re-verify |
| Snapshot lacks the needed index | Wrong snapshot or index pattern selected | Read snapshot metadata and choose the right index |
| Target index already exists | Restore name conflict | Use a different rename pattern or handle the existing index per plan |
| Shards unassigned due to missing nodes | Target cluster lacks data nodes or matching tiers | Add nodes or adjust allocation appropriately |
| Shards unassigned due to low disk | Watermarks block shard allocation | Free or add disk space; do not arbitrarily raise watermarks |
| Restore fails due to version | Target version is incompatible with snapshot | Restore through an intermediate version per supported path |
| Reindex has failures | Mapping conflicts, bad data, or transform script errors | Inspect each failure, fix mapping/script, and re-run missing portion safely |
| Cluster yellow | Replicas not yet allocated | Check node count, replica count, and allocation; primaries may still work |
| Cluster red | Primary shards not active | Prioritize primary recovery and inspect snapshot/repository |

Do not treat a successful restore API return as proof that data is ready to serve. Confirm primary shards are active, cluster health meets requirements, and data checks pass.

## 7. Verifying the recovered index before switching traffic

After restore finishes, verify using a consistent checklist.

### 7.1. Checking metadata

```http
GET /_cat/indices/restore-orders-2026.11.29?v&expand_wildcards=all
GET /restore-orders-2026.11.29/_mapping
GET /restore-orders-2026.11.29/_settings?flat_settings=true
GET /restore-orders-2026.11.29/_alias
```

Confirm the index name, primary shard count, replicas, mapping, analyzers, aliases, and relevant settings. If `include_aliases: false` was set, an empty alias result is expected; aliases will be attached after verification.

### 7.2. Checking counts and contents

```http
GET /restore-orders-2026.11.29/_count

POST /restore-orders-2026.11.29/_search
{
  "size": 5,
  "query": {
    "match_all": {}
  },
  "sort": [
    { "_id": "asc" }
  ]
}
```

Compare the document count against metrics from the snapshot time or backup report. Sample key documents and verify essential fields. For indices containing sensitive data, verify access permissions and application masking policies before allowing user queries.

### 7.3. Checking search behavior

Run a set of queries representative of the application:

- Exact match by ID or status.
- Full-text queries on business phrases.
- Range queries by timestamp or amount.
- Critical sorts and aggregations.
- Queries scoped by tenant or access permissions.
- Get document by ID and APIs requiring `_source`.

If the index was restored into an environment with different analyzers, plugins, or configurations, results may differ from expectations. Check required dependencies and compare results against a saved baseline.

## 8. Switching the alias to the recovered index

After verification, switch the alias so the application uses the new index. Aliases let you change the access target in one atomic operation without changing index names in application code.

Suppose the application queries alias `orders`, currently pointing to index `orders-current`. The recovered copy is named `restore-orders-2026.11.29`. Switch the alias in a single request:

```http
POST /_aliases
{
  "actions": [
    {
      "remove": {
        "index": "orders-current",
        "alias": "orders"
      }
    },
    {
      "add": {
        "index": "restore-orders-2026.11.29",
        "alias": "orders",
        "is_write_index": true
      }
    }
  ]
}
```

The alias operation executes as an atomic cluster state update. The application sees the alias pointing to either the old index or the new one, avoiding intermediate states caused by two separate requests. If the old alias had a filter, search routing, index routing, or other properties, preserve those properties in the `add` action.

Before switching the alias:

1. Confirm the target index is active and data checks have passed.
2. Prepare the cutover window and control writes so new updates do not land only on the old index.
3. If the restored index has `index.blocks.write: true`, remove the write block once ready to accept writes.
4. Switch read/write aliases in a single atomic request; if the application uses separate read and write aliases, update both under the same plan.
5. Verify aliases and run a smoke test through the exact endpoint the application uses.

A snapshot only reflects data at the time it was created. If the old index continued receiving writes after the snapshot time, those changes do not automatically appear in the recovered index. Pause writes, replay events, or sync the delta before cutover to avoid losing recent data.

Retain the old index for a rollback window per policy. Do not delete the old index immediately after switching the alias; monitor application errors and business metrics before deciding to clean up.

## 9. Complete recovery workflow example

Suppose you need to recover `orders-2026.11.29` from repository `dr_repo` on a recovery cluster. The current index serves the application via alias `orders`.

```mermaid
flowchart TD
    A[Register repository on target cluster] --> B[Verify repository]
    B --> C[Inspect snapshot and indices]
    C --> D[Restore as restore-orders-*]
    D --> E[Monitor shard recovery]
    E --> F[Verify mappings, settings, and documents]
    F --> G{Need to change mapping or primary shards?}
    G -->|Yes| H[Create target index and reindex]
    G -->|No| I[Prepare cutover]
    H --> J[Verify index after reindex]
    J --> I
    I --> K[Sync post-snapshot writes]
    K --> L[Switch alias atomically]
    L --> M[Smoke test and monitor]
```

Minimal API sequence for the rename-and-verify case:

```http
POST /_snapshot/dr_repo/_verify

GET /_snapshot/dr_repo/snap-2026.11.29?verbose=true

POST /_snapshot/dr_repo/snap-2026.11.29/_restore
{
  "indices": ["orders-2026.11.29"],
  "include_global_state": false,
  "include_aliases": false,
  "rename_pattern": "^orders-(.+)$",
  "rename_replacement": "restore-orders-$1",
  "partial": false
}

GET /_cluster/health/restore-orders-2026.11.29?wait_for_status=yellow&timeout=10m
GET /_cat/recovery/restore-orders-2026.11.29?v
GET /restore-orders-2026.11.29/_count
GET /restore-orders-2026.11.29/_mapping
GET /restore-orders-2026.11.29/_settings?flat_settings=true
```

Commands in the example execute sequentially; only call restore after verification and snapshot metadata checks pass. Only switch aliases after recovery, data checks, and smoke tests pass.

## 10. Mistakes to avoid

- **Restoring directly onto an existing name:** Elasticsearch does not overwrite existing indices; use a new name or resolve the conflict per plan.
- **Restoring global state unnecessarily:** can affect templates, persistent settings, ingest pipelines, or other cluster configurations.
- **Unintentionally keeping old aliases:** aliases in the snapshot may conflict with existing aliases; use `include_aliases: false` when manual cutover control is desired.
- **Using `index_settings` to change mappings:** settings do not alter field structures or already-indexed analyzers; reindexing is required.
- **Trying to change primary shard count after restore:** primary shard count is not a setting that can be changed arbitrarily after index creation; create a new index and reindex.
- **Ignoring partial or version-mismatched snapshots:** can lead to missing shards or incompatibility.
- **Switching traffic immediately when the restore request returns:** shard recovery may still be running; monitor cluster health and recovery.
- **Failing to sync writes after the snapshot timestamp:** data created after the snapshot may be lost when switching aliases to the recovered copy.
- **Allowing writes to the temporary index during verification:** test data can make the recovered copy diverge from the snapshot; consider a write block during verification.
- **Sharing a repository across multiple writers:** can corrupt repository metadata; recovery clusters should use a read-only repository when appropriate.
- **Deleting the old index too early:** removes the rollback option before confirming the application operates stably.

## 11. Hands-on exercise

An order application has index `orders-v1` and alias `orders`. Snapshot `orders-snap-2026-11-29` is stored in repository `dr_repo`. The recovery cluster has only two data nodes; the source index has three primary shards and two replicas. The operations team wants to restore for investigation first, then potentially return the data to the application.

Perform the following tasks in a lab environment:

1. Register the repository and run verify. Record any error if a node cannot access the repository.
2. Inspect snapshot metadata, snapshot creation version, status, and index list.
3. Restore `orders-v1` as `restore-orders-v1`, disabling alias and global state restoration.
4. Adjust the replica count to match the lab cluster. Set a write block during the verification phase.
5. Monitor cluster health, recovery, and allocation explain if shards are not yet active.
6. Compare document count, mapping, settings, and representative business queries against expected data.
7. Create `orders-v2` with a different mapping or primary shard count, then reindex from the restored index.
8. Verify document count, failures, sort, filter, and aggregations on the new index.
9. Prepare to synchronize post-snapshot changes, then switch the `orders` alias to the verified index.
10. Run a smoke test and establish a rollback plan to the old index.

**Self-check questions**

1. Why can't restore merge snapshot data into an existing index?
2. How do `rename_pattern` and `rename_replacement` resolve name conflicts?
3. When should `include_global_state: false` and `include_aliases: false` be set?
4. Which settings can be adjusted in a restore request, and why do mappings require a separate reindex workflow?
5. Why can't you change the primary shard count of an index simply by editing settings after restore?
6. What happens if the old index continues receiving writes after the snapshot timestamp while the application switches to the restored index?
7. Why is checking shard recovery necessary rather than looking only at the restore API response?
8. What conditions must be met before switching a production alias?

## 12. References

- [Elasticsearch snapshot and restore](https://www.elastic.co/docs/deploy-manage/tools/snapshot-and-restore) — repository, snapshot, restore concepts, and operational notes.
- [Restore a snapshot API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-snapshot-restore) — `rename_pattern`, `rename_replacement`, `index_settings`, `ignore_index_settings`, aliases, and global state.
- [Register snapshot repository](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-snapshot-create-repository) — registering repositories and repository settings.
- [Reindex documents](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/reindex-indices) — creating a target index and migrating documents under a new mapping.
- [Cluster health API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-cluster-health) — monitoring shard and cluster status.
- [Cluster allocation explain API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-cluster-allocation-explain) — analyzing why shards are unassigned.
