# Wrong Embedding Model, Dimension, or Index Configuration

When a RAG system begins returning poor search results, no results, or errors right at query time, the cause may lie in the embedding model and vector index. A common mistake is that the application generates query vectors using a different model or configuration than the stored vectors. Another mistake is that the vector's dimensions do not match the vector store schema. Even when dimensions are equal, an incompatible model, revision, preprocessing method, or search metric can still produce wrong results.

In SPRING_AI_RAG, a vector is not just an array of numbers. It is produced under a contract consisting of the model, revision, dimensions, tokenizer, normalization method, input formatting, and chunking version. The vector index also has its own contract: dimensions, distance metric, operator class, index algorithm, metadata schema, and filter policy. Both contracts must remain compatible across both ingestion and retrieval.

This lesson helps identify symptoms, collect evidence, inspect runtime and schema configuration, distinguish dimension errors from semantic compatibility errors, and then recover through controlled re-embedding and migration. The goal is to fix the exact source of drift without mixing incompatible vectors in the same index.

## 1. Identifying the Error Categories

Embedding/index errors typically fall into four categories:

1. **Dimension errors:** the vectors produced by the model have dimensions different from those of the column or collection.
2. **Model/profile errors:** ingestion and query use incompatible models, revisions, output dimensions, or preprocessing.
3. **Metric/index errors:** the distance metric, operator class, or index algorithm does not match how queries are executed.
4. **Data/version errors:** the index contains vectors from multiple profiles, chunkers, or data sources without distinguishing them.

Identify the category before changing configuration. If there is a dimension mismatch, requests may fail immediately at the provider adapter or database. If dimensions match but the model is incompatible, requests may succeed while retrieval quality degrades without throwing an exception.

| Category | Typical Symptom | Evidence to Look For |
|---|---|---|
| Dimension mismatch | Insert/query failure, invalid vector size | Actual dimensions vs. schema dimensions |
| Model mismatch | Query runs but recall drops sharply | Model/revision during ingestion vs. query |
| Metric/index mismatch | Abnormal ranking or index is bypassed | Metric, operator class, and query plan |
| Mixed profile | Some documents are found, others disappear | Profile/version metadata per chunk |
| Preprocessing mismatch | Semantically close queries miss documents | Prefix, normalization, tokenizer, chunking |
| Stale configuration | Only one instance fails | Effective config and deployment version |

## 2. Understanding the Embedding Contract

Every vector must be generated under an identifiable and reproducible configuration. You should not store only a model name in a configuration variable and assume all vectors from that model are compatible.

An embedding profile should describe at least:

| Component | Example | Why It Must Be Recorded |
|---|---|---|
| Provider | OpenAI, Azure, local runtime | Defines calling conventions and semantics |
| Model ID | Embedding model name | Selects the encoder |
| Model revision | Version/deployment/release | Prevents aliases from changing silently |
| Output dimensions | 768, 1024, 1536 | Must match the schema |
| Tokenizer/encoding | Encoding corresponding to the model | Controls input length |
| Document input template | Prefix or task instruction | Affects document vectors |
| Query input template | Prefix or task instruction | Affects query vectors |
| Normalization | Raw or L2 normalized | Must be compatible with the metric |
| Preprocessing version | Clean text, language handling | Ensures consistent input |
| Chunker version | Splitter and overlap | Changes vector content |
| Index metric | Cosine, inner product, L2 | Defines the comparison operation |
| Profile version | Immutable configuration ID | Distinguishes migration generations |

The same model ID does not guarantee the same profile. A provider may allow selecting output dimensions; a model alias may be updated; an application may add a prefix for documents while forgetting the prefix for queries.

### Equal Dimensions Do Not Prove Compatibility

Two models can both produce 1,536-dimensional vectors yet use completely different embedding spaces. Vectors from model A and vectors from model B are not automatically comparable. A cosine calculation will still return a number, but that number carries no reliable relevance meaning.

Do not mix vectors from two models solely because they share the same dimension count. You must confirm they belong to the same embedding contract or a query/document encoder pair explicitly designed by the provider to be compatible.

## 3. Distinguishing Document Encoders and Query Encoders

Some systems use the same encoder for documents and queries. Some embedding models support asymmetric encoding: documents and queries have different task instructions or prefixes, yet are trained to produce vectors in the same space.

Therefore, query and document input strings do not have to be formatted identically. What is mandatory is that the encoder pair and preprocessing follow the model's specifications.

Illustrative example:

~~~text
Document input:
passage: The refund policy applies within 14 days...

