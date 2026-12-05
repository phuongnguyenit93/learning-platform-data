# Backing Up, Restoring, and Checking Compatibility of Vector Data

A semantic search system typically stores data in multiple places: source documents, business metadata, normalized chunks, embeddings, vector indexes, and backend configuration. Backing up only the vector table or collection is rarely enough to restore a functioning RAG system. You also need to know which model produced the vectors, which dimensions and metric are used, which chunker version ran, what schema metadata follows, and which source changes were processed up to the snapshot point.

In the **SPRING_AI_EMBEDDINGS_VECTOR_STORE** module, treat the vector store as a search projection of the source data. You can restore the projection from a backend snapshot or rebuild it from the source of truth, though the two approaches differ in time, cost, and exactness. A solid plan must define a consistency point between source and index, check compatibility before restoring, and run data and query checks before returning the system to service.

## 1. Why Does Vector Data Need a Dedicated Backup Strategy?

A vector store holds more than a single embedding column. A record typically has an ID, vector, chunk content, and metadata. The system also depends on collection/table configuration, dimensions, distance metric, indexes, filter schema, and embedding model version.

For example, a business document can be represented as follows:

~~~text
Source document: handbook-42, revision 8
  ├── Chunk 1: ID handbook-42:v8:chunk-001
  │     ├── text
  │     ├── embedding[1536]
  │     └── metadata: tenantId, page, headingPath, revision
  ├── Chunk 2: ID handbook-42:v8:chunk-002
  │     ├── text
  │     ├── embedding[1536]
  │     └── metadata
  └── Chunk 3: ID handbook-42:v8:chunk-003
        ├── text
        ├── embedding[1536]
        └── metadata
~~~

If you have vectors without the source document, you may still find chunks, yet cannot verify revisions, re-read canonical content, or apply current permissions. If you have the source without embeddings, you can re-embed, but need a compatible model and must pay reprocessing costs. If you have both data sets without collection configuration or aliases, the application may fail to connect to the index after restore.

A backup plan should protect at least:

- **Source of truth:** files, business records, versions, and document states.
- **Search projection:** chunk text, IDs, vectors, and indexed metadata.
- **Storage configuration:** schema, collections, dimensions, metrics, indexes, and aliases.
- **Sync checkpoints:** source revisions or event/outbox offsets already processed.
- **Pipeline description:** embedding model/version, preprocessing, chunker version, and metadata schema.
- **Permissions and operational configuration:** roles, policies, secret references, encryption key references, and network configuration required for recovery.

## 2. Distinguishing Backup, Restore, and Rebuild

These three operations serve different purposes:

| Operation | Meaning | When to Use |
|---|---|---|
| Backup | Creates a copy usable to recover data state at a defined point in time. | Guard against operator error, data corruption, infrastructure loss, or rollback needs. |
| Restore | Loads a backup into a target environment and restores configuration/data. | Disaster recovery or spinning up DR/test environments. |
| Rebuild/reindex | Regenerates chunks, embeddings, and vector indexes from the source of truth. | Snapshot is no longer compatible, model/chunker changed, or projection must be recreated. |

Backup/restore is usually faster than rebuild because it preserves already-generated vectors and built indexes. Rebuild is useful when changing embedding models, modifying chunking, or when a snapshot is unusable on the target backend version. Rebuilding requires the source of truth, a reproducible pipeline, and time to call the embedding provider.

Do not treat a vector store snapshot as a complete backup of the business system. A snapshot only protects what the backend writes into the snapshot; external document sources, access permissions, event queues, and application configuration may live in separate systems.

## 3. Defining RPO and RTO Before Choosing Tools

Two recovery objectives must be defined upfront:

- **RPO (Recovery Point Objective):** maximum acceptable data loss, typically expressed in time or event count.
- **RTO (Recovery Time Objective):** maximum time to restore the service to an operational state.

Examples:

| Objective | Example | Design Consequence |
|---|---|---|
| 15-minute RPO | Accepts the index lagging behind the source by up to ~15 minutes. | Periodic snapshots combined with outbox/CDC replay may fit. |
| 1-hour RTO | Search must be operational again within one hour. | Measure restore time, index initialization, event replay, and warm-up. |
| 8-hour rebuild | Can regenerate all vectors from source within 8 hours. | Rebuild serves as a fallback DR option if snapshots are corrupted or incompatible. |

