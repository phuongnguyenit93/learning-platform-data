# Rebuilding All Embeddings When Changing Models or Dimensions

An embedding vector is produced by a specific model with a defined version, preprocessing method, and dimension count. When you change the model or embedding dimensions, old and new vectors can belong to different representation spaces. Even if two vectors have the same number of dimensions, that does not mean they can be compared directly. If you keep using new query embeddings to search a store holding old document embeddings, similarity rankings can be wrong without raising any obvious technical error.

Therefore, changing an embedding model or dimension count must be treated as an embedding generation migration. The system must regenerate embeddings for the entire set of active documents/chunks, verify completeness and quality, switch queries to the new generation, and preserve the ability to roll back to the old generation during an observation period.

This article covers managing embedding versions, schema design, checkpointed backfills, synchronizing changes occurring during migration, verifying results, and safely cutting over with Spring AI and PGvector.

## 1. Why Must Embeddings Be Regenerated?

An embedding model turns text into a numerical vector. The vector is the output of a representation function depending on the model and configuration:

\[
v = E_{m,r,p}(x)
\]

Where:

- \(x\) is the input text.
- \(m\) is the model or model family.
- \(r\) is the model revision/version.
- \(p\) is the preprocessing, normalization, and embedding options configuration.
- \(v\) is the output vector.

If changing the model, revision, or configuration alters the representation function, new vectors may no longer be compatible with old vectors. Keeping the same dimension count does not guarantee the two spaces share the same axes, distributions, or geometric meaning.

### 1.1. Changing Model While Keeping Dimensions

Suppose model A and model B both return 1,536-dimensional vectors. A document embedded with A produces vector \(v_A\); a query embedded with B produces vector \(q_B\). The cosine calculation between \(q_B\) and \(v_A\) still runs arithmetically, but the distance no longer carries the same meaning as when both vectors were generated in the same representation space.

This is a dangerous failure mode because the system still returns results—just with poor or hard-to-explain rankings. Never treat matching dimensions as proof of compatibility.

### 1.2. Changing Dimensions

If the old model produces 1,536-dimensional vectors and the new model produces 768-dimensional vectors, the two vectors cannot be inserted into the same column declared as vector(1536) or compared directly. The schema, index, and PgVectorStore configuration must match the new dimensions.

### 1.3. Other Changes That May Also Require Regeneration

Beyond model and dimensions, evaluate embedding regeneration when changing:

- Model or provider versions that alter weights/vector space.
- Text preprocessing, Unicode normalization, or boilerplate stripping rules.
- Chunking, overlap, heading structure, or how content is concatenated.
- Model dimensions options when truncated output vectors are supported.
- Normalization rules if vectors are stored after transformation.

If only metadata such as classification or owner changes while embedded content stays unchanged, you can usually update metadata without calling the model again. If only the distance metric changes while vectors remain compatible, you may only need to rebuild the index and benchmark; do not automatically assume re-embedding is required. Distinguish changing vector data from changing how vectors are queried.

## 2. Managing Embedding Generations as Data Versions

Each embedding generation needs a manifest recording all information required to produce and query compatible vectors.

Example manifest:

| Field | Example | Purpose |
|---|---|---|
| generation_id | embed-v2-2026-11 | Identifies an embedding generation |
| provider | provider-a | Model provider or runtime |
| model_id | embedding-model-b | Specific model |
| model_revision | revision-2026-10 | Pinned model version |
| dimensions | 768 | Vector dimensions |
| distance_metric | cosine | Metric used at query time |
| normalization | provider-default | Vector normalization rules |
| preprocessing_version | text-clean-v3 | Preprocessing version |
| chunking_version | chunk-v5 | Chunking version |
| created_at | 2026-11-29T10:00:00Z | Generation creation timestamp |
| status | BUILDING | Migration status |

Do not just store a model name in application.yml and assume that name always points to the same weights. If the provider allows model aliases to update automatically, record the revision or deployment identifier exposed by the provider. If no immutable revision exists, record the timestamp, endpoint/deployment, and sufficient operational info to reproduce or explain differences.

### 2.1. States of a Generation

A simple lifecycle:

| Status | Meaning |
|---|---|
| PLANNED | Generation and migration scope declared |
| BUILDING | Creating schema/index and backfilling |
| VALIDATING | Backfill complete, verifying coverage and quality |
| READY | Criteria met, ready to receive traffic |
| ACTIVE | Serving production queries |
| RETIRED | Receiving no new queries, retained during rollback window |
| DELETING | Deleting old data and indexes |
| DELETED | Deletion completed per retention policy |
| FAILED | Migration stopped due to an error needing attention |

Only one generation should be selected as active for a corpus/tenant group at a time, unless the architecture intentionally runs multiple generations in parallel.

### 2.2. Never Mix Vectors Across Generations

Every document embedding must be tagged with the generation that created it. A query must be embedded with the model matching the generation being queried.

Rules:

- Document vectors in generation A may only be searched with query vectors compatible with A.
- Document vectors in generation B may only be searched with query vectors compatible with B.
- Never mix results from A and B by comparing raw distances directly without a separately evaluated calibration/reranking strategy.
- When running shadow evaluation, generate two separate query embeddings and query each generation independently.

## 3. Data Architecture for Migration

Separate stable document/chunk identifiers from generation-specific embedding artifacts.

~~~mermaid
flowchart TD
    A[Document source] --> B[Stable document ID]
    B --> C[Chunking version]
    C --> D[Stable chunk ID / content hash]
    D --> E1[Embedding generation v1]
    D --> E2[Embedding generation v2]
    E1 --> F1[VectorStore v1]
    E2 --> F2[VectorStore v2]
    G[Active generation pointer] --> H[Query router]
    H --> I1[Query model v1]
    H --> I2[Query model v2]
    I1 --> F1
    I2 --> F2
~~~

Stable document IDs and chunk IDs enable reconciling old and new data, idempotent retries, and deleting exact records. The embedding generation determines the model and schema receiving vectors.

### 3.1. Generation Manifest Table

Example generation management table:

~~~sql
CREATE TABLE embedding_generation (
    generation_id text PRIMARY KEY,
    provider text NOT NULL,
    model_id text NOT NULL,
    model_revision text,
    dimensions integer NOT NULL CHECK (dimensions > 0),
    distance_metric text NOT NULL,
    preprocessing_version text NOT NULL,
    chunking_version text NOT NULL,
    status text NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now()
);
~~~

This table holds operational migration metadata. Never store API keys or provider secrets in the manifest.

### 3.2. Separate Vector Tables Per Dimension/Generation

With PGvector, a controllable design is creating a new table for the new generation, especially when dimensions change:

~~~sql
CREATE TABLE vector_store_v1 (
    id uuid PRIMARY KEY,
    document_id uuid NOT NULL,
    chunk_id text NOT NULL,
    content text NOT NULL,
    metadata jsonb NOT NULL DEFAULT '{}'::jsonb,
    embedding vector(1536) NOT NULL,
    content_hash text NOT NULL,
    generation_id text NOT NULL
);

CREATE TABLE vector_store_v2 (
    id uuid PRIMARY KEY,
    document_id uuid NOT NULL,
    chunk_id text NOT NULL,
    content text NOT NULL,
    metadata jsonb NOT NULL DEFAULT '{}'::jsonb,
    embedding vector(768) NOT NULL,
    content_hash text NOT NULL,
    generation_id text NOT NULL
);
~~~

Dimensions in these examples are illustrative only. Replace them with the actual dimensions returned by your model and verify data type/index limits of your deployed pgvector version.

Create appropriate indexes for each table:

~~~sql
CREATE INDEX vector_store_v1_hnsw
ON vector_store_v1
USING hnsw (embedding vector_cosine_ops);

CREATE INDEX vector_store_v2_hnsw
ON vector_store_v2
USING hnsw (embedding vector_cosine_ops);
~~~

Build the ANN index only after loading sufficient data or according to a benchmarked migration strategy. Creating the index upfront can increase write cost during backfill; creating it afterward can require build time and temporary storage. Choose based on corpus size and deployment windows.

### 3.3. Why Separate Tables Are Usually Safer

- Dimensions are enforced at the schema level and easy to verify.
- Indexes contain vectors from only one generation.
- The query router selects the matching table and model.
- You can backfill, validate, and roll back independently.
- You can keep v1 serving production while building v2.
- There is no need to alter an embedding column currently serving live traffic.

If two generations share the same dimensions, you can share one table with generation_id and separate partial indexes. However, ensure every query always filters on the exact generation and the planner chooses the right index. If dimensions differ, one fixed vector(n) column cannot serve both generations; split columns/tables or use another verified storage design.

