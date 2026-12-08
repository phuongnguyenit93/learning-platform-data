# Choosing Rolling Upgrade or Migrating to a New Cluster

When upgrading Elasticsearch, operations teams typically choose between a **rolling upgrade** on the existing cluster and **migrating to a new cluster**. A rolling upgrade replaces nodes one by one within the same cluster, keeping endpoints and most of the topology unchanged. Migrating to a new cluster provisions an independent environment at the target version and shifts data and traffic over using a blue-green strategy.

Neither option is universally best for every system. Rolling upgrades generally lower infrastructure costs and avoid copying all data, but they are constrained by supported upgrade paths, cross-version compatibility, and cluster capacity while operating in a mixed-version state. A new cluster requires extra resources and a data synchronization pipeline, yet enables independent testing, topology changes, major configuration overhauls, and rollback by switching endpoints back to the old environment if data is properly synchronized.

## 1. Comparing the Two Strategies

| Criterion | Rolling Upgrade | Migration to a New Cluster |
|---|---|---|
| Infrastructure | Upgrade nodes on the existing cluster | Provision a separate target cluster |
| Application endpoint | Usually remains unchanged | Requires updating endpoints, service discovery, or client config |
| Data | Kept in place; no full data copy needed | Requires snapshot/restore, reindex, CCR, CDC, or ETL |
| Downtime | Usually avoids cluster-wide downtime if upgrade path supports it | Can be near-zero downtime with proper sync and cutover |
| Capacity | Requires headroom while a node stops and shards relocate | Requires capacity for both old and new clusters during transition |
| Topology changes | More limited; typically preserves cluster identity/topology | Can change node types, shard strategy, tiers, network, and security design |
| Testing target version | Hard to fully isolate from live workloads | Can run isolated tests on the new cluster |
| Rollback | Cannot simply downgrade a node; usually requires restore or a new cluster | Can revert to old cluster if retained and new writes are synced |
| Main complexity | Quorum, shard allocation, mixed-version compatibility | Data consistency, dual running, catch-up, and cutover |

A rolling upgrade fits when Elasticsearch supports the upgrade path, the cluster is healthy, topology has sufficient headroom, and no major architectural changes are needed. Cluster migration fits when crossing major versions without a direct rolling path, changing infrastructure substantially, switching regions/clouds, splitting tenants, or needing isolated target testing.

```mermaid
flowchart TD
    A[Assess source and target versions] --> B{Supported rolling upgrade path?}
    B -->|No| C[Choose new cluster or intermediate upgrade step]
    B -->|Yes| D{Cluster healthy and enough capacity?}
    D -->|No| C
    D -->|Yes| E{Major topology, security, or data layout changes?}
    E -->|Yes| C
    E -->|No| F[Rolling upgrade]
    C --> G[Provision target cluster]
    G --> H[Migrate data and sync changes]
    H --> I[Validation and cutover]
    F --> J[Verify each node and cluster health]
    I --> K[Monitor and keep rollback plan]
    J --> K
```

## 2. Starting from the Compatibility Matrix and Upgrade Path

Before choosing an approach, determine accurately:

- Current Elasticsearch version on every node.
- Target version and any mandatory intermediate versions.
- Upgrade type: patch, minor, or major.
- Versions of Kibana, Java runtime, Java API Client, Logstash, Beats, ingest plugins, and third-party plugins.
- Features deprecated or removed in the target version.
- Snapshot version and restore compatibility with the target version.
- Mixed-version cluster requirements during rolling upgrade.

Upgrade paths are version-specific. Do not assume you can jump straight from any older version to the latest release. For major upgrades, you may have to upgrade through the final minor release of the current major or through an intermediate major according to the support matrix. Check the upgrade documentation for the exact source/target pair before writing the runbook.

Rules to uphold:

1. Never downgrade a node or cluster by reinstalling an older version onto a data path written by a newer version.
2. Never leave a cluster in a mixed-version state longer than the supported upgrade window.
3. Never upgrade plugins without a compatible build for the target Elasticsearch version.
4. Never assume REST APIs, mapping behavior, query semantics, or default settings stay identical across major versions.
5. Never use a snapshot from a newer version to restore into an older version.

If the upgrade path requires an intermediate step, treat each step as a separate release: backup, verify, upgrade, validate, then proceed.

## 3. Evaluating the Cluster Before Upgrading