These numbers are illustrative. Set RPO/RTO based on data criticality, downtime cost, and actual re-embedding speed. Do not measure only when the restore command finishes; RTO ends once query paths, filters, and authorization are verified.

## 4. Separating Source of Truth and Vector Projection

In a RAG architecture, the source of truth is usually a business database or object storage. The vector store holds data serving search, regenerable from the source of truth.

~~~mermaid
flowchart TD
    A["Source of truth"] --> B["Outbox / CDC checkpoint"]
    B --> C["Ingestion pipeline"]
    C --> D["Extract + normalize + chunk"]
    D --> E["EmbeddingModel"]
    E --> F["VectorStore projection"]
    A --> G["Source backup"]
    F --> H["Vector snapshot / database backup"]
    I["Pipeline manifest"] --> G
    I --> H
~~~

The source of truth and vector store may reside in separate systems, so two independent snapshots do not automatically represent the same logical point in time. For example, the source may already be at revision 20 while ingestion has only processed up to revision 18. Backing up both without saving checkpoints makes it very hard after restore to know which changes need replaying.

### 4.1. Creating a Consistent Checkpoint

A practical approach uses an outbox/CDC or durable event log:

1. Record the source event ID or offset at backup start time.
2. Wait for ingestion workers to reach a chosen watermark, or record the exact last completed watermark.
3. Take the source snapshot and vector store snapshot while persisting the watermark/checkpoint.
4. Continue accepting new changes during backup if supported by the system.
5. After restore, load snapshots and replay events after the watermark in order using idempotent operations.

If you lack a durable event log or checkpoint, you can pause source writes and ingestion during the backup window to create a simpler consistency point. This reduces complexity at the cost of slowing data updates.

### 4.2. Avoiding Restoring Stale Vectors While Missing New Changes

Suppose a vector store snapshot has checkpoint **event-900**, while the source has progressed to **event-945**. After restore, you must replay **event-901** through **event-945**. Workers must check revisions, deduplicate events, and ignore events older than the active revision.

Do not rely solely on wall-clock time as a checkpoint if events can arrive late or timestamps do not reflect commit order. Prefer sequences, LSNs, CDC offsets, or ordered event IDs guaranteed by the system.

## 5. Manifest Describing Backup Compatibility

Each backup set should include a small, versioned manifest stored alongside the snapshot. The manifest does not replace backend data; it establishes conditions for restoring or rebuilding.

Example:

~~~yaml
backupId: vector-backup-2026-11-28-001
createdAt: 2026-11-28T10:00:00Z
source:
  system: knowledge-db
  checkpoint: outbox-event-900
vectorStore:
  backend: pgvector
  serverVersion: PostgreSQL-18
  extensionVersion: recorded-from-deployment
  schema: public
  table: vector_store
  dimensions: 1536
  distanceMetric: cosine
embedding:
  provider: configured-provider
  model: embedding-model-name
  modelRevision: model-revision-id
  dimensions: 1536
chunking:
  version: semantic-v3
  tokenizer: tokenizer-revision
  chunkSizeTokens: 450
  overlapTokens: 50
metadataSchemaVersion: "4"
applicationBuild: git-commit-or-release
backupFormatVersion: "1"
~~~

Values in this example illustrate structure only. Never put API keys, passwords, private keys, or secrets directly into the manifest. Store only secret names/version references if needed to restore configuration.

The manifest should also record collection aliases, index types/parameters, quantization, shard/replica configuration, ID format, filter schema, and checksums of backup files when the backend has those attributes.

## 6. Components That Must Be Compatible on Restore

Do not compare database versions alone. Verify both vector data and the vector-producing pipeline.

| Component | What to Verify | Risk on Mismatch |
|---|---|---|
| Backend/server | Source version, target version, and backup tool compatibility. | Snapshot cannot be restored or format is unsupported. |
| Extension | pgvector package and extension version present on target host. | Unable to create required types, operators, or indexes. |
| Vector dimensions | Collection/table dimensions match stored vectors and query model. | Inserts/searches rejected or queries invalid. |
| Embedding model | Provider, model ID, revision, and output options. | Query vectors belong to a different embedding space than stored vectors. |
| Distance metric | Cosine, dot product, L2, or other metric matches index configuration. | Rankings change or index does not serve queries properly. |
| Preprocessing | Unicode normalization, text cleaning, document/query templates/prefixes. | New vectors are incompatible with old vectors. |
| Chunker | Version, tokenization, size, overlap, and structure-preservation rules. | Rebuilds produce different IDs/chunks and different vector counts. |
| Metadata schema | Field names, data types, filters, and access permissions. | Query filters fail or return wrong data scopes. |
| ID strategy | UUID/string, deterministic IDs, and chunk ID rules. | Duplicates, failed upserts, or deleting wrong records. |
| Index configuration | HNSW/IVFFlat, metric operator class, payload/scalar indexes. | Slow queries or changed recall after restore. |
| Encryption/access | KMS keys, secrets, roles, policies, and networking. | Backup exists but cannot be read/restored, or data leaks. |