Query input:
query: How long do I have to request a refund?
~~~

If a model is designed for two separate tasks, omitting the query prefix or using the passage prefix for both can degrade quality. Conversely, do not add prefixes if the model does not expect them.

Record the document input template and query input template separately. Whenever either changes, treat it as an embedding profile change that requires re-evaluation and potentially re-embedding.

## 4. Symptoms to Distinguish

### Explicit Errors When Writing Vectors

The provider returns a vector, but the `VectorStore` or database rejects it because the dimension count is wrong. For example, the index declares `vector(1536)`, while the model returns a 768-dimensional vector.

### Immediate Errors at Query Time

The query embedding has different dimensions from the vector column or collection. The error may surface when similarity search executes.

### Query Succeeds but Results Are Poor

This is harder to detect. Vector dimensions match, yet the query model differs from the document model, preprocessing changed, or the metric is wrong. No exception occurs, but `topK` results are no longer relevant.

### Only New or Only Old Documents Are Found

The index may contain vectors from two profiles. New documents are embedded with the new model, while old documents retain vectors from the old model. If queries use a single profile, one group of documents will suffer degraded quality or fail to match properly.

### One Environment Works, Another Fails

Staging and production may use different model aliases, dimensions, database schemas, extension versions, environment variables, or secrets/config maps. Compare the effective configuration after application startup, not just config files in the repository.

## 5. Reading Dimension Mismatch Errors

The error message usually reports two values:

- The actual dimension of the submitted vector.
- The dimension declared in the schema or index.

Example:

~~~text
expected 1536 dimensions, not 768
~~~

How to read it: the input data has 768 elements, whereas the column/index requires 1,536. This is a structural error, not a cosine threshold or `topK` issue.

Some backends may report the error as:

- Invalid vector size.
- Dimension mismatch.
- Vector length does not match column type.
- Embedding dimension is incompatible with collection.
- Cannot insert vector with N dimensions into vector(M).

Log the operation name, model profile ID, expected dimensions, and actual dimensions. Do not log raw text or full vectors to diagnose this error.

### Do Not Fix by Zero-Padding

Do not pad a 768-dimensional vector to 1,536 dimensions by appending zeros. Nor should you arbitrarily truncate 1,536 dimensions down to 768. Such operations do not make two embedding spaces compatible.

Only use output dimension reduction if the model/provider officially supports a `dimensions` parameter or a projection pipeline that is intentionally designed, versioned, and evaluated. When output dimensions change, the schema/index and all vectors of the corresponding profile must be handled consistently.

## 6. Inspecting Model and Dimensions at Runtime

Do not look only at `application.yml` or environment files. Determine the effective configuration that the running instance is actually using.

Collect the following information from runtime:

- Provider and endpoint/region.
- Model ID and revision/deployment.
- Configured output dimensions.
- Query/document input template version.
- Preprocessing and normalization version.
- Index/collection being queried.
- Index dimensions and distance metric.
- Application build/config version.
- Instance/pod handling the request.

If using a model alias, determine whether that alias pins a revision or can point to a different model over time. If the provider does not expose a fixed revision, record the model alias, deployment, region, and verification timestamp.

### Checking an Actual Vector

Create a synthetic input and invoke the active `EmbeddingModel`. Verify:

1. Vector is not null.
2. Vector is not empty.
3. Element count equals expected dimensions.
4. Every element is a finite number, not `NaN` or `Infinity`.
5. The norm has a reasonable value and is non-zero unless the profile permits zero vectors.
6. Output dimensions do not change across requests using the same profile.

Example application-defined validator:

~~~java
public final class EmbeddingVectorValidator {

    public static void validate(
            float[] vector,
            int expectedDimensions) {

        if (vector == null || vector.length == 0) {
            throw new IllegalStateException(
                "Embedding vector is empty"
            );
        }

        if (vector.length != expectedDimensions) {
            throw new IllegalStateException(
                "Embedding dimension mismatch: expected "
                    + expectedDimensions
                    + ", actual "
                    + vector.length
            );
        }

        for (float value : vector) {
            if (!Float.isFinite(value)) {
                throw new IllegalStateException(
                    "Embedding contains a non-finite value"
                );
            }
        }
    }

    private EmbeddingVectorValidator() {}
}
~~~

The validator logs only expected/actual dimensions, not the vector or input content. In production implementations, convert exceptions into safe error codes before logging.

## 7. Verifying Compatibility Between Ingestion and Query Profiles