A rolling upgrade is safe only if the cluster can tolerate each node leaving the cluster in turn. Before starting, inspect cluster health, node roles, shard allocation, and resources.

```http
GET _cluster/health
GET _cat/nodes?v&h=name,ip,node.role,master,version,heap.percent,ram.percent,cpu,load_1m
GET _cat/shards?v
GET _cat/allocation?v
GET _cluster/settings?include_defaults=true
```

Typical prerequisites to meet:

- Cluster is `green` before upgrading, unless the runbook explicitly documents an approved exception.
- No unassigned primary shards or unresolved shard failures.
- Enough free disk space for relocation, merges, and recovery.
- No nodes currently restarting, other rolling operations, or abnormal shard relocations.
- Master-eligible nodes maintain quorum when one node stops.
- Remaining data nodes have enough CPU, heap, disk, and network capacity to absorb load while one node is offline.
- Replicas and allocation awareness are configured appropriately for the topology.
- Latest snapshot is complete and accessible from the repository.

A persistently `yellow` cluster should not be treated as normal for starting an upgrade. If replicas are unassigned due to missing nodes or allocation filters, investigate and resolve the cause first.

## 4. Shared Preparation for Both Approaches

An upgrade should coordinate application, data, security, and operational plans together.

### Backups and Recoverability

Create a snapshot using a tested repository. Verify the snapshot completed, target indices are included, necessary feature states are selected, and the restore procedure has been tested in an equivalent environment.

```http
PUT _snapshot/production-repo/pre-upgrade-2026-11-29?wait_for_completion=true
{
  "indices": "*,-.ds-logs-temp-*",
  "include_global_state": true
}
```

The example above only illustrates creating a snapshot; index patterns, global state, and feature states must be selected per policy. Do not blindly restore all system indices or global state onto an active cluster with existing data without understanding the impact.

Inspect the snapshot:

```http
GET _snapshot/production-repo/pre-upgrade-2026-11-29
GET _snapshot/production-repo/_all
```

Snapshots are not instant rollback. Restoring can take significant time, and some cluster configurations are not stored in index snapshots. If RTO is tight, rehearse restore ahead of time or prepare a standby cluster.

### Deprecations and Breaking Changes

Before a major upgrade:

- Enable and collect deprecation logs long enough to cover realistic workloads.
- Run Upgrade Assistant if provided by your Kibana/Elasticsearch version.
- Check deprecated settings, APIs, query types, mapping types, and scripting behavior.
- Check index compatibility and indices requiring reindexing.
- Run representative queries on a test environment running the target version.

Do not verify only that startup succeeds. Applications may start while queries, ingest pipelines, security roles, or dashboards exhibit altered behavior.

### Plugins and Clients

List plugins by node role and confirm compatible versions. Plugins typically must match the Elasticsearch version on each node; a node with a missing or mismatched plugin version may fail to start.

Check clients:

- Java API Client and low-level REST client.
- Spring Data Elasticsearch and Spring Boot BOM.
- Logstash output/input plugins, Beats/Agent, and connectors.
- Proxies, load balancers, TLS truststores, certificates, and API keys.
- Backup, monitoring, alerting, and deployment automation tools.

Test clients against the target version before upgrading production. Read release notes to catch renamed APIs, removed request parameters, or changed default behaviors.

## 5. Rolling Upgrade: How It Works and Prerequisites

A rolling upgrade replaces each node in the cluster with the new version while remaining nodes continue serving traffic. During the transition, the cluster can contain both old and new node versions if that version pair is supported.

Key conditions:

- The upgrade path allows direct rolling upgrade between the two versions.
- Cluster health and shard allocation are sufficiently stable.
- Multiple nodes are never stopped simultaneously to the extent of losing master quorum or data copies.
- Remaining nodes have sufficient capacity to serve requests and recover shards.
- Every node has compatible plugins before restarting.
- Upgraded nodes can join the cluster and communicate with remaining-version nodes during the mixed-version phase.

Rolling upgrade does not mean zero impact. When a node stops, shards may become temporarily unassigned, replicas may recover, request latencies may increase, and capacity drops. Perform one node at a time and wait for cluster stabilization before continuing.

## 6. Rolling Upgrade Runbook

### Step 1: Record Initial State

Save cluster health, node list, shard allocation, cluster settings, plugin list, and snapshot ID. Record baseline metrics such as search/indexing latency, throughput, rejected requests, and JVM heap.

