# Changing Embeddings, Splitters, or Metadata Schemas by Version

A RAG system does not stay static after its initial ingestion. Development teams may need to change the embedding model to improve search relevance, switch splitters to better preserve context, or update the metadata schema to support tenant filters, ACLs, and document versioning. These changes directly affect data already stored in the vector store. If updated out of sync, queries may use incompatible embeddings, documents may be chunked under conflicting rules, or filters may query metadata according to the new schema while the index still holds the old schema.

Safe operations require treating each index configuration as an identifiable, reproducible version. The new index is built in parallel from the authoritative data source, thoroughly validated, and tested via shadow and canary traffic before shifting production traffic. Embedding, splitter, metadata schema, vector store, and query-path configurations must switch together. The old index is retained long enough to roll back and is deleted only after its retention period expires.

In Spring AI, VectorStore, EmbeddingModel, Document, and retrieval components provide the foundation for the pipeline. Spring AI does not automatically execute the entire blue-green migration workflow for a production-serving index; the application must manage manifests, backfills, change synchronization, routing, validation, and rollback. This lesson explains how to organize that workflow when changing an embedding model, splitter, or metadata schema.

## Learning Objectives

After this lesson, you will be able to:

- Explain why embeddings, splitters, and metadata schemas need versioning.
- Identify which components must stay compatible within an index generation.
- Design a manifest describing index and corpus configuration.
- Build a new index in parallel without disrupting active queries.
- Backfill data and synchronize changes occurring during the rebuild.
- Verify completeness, consistency, retrieval quality, and performance before cutover.
- Use shadow reads and canaries to reduce traffic-cutover risk.
- Design a workable rollback, even as data continues changing.
- Manage embedding, splitter, and metadata schema migrations individually.
- Organize a migration state machine, observability, and testing in a Spring AI application.

## Why Version Indexes?

A vector store persists vectors and metadata generated under a specific configuration. When that configuration changes, older data may no longer match the new way queries execute.

Examples:

- The old embedding model produces 768-dimensional vectors; the new model produces 1,024-dimensional vectors.
- Two embedding models both produce 1,024-dimensional vectors yet learn two different semantic spaces.
- The old splitter creates 500-token chunks; the new splitter chunks by headings with an 800-token limit.
- Old metadata stores visibility as a string; the new schema uses an enum or dedicated ACL fields.
- New filters require tenantId and policyVersion, yet the old index lacks those two fields.

Overwriting old data in place leaves the index holding vectors and metadata from multiple generations. A request might embed a query with the new model while searching old vectors; a new filter might treat missing metadata as unrestricted; a source update might delete new chunks while leaving old chunks behind.

### Invariants of an Index Generation

Each generation must have a consistent configuration:

1. The embedding model used for documents must be compatible with the embedding model used for queries.
2. Dimensions, normalization, and distance metric must match the stored vectors and backend index.
3. The splitter and chunk ID generation rules must be clearly defined.
4. Metadata schema and filter semantics must match the indexed data.
5. Query transformers, retrievers, rerankers, and citation mapping must understand the same metadata version.
6. Every Document/chunk must trace back to a source record and generation.
7. Routing must select the matching configuration set for a single request.

Never mix part of a new generation's configuration with part of an old generation's configuration merely because both can be wired as beans.

## Versioned Index Architecture

Instead of modifying the serving index directly, create a new generation with a distinct name or ID. For example:

| Component | Current generation | New generation |
| --- | --- | --- |
| Index ID | rag-v12 | rag-v13 |
| Embedding | embed-v2 | embed-v3 |
| Splitter | split-v4 | split-v4 |
| Metadata schema | meta-v3 | meta-v3 |
| Corpus snapshot | corpus-2026-10 | corpus-2026-11 |
| Status | ACTIVE | BUILDING |

As the new generation passes validation, its status can transition through BUILDING, VALIDATING, SHADOW, CANARY, and ACTIVE. The old generation transitions to ROLLBACK_READY or RETIRED depending on policy.

