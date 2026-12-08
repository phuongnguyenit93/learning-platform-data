# Migrating from Self-Managed to Managed Services and Evaluating Limits

Moving Elasticsearch from self-managed infrastructure to a managed service reduces server provisioning, node installation, OS patching, and platform maintenance work. In return, operations teams must work within the configuration boundaries, features, quotas, and procedures permitted by the provider. Consequently, a cluster running stably on dedicated servers cannot always move as-is to a managed service.

The goal of migration is preserving data and business behavior, meeting performance and security requirements, and clearly understanding post-migration operational responsibilities. Before choosing a migration strategy, inventory the workload, confirm target service limits, and test critical flows in a representative environment.

## Objectives

After this lesson, you will be able to:

- Distinguish between self-managed Elasticsearch, managed deployments, and serverless services.
- Evaluate target service fit across features, configuration limits, resources, networking, security, and cost.
- Collect production metrics to size the target environment.
- Choose snapshot/restore, cross-cluster replication, remote reindex, or ETL pipelines according to migration requirements.
- Plan final synchronization, cutover, data verification, and rollback.
- Define responsibilities between the application team and the provider after migration.

## 1. Understanding Differences Between Self-Managed and Managed Services

In self-managed Elasticsearch, your team owns or operates servers, operating systems, networks, storage, Elasticsearch processes, node settings, plugins, and upgrade schedules. The team retains deep control over topology and parameters, but bears responsibility for availability, backups, patching, scaling, and recovery.

In a managed service, the provider manages part or most of the infrastructure layer. Users typically interact via a console, management APIs, and service endpoints. Control boundaries depend on the product model:

| Model | Typically Managed by Provider | Still Managed by Customer |
| --- | --- | --- |
| Self-managed | May provide only underlying infrastructure or VMs | OS, Elasticsearch, topology, plugins, backups, security, and full stack operations |
| Managed deployment | Infrastructure, provisioning, partial patching, platform monitoring, and some ops tasks | Deployment sizing, supported configs, data, indices, access control, workloads, backup policies, and applications |
| Serverless managed service | Infrastructure and most compute/storage orchestration are abstracted | Projects, data, schemas, workloads, access control, API/service limits, cost, and integrations |

The label "managed" does not mean the provider handles every component. Read the shared responsibility model to understand who manages Elasticsearch versions, maintenance schedules, backups, restores, encryption, networking, incidents, and support tickets.

A managed deployment may let you pick versions, regions, capacity, and certain node types or settings. Serverless services typically abstract away node and shard topology while enforcing project- or workload-level limits. Exact options differ across Elastic Cloud and individual cloud provider offerings.

If the destination is an Elasticsearch-compatible product operated by another vendor, verify the exact distribution and version. For example, an OpenSearch-based service is not always fully compatible with Elasticsearch; APIs, plugins, security models, queries, snapshots, and clients must be verified separately.

## 2. Defining Requirements Before Selecting a Service

Start from system requirements rather than selecting a service purely on price or convenience. Document these items clearly:

- Data: current storage size, growth rate, retention period, index/data stream counts, and hot/cold ratios.
- Write workload: events per second, document size, bulk size, concurrent writers, ingest pipelines, and latency targets.
- Read workload: queries per second, concurrency, aggregations, sorting, pagination, vector search, and target response times.
- Availability: fault zones, fault-tolerance expectations, maintenance windows, and tolerable disruption.
- Recovery: Recovery Point Objective (RPO), Recovery Time Objective (RTO), snapshot frequency, and restore duration.
- Security: data residency, encryption, private networking, SSO, RBAC, audit logs, secret management, and compliance needs.
- Integrations: applications, client libraries, Kibana, Logstash, Beats, Elastic Agent, Kafka, SIEM, and observability tools.
- Budget: compute, storage, snapshots, network egress, support plans, non-production environments, and ongoing ops effort.

Separate mandatory requirements from nice-to-haves. For instance, private connectivity and a custom plugin may be hard requirements, whereas a custom dashboard can be replaced. This classification filters out unsuitable services early.

## 3. Inventorying the Source Cluster

Before migrating, capture the source cluster's version, state, configurations, plugins, indices, data streams, and workloads. These APIs assist initial collection:

```http
GET /
GET /_cluster/health
GET /_cat/nodes?v
GET /_cat/indices?v&s=store.size:desc
GET /_cat/shards?v
GET /_cluster/stats
GET /_nodes/stats
GET /_nodes/plugins
GET /_index_template
GET /_component_template
GET /_data_stream
GET /_ilm/policy
GET /_ingest/pipeline
```