```http
GET _cluster/health
GET _cat/nodes?v
GET _cat/shards?v
GET _nodes/plugins
GET _cluster/settings?include_defaults=true
```

### Step 2: Reduce Unnecessary Shard Relocation While Stopping a Node

In some rolling upgrade runbooks, allocation is temporarily set to `primaries` to prevent Elasticsearch from needlessly relocating replicas while a node is down:

```http
PUT _cluster/settings
{
  "persistent": {
    "cluster.routing.allocation.enable": "primaries"
  }
}
```

This is a temporary setting. It does not replace ensuring primary shards have safe copies, and it must not be left enabled after the upgrade. Follow the exact procedure for your target version and topology; some environments may keep default allocation or adjust settings specifically.

### Step 3: Stop and Upgrade One Node

For the selected node:

1. Perform a graceful shutdown via your service manager or container orchestrator.
2. Confirm the node has left the cluster.
3. Install the target Elasticsearch version and matching plugins according to your platform's procedure.
4. Keep the data path and node configuration per upgrade instructions; do not delete the data directory.
5. Start the node.
6. Check startup logs, plugin loading, TLS, discovery, and cluster join.

Node upgrade order by role must follow the documentation for the version in use. Regardless of order, never stop more master-eligible nodes than quorum permits, and never stop multiple data nodes simultaneously if it causes shard unavailability.

### Step 4: Wait for the Node to Join and Shards to Stabilize

```http
GET _cat/nodes?v
GET _cluster/health?wait_for_status=green&timeout=10m
GET _cat/shards?v
```

Confirm the node runs the target version, required shards are active, no new allocation failures occurred, and request latency returns to acceptable levels. If the cluster does not recover, halt the rollout and investigate; do not move on to the next node.

### Step 5: Re-enable Allocation

Once the node is back and verified, restore allocation if temporarily disabled:

```http
PUT _cluster/settings
{
  "persistent": {
    "cluster.routing.allocation.enable": "all"
  }
}
```

Wait for relocations/recoveries to finish and the cluster to return to its target state before moving to the next node. If this persistent setting previously held a value other than `all`, restore that original value rather than overwriting arbitrarily.

### Step 6: Repeat for Remaining Nodes

Proceed one node at a time, following the supported role order. After each node:

- Confirm version and node roles.
- Check master stability and cluster health.
- Check shard allocation/recovery.
- Monitor error rates, latency, and thread pool rejections.
- Halt the rollout if signs of cluster degradation appear.

### Step 7: Post-Rolling-Upgrade Verification

Once all nodes run the target version:

```http
GET _cat/nodes?v&h=name,version,node.role,master
GET _cluster/health
GET _cat/shards?v
GET _nodes/plugins
```

Run search/index/bulk smoke tests, and check ingest pipelines, security authentication/authorization, snapshot jobs, monitoring, and applications. Confirm no old-version nodes remain, plugin versions are synchronized, and the cluster has returned to expected capacity.

## 7. When Is a Rolling Upgrade Unsuitable?

Choose a new cluster if one or more conditions apply:

- The upgrade path does not support a direct rolling upgrade.
- Major changes are needed to shard counts, node roles, data tiers, storage, or network topology.
- Moving to different hardware, cloud providers, regions, or security boundaries.
- The existing cluster lacks capacity to lose a node during upgrade.
- Load and query testing on the new version is needed without affecting production.
- Broad mapping/analyzer changes require controlled reindexing.
- You want the old environment available for rollback during an observation window.

A new cluster requires managing two environments concurrently. Prepare DNS, TLS certificates, API keys, firewalls, remote cluster connectivity, snapshot repositories, index templates, ILM, ingest pipelines, and client configurations before transferring data.

## 8. Migrating to a New Cluster: Blue-Green Model

A blue-green migration maintains both the old cluster (blue) and the new cluster (green) over an overlap period. Data is migrated to green, ongoing changes stay synchronized, and applications switch traffic over to green.

```mermaid
flowchart TD
    APP[Application] --> BLUE[Blue cluster - current]
    BLUE -->|snapshot / reindex / CCR / CDC| GREEN[Green cluster - target]
    SOURCE[Source of truth / CDC] --> GREEN
    GREEN --> TEST[Validation, load test, security test]
    TEST --> BARRIER[Catch up to cutover watermark]
    BARRIER --> SWITCH[Switch application endpoint]
    SWITCH --> APP2[Application on green]
    BLUE -.->|retained for rollback window| ROLLBACK[Rollback target]
```

