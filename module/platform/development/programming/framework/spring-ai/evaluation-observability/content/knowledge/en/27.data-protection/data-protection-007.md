# Retention, Deletion, and Data Lineage

A Spring AI request can create many copies of data: the original request, conversation history, assembled prompt, RAG chunks, model response, tool arguments/results, logs, spans, evaluation cases, scores, reports, and exports. When a conversation or customer record needs to be deleted, deleting a row in the request table is rarely enough. Content may still sit in vector indexes, caches, object storage, evaluation datasets, tracing backends, downloaded files, or backups.

**Retention, deletion, and data lineage must be designed as an end-to-end lifecycle from the source to every copy and derived dataset.** Each data class needs a purpose, owner, retention limit, deletion mechanism, and proof of execution. Lineage tells where data came from, which steps it passed through, which dataset/evaluation/prompt/model versions used it, and where copies reside.

This lesson belongs to the **Data Protection** chapter of the **SPRING_AI_EVALUATION_OBSERVABILITY** module. The module evaluates Spring AI application quality using datasets, relevance criteria, fact checking, and RAG/tool calling testing; while also measuring metrics, traces, cost, and latency to locate causes of regressions across prompt, model, and pipeline versions. This lesson focuses on retention periods, safe deletion, and data lineage to protect information while preserving evaluation reproducibility.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Classify Spring AI data by purpose, sensitivity, and lifecycle.
2. Design separate retention schedules for logs, metrics, traces, prompts, RAG documents, evaluation records, and audit events.
3. Distinguish TTL, logical deletion, physical deletion, anonymization, and cryptographic erasure.
4. Map sources, copies, caches, indexes, exports, backups, and derived data.
5. Build data lineage/provenance for documents, chunks, prompts, model calls, evaluation runs, and reports.
6. Design controlled deletion workflows with retries, tombstones, auditing, and verification.
7. Handle backups, immutable storage, legal holds, and data sent to external providers.
8. Link evaluation scores to dataset, rubric, prompt, model, and pipeline versions.
9. Use lineage metadata without putting PII/raw content into telemetry.
10. Test retention, deletion propagation, and lineage completeness.

## 2. Why Do Retention and Lineage Matter for Spring AI?

A user question can be stored in ingress logs, a conversation database, prompt traces, evaluator inputs, and support tickets. A RAG document can be split into many chunks, embeddings, index records, and cache entries. A model response can be reused in reports, benchmarks, or later dataset versions.

Without lifecycle management:

- Sensitive data persists beyond its original purpose.
- Deletion requests fail to remove all copies.
- Older datasets continue holding data deleted at the source.
- The team cannot tell which prompt/model/rubric version produced a score.
- A vector chunk cannot be traced back to its source document for updates or deletion.
- Backup restores can reintroduce deleted data back into the system.
- You cannot explain who ingested, transformed, evaluated, or exported data.

Retention limits how long data lives. Deletion terminates storage and access. Lineage describes origin and transformation relationships. These three capabilities complement one another.

## 3. Data Classification and Owner Assignment

Do not apply a single TTL to everything. First, build an inventory and assign an accountable owner for each group.

| Data group | Examples in Spring AI | Typical owner |
|---|---|---|
| **Operational metadata** | Duration, status, model family, token count, error category. | Service/platform owner. |
| **Logs** | Application messages, exceptions, access events. | Service/security owner. |
| **Traces** | Spans for ChatModel, retriever, tools, and HTTP client. | Observability/platform owner. |
| **Conversation content** | User turns, assistant responses, conversation state. | Product/data owner. |
| **RAG source data** | PDFs, HTML, knowledge articles, source records. | Content/data owner. |
| **RAG derived data** | Chunks, embeddings, vector records, search indexes. | Search/AI platform owner. |
| **Evaluation data** | Cases, expected answers, gold facts, evidence, labels. | Evaluation/data steward. |
| **Model/prompt artifacts** | Prompt templates, model settings, release metadata. | AI engineering owner. |
| **Reports and exports** | CSV, JSON, dashboards, review attachments. | Report owner/recipient. |
| **Audit/security records** | Access, deletion, policy changes, break-glass. | Security/compliance owner. |
| **Backups and replicas** | Snapshots, WAL/archives, object versions. | Infrastructure/data platform owner. |

### 3.1. Document Classification and Purpose