Some APIs or response fields vary by version and access privileges. Use APIs supported by the source version and store outputs with collection timestamps.

Beyond API outputs, observe metrics across representative peak and off-peak cycles. Capture storage usage, growth rate, indexing rate, search rate, latency, CPU, heap, garbage collection, disk I/O, network traffic, shard counts, shard sizes, and scheduled task runtimes.

Build a per-component inventory:

| Component | Information to Record | Reason |
| --- | --- | --- |
| Cluster and nodes | Versions, topology, node roles, fault zones, resources | Determine upgrade path and target layout |
| Indices and data streams | Mappings, settings, templates, shards, replicas, lifecycle | Prepare matching indices and check limits |
| Plugins | Names, versions, functions, dependencies | Verify availability on target or plan replacements |
| Ingest | Pipelines, processors, enrich, scripts | Check supported processors and config permissions |
| Queries | Query DSL, aggregations, scripts, vector search | Test compatibility and performance |
| Security | Users, roles, API keys, TLS, SSO, audit | Plan recreating identities and permissions |
| Kibana | Saved objects, spaces, alerts, connectors, dashboards | Prepare UI and operational config migration |
| Backup | Repositories, snapshot policies, retention, restore tests | Select data transfer and recovery strategy |

Never put passwords, API keys, or private keys into the inventory. Record only credential types, secret manager locations, and how to issue new ones securely.

## 4. Evaluating Target Service Limits

This step determines whether migration is feasible. Cross-check every source cluster requirement against the target service's documentation—by service tier, region, and version. Never size using quota numbers found on a blog post or in documentation for a different tier.

### Feature and Control Limits

Check these capabilities:

- Plugins: does the service install needed plugins, which versions are supported, and are custom plugins permitted?
- Configuration: which node, cluster, index, and dynamic settings can be set? Which settings are locked or provider-only?
- Nodes and filesystem: is there shell access, filesystem access, custom dictionaries, keystore access, JVM options, or plugin directories?
- Node roles and topology: can ingest, coordinating, master, or data tiers be separated as required?
- APIs and features: are the APIs, queries, aggregations, scripts, transforms, ILM, data streams, vector search, machine learning, and cross-cluster features you use supported?
- Snapshots: which repositories are supported, what are snapshot policies, can source snapshots be restored, and are there size or duration limits?
- Kibana and integrations: are your features, connectors, alerting, and saved objects supported?

A plugin missing on the target service may force redesigning analyzers, ingest pipelines, or applications. If workloads rely on custom analyzers or native libraries, prototype early to avoid discovering incompatibility after moving most of the data.

### Resource and Quota Limits

Review limits on compute, storage, projects/deployments, nodes or capacity units, max storage, shard counts, request sizes, bulk payloads, concurrency, throughput, autoscaling rates, retention, and snapshots. Serverless services may express limits in data volume, workload, ingest/search capacity, or consumption rather than user-managed nodes and shards.

Distinguish three limit categories:

- Hard limits: cannot be exceeded on the current tier or architecture; require redesign or a different service.
- Configurable limits: adjustable via console, management APIs, or provider support requests, sometimes at extra cost.
- Operational recommendations: not hard quotas, though exceeding them degrades performance or raises risk.

Record values, units, applicability scopes, quota-increase procedures, and documentation links for each limit. If public documentation lacks an answer, ask the provider or verify through a supported test; never fill in guessed numbers.

### Network and Security Limits

Confirm the target service meets connectivity requirements from applications and from the source cluster during migration:

- Public endpoints, IP allowlists, private endpoints, VPC/VNet peering, or Private Link.
- TLS versions, CA certificates, hostname verification, and certificate rotation.
- Authentication, API keys, SSO, role-based access control, and administrative permissions.
- Audit logs, encryption at rest, key management, and data residency rules.
- Outbound connectivity needed for snapshot repositories, remote reindex, CCR, or external integrations.
- Connection limits, timeouts, rate limits, request size limits, and abuse protections.

Network paths must allow migration data flow in all required directions. For remote reindex or CCR, verify DNS, firewalls, TLS, authentication, and target service allowlists. Test connectivity from the exact migration runner environment rather than just a developer laptop.

### Operational and Support Limits

Clarify who owns version upgrades, security patches, maintenance, cluster health monitoring, capacity scaling, backups, restores, incident response, and after-hours support. Check maintenance windows, SLAs, support response times, and export capabilities for logs, metrics, and audit events.