## 4. Choosing a Migration Strategy

### 4.1. Blue-Green: Build a New Store Then Shift Traffic

This is typically the most controllable strategy:

1. Keep vector store v1 serving production.
2. Create generation manifest v2 and the new table/index.
3. Backfill all valid documents/chunks into v2.
4. Synchronize changes occurring during the backfill.
5. Verify coverage, dimensions, retrieval quality, and latency.
6. Run shadow queries or canary traffic on v2.
7. Switch the active generation pointer to v2.
8. Retain v1 during the rollback window.
9. Once the rollback window expires, retire and delete v1 per retention policy.

The advantage is zero disruption to the current query path and fast rollback. The disadvantage is needing storage for two vector/index sets, higher embedding costs during dual-write, and managing data synchronization.

### 4.2. In-Place Rebuild

An in-place rebuild deletes or replaces old vectors in the same storage area. This can save storage, but carries high risk:

- No old copy for fast rollback.
- Queries may hit gaps while data is being deleted and recreated.
- Changing dimensions may require altering the schema and index.
- A mid-run failure can leave the corpus in a half-old, half-new state.

Consider this only when the corpus is small, there is a maintenance window, tested backup/restore is available, and queries can be paused or routed to a safe fallback. Do not use in-place rebuild as the default for systems serving production traffic.

### 4.3. Per-Tenant or Partition Migration

For large corpora, you can migrate one tenant or partition at a time:

- Each group has its own active generation during migration.
- Backfill and validation are executed per group.
- The query router reads the generation from tenant context.
- Only groups passing criteria are switched over.

This strategy reduces peak resource usage but increases complexity because the system may serve multiple generations simultaneously. Ensure the query model, vector store, and metadata filters select the exact same generation for every request.

## 5. Planning Before Backfilling

Before calling the embedding model for millions of chunks, determine exact scope and cost.

### 5.1. Corpus Inventory

Collect metrics:

- Number of active documents.
- Number of chunks after applying the target chunking version.
- Total tokens or characters to embed.
- Estimated size of new vectors and indexes.
- Rate of corrupted or unparseable documents.
- Number of documents deleted/revoked during migration.
- Frequency of content updates.

Distinguish document count from chunk count. Embeddings are typically generated per chunk, so request volume and cost scale with chunk count rather than source file count.

### 5.2. Cost Estimation

If there are \(N\) chunks and the average cost per chunk is \(c\), baseline embedding cost is:

\[
C_{embedding} \approx N \times c
\]

If the provider bills per token, use total input tokens and the model's pricing table. Also add:

- Cost of storing new vectors and metadata.
- Storage for HNSW/IVFFlat indexes.
- Network egress and processing duration.
- Retries, failed chunks, and reprocessing.
- CPU/RAM/IO resources for writing data and building indexes.
- Dual-write cost during transition.

Do not use document count as a proxy for token cost if document lengths vary widely.

### 5.3. Time Estimation

If the pipeline processes an average of \(r\) chunks per second:

\[
T_{backfill} \approx \frac{N}{r}
\]

This is an initial estimate. Actual throughput is constrained by provider rate limits, batch size, concurrency, embedding latency, database write speed, and retries.

Run a representative sample first to measure throughput, token usage, latency, and error rates before setting completion deadlines.

## 6. Checkpointed Backfill Workflow

A backfill must be resumable after process restarts without creating duplicate data or skipping records.

### 6.1. Snapshot and Scope of Work

Pick a point in time or a data snapshot as the baseline. Every chunk needs:

- A stable document_id.
- A chunk_id stable within the same chunking version.
- content_hash of the embedded content.
- source_updated_at or source version.
- Target generation_id.
- Processing status.

If changing the chunking version, chunk_id may change. In that case map the source document/version to the new chunk set instead of assuming old and new chunks share the same IDs.

### 6.2. Idempotency Key

A key can be constructed from:

\[
K_{job}=hash(documentId, chunkId, contentHash, generationId)
\]

If the same chunk in the same generation is processed again, the pipeline sees the artifact already exists and skips creating a new record. If content_hash changes, the old artifact is marked stale or replaced per policy.

### 6.3. Checkpoint Table

Example job tracking table:

~~~sql
CREATE TABLE embedding_backfill_job (
    job_id uuid PRIMARY KEY,
    generation_id text NOT NULL,
    document_id uuid NOT NULL,
    chunk_id text NOT NULL,
    content_hash text NOT NULL,
    status text NOT NULL,
    attempt_count integer NOT NULL DEFAULT 0,
    last_error_code text,
    updated_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (generation_id, document_id, chunk_id, content_hash)
);
~~~

Never store raw text or secrets in last_error_code. You can store error codes, sanitized provider request IDs, and retry metadata.

### 6.4. Batch Processing

Backfill flow:

1. Read a batch of documents/chunks using a stable cursor.
2. Verify the document is still valid and authorized for processing.
3. Compute content_hash and check whether the artifact already exists.
4. Call EmbeddingModel for the target generation.
5. Verify the vector is non-empty, has the right dimension count, and contains finite values.
6. Upsert the vector with metadata into the target vector store.
7. Mark the job successful and persist the checkpoint.
8. Continue to the next batch.

Do not use offset pagination over a mutating corpus because inserts/deletes shift positions and cause skipped items. Prefer keyset pagination by stable ID, a snapshot, or a materialized work-item list.

### 6.5. Retries and Dead-Letter Handling

Transient errors:

- HTTP 429/rate limits.
- Timeouts.
- Provider 5xx errors.
- Database connection resets.

Retry these with exponential backoff, jitter, and a max attempt cap. Data errors:

- Corrupted files.
- Empty text after preprocessing.
- Incorrect vector dimensions.
- Document access revoked or deleted.

Classify these for controlled skipping, quarantine, or manual remediation. Never retry infinitely, and never let a single bad document block the entire backfill.

## 7. Example Idempotent Upsert into PGvector

Suppose the target table uses chunk_id as a stable identifier within the generation:

~~~sql
CREATE UNIQUE INDEX vector_store_v2_chunk_uq
ON vector_store_v2 (document_id, chunk_id);
~~~

When re-writing an existing chunk, upsert replaces the vector and content based on content hash:

~~~sql
INSERT INTO vector_store_v2 (
    id,
    document_id,
    chunk_id,
    content,
    metadata,
    embedding,
    content_hash,
    generation_id
)
VALUES (
    :id,
    :document_id,
    :chunk_id,
    :content,
    CAST(:metadata AS jsonb),
    CAST(:embedding AS vector),
    :content_hash,
    :generation_id
)
ON CONFLICT (document_id, chunk_id)
DO UPDATE SET
    content = EXCLUDED.content,
    metadata = EXCLUDED.metadata,
    embedding = EXCLUDED.embedding,
    content_hash = EXCLUDED.content_hash,
    generation_id = EXCLUDED.generation_id
WHERE vector_store_v2.content_hash
      IS DISTINCT FROM EXCLUDED.content_hash
   OR vector_store_v2.content
      IS DISTINCT FROM EXCLUDED.content
   OR vector_store_v2.metadata
      IS DISTINCT FROM EXCLUDED.metadata;
~~~

This SQL is a template for a custom table; adjust ID types, column names, and vector binding to match your JDBC driver/pgvector adapter. When each generation has its own table, generation_id remains useful for auditing though not strictly required on every row.

Do not use document_id alone as the key if a document has multiple chunks. If chunk_id is unstable across chunking runs, store chunking_version or an explicit mapping.

## 8. Synchronizing Changes During Backfill

While backfill runs, users may still create, edit, or delete documents. Scanning a snapshot once can leave vector store v2 missing new changes or retaining deleted content.

There are three common strategies:

### 8.1. Write Freeze

Pause ingestion during a maintenance window, complete the backfill, verify, and switch generations. This is simple, though unsuitable for systems requiring continuous updates.

### 8.2. Dual-Write

During migration, every new change is written to both the old and new generations:

~~~mermaid
flowchart TD
    A[Document create/update] --> B[Preprocess and chunk]
    B --> C1[Embedding model v1]
    B --> C2[Embedding model v2]
    C1 --> D1[VectorStore v1]
    C2 --> D2[VectorStore v2]
~~~

Dual-write keeps both generations current with new data. However, model calls and the two writes are not inside a single distributed transaction. v1 can succeed while v2 fails. You need outbox/retry or sync state tracking to repair drift.

### 8.3. Outbox or CDC

