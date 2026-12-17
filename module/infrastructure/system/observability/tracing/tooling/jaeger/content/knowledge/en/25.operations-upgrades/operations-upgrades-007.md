# Datastore Schema and Index Changes and Preparation Steps

Within the **OBSERVABILITY_TRACING_TOOLING_JAEGER** module, this lesson covers preparing and executing trace store schema changes, mappings/indices, and related data structures when operating Jaeger v2. Jaeger v2 ingests traces via OpenTelemetry/OTLP, processes spans in Collector pipelines, and writes to configured storage. When backends change versions, new searchable attributes are needed, field types change, index templates are adjusted, or workloads move to new storage clusters, changes must be planned as data migrations carrying risks to compatibility, availability, capacity, and rollback.

No single schema applies to every Jaeger v2 deployment. Index structures, tables, templates, aliases, partitions, and migration steps depend on the storage backend, extensions/plugins, Jaeger version, configuration, and upgrade history. Do not copy index names or migration commands from another environment and assume they fit. Before changing anything, verify the active backend, current schema, writer/reader versions, and how Jaeger v2 accesses data.

## 1. Distinguish Schema Layers in a Tracing System

The word "schema" can refer to multiple layers. Identify which layer is actually changing:

| Layer | Component | Example Change |
|---|---|---|
| Telemetry data model | OpenTelemetry resource, span, event, link, and attributes | Adding `service.version`, changing semantic conventions, adding attributes |
| Storage schema | Documents/tables/records used by the storage backend to persist traces | Changing document structure, columns, or data relationships |
| Index mapping/template | Field types, analyzers, index settings, and templates | Changing a field from `text` to `keyword`, adding mappings, changing shards/replicas |
| Query schema/contract | How Query service searches and reads data | Changing indexed fields, filters, or required metadata |
| Lifecycle/retention | Rollover, TTL, deletion, and tiering rules | Changing index lifecycle policies or retention windows |
| Integration contract | Schema/protocol between Jaeger and storage adapters | Upgrading plugin versions, gRPC contracts, or record formats |

Changing the telemetry data model does not automatically require storage migration. A new attribute can be stored inside spans without dedicated indexing; only when you need to search or aggregate by that attribute may the backend require an explicit mapping/index. Conversely, changing the mapping of an existing populated field typically requires creating a new index and reindexing even if application payloads do not change.

Distinguish three operations:

- **Schema evolution:** producers start emitting additional or modified fields.
- **Index evolution:** the backend changes how fields are stored, analyzed, or searched.
- **Data migration:** existing data is transformed or copied into a new structure.

A release may require one, two, or all three operations. Clearly state scope so you do not run data migrations when only query config needs updating, nor skip reindexing when legacy mappings cannot serve new queries.

## 2. Inventory Storage Backends and Write/Read Paths

Before preparing a migration, map the actual path from Jaeger v2 to storage:

~~~text
OpenTelemetry SDK
       |
       | OTLP
       v
Jaeger v2 Collector pipeline
       |
       v
Trace exporter / storage adapter
       |
       +--> Elasticsearch / OpenSearch
       |
       +--> Cassandra or other backend
       |
       v
Jaeger Query service
       |
       v
Search, trace detail, service/operation metadata
~~~

This diagram is conceptual; only relevant branches apply to your deployment's actual backend. Not every Jaeger v2 distribution packages or enables every storage extension. Some architectures also place Kafka or an intermediate queue ahead of storage. That queue does not replace the final backend's schema.

Record at minimum:

- Running Jaeger v2 version, image digest, and distribution.
- Storage backend, server version, topology, and corresponding extension/plugin.
- Endpoint configs, database/index prefixes, namespaces, and credential references.
- Existing indices/tables, templates, mappings, aliases, shards/replicas, or partitions.
- Which components write data and which read data.
- Whether Query service uses the same storage adapter/version as writers.
- Retention, rollover, snapshot, backup, and lifecycle policies.
- Any Kafka consumers, persistent queues, or dual-write paths.

Do not infer schemas from database or index names alone. Read live running configuration and metadata directly from the backend with read-only permissions before planning.

## 3. Identify Why Schema or Index Changes Are Needed

Every migration needs a verifiable justification. Common drivers include:

- Upgrading Jaeger or storage integrations to a version with new schema requirements.
- Adding searchable fields such as service version or standardized operational attributes.
- Fixing mistyped mappings that break queries/filters.
- Tuning analyzers, index settings, shards, or replicas to handle load.
- Changing index naming, aliases, or lifecycles to manage retention.
- Migrating clusters, regions, or storage backends.
- Removing obsolete fields or fields containing data that should not be persisted.
- Updating table/column schemas for wide-column or relational backends.

Do not run a migration solely because a new field appeared on spans. If a field only needs to be visible when viewing a trace, storing it as an attribute without indexing may suffice. Indexing every attribute bloats cardinality, mapping size, and write/search cost.

Before deciding, clearly document current queries or failures, expected outcomes, whether legacy data needs conversion, and which components are impacted. A migration without concrete success criteria is hard to verify as complete.

## 4. Check Compatibility Across Jaeger v2, Writers, Readers, and Backends

A schema change must remain compatible with all components reading or writing during the transition. During rolling deployments, old and new versions can run concurrently. If a new version writes fields or documents an old reader cannot interpret, Query may error or return incomplete results.

Build a compatibility matrix:

| Component | Current Version | Target Version | Questions to Answer |
|---|---|---|---|
| Jaeger v2 Collector/writer | Which schema does it write? | Which schema will it write? | Do payload and storage contracts change? |
| Jaeger Query/reader | Which schema does it read? | Which schema will it read? | Can the new reader read legacy data? |
| Storage extension/plugin | Contract/schema version | Contract/schema version | Are client and server compatible? |
| Backend cluster | Current engine/version | Target engine/version | Do mappings, index templates, or CQL change? |
| Ingest buffer/consumer | Current record format | Target record format | Can new consumers still read old messages? |

In Jaeger v2, component and storage extension configs depend on the distribution/release. Read release notes and migration guides for the exact version; do not assume migrating from Jaeger v1 to v2 is merely swapping images. If a plugin or schema provides an official migration tool, prefer the process supported by that version's docs.

Absent an explicit compatibility guarantee, assume new writers and old readers may be incompatible until testing proves otherwise. Use staging with representative data and the same backend version to test upfront.

## 5. Capture a Baseline Before Making Changes

Baselines help separate migration defects from normal load variations. Before executing, record:

- Index/table/partition counts and data sizes.
- Trace/span counts or estimated record counts per time interval.
- Current mappings/templates and schema versions if applicable.
- Shards/replicas, cluster health, disk usage, and compaction/indexing backlogs.
- Ingest rate, write latency, write failures, and rejected items.
- Query latency p50/p95/p99, error rates, and sample query outputs.
- Consumer lag, queue depth, and oldest record age if buffered.
- Retention policies, index rollover states, and effective retention windows.

Prepare a representative query suite:

1. List services and operations.
2. Look up traces by Trace ID.
3. Search traces by service and time range.
4. Filter by active tags/attributes.
5. Read traces with multiple spans, events, and links.
6. Query dependency data if supported by backend and config.

Save results, latencies, and record counts. Post-migration, re-run identical queries to compare. Checking cluster health alone is insufficient; the backend may report green while new mappings prevent Query from finding legacy data.

## 6. Backups, Snapshots, and Restore Verification

Backups are a prerequisite before any migration capable of altering or deleting data. Snapshots must match the backend's backup mechanism and cover all required indices/tables. When multiple related indices exist, missing a metadata group can leave trace details intact while breaking service/operation search or dependency queries.

Backup checklist:

- Identify scope of indices/tables and related metadata.
- Verify snapshot repository, write permissions, and capacity.
- Run snapshots via backend-supported mechanisms.
- Confirm snapshots reach completed status with zero skipped shards/partitions.
- Record timestamp, backend version, schema/template, and retention policy.
- Test restoring into an isolated environment.
- Run sample queries against restored data.
- Measure recovery time (RTO) and potential data loss (RPO).

For Elasticsearch/OpenSearch, inspect snapshot repositories and status through the cluster's version-appropriate API. Never copy a running node's data directory directly as a standard backup. For Cassandra or other databases, use snapshots/backups matching the engine's tools and consistency model.

A “successful” snapshot is insufficient without testing restore. Recovery drills catch missing permissions, misconfigured repositories, version incompatibilities, or omitted schema metadata before the real migration runs.

## 7. Preparing Mapping and Index Template Changes