Each data class should have a data class name, description, permitted purpose, classification, tenant scope, creation source, owner, primary storage and copies, retention trigger, expiration action, access permissions, and downstream consumers requiring notification.

Do not infer classification solely from table names or span names. A field named `message` can contain PII; a document reference can link to a Restricted document.

## 4. Distinguishing Retention, TTL, and Deletion

| Concept | Meaning | Example |
|---|---|---|
| **Retention policy** | Rule defining how long data is kept and for what purpose. | Redacted evaluation cases kept for 30 days after the run. |
| **TTL (time to live)** | Automatic expiration/deletion limit of a record or object via storage mechanisms. | Cache entry expires after 15 minutes. |
| **Logical deletion** | Marking data as no longer accessible through normal paths. | Setting a deleted timestamp so APIs stop returning the record. |
| **Physical deletion** | Removing data from storage as supported by the system. | Deleting objects, rows, and index records. |
| **Anonymization** | Transforming data so individuals are no longer identifiable in the assessed context. | Stripping identifiers and aggregating into sufficiently large groups. |
| **Cryptographic erasure** | Invalidating keys required to decrypt encrypted data. | Destroying a dataset's dedicated data-encryption key. |

TTL is useful for caches and temporary data, but it does not replace a controlled deletion workflow. Logical deletion can block access immediately while physical deletion runs asynchronously. Anonymization does not equate to deleting originals. Cryptographic erasure is effective only if key scope, encrypted copies, and key backups are properly designed.

### 4.1. Define When Retention Starts

Retention can start from ingestion/capture time, conversation end, evaluation run completion, dataset version archival, end of purpose/contract, or audit event creation. Specify the trigger, timezone, and behavior when a run is reopened. "Keep for 30 days" is incomplete without knowing when the 30 days begin.

### 4.2. No Single Retention Period Fits All Organizations

Durations in this lesson illustrate design patterns only. Real retention periods must be grounded in purpose, contracts, applicable regulations, data owners, security/privacy reviews, and operational needs. Short retention does not automatically make collection lawful; long retention also requires justification and controls.

## 5. Designing a Retention Schedule

A retention schedule should distinguish operational data, content, evaluation data, audits, and backups.

| Data class | Illustrative trigger | Illustrative retention | Expiration action |
|---|---|---:|---|
| **Cache entries** | From creation | 15 minutes–24 hours | TTL/eviction. |
| **Operational traces** | From ingestion | 7–14 days | Delete/expire per backend policy. |
| **Redacted application logs** | From write time | 14–30 days | Expire index/objects. |
| **Metrics aggregates** | From write time | 30–90 days or per trend needs | Downsample/expire. |
| **Production-derived evaluation content** | From capture/run end | 7–30 days | Delete content and derived copies per policy. |
| **Curated regression dataset** | From version approval | Project lifecycle, periodic review | Archive, revalidate, or delete. |
| **Prompt/model release metadata** | From release | Audit/reproducibility lifecycle | Archive metadata; delete secrets separately. |
| **Access/deletion audit** | From event creation | Per audit policy | Controlled archive/expiry. |
| **Backups** | Per backup cycle | Per backup policy | Expire snapshots/versions; handle restores. |

Numbers are illustrative schedule examples, not legal recommendations or production defaults.

### 5.1. Different Retention for Content vs. Metadata

You can delete raw prompts after creating redacted evaluation cases while keeping scores, rubric versions, and aggregate trends longer. However, scores can still be sensitive if linkable to specific people/tenants. Assess metadata linkability and purpose before deciding to keep it.

### 5.2. Review Schedules When Purpose Changes

If an evaluation dataset moves from internal debugging to a shared benchmark, its purpose and audience have changed. Re-evaluate processing basis where applicable, classification, redaction, access, retention, and provenance before reusing it.

## 6. What Are Data Lineage and Provenance?

**Data lineage** describes where data came from, which steps it traversed, which components/versions transformed it, and which derived data it produced. **Provenance** records proof of origin and processing history for an artifact or record.

In Spring AI, lineage can connect:

Source document → ingestion job → chunk → embedding → vector index → retrieval result → prompt context → model response → evaluation case → score/report.

### 6.1. What Questions Does Lineage Answer?

- Which document/version did this chunk come from?
- Which job and parser version ingested the document?
- Which embedding model/version generated the embedding?
- Which index/corpus version did the retrieval query use?
- Which prompt template version built the request?
- Which model provider/identifier and generation settings were used?
- Which tool schema/implementation version executed?
- Which rubric/evaluator version produced the score?
- Which datasets/reports contain derived cases?
- When a source is deleted or updated, which copies must be handled?

