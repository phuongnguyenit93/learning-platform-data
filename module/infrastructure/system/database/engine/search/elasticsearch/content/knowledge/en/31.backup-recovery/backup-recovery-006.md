# Restoring Cluster State, Feature States, and System Components

This lesson belongs to the **Backup and Recovery** chapter of the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module. The module teaches using Elasticsearch for indexing, full-text search, and document analysis, from mappings, analyzers, Query DSL, and relevance scoring to aggregations and vector search. It also includes hands-on shard administration, query optimization, security, backup, and integrating Java or Spring Data Elasticsearch.

When recovering a cluster, bringing back documents alone is not enough. Applications also depend on index templates, ingest pipelines, ILM policies, persistent cluster settings, stored scripts, aliases, and the state of system features such as Security or Kibana. Elasticsearch organizes these components into distinct snapshot scopes: index data, global cluster state, and feature states. Understanding each scope accurately helps you choose the right components to restore, avoiding overwriting running configurations or losing system component state.

## Objectives

After this lesson, you can:

- Distinguish index data, global cluster state, and feature states.
- Identify which components are included in each snapshot scope.
- Plan snapshots to recover application data and system state.
- Restore global cluster state in a controlled manner.
- Restore feature states such as Security or Kibana following proper procedures.
- Recover an individual index without altering cluster configuration.
- Verify version compatibility, name conflicts, and post-restore status.

## 1. Three scopes to distinguish

### 1.1. Index data and index metadata

A snapshot of an index contains shard data along with metadata needed to restore the index, such as mappings, settings, and aliases attached to that index. During restore, Elasticsearch recreates the shards from snapshot data and allocates them according to the current topology.

For example, index `orders-000123` may contain:

- Indexed documents.
- Mappings and analyzers declared in the index.
- Index settings such as replica count, refresh interval, and codec.
- Aliases stored with the index metadata.

Cluster-level configurations such as index templates, shared ingest pipelines, or ILM policies should not be assumed to restore automatically just because an index was restored. They belong to the cluster state scope or must be restored separately.

### 1.2. Global cluster state

Global cluster state is cluster-level metadata stored in a snapshot when `include_global_state` is enabled. This scope can include components such as:

- Persistent cluster settings.
- Index templates and component templates.
- Ingest pipelines.
- ILM policies.
- Stored scripts.
- Other cluster-level metadata supported by Elasticsearch in the respective version.

Global state describes configurations at the time the snapshot was created. When restoring into a running cluster, configurations with matching names may be replaced by the versions from the snapshot. Therefore, restoring global state has a broad blast radius and must be performed intentionally.

Global cluster state is not a capture of running processes, heap state, network connections, node identities, or the physical topology of the cluster. Those components must be recreated through infrastructure configuration and operational procedures.

### 1.3. Feature state

A feature state is the snapshot unit for the state of an Elasticsearch feature or integrated component. It typically includes the system indices and metadata managed by that feature.

Some feature states that may appear depending on version, plugins, and installed features:

| Feature state | Examples of managed state |
|---|---|
| `security` | Native users, roles, role mappings, API keys, and security metadata stored in security system indices |
| `kibana` | Saved objects, dashboards, data views, and Kibana state managed in the corresponding system indices |
| `fleet` | Fleet metadata and agent management state if the feature is supported |
| Other feature states | State of features or plugins advertised by the running version |

Feature state names and data scopes can vary across versions. Query the actual list of feature states on the cluster:

```http
GET /_features
```

Use the exact names returned by the API when creating or restoring snapshots. Do not guess feature state names from system index names.

Feature states are managed according to each feature's contract. When recovering Security or Kibana, prefer the feature state mechanism rather than operating directly on system indices such as `.security-*` or `.kibana_*`. This lets Elasticsearch handle component metadata and compatibility rules.

### 1.4. Scope comparison

| Scope | Primary data | How to select | Restore risks |
|---|---|---|---|
| Index data | Documents, mappings, settings, index aliases | `indices` | Index name conflicts and application data changes |
| Global cluster state | Cluster-level configurations and metadata | `include_global_state` | Overwriting templates, pipelines, ILM, and persistent settings |
| Feature state | System indices and feature metadata | `feature_states` | Replacing Security, Kibana, or corresponding feature state |