Compare the profile used during document ingestion with the profile used when generating query embeddings. Do not compare only model names.

Example application-managed manifest:

~~~yaml
embeddingProfile:
  id: knowledge-embedding-v3
  provider: provider-a
  model: embedding-model-x
  revision: pinned-revision-2026-01
  dimensions: 1536
  normalization: l2
  documentTemplateVersion: passage-v2
  queryTemplateVersion: query-v2
  preprocessingVersion: text-clean-v4
  chunkerVersion: semantic-chunker-v3
vectorIndex:
  name: knowledge_v3
  dimensions: 1536
  distanceMetric: cosine
  operatorClass: vector_cosine_ops
  algorithm: hnsw
  embeddingProfileId: knowledge-embedding-v3
~~~

This is an illustrative application-defined schema, not a standard Spring AI YAML configuration. The purpose is to create an inspectable manifest stored alongside the index.

A compatibility check can compare the required fields:

~~~java
public record EmbeddingProfile(
    String id,
    String provider,
    String model,
    String revision,
    int dimensions,
    String normalization,
    String documentTemplateVersion,
    String queryTemplateVersion,
    String preprocessingVersion,
    String chunkerVersion
) {}

public void assertCompatible(
        EmbeddingProfile ingestion,
        EmbeddingProfile query) {

    if (!ingestion.id().equals(query.id())
            || !ingestion.provider().equals(query.provider())
            || !ingestion.model().equals(query.model())
            || !ingestion.revision().equals(query.revision())
            || ingestion.dimensions() != query.dimensions()
            || !ingestion.normalization().equals(query.normalization())
            || !ingestion.documentTemplateVersion()
                .equals(query.documentTemplateVersion())
            || !ingestion.queryTemplateVersion()
                .equals(query.queryTemplateVersion())
            || !ingestion.preprocessingVersion()
                .equals(query.preprocessingVersion())
            ) {
        throw new IllegalStateException(
            "Embedding profiles are incompatible"
        );
    }
}
~~~

This snippet is a simple example for systems using the same encoder. For asymmetric models, replace the document/query template equality check with a contract that explicitly declares valid encoder pairs. `chunkerVersion` may differ if the index holds multiple document generations, but must be tracked and evaluated separately; it does not automatically make the vector space incompatible.

Metrics and index targets belong to the vector index configuration, not encoder attributes. Separately verify that the vector index has the right dimensions, right profile ID, compatible metric/operator class, and appropriate index algorithm.

The index check can be expressed separately:

~~~java
public record VectorIndexProfile(
    String name,
    String embeddingProfileId,
    int dimensions,
    String distanceMetric,
    String operatorClass,
    String algorithm
) {}

public void assertIndexCompatible(
        EmbeddingProfile embedding,
        VectorIndexProfile index) {

    if (!embedding.id().equals(index.embeddingProfileId())
            || embedding.dimensions() != index.dimensions()) {
        throw new IllegalStateException(
            "Vector index does not match embedding profile"
        );
    }
}
~~~

Checking the operator class and algorithm requires backend-specific adapters. For pgvector, cross-check the metric against the corresponding operator class; do not apply pgvector operator class names to other backends.

## 8. Checking Spring AI Configuration

Spring AI uses `EmbeddingModel` to generate vectors and `VectorStore` to store/retrieve `Document` instances. Depending on the implementation, `VectorStore` may receive an `EmbeddingModel` in its configuration and automatically generate embeddings during `add` or similarity search.

Points to verify:

- Which `EmbeddingModel` is injected into `VectorStore`?
- Does the ingestion path call that exact model?
- Does the query path use the same profile or a compatible query encoder?
- Is there any custom service calling `EmbeddingModel` outside `VectorStore`?
- Is anything generating embeddings once and then having `VectorStore` embed them a second time?
- Which index/collection is `VectorStore` pointing to?
- Where are dimensions and metric configured?

### A Unified Path

When using `VectorStore` to manage embeddings:

~~~java
vectorStore.add(documents);

List<Document> matches =
    vectorStore.similaritySearch(searchRequest);
~~~

In this setup, verify that `VectorStore` is constructed with the right `EmbeddingModel` and index. Do not swap `EmbeddingModel` in a bean while keeping an old collection containing a different vector profile.

If the application generates query vectors itself and calls the search backend directly, verify that the query encoder and document encoder share the same contract. Do not assume `similaritySearch` behaves identically across all adapters; verify the implementation in use.

### Keeping the Profile in One Controlled Place

