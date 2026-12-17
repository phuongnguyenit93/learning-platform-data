# Switching Backends or Environments and Verifying Legacy Data Readability

When operating Jaeger v2, you may need to switch trace storage to another backend, change OpenSearch/Elasticsearch clusters, migrate from staging to production, or recreate environments in a new deployment region. Successfully updating the configured endpoint proves only that Jaeger can start and connect to the new backend. It does not prove that historical trace data was copied completely, schemas are compatible, or Query service can still read previously stored traces.

A complete migration must address both data transfer and queryability. Identify historical data sources, select an appropriate migration method, verify indices/schemas and access rights, and test with known Trace IDs after cutover. At the same time, control when writes pause, manage data generated mid-transfer, align retention, and maintain a fallback path to the legacy backend if verification fails.

## 1. Distinguish Changing Backends from Changing Environments

These two changes can occur separately or together:

| Scenario | Primary Change | Risks to Verify |
|---|---|---|
| Switch endpoint, same backend type | New cluster/hostname/credentials | Connectivity, TLS, permissions, index aliases, and historical data |
| Upgrade backend version | Newer OpenSearch/Elasticsearch or storage engine | Schema, mapping, snapshot format, and query behavior compatibility |
| Switch storage backend type | Move to another engine or adapter | Data model differences, export/import limits, and query semantics |
| Switch environment | New cluster, namespace, region, or account | Networking, identity, secrets, retention, and whether data must be copied |
| Run parallel environment | New backend alongside old backend | Write/read routing, data synchronization, and avoiding duplicate writes |

Pointing the hostname to an empty cluster does not make old traces magically appear. Jaeger reads only whatever data the configured storage backend supplies. If history must be retained, migrate or restore data before treating the new environment as the primary query store.

Also clarify migration scope: keep full history, keep a recent retention window, keep only traces for open incidents, or start a clean environment. This goal dictates capacity, write-freeze duration, and acceptance criteria.

## 2. Identify Participating Components and Data Scope

Before changing backends, inventory every component involved in the trace lifecycle:

- Jaeger v2 receivers and ingest pipeline.
- Storage exporter and backend configuration.
- Query service and API/UI.
- Backend indices, templates, aliases, or corresponding schemas.
- Archives or object storage if used by the deployment.
- Kafka or intermediate queues if buffering is present.
- Retention, lifecycle, and snapshot policies.
- Tenant mappings or data partitioning schemes.
- Authentication, authorization, and certificates.
- Dashboards, alerts, and Query API consumers.

Determine which datasets must migrate: trace documents, search metadata, service/operation metadata, dependency data if stored separately, archive records, and index/template configs. A backend snapshot may hold many indices outside Jaeger; identify the exact dataset belonging to this module and avoid restoring indices from unrelated systems.

If provisioning a backend for a different environment, decide whether to preserve original service/resource attributes or modify environment metadata. Never mutate historical traces solely to relabel environments unless a dedicated, tested data-transformation process exists.

## 3. Check Compatibility Before Copying Data

Reading legacy data depends on multiple compatibility layers:

1. **Storage engine:** does the new backend support the source data format or restore method?
2. **Backend version:** does the target version support the source version's snapshot/index format?
3. **Jaeger storage adapter:** does the new adapter understand existing schemas/index mappings?
4. **Indices/templates/aliases:** do index names, field mappings, analyzers, and aliases match the new Jaeger configuration?
5. **Query API:** can Query service query the restored data structure?
6. **Security:** do new credentials have read/write access and permissions on the right aliases/indices?
7. **Data semantics:** are Trace IDs, Span IDs, timestamps, resource attributes, events, and links preserved?

Do not infer compatibility merely because both backends expose an Elasticsearch-compatible API. Different versions or different storage adapters can still differ in mappings, index naming, templates, and query behavior.

In Jaeger v2, inspect the exact storage extension/exporter packaged in the binary. Not every distribution supports every backend or includes the same migration utilities. When changing backend types, confirm the transfer method is supported by source, target, and your exact Jaeger version.

## 4. Choose a Migration Method

Several common approaches exist. Choose based on backend type, volume, downtime constraints, and data fidelity requirements.

