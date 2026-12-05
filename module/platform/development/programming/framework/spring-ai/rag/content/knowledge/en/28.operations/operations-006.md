# Backing Up Source Documents, Metadata, and Reindexing Configurations

A RAG system can only recover reliably when the organization preserves the source documents, the metadata describing them, and the configuration that produced the chunks and embeddings. Backing up only the vector database is usually insufficient: after an incident, the application may restore vectors without knowing which document versions produced them, which embedding model was used, or which access filters apply. Conversely, keeping only raw source files is not enough to quickly restore a large index without a manifest and a rebuild workflow.

In the **SPRING_AI_RAG** module, backup and reindexing are part of data lifecycle operations. The goal is to restore sources, rebuild metadata, and recreate the index under a known configuration version while verifying consistency, protecting ACLs, measuring recovery time, and safely switching traffic. This lesson explains how to design a multi-layered backup strategy, manage ingestion manifests, reindex with Spring AI, verify post-restore quality, and rehearse recovery.

## 1. Why Back Up Sources, Metadata, and Configurations Together?

A RAG pipeline transforms source documents into multiple derived artifacts:

~~~text
Source documents
    |
    v
Parser / normalization
    |
    v
Document + metadata
    |
    v
Chunking
    |
    v
Embedding model
    |
    v
Vector store / search index
    |
    v
Retrieval and generation
~~~

Each step depends on inputs and configuration. The same PDF file can produce different chunks if you change the parser, header/footer stripping, chunk size, or overlap. The same chunk can produce a different vector if you change the embedding model, model version, normalization, or dimensions. Without this information, reindexing may yield a corpus different from the original without any obvious sign.

Protect at least three groups of data:

- **Source documents:** original files, versions, attachments, object keys, and checksums.
- **Metadata and lineage:** document IDs, tenants, ACLs, versions, chunk IDs, ingestion status, source-to-derived relationships, and timestamps.
- **Reindexing configuration:** parser, chunking, embedding model, vector store schema, metadata mappings, filter policies, and code/pipeline versions.

Vector indexes and caches can be backed up as derived data to shorten recovery time. However, given sources plus a complete manifest, many index types can be rebuilt. Choosing between backup or rebuild depends on cost, time, provider export capabilities, and RPO/RTO targets.

## 2. Distinguishing Backup, Snapshot, Replication, and Rebuild

These mechanisms serve different purposes:

| Mechanism | Purpose | Limitations |
|---|---|---|
| Backup | Store a copy recoverable from an earlier point in time | May be older than current data |
| Snapshot | Capture a consistent state of one store at a point in time | Scope depends on the service and snapshots may be out of sync with other stores |
| Replication | Maintain replicas to improve availability | Accidental deletions or logic corruption propagate to replicas |
| Export | Extract data in a portable format | May omit internal index structures or configuration |
| Rebuild / reindex | Recreate derived data from sources and configuration | Consumes time and compute, and can produce different results if the pipeline changed |

Replication does not replace backup. If a document is deleted by mistake or metadata is written wrongly, that change replicates immediately. Versioned backups with retention let you return to a pre-incident state.

A vector store snapshot also does not automatically guarantee consistency with object storage and the metadata database. If a snapshot is taken mid-ingestion, vectors might exist while lineage has not yet committed, or vice versa. You need a rule to establish a consistent recovery point across the whole pipeline.

## 3. Defining RPO and RTO Targets

Before choosing technologies, define acceptable data loss and downtime.

- **RPO (Recovery Point Objective):** maximum acceptable data loss measured in time.
- **RTO (Recovery Time Objective):** target time to restore the service to a defined operational level.

Illustrative example:

| Component | Target RPO | Target RTO | Rationale |
|---|---:|---:|---|
| Source files | 15 minutes | 2 hours | Authoritative input for rebuild |
| Metadata/ACL | 5 minutes | 30 minutes | Must restore accurate permissions |
| Vector index | 24 hours or rebuild | 4 hours | Can be regenerated from sources |
| Configuration manifest | Per release | 30 minutes | Must restore exact pipeline |
| Cache | No recovery required | 15 minutes | Can be repopulated |

These numbers are examples only. Each system must set targets based on criticality, corpus scale, cost, and business requirements. Never set vector store RPO/RTO while ignoring the time required to re-ingest documents, call the embedding provider, and verify results.