### 6.2. Lineage Does Not Mean Storing Full Content

Lineage typically needs opaque references, version IDs, timestamps, operation names, and transformation metadata. There is no need to put prompts, document text, or API keys into spans just to establish relationships. Content references must also be access-controlled; hard-to-guess IDs are not access control.

### 6.3. Provenance Must Have a Trusted Source

Origin metadata should be generated by verified ingestion pipelines, registries, or services. Never take source document IDs, tenant IDs, model versions, or rubric versions from unverified model outputs. If callers can self-declare lineage, reports can be wrong and deletion propagation will miss targets.

## 7. Lineage Diagram for RAG and Evaluation

```mermaid
flowchart TD
    SRC["Source document + version"] --> ING["Ingestion job"]
    ING --> PARSE["Parser / normalization"]
    PARSE --> CHUNK["Chunks"]
    CHUNK --> EMB["Embedding model version"]
    EMB --> IDX["Vector index / corpus version"]
    IDX --> RET["Retrieval result refs"]
    RET --> PROMPT["Prompt template version"]
    PROMPT --> GEN["Model + generation config"]
    GEN --> OUT["Response reference"]
    OUT --> CASE["Evaluation case"]
    CASE --> JUDGE["Rubric / evaluator version"]
    JUDGE --> SCORE["Score / report"]
    SRC -. deletion or update .-> IMPACT["Impact analysis"]
    IMPACT -.-> CHUNK
    IMPACT -.-> IDX
    IMPACT -.-> CASE
    IMPACT -.-> SCORE
```

When a source document is modified or deleted, lineage helps locate related chunks, embeddings/index entries, evaluation cases, and reports. Without lineage links, teams must scan all content or accept missed deletions.

## 8. Lineage Metadata to Store

| Group | Illustrative fields | Notes |
|---|---|---|
| **Identity** | artifact reference, parent references, tenant reference | Use opaque references; enforce access policy. |
| **Source** | source system, source reference, source version | Do not embed URLs with tokens or raw PII. |
| **Transformation** | operation, component, component version | E.g., parser, chunker, redactor, embedding. |
| **Model/prompt** | model family/version, prompt version | Do not store credentials or hidden config secrets. |
| **Evaluation** | dataset version, rubric version, evaluator version | Required to reproduce scores. |
| **Time** | created/processed timestamps, valid-from | Choose only necessary precision. |
| **Governance** | purpose, classification, retention policy version | Indicates usage/storage conditions. |
| **Deletion** | deletion state, tombstone reference, deleted timestamp | Must not contain deleted content. |

### 8.1. Use Content Hashes Appropriately

Hashes help detect content changes or duplicates, but hashing an email/document does not make data anonymous. If using fingerprints, consider dictionary attacks, access permissions, keying (e.g., HMAC where appropriate), and retention. Never use raw content hashes as metric labels.

### 8.2. Version Transformations

Parsers, chunkers, redactors, embedding models, retrieval configurations, and evaluators can all alter outputs. Store component/version and sanitized configuration references to explain why two ingest/evaluation runs differ.

### 8.3. Lineage Should Not Depend on a Single Trace

Trace retention is usually short and sampling can drop traces. Business lineage must persist independently in a proper metadata store to trace document → chunk → dataset → score even after traces expire.

## 9. Lineage in Spring AI Workflows

Spring AI provides abstractions for ChatClient, ChatModel, EmbeddingModel, VectorStore, and tools; lineage management usually requires additional application metadata/registries. Do not assume the framework automatically stores full provenance and lifecycles for every artifact.

### 9.1. Ingestion Lineage

When ingesting documents, record source reference/version, verified tenant/ACL scope, ingestion job ID and timestamp, parser/chunker version, chunk IDs and parent document relationships, embedding model/version and index/corpus version, classification, purpose, and retention policy version.

### 9.2. Retrieval Lineage

For each retrieval operation, record corpus/index version, retriever version, top-k, result count, filter policy version, and permitted opaque source references. Do not record raw chunk text in operational telemetry just to reproduce retrieval.

### 9.3. Prompt/Model Lineage