| Method | Suitable When | Points of Attention |
|---|---|---|
| Snapshot/restore | Same storage engine and compatible versions | Must check snapshot compatibility, index set, repository, and restore mode |
| Replication or reindex | Backend supports replication/reindex and compatible schemas | Monitor lag, mapping conflicts, and consistency |
| Export/import via supported tool | Moving across differing schemas or backends | Must verify preserved fields, throughput, and resume capability |
| Read traces and re-ingest via OTLP | Traces can be extracted from source and sent to target pipeline | Must preserve IDs/timestamps and manage duplicates/partial failures |
| Partial data migration | Need only a specific time window or trace subset | Clearly document omitted historical scope |

Snapshot/restore is generally effective within the same backend engine when versions and formats match. It is not a universal method for migrating from Elasticsearch to an entirely different storage engine.

Trace-level export/import helps when switching storage types, but do not assume Query API includes bulk export out of the box or preserves every OTLP field cleanly on round-trip. Use supported tooling or build a tested process for your exact API/version.

## 5. Prepare Snapshots and Backups

If choosing snapshot/restore, verify first that the backend supports snapshot repositories, repository access permissions, and source/target version compatibility. Snapshots must be created using the storage engine's workflow, never by copying live data directories directly.

Preparation checklist:

- Record source and target backend versions.
- Record Jaeger v2 version and storage adapter.
- List Jaeger-related indices, aliases, templates, and lifecycle policies.
- Confirm the snapshot repository is reachable from both source and target clusters as required.
- Check snapshot/restore permissions and encryption keys if applicable.
- Confirm target capacity suffices for data, replicas, and overhead.
- Record snapshot timestamp and data scope.
- Verify snapshot completion and shard statuses.
- Protect snapshots against accidental deletion and restrict restore privileges.

Snapshots do not replace a backup strategy. If source and target share repositories or credentials, deleting on one side can destroy recovery data. Verify snapshot retention policies and run a test restore if required by procedure.

## 6. Migrate Indices, Templates, and Aliases in the Right Order

With OpenSearch/Elasticsearch, trace data may reside in daily indices or follow naming schemes defined by the Jaeger storage adapter. Query service may rely on aliases, templates, or configured index names.

During migration, confirm:

- Index patterns created by Jaeger writers.
- Index patterns read by Query service.
- Write/read aliases if used by the adapter.
- Component templates/index templates and mappings.
- Lifecycle policies and rollover configuration.
- Analyzers, field types, and dynamic mapping behavior.
- Replica/shard settings appropriate for the target cluster.

A common mistake is restoring documents without aliases or templates. Writers may then create new indices with different default mappings while Query searches the old pattern. As a result, historical data sits in the cluster invisible to the UI, or new traces write into an incompatible schema.

Do not rename indices via unsupported bulk rename operations. If changing naming conventions, verify whether the storage adapter and query config permit the new pattern; test on a copy first.

## 7. Plan Downtime and Write Freezes

During migration, new traces may keep arriving. If the source keeps accepting writes while a snapshot or copy runs, data arriving post-snapshot will be missing at the target.

Three common strategies exist:

**Controlled Downtime**

- Pause or divert ingest.
- Wait for queues/exporters to flush remaining data.
- Confirm the write path is idle.
- Take snapshot or copy data.
- Restore and verify target.
- Switch Query/ingest to the new backend.
- Resume ingest.

This simplifies consistency at the cost of a trace collection gap.

**Online Migration with Replication**

- Configure backend-supported replication/reindex.
- Sync baseline data in the background.
- Monitor replication lag.
- Execute a brief write freeze or checkpoint mechanism to catch deltas.
- Verify target data, then cut over.

This reduces downtime while increasing complexity and requiring solid knowledge of replication semantics.

**Intentional Parallel Run**

- Write traces to both backends for a transition window.
- Keep separate Query read paths for each backend.
- Compare results using Trace IDs and span counts.
- Switch to the new backend once criteria pass.
- End dual-write and schedule retention/deletion for the source.

Dual-write risks partial success: backend A succeeds while backend B fails. Without idempotent retries, data can duplicate. Never use dual-write as a consistency guarantee without monitoring and reconciliation.

## 8. Drain Backlogs and Queues Before Cutover

If Jaeger or Collector uses sending queues, Kafka, or persistent queues, identify where backlogs live. Flipping the storage endpoint while queues still hold data can send half of older traces to the new backend while leaving the rest in the old backend depending on worker timing.