Two models sharing the same dimensions does not mean semantic compatibility. If model revision or preprocessing changed, treat it as an embedding space change and evaluate re-embedding/reindexing.

## 7. Backing Up PostgreSQL and PGvector

With **PgVectorStore**, vectors are typically stored in a PostgreSQL table as a vector column alongside text and metadata. Proper PostgreSQL backups protect the table, vector data, metadata, schema, and index definitions.

### 7.1. Logical Backup with pg_dump

**pg_dump** produces a consistent export of a single database even under concurrent reads/writes. The custom format (**-Fc**) fits when using **pg_restore** to select objects, control ordering, or restore in parallel.

~~~bash
pg_dump -Fc --no-owner --no-acl -d knowledge_db -f knowledge_db.dump

# List objects in the archive before restoring
pg_restore --list knowledge_db.dump

# Create a dedicated restore database
createdb knowledge_restore

# Restore schema and data
pg_restore --no-owner --no-acl -d knowledge_restore knowledge_db.dump
~~~

This example assumes appropriate user permissions and that the target database already exists. **--no-owner**/**--no-acl** fit when ownership and grants will be configured separately in the target environment; omit them if you must restore exact ownership/ACLs from the source system.

**pg_dump** dumps only a single database. Cluster-wide objects such as roles and tablespaces must be managed separately, for example:

~~~bash
pg_dumpall --globals-only > postgres-globals.sql
~~~

Protect the globals file because it may contain sensitive role and permission info. A logical dump is not a point-in-time recovery mechanism and does not contain the WAL stream needed to replay to an arbitrary point in time.

### 7.2. Verifying the pgvector Extension

The target host must have a PostgreSQL-compatible pgvector extension package/binary installed before restoring objects that depend on the extension. After restore, verify:

~~~sql
SELECT extname, extversion
FROM pg_extension
WHERE extname = $$vector$$;

SELECT column_name, data_type, udt_name
FROM information_schema.columns
WHERE table_schema = $$public$$
  AND table_name = $$vector_store$$;
~~~

If the extension is not yet in the target database and was not created from the archive, create it via your migration workflow:

~~~sql
CREATE EXTENSION IF NOT EXISTS vector;
~~~

Inspect the actual **PgVectorStore** schema: schema/table names, ID type, dimensions, metadata type, indexes, and additional columns can vary by configuration. Never assume every project uses the default **vector_store** table.

### 7.3. Physical Backup and Point-in-Time Recovery

For low-RPO requirements and large databases, PostgreSQL supports base backups combined with WAL archiving. During recovery, restore the base backup and replay WAL to the desired point in time. This can recover the entire database cluster to any point within retained WAL history.

| Logical Backup (pg_dump) | Base Backup + WAL/PITR |
|---|---|
| Exports schema/data of a single database. | File/cluster-level backup with WAL replay. |
| Can select objects on restore with custom/directory format. | Recovers the entire cluster to a timeline/target time. |
| Suited for exports, migrations, and selective restores. | Suited for disaster recovery and low RPO. |
| Does not use WAL to recover to a point in time. | Requires a valid base backup and full corresponding WAL. |

Never treat copying a running data directory with plain file copy as a valid physical backup. Use **pg_basebackup** or a PostgreSQL-supported low-level backup API workflow; ensure required WAL segments are archived and verified.

### 7.4. Indexes May Need Verification or Rebuilding

A logical restore can recreate indexes from archive DDL, though index creation consumes time and resources. After a restore or bulk load, verify the index exists, the operator class matches the metric, and query plans use the index when appropriate. Run **ANALYZE** to update statistics. With physical restores, index data resides in the backup, yet you must still verify extension version, integrity, and performance on the target host.

## 8. Backing Up and Restoring Qdrant

Qdrant provides collection snapshots and full storage snapshots. A collection snapshot contains the collection's configuration, points, and payloads at a point in time. Collection aliases are not included in collection snapshots, so they must be saved and restored separately.

### 8.1. Creating a Collection Snapshot

Example creating a snapshot via REST API:

~~~bash
curl -X POST \
  "http://localhost:6333/collections/knowledge_chunks/snapshots" \
  -H "api-key: $QDRANT_API_KEY"
~~~

Download the snapshot to backup storage:

~~~bash
curl -X GET \
  "http://localhost:6333/collections/knowledge_chunks/snapshots/$SNAPSHOT_NAME" \
  -H "api-key: $QDRANT_API_KEY" \
  --output knowledge_chunks.snapshot
~~~

Variables in this example must be supplied via a secret manager or secure environment; never hardcode API keys in scripts or logs.

In distributed deployments, collection snapshots must be created on every node holding shards of data you need to protect. A snapshot from one node contains only that node's portion of data. Save node/shard mappings and manifests to know which snapshots assemble into a complete backup set.

### 8.2. Restoring a Collection Snapshot

You can upload a snapshot to the target collection:

~~~bash
curl -X POST \
  "http://localhost:6333/collections/knowledge_chunks_restored/snapshots/upload?priority=snapshot" \
  -H "api-key: $QDRANT_API_KEY" \
  -H "Content-Type: multipart/form-data" \
  -F "snapshot=@knowledge_chunks.snapshot"
~~~

When creating a new collection from a snapshot, **priority=snapshot** tells Qdrant the snapshot is the authoritative data source. If restoring into a non-empty node/collection, understand the priority options: **replica** prefers existing data, **snapshot** prefers the snapshot, and **no_sync** is for specialized operational scenarios.

Qdrant restricts snapshot compatibility across clusters to the same minor version or the next minor version per current documentation. Check source/target versions before restoring; never assume a snapshot from an arbitrary major/minor version will work on the latest target.

### 8.3. Collection Snapshots vs. Full Storage Snapshots

| Snapshot Type | Includes | Limitations to Remember |
|---|---|---|
| Collection snapshot | Collection configuration, points, and payloads. | Omits aliases; distributed setups require per-node snapshots. |
| Full storage snapshot | Entire storage and aliases. | Single-node only; restored via Qdrant CLI at startup. |
| Qdrant Cloud backup | Managed cluster-level backups. | Check features/retention by plan and Cloud environment. |

Do not use single-node full storage snapshots as a backup plan for distributed clusters. For Qdrant Cloud, consult Cloud backup/restore documentation rather than assuming all self-hosted CLI operations apply.

## 9. Backing Up and Restoring Milvus

Milvus has a dedicated tool, **Milvus Backup**, providing a CLI and HTTP API for collection backup/restore. The Milvus Backup version is independent of the Milvus server version; check compatibility for both.

### 9.1. Creating a Collection Backup

Example using Milvus Backup 0.6.x CLI:

~~~bash
./milvus-backup check --config configs/backup.yaml

./milvus-backup create \
  --filter knowledge_chunks \
  -n knowledge_backup_001 \
  --config configs/backup.yaml

./milvus-backup get \
  -n knowledge_backup_001 \
  --config configs/backup.yaml
~~~

The configuration file must accurately specify the Milvus endpoint, management endpoint, object storage in use, and backup destination. Test connectivity before creating backups. Preserve the entire backup directory in object storage; do not copy only a few metadata files.

With Milvus Backup 0.6.0, **format=auto** selects snapshots for Milvus 3.0 and binlogs for supported Milvus 2.x versions. Official backup/restore support for Milvus 3.0 starts with Milvus 3.0.1. Check the compatibility matrix and use matching binaries/configurations for your release; do not apply 0.5.x commands to 0.6.x without following upgrade guides.

### 9.2. Restoring a Collection

Example restoring a collection with suffix **_restored**:

~~~bash
./milvus-backup restore \
  --filter knowledge_chunks_restored \
  -n knowledge_backup_001 \
  -s _restored \
  --config configs/backup.yaml
~~~

In the CLI, **--filter** is applied after **-s** or **--rename** renames collections. Therefore, the filter must match the target collection name. A non-matching filter can result in no collection being created even though the command exits without obvious errors; always inspect collections after restoring.

### 9.3. Post-Restore Verification

Milvus recommends verifying collection existence, schema, entity counts, sample scalar/vector values, and search results. If restore did not recreate vector indexes, create indexes matching the schema before loading the collection or running queries per backend procedures.

External collections may be skipped during backup. A backup task reporting success does not mean external data was backed up; inventory and protect sources outside the tool's scope separately.

## 10. SimpleVectorStore and JSON Snapshots

**SimpleVectorStore** keeps data inside JVM memory. Its implementation provides **save(File)** and **load(File)** to serialize/restore the store via JSON. This is a utility for demos or tests, not a production backup system.

~~~java
import java.io.File;

import org.springframework.ai.embedding.EmbeddingModel;
import org.springframework.ai.vectorstore.SimpleVectorStore;

SimpleVectorStore store = SimpleVectorStore.builder(embeddingModel).build();

// Save JSON snapshot intentionally as controlled by the application.
store.save(new File("./data/simple-vector-store.json"));

// On restart, create the store and load the snapshot.
SimpleVectorStore restored = SimpleVectorStore.builder(embeddingModel).build();
restored.load(new File("./data/simple-vector-store.json"));
~~~

The application must explicitly call **save** and **load**; do not assume changes are automatically persisted to disk. The JSON file contains text, metadata, and vectors, so protect it like sensitive data. It provides no transactions, replication, point-in-time recovery, multi-JVM synchronized backups, or production restore mechanisms.

## 11. Role and Limitations of Spring AI VectorStore

Spring AI provides a common abstraction to add, update, delete, and search **Document** objects. **VectorStore** provides **add**, **upsert**, **delete**, and similarity search methods; the interface does not provide a portable backup/restore API across backends.

This means:

- For PGvector, use PostgreSQL's backup/restore tools.
- For Qdrant, use collection/full storage snapshots or appropriate managed backups.
- For Milvus, use the matching version of Milvus Backup.
- For SimpleVectorStore, use JSON save/load for demos/tests.
- To rebuild, use the source of truth and the Spring AI ingestion pipeline.

### 11.1. Rebuilding the Projection via VectorStore

When rebuilding an index from the source of truth, the application can reload documents, chunk them, build **Document** instances, and call **add**:

~~~java
List<Document> documents = sourceRepository.loadDocumentsForIndexing();
List<Document> chunks = chunker.splitAll(documents);

// The store generates embeddings using the configured EmbeddingModel.
vectorStore.add(chunks);
~~~

If the application already holds compatible vectors and the implementation supports **upsert**, you can pass **EmbeddedDocument** to avoid re-embedding. **upsert** replaces by ID in supporting implementations; do not assume every backend/version behaves identically.

Rebuilds require stable IDs, complete metadata, and an old-chunk cleanup workflow. Otherwise, re-running can create duplicate records or leave chunks from older revisions behind.

### 11.2. When Should You Not Rebuild from the Current Embedding Model?

If the old model revision is retired, preprocessing changed, or vectors must be preserved identically, a backend snapshot may be the only way to recover the exact existing vectors. Re-embedding with a new model builds a new projection rather than restoring the prior state byte-for-byte.

Retain necessary model versions and configurations when exact reproducibility is required. If keeping the old model is impossible, mark the rebuild as a migration to a new embedding space and evaluate retrieval before shifting query traffic.

## 12. Ordered End-to-End Restore Workflow

A runbook can be divided into the following phases:

1. **Identify the recovery point:** choose backup ID, source checkpoint, point in time, and target RPO.
2. **Isolate the target environment:** restore into a new database/collection or dedicated namespace to avoid overwriting live data.
3. **Verify compatibility:** server version, backup tool version, extensions, dimensions, metric, model, and metadata schema.
4. **Restore the source of truth:** restore databases/files/object storage along with necessary roles/policies.
5. **Restore the vector backend:** load snapshots/backups and configure collections/tables/indexes.
6. **Restore manifest and checkpoints:** determine the latest revision/event already captured in the snapshot.
7. **Replay missing events:** process post-checkpoint events with an idempotent consumer in order.
8. **Verify data:** counts, IDs, metadata, vector dimensions, sample checksums, and revisions.
9. **Verify queries:** run known queries, filters, Top K checks, and source lookups.
10. **Verify security:** tenant isolation, authorization, roles, and access policies.
11. **Shift traffic:** switch alias/config or use blue-green cutover after all checks pass.
12. **Monitor post-restore:** queue lag, indexing freshness, error rates, latency, and backend logs.

~~~mermaid
flowchart TD
    A["Select backup + checkpoint"] --> B["Check versions and compatibility"]
    B --> C["Restore source of truth"]
    C --> D["Restore vector snapshot"]
    D --> E["Replay events after checkpoint"]
    E --> F["Verify count, ID, metadata, dimension"]
    F --> G["Run known-query + filter tests"]
    G --> H["Verify authorization"]
    H --> I["Switch alias / query traffic"]
    I --> J["Monitor freshness, latency, errors"]
~~~

Do not shift traffic simply because the restore command returned success. The backend may have loaded data while indexes are not yet ready, aliases have not switched, or metadata filters are not functioning.

## 13. Post-Restore Integrity Checks

A verification suite should combine structural, count-based, and search behavior checks.

| Check Group | Verification Examples |
|---|---|
| Backup artifact | Files complete, checksums valid, manifest readable, no missing nodes/shards. |
| Collection/table | Exists with exact name, schema, dimensions, metric, and payload fields. |
| Counts | Point/chunk counts by collection, source ID, and revision. |
| IDs | No expected IDs missing, no unintended duplicates. |
| Metadata | Tenant, source, revision, page, chunk index, and filter fields have valid types. |
| Vectors | Right dimensions, no NaN/infinity, verify sample norms and checksums if available. |
| Indexes | HNSW/IVFFlat or backend index exists and is ready. |
| Alias/routing | Query service points to the restored collection/index. |
| Retrieval | Known queries return expected chunks in Top K. |
| Authorization | Users/tenants cannot see out-of-scope data. |
| Freshness | Active revision matches checkpoint after replay. |

### 13.1. Using a Known-Query Set

Before backing up, save a test query suite with expected results: query text, tenant/filter, expected source ID or chunk ID, Top K, and evaluation metric. After restoring, re-run the same suite.

Do not require every ANN result to match identically if the index was rebuilt or approximate settings differ; use Recall@K/overlap and verify critical sources. When exact search is used, you can compare result sets more strictly.

### 13.2. Checking Vector and Embedding Compatibility

Sample chunks with known sources/revisions:

- Verify vectors have the right dimensions.
- Verify model/version in the manifest matches indexing metadata or configuration.
- If rebuilt, generate a fresh embedding from the same text and compatible model and compare vectors within an appropriate tolerance.
- If the model changed, do not require new vectors to equal old vectors; evaluate retrieval as a new migration.

Do not check dimensions alone. Two models with identical dimensions can still produce vectors that cannot be compared directly.

## 14. Restore Testing and Disaster Recovery Drills

A backup is only trustworthy once a restore has been tested. A drill schedule can include:

- **Daily/periodic:** check backup jobs, checksums, sizes, and age of the newest backup.
- **Weekly or risk-based:** restore a collection/database into an isolated environment and run smoke tests.
- **Quarterly or before major upgrades:** end-to-end drill from source restore to query traffic, measuring actual RTO and RPO.
- **After model/schema/backend changes:** re-verify compatibility manifests and runbooks.

Record timings for each phase: download, database restore, collection restore, index rebuild, event replay, warm-up, and verification. Measured data shows whether the RTO is achievable.

A successful backup job does not prove the snapshot is readable, the target version is compatible, or the query service will work after restore. Only a restore drill exercises the entire recovery path.

## 15. Protecting Backups and Sensitive Data

Backups often hold full chunk contents, metadata, vectors, and sometimes access-control data. Apply security controls equal to or stricter than the source environment.

- Encrypt in transit and at rest; manage keys via KMS/secret manager.
- Restrict read/write permissions on backup buckets by service account and operational role.
- Isolate backups from the same failure domain as the database/vector cluster.
- Enable versioning/object lock or immutable retention when protection against accidental deletion/ransomware is required.
- Never write API keys, passwords, or tokens into manifests, shell history, or logs.
- Verify checksums and artifact signatures/provenance before restoring.
- Define retention, legal holds, and backup deletion workflows per data policy.
- Protect pg_dump files, Qdrant snapshots, Milvus backups, and SimpleVectorStore JSON files as sensitive data.

When restoring into a test environment, check data policies: must personal data be masked or stripped before granting access to development teams?

## 16. Common Mistakes

- **Backing up only the vector store:** losing the source of truth, permissions, or event logs prevents complete recovery. Protect source, projection, and checkpoints.
- **Source and vector snapshots at different logical points:** restore may miss or duplicate events. Save watermarks and replay post-checkpoint events.
- **Assuming Spring AI has a portable backup API:** VectorStore defines no generic backup/restore API. Use native backend tools.
- **Restoring snapshots with an arbitrary backend version:** formats may be incompatible. Check source/target and backup tool versions.
- **Forgetting the pgvector extension:** PostgreSQL restore cannot create types/operators without the extension binary installed. Install a compatible extension and verify its version.
- **Backing up only schemas without roles/global objects:** applications lack permissions to connect or query after restore. Manage globals and grants separately.
- **Taking Qdrant collection snapshots while forgetting aliases:** collections exist yet applications still point to the wrong names. Back up aliases or routing config separately.
- **Snapshotting only one node of distributed Qdrant:** misses shards on other nodes. Snapshot every node or use cluster-aware backups.
- **Restoring Qdrant with an unsuitable default priority:** snapshot data may not take precedence on the target. Choose the priority fitting the restore scenario.
- **Using the wrong Milvus Backup version:** CLI/config is incompatible with the server. Pin the backup tool and check the compatibility matrix.
- **Assuming Milvus backup includes external collections:** external collections outside scope are skipped. Inventory sources and back them up separately.
- **Failing to verify indexes after Milvus restore:** collections contain data without vector indexes built. Build matching indexes, then load and test search.
- **Using SimpleVectorStore JSON for production DR:** manual in-memory snapshots lack durability/HA. Use a database or backend with supported backups.
- **Rebuilding with a new model and treating it as restoring the old one:** vector spaces changed. Explicitly treat it as a migration and re-evaluate retrieval.
- **Checking row counts alone:** counts may match while metadata, vectors, filters, or queries are broken. Run known-query and authorization tests.
- **Never rehearsing restores:** backups may be corrupted or too slow to meet RTO. Periodically restore into an isolated environment.

## 17. Backup and Restore Checklist

- [ ] Define RPO, RTO, and data scope to protect.
- [ ] Identify source of truth, vector projection, and event/checkpoint mechanisms in use.
- [ ] Record a manifest covering backend, versions, dimensions, metric, model, chunker, and metadata schema.
- [ ] Create consistent checkpoints between source of truth and vector store.
- [ ] Choose native backup tools per backend: PostgreSQL, Qdrant, Milvus, or demo JSON.
- [ ] Protect required schemas, extensions, roles, aliases, collection configs, and index settings.
- [ ] Verify checksums, artifact completeness, versions, and backup readability.
- [ ] Restore into an isolated environment before shifting traffic.
- [ ] Check counts, IDs, revisions, metadata, vector dimensions, and index readiness.
- [ ] Replay post-checkpoint events in order using idempotent operations.
- [ ] Run known-query, filter, Top K, source lookup, and authorization tests.
- [ ] Measure actual restore duration and compare against RTO.
- [ ] Monitor freshness, queue lag, latency, and error rates after shifting traffic.
- [ ] Rehearse restores periodically and update runbooks after every backend/model change.

Recovering vector data depends on more than having a snapshot file. You must restore the right source, vector projection, model configuration, and indexes, then verify queries operate within valid permission scopes. When manifests, checkpoints, and restore drills are maintained alongside backup artifacts, a Spring AI system can recover in a controlled manner or rebuild projections without confusing an old index with current data.

## References

- [Spring AI Reference: Vector Databases and VectorStore API](https://docs.spring.io/spring-ai/reference/api/vectordbs.html)
- [PostgreSQL Documentation: pg_dump](https://www.postgresql.org/docs/current/app-pgdump.html)
- [PostgreSQL Documentation: pg_restore](https://www.postgresql.org/docs/current/app-pgrestore.html)
- [PostgreSQL Documentation: Continuous Archiving and Point-in-Time Recovery](https://www.postgresql.org/docs/current/continuous-archiving.html)
- [Qdrant Documentation: Snapshots](https://qdrant.tech/documentation/snapshots/)
- [Qdrant Documentation: Cloud Backups](https://qdrant.tech/documentation/cloud/backups/)
- [Milvus Documentation: Milvus Backup Overview](https://milvus.io/docs/milvus_backup_overview.md)
- [Milvus Documentation: Backup and Restore Commands](https://milvus.io/docs/milvus_backup_0_6_cli.md)
- [Milvus Documentation: Snapshot Backup and Restore](https://milvus.io/docs/snapshot-backup-and-restore.md)