Measure actual RTO through drills. Database startup time does not represent RAG readiness; you must also restore sources, metadata, indexes, ACLs, caches, and validate retrieval.

## 4. Building an Inventory of Data to Back Up

First, list all systems storing relevant data or configuration:

- Object storage, file shares, or document repositories.
- Metadata databases and lineage tables.
- Ingestion state, job queues, and outboxes.
- Parsed content or chunk stores if persisted separately.
- Vector databases and search indexes.
- Mappings between document versions, chunk IDs, and vector IDs.
- ACLs, tenant mappings, and policy versions.
- Parser, OCR, chunking, and embedding configurations.
- Prompt or metadata templates affecting ingestion.
- Schemas, index definitions, and provider configurations.
- Cache namespaces or epochs if operational state must be restored.
- Audit logs and deletion ledgers.
- Secret references and connection configs, per secret management policy.

For each data source, record:

| Inventory field | Meaning |
|---|---|
| Data owner | Responsible team |
| System of record | Authoritative data source |
| Data class | Sensitivity classification |
| Backup method | Snapshot, export, versioning, or dump |
| Frequency | Backup cadence |
| Retention | Copy retention duration |
| Encryption | Encryption and key management method |
| Restore procedure | Recovery steps |
| Verification | How to prove the copy is valid |
| Dependencies | Components required before restoring |

Do not assume all data needs the same backup cadence. Source files may be continuously versioned while manifests change per release; caches can usually be skipped because they can be regenerated.

## 5. Protecting Source Files and Document Versions

Source documents form the foundation of rebuildability. Store files in repositories with version control and retention, preventing unrecoverable overwrites.

Common safeguards:

- Enable versioning or object version IDs.
- Enable soft delete or retention locks where appropriate.
- Encrypt data at rest and in transit.
- Enforce permissions by tenant and data group.
- Store checksums for every version.
- Separate buckets/containers by environment or data tier if needed.
- Replicate backups to an independent account or failure domain.
- Verify upload status and checksums before marking a source safely stored.

A metadata record should reference the exact object version, not just a filename:

~~~json
{
  "documentId": "policy-2026-014",
  "tenantId": "tenant-a",
  "source": {
    "objectKey": "policies/refund/policy.pdf",
    "versionId": "version-18",
    "sha256": "..."
  },
  "sourceRevision": "2026-04",
  "status": "ACTIVE"
}
~~~

This is an illustrative structure. Never store fabricated checksums or app-guessed version IDs; obtain them from the object store or actual ingestion run.

When a document is replaced, create a new revision and retain its relationship to the prior revision per retention policy. This enables restoring a specific index state and investigating differences across ingestion runs.

## 6. Backing Up Metadata and Lineage

Metadata governs how RAG searches, filters, and cites sources. Restoring vectors while losing metadata leaves the application unable to identify tenants, ACLs, versions, document states, or citation sources.

Metadata to back up may include:

- Document ID, tenant ID, and source revision.
- Source object key and object version.
- MIME type, parser results, and ingestion timestamp.
- Chunk ID, chunk ordinal, and document-chunk relationships.
- Vector record ID or corresponding identifier key.
- ACLs, classification labels, and policy version.
- Active, revoked, deleted, or legal hold status.
- Ingestion job ID, pipeline version, and checksum.
- Citation metadata and source locations.
- Deletion ledger or tombstones to apply after restore.

Identify the system of record for each field. For instance, ACLs may originate from an identity service or document repository. During restore, never let stale metadata overwrite current permissions if policy requires fetching the latest permissions from the authoritative system.

Lineage should support traversing from a document version to every generated chunk/vector record and back. This relationship serves backups, rebuilds, data deletion, and audits alike.

## 7. Backing Up Reindexing Configuration

Backing up files and metadata may still fail to reproduce an index without the pipeline configuration. Version every parameter capable of altering outputs.

A manifest may contain:

| Configuration group | Attributes to store |
|---|---|
| Parser | Name, version, OCR engine, language, and extraction options |
| Normalization | Unicode rules, header/footer stripping, table handling |
| Chunking | Strategy, chunk size, overlap, separators, and metadata mapping |
| Embedding | Provider, model ID, model revision, dimensions, normalization |
| Vector store | Provider, collection, schema, distance metric, filter mapping |
| Ingestion | Code revision, container image, or build ID |
| Security | Tenant mapping, ACL policy version, classification rules |
| Citation | Source locator, page/section mapping, and format |