~~~mermaid
flowchart TD
    S["Source of truth + change log"] --> B1["Backfill generation v12"]
    S --> B2["Backfill generation v13"]
    B1 --> I1["Index v12: ACTIVE"]
    B2 --> I2["Index v13: BUILDING"]
    I2 --> V["Validate counts, schema, vectors, retrieval"]
    V --> H["Shadow read"]
    H --> C["Canary traffic"]
    C --> D{"Quality and SLO pass?"}
    D -->|Yes| A["Atomic route switch: v13 ACTIVE"]
    D -->|No| R["Keep v12 active / rollback"]
    A --> O["Observe and retain v12"]
~~~

The traffic-cutover point should atomically switch a published route or generation configuration. Do not update the embedding bean, vector store bean, and metadata parser separately across independent steps.

### Index Manifest

The manifest describes how a generation is built and queried:

~~~json
{
  "generationId": "rag-v13",
  "corpusSnapshot": "corpus-2026-11",
  "embedding": {
    "model": "embedding-model-v3",
    "dimension": 1024,
    "documentMode": "document",
    "queryMode": "query",
    "normalization": "provider-default"
  },
  "chunking": {
    "splitter": "heading-token-splitter",
    "version": "4",
    "maxTokens": 800,
    "overlapTokens": 100
  },
  "metadataSchema": "meta-v3",
  "vectorStore": {
    "collection": "rag_v13",
    "distanceMetric": "cosine"
  },
  "createdAt": "2026-11-28T00:00:00Z"
}
~~~

This is an illustrative application-defined manifest. Model ID, dimensions, mode, normalization, splitter parameters, metadata schema, vector collection, and metric must come from the actual configuration used when building the index. Do not infer dimensions solely from the model name.

The manifest should be immutable once a generation starts building. If a parameter changes, create a new manifest/generation or mark the current build invalid and reinitialize. Record content hashes or versions of prompts/query transforms if they affect retrieval.

### Runtime Configuration Bundle

At runtime, select one unified bundle:

~~~java
public record IndexGeneration(
        String generationId,
        String embeddingVersion,
        String splitterVersion,
        String metadataSchemaVersion,
        EmbeddingModel embeddingModel,
        VectorStore vectorStore,
        DocumentRetriever documentRetriever) {
}
~~~

IndexGeneration is an application-defined type; EmbeddingModel, VectorStore, and DocumentRetriever are Spring AI abstractions. In a real implementation, the bundle may also contain the filter compiler, citation resolver, reranker, tokenizer, and manifest. Never allow components to resolve versions independently from multiple configuration sources within the same request.

## Distinguishing the Three Migration Types

### Changing the Embedding Model

An embedding model maps text into a vector space. When changing models:

- Document vectors must be regenerated using the new model.
- Queries must be embedded using a model compatible with the stored vectors.
- Vector store dimensions and index settings must match.
- Metrics such as cosine, dot product, or Euclidean distance must be re-verified.
- Vector normalization and query/document modes must remain consistent with the model's contract.

Two models sharing the same dimensions can still produce incompatible vector spaces. You cannot simply update the query embedding model while keeping old vectors. You must create a new index generation and re-embed all searchable content.

If the model supports separate embedding modes for queries and documents, record both modes in the manifest and use the proper mode during ingestion/retrieval. If the provider rotates a model alias without preserving a fixed version, record the observed model version or deployment revision.

### Changing the Splitter

A splitter alters chunk boundaries, chunk counts, overlap, and source location metadata. When changing splitters:

- Re-chunk from normalized source content, not by re-splitting old chunks if context was already lost.
- Generate new chunk IDs or IDs incorporating the splitter version.
- Preserve sourceId, tenant, ACL, document version, and provenance.
- Update mappings from chunks to pages, headings, offsets, or source passages.
- Recompute embeddings for all new chunks.
- Evaluate retrieval recall, context noise, and citation locations.

Do not reuse old chunk IDs if IDs are derived from ordinals while chunk order or boundaries changed. Doing so can cause caches, citations, or delete operations to point to different content.

### Changing the Metadata Schema

The metadata schema governs how filtering, authorization, versioning, and citations work. Schema changes can include:

- Adding a new field.
- Renaming a field.
- Changing a data type.
- Changing how ACLs are represented.
- Changing value semantics or defaults.
- Changing which fields act as mandatory filters.