Actions that required infrastructure admin access in self-managed environments may become provider support tickets. Build lead times and escalation paths into runbooks so incident response never stalls waiting on permissions you no longer hold.

## 5. Sizing and Cost Forecasting

Do not size the target environment based solely on current index disk usage. Storage capacity, replica counts, retention, write rates, query complexity, and recovery needs all affect required resources.

### Estimating Storage

Calculate primary data size from realistic post-mapping, post-ingest volumes, then add replicas, overhead, growth, and headroom for merges, recovery, or reindexing. A simple planning formula:

`D_plan = D_primary × (1 + R) × (1 + G) + D_overhead`

Where:

- `D_primary` is current or projected post-optimization primary shard size.
- `R` is the replica ratio to maintain.
- `G` is expected growth over the planning horizon.
- `D_overhead` is buffer for operations, merges, restores, or migration.

This formula is only a starting estimate. For serverless or consumption-billed services, billable storage calculations may differ from self-managed disk usage. Use the provider's official calculator and billing definitions.

If the source cluster must stay active during migration, budget for temporary dual-environment capacity and network egress fees. Reindexing can also expand target volume due to changed mappings, replicas, or shard strategies.

### Estimating Compute and Workload

Use hourly and daily metrics to pinpoint peak load. Separate indexing and search to see which workload consumes the most CPU, heap, I/O, and network. Benchmark expensive queries, heavy aggregations, vector search, ingest pipelines, and batch jobs on the target environment.

Do not deduce capacity solely from source core counts or heap size. Managed services may use different hardware, caches, tiering, and autoscaling mechanics. Benchmarks on representative data and queries are a better basis.

### Estimating Total Cost

Total cost should include:

- Compute or capacity for search, ingest, and background jobs.
- Storage for data, replicas, snapshots, and standby copies.
- Network egress, cross-AZ, cross-region traffic, and private links.
- Support plans, security features, observability, and add-ons.
- Development, staging, disaster recovery, and parallel-run overlap windows.
- Residual engineering/ops costs like app refactoring, migration effort, testing, and training.

Compare options over the same time horizon and SLOs. A service with lower unit pricing yet higher required capacity, costlier snapshots, or steep egress fees can cost more overall.

## 6. Choosing a Data Migration Strategy

No single method fits every cluster. The decision depends on source/target versions, data size, tolerable downtime, network, data types, and target service support.

| Method | Best When | Key Checks |
| --- | --- | --- |
| Snapshot and restore | Moving large data volumes while keeping index structures, with a sync window available | Version compatibility, supported repositories, feature states, access rights, and restore capability |
| Cross-cluster replication (CCR) | Continuous sync needed to minimize cutover downtime | Licensing/feature support, versions, remote cluster networking, follower indices, and target limits |
| Remote reindex | Selecting specific indices or transforming documents while pulling from source | Remote connectivity, allowlists, throttling; mappings/index settings must be pre-created |
| Logstash or ETL/API | Transforming, filtering, normalizing, or consolidating from multiple sources | Checkpoints, retries, idempotency, ordering, throughput, and error handling |
| Application-level export/import | Data follows custom business rules or needs per-record control | Speed, completeness, mappings, document IDs, and rerunnability |

### Snapshot and Restore

Snapshots are usually a strong choice for moving large data volumes while preserving index layouts. However, snapshots are not portable raw dumps. Both source and target must support the snapshot format, repository type, and upgrade path.

With managed services, never assume the target can read local directories or internal repositories on the source cluster. You may need an object storage repository supported by both sides, dedicated credentials, and appropriate network policies. Verify exact repository types, access permissions, and registration steps in service documentation.

Plan separately for index data, data streams, templates, feature states, and cluster state. Restore global state only when you understand its impact on target configs. Never assume snapshots transfer all users, roles, API keys, secrets, integration settings, and saved objects as desired. Security objects and service configs often need recreation via management APIs or dedicated migration tools.

### Cross-Cluster Replication

CCR keeps follower indices on the target cluster synced from leader indices on the source cluster. It helps minimize write freezes, though it works only when versions, licenses, topologies, and target services support it. Check remote connection requirements, permissions, follower limits, mappings, index settings, and supported index types.

CCR replicates index data; it does not automatically migrate full cluster configurations, templates, pipelines, users, roles, dashboards, or applications. Those still require separate migration. At cutover, pause or control writes to the leader, wait for followers to catch up, verify, and point applications to the target using a rehearsed procedure.

### Remote Reindex and ETL