Record prompt template ID/version, model provider/family/version (if provided by the provider), generation parameter set/version, tool schema version, and pipeline release. Never store API keys, bearer tokens, or raw secrets in configuration snapshots.

### 9.4. Evaluation Lineage

Every score must attach to dataset version, case reference, prompt/model/pipeline version, evaluator/rubric version, and run ID. If the judge model changes, scores can shift even when candidate outputs stay identical; record sanitized judge identity/version and configuration.

## 10. Designing a Deletion Workflow

Data deletion must be a trackable, retryable, and verifiable workflow, not a single `DELETE` statement.

1. **Receive:** accept a deletion request or expiry event with a valid requester/source.
2. **Authorize:** verify permissions and scope; identify tenant/subject/artifact.
3. **Resolve lineage:** find sources, copies, chunks, embeddings, caches, evaluation cases, exports, and derived artifacts.
4. **Create tombstone:** record a deletion marker and state to prevent unintended re-ingestion/recreation.
5. **Block access:** logically delete/quarantine immediately to block queries while physical deletion runs.
6. **Propagate:** dispatch deletion tasks to each storage/index/cache/backend.
7. **Verify:** confirm each target was deleted or expired per policy.
8. **Record:** log audit outcomes and exceptions containing no raw content.
9. **Close:** close the request with sufficient evidence or clearly report targets still pending/unable to delete immediately.

### 10.1. Deletion Sequence Diagram

```mermaid
sequenceDiagram
    participant REQ as Deletion requester
    participant API as Deletion service
    participant LIN as Lineage registry
    participant ORCH as Deletion orchestrator
    participant DB as Primary database
    participant VDB as Vector store
    participant CACHE as Cache
    participant EVAL as Evaluation store
    participant AUD as Audit store
    REQ->>API: Submit authorized deletion request
    API->>LIN: Resolve related artifacts
    LIN-->>API: Source and descendant references
    API->>ORCH: Create deletion workflow
    ORCH->>DB: Block access / delete rows
    ORCH->>VDB: Delete chunks and vectors
    ORCH->>CACHE: Evict related keys
    ORCH->>EVAL: Delete linked cases/content
    ORCH->>AUD: Record per-target outcomes
    ORCH-->>API: Verification status
    API-->>REQ: Completion or pending status
```

The diagram shows a conceptual flow. In practice, there may also be object storage, search indexes, logs/traces, provider-side data, replicas, and backups. The deletion orchestrator needs durable queues/state to retry across failures or restarts.

### 10.2. Idempotency and Retries

Each deletion request should have an opaque request ID and target task IDs. Deleting the same target multiple times must be safe. If a vector store times out after deleting, retries must not recreate records. Each target tracks states such as `pending`, `succeeded`, `not-found`, `blocked-by-hold`, or `failed-retryable` per internal schema.

### 10.3. Tombstones Prevent Data from Returning

If a source document still sits in an ingestion bucket or event queue, reprocessing can recreate chunks after deletion. Tombstones or a deletion registry must be checked in the ingestion/replay path. Tombstones store only the minimum metadata needed to block recreation; never store deleted raw content.

## 11. Deleting RAG Derived Data

A single document can produce hundreds of chunks, embeddings, and index entries. Deletion must follow parent-child relationships.

### 11.1. Document-to-Chunk Mapping

Store queryable mappings:

```text
sourceRef -> ingestionRun -> chunkRefs -> embeddingRefs -> indexVersion
```

If documents are versioned, distinguish chunks per version. When a document is updated, prevent stale chunks from continuing to be retrieved if policy requires replacement.

### 11.2. Deleting Vector Records

Use metadata filters by verified source/document reference and tenant scope. Deletion syntax depends on the vector store. Never delete only the source row assuming the vector index updates automatically.

### 11.3. Deleting Caches and Derived Answers

Cache keys should allow locating entries related to a source/corpus version. If answer caches hold content generated from a deleted document, invalidate by dependency or expire per policy. Caches without lineage are hard to purge accurately.

### 11.4. Embeddings Are Not Harmless Data

Embeddings are generated from source content and can carry recoverable/inferable information in certain contexts. Do not keep embeddings by default after deleting the source document. Apply matching retention and access controls to vector records.

## 12. Deleting Evaluation Records and Derived Results

Evaluation datasets can replicate production content into raw captured requests/responses, redacted cases, gold answers, expected facts, evidence, judge prompts/responses/rationales, human annotations, score tables, regression reports, and exported files.