Adding an optional field can support backward-compatible migration if old readers ignore the new field and new readers handle old records. Changing data types, removing fields, or changing filter semantics typically requires a backfill or a new generation.

In particular, never fall back to permissive defaults when metadata is missing. If tenantId, visibility, or ACLs have not been migrated yet, exclude the record from results or keep the generation out of service.

## General Migration Workflow

### Step 1: Define Scope and Rationale

Document the exact problem being solved:

- Which query cohorts does the new embedding improve retrieval for?
- How does the new splitter reduce context loss or improve citation precision?
- Which filters/ACLs or source versions does the new metadata schema support?

Define success metrics before building. For example: Recall@10 increases, nDCG does not regress, citation coverage meets threshold, p95 retrieval stays within limits, and zero tenant filter errors occur.

### Step 2: Capture a Data Source Snapshot

Choose a consistent snapshot of the source of truth. The snapshot must identify:

- List of source records.
- Version or content hash of each source.
- Tenant and ACLs.
- Active/deleted status.
- Timestamp or sequence watermark.

During the build, documents may still be added, updated, or deleted. Therefore, pair the snapshot with a change log, outbox, or CDC to capture post-watermark changes.

### Step 3: Create the New Generation

Create a new collection/index or namespace. Verify dimensions, distance metric, metadata filter capabilities, index parameters, and access permissions. Only migration workers may write to a BUILDING generation; production queries continue using the ACTIVE generation.

### Step 4: Backfill from the Authoritative Source

Read each source record, apply the new splitter/metadata schema, and generate embeddings using the model bound to the target generation. Write in bounded batches with controlled retries and idempotency keys.

Do not take old vectors and swap metadata to pretend embeddings were migrated. When changing splitters, do not reuse old chunks when content or boundaries changed.

### Step 5: Sync Changes During Backfill

Record add, update, and delete events occurring after the snapshot watermark. You can dual-write or replay from the change log:

- Backfill processes the snapshot.
- Change log processes all post-snapshot changes.
- Upserts must be idempotent.
- Deletes must be represented via tombstones or ordered delete events.
- Only mark catch-up complete once the target has processed up to the latest watermark.

Do not rely solely on naive dual-writes if one of the two writes can fail without retry/reconciliation. The change log serves as evidence for recovery and comparison.

### Step 6: Verify Completeness and Consistency

Verify:

- Number of source records to index vs. number of sources processed.
- Expected chunk count vs. actual chunk count per source.
- No missing mandatory tenant/ACL/source metadata.
- No chunks remaining for deleted sources.
- Vector dimensions and model version match the manifest.
- No duplicate records or orphan chunks.
- Metadata filters return the proper scope.
- All batch errors have been retried or routed to a dead-letter queue.

Equal vector counts alone do not prove identical content. Compare content hashes, source versions, chunk lineage, and per-tenant aggregates.

### Step 7: Run Retrieval Evaluation

Run the same representative query set against both old and new generations:

- Recall@k, Precision@k, MRR, and nDCG.
- Relevance, completeness, factual correctness, and groundedness.
- Citation validity and citation coverage.
- Results sliced by intent, language, tenant, and difficulty.
- No-source cases and ACL-filtered cases.

Do not compare average scores alone. Inspect high-priority queries and regressed cohorts. For new embeddings, verify query/document modes and similarity score distributions because old thresholds may no longer fit.

### Step 8: Shadow Read

Send copies of queries to the new generation without using its results to generate user-facing answers. Compare:

- Latency and error rate.
- Returned document IDs/chunk IDs.
- Recall and ranking on test queries with gold evidence.
- Filter/ACL correctness.
- Context token count and citation mapping.

Shadow traffic must guarantee no duplicated side effects or unintended expensive model calls. If shadow testing only checks retrieval, do not run generation a second time. If comparing generation as well, cap the sampling rate and account for the extra cost.

### Step 9: Canary and Cutover

Select a small percentage of requests or tenants to use the new generation. Monitor quality, latency, errors, token usage, and cost. Step up traffic in increments once all guardrails pass.

Execute cutover through an atomic route/alias/configuration change so all new requests pick up the new generation bundle. In-flight requests must keep the bundle chosen at the start through completion, without switching indexes between query embedding and vector search.