Aliases exist only within the scope of a single cluster. An alias `products-read` on blue does not automatically redirect traffic to green. When switching clusters, applications must update endpoints or service discovery/load balancers; inside the green cluster, you still need to create local aliases with the same logical names if applications rely on aliases.

## 9. Choosing a Data Migration Method

| Method | Best When | Key Considerations |
|---|---|---|
| Snapshot/restore | Fast index transfer needed and snapshot version is compatible with target cluster | Check version compatibility, feature states, global state, and restore conflicts |
| Remote reindex | Transferring documents between clusters with optional data transformation | Create target mappings/settings beforehand; requires catch-up for new writes |
| Cross-cluster replication (CCR) | Near-realtime follower needed while blue keeps accepting writes | Requires license/feature support and version compatibility; handle follow/unfollow and cutover |
| CDC/outbox + bulk writer | Tight control over events, transforms, and consistency needed | Needs durable log, ordering, checkpoints, retries, and tombstones |
| Logstash/ETL | Pipeline transforms, enrichment, or multi-source ingestion needed | Monitor throughput, DLQ, and idempotency |

You can combine snapshots for initial bulk loading with CDC/CCR to sync changes after the snapshot. Choose based on RPO/RTO, data volume, write rate, version compatibility, and transformation needs.

### Snapshot and Restore

Snapshots are efficient for moving data when source/target versions and snapshot formats are compatible. Restore is not a downgrade tool. Typically, a snapshot created on a newer version cannot be restored to an older version; check the snapshot compatibility matrix for your exact versions before using it.

Example restoring selected indices:

```http
POST _snapshot/migration-repo/pre-migration-2026-11-29/_restore
{
  "indices": "products-v1,orders-v1",
  "include_global_state": false,
  "rename_pattern": "(.+)-v1",
  "rename_replacement": "$1-v2"
}
```

Restore can conflict if an index with the same name already exists or is open. Prepare a clean target or rename accordingly. `include_global_state: false` avoids overwriting global configuration on an independently configured cluster; necessary feature states must be handled explicitly per version and application.

Do not assume snapshots automatically transfer all cluster settings, users/roles, API keys, plugins, keystores, TLS certificates, remote cluster settings, or deployment configs. Re-provision these via the new cluster's security procedures.

### Remote Reindex

Remote reindex lets the target cluster pull documents from the source cluster. Create target indices and mappings first, then invoke `_reindex` on the target cluster:

```http
POST _reindex?wait_for_completion=false
{
  "source": {
    "remote": {
      "host": "https://blue-es.example:9200",
      "username": "migration-reader",
      "password": "${MIGRATION_SECRET}"
    },
    "index": "products-v1",
    "size": 1000
  },
  "dest": {
    "index": "products-v2"
  }
}
```

Credential placeholders are illustrative only; never store secrets in files, shell history, or documentation. Use secret injection and TLS CA verification. Configure remote reindex allowlists and network limits according to your running Elasticsearch version.

Remote reindex only copies documents matching a query; it does not automatically copy settings, mappings, templates, ILM, aliases, or changes occurring after the source scan begins. After backfill, use CDC/outbox, CCR, or a catch-up pass so the destination does not go stale.

### Cross-Cluster Replication

CCR maintains follower indices on the target cluster by following leader indices on the source cluster. It fits when near-realtime sync is required while the old cluster still serves writes.

Before choosing CCR:

- Check license and feature availability in deployed versions.
- Check leader/follower version compatibility in the documentation.
- Configure remote cluster connections, TLS, and least-privilege replication roles.
- Monitor follower lag, shard counts, and capacity.
- Define the pause/unfollow/promote or writable-index transition sequence using supported APIs.

CCR replicates index data; it does not replace deploying cluster settings, templates, ILM, security configuration, ingest pipelines, or client endpoints. After cutover, establish clear write ownership so two clusters do not accept unsynchronized writes.

### CDC or Outbox

CDC/outbox fits when data transformations, delete propagation, or explicit event control are required. It requires a consistent watermark, durable event log, stable document IDs, source versions, checkpoints, and duplicate handling. If backfill and CDC run concurrently, use buffering/replay or tested version guards so older snapshots do not overwrite newer events.

## 10. Components to Migrate Beyond Documents

A new cluster can hold accurate documents while applications still fail due to missing operational configuration. Maintain a dedicated inventory:

| Category | Examples | How to Handle |
|---|---|---|
| Index configuration | Mappings, settings, aliases, templates, component templates | Deploy from schema artifacts/migrations |
| Lifecycle | ILM policies, data streams, rollover aliases | Create and test before ingest |
| Ingest | Ingest pipelines, enrich policies, synonym sets | Export/redeploy and verify processor dependencies |
| Security | Users, roles, role mappings, API keys, service tokens | Recreate via security procedures; do not copy secrets arbitrarily |
| TLS/network | CA, node certificates, HTTP certificates, firewalls, DNS | Issue certificates for new endpoints and verify SAN/trust chains |
| Cluster settings | Allocation, remote cluster, monitoring, license | Compare and apply settings compatible with the new topology |
| Kibana | Saved objects, spaces, data views, dashboards, alert rules | Use feature states or version-appropriate export/import |
| Client/application | Endpoints, credentials, retries, timeouts, connection pools | Update configs and test before cutover |
| Observability | Dashboards, alerting, exporters, snapshot monitoring | Hook the new cluster into monitoring before production |

Do not copy old configuration files directly to the new cluster without review. The new cluster may use different node roles, paths, discovery, security, and settings; some settings may no longer exist or may have changed semantics.

## 11. Designing Cutover and Consistency

Before cutover, define which cluster holds write authority. Never let two clusters accept independent writes without a deliberately designed bidirectional sync and conflict resolution mechanism.

A typical cutover sequence includes:

1. Complete initial snapshot/reindex/CCR into green.
2. Begin syncing incremental changes from blue or the source of truth.
3. Run validation on document counts, key sampling, mappings, queries, and security.
4. Measure lag and drain all errors/DLQ items.
5. Establish cutover watermark `T1`; if strict consistency is required, briefly pause writes and wait for consumers to apply up to `T1`.
6. Switch application endpoints, secrets/configs, and service discovery to green.
7. Run read/write smoke tests and monitor error rates/latency.
8. Transfer full write authority only after confirming all writers target the new endpoint.
9. Keep blue read-only or write-disabled during the rollback window.

If an external database remains the source of truth, cutover often involves switching read endpoints to green while CDC keeps updating green. If applications write directly to Elasticsearch, coordinate/pause writers and switch write endpoints synchronously; do not just swap DNS and assume all connection pools refresh immediately.

## 12. Testing the Target Cluster Before Shifting Traffic

Do not rely solely on cluster health. Run a test suite representative of the application:

- Authentication with actual service account credentials.
- Authorization for required indices, aliases, and APIs.
- Key search queries, filters, sorts, aggregations, highlighting, and pagination.
- Index/update/delete/bulk with sample documents.
- Ingest pipelines and enrichment.
- Data streams, rollover, ILM, and retention.
- Snapshot repository and restore tests.
- Client compatibility, timeouts, retries, and connection pools.
- Throughput/latency under production-like load.
- Node failover, replica allocation, and zone awareness.

Verify data:

```http
GET products-v2/_count
GET products-v2/_mapping
GET _cluster/health
GET _cat/shards?v
```

Equal counts do not prove data correctness. Compare IDs, source versions, key fields, partitioned checksums, and business queries. For reindexes with transformations, apply the same transformation rules to the baseline.

## 13. Rollback: Rolling Upgrade vs. Cluster Migration Differences

### Rollback After Rolling Upgrade

Rolling upgrades have no safe "downgrade" button. Once new nodes have written data in the newer format/version, do not reinstall older binaries on the same data path to revert. Reverting to the older version typically requires creating a compatible cluster from an old snapshot or restoring into another environment, then replaying subsequent writes under a separate plan.

Therefore, pre-upgrade snapshots and restore rehearsals are crucial. If the upgrade path has intermediate steps, do not skip snapshots and validation between steps.

### Rollback After Cluster Migration

Rollback can mean switching application endpoints back to blue, but this is safe only while blue has sufficiently fresh data. If green accepted writes after cutover without syncing back to blue, reverting endpoints can lose new writes or serve stale data.

Options:

- Keep blue read-only and sync in parallel during the rollback window.
- Record all post-cutover writes in CDC/outbox to replay back to blue if needed.
- Allow only one write authority at a time with a controlled authority-transfer runbook.
- Define an explicit acceptable RPO if reverse sync is impossible.

Do not delete blue, old snapshots, or migration logs until the rollback window closes and data owners approve cleanup.