A durable option is writing document change events to an outbox within the same transaction as the source data. Workers read events and update each generation:

- Document created/updated: create or update chunks and embeddings.
- Document deleted: delete artifacts across all existing generations.
- Permission changed: update metadata/filters or remove records per policy.

CDC can capture changes from the source database, but requires handling event ordering, duplicates, replays, and tombstones. Never assume events arrive once or always in order.

### 8.4. Catching Up the Delta

After the snapshot backfill completes:

1. Read events/outbox starting from the watermark recorded at backfill start.
2. Apply changes sequentially to v2.
3. Run an additional reconciliation pass to catch missing or stale documents.
4. Confirm backlog has drained to 0 or within an acceptable threshold.
5. Fix a cutover watermark and verify no prior changes were missed.

## 9. Validating Vector Dimensions and Integrity

Do not rely solely on configuration. Validate the actual vectors returned by the model.

Basic checks:

- Vector is non-null and non-empty.
- Element count equals dimensions in the manifest and schema.
- Every element is a finite number, not NaN or Infinity.
- Vector was not truncated or padded by serialization bugs.
- Normalization matches the model and metric contract.

Example dimension check in Java:

~~~java
public void validateEmbedding(float[] vector, int expectedDimensions) {
    if (vector == null || vector.length != expectedDimensions) {
        throw new IllegalArgumentException("Unexpected embedding dimensions");
    }

    for (float value : vector) {
        if (!Float.isFinite(value)) {
            throw new IllegalArgumentException("Embedding contains non-finite value");
        }
    }
}
~~~

If the model supports configurable output dimensions, configure it identically for ingestion and queries. Do not merely declare vector(768) in the database while forgetting to configure the model to return 768 dimensions.

## 10. Integrating with Spring AI

Spring AI separates the embedding model from VectorStore. When switching generations, select both components in sync:

- The EmbeddingModel matching the generation.
- The VectorStore/table matching the generation.

### 10.1. Declaring Two Generations During Migration

Conceptual configuration example:

~~~yaml
app:
  embeddings:
    generations:
      v1:
        model: embedding-model-a
        dimensions: 1536
        vector-table: vector_store_v1
      v2:
        model: embedding-model-b
        dimensions: 768
        vector-table: vector_store_v2
    active-generation: v1
~~~

This is application-managed configuration illustrating generation mapping. Specific property names for EmbeddingModel providers and PgVectorStore depend on the Spring AI starter/version in use. Do not treat the app.embeddings keys above as built-in Spring AI properties.

### 10.2. Configuring PgVectorStore for the Target Table

When initializing PgVectorStore v2, configure:

- JDBC datasource pointing to the right database.
- New schema and vector table names.
- Dimensions matching model v2.
- Distance type matching the metric.
- Index type per benchmarked design.
- Schema initialization intentionally enabled or managed via migrations.

In production, create extensions, tables, constraints, and indexes via migrations/DBA roles; the runtime application should only hold required DML privileges. When using Spring Boot properties or the builder API, check documentation for your pinned release because option names can change across versions.

### 10.3. Query Router Selecting Model and Store of the Same Generation

Java example illustrating generation selection:

~~~java
public record EmbeddingGeneration(
        String id,
        VectorStore vectorStore,
        int dimensions
) {}

public class GenerationAwareSearchService {

    private final GenerationRegistry registry;

    public GenerationAwareSearchService(GenerationRegistry registry) {
        this.registry = registry;
    }

    public List<Document> search(String query) {
        EmbeddingGeneration generation = registry.activeGeneration();

        // This VectorStore bean was created with the EmbeddingModel of the same generation.
        return generation.vectorStore().similaritySearch(
                SearchRequest.builder()
                        .query(query)
                        .topK(10)
                        .build()
        );
    }
}
~~~

This example uses the VectorStore abstraction to illustrate store selection. In practice, VectorStore calls its injected EmbeddingModel when processing queries. Therefore, the registry must construct PgVectorStore with the matching EmbeddingModel of that generation—do not swap only the table while overlooking the model.

Read active-generation once per request to avoid selecting the query model from v1 while the store switches to v2 mid-request.

## 11. Verifying Coverage After Backfill

Do not cut over simply because the job reported completion. Verify completeness and consistency.

### 11.1. Coverage

Reconcile:

- Total valid chunks in the snapshot.
- Chunks with v2 embeddings.
- Chunks quarantined or failed with documented reasons.
- Chunks deleted/revoked during migration.
- New chunks created after the snapshot that were caught up.

A coverage ratio:

\[
Coverage = \frac{\text{Valid chunks with v2 embedding}}{\text{Total valid chunks to embed}}
\]

Coverage must meet predefined thresholds. For mandatory documents, do not mask gaps by reporting only an overall percentage; list missing documents safely by status.

### 11.2. Checking for Stale Data

Compare source/chunk content_hash against the embedded content_hash. If they differ, the v2 artifact may already be stale because the document was edited during backfill.

Verify:

- No deleted chunks exist in v2.
- No new chunks are missing from v2.
- No two active artifacts exist for the same chunk/generation when uniqueness is required.
- Tenant, classification, and ACL metadata are synchronized.
- Every artifact is tagged with the right generation.

### 11.3. Checking Dimensions in the Database

For a vector(768) table, check vector counts and declared dimensions via schema/catalog queries compatible with your PostgreSQL/pgvector version. Beyond catalog checks, run runtime checks on sampled vectors read back and verify inserts do not fail on dimensions.

Do not turn all insert failures into infinite retries. A dimension mismatch is a configuration or data error that must halt the batch and alert.

## 12. Evaluating Retrieval Quality of the New Generation

Full coverage does not guarantee good search quality. A new model can change ranking behavior, vector distributions, and effectiveness across query types.

### 12.1. Using a Fixed Evaluation Query Set

Build a representative query set with labeled relevant documents:

- Common queries and long queries.
- Vietnamese queries with/without diacritics, synonyms, and different phrasings.
- Queries containing technical terms, error codes, and product names.
- Queries with metadata/tenant filters.
- Queries with no matching results.
- Queries covering each data group or domain.

### 12.2. Evaluation Metrics

| Metric | Purpose |
|---|---|
| Recall@K | Fraction of relevant documents found in top K |
| Precision@K | Fraction of top K results that are truly relevant |
| MRR | Evaluates position of the first relevant result |
| nDCG@K | Evaluates ranking when relevance is graded |
| Empty-result rate | Share of queries returning no results |
| Latency p50/p95/p99 | Retrieval latency |
| Cost per query | Query embedding and search cost |

Compare v1 and v2 on the exact same query set, filters, corpus snapshot, and relevance criteria. Never compare based only on a handful of manual queries.

### 12.3. Shadow Queries

In shadow mode:

- Production queries run along the active v1 path as usual.
- Permitted queries are also embedded with the v2 model.
- Search v2 executes independently without affecting user responses.
- Store only sanitized IDs, ranks, latencies, and metrics.
- Never log raw queries or sensitive data unless policy allows.

Shadow traffic reveals differences under real workloads. Cap the traffic percentage so you do not excessively increase provider costs or database load.

## 13. Safe Cutover

Cut over only when:

- Backfill meets target coverage.
- Delta/outbox backlog is drained.
- Zero dimension or generation mismatch errors remain.
- Filters, tenant isolation, and ACLs are verified.
- Retrieval quality meets thresholds.
- Latency and throughput are within budget.
- A rollback plan and designated owner are in place.

### 13.1. Active Generation Pointer

You can store the active generation in a configuration table:

~~~sql
CREATE TABLE active_embedding_generation (
    corpus_name text PRIMARY KEY,
    generation_id text NOT NULL,
    updated_at timestamptz NOT NULL DEFAULT now()
);
~~~

When switching, update the pointer inside a transaction:

~~~sql
BEGIN;

UPDATE active_embedding_generation
SET generation_id = 'embed-v2-2026-11',
    updated_at = now()
WHERE corpus_name = 'knowledge';

COMMIT;
~~~

The application should cache the pointer with explicit invalidation/versioning. Every request must use one consistent generation from query embedding creation through result reading.

### 13.2. Canary Before Full Switch

You can shift a small percentage of traffic or a selected group of tenants first:

1. Switch the canary group to v2.
2. Monitor errors, latency, empty-result rates, and quality feedback.
3. Expand in controlled waves.
4. Halt rollout if metrics cross rollback thresholds.
5. Cut over 100% only after canary stability.

Never return a mixed list of v1 and v2 results simply by comparing raw distances. If hybrid ranking across two generations is needed, add a separately evaluated reranker/score calibration layer.