In Elasticsearch/OpenSearch, index mappings define data types and how fields are indexed/searched. Some mapping updates allow adding new fields, whereas changing the type of a populated field cannot usually be done in-place on an existing index. Changing types or analyzers typically requires creating a new index with the right mapping/template and reindexing data.

Index templates apply settings and mappings to newly created indices. Before altering templates, check:

- Which templates currently match Jaeger indices.
- Whether higher-priority/order templates override settings.
- Whether new mappings match documents emitted by writers.
- Which fields need `keyword`, `text`, numeric, `date`, or nested/object mappings.
- Whether analyzers/normalizers affect existing queries.
- Whether shards/replicas and refresh intervals suit traffic.
- Whether index lifecycle policies continue attaching to new indices.

Illustrative mapping structure (not a default Jaeger template):

~~~json
{
  "mappings": {
    "properties": {
      "service_name": { "type": "keyword" },
      "operation_name": { "type": "keyword" },
      "start_time": { "type": "date" },
      "duration_us": { "type": "long" },
      "attributes": { "type": "object", "enabled": false }
    }
  }
}
~~~

Field names and types above illustrate concepts only. Use mappings required by your running version's Jaeger storage integration. Do not apply sample mappings to live indices without cross-checking document shapes and query behavior.

Updating a template normally affects only future indices; it does not retroactively modify existing indices. Decide explicitly whether the migration applies only to future indices or requires moving historical data.

## 8. Safe Reindexing and Index Transitions

When legacy mappings cannot change in-place, create target indices and copy data. A standard Elasticsearch/OpenSearch sequence is:

1. Create new indices with verified mappings/settings.
2. Reindex old data into the new indices.
3. Verify document counts, conversion errors, and field mappings.
4. Sync data generated during reindexing if needed.
5. Switch aliases or reader/writer configs to the new target.
6. Monitor ingest and queries post-cutover.
7. Delete old indices only after the planned rollback window closes.

Conceptual reindex API example:

~~~json
POST /_reindex
{
  "source": { "index": "<source-index>" },
  "dest":   { "index": "<target-index>" }
}
~~~

This payload is illustrative; verify APIs, permissions, and options for your backend version. Reindexing consumes CPU, disk I/O, and network, competing with production ingest and queries. Schedule within load-evaluated windows, use throttling/slicing if supported, and monitor tasks to completion.

If ingest continues during reindexing, new data may miss the target index. You can pause ingest, run controlled dual-writes, or execute timestamp/sequence catch-up passes if supported by backend and integration. Base this choice on replay capability and writer semantics; never assume reindex automatically syncs writes occurring after start.

Alias swaps help switch readers faster, provided the Jaeger storage integration uses that alias and writers/readers agree on alias conventions. Do not invent internal aliases unused by Jaeger. Inspect existing aliases and rollover behavior before making changes.

## 9. Schema Changes in Cassandra or Tabular Backends

Do not apply Elasticsearch reindex workflows to Cassandra. In Cassandra, changes typically involve CQL schemas: creating keyspaces/tables, adding columns, altering partition structures, or migrating data to new tables. Changes can affect partition keys, clustering keys, write paths, and query patterns.

Guidelines:

- Inspect current CQL schemas and replication strategies.
- Determine compatibility with legacy writers and readers.
- Extend schemas additively first whenever possible.
- Never treat changing a partition key as a trivial `ALTER`.
- When new table layouts are required, plan backfills/dual-writes or replays.
- Monitor consistency levels, compaction, tombstones, repairs, and disk usage.
- Verify every node achieved schema agreement before shifting traffic.
- Drop old tables only after data verification and the rollback window.

Schema agreement and read/write health must be verified cluster-wide, not on a single node. Adding columns does not backfill values for existing rows. New queries must tolerate null/missing fields or migration must populate historical rows in a controlled way.

If the Jaeger storage extension prescribes release-specific CQL schemas, use that extension's migration scripts and version. Do not invent table/column names based on assumptions about internal schemas.

## 10. Migrations with Kafka or Intermediate Queues

When pipelines use Kafka to buffer traces ahead of storage, changing storage schemas and changing message schemas are separate concerns. Consumers can read old records and write them to new storage, provided message formats, serializers, and consumer versions are compatible.

Before migrating, determine:

- Which topics hold trace records and their current retention.
- Whether records contain single spans, batches, or multi-span envelopes.
- Whether serializers/schema registries are in use.
- Consumer groups, committed offsets, and replay strategies.
- Whether new consumers can run concurrently.
- Whether backfills/replays risk duplicates or overwrites.
- Which storage write conditions must succeed before committing offsets.

If new consumers expect a different message schema, consider versioned topics or compatible schema evolution. Do not switch serializers while old producers emit legacy formats unless new consumers read both. Nor should offsets be committed merely upon polling from Kafka; adhere to the storage write-acknowledgement guarantees required by the system.

Replaying from Kafka can backfill new indices, but account for topic retention, consumer throughput, and storage writer idempotency. Replay cannot recover records past retention or dropped before reaching brokers.

## 11. Expand-Contract Strategy to Minimize Downtime

Low-disruption migrations typically split into two phases:

- **Expand:** introduce new schemas/indices alongside existing ones so active readers/writers coexist; add new fields or tables without dropping old structures.
- **Contract:** once all writers/readers have migrated and data is verified, remove old fields/indices/tables.

Example:

~~~text
Phase 1: Legacy backend
  Old writer ---> Schema A <--- Old reader

Phase 2: Expand
  New writer ---> Schema A + Schema B
  Old reader ---> Schema A
  New reader ---> Schema A/B (if compatible)

Phase 3: Backfill and transition
  Data A ---> B
  Verify completeness and query parity

Phase 4: Contract
  New writer ---> Schema B
  New reader ---> Schema B
  Schema A retained during rollback window before retirement
~~~

This diagram illustrates the pattern conceptually. Not all Jaeger storage plugins support dual-writes or concurrent multi-schema reads. Where unsupported, a maintenance window or a dedicated adapter/migration service may be needed.

Expand-contract lowers the risk of new writers breaking old readers, yet does not remove the need for testing. Verify both write and query paths while both schemas coexist. Contract only after old processes are gone, legacy backlogs have drained, and key queries work on the target schema.

## 12. Downtime, Freeze, and Cutover Planning

Not every migration achieves zero downtime. Determine acceptable disruption and select an appropriate strategy:

| Strategy | When Appropriate | Trade-Offs |
|---|---|---|
| Online migration | Backend supports reindex/dual-write and readers are compatible | Complex, resource-intensive, requires catch-up |
| Maintenance window | No safe live compatibility path exists | Easier to control, but ingest/query may pause |
| Blue/green storage | Target cluster can be provisioned and traffic switched | Double capacity cost, requires sync and cutover |
| Rolling schema evolution | Backward-compatible forward changes | Must manage version skew across Pods |

Before cutover, decide:

- Must OTLP ingest pause or only writers switch?
- Do application SDKs buffer/retry long enough to survive interruptions?
- Does Collector use persistent queues or a Kafka buffer?
- Does Query service need read-only mode or maintenance notices?
- Who signs off on cutover and rollback triggers?
- How long are old schemas/indices kept before deletion?
- If cutover fails, how is data written to the new target handled?

If pausing ingest, notify producers or gateways clearly and verify retry behavior. Do not assume SDKs buffer spans indefinitely; in-process queues are bounded and lose data if applications restart.

## 13. Verifying Data and Queries Post-Migration

Migration finishes only once both data and read functionality pass verification. Compare before and after using multiple signals:

- Document/row counts or trace/span counts per time interval.
- Failed item counts during reindex/backfill.
- Span timestamp and service distributions.
- Null/missing field rates and data types.
- Known fixture Trace IDs containing expected spans and attributes.
- Service/operation lists.
- Lookups by Trace ID, service, operation, time range, and tags.
- Query latencies and backend errors.
- Ingest write latency, queue backlogs, and dropped spans.

Do not compare total document counts alone. A single document may store multiple spans or backends may store metadata separately; differing counts do not automatically indicate data loss. Pick known Trace IDs, inspect trace payloads, and validate against backend semantics.

In Elasticsearch/OpenSearch, verify target index mappings, shard counts, failed shards, reindex failures, aliases, and lifecycle policies. In Cassandra, verify schema agreement, consistency, read/write health, and partition-key queries. In Kafka, check offset progress, lag, and oldest unprocessed records.

Query visibility can lag write acknowledgements due to refresh/indexing delays. Wait for the measured visibility interval before declaring data missing.