Before cutover:

1. Check exporter queue occupancy and retry state.
2. Check Kafka consumer lag if applicable.
3. Identify which topics/partitions consumers are reading.
4. Wait for queues to drain or record offsets/checkpoints.
5. Stop producers/consumers in pipeline-appropriate order.
6. Confirm no in-flight batches remain.
7. Record timestamps and Trace IDs at the cutover boundary.

When using Kafka as a buffer, retention can purge unread messages once thresholds pass. Never treat Kafka as long-term backup unless topic retention is explicitly sized for that purpose.

## 9. Initialize the Target Backend and Configure Jaeger v2

Before pointing Jaeger at the new backend, prepare the target per storage adapter requirements:

- Create cluster/index permissions or databases/schemas.
- Install required templates/mappings.
- Create aliases or index patterns if required by the adapter.
- Configure TLS CAs and client certificates.
- Create credentials/roles for writers and readers.
- Configure retention/lifecycle policies.
- Verify network paths, DNS, and ports.
- Configure backend resource limits and monitoring.

Then update storage configuration in Jaeger v2 according to your distribution's schema. Settings may include endpoints, auth, TLS, index prefixes, namespaces, or backend parameters. Do not copy YAML verbatim from another version if component schemas mismatch.

Separate writer and Query service configs where architecture permits. Use least-privilege credentials: writers hold write access to target resources; query components hold read/search access. Never grant cluster-admin permissions just to silence 403 errors.

## 10. Verify Historical Data Post-Restore

After transferring data, do not declare success solely from index counts or disk size. Verify through Query service using known Trace IDs from the source.

Prepare a verification set before migrating:

- Trace IDs spanning multiple distinct days.
- Traces with many spans and multiple services.
- Traces containing events, links, and error statuses.
- Traces with Resource attributes and Instrumentation Scopes.
- Long-duration traces or asynchronous spans.
- Traces across different tenants or environments if applicable.
- Traces near retention boundaries or cutover time.

Post-restore, fetch each trace via Query API or UI. Compare Trace ID, span count, Span IDs, parent Span IDs, start/end timestamps, status, attributes, events, and links. If the deployment maintains separate archives or dependency stores, verify them via their respective procedures.

Do not test only a fresh trace sent after cutover. New traces can work normally while all legacy data remains unreadable due to index patterns or schemas.

## 11. Compare Data Using Trace IDs and Span Counts

A practical verification method is purposeful sampling:

| Sample | Purpose |
|---|---|
| Simple single-service trace | Verify basic reads |
| Multi-service trace | Verify parent/child links and resource grouping |
| Error trace | Verify status and error attributes |
| Trace with events/links | Verify less-common data fields |
| Legacy trace | Verify historical indices and retention |
| Near-cutover trace | Detect data gaps around transition |
| Trace with rich metadata | Verify mappings and serialization |

For each Trace ID, compare the set of Span IDs across source and target. Also compare `ResourceSpans`, `ScopeSpans`, attributes, and timestamps. Do not compare total document counts alone, as an index may contain non-Jaeger documents or one trace can contain many spans.

If the query API caps result sizes, use get-by-ID calls or supported export tools to avoid truncated comparisons. Document client/API versions so you do not compare two responses with differing schemas.

## 12. Verify Search Capability, Not Just Get-by-ID

A successful get-by-Trace-ID proves one specific read path works. It does not prove search indices, service metadata, or operation lookups function fully.

Also verify:

- Service list includes historical services.
- Operation list returns operations existing before migration.
- Search by time range finds legacy traces.
- Filtering by indexed attributes/tags works.
- Duration/status filters return accurate matches.
- Queries by tenant or namespace do not leak across boundaries.
- Pagination/result limits preserve prior semantics.
- UI renders traces and full timeline/span details cleanly.

If get-by-ID works while search returns nothing, check aliases, index patterns, metadata indices, and mappings. If search returns hits while trace details miss spans, check bulk imports, partial failures, and document mappings.

## 13. Verify New Data After Cutover

After switching ingest to the new backend, emit a test trace with a known Trace ID and verify:

1. OTLP receiver accepts the request.
2. Processors do not drop the trace unexpectedly.
3. Exporter sends cleanly to the target backend.
4. Backend acknowledges the write.
5. Query service retrieves the trace by ID.
6. Search by service/time also finds the trace.
7. Span counts and attributes match the fixture.
8. No abnormal exporter retries/drops or queue growth occur.

Test writes and reads independently. An OTLP success response may indicate only that the receiver accepted the request, not always that the backend persisted it durably. Inspect exporter and storage metrics to confirm final state.

## 14. Preserve Tenants, Permissions, and Security Across Environments

When moving to a new cluster or account, identities and authorization often change. Verify:

- Jaeger `ServiceAccount` or workload identity.
- OIDC issuer, audience, and subject mappings.
- IAM roles or backend roles.
- Index permissions, database grants, or Kafka ACLs.
- TLS CAs, hostnames, and certificate expirations.
- Secret references and external secret synchronization.
- `NetworkPolicy`, firewalls, and private endpoints.
- Tenant mappings and tenant-specific indices/aliases.

A new environment might allow Query service to read while blocking writers, or vice versa. Test both reads and writes using actual Pod identities, not admin credentials from an operator workstation.

Never copy production secrets into staging without explicit approval and security controls. Provision dedicated credentials for new environments with scoped functional permissions.

## 15. Post-Migration Retention and Data Lifecycle

The new backend may have different retention policies than the source. If target lifecycle policies purge data after 7 days while source kept 30 days, historical traces can vanish prematurely post-cutover. Conversely, keeping data too long increases storage cost and sensitive-data exposure.

Before moving:

- Record current retention and actual queryable day range.
- Identify which indices/archives fall inside migration scope.
- Compare source and target lifecycle policies.
- Check timezones or index date boundaries.
- Confirm snapshot/restore preserves creation times and index metadata.
- Verify archive retrieval if archives are separate from primary storage.
- Define deletion timing for the source after the rollback window.

Do not delete the old backend immediately after a query smoke test passes. Keep the source through the approved rollback window and retention/backup policy.

## 16. Cutover and Rollback

A cutover needs explicit entry criteria, success criteria, and rollback checkpoints.

**Before Cutover**

- Snapshots/backups finished or copy method reached a checkpoint.
- Target backend healthy with sufficient capacity.
- Jaeger writer/query configs validated.
- Networking, TLS, auth, and authorization working.
- Sample historical traces queried successfully.
- Ingest queues/backlogs drained or checkpointed.
- Owner and change window confirmed.

**During Cutover**

1. Pause or redirect ingest per chosen strategy.
2. Record timestamps and offsets/checkpoints.
3. Switch storage endpoints for writers and Query service.
4. Start/reload per deployment procedure.
5. Verify health and self-telemetry.
6. Emit new fixture traces.
7. Read both historical and new traces via Query API/UI.
8. Watch export errors, queues, query latency, and backend rejections.

**Rollback**

- Keep old endpoint configs and credentials valid.
- Identify which traces wrote to the new backend after cutover.
- If reverting to source, decide how to handle interim data: discard, reverse-export, or keep queryable in the new backend.
- Avoid unplanned dual-writes during rollback.
- Re-verify queries and ingest after returning.
- Record any potentially missing or duplicated data intervals.

Reverting endpoints does not automatically sync data written to the new backend back to the source. Have a reconciliation plan if zero trace loss across transition is required.

## 17. Common Failures When Switching Backends

| Symptom | Possible Cause | Remediation |
|---|---|---|
| Jaeger starts but shows no legacy traces | New backend is empty or query reads wrong index pattern | Restore/copy data and check alias/index config |
| Get-by-ID works but search returns empty | Wrong metadata index, alias, or mapping | Inspect search index/templates and Query service config |
| Legacy traces have partial spans | Partial failure during copy/import or truncated batches | Compare Span IDs and inspect bulk item errors |
| New traces write fine but legacy traces fail to read | Legacy schema/index incompatible or un-restored | Check adapter version, mappings, and migration method |
| Writer receives 403 | New credential/role lacks write permissions | Grant least-privilege write rights on target indices/topics |
| Query receives 403 while writer works | Query identity lacks read/search permissions | Inspect roles and alias read grants |
| TLS handshake fails | Mismatched CA/SAN/hostname or certificate | Fix trust chain and endpoint identity |
| Slow search post-migration | Suboptimal shard allocation, replicas, mappings, or capacity | Inspect cluster health and query metrics |
| Duplicate traces | Dual-write, retries, or repeated import | Check document IDs and reconciliation |
| Data gap around cutover | Un-drained queues or snapshot missed recent writes | Reconcile checkpoints, offsets, and Trace IDs |
| Legacy data deleted early | Target retention/lifecycle shorter than source | Adjust lifecycle policies and verify archives |
| UI displays wrong service/operation | Changed Resource metadata or index mappings | Compare Resource attributes and metadata indices |