Never place API keys, passwords, or secret tokens in the manifest. Store only references to a secret manager and non-secret configuration versions. On restore, re-provision credentials for the target environment and verify least-privilege access.

Manifests should be immutable per pipeline release. If a parameter is modified, create a new manifest version so both old and new indexes remain reproducible.

## 8. Storing the Manifest of an Ingestion Run

An ingestion manifest can be persisted alongside each document version or per batch:

~~~yaml
pipeline:
  id: rag-ingestion-v7
  codeRevision: 8f31c2a
  imageDigest: sha256:...
source:
  documentId: policy-2026-014
  sourceVersion: version-18
  checksum: sha256:...
parsing:
  parser: pdf
  parserVersion: 3.2
  ocrEnabled: true
chunking:
  strategy: recursive
  chunkSize: 800
  overlap: 120
embedding:
  provider: configured-provider
  model: embedding-model-revision
  dimensions: 1536
vectorStore:
  collection: knowledge-v7
  distanceMetric: cosine
security:
  aclPolicyVersion: 12
  tenantId: tenant-a
~~~

These values are examples illustrating structure. Actual model names, vector dimensions, strategies, and schemas must come from the executed configuration. Never use placeholder values as a production manifest.

Store manifests in a format with schema validation and versioning. An invalid manifest or one missing required fields must block a rebuild before writing data.

## 9. Backing Up the Vector Store vs. Rebuilding the Index

No single choice fits every application.

| Condition | Vector store backup | Rebuild from source |
|---|---|---|
| Very large corpus, expensive embeddings | Can shorten RTO | Can take a long time |
| Provider supports consistent snapshots | Suited for fast restore | Still needs a fallback plan |
| Embedding model change required | Old snapshots do not fit new index | Requires rebuild |
| Index can be regenerated from source | Backup acts as an accelerator | Can serve as primary strategy |
| Incomplete metadata/lineage | Snapshot can rescue current state | Rebuild struggles to reproduce accurately |
| Provider migration required | Export/import may be restricted | Rebuild is usually easier to control |

A practical strategy combines periodic vector store snapshots with source backups and immutable manifests. Snapshots enable fast recovery; sources and manifests enable rebuilding when snapshots fail, providers change, or an index must be regenerated under a new configuration.

Determine whether a snapshot includes metadata, index schemas, and replica state. A raw embedding export file is not necessarily sufficient to restore a collection together with its filter/index definitions.

## 10. Creating Consistent Backup Points Across Components

If sources, metadata, and the vector index are backed up at different times, a restored state may not correspond to a complete ingestion state.

Example:

1. Source revision 18 is uploaded.
2. Metadata records revision 18 as ingesting.
3. A vector snapshot is taken before revision 18 chunks are upserted.
4. Metadata backup is taken after ingestion finishes.

After restore, metadata claims revision 18 is ready, yet the vector snapshot lacks the corresponding vectors.

Use ingestion checkpoints or generation IDs to create consistency points:

- Every ingestion batch has a generation ID.
- Mark a batch complete only after all required artifacts are written.
- Backup manifests record committed generation IDs.
- Metadata snapshots and index snapshots reference the same generation or explicitly record skew.
- Restore promotes only verified generations.

If backends do not support distributed snapshots, persist checkpoints and run post-restore reconciliation to detect missing or extra artifacts.

## 11. Batch-Level Backups and Checkpoints

For large corpora, you do not need to rebuild everything after every change. Partition ingestion into batches by tenant, collection, source revision, or time.

A checkpoint should record:

- Batch ID and generation ID.
- List of source revisions in the batch.
- Expected Document, chunk, and vector counts.
- Count of successfully written records.
- Checksum or manifest digest.
- Pipeline version.
- Complete/partial/failed status.
- Start and completion timestamps.

Never mark a checkpoint complete merely because the queue is empty. Confirm that parsing, chunking, embedding, upserting, and metadata commits have all completed.

Checkpoints support crash resumption. Workers can resume from unfinished batches instead of re-ingesting the entire corpus, provided upserts are idempotent and versions are well-defined.

## 12. Designing a Layered Backup Strategy

A strategy typically comprises:

**Layer 1 — Fast operational copies**

Schedule database and vector store snapshots to match RPO. Store in a separate failure domain, encrypt, and test restoration.

**Layer 2 — Source of truth**

Version source files, metadata, and lineage. Keep ingestion manifests alongside source revisions to support rebuilds.