## 14. Common Risks

| Risk | Consequence | Mitigation |
|---|---|---|
| Skipping upgrade path | Nodes fail to start or cluster incompatible | Check version matrix and intermediate upgrades |
| Rolling while cluster yellow/red | Loss of fault tolerance or unrecoverable shards | Resolve allocation before starting |
| Stopping multiple master-eligible nodes | Loss of quorum and cluster instability | Upgrade one node at a time; preserve quorum |
| Incompatible plugins | Node startup failure | Pin and test plugins for target version |
| No restore-tested snapshot | No reliable recovery path | Take snapshot and rehearse restore before production |
| Reindex without catching up new writes | Green cluster stale | CDC/CCR/buffer replay and watermarks |
| Copying only documents | Missing templates, ILM, pipelines, security, and aliases | Inventory non-document configuration |
| Uncontrolled global state restore | Overwrites target cluster config | Select global state/feature states intentionally |
| Switching endpoints while clients hold old connections | Some requests still hit blue | Drain/restart/reload clients and verify live endpoints |
| Reverting endpoints while blue is stale | Lost new writes or stale reads | Sync blue or replay events before rollback |
| Spiking traffic on green right after cutover | New cluster overloaded by cold caches or wrong sizing | Warm up caches and ramp traffic incrementally |

## 15. Example Decision Matrix

| Scenario | Preferred Option to Evaluate | Decision Criteria |
|---|---|---|
| Patch/minor upgrade, healthy cluster, unchanged topology | Rolling upgrade | Supported upgrade path and sufficient capacity |
| Major upgrade with supported rolling path, stable cluster | Rolling upgrade may fit | Deprecations, plugins, and client compatibility resolved |
| Upgrade path disallows direct rolling | New cluster or intermediate upgrade step | Choose based on snapshot/reindex compatibility and downtime |
| Moving to another cloud/region | New cluster | Network, snapshot/CDC throughput, and endpoint cutover |
| Major shard count or data tier change | New cluster | Suitable reindex/restore and validation capacity |
| Existing cluster lacks capacity for node loss | New cluster | Capacity available to run blue and green in parallel |
| Fast post-cutover rollback required | Blue-green | Blue retained and writes synced/replayed |

## 16. Production Checklist

**Before choosing a strategy**

- [ ] Source version, target version, and supported upgrade path recorded.
- [ ] Compatibility checked for plugins, Kibana, clients, and integrations.
- [ ] RPO/RTO, write downtime, capacity, and rollback requirements defined.
- [ ] Cluster health, master quorum, shard allocation, and disk checked.
- [ ] Completed snapshot and restore rehearsal exist.
- [ ] Deprecation logs collected and breaking changes resolved.

**If rolling upgrade**

- [ ] Runbook covers each node role and upgrade order per version docs.
- [ ] Stop only one node at a time while maintaining master quorum.
- [ ] Capacity available for relocation/recovery and remaining workload.
- [ ] Plugins installed at matching version before node starts.
- [ ] Node version, cluster health, and shard state verified after each node.
- [ ] Allocation settings restored to original values.
- [ ] No old nodes or unresolved errors remain after rollout.

**If migrating to a new cluster**

- [ ] Green cluster has settings, mappings, templates, ILM, pipelines, and security.
- [ ] Snapshot/reindex/CCR method compatible with versions and licenses.
- [ ] Initial data and delta changes synced up to cutover watermark.
- [ ] Updates/deletes, duplicates, and ordering handled.
- [ ] Queries, ingest, security, snapshots, and performance verified on green.
- [ ] Endpoints, certificates, API keys, and client pools ready.
- [ ] Write authority clearly assigned; no two independent writers.
- [ ] Blue retained with sync/replay mechanism for rollback.

**After cutover**

- [ ] Read/write smoke tests pass against the new endpoint.
- [ ] Monitor latency, error rate, rejections, shard health, and CDC lag.
- [ ] Confirm all applications/workers switched endpoints.
- [ ] Retain snapshots, blue cluster, and migration logs through the rollback window.
- [ ] Clean up only after data owner confirmation.

Rolling upgrades fit healthy clusters when versions allow upgrading nodes one by one within the same cluster. A new cluster fits when topology changes, isolated testing, or a clear blue-green rollback path are required. Base the decision on the compatibility matrix, RPO/RTO, capacity, write synchronization, and recoverability—not merely on which option has fewer deployment steps.