Avoid scattering model names and dimensions across multiple services. Create a single profile configuration shared by ingestion, query, migration, and diagnostics. When the profile changes, update the version or ID explicitly.

## 9. Checking the Vector Store Schema and Dimensions

The schema must reflect the dimensions of the active embedding profile. If the model produces 1,536-dimensional vectors, the column or collection must support that exact dimension count.

With PostgreSQL and pgvector, you can declare the column:

~~~sql
CREATE TABLE knowledge_chunk_v3 (
    id           text PRIMARY KEY,
    tenant_id    text NOT NULL,
    document_id  text NOT NULL,
    profile_id   text NOT NULL,
    content_hash text NOT NULL,
    embedding    vector(1536) NOT NULL
);
~~~

The number 1,536 is only an example. Always take dimensions from the verified model profile.

You can inspect the column type:

~~~sql
SELECT
    table_schema,
    table_name,
    column_name,
    format_type(a.atttypid, a.atttypmod) AS data_type
FROM information_schema.columns c
JOIN pg_class t
  ON t.relname = c.table_name
JOIN pg_namespace n
  ON n.oid = t.relnamespace
 AND n.nspname = c.table_schema
JOIN pg_attribute a
  ON a.attrelid = t.oid
 AND a.attname = c.column_name
 AND a.attnum > 0
 AND NOT a.attisdropped
WHERE c.table_name = 'knowledge_chunk_v3'
  AND c.column_name = 'embedding';
~~~

In databases with multiple schemas or identically named tables, add schema and relation identity predicates to query the right column. You can use `psql` to inspect the schema directly.

### Checking the Extension Version

~~~sql
SELECT extversion
FROM pg_extension
WHERE extname = 'vector';
~~~

The pgvector version can affect indexing capabilities, dimension limits, and supported features. Verify against the actual backend version rather than relying on your local environment.

## 10. Checking the Distance Metric and Operator Class

The vector store must use a metric aligned with the embedding profile and index operator class.

For pgvector, common operators are:

| Operator | Measurement | Meaning |
|---|---|---|
| `<=>` | Cosine distance | Cosine distance |
| `<->` | L2 distance | Euclidean distance |
| `<#>` | Negative inner product | Returns negative inner product to support ascending sorting |

Corresponding HNSW operator classes are typically:

| Metric | Operator class |
|---|---|
| Cosine | `vector_cosine_ops` |
| L2 | `vector_l2_ops` |
| Inner product | `vector_ip_ops` |

Example cosine index:

~~~sql
CREATE INDEX knowledge_chunk_v3_embedding_hnsw
ON knowledge_chunk_v3
USING hnsw (embedding vector_cosine_ops);
~~~

If queries use cosine while the index was created with an operator class for L2 or inner product, queries may fail to utilize the index as expected or use an unsuitable search plan. Inspect the actual SQL emitted by the adapter and the query plan.

Do not pick a metric just because it is popular. Use the metric recommended by the model/provider and benchmark on a labeled query set. For L2-normalized vectors, cosine similarity and inner product have a simpler mathematical relationship; however, you must verify that normalization is actually applied consistently.

### Inspecting Current Indexes

~~~sql
SELECT
    schemaname,
    tablename,
    indexname,
    indexdef
FROM pg_indexes
WHERE tablename = 'knowledge_chunk_v3';
~~~

Check the operator class in `indexdef`, and inspect the query plan using `EXPLAIN (ANALYZE, BUFFERS)` on a suitable test query. Do not run heavy analytical queries on production during peak hours without assessing impact.

## 11. Checking Normalization and Vector Distribution

Some embedding pipelines normalize vectors to unit length; others keep raw outputs. If ingestion and query handle this differently, ranking can shift.

The norm can be computed as:

\[
\|v\|_2 = \sqrt{\sum_{i=1}^{d} v_i^2}
\]

For L2-normalized vectors, the norm is approximately 1. Floating-point precision may cause values to differ slightly.

Check on a sample set:

- Average, minimum, and maximum norm.
- Rate of zero or near-zero vectors.
- `NaN`/`Infinity` values.
- Actual dimensions.
- Vector ratio by profile ID.
- Distribution by ingestion timestamp.

There is no need to log full vectors. Log only summary statistics and profile references.

If the model already returns normalized vectors, do not normalize a second time in an unintended way. If the model does not require normalization, do not add it merely because the metric is cosine without verifying adapter behavior.

## 12. Checking Preprocessing and Chunking

Even with the right model and right dimensions, results can still be poor if the text fed into embedding changes.

Common discrepancies:

- Omitting document titles during ingestion but adding titles on the query path.
- Changing Unicode normalization or Vietnamese diacritic handling.
- Stripping tables, code, or special characters.
- Adding a prefix on one side but not the other.
- Switching tokenizers or token counting logic.
- Changing chunk size, overlap, or semantic splitter.
- Folding metadata into text during ingestion but not doing the same in the new pipeline.

Not every preprocessing change forces a model or schema dimension change, but it can shift vector distributions and alter retrieval quality. Version these settings and evaluate on benchmarks before rollout.

### Example Verification of Normalized Input

Create a synthetic fixture with identical content and run it through both document preprocessing and query preprocessing. Compare the transformation steps without logging real content. If the model requires different prefixes, tests must assert the right prefix for each task.

## 13. Checking Model Aliases and Configuration Across Environments

Some systems use alias names instead of fixed revisions. An alias may point to a different deployment or model revision after a configuration change.

Check:

- Runtime environment variables and secrets.
- Pod ConfigMap/Secret versions.
- Provider endpoint and region.
- Model deployment name.
- Output dimension parameter.
- Model version returned by the provider if available.
- Active Spring profile.
- Which bean is actually injected into `VectorStore`.
- Whether old instances are still running after deployment.

If only some pods fail, compare the effective profile fingerprint across instances. A rolling deployment can leave some pods using a new model while the index still holds old vectors.

Do not print API keys or full environment variables to logs during investigation. Display only allowlisted profile fields with secrets stripped.

## 14. Creating a Profile Fingerprint and Index Metadata

To detect mixed-profile indexes, attach the profile ID/version to each chunk's metadata or store it in the index manifest.

Example metadata:

~~~json
{
  "embedding_profile_id": "knowledge-embedding-v3",
  "embedding_dimensions": 1536,
  "embedding_model": "embedding-model-x",
  "embedding_revision": "pinned-revision-2026-01",
  "preprocessing_version": "text-clean-v4",
  "chunker_version": "semantic-chunker-v3",
  "source_version": "policy-2026-04"
}
~~~

This metadata does not replace schema validation. It aids tracing and detects data belonging to another profile.

A fingerprint can be derived from canonicalized profile fields. Do not use `Object.hashCode()` as a durable fingerprint because its output is not a storage contract across runtimes/versions. Use canonical serialization and an application-defined cryptographic hash.

Each index should have a manifest describing:

- Index/collection ID.
- Embedding profile ID and fingerprint.
- Dimensions.
- Distance metric and operator class.
- Vector index algorithm.
- Metadata schema version.
- Creation date and migration status.
- Corpus snapshot or ingestion generation.

## 15. Quick Diagnostic Tree

~~~mermaid
flowchart TD
    A["RAG search fails or returns poor results"] --> B{"Dimension error?"}
    B -->|Yes| C["Compare actual vector dimensions with schema"]
    C --> D{"Mismatch?"}
    D -->|Yes| E["Identify wrong profile and re-embed/migrate"]
    D -->|No| F["Check adapter, payload, and actual schema"]
    B -->|No| G{"Query runs but recall dropped?"}
    G -->|Yes| H["Compare model/revision/preprocessing"]
    H --> I["Check metric, normalization, mixed profiles"]
    G -->|No| J["Check target index, filters, query plan"]
    E --> K["Canary, verify, and cutover"]
    I --> K
    J --> K
~~~

The inspection order avoids changing multiple variables simultaneously. Start from concrete error evidence, then verify semantic compatibility and quality.

## 16. Runbook: Handling Dimension Mismatches

When you see a dimension error:

1. Stop or pause the ingestion job writing vectors with the wrong profile.
2. Record the expected dimensions from the schema/index.
3. Call the active runtime `EmbeddingModel` and measure actual dimensions using synthetic input.
4. Check the model, revision, output dimension parameter, and provider endpoint.
5. Check which pods/instances are using a different configuration.
6. Determine whether wrong vectors have already been written to the index.
7. If not yet written, fix the profile or schema per the approved plan.
8. If partially written, isolate that generation and list affected chunks/documents.
9. Re-embed from source text using a unified profile.
10. Upsert into a compatible index generation.
11. Run dimension checks and retrieval canaries.
12. Resume ingestion only after preflight profile/schema checks pass.

Do not alter column dimensions directly on a live serving index without a migration plan. Schema changes can impact indexes, query plans, adapters, and running instances.

## 17. Runbook: Dimensions Match but Retrieval Quality Drops

If requests succeed but results are wrong:

1. Compare model provider/model ID/revision between ingestion and query.
2. Compare the output dimension parameter.
3. Inspect document/query input templates.
4. Inspect normalization and preprocessing.
5. Check whether the index holds vectors from multiple profiles.
6. Verify the distance metric and operator class.
7. Verify the query threshold and score interpretation.
8. Check `topK`, metadata filters, and tenant scope.
9. Run benchmark queries with gold evidence on an index snapshot.
10. Compare Recall@k, nDCG, empty retrieval rate, and latency.
11. If profiles are incompatible, create a new index and re-embed.
12. If profiles are valid, continue investigating chunking, filters, and retrieval strategy.

Do not rush to increase `topK` or lower thresholds to mask a model mismatch. Doing so can increase noise and cost without fixing an incompatible embedding space.

## 18. Do Not Patch Old Vectors with Arbitrary Transformations

You cannot reliably reconstruct a new embedding from an old vector without an official transformation supported by the model/provider. Old vectors have already lost text information and live in a different space.

When switching to an incompatible model or profile:

- Retrieve the source document/chunk text.
- Run preprocessing and chunking per the target profile.
- Generate new vectors.
- Store vectors in a new index or separate generation.
- Verify metadata, tenant, and ACLs.
- Evaluate retrieval before cutover.

If source text is no longer available, do not pretend to convert old vectors via padding, truncation, or random projection. Flag documents missing source text and handle them through a data recovery process.

## 19. Safe Migration to a New Embedding Profile

You should not swap the model at runtime and continue writing into the old index. Creating a new index generation preserves rollback capability and comparison.

Reference workflow:

1. Select the new embedding profile and record the manifest.
2. Create a new collection/table/index with the right dimensions and metric.
3. Verify the adapter can insert and query synthetic vectors.
4. Capture a corpus/source snapshot or identify the data generation.
5. Re-embed in batches with checkpointing and idempotency.
6. Write profile metadata for every chunk.
7. Preserve tenant ID, ACL, document version, and source references.
8. Verify chunk count, dimensions, and profile distribution.
9. Run offline benchmarks on the new index.
10. Run shadow queries or canary traffic.
11. Compare quality, latency, cost, and errors.
12. Switch routing/alias to the new index once criteria are met.
13. Retain the old index during the approved rollback window.
14. Delete the old index after the retention period expires and cutover is verified.

~~~mermaid
flowchart LR
    A["Current index v1"] --> B["Serve production"]
    A --> C["Read source snapshot"]
    C --> D["Re-embed with profile v2"]
    D --> E["Build index v2"]
    E --> F["Validate dimensions and retrieval"]
    F --> G["Shadow / canary"]
    G --> H["Switch alias or routing"]
    H --> I["Monitor and retain rollback window"]
    I --> J["Retire v1 after approval"]
~~~

If dual-write is needed during migration, explicitly track which index generation receives data and ensure retries are idempotent. Never allow a document update to be written to only one index without reconciliation.

## 20. Consistency Checks After Re-Embedding

After building the new index, compare:

| Check | Passing Condition |
|---|---|
| Chunk count | Matches snapshot and exclusion rules |
| Dimension | Every vector matches profile dimensions |
| Finite values | No `NaN`/`Infinity` |
| Profile metadata | No unexpected profiles present |
| Tenant/ACL metadata | Preserved and matches authoritative source |
| Document version | No unintended mixing of old/new versions |
| Duplicate IDs | No duplicates outside policy |
| Index readiness | Backend confirms index is active |
| Retrieval canary | Expected evidence is retrieved |
| Query metric | Correct metric/operator class |

Counting rows alone is not enough. Row counts can match while some vectors were generated from the wrong model or tenant metadata was misassigned.

## 21. Canary Testing for an Embedding Profile

Create a small set of query-document pairs with clear expected matches using synthetic or authorized data.

Example:

| Query | Expected Document |
|---|---|
| How long is the refund period? | Policy specifying the refund period |
| How do I change the shipping address? | Address update procedure |
| Does the warranty cover accessories? | Accessory warranty terms |
| Contract code AB-2048 | Document containing code AB-2048 |

Verify:

- Query and document encoders follow the right profile.
- Vector dimensions and norm.
- `topK` contains the gold document.
- Distance scores fall within the expected distribution.
- Metadata filters and tenant scope are accurate.
- Results are consistent across instances.

Do not use one fixed similarity threshold across all models and metrics. Recalibrate thresholds on benchmarks for the new profile.

## 22. Checking Scores and Thresholds After Changing Metrics