**Layer 3 — Configuration and deployment artifacts**

Archive code revisions, container image digests, schemas, parser/chunking/embedding configs, and policy versions. Manage secrets via a secret manager.

**Layer 4 — Deletion and audit state**

Maintain a deletion ledger/tombstones and policy states to reapply after restore. This prevents deleted documents from reappearing from an older snapshot.

**Layer 5 — Independent copies and drills**

Store backups outside the primary failure domain, verify checksums, and run periodic restore drills.

Do not simply copy a backup to another folder in the same account or fault zone and call it an independent copy. Failure domain boundaries must be defined according to your actual infrastructure.

## 13. Protecting Backups and Manifests

Backups often concentrate more sensitive data than active systems, so protect them strictly.

Measures:

- Encrypt in transit and at rest.
- Manage encryption keys independently from backup data.
- Restrict principals permitted to create, read, and restore backups.
- Separate backup operator permissions from data reader permissions where appropriate.
- Audit every download, restore, and retention change.
- Enable immutability or retention locks if required by business policy.
- Never store credentials in manifests or dump files.
- Verify backup integrity via checksums or signatures.
- Test restoration in an isolated environment before using in production.

An encrypted backup whose key is lost cannot be restored. Conversely, if keys are stored alongside backups with the same permissions, an attacker can compromise both. Establish separate key backup and recovery procedures with access controls and drills.

## 14. Restoring in Dependency Order

When recovering a RAG environment, restore order affects consistency. A reference sequence:

1. Restore secret references and infrastructure connectivity for the target environment.
2. Restore the metadata database and lineage.
3. Load the latest deletion ledger/tombstones.
4. Restore source files or verify object versions still exist.
5. Restore manifests and schemas.
6. Restore vector snapshots or create a new collection for rebuild.
7. Rebuild missing batches using checkpoints.
8. Synchronize ACLs and policy versions from authoritative systems.
9. Reconcile source, metadata, chunk, and vector counts.
10. Run retrieval validation and security tests.
11. Open traffic only after state is verified.

If restoring from an older vector snapshot, reapply the deletion ledger and policy changes that occurred after the snapshot timestamp. Never put an old index into service merely because the provider reports restore succeeded.

## 15. Reindexing from Source

Reindexing is the process of regenerating derived data from source documents and versioned manifests.

A general pipeline:

~~~text
Source inventory
      |
      v
Verify source version + checksum
      |
      v
Load ingestion manifest
      |
      v
Parse / normalize
      |
      v
Chunk with pinned configuration
      |
      v
Generate embeddings with pinned model
      |
      v
Write to new collection / generation
      |
      v
Validate count, metadata and retrieval
      |
      v
Apply ACL and deletion ledger
      |
      v
Promote index generation
~~~

Build the new index in parallel with the existing one rather than deleting the serving index and rebuilding in place. This allows testing, comparison, and rollback if the new generation fails.

Promote the new index only after all required batches complete and validation meets thresholds. During the rebuild, the old index continues serving requests per policy unless a security issue requires immediate shutdown.

## 16. Reindexing with Spring AI

Spring AI provides the **Document**, **EmbeddingModel**, and **VectorStore** abstractions for structuring the pipeline. An ingestion flow can read sources, create Documents, compute embeddings, and write to a vector store.

Conceptual example:

~~~java
public class ReindexBatchService {

    private final DocumentReader documentReader;
    private final DocumentTransformer transformer;
    private final EmbeddingModel embeddingModel;
    private final VectorStore vectorStore;

    public void reindex(SourceManifest manifest) {
        List<Document> sourceDocuments =
            documentReader.read(manifest.source());

        List<Document> normalized =
            transformer.transform(
                sourceDocuments,
                manifest.pipelineConfig()
            );

        List<Document> chunks =
            transformer.split(
                normalized,
                manifest.pipelineConfig().chunking()
            );

        // EmbeddingModel / VectorStore integration is provider-configured.
        vectorStore.add(chunks);
    }
}
~~~

This illustrates application-organized responsibility boundaries, not a verbatim compilable API. DocumentReader, DocumentTransformer, and SourceManifest here represent application abstractions. In real projects, use DocumentReader, DocumentTransformer, TokenTextSplitter, or components matching your installed Spring AI version.