When deleting a case, define the policy for scores/aggregates. Anonymized aggregates that cannot be re-linked may be treated differently from raw cases; however, do not claim an aggregate is anonymous merely because case IDs were dropped. If a report still contains quotes, rare cohorts, or evidence links, it can still reveal source content.

### 12.1. Keep Lineage While Deleting Content

In some situations, you may retain deletion tombstones, dataset version metadata, policy versions, and audit evidence while deleting content. Tombstones should hold only minimal references and states needed to block re-ingestion and must have their own retention.

### 12.2. Recompute or Invalidate Scores?

If a source/case is deleted, evaluate whether scores depend directly on that content. You can mark reports/versions incomplete, drop the case from new dataset versions, or recompute aggregates per policy. Never silently keep old scores as if the dataset were still complete.

## 13. Logs, Traces, Metrics, and Backups

Not every storage system supports immediate or per-record deletion.

### 13.1. Logs and Traces

Backends may apply retention by index/tenant/time partition rather than deleting individual spans. For specific deletion requests, check the vendor's delete API, reindexing, blocklist/tombstone, compaction, and backup behavior. If immediate deletion is impossible, block access and record `pending` status per policy; never claim physical deletion occurred.

### 13.2. Metrics

Metric aggregates may not hold raw events yet still carry tenant labels, exemplars, or subject-linked dimensions. Determine whether series, exemplars, or labels must be deleted or whether aggregation/anonymization suffices. Avoid keeping metric labels containing personal identifiers.

### 13.3. Backups and Replicas

Backups typically have separate lifecycles. Individual immutable snapshots may not be editable; in that case, record `deletion pending` during the backup retention window, restrict restore access, and run deletion replay after restore. Backup policies must specify duration, access permissions, encryption, and restore handling.

### 13.4. Restores Must Not Resurrect Deleted Data

After restoring a snapshot, run deletion registry/tombstone replay before reopening traffic. Skipping this step can reintroduce previously deleted production data into databases, vector stores, or evaluation stores.

### 13.5. Immutable/WORM Storage

Audits or backups may use immutable retention. Before writing a data type to WORM storage, verify whether it can contain PII/content and aligns with deletion obligations. Never write raw prompts or full requests to immutable audits just to aid investigations.

## 14. Legal Holds and Deletion Exceptions

Legal holds or preservation holds may require retaining certain data within a specific scope and timeframe. This is a legal/governance process decision and should never be triggered automatically by system errors.

A proper workflow verifies hold requests from an authorized source; scopes strictly to subject, dataset, date range, and artifact types; marks targets `blocked-by-hold` and blocks deletion within approved scope; continues deleting non-held data if policy allows; records owner, reason, start date, review date, and release conditions; and returns targets to the deletion queue when the hold lifts if the deletion request remains valid.

Never use a legal hold as an excuse to retain unrelated data. Access during a hold still requires least privilege, auditing, and export restrictions.

## 15. Data Sent to Model Providers and Third Parties

When Spring AI sends prompts or document context to a model provider, data may be processed/retained under the provider's contract and settings. Deleting a local copy does not automatically delete copies received by the provider.

Before sending content, use only providers/endpoints approved for that data class; check actual contract/configuration terms for retention, abuse monitoring, training use, and deletion; minimize or redact data before sending when appropriate; use permitted request/reference IDs for investigation; maintain a procedure to issue deletion requests to providers if terms and APIs support it; and record provider/data-processing versions or policy references in lineage.

Do not assume all providers share identical retention or deletion capabilities. Check the documentation and contract of your active provider.

## 16. Lineage and Retention Metadata Schema Example

```sql
CREATE TABLE data_artifact (
    artifact_ref       VARCHAR(120) PRIMARY KEY,
    artifact_type      VARCHAR(50) NOT NULL,
    tenant_ref         VARCHAR(120),
    parent_ref         VARCHAR(120),
    source_version     VARCHAR(100),
    transform_name     VARCHAR(100),
    transform_version  VARCHAR(100),
    purpose            VARCHAR(100) NOT NULL,
    classification     VARCHAR(40) NOT NULL,
    retention_policy   VARCHAR(100) NOT NULL,
    created_at         TIMESTAMP NOT NULL,
    expires_at         TIMESTAMP,
    deletion_state     VARCHAR(40) NOT NULL
);

CREATE INDEX idx_artifact_parent
    ON data_artifact (parent_ref);

CREATE INDEX idx_artifact_expiry
    ON data_artifact (expires_at, deletion_state);
```