Scores from cosine distance, L2 distance, and inner product do not share the same scale or better/worse direction. An application may check `score > threshold`, while the adapter returns a distance where smaller values mean closer matches.

Verify:

- Whether the adapter returns similarity or distance.
- Whether score values are transformed before being returned.
- Whether higher-is-better or lower-is-better applies.
- Whether the threshold is applied before or after reranking.
- Whether the backend metric matches the application configuration.

Do not copy thresholds from an old model/index to a new profile without benchmarking. An unsuitable threshold can cause retrieval to return empty results even when vectors and indexes work properly.

## 23. Checking the Index Algorithm and Query Plan

Vector indexes such as HNSW or IVFFlat have parameters affecting speed and recall. They cannot fix a model mismatch, but they can cause poor results if configured too low or if queries fail to use the index as expected.

For pgvector:

- HNSW has build-time parameters such as `m` and `ef_construction`; `hnsw.ef_search` affects search.
- IVFFlat has `lists` at build time and `probes` at query time.
- Operator class must match the metric.
- The query plan should be inspected to confirm whether the index is used.

Tune index algorithm parameters only after confirming the embedding contract and metric. If the model/profile is wrong, optimizing HNSW only makes the system search faster in an incompatible vector space.

## 24. Monitoring Embedding/Index Errors with Observability

Useful telemetry fields without logging content:

| Metric/Event | Purpose |
|---|---|
| `embedding_profile_id` | Identifies the active profile |
| `embedding_dimensions` | Verifies actual dimensions |
| `index_profile_id` | Verifies the index profile |
| `vector_store_name` | Identifies the backend/collection |
| `embedding_error_total` | Counts errors by error code |
| `dimension_mismatch_total` | Detects dimension mismatches |
| `embedding_latency` | Monitors provider latency |
| `vector_upsert_latency` | Monitors vector storage latency |
| `retrieval_latency` | Monitors query latency |
| `retrieval_empty_rate` | Detects queries returning no results |
| `retrieval_quality_score` | Tracks benchmark/canary quality |
| `reembedding_progress` | Tracks migration progress |
| `profile_mismatch_total` | Detects incompatible profiles |

Do not record raw questions, document text, or vector values in telemetry. Use request IDs, batch IDs, and profile IDs to correlate logs/traces. Do not use tenant IDs or document IDs as high-cardinality metric labels without controls.

## 25. Configuring Startup Verification Checks

You can fail fast if runtime dimensions do not match the index manifest. This avoids waiting until the first production request to discover the error.

Example application-defined interfaces:

~~~java
public interface EmbeddingProfileInspector {
    EmbeddingProfile activeProfile();
    int probeDimensions();
}

public interface VectorIndexInspector {
    String profileId();
    int dimensions();
    String distanceMetric();
    String operatorClass();
}

public void verifyAtStartup(
        EmbeddingProfileInspector embedding,
        VectorIndexInspector index,
        VectorIndexProfile expectedIndex) {

    EmbeddingProfile profile = embedding.activeProfile();

    if (embedding.probeDimensions() != profile.dimensions()) {
        throw new IllegalStateException(
            "Runtime embedding dimensions do not match profile"
        );
    }

    if (!expectedIndex.embeddingProfileId().equals(profile.id())
            || expectedIndex.dimensions() != profile.dimensions()
            || index.dimensions() != expectedIndex.dimensions()) {
        throw new IllegalStateException(
            "Embedding profile does not match vector index dimensions"
        );
    }

    if (!index.profileId().equals(profile.id())) {
        throw new IllegalStateException(
            "Embedding profile ID does not match vector index"
        );
    }

    if (!index.distanceMetric().equals(expectedIndex.distanceMetric())
            || !index.operatorClass().equals(expectedIndex.operatorClass())) {
        throw new IllegalStateException(
            "Vector index metric/operator class does not match manifest"
        );
    }
}
~~~

These inspectors are internal adapters to be implemented per provider and `VectorStore`. Probing should use synthetic input, not user data. In environments with multiple profiles or index generations, verify each route/alias rather than assuming a single index.

## 26. Symptom-Based Troubleshooting Table