### Step 10: Maintain Rollback Window and Retire Old Generation

After cutover, keep the old generation for the defined rollback window. During this period:

- Continue writing or replaying necessary changes so the old index can still serve if rolled back.
- Monitor quality and SLOs of the new generation.
- Verify delete/ACL changes are applied consistently.
- Do not delete source snapshots or change logs needed for rollback.

Retire the old generation only after the rollback window expires, data is stable, and operational approval is granted per internal procedure. Deletion requires a retention policy, backups, and verification of the exact tenant/index.

## Handling Change Synchronization and Idempotency

### Why Does Backfill Need Checkpoints?

A large corpus can take hours or days to reprocess. If a worker stops midway, it must resume from a checkpoint rather than restarting from scratch or creating duplicates.

Checkpoints should record:

- generationId.
- snapshot watermark.
- source partition or cursor.
- last processed sourceId.
- success/failure record counts.
- batch ID and timestamp.
- applied change log offset.

Each batch needs a clear status. On retry, workers must know which records were already upserted successfully and avoid creating duplicate chunks.

### Idempotency Keys and Chunk Identity

A chunk key can be constructed from:

~~~text
chunkId = hash(
  tenantId
  + sourceId
  + sourceVersion
  + splitterVersion
  + chunkContentHash
)
~~~

This is an illustrative strategy. Real keys must fit the vector store's ID constraints and remain stable within the same generation. Including splitterVersion in the identity prevents chunks from two different splitting rules from overwriting one another. If the embedding model changes while chunk text does not, the generation ID must still separate new vectors from old vectors.

### Ordering of Updates and Deletes

If a source is updated during backfill:

1. Backfill may read version 5.
2. Source updates to version 6.
3. Change log emits version 6 event.
4. Target must end at version 6, without letting an older batch overwrite the newer version.

Use source versions, sequence numbers, or event ordering to reject stale events. For deletes, write versioned tombstones so a slow backfill batch cannot resurrect a deleted document.

## Changing the Embedding Model: Detailed Workflow

### Pre-Build Compatibility Checks

Before creating the target index, confirm:

- Specific model ID and version.
- Vector dimensions.
- Query/document embedding modes.
- Normalization and output type.
- Distance metric supported by the vector store.
- Batch size, rate limits, and quotas.
- Error handling and retry policy.

Identical dimensions do not mean compatible vectors. Never mix vectors from two models in the same index unless using an explicit multi-vector design with separated fields/namespaces and query paths.

### Re-Embedding and Evaluation

Re-embed from normalized chunk text. Keep the splitter unchanged if the goal is solely to replace the embedding model, isolating the variable. Once the new index completes:

- Compare retrieval metrics on the same dataset.
- Inspect thresholds and score distributions.
- Measure query embedding latency.
- Measure ingestion throughput and total re-embedding cost.
- Check multiple languages, proper nouns, codes, and long queries.

Do not pick a new threshold based on just a few queries. Tune on a development set and validate on an independent benchmark/regression suite.

### Cost and Timeline

Estimate the number of chunks to embed, billable tokens or requests, batch throughput, quotas, and completion time. Reserve dedicated capacity for backfill so it does not exhaust quotas needed by production queries. If the provider enforces rate limits, use queues and bounded worker concurrency.

## Changing the Splitter: Detailed Workflow

### Re-Chunking from the Source of Truth

The new splitter must re-read the original document or stored normalized source. Never concatenate old chunks to build new ones because earlier boundaries may have stripped headings, tables, context, or structure.

Preserve metadata lineage:

| Metadata | Meaning |
| --- | --- |
| sourceId | Source document |
| sourceVersion | Content version |
| splitterVersion | Chunking rules |
| chunkId | Chunk identifier |
| page/section | Location within source |
| startOffset/endOffset | Position if parser provides stable offsets |
| parentChunkId | Link if parent/child chunks exist |
| contentHash | Chunk content hash |

### Evaluating New Chunking

Verify:

- Chunks do not sever sentences, tables, or critical headings.
- Chunks carry enough context to be understood independently.
- Overlap does not inflate duplicates excessively.
- Chunk count and total tokens are operationally manageable.
- Citations point to accurate pages/sections/offsets.
- Recall@k and context precision do not drop on target query groups.