This is an illustrative schema; real lineage relationships are often many-to-many, so a dedicated edge table (`parent reference`, `child reference`, `relationship`) may be needed. Do not put raw user IDs or document content in the registry. Enforce tenant-aware authorization, retention on the registry itself, and controls on who can query the graph.

### 16.1. Lineage Edge Table

```sql
CREATE TABLE artifact_lineage_edge (
    parent_ref       VARCHAR(120) NOT NULL,
    child_ref        VARCHAR(120) NOT NULL,
    relationship     VARCHAR(60) NOT NULL,
    created_at       TIMESTAMP NOT NULL,
    PRIMARY KEY (parent_ref, child_ref, relationship)
);
```

Example relationships include `CHUNKED_FROM`, `EMBEDDED_FROM`, `RETRIEVED_FOR`, `EVALUATED_AS`, or `INCLUDED_IN_REPORT`. Standardize relationship names so impact analysis does not depend on arbitrary strings.

## 17. Java Example: Retention Policy and Expiry

The classes below are illustrative internal abstractions, not standard Spring AI APIs:

```java
import java.time.Instant;
import java.time.temporal.ChronoUnit;

public record RetentionRule(
    String policyVersion,
    long retentionDays
) {
    public Instant expiresAt(Instant createdAt) {
        return createdAt.plus(retentionDays, ChronoUnit.DAYS);
    }
}

public record ArtifactLifecycle(
    String artifactRef,
    String artifactType,
    String purpose,
    String policyVersion,
    Instant createdAt,
    Instant expiresAt
) {}
```

In real implementations, rules must be resolved from a policy registry by artifact type, purpose, tenant/classification, and effective date. Do not let callers pass `retentionDays` to extend storage duration. Account for timezones/clock skew and distinguish expiration timestamps from actual deletion completion timestamps.

## 18. Java Example: Stateful Deletion Orchestration

Pseudocode example:

```java
public DeletionResult deleteArtifact(String artifactRef) {
    DeletionRequest request = deletionRepository
        .createOrGetIdempotentRequest(artifactRef);

    DeletionScope scope = lineageService.resolveDescendants(artifactRef);
    holdPolicy.requireNotBlocked(scope);

    deletionRepository.markPending(request.id(), scope.targets());
    accessControl.blockArtifact(scope);

    for (DeletionTarget target : scope.targets()) {
        try {
            deletionAdapters.forType(target.type())
                .delete(target.reference());
            deletionRepository.markSucceeded(request.id(), target.id());
        } catch (RetryableDeletionException ex) {
            deletionRepository.markRetryableFailure(
                request.id(), target.id(), ex.category()
            );
        }
    }

    return deletionRepository.summarize(request.id());
}
```

This is pseudocode, not a complete implementation. Production should process each target via durable queues/outboxes rather than running a long synchronous loop inside an HTTP request. Error categories must be standardized codes, not exception messages containing data. Add retry policies, dead-letter handling, per-target verification, legal holds, ingestion race handling, and auditing.

### 18.1. Race Between Ingestion and Deletion

An in-flight ingestion job can create chunks after the deletion service has enumerated descendants. Use tombstone/version checks during ingestion commits to reject creating artifacts for a deleted source. A deletion workflow closes only after every producer capable of recreating data knows about the tombstone or has stopped.

## 19. Metadata Example for Spring AI Observation

Telemetry can record version references needed for investigation without storing content:

```java
Observation.createNotStarted("app.ai.rag.retrieve", observationRegistry)
    .lowCardinalityKeyValue("app.operation", "rag.retrieve")
    .lowCardinalityKeyValue("app.pipeline.version", "rag-v3")
    .lowCardinalityKeyValue("app.prompt.version", "support-v4")
    .lowCardinalityKeyValue("app.corpus.version", "policy-v5")
    .lowCardinalityKeyValue("app.evaluator.version", "groundedness-v3")
    .observe(() -> retrievalService.retrieve(question));
```

Example using illustrative custom attributes. Use only low-cardinality values from a finite set; arbitrary per-request versions can spawn excessive time series. Do not add raw prompts, document IDs, user IDs, or content hashes as metric labels. If detailed lineage is needed, write metadata to an artifact registry/evaluation store with separate permissions and retention. Check Spring AI and Micrometer conventions/versions before standardizing keys.