Remote reindex fits when pulling documents from the source cluster into prepared target indices. Create mappings, settings, analyzers, and templates on the target before running. Reindexing does not automatically copy all source index settings.

Illustrative remote reindex request; endpoints, auth, and connectivity settings must be adapted to your service version and policies:

```http
POST /_reindex?wait_for_completion=false
{
  "source": {
    "remote": {
      "host": "https://source.example:9200",
      "username": "migration_reader",
      "password": "<secret-managed-outside-request>"
    },
    "index": "orders-v1",
    "size": 500
  },
  "dest": {
    "index": "orders-v2",
    "op_type": "index"
  }
}
```

Never store real credentials in scripts, shell history, or documentation. Grant read-only permissions on source and scoped write permissions on target. Tune batch sizes, slicing, and throttling after measuring load. Monitor tasks, per-document errors, retries, and processed counts; never treat request acceptance as proof the entire migration succeeded.

For ETL or Logstash, design checkpoints and rerun handling. If a job aborts, you must know where to resume and how to avoid duplicate or dropped documents. Use stable document IDs when updates overwrite the same business record.

## 7. Preparing the Target Environment

Before ingesting data, provision a test deployment or project close to production specs. Complete these steps:

1. Select regions and network topologies matching latency, data residency, and app connectivity needs.
2. Select versions and verify compatibility with snapshots, clients, plugins, and migration tools.
3. Configure identities, roles, API keys, TLS, and private connectivity.
4. Create supported index templates, component templates, mappings, analyzers, and ingest pipelines.
5. Configure data tiers, retention, lifecycle, and snapshot policies within service capabilities.
6. Set up monitoring, alerting, log exports, and cost/capacity alert thresholds.
7. Test endpoints from applications, pipelines, and migration runners.

Create separate credentials for applications and migration. Migration credentials should exist only as long as needed, carry least privilege, and be revoked post-cutover.

If the target service restricts a needed setting or plugin, implement an architectural workaround before importing data. Do not wait until apps point at the target to discover an analyzer or pipeline cannot be recreated.

## 8. Executing Migration in Phases

A safe plan divides work into phases with explicit exit criteria.

### Phase A: Pilot Testing and Benchmarking

Select a representative dataset covering large indices, complex mappings, data streams, pipelines, and key queries. Dry-run the full migration method and measure transfer time, indexing rate, restore time, post-migration storage, and incurred costs.

Verify search outputs against baseline business queries. Measure p50, p95, and p99 latencies, throughput, errors, CPU/capacity, and ingest times. Tune sizing and batch sizes based on data.

### Phase B: Initial Sync

Capture snapshots or launch replication/reindex per plan. If applications keep writing to the source, ensure incremental changes are captured and synced. Log start time, index scope, checkpoints, document counts, and errors.

Never run unthrottled migration jobs against production. Set throttling limits to protect the source cluster and monitor live workload impact.

### Phase C: Final Sync and Cutover

Before cutover, announce the change window and confirm dependent teams are ready. A common sequence:

1. Pause writes or place applications into read-only mode per design.
2. Execute the final sync pass or wait for replication catch-up.
3. Verify document counts, sample data, mappings, templates, data streams, and critical queries.
4. Switch endpoints, secrets, or client configurations to the target service.
5. Run smoke tests covering reads, writes, bulk, search, aggregations, and pipelines.
6. Monitor error rates, latency, indexing backlogs, capacity, and spend post-cutover.

While aliases switch indices atomically within one cluster, migrating across two clusters means aliases do not redirect application traffic; update client connection settings or proxy/service discovery layers instead.

Avoid ad-hoc dual-writes. If dual-writing to both clusters is unavoidable, design idempotency, retries, ordering, and reconciliation to prevent divergence. Unreconciled dual-write windows easily produce two inconsistent datasets.

### Phase D: Stabilization and Decommissioning

Keep the source cluster recoverable throughout the agreed rollback window while blocking changes that break reconciliation. Once the target meets stability criteria, revoke migration credentials and update runbooks, backup policies, dashboards, alerts, and operational docs. Decommission the source only after system owners sign off on data and recovery readiness.

## 9. Verifying Data Completeness and Accuracy

Comparing document counts is necessary but insufficient. Two indices with identical counts can still differ in payloads, mappings, or query behavior.

Apply layered verification:

- Scope: all required indices, data streams, backing indices, and aliases exist.
- Counts: compare document counts per index, tenant, or time range.
- Content: sample documents by ID and verify fields, timestamps, nested objects, and key values.
- Structure: compare supported mappings, analyzers, templates, pipelines, lifecycles, and settings.
- Queries: run baseline query suites and compare results, sorts, aggregations, scoring, and pagination.
- Consistency: verify documents created/updated/deleted during final sync.
- Operations: confirm snapshots, restores, alerts, monitoring, and access privileges.

For large datasets, reconcile by partition or time window and compute checksums over stable business fields. Define how to handle documents mutated during verification so checks on different timestamps are not misread as mismatches.

Test specialized flows separately: nested fields, routing, parent-child, vector fields, ingest pipelines, data stream rollovers, and lifecycle actions. Not every source index property transfers automatically during reindexing.

## 10. Rollback and Recovery

Design rollback before cutover. Specify trigger conditions, decision makers, maximum rollback window, and how writes made after switching to the target are handled.

Once the target receives live writes, reverting to the source can lose data. Have one tested strategy ready: reconciled dual-write, replaying changes from logs/event sources, reverse replication if supported, or accepting a read-only window during recovery. Never assume you can reverse CCR or restore snapshots to recover new writes without a concrete plan.

Snapshots and restores are part of recovery planning, not a substitute for a rollback runbook. Actually test restore durations, repository access, version compatibility, and restoring security/integration configs.

## 11. Frequently Overlooked Limits

**Plugins and custom analyzers.** A plugin working on self-managed may be disallowed on a managed service. Check analyzers, tokenizers, token filters, and native extensions tied to plugins.

**Node-level settings.** JVM flags, filesystem paths, bootstrap settings, or network tuning may be locked. Determine whether settings have API/deployment equivalents or require architectural changes.

**Shards and topology.** Serverless offerings may hide shard or node controls. Design indices and workloads around the service's capacity model.

**Snapshots and restores.** Not every repository type or snapshot format is supported by the target. Test restoring a representative snapshot before committing to this path.

**Security and identities.** Users, roles, API keys, SSO, audits, and secrets may live in a separate control plane. Plan permission recreation and credential rotation.

**Kibana and ecosystem.** Dashboards, alerts, connectors, saved objects, and integrations may need separate export/import or reconfiguration.

**Network egress and quotas.** Cross-region data transfers can hit throughput caps or generate large bills. Confirm bandwidth, quotas, and pricing before large-scale migrations.

**Autoscaling and spend.** Autoscaling does not remove every limit. Traffic bursts may still throttle or spike bills; configure budget alerts and load test beforehand.

## 12. Evaluation and Cutover Checklist

- [ ] Target service type, distribution, version, region, and tier confirmed.
- [ ] Mandatory requirements separated from nice-to-haves.
- [ ] Indices, data streams, mappings, templates, pipelines, plugins, queries, and integrations inventoried.
- [ ] Workload measured across representative cycles with growth projections.
- [ ] Feature, configuration, quota, network, security, and support limits cross-checked.
- [ ] Workarounds validated for unsupported plugins or settings.
- [ ] Sizing and cost estimated across storage, compute, snapshots, egress, and parallel run.
- [ ] Migration tested on representative data with measured duration, throughput, errors, and size.
- [ ] Documents, mappings, queries, pipelines, security, and access verified on target.
- [ ] Final sync, cutover, rollback plans, and owners established.
- [ ] Snapshot/restore tested and runbooks, dashboards, and alerts updated.
- [ ] Migration credentials revoked and source retirement approved by system owners.

## 13. References

Managed service limits and features evolve by product, region, version, and tier. Always consult documentation matching your exact target service and check quota/limits, compatibility, networking, snapshots, and billing pages when planning.

- [Elastic Cloud documentation](https://www.elastic.co/guide/en/cloud/current/index.html)
- [Elastic Cloud Hosted documentation](https://www.elastic.co/guide/en/cloud/current/ec-overview.html)
- [Elastic Cloud Serverless documentation](https://www.elastic.co/guide/en/serverless/current/index.html)
- [Elasticsearch snapshot and restore](https://www.elastic.co/guide/en/elasticsearch/reference/current/snapshot-restore.html)
- [Elasticsearch reindex API](https://www.elastic.co/guide/en/elasticsearch/reference/current/docs-reindex.html)
- [Cross-cluster replication](https://www.elastic.co/guide/en/elasticsearch/reference/current/xpack-ccr.html)

A successful migration proves three things: the target service satisfies workload limits and requirements, data and business behavior are verified, and operations understands its new responsibilities. Use inventories, representative pilots, and rehearsable cutover plans to make evidence-based decisions.