| Symptom | Possible Cause | Verification Step |
|---|---|---|
| Insert reports expected N dimensions | Model output differs from schema | Probe actual dimensions, inspect column |
| Search reports dimension mismatch | Query encoder differs from index | Check query model/profile |
| Search succeeds but recall drops | Different model/revision or preprocessing | Compare profile fingerprints and benchmarks |
| Only new documents are found | Mixed profiles in index or partial re-embed | Group counts by profile ID |
| Abnormal ranking order | Wrong metric/operator class | Inspect `indexdef` and score semantics |
| Index is not used | Operator class/query mismatch | `EXPLAIN ANALYZE` and actual SQL |
| One pod fails, others work | Config drift | Compare runtime profiles per instance |
| Queries return empty after deploy | Wrong target index/alias or filter | Check routing, metadata, and canary |
| New model has same dimension but worse quality | Different embedding space | Compare model revisions and re-embed |
| Documents missing after migration | Wrong checkpoint or source snapshot | Reconcile chunk IDs and source versions |

## 27. Lab Exercise: Investigating and Recovering an Incompatible Index

Set up a test environment with a vector store and two simulated embedding profiles. Profile A uses 768 dimensions; profile B uses 1,024 dimensions. You may use real models in a test environment or mock embedding adapters, provided they enforce the exact contract.

1. Create index A with 768 dimensions and cosine metric.
2. Ingest a synthetic document set using profile A.
3. Record the profile A manifest and metadata on chunks.
4. Switch the query embedding to profile B while keeping index A.
5. Observe the dimension mismatch error or invalid results depending on the backend.
6. Restore query profile A and confirm the canary locates the documents.
7. Create profile C with the same 768 dimensions but a different model ID.
8. Demonstrate via benchmark that equal dimensions do not prove semantic compatibility.
9. Create a separate index C with the profile C manifest.
10. Re-embed source documents using profile C.
11. Verify counts, dimensions, finite values, tenant metadata, and source versions.
12. Run Recall@k/nDCG on the same query set.
13. Verify metric, operator class, and query plan.
14. Run shadow queries or a canary.
15. Switch routing to index C once criteria are met.
16. Keep index A during the rollback window.
17. Simulate a rollback and confirm query profile/index routing revert in sync.

The exercise succeeds when learners can pinpoint whether the fault lies in dimensions, model profile, or metric/index; explain why vectors of the same dimension can still be incompatible; and execute re-embedding/migration without mixing profiles or losing tenant metadata.

## 28. Pre-Release Checklist

- [ ] Embedding profile is versioned.
- [ ] Provider, model, revision, and output dimensions are recorded.
- [ ] Document encoder and query encoder form a compatible pair.
- [ ] Prefixes/task instructions are applied properly.
- [ ] Preprocessing, tokenizer, and chunker versions are recorded.
- [ ] Normalization policy is consistent.
- [ ] Runtime vector dimensions are verified.
- [ ] Vectors are not null, empty, `NaN`, or `Infinity`.
- [ ] Index schema dimensions match the profile.
- [ ] Distance metric and operator class are compatible.
- [ ] Score semantics and thresholds are confirmed.
- [ ] Index manifest includes profile ID/fingerprint.
- [ ] Vectors from incompatible models are never mixed.
- [ ] Ingestion and query use the right model/profile.
- [ ] Spring AI `VectorStore` is configured with the right `EmbeddingModel`.
- [ ] No unintended duplicate embedding occurs in the pipeline.
- [ ] Migration uses a new index generation whenever the profile changes.
- [ ] Re-embedding reads back source text and uses checkpoints.
- [ ] Tenant, ACL, document version, and metadata are preserved.
- [ ] Canary queries and retrieval benchmarks are in place.
- [ ] Query plans/index usage have been verified.
- [ ] Shadow/canary, rollback, and old-index retention windows exist.
- [ ] Observability records only profile, dimensions, and error codes; never content/vectors.
- [ ] Startup compatibility checks and regression tests exist.

When diagnosing embedding errors, check dimensions first because it is a structural error that is easy to confirm. If dimensions match yet quality degrades, compare the full embedding profile, preprocessing, metric, and index metadata. In SPRING_AI_RAG, use only vectors sharing the same contract or compatible encoder pair within one index generation. When changing models or dimensions, create a new index, re-embed from source, and validate with a canary before switching traffic.

## 29. References

- Spring AI Reference — Embeddings: https://docs.spring.io/spring-ai/reference/api/embeddings.html
- Spring AI Reference — Vector Databases: https://docs.spring.io/spring-ai/reference/api/vectordbs.html
- pgvector — Vector similarity search: https://github.com/pgvector/pgvector
- PostgreSQL Documentation — Information Schema: https://www.postgresql.org/docs/current/information-schema.html
- PostgreSQL Documentation — EXPLAIN: https://www.postgresql.org/docs/current/using-explain.html