A single snapshot can contain multiple scopes. During incident investigation, identify which index data, whether global state, and which feature states are in the snapshot before executing a restore.

## 2. Designing snapshots for system state

### 2.1. Auditing components to protect

Before creating snapshots, inventory the components the cluster uses:

- Application indices and data streams.
- Index templates, component templates, and dynamic templates.
- Ingest pipelines and stored scripts.
- ILM policies and data stream configurations.
- Persistent cluster settings.
- Feature states for Security, Kibana, and other features.
- Aliases, lifecycles, and dependencies relied upon by applications.

You can gather information using these APIs:

```http
GET /_features
GET /_cluster/settings?include_defaults=false
GET /_index_template
GET /_component_template
GET /_ingest/pipeline
GET /_ilm/policy
GET /_cat/indices?v
```

These APIs help inventory current state and cross-check after restoration. They do not replace snapshots, but they help define the scope to protect and establish verification evidence.

### 2.2. Creating an application data snapshot

Example creating a snapshot for application indices while excluding global cluster state and feature states:

```http
PUT /_snapshot/production_repo/orders-data-20261129
{
  "indices": "orders-*",
  "include_global_state": false,
  "feature_states": ["none"]
}
```

This type of snapshot is suitable when the goal is restoring application data into a cluster that already has its own configuration. During restore, it does not pull templates, pipelines, or system state from the source cluster.

### 2.3. Creating a snapshot with global cluster state

If you need to save cluster-level configuration for disaster recovery, enable `include_global_state`:

```http
PUT /_snapshot/production_repo/cluster-config-20261129
{
  "indices": "orders-*",
  "include_global_state": true
}
```

Global state in the snapshot reflects the time the snapshot was created. If templates or pipelines were changed afterward, restoring an older snapshot can revert configurations to an earlier version. Record snapshot timestamps and configuration change procedures so impact can be evaluated.

### 2.4. Snapshotting feature states separately

You can create a snapshot focused on one or more feature states without including global state or application data indices:

```http
PUT /_snapshot/production_repo/system-features-20261129
{
  "indices": [],
  "include_global_state": false,
  "feature_states": ["security", "kibana"]
}
```

The example above assumes the cluster advertises both feature states. If `GET /_features` does not return a name, omit that name or check installed plugins and the deployed version.

For critical environments, maintain snapshot policies sufficient to recover both application data and system state. Never rely solely on an index data snapshot and assume all configurations and system indices are protected.

## 3. Restoring global cluster state

### 3.1. When should you restore global state?

Restoring global state is appropriate when a new cluster is rebuilt after a disaster and needs cluster-level configuration restored from a snapshot. It can also be useful when reverting multiple templates, pipelines, ILM policies, and persistent settings to a known point.

Do not restore global state merely to recover a single accidentally deleted index. In that case, restore the index data and set `include_global_state: false` to limit blast radius.

Before restoring global state into a running cluster, check:

- Whether the target cluster is on the same version or a compatible version per snapshot restore rules.
- Whether templates, pipelines, policies, or settings share names with different contents.
- Whether persistent settings in the snapshot still suit the target topology and hardware.
- Whether applications or automation are overwriting configurations during restore.
- Whether current configurations should be backed up for manual rollback.

### 3.2. Restoring global state

Example restoring only global state from a snapshot without restoring index data or feature states:

```http
POST /_snapshot/production_repo/cluster-config-20261129/_restore?wait_for_completion=true
{
  "indices": [],
  "include_global_state": true,
  "feature_states": ["none"]
}
```

This request requires a snapshot containing global state. After completion, inspect cluster-level configurations:

```http
GET /_cluster/settings?include_defaults=false
GET /_index_template
GET /_component_template
GET /_ingest/pipeline
GET /_ilm/policy
```

Compare configuration names and contents against the inventory or baseline configuration. Verify that persistent settings still fit the target cluster's node count, data tiers, disk watermarks, and operational policies.

### 3.3. Risks of bringing global state to another cluster

Global state created from a source cluster may contain configurations unsuitable for the target cluster. For example:

- Allocation-related persistent settings may not fit new data tiers.
- Old templates may cause new indices to be created with undesired mappings or shard counts.
- Ingest pipelines may reference processors or scripts that do not exist in the target cluster.
- ILM policies may move indices to tiers not yet deployed.
- Stored scripts or shared configurations may be incompatible with the application version.