New splitters often alter chunk counts. Do not compare metrics using the same top-k while ignoring total context tokens; top-k 5 across two generations may represent vastly different text volumes.

## Changing the Metadata Schema: Detailed Workflow

### Classifying Schema Changes

| Change type | Example | Common migration approach |
| --- | --- | --- |
| Add optional field | Add sourceVersion | Dual-read, backfill field, then require field |
| Rename field | owner to ownerId | Reader supports both, backfill, then drop old field |
| Change data type | createdAt string to timestamp | Add new field or new generation, validate conversion |
| Change semantics | visibility PUBLIC to GLOBAL_APPROVED | Migrate policies and re-evaluate authorization |
| Replace ACL model | allowedGroups to policy references | Recompute metadata from source of truth |
| Add mandatory filter | tenantId or classification | Do not activate index before backfill and filter tests |

### Expand-Migrate-Contract

For backward-compatible changes, use three phases:

1. **Expand:** add the new field and teach readers to understand both old and new schemas.
2. **Migrate:** backfill the new field, verify completeness, and switch writers to populate both if needed.
3. **Contract:** only after all data and consumers have migrated, drop the old field and remove compatibility logic.

If a data type or semantics change could break access permissions, creating a new generation is safer than patching in place. Never map records missing ACLs to a permissive default just to avoid filter errors.

### Filter Semantics Must Be Tested

Metadata is not merely descriptive. It can enforce tenant isolation, visibility, retention, and versioning. Every migration must test:

- How records missing the new field are handled.
- Semantics of null, empty string, and empty array.
- Whether invalid data types are rejected.
- Whether combined AND/OR filters preserve exact scope.
- Whether current-version queries exclude expired documents.
- Whether ACL changes propagate to all chunks.

## Organizing the Migration State Machine

Do not coordinate a migration with a single boolean like isMigrating. Use a state machine to determine which operations are permitted:

| State | Meaning | Transition condition |
| --- | --- | --- |
| PLANNED | Manifest and plan approved | Target created successfully |
| BUILDING | Backfilling snapshot | Backfill and replay complete |
| CATCHING_UP | Applying change log | Required watermark reached |
| VALIDATING | Checking structure and quality | All gates pass |
| SHADOW | Comparing queries on target | Shadow window passes |
| CANARY | Partial traffic on target | Canary guardrails pass |
| ACTIVE | Target serving primary traffic | Cutover succeeded |
| ROLLBACK_READY | Previous generation still servable | Rollback window expires |
| RETIRED | Out of service, awaiting retention deletion | Retention complete |
| FAILED | Error requiring intervention | Retry or create new migration |

~~~mermaid
stateDiagram-v2
    [*] --> PLANNED
    PLANNED --> BUILDING
    BUILDING --> CATCHING_UP
    CATCHING_UP --> VALIDATING
    VALIDATING --> SHADOW
    SHADOW --> CANARY
    CANARY --> ACTIVE
    VALIDATING --> FAILED
    SHADOW --> FAILED
    CANARY --> FAILED
    FAILED --> BUILDING
    ACTIVE --> ROLLBACK_READY
    ROLLBACK_READY --> RETIRED
    RETIRED --> [*]
~~~

State transitions must be persisted durably with guard conditions. Migration workers may restart; persisted state and checkpoints must suffice to resume. Never let two workers run the same migration without proper leases or locks.

## Integrating with Spring AI

Spring AI provides the VectorStore abstraction to add and query Documents, along with EmbeddingModel to generate vectors. Applications can configure separate beans per generation and let a registry/router select the active bundle. These abstractions do not inherently manage backfills, dual-writes, catch-up, cutover, or rollback; those are responsibilities of the application's operational layer.

### Initializing Per-Generation Bundles

Architectural-level configuration example:

~~~java
@Configuration
class RagIndexConfiguration {

    @Bean("embeddingV2")
    EmbeddingModel embeddingV2(/* provider configuration */) {
        return createEmbeddingModelV2();
    }

    @Bean("embeddingV3")
    EmbeddingModel embeddingV3(/* provider configuration */) {
        return createEmbeddingModelV3();
    }