## 20. Tracing Score Provenance and Reproducing Evaluations

A score is only useful when the exact conditions that produced it are known.

### 20.1. Components to Pin/Version

- Dataset version and case reference.
- Source document/corpus version.
- Chunker/embedding/retriever configuration.
- Prompt template version and system instruction reference.
- Model provider/model version and generation settings.
- Tool schema/implementation version.
- Evaluator/judge model version.
- Rubric/criterion version.
- Sampling strategy, inclusion probability, and capture policy version.
- Code release/build reference.

### 20.2. Distinguish Reproducibility from Retention

Reproducing an evaluation may require keeping approved datasets and artifacts long enough. However, that does not mean retaining every production conversation indefinitely. Use curated synthetic/approved datasets, versioned prompt/model metadata, and redacted cases to sustain regression coverage; raw source content keeps its own retention.

### 20.3. Providers/Models Can Change Under the Same Name

A model alias may point to a new revision or a provider may alter serving behavior. If the provider supplies immutable model revisions/request metadata, store that reference per policy. Otherwise, record the model alias and execution time clearly; do not claim exact reproducibility when the provider does not guarantee immutable revisions.

## 21. Testing Retention, Deletion, and Lineage

Tests must confirm data is no longer accessible, copies are handled, and lineage remains sufficient to explain state.

| Test | Scenario | Expected outcome |
|---|---|---|
| **LIFE01 — Expiry** | Artifact passes `expires-at`. | Enters deletion workflow per policy. |
| **LIFE02 — Logical block** | Deletion begins. | Queries/APIs stop returning content. |
| **LIFE03 — Source descendants** | Delete source document with chunks/embeddings. | All known descendants are processed. |
| **LIFE04 — Vector deletion** | Source document deleted. | Vector records/chunks are no longer retrievable. |
| **LIFE05 — Cache invalidation** | Answer cache depends on deleted document. | Cache entry evicted or expired per policy. |
| **LIFE06 — Evaluation copies** | Case/report contains source content. | Content copies and references handled per policy. |
| **LIFE07 — Tombstone replay** | Ingestion replays after deletion. | Deleted artifact is not recreated. |
| **LIFE08 — Retry idempotency** | Deletion task runs again. | No errors or data recreation; consistent state. |
| **LIFE09 — Partial failure** | One storage target times out. | Request stays pending/retryable, not reported complete. |
| **LIFE10 — Legal hold** | Target is under a valid hold. | Target blocked with reason; non-held data still processed. |
| **LIFE11 — Backup restore** | Restore snapshot containing deleted record. | Tombstone replay runs before opening traffic. |
| **LIFE12 — Provider copy** | Content sent to model provider. | Provider handling status recorded; do not assume local delete removes remote copy. |
| **LIFE13 — Lineage completeness** | Create document → chunk → index → case → score. | Every mandatory edge/version recorded and queryable. |
| **LIFE14 — Score provenance** | Compare two evaluation runs. | Dataset, prompt, model, rubric, and pipeline versions identifiable. |
| **LIFE15 — Access control** | User without permission queries lineage/content. | Backend denies access and audits. |
| **LIFE16 — Retention policy change** | New policy version takes effect. | Artifacts evaluated under accurate rule/effective date. |

### 21.1. Synthetic Lineage Markers

Use fake identifiers:

```text
SOURCE_DOC_MARKER_A71
CHUNK_MARKER_B82
EVAL_CASE_MARKER_C93
REPORT_MARKER_D04
```

Create a test pipeline from ingestion to evaluation/report. Delete the source document and query each store, index, cache, dataset, and report. Verify markers are no longer accessible per policy and tombstones block ingestion replay.

### 21.2. Testing Lineage via Graph Traversal

Build a multi-branch fixture: one document produces multiple chunks; a chunk is used across multiple evaluation cases; a case appears in multiple reports. When deleting the source, tests must find all descendants without mistakenly deleting independent artifacts. Check for cycles or dangling references if allowed by the registry.

### 21.3. Testing Deletion Reports

A deletion report should state request reference, scope, target count, success/pending/held/failed counts, timestamps, policy version, and verification method. Never include deleted content or PII in the report.

## 22. Practical Exercise