Some VectorStore implementations automatically invoke EmbeddingModel on Document add; other architectures compute embeddings separately before writing. Verify the contract of your concrete implementation to avoid computing embeddings twice or writing vectors with incompatible dimensions.

## 17. Creating a New Collection/Generation and Cutover

In-place reindexing can disrupt service while batches are partially written. The blue-green model reduces risk:

~~~text
Current traffic
      |
      v
Index generation A  <--- serving

Rebuild from source
      |
      v
Index generation B  <--- isolated build
      |
      v
Validation + ACL + deletion reconciliation
      |
      v
Switch alias / routing to B
      |
      v
Observe metrics
      |
      +---- healthy ----> Retire A after retention window
      |
      +---- unhealthy --> Roll back routing to A
~~~

Generation A continues serving while generation B is built. After validation, the application switches the alias or routing configuration to B. Retain A for an approved rollback window before retiring it.

Not every vector store supports aliases or atomic collection swaps. Where unavailable, use collection configuration in application routing or a proxy layer. Cutover needs a single consistent switch point so requests never mix results from two incompatible generations.

## 18. Handling Changes During Reindexing

During a rebuild, source documents may continue changing: new documents added, edited, deleted, or ACLs revoked.

You can use one of these strategies:

- **Freeze window:** pause ingestion and source mutations during the rebuild.
- **Snapshot source:** rebuild from a source snapshot tied to a fixed generation.
- **Change log replay:** after rebuilding the snapshot, replay changes occurring after the checkpoint.
- **Dual write:** write concurrently to old and new indexes during transition, if consistency can be controlled.

A common approach is snapshot + change log replay:

1. Capture source checkpoint C.
2. Rebuild the new index from all source versions at C.
3. During rebuild, record new changes in a change log.
4. After rebuild, replay post-C changes in order.
5. Apply the latest deletion events and ACL updates.
6. Confirm the new generation has caught up.
7. Switch traffic.

Preserve update/delete ordering by version. A late-arriving older event must never overwrite a newer revision or resurrect a deleted document.

## 19. Ensuring Embedding and Schema Compatibility

A vector collection typically constrains vector dimensions and distance metrics. If a manifest specifies a different embedding model, you generally cannot write new vectors into an old collection.

Before reindexing, verify:

- Model ID and revision.
- Vector dimensions.
- Normalization and similarity calculation.
- Collection distance metric.
- Metadata fields and filter schema.
- ID strategy and uniqueness.
- Tenant partitions or namespaces.
- Embedding client/provider version.
- Batch limits and rate limits.

When changing dimensions or metrics, create a new collection. Never mix vectors from models with different dimensions or semantics inside the same index unless the backend supports it and the application has an explicit disambiguation strategy.

Even when dimensions match, a different embedding model produces a semantically incompatible vector space. Rebuild the entire collection for a new model revision rather than performing ad-hoc partial updates.

## 20. Quality Checks After Restore and Reindex

A technically successful restore does not prove retrieval works properly. Verify across multiple layers:

**Data integrity**

- Source checksums match manifests.
- Document and chunk counts match checkpoints.
- No missing vector IDs or required metadata.
- Zero out-of-tenant records.
- All required tombstones and deletion events applied.

**Compatibility**

- Dimensions and distance metric are correct.
- Metadata filters execute properly.
- ACL and tenant filters are enforced.
- Citation locators point to valid source versions.

**Retrieval quality**

- Recall@K on a benchmark query set.
- Precision@K or relevance judgments.
- Coverage of evidence requirements.
- Duplicate rate and duplicate results.
- Latency and error rate.

Do not compare vector counts alone. Two indexes with identical record counts can still differ in content, embeddings, or metadata. Verify source/chunk checksums, manifest digests, and a curated evaluation query set.

## 21. Testing Retrieval and Citations After Recovery

Maintain a benchmark query set representing critical use cases. For each query, store:

- The question.
- Test tenant/principal.
- Expected source document/version.
- Expected chunk or supported claim.
- Expected top-K results by relevance.
- Expected citation locator.
- Query cohort and criticality.

After restore, rerun this set and compare against baseline. Exact top-K ordering need not be identical if models or index engines exhibit nondeterminism, but recall, relevance, and citation validity thresholds must be met.

Also include negative tests:

- Unauthorized principals receive no documents.
- Deleted documents never appear.
- Older revisions are never preferred over current revisions.
- Queries without evidence do not fabricate citations.
- Tenant filters never return another tenant's results.