    @Bean("vectorStoreV12")
    VectorStore vectorStoreV12(/* index v12 configuration */) {
        return createVectorStoreV12();
    }

    @Bean("vectorStoreV13")
    VectorStore vectorStoreV13(/* index v13 configuration */) {
        return createVectorStoreV13();
    }
}
~~~

The createEmbeddingModelV2/V3 and createVectorStoreV12/V13 factories are placeholders for provider/backend-specific configuration. Not every VectorStore implementation accepts an EmbeddingModel in its constructor; some backends accept precomputed vectors through an integration layer or configure embeddings separately. Ensure the index writer and query path use the exact model/version declared in the manifest.

### Generation Selection Router

~~~java
public final class ActiveIndexRouter {

    private final IndexGenerationRegistry registry;

    public ActiveIndexRouter(IndexGenerationRegistry registry) {
        this.registry = registry;
    }

    public IndexGeneration forNewRequest() {
        return registry.currentActiveGeneration();
    }
}
~~~

IndexGenerationRegistry is an application component holding the current route. A request must resolve its bundle exactly once at the beginning and use that bundle for query embedding, retrieval, reranking, and citation lookup. If the route switches mid-flight, an already-running request still finishes on its initial generation.

### Backfill via Document and VectorStore

An ingestion adapter can do:

~~~java
void indexSource(
        SourceRecord source,
        IndexGeneration target) {

    List<Document> documents =
        documentReaderFor(target).read(source);

    List<Document> chunks =
        splitterFor(target).split(documents);

    List<Document> secured =
        metadataMapperFor(target).map(
            chunks,
            source,
            target.generationId()
        );

    validateGenerationDocuments(secured, target);

    target.vectorStore().add(secured);
}
~~~

documentReaderFor, splitterFor, metadataMapperFor, and validateGenerationDocuments are application-defined factories/logic. The example shows processing order; exact APIs for readers, transformers, and splitters depend on the Spring AI components or libraries used. When the target requires its own embedding model, ensure the adapter generates vectors using the model bound to the target before writing.

### Querying with the Matching Generation

~~~java
Answer answer(QueryRequest request) {
    IndexGeneration generation = indexRouter.forNewRequest();

    Query query = queryFactory.create(
        request,
        generation
    );

    List<Document> documents =
        generation.documentRetriever().retrieve(query);

    return answerGenerator.generate(
        request,
        documents,
        generation.generationId()
    );
}
~~~

QueryFactory and AnswerGenerator are application components. generationId should travel with traces and citation mappings to investigate which index produced an answer. Never use v3 query embeddings against vector store v12.

## Shadow Reads, Canary, and Cutover

### Shadow Read

Shadow reads send the same query to both the active generation and the candidate generation. Only the active result is returned to the user. Candidate results are used to measure:

- Differing documents and rankings.
- Recall on test queries with gold evidence.
- Chunk count and context tokens.
- Filter correctness.
- Latency and errors.

Do not write candidate results into a cache shared with the active generation. Cache keys must include the generation ID and policy scope. If running shadow answer generation as well, include the extra cost in benchmarks.

### Canary

Canaries can split traffic by:

- Controlled random request percentage.
- Selected tenant cohort.
- Internal user group.
- Specific query class.

Never use canary routing to bypass ACL checks. All requests must still enforce production authorization. Monitor guardrails per cohort; do not look solely at aggregate numbers.

### Cutover Criteria

Before switching the active route, confirm:

- Backfill and change log have caught up to the watermark.
- Zero unresolved ingestion errors remain.
- Count, hash, metadata, and vector validations pass.
- Retrieval quality meets overall and critical-cohort thresholds.
- Latency, throughput, errors, and cost stay within SLOs.
- Tenant/ACL filter tests pass.
- Citation mappings resolve to accurate sources and generation.
- Rollback generation remains ready.

Switch the route via an atomic operation or version-pointer mechanism with clear consistency semantics. Log an audit event containing old generation, new generation, timestamp, operator, and manifest hash.

## Rollback and Recovery

Rollback is only reliable if the old generation still holds the latest required data. If during canary the system wrote only to the new target, the old generation may fall behind. Choose one strategy:

- Dual-write to both generations during the rollback window.
- Persist a durable change log and replay back into the old generation before rolling back.
- Accept a bounded staleness window and explicitly document whether business policy allows it.

When rolling back:

1. Stop increasing canary traffic.
2. Verify the old generation has caught up to an acceptable watermark.
3. Atomically switch the active route back to the old generation.
4. Keep the candidate generation for investigation; do not delete immediately.
5. Record root cause, affected request scope, and relevant manifests.
6. Remediate and start a new migration or resume the candidate from a safe checkpoint.

Never edit the manifest of a failing candidate to turn it into a different generation. Preserve configuration evidence and create a new version for the next attempt.

### Recovery Scenarios

| Incident | Action |
| --- | --- |
| Backfill worker crashes | Resume from checkpoint with idempotent retries |
| Embedding provider rate-limits | Reduce concurrency, retain queue, continue within quota |
| One batch has bad metadata | Route to dead-letter queue, fix mapper, replay |
| Change log lags | Do not cut over; continue catching up |
| Wrong target index dimensions | Mark FAILED, create new index with right dimensions |
| Quality drops during canary | Stop traffic ramp and roll back |
| Citations point to wrong chunks | Halt cutover, inspect lineage and source mapping |
| Old index no longer caught up | Do not roll back blindly; recover from log or fresh snapshot |
| Late-arriving delete event | Apply tombstone/version ordering before activation |

## Testing Migrations

### Unit Tests

Test:

- Manifest validation and compatibility rules.
- Generation router selecting the right bundle.
- Chunk IDs containing proper generation/splitter identity.
- Metadata mapper producing all fields with right types.
- Embedding writer using the declared model.
- Retries and checkpoints not creating duplicates.
- Older version events not overwriting newer versions.
- Delete tombstones not resurrected by backfill.

### Integration Tests

With a test vector store:

- Create old and new indexes independently.
- Write the same source to both generations using their respective configurations.
- Verify dimensions, metrics, filters, and metadata.
- Query each generation with its corresponding embedding model.
- Verify the router cannot accidentally query the wrong generation.
- Verify updates/deletes stay synchronized without orphan chunks.

### Concurrent-Change Migration Tests

An important test scenario:

1. Start backfill from snapshot watermark 100.
2. During backfill, update source A to version 2.
3. Delete source B.
4. Add source C.
5. Let workers process snapshot and change log in varying orders.
6. Verify the final target contains A version 2, lacks B, and contains C.

This scenario catches race conditions between backfill and event replay.

### Benchmark Regression

Run the same representative query set on old and new generations. Report:

- Retrieval Recall@k, MRR, and nDCG.
- Relevance, completeness, factual correctness, and groundedness.
- Citation validity.
- p50/p95/p99 retrieval and end-to-end latency.
- Query embedding cost, generation cost, and total cost.
- Results sliced by tenant, language, intent, and difficulty.

Aggregate metrics alone are insufficient. A new embedding might improve English while degrading Vietnamese retrieval; a new splitter might raise recall while breaking citation offsets.

## Observing and Operating Migrations

Each migration should have a per-generation dashboard and traces:

- Migration state and time spent in each state.
- Total sources, processed, failed, retried, and pending.
- Chunk counts by source and tenant.
- Backfill throughput and estimated completion time.
- Change log lag and applied watermark.
- Embedding token/request usage and cost.
- Vector write latency, throttling, and error rate.
- Validation failures by type.
- Shadow mismatches, canary quality, latency, and cost.
- Route switch/rollback events.

Include generationId, migrationId, and manifest hash in logs/traces. Avoid putting query text, document content, or sensitive tenant identifiers into high-cardinality metric labels.

### Cutover Runbook

Before cutover:

- Confirm owner and change window.
- Review target manifest and validation report.
- Confirm change log lag is 0 or within approved bounds.
- Confirm rollback route and old generation data remain ready.
- Run smoke queries and ACL tests on target.

During cutover:

- Shift a canary cohort.
- Monitor errors, latency, quality, and cost.
- Ramp traffic in steps with observation intervals between steps.
- Halt immediately on any guardrail breach.