A Spring AI application ingests policy documents from object storage, splits them into chunks, generates embeddings, and stores them in a vector store. A subset of chunks is used in an evaluation dataset; evaluation scores are aggregated into weekly reports. Logs/traces are retained for 14 days, evaluation cases for 90 days, and object storage has versioning enabled. A customer requests deletion of a source document.

### Questions

1. List all copies and derived data that must be located.
2. Why is deleting only the original object insufficient?
3. Design lineage edges from document to report.
4. How should vector records, caches, and evaluation cases be handled?
5. If the report contains only aggregate scores, what must be evaluated before keeping it?
6. How can backups/versioned objects be handled?
7. What problem do tombstones help prevent?
8. If an evaluation run is actively using the document when deletion starts, how should the race be handled?
9. Which metadata can be retained for auditing without keeping raw content?
10. Propose six deletion/lineage regression tests.

### Suggested Answers

**1.** Object versions/replicas, parsed text, chunks, embeddings, vector index entries, retrieval caches, evaluation case inputs/evidence, judge artifacts, reports, exports, and backup snapshots.

**2.** Copies are created across multiple stores and can still be retrieved after the source is deleted. Cross-system cascading does not happen automatically unless designed.

**3.** Source document → ingestion run → chunk → embedding → index entry → retrieval reference → evaluation case → score → report.

**4.** Delete/disable descendants following lineage; evict caches; delete or rebuild evaluation cases/evidence; mark runs/reports incomplete or recompute per policy.

**5.** Check whether scores can be re-linked to a case/tenant, whether cohorts are small/rare, whether the report holds quotes/evidence, and whether purpose/retention allow retaining aggregates.

**6.** Expire object versions/snapshots as supported; if immutable backups cannot be modified yet, block restore exposure and replay tombstones after restore; record `pending` status until the backup window expires.

**7.** Prevent queue replays or in-flight ingestion jobs from recreating chunks/index entries after deletion completes.

**8.** Mark source pending/deleting, block new runs from using the source, cancel or cleanly finish active runs, check commit boundaries, and delete generated outputs per policy.

**9.** Opaque artifact references, deletion request ID, policy version, target type, status, timestamps, actor reference, and verification result; do not retain linkable content/hashes unless needed.

**10.** Source descendants, vector deletion, cache invalidation, tombstone replay, partial failure retries, and lineage graph completeness. Backup restore and evaluation report tests can also be added.

## 23. Key Takeaways

Retention, deletion, and lineage must cover the entire Spring AI data lifecycle: conversations, prompts, RAG sources/chunks/embeddings, model/tool outputs, telemetry, evaluation cases, reports, exports, and backups. Retention schedules need clear purposes, owners, triggers, and actions; TTL does not replace deletion workflows. Lineage connects sources/versions with transformations and descendants to support impact analysis, reproducibility, and deletion propagation. Deletion requires authorizing, resolving lineage, tombstoning, blocking access, propagating, retrying, and verifying each target; backup restores must replay tombstones before opening traffic. Keep necessary provenance metadata while avoiding keeping raw content indefinitely. That way, the team can explain which dataset, prompt, model, and rubric produced a score, while executing deletion requests with verifiable evidence rather than deleting just one visible record.

### References

- [OpenTelemetry — Semantic Conventions](https://opentelemetry.io/docs/specs/semconv/): standardizing metadata and telemetry attributes.
- [OpenTelemetry — Handling Sensitive Data](https://opentelemetry.io/docs/security/handling-sensitive-data/): protecting sensitive data in logs/traces/metrics.
- [OpenTelemetry Collector — Configuration](https://opentelemetry.io/docs/collector/configuration/): configuring pipelines, processors, and exporters.
- [Spring AI — Observability](https://docs.spring.io/spring-ai/reference/observability/index.html): observing Spring AI components by version.
- [Spring AI — Vector Databases](https://docs.spring.io/spring-ai/reference/api/vectordbs.html): vector store abstractions and search operations.
- [NIST — Privacy Framework](https://www.nist.gov/privacy-framework): privacy risk governance and data lifecycle.
- [NIST — SP 800-88 Rev. 2, Guidelines for Media Sanitization](https://csrc.nist.gov/pubs/sp/800/88/r2/final): concepts and procedures for storage media sanitization.
- [W3C — PROV Overview](https://www.w3.org/TR/prov-overview/): provenance model and origin relationships.
- [OWASP — Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): log management and data not to record.
- [OWASP — Data Protection Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/): application data protection guidelines; select the cheat sheet matching your system.