## 22. Reconciling Sources, Metadata, and Indexes

Reconciliation compares data stores to uncover drift after backup/restore or ingestion.

Examples:

| Check | Anomaly sign | Action |
|---|---|---|
| Source version lacks metadata | Orphan file | Trigger ingestion request or quarantine |
| Metadata ACTIVE but missing vectors | Index missing data | Rebuild batch |
| Vector lacks lineage | Orphan record | Isolate and investigate |
| Chunk count differs from manifest | Different parser/chunking or missing batch | Check pipeline version |
| Stale ACL version | Risk of data exposure | Sync policies before serving |
| Tombstone exists yet vectors remain | Incomplete deletion | Resume deletion workflow |
| Citation points to missing source version | Unable to open source | Restore source or mark citation unavailable |

Reconciliation should not automatically delete every record lacking metadata. A record might belong to an in-flight batch or a migrated source. Use checkpoints, generations, and states to decide between repair, quarantine, or deletion.

## 23. Handling Corrupted, Missing, or Undecryptable Backups

Backups can be corrupted, missing segments, or undecryptable due to key rotation. Maintain multiple recovery points and integrity checks.

Steps:

1. Verify checksums/signatures before restoring.
2. Check the backup catalog and dependencies.
3. Verify encryption keys are usable.
4. Select the most recent validated snapshot.
5. Restore into an isolated environment.
6. Reconcile metadata and sources.
7. Rebuild index portions that cannot be restored.
8. Run retrieval and ACL tests.
9. Record any unrecoverable data and business impact.

Never overwrite a good backup with an unverified export. Retain multiple backup generations and automate verification after backup creation.

## 24. Security and Deletion Ledger Processing After Restore

A backup may contain documents deleted after the backup timestamp. Therefore, restoration must reapply the latest deletions and permission revocations before opening traffic.

Requirements:

- Store the deletion ledger somewhere accessible independently of the restored snapshot.
- Compare document IDs/versions in the snapshot against active tombstones.
- Never ingest or upsert revoked versions.
- Invalidate stale caches and semantic caches.
- Sync ACLs/policies from authoritative systems.
- Keep an audit trail for deletion replays.
- Test scenarios where documents were deleted after a snapshot yet before restore.

If you cannot determine exactly which data was deleted after a snapshot, do not immediately expose the index. Restore in an isolated zone, run reconciliation, and rebuild any scopes that cannot be proven safe.

## 25. Recovery Drills and Runbooks

A backup procedure is trustworthy only once tested via restoration. Run drills periodically and after major changes to providers, schemas, or ingestion pipelines.

A runbook may cover:

1. Identify the incident and blast radius.
2. Select a recovery point aligned with RPO.
3. Provision an isolated recovery environment.
4. Verify backups, keys, and manifests.
5. Restore metadata/lineage and the deletion ledger.
6. Restore sources or verify object versions.
7. Restore vector snapshots or rebuild the index.
8. Reconcile and resolve discrepancies.
9. Run ACL, retrieval, citation, and quality tests.
10. Measure actual recovery time against RTO.
11. Switch traffic or keep the service in degraded mode.
12. Document drill outcomes and update the runbook.

Rehearse at least these scenarios: vector store loss, metadata database corruption, lost object storage versions, embedding model deprecation, restoring an old snapshot containing deleted documents, and mid-batch reindex failures.

## 26. Observing Backups and Reindexing in Production

Operational metrics should include:

- Latest backup timestamp and backup age.
- Backup success/failure and checksum verification.
- Protected source document/version count.
- Metadata record and lineage edge count.
- Snapshot generation ID.
- Reindex batch count, progress, and failures.
- Document/chunk/vector counts per generation.
- Embedding requests, tokens, cost, and rate limits.
- Parse, chunk, embed, and upsert durations.
- Orphan count, missing vectors, and unapplied tombstones.
- Actual restore duration.
- Whether RPO/RTO targets were met.
- Retrieval quality and ACL test results after cutover.

Do not log document content or secrets to track progress. Use generation IDs, batch IDs, protected document IDs, counts, checksums, and error codes.

Fire alerts when backups become overdue, backup verification fails, reindexing stalls, orphan counts rise, the deletion ledger remains un-replayed, or a new generation fails validation.