## 14. Rollback and Retention of the Old Generation

Do not delete v1 immediately after switching the pointer to v2.

During the rollback window:

- Keep v1 tables and indexes.
- Keep the v1 model/deployment available.
- Continue syncing updates or maintain event replay capability so v1 stays caught up.
- Keep v1 configuration and manifests.
- Monitor incidents and rollback triggers.

If v2 exhibits critical issues, rollback must switch simultaneously:

1. Active generation pointer back to v1.
2. Query EmbeddingModel back to model v1.
3. VectorStore back to table v1.
4. Filter/schema mappings back to compatible versions.

Switching only the table without switching the query model can reproduce the original incompatibility error.

Rollback is only reliable if v1 continued receiving new document changes or supports full replay. If dual-write stopped before cutover, run a catch-up step before switching back.

## 15. Retiring and Deleting the Old Generation

After the rollback window and business owner approval:

1. Mark v1 RETIRED so it accepts no new queries.
2. Confirm no consumers or jobs are still reading v1.
3. Check retention, legal holds, and data deletion requirements.
4. Delete v1 vectors, indexes, and metadata per policy.
5. Handle backups, replicas, snapshots, and copies per storage procedures.
6. Remove or deactivate the v1 model/deployment if no longer needed.
7. Retain a minimal manifest/audit record to explain the migration, without secrets.
8. Mark the generation DELETED when complete.

If a document is deleted for privacy compliance while multiple generations exist, apply tombstones/deletions to all existing generations, including any generation currently backfilling. Never let backfill recreate vectors for a deleted document.

## 16. Protecting Data and Access Permissions During Migration

Migrations often create extra copies of content and vectors. Therefore:

- Only migration workers should have permission to read sources and write to the target vector store.
- Use dedicated, least-privilege credentials with rotation.
- Never log raw documents or queries in backfill logs.
- Apply redaction/classification before sending data to the embedding provider.
- Synchronize tenant, classification, and ACL metadata to v2.
- Test access permissions on both v1 and v2 prior to cutover.
- Secure export files, checkpoints, and dead-letter queues.
- Delete temporary artifacts once migration concludes.

If the new model runs in a different provider or region, re-evaluate data residency, retention, and data processing terms before starting the backfill.

## 17. Operating the Embedding Regeneration Job

### 17.1. Concurrency and Rate Limits

Do not max out concurrency from the start. Tune based on:

- Provider rate limits.
- Token throughput and request limits.
- PostgreSQL connection pool and write capacity.
- CPU/RAM for chunk processing and index maintenance.
- Provider and database latencies.

Use bounded queues, backpressure, and configurable batch sizes. If the provider returns 429, slow down and retry with backoff rather than increasing load.

### 17.2. Tracking Progress

Useful operational metrics:

| Metric | Meaning |
|---|---|
| backfill_total_chunks | Total expected chunks |
| backfill_completed_chunks | Chunks written successfully |
| backfill_failed_chunks | Final failed chunks |
| backfill_retried_chunks | Chunks requiring retry |
| backfill_rate | Chunks/second |
| backfill_lag | Lag behind latest events |
| embedding_provider_429 | Rate limit count |
| embedding_latency | Model call latency |
| vector_write_latency | Database write latency |
| dimension_mismatch_count | Count of vectors with wrong dimensions |
| stale_embedding_count | Artifacts mismatched with content hash |

Metrics and logs should contain only sanitized internal IDs, error codes, and aggregate counts. Never attach raw text, emails, or secrets as labels, as that risks leakage and high cardinality.

### 17.3. Pausing and Resuming Jobs

Jobs should support:

- Pause/resume.
- Durable checkpoints.
- Per-error-class retries.
- Quarantining unprocessable documents.
- Scaling concurrency up/down without losing progress.
- Reconciling results after restarts.

When resuming, read checkpoints and check idempotency keys. Do not assume a batch that did not receive a response was never written; the provider or database may have completed before the client timed out.