Therefore, for a new cluster, consider restoring index data and selectively applying configurations via APIs or infrastructure-as-code instead of applying the entire global state. When restoring full configuration is required, treat it as a cluster-wide change and verify each component after restore.

## 4. Restoring feature states and system components

### 4.1. Why do feature states need a separate workflow?

System indices are managed by Elasticsearch or an integrated feature. They can have internal mappings, aliases, lifecycles, and formats that change across versions. Manually recreating or directly restoring system indices can corrupt metadata or create inconsistent states.

Feature states bundle related system indices and metadata into a meaningful unit of recovery. Elasticsearch can apply feature-specific checks and handling during restore.

Before restoring, determine:

- Whether the feature state exists in the snapshot.
- Whether the target cluster supports that feature.
- Whether the feature version on the target cluster is compatible with the snapshot.
- Whether service components need to stop or pause writes during restore.
- Which data or configurations the restore will replace.

### 4.2. Restoring the Security feature state

The Security feature state can contain authentication and authorization information such as native users, roles, role mappings, and API keys stored in Security-managed system indices.

Example restoring only the `security` feature state:

```http
POST /_snapshot/production_repo/system-features-20261129/_restore?wait_for_completion=true
{
  "indices": [],
  "include_global_state": false,
  "feature_states": ["security"]
}
```

Restoring Security can replace current users and permissions with the state from the snapshot. Before proceeding:

1. Confirm the snapshot contains the Security feature state and was created from a compatible version.
2. Identify a backup administrative account and access method for the target cluster.
3. Document an emergency access plan in case current credentials are replaced.
4. Coordinate services and restore steps according to the guide for your Elasticsearch version.
5. After restore, verify authentication, roles, role mappings, and API keys using a verified administrative account.

Do not use Security restore as a way to synchronize users between two live clusters without evaluating the impact on existing API keys, service accounts, tokens, and credentials.

### 4.3. Restoring the Kibana feature state

The Kibana feature state can contain saved objects, dashboards, visualizations, data views, alerting metadata, and related state managed by that Kibana version in system indices.

Example restoring the `kibana` feature state:

```http
POST /_snapshot/production_repo/system-features-20261129/_restore?wait_for_completion=true
{
  "indices": [],
  "include_global_state": false,
  "feature_states": ["kibana"]
}
```

When restoring Kibana state, coordinate with the Kibana service to avoid concurrent writes to system indices. Depending on the version and enabled features, you may need to stop Kibana or follow Elastic's maintenance procedure. After restore, restart the service if required by the workflow and verify saved objects, dashboards, data views, alerts, and access permissions.

The Kibana feature state must be compatible with the target Kibana/Elasticsearch version. Never use a snapshot from a newer version to overwrite the state of an older version.

### 4.4. Other system components

Fleet, ML, Transform, or other features may manage their own system indices and metadata. Recovery procedures must follow the feature state names advertised by `GET /_features` and the corresponding documentation for the deployed version.

Some components also depend on external configurations outside Elasticsearch, such as agents, connectors, external credentials, model artifacts, or host configuration files. Feature state snapshots do not automatically restore these external resources. Inventory dependencies and recover them via separate procedures.

### 4.5. Verification after restoring feature states

After restore, check feature states and cluster status:

```http
GET /_features
GET /_cluster/health
GET /_cat/indices?v
```

Then verify from the component's UI or API:

- Security: login, native users, roles, role mappings, and required API keys.
- Kibana: saved objects, dashboards, data views, and access permissions.
- Fleet: agent enrollment, policies, and agent management status.
- ML or Transform: job status, configurations, and ability to resume per the feature's workflow.

Cluster status `green` only indicates that primary and replica shards are allocated as required. It does not prove every saved object, credential, or feature workflow works properly. Feature-level checks are required.

## 5. Restoring an index without changing system state

When you only need to recover application data, set `include_global_state: false` and exclude feature states. You can rename the index during restore to compare data before switching aliases.

Example recovering `orders-000123` as `recovered-orders-000123`:

```http
POST /_snapshot/production_repo/orders-data-20261129/_restore?wait_for_completion=true
{
  "indices": "orders-000123",
  "include_global_state": false,
  "feature_states": ["none"],
  "rename_pattern": "orders-(.+)",
  "rename_replacement": "recovered-orders-$1"
}
```

After restore:

1. Verify the new index was created and primary shards are active.
2. Compare document counts, mappings, settings, and representative queries.
3. Compare data with the current index or original data source.
4. Verify whether aliases and applications still point to the old index.
5. Only switch aliases after confirming the data was recovered accurately.

Verification examples:

```http
GET /_cat/indices/recovered-orders-000123?v
GET /recovered-orders-000123/_mapping
GET /recovered-orders-000123/_settings
GET /recovered-orders-000123/_count
```

Restoring an index to a different name allows validation without overwriting the live index. If the original index still exists with the same name, Elasticsearch will report a conflict during direct restore; decide clearly whether to delete, close, or rename the existing index under a controlled plan.

## 6. Disaster cluster recovery procedure

A new cluster must be recovered in sequence so data, configurations, and system components work together.

### Step 1: Define recovery objectives

Specify RPO (maximum acceptable data loss) and RTO (maximum time to restore service). Identify the appropriate snapshot, indices to recover, required feature states, and cluster configurations to rebuild.

### Step 2: Prepare the target cluster

Stand up the cluster with a compatible version, appropriate node roles, and data tiers. Install required plugins and configure security, TLS, filesystems, and networking. Ensure disk capacity suffices for restored data, replica recovery, and segment merges.

Do not rely on snapshots to replace infrastructure provisioning. Snapshots do not automatically create VMs, nodes, disks, networks, certificates, secrets, or plugins on the target cluster.

### Step 3: Register the repository and verify the snapshot

Register the repository on the target cluster. If the same repository is accessed by multiple clusters, configure the restore cluster in read-only mode to prevent multiple clusters from writing metadata to one repository simultaneously.

Example with a filesystem repository configured and mounted on relevant nodes:

```http
PUT /_snapshot/production_repo
{
  "type": "fs",
  "settings": {
    "location": "/mnt/es-snapshots",
    "readonly": true
  }
}
```

Verify the repository and snapshot:

```http
POST /_snapshot/production_repo/_verify
GET /_snapshot/production_repo/_all
GET /_snapshot/production_repo/cluster-config-20261129
```

The filesystem path in the example must be allowed in `path.repo` and mounted properly on eligible nodes. For object storage, use the repository plugin and credentials provisioned according to infrastructure security policy.

### Step 4: Decide global state and feature state scope

If the target cluster is newly built and needs old configurations recovered, evaluate restoring global state. If only the new environment's standard configuration is needed, keep current global state and deploy templates, pipelines, and ILM policies from managed configuration sources.

Explicitly select feature states to recover. Do not restore all feature states if only one component failed or if the target cluster has newer system data that must be preserved.

### Step 5: Restore data and system state

Restore index data, global state, and feature states according to the plan. When possible, recover application indices first under a new name, verify data, and then switch aliases. Restore feature states during a maintenance window and coordinate with dependent services.

If you need to restore global state and feature states from the same snapshot, verify how the API selects scopes for your Elasticsearch version. You can split operations to control precisely what gets replaced.

### Step 6: Verify cluster and applications

Monitor shard allocation, recovery, and cluster health:

```http
GET /_cluster/health?wait_for_status=yellow&timeout=10m
GET /_cat/recovery?v
GET /_cat/shards?v
GET /_cluster/pending_tasks
```

Once shards are ready, verify mappings, settings, aliases, templates, pipelines, ILM, and feature states. Run business queries, check access permissions, and verify application integrations.

### Step 7: Re-open traffic

Only open traffic after data, permissions, and dependent components have been verified. Monitor application errors, indexing rejections, search latency, shard relocation, and feature operation during the initial post-recovery period.

## 7. Version compatibility and limitations to know

Snapshots are an internal data format tied to the Elasticsearch version. Restore rules depend on the snapshot creation version, target cluster version, and feature state type.

Operational rules:

- Never restore a snapshot from a newer version into an older cluster.
- Check the official snapshot compatibility matrix before restoring across minor or major versions.
- For major version upgrades, follow supported upgrade procedures; do not treat snapshot restore as a cluster downgrade method.
- Plugins or feature states may require compatible plugins and versions on the target cluster.
- Snapshots may contain metadata or system indices incompatible with features changed in newer versions.
- Restoring global state can bring back old configurations and affect the entire cluster.

If you need to move data between incompatible major versions, consider remote reindex, application-level export/import, or supported migration workflows instead of attempting to restore an incompatible snapshot.

## 8. Common recovery mistakes

- **Restoring only index data and expecting templates and pipelines to appear automatically:** check global state or redeploy cluster-level configurations.
- **Restoring global state into a cluster that already has newer configurations:** templates, pipelines, and persistent settings can be replaced. Compare before and after restore.
- **Ignoring feature states:** system components may lack saved objects, credentials, or metadata even when application indices are restored.
- **Restoring system indices directly:** can break internal metadata. Use feature states or feature-provided recovery procedures.
- **Restoring Security without preparing administrative access:** old user and role states can replace current credentials. Prepare emergency accounts and access methods.
- **Leaving Kibana writing during Kibana state restore:** can create conflicts or unexpected changes. Coordinate maintenance windows and version guidance.
- **Not setting the repository to read-only on the restore cluster:** multiple clusters writing to one repository can make snapshot metadata inconsistent.
- **Checking only cluster health:** green does not prove dashboards, roles, API keys, or feature workflows work.
- **Skipping version checks:** the snapshot may be incompatible with the target cluster or plugins.
- **Opening traffic too early:** applications may invoke pipelines, aliases, or permissions not yet fully restored.

## 9. Hands-on exercise

Suppose a production cluster has `orders-*` indices, custom templates and pipelines, Security native users, and Kibana dashboards. An incident destroys the cluster, while the snapshot repository remains intact.

Perform the lab exercise on a test cluster:

1. Call `GET /_features` and record the feature states available on the source cluster.
2. Create a snapshot of `orders-*` data with global state disabled and feature states excluded.
3. Create a separate global state snapshot.
4. Create a feature state snapshot for Security and Kibana if supported.
5. Stand up a target cluster with a compatible version and register the repository in read-only mode.
6. Restore `orders-*` indices under a new name, verifying document counts and mappings.
7. Restore global state in the lab environment, comparing templates, pipelines, and ILM policies before and after.
8. Restore only the Security feature state, verifying users and roles.
9. Restore only the Kibana feature state following appropriate maintenance procedures, verifying dashboards and saved objects.
10. Record the duration of each step, errors encountered, and total time until the application can serve requests.

Answer these questions:

- Why doesn't an index data snapshot guarantee recovery of templates and ingest pipelines?
- When should `include_global_state: false` be set?
- How does a feature state differ from an individual system index?
- Why can restoring Security cause current accounts to lose access?
- When should Kibana be stopped before restoring the Kibana feature state?
- Why should a shared repository be registered read-only on a recovery cluster?
- What checks must pass before opening traffic?

## 10. Cluster state and feature state recovery checklist

- [ ] Snapshot, source version, and target cluster version are identified.
- [ ] Repository is checked and snapshot readability is verified.
- [ ] Index data, global state, and feature states needing recovery are inventoried.
- [ ] Which global state configurations are permitted to be overwritten is determined.
- [ ] Feature states are verified to be supported by the target cluster.
- [ ] Emergency administrative access is prepared before restoring Security.
- [ ] Dependent services such as Kibana are coordinated in a maintenance window.
- [ ] Repository is registered read-only when shared with another cluster.
- [ ] Index conflicts are checked and renaming is used when parallel recovery is needed.
- [ ] Mappings, settings, aliases, templates, pipelines, and ILM are verified.
- [ ] Shard recovery, cluster health, and pending tasks are checked.
- [ ] Login, permissions, dashboards, and per-feature workflows are verified.
- [ ] Business queries and application integrations are tested before opening traffic.
- [ ] Actual RPO, RTO, and improvement steps are recorded.

Restoring cluster state, feature states, and system components requires a scope-driven plan. Index data brings documents back; global state returns cluster-level configurations to the snapshot point; feature states restore metadata and system indices of each feature. By selecting the right scope, verifying compatibility, and validating at the application level, recovery keeps both data and cluster behavior under control.