## 14. Rollback and Handling Failed Migrations

Design rollback before starting. A solid plan defines stop triggers, handling of data written during migration, and returning to legacy readers/writers.

Scenarios:

- **Incorrect new mapping:** keep old indices, fix target templates/indices, and rerun migration cleanly.
- **Incomplete reindex:** pinpoint missing time windows or failed records and backfill before cutover.
- **Query cannot read new indices:** point readers/aliases back to old structures if aliases and adapters support it.
- **Incompatible new writer:** roll back writers, provided the new schema remains backward-compatible with older writers.
- **Backend overloaded:** throttle reindex rates, pause tasks, or halt cutover; protect production capacity.
- **Schema already contracted:** simple rollback may be impossible; restore snapshots or apply a forward fix.

Never delete legacy indices/tables immediately after cutover. Retain them long enough to confirm ingest/query stability and recoverability. If writers wrote new data solely to the new schema, rolling readers back can hide recent traces; prepare dual-writes, reverse migrations, or an accepted maintenance/replay procedure.

Every rollback must log timestamps, offsets/sequences, index aliases, writer/reader versions, and interim data so gaps or duplicates stay controlled.

## 15. Migration Preparation and Execution Runbook

A practical sequence can follow this order:

**Before Change**

1. Identify Jaeger v2 release, distribution, storage extension, and backend version.
2. Collect current schemas, mappings, templates, aliases, indices/tables, and lifecycle policies.
3. Document rationale, scope, data retention requirements, and success criteria.
4. Review the compatibility matrix across writers, readers, plugins, and backends.
5. Rehearse migration in staging using representative data snapshots.
6. Take snapshots/backups and test restore.
7. Estimate disk, CPU, I/O, network, and reindex/backfill duration.
8. Prepare cutover steps, monitoring, rollback owner, and maintenance communications.

**During Change**

1. Create target schemas/indices or apply CQL migrations per backend.
2. Update templates and lifecycle policies for new indices if needed.
3. Execute reindex/backfill/dual-write according to the chosen strategy.
4. Monitor per-item errors, task progress, queue lag, and cluster health.
5. Verify counts, field mappings, and sample traces.
6. Switch readers/writers or aliases in compatibility order.
7. Monitor ingest and queries during the canary/cutover window.

**After Change**

1. Re-run the baseline query suite.
2. Verify fixture Trace IDs and service/operation metadata.
3. Compare latency, errors, queues, and dropped spans.
4. Confirm retention/rollover and snapshots keep running properly.
5. Retain legacy schemas throughout the defined rollback window.
6. Document schema version, migration outcome, and retirement decision for legacy data.

## 16. Datastore Schema and Index Change Checklist

- [ ] Active backend, version, Jaeger v2 distribution, and storage extension identified.
- [ ] Telemetry model, storage schema, index mapping, and query contract distinguished.
- [ ] Migration rationale and scope clearly documented.
- [ ] Writer/reader compatibility verified across rolling deployments.
- [ ] Baseline schemas, mappings, templates, aliases, and lifecycle policies saved.
- [ ] Ingest, query latency, storage health, queues, and capacity measured.
- [ ] Snapshots/backups completed and restore tested.
- [ ] Migration rehearsed in staging with representative data.
- [ ] New mappings/index templates match the Jaeger storage integration's document shape.
- [ ] Reindex/backfill throttled and per-item errors monitored.
- [ ] Catch-up or dual-write plan defined for data arriving mid-migration.
- [ ] Cassandra/CQL or Kafka schemas handled via dedicated mechanisms without mixing backend procedures.
- [ ] Expand-contract or maintenance window chosen based on actual compatibility.
- [ ] Cutover has clear gates and retains legacy schemas through the rollback window.
- [ ] Sample Trace IDs, services, operations, tags, and time-range queries verified.
- [ ] Query visibility delay distinguished from write failures.
- [ ] Retention, rollover, snapshots, and lifecycle policies remain operational.
- [ ] Rollback runbook, owner, and completion evidence documented.

Safe schema and index changes start from understanding the exact writers, readers, and backends in service. Restorable snapshots, rehearsed migrations, checked compatibility, and verified query criteria reduce the risk of data loss or unreadable traces. In Jaeger v2, treat every change as a controlled step from current schema to target schema, preserving rollback capability until ingest, storage, and queries stabilize.