## 18. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Checking only that dimensions match | Mixes vector spaces of two different models | Track generation/model revisions and regenerate vectors |
| Switching query model before backfill finishes | New queries search old document vectors | Use a query router binding model and store by generation |
| Changing dimensions on a live serving table | DDL/indexes may break or become incompatible | Create new table/schema and cut over |
| Backfilling without checkpoints | Restarts cause skipped items or uncontrolled duplicates | Use a job table and idempotency keys |
| Scanning snapshot only once | Misses new documents or retains deleted data | Use dual-write, outbox/CDC, and reconciliation |
| Retrying data errors infinitely | Job never finishes and wastes money | Classify errors, cap retries, use dead-letter queue |
| Not checking content hashes | v2 vectors may represent stale content | Compare hashes and source versions |
| Cutting over without measuring retrieval | Search quality drops after model switch | Use fixed query set, shadow, and canary |
| Deleting v1 immediately after cutover | Cannot roll back quickly | Retain rollback window and keep syncing |
| Rolling back only the table | Query model remains incompatible | Switch model, store, and filter mappings together |
| Deleting old generation but forgetting backups/caches | Data persists in other copies | Execute deletion across full retention lifecycle |
| Running backfill with shared production credentials | Difficult to scope permissions and audit | Separate migration credentials with least privilege |

## 19. Sample Migration Workflow from v1 to v2

1. **Lock v2 contract:** model, revision, dimensions, metric, normalization, preprocessing, and chunking version.
2. **Create manifest:** register generation v2 in PLANNED state.
3. **Inventory:** count documents, chunks, tokens, error items, and cost.
4. **Provision storage:** create vector_store_v2, constraints, metadata indexes, and vector index for new dimensions.
5. **Smoke test:** embed a small sample, verify dimensions, and test queries.
6. **Enable change sync:** start dual-write or outbox/CDC before snapshot backfill.
7. **Backfill:** run batches with checkpoints, idempotency, retries, and dead-letter handling.
8. **Catch-up:** replay events after the watermark and reconcile created/updated/deleted documents.
9. **Validate:** coverage, hashes, dimensions, metadata, ACLs, and remaining errors.
10. **Evaluate:** Recall@K, Precision@K, MRR/nDCG, latency, cost, and shadow queries.
11. **Canary:** route a small group to model/store v2.
12. **Cutover:** update active generation pointer and switch query model/store atomically together.
13. **Rollback window:** retain v1, continue syncing, and monitor metrics.
14. **Retire:** delete v1 after window expiry and completion of retention/deletion checks.

## 20. Pre-Cutover Checklist

- [ ] New generation manifest explicitly records provider, model, revision, dimensions, and preprocessing.
- [ ] Query model and document model match the same generation.
- [ ] New vector table/schema has the right dimensions.
- [ ] Index is created with supported metric and dimensions.
- [ ] Stable document/chunk IDs and content hashes can be reconciled.
- [ ] Backfill supports checkpoints, idempotency, and bounded retries.
- [ ] New changes are dual-written or replayed via outbox/CDC.
- [ ] Deleted/revoked documents are not recreated during backfill.
- [ ] Coverage and stale artifact rates meet target thresholds.
- [ ] Zero dimension mismatches or non-finite vectors exist.
- [ ] Metadata, tenant, and ACLs are synchronized.
- [ ] Retrieval quality is evaluated on a fixed query set.
- [ ] Shadow/canary traffic does not leak queries or sensitive data.
- [ ] Latency, throughput, provider cost, and database load are within budget.
- [ ] Rollback has been tested and old model/store remain available.
- [ ] Retirement deadline and deletion plan exist for the old generation.

## 21. Key Takeaways

- Embeddings belong to a specific model, revision, dimension count, and preprocessing contract.
- Matching dimensions do not mean two models produce compatible vectors.
- When changing models or dimensions, create a new generation and regenerate embeddings for all active chunks.
- Separate tables per generation keep dimensions, indexes, cutover, and rollback clean.
- Backfills require snapshots, checkpoints, idempotency, bounded retries, and reconciliation.
- Dual-write or outbox/CDC prevents losing changes occurring during migration.
- Query embeddings and VectorStore must be selected from the same generation within a single request.
- Full coverage must be paired with content hash, dimension, ACL, and retrieval quality checks.
- Retain the old generation during the rollback window; delete only after fulfilling retention and deletion policies.

Regenerating embeddings is a controlled data migration, not merely swapping a model name in configuration. By explicitly managing generations, provisioning new storage, running resumable backfills, verifying quality, and switching both the query model and vector store at a unified cutover point, a Spring AI system can switch embedding spaces while preserving consistency and rollback safety.