After cutover:

- Record the active generation and manifest hash.
- Monitor throughout the rollback window.
- Verify caches and citation resolvers follow the new generation.
- Retire the old index only after the retention window ends and approval is complete.

## Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Switching query embeddings before re-embedding corpus | Query and document vectors inhabit different spaces | Create a new generation and re-embed all content |
| Assuming equal dimensions imply compatibility | Similarity scores lose meaning | Pin model/version and verify vector space |
| Mixing chunks from two splitters | Duplicates, missing data, or wrong citations | Separate generations and versioned chunk identity |
| Patching metadata schema in place without checks | Broken filters or broadened access | Expand-migrate-contract or new generation |
| Backfilling without a snapshot watermark | Missed or overwritten recent changes | Snapshot + change log catch-up |
| Non-idempotent retries | Duplicate chunks/vectors created | Idempotency keys and checkpoints |
| Ignoring delete events | Deleted documents remain retrievable | Tombstones and version ordering |
| Comparing document counts only | Misses corrupted content or metadata | Hash, lineage, filter, and retrieval validation |
| Cutting over beans individually | One request mixes model and index versions | Route by atomic generation bundle |
| Not retaining the old index | Unable to roll back | Retain old generation during rollback window |
| Running shadow generation without counting cost | Underreported real cost | Account separately for shadow workloads |
| Retiring the old index too early | Loses recovery and comparison path | Enforce retention and retirement gates |

## Implementation Checklist

- [ ] Every index has a generation ID and an immutable manifest.
- [ ] Manifest records embedding, dimensions, mode, normalization, splitter, metadata schema, and vector metric.
- [ ] Query embedding and document embedding use compatible configurations.
- [ ] Changing embeddings creates a new index and re-embeds the corpus.
- [ ] Changing splitters re-chunks from the source of truth and updates lineage.
- [ ] Metadata migrations have a compatibility plan and never default to overly broad permissions.
- [ ] Source snapshots include watermarks and a change log/outbox.
- [ ] Backfills have checkpoints, bounded concurrency, and idempotent upserts.
- [ ] Update/delete events have version ordering and tombstones.
- [ ] Target is validated for counts, hashes, metadata, dimensions, and filters.
- [ ] Retrieval evaluation uses the same representative query set.
- [ ] Shadow reads do not affect production responses and are cost-accounted.
- [ ] Canaries have per-cohort guardrails and can stop quickly.
- [ ] Cutover atomically switches the entire configuration bundle.
- [ ] In-flight requests retain the same generation from start to finish.
- [ ] Old generation retains sufficient data to roll back.
- [ ] Unit, integration, race-condition, and benchmark regression tests exist.
- [ ] Dashboards cover backfill, lag, quality, latency, cost, and route state.
- [ ] Old generations are retired only after the rollback window and retention approval.

## Key Takeaways

Changing an embedding model, splitter, or metadata schema is a data and runtime migration, not a single configuration tweak. Version your indexes, build new generations in parallel, backfill from the authoritative source, catch up on updates/deletes via a change log, validate data and retrieval quality, and then shadow, canary, and cut over using an atomic configuration bundle. Keep the old generation and its sync path alive long enough to roll back.

In Spring AI, VectorStore and EmbeddingModel provide the abstractions to build each generation. The application must manage manifests, source snapshots, chunk lineage, metadata compatibility, the migration state machine, routing, and runbooks. When every request uses the matching embedding model, vector store, splitter assumptions, and metadata schema of a single generation, the system can evolve safely while preserving retrievability, access control, and recoverability.

## References

- Spring AI Reference: Vector Stores — https://docs.spring.io/spring-ai/reference/api/vectordbs.html
- Spring AI Reference: ETL Pipeline — https://docs.spring.io/spring-ai/reference/api/etl-pipeline.html
- Spring AI Reference: Embeddings — https://docs.spring.io/spring-ai/reference/api/embeddings.html
- Spring AI Reference: Retrieval Augmented Generation — https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html
- Martin Fowler: Blue-Green Deployment — https://martinfowler.com/bliki/BlueGreenDeployment.html
- Martin Fowler: Parallel Change — https://martinfowler.com/bliki/ParallelChange.html