## 18. Migration Verification Runbook

A repeatable runbook for every backend or environment move:

1. Record Jaeger v2 version, storage adapter, source backend, and target backend.
2. Document historical retention scope to preserve and target retention.
3. List indices, aliases, templates, archives, and tenants to migrate.
4. Select supported snapshot/restore, replication, or export/import method.
5. Test backup and restore in a trial environment.
6. Provision credentials, TLS, networking, and backend roles.
7. Lock down write freeze, queue drain, or replication checkpoint.
8. Transfer data and verify index/shard health.
9. Query selected historical Trace IDs.
10. Compare Span IDs, timestamps, attributes, events, and links.
11. Verify service/operation listings and time-range search.
12. Emit new traces and verify writes and queries.
13. Monitor queues, exporter errors, query latency, and backend health.
14. Close the rollback window only once acceptance criteria pass.

Archive test results, sample Trace IDs, span counts, and timestamps. Never put raw trace payloads or credentials into change records; store only identifiers and details needed to repeat verification with proper access.

## 19. Acceptance Criteria

A migration can be deemed successful when agreed criteria are satisfied:

| Item | Required Evidence |
|---|---|
| Backend readiness | Cluster health, capacity, indices/templates, and endpoints correct |
| Security | TLS, identity, writer/reader permissions, and network rules functional |
| Historical get | Pre-migration sample Trace IDs readable |
| Historical search | Service/operation/time/tag queries return expected matches |
| Data fidelity | Span IDs, parent links, timestamps, attributes, events, and statuses preserved within scope |
| New ingest | New traces accepted and written to target backend |
| New query | New traces retrievable by ID and via search |
| Queue/cutover | Backlogs/offsets controlled with no unexplained data gaps |
| Retention | Lifecycles and archives meet storage objectives |
| Operations | Dashboards, alerts, and runbooks point to the new backend |
| Rollback | Source config and data remain recoverable during the defined window |

Do not mark success simply because Pods turn Ready or one new trace appears. Both historical and new data must read accurately through Query service.

## 20. Best Practices

- Decide upfront whether to preserve full history or a bounded window before picking a method.
- Verify compatibility of Jaeger storage adapters, backend versions, schemas, mappings, and aliases.
- Use snapshot/restore only when engines and versions support it; use tested export/import when switching backend types.
- Back up and test restore prior to production cutover.
- Control write freezes, queue drains, Kafka offsets, or replication checkpoints.
- Verify using known Trace IDs and span-level field comparisons, not just index counts.
- Test both get-by-ID and search, service lists, operation lists, and tenant filters.
- Verify fresh traces after changing endpoints.
- Use separate credentials for writers and Query, verifying TLS, IAM, RBAC, and ACLs.
- Compare retention/lifecycle and archive policies across source and target.
- Keep the legacy backend through the rollback window; do not delete before sign-off.
- Monitor partial failures, retries, duplicates, queue lag, and query latency.
- Record checkpoints, fixture traces, and outcomes so migrations remain auditable and repeatable.

## 21. Summary

Switching Jaeger v2 backends or environments is more than changing a storage endpoint. Historical trace data must move via a compatible method, schemas/indices/templates and aliases must match, and Query service must hold permissions and understand the restored data. Snapshot/restore works when backends are compatible; changing storage types generally demands tested export/import or conversion tools.

Before cutover, control ingest and backlogs, prepare credentials/TLS/networking, and verify historical traces by Trace ID and search filters. After cutover, verify new traces, query APIs, service metadata, retention, and dashboards. Retain the source through the rollback window and decide how to handle post-cutover data. Only when both legacy and new data read cleanly against acceptance criteria can migration be declared complete.