## 27. Common Implementation Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Backing up vector store only | No sources or lineage to rebuild | Back up sources and metadata |
| Backing up source files only | Loses chunking/embedding config | Version ingestion manifests |
| Treating replication as backup | Logic bugs or deletes propagate to replicas | Keep backups with independent retention |
| Inconsistent snapshots | Metadata and vectors out of sync on generation | Use checkpoints/generation IDs |
| Not recording model revision | Cannot reproduce compatible embeddings | Pin model and dimensions |
| Reindexing active collection in place | Downtime or half-built index | Build new generation and cut over |
| Skipping ACLs during restore | Risk of exposing unauthorized data | Sync policies before opening traffic |
| Failing to replay deletion ledger | Deleted documents reappear | Reapply tombstones after restore |
| Skipping source checksum checks | Rebuilds from wrong file version | Verify checksums and object versions |
| Comparing vector counts only | Misses content or metadata corruption | Reconcile lineage and run test queries |
| Never rehearsing restores | Actual RTO exceeds targets | Run recovery drills |
| Writing secrets into manifests | Credential leaks through backups | Use secret manager references |

## 28. Implementation Workflow

Implement in order:

1. Define RPO/RTO for sources, metadata, indexes, and manifests.
2. Inventory data stores and dependencies.
3. Standardize document IDs, source versions, chunk IDs, and vector IDs.
4. Set up versioning, checksums, and backups for sources.
5. Back up metadata, ACLs, lineage, and the deletion ledger.
6. Create versioned ingestion manifests for parsers, chunking, embeddings, and vector schemas.
7. Set up vector store snapshots/exports per provider capabilities.
8. Add checkpoints and generation IDs for batch ingestion.
9. Build a restore procedure following dependency order.
10. Build a reindex pipeline into new collections/generations.
11. Sync source mutations and deletion events during rebuilds.
12. Run reconciliation, ACL, retrieval, and citation tests.
13. Cut over via alias or rollback-capable routing.
14. Rehearse failure scenarios and measure RPO/RTO.
15. Monitor backup age, reindex progress, orphan records, and retrieval quality.

Start with a small dataset having a complete manifest, back it up, and restore it in a test environment. Only after proving you can reproduce the exact source version, chunking, and embedding configuration should you scale the process to the full corpus.

## 29. Pre-Release Checklist

- RPO and RTO are defined for each data group.
- Sources, metadata, lineage, indexes, caches, and manifests are inventoried.
- Source files have versions and checksums.
- Metadata includes document ID, tenant, source revision, and ACL version.
- Mappings exist from document versions to chunk/vector IDs.
- Parser, normalization, chunking, and embedding configs are versioned.
- Model revision, dimensions, and distance metric are pinned.
- Manifests contain no secrets; only secret manager references.
- Backups have encryption, retention, and controlled access.
- Backups reside outside the protected failure domain.
- Checkpoints/generation IDs exist for batch ingestion.
- Source, metadata, and vector snapshots are reconciled for consistency.
- Deletion ledger is stored independently and replayed after restore.
- Reindexing creates a new generation and never overwrites the serving index.
- Changes occurring during rebuild are replayed or handled via a freeze window.
- ACLs, tenant filters, and citations are verified before cutover.
- Retrieval quality is compared against baseline.
- Generation rollback capability exists.
- Restores have been rehearsed and actual RPO/RTO measured.
- Alerts cover overdue backups, failed reindexes, and reconciliation anomalies.
- Audit logs contain no document content or secrets.

Backing up and reindexing must be treated as a version-controlled workflow. Source documents guarantee reproducibility, metadata and lineage identify which data belongs to which source, and manifests specify the exact parser, chunking, embedding, and schema that built the index. Combining verifiable backups, consistent checkpoints, a deletion ledger, new-generation reindexing, and pre-cutover ACL and retrieval verification lets a Spring AI RAG application recover from incidents while preserving data integrity and access control.

## References

- [Spring AI — Vector Store API](https://docs.spring.io/spring-ai/reference/api/vectordbs.html)
- [Spring AI — ETL Pipeline](https://docs.spring.io/spring-ai/reference/api/etl-pipeline.html)
- [Spring AI — Document Readers](https://docs.spring.io/spring-ai/reference/api/etl-pipeline.html#_document_readers)
- [Spring AI — Document Transformers](https://docs.spring.io/spring-ai/reference/api/etl-pipeline.html#_document_transformers)
- [Spring AI — Embedding Model API](https://docs.spring.io/spring-ai/reference/api/embeddings.html)
