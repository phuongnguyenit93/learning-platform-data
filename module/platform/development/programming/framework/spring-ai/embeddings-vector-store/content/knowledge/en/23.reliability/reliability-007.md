# Establishing a Diagnostic Workflow for Dimension Mismatches, Schema Errors, and Empty Results

A Spring AI application can start cleanly yet still fail vector writes, return zero `Document` items on queries, or return plausible-looking results with wrong content. Three common root cause groups are incompatible vector dimensions, schemas/collections mismatched against application configuration, and queries filtering out everything due to data, filters, or similarity thresholds.

Accurate diagnosis requires separating three layers: **generated embeddings**, **structure and data stored in `VectorStore`**, and **query conditions**. Inspecting controller-layer exceptions alone is rarely enough. The exact same symptom can stem from a changed model, the application connecting to the wrong database, an empty collection, wrong metadata filter types, or an overly high similarity threshold.

This article builds a runbook applicable to Spring AI with PgVector, Chroma, Qdrant, Milvus, and other `VectorStore` backends. The workflow prioritizes gathering evidence, non-destructive checks, isolating each query condition, and altering schemas only once a data migration plan is ready.

## 1. Recognizing the Three Failure Groups

| Failure Group | Common Symptoms | Layer to Inspect First |
|---|---|---|
| Dimension mismatch | Write/query rejected, vector dimension or vector length errors | `EmbeddingModel` and index/table/collection dimensions |
| Schema error | Missing table/collection, missing columns, wrong database/schema, extension or field mapping errors | Connection, actual schema, and `VectorStore` configuration |
| Empty results | API returns an empty list with no application error | Ingested data, collection/namespace, filters, `topK`, and threshold |

Distinguish **technical failures** from **valid results with no matching data**. For example, a filter matching zero `Document` items can return an empty list without throwing an exception. Conversely, a succeeding query does not prove the embedding space is right: two different models sharing the same dimension can generate incompatible vectors that the database still accepts.

## 2. Foundational Rule: Three Things Must Align

For meaningful retrieval, three components must align:

1. **Width/dimension:** the number of elements produced by the model must match the vector field or index.
2. **Embedding space:** document vectors and query vectors must be produced in the same representation space—typically the same model and configuration.
3. **Query side:** query embeddings must use the corresponding model, task type, and preprocessing used for stored vectors.

Dimensions check length only. They do not prove two vectors share the same semantics. If one model produces 768-dimensional vectors and another also produces 768-dimensional vectors, the database may accept both; search results mixing two embedding spaces can still be meaningless.

Some embedding providers also distinguish encoding for documents versus queries, such as separate input types or task types. In those cases, configure each side per provider documentation. Never change the model or embedding mode on the query path while existing data remains embedded with a different configuration.

### 2.1. Recording the Embedding Fingerprint

For each ingestion batch, store technical metadata for traceability:

| Attribute | Example | Purpose |
|---|---|---|
| provider | `openai`, `ollama`, `mistral` | Identify the provider |
| model | `text-embedding-model-A` | Identify the model |
| model revision | version or deployment ID | Detect model updates |
| dimension | `768`, `1024`, `1536` | Compare against index |
| task/input type | `document`, `query` | Verify embedding mode |
| preprocessing version | `chunk-normalization-v2` | Detect preprocessing changes |
| corpus version | `knowledge-2026-11` | Identify the ingested dataset |

Store these values in the ingestion manifest, deployment configuration, or governance metadata. You do not necessarily have to embed all of them into every chunk's metadata if that inflates size and cost; what matters is reliably identifying the exact model and pipeline that produced the data.

## 3. Gathering Evidence Before Making Changes

When an error occurs, first record configuration and timestamps. Never drop tables, delete collections, alter dimensions, or re-ingest the entire corpus as a first step.

### 3.1. Application Details

Collect:

- Spring AI BOM and `VectorStore` starter version.
- Active provider: PgVector, Chroma, Qdrant, Milvus, or another provider.
- `EmbeddingModel` provider, model ID, and dimension configuration.
- Database, schema, table, collection, namespace, or tenant name.
- `initialize-schema`, `dimensions`, table/collection name, and metadata field properties.
- Actual `SearchRequest`: query, `topK`, threshold, and filters.
- Most recent ingestion timestamp and job outcome.
- Controlled request ID, batch ID, or trace ID for log correlation.

### 3.2. Evidence from VectorStore

Record:

- Actual table or collection accessed by the application.
- Written `Document` count and current stored `Document` count.
- Declared dimension on the vector field/index.
- Actual dimension of a sample vector if the backend permits reading it.
- Names and types of content, metadata, embedding, and ID fields.
- Configured index and similarity metric.
- Active tenant/database/namespace/partition.
- Result counts before and after applying filters.

### 3.3. Evidence from the Embedding Provider

Using a diagnostic string containing no sensitive data, invoke the exact `EmbeddingModel` injected into `VectorStore` and record:

- Vector dimension.
- Actual model/provider.
- Any timeout, rate limit, or fallback model errors.
- Whether document and query paths share the same embedding space configuration.

Do not log raw queries, customer documents, API keys, or full vectors in production logs. Use approved synthetic test data whenever comparing vectors.

## 4. Overall Diagnostic Workflow

Follow this sequence so each step eliminates one class of root causes:

~~~text
Start from failing request or batch
             |
             v
Confirm endpoint and target store
             |
             v
Check embedding model + dimension
             |
             v
Check schema / collection / namespace
             |
             v
Check count of written data
             |
             v
Run minimal search:
no filter, low threshold, topK > 0
             |
       +-----+------+
       |            |
  Has results     Empty
       |            |
       v            v
Add filters      Check ingestion,
one by one       target, and embedding
       |            |
       v            v
Check            Try direct backend
threshold        query and query embedding
       |            |
       +-----+------+
             |
             v
Verify metric, ranking, and results
             |
             v
Choose remediation with a migration plan
~~~

If writes fail, prioritize dimension and schema checks first. If writes succeed but search returns empty, do not assume the schema is wrong; check target, counts, filters, and thresholds.

## 5. Diagnosing Dimension Mismatches

### 5.1. Symptoms

Common symptoms:

- Database reports vector dimension differs from column/index.
- Provider rejects writes due to wrong element count.
- A batch is rejected even though earlier `Document` items wrote successfully.
- A collection/index recently switched embedding models.
- Query embedding has a different dimension than document embeddings.
- Application runs after deployment, then queries start failing due to a new model or setting.

Exact error messages vary by backend. Do not write exception handling logic matching fixed error message strings; classify by operation, provider error code, and root cause.

### 5.2. Measuring Dimension from EmbeddingModel

Example with Spring AI:

~~~java
import org.springframework.ai.embedding.EmbeddingModel;
import org.springframework.stereotype.Component;

@Component
public class EmbeddingDiagnostics {

    private final EmbeddingModel embeddingModel;

    public EmbeddingDiagnostics(EmbeddingModel embeddingModel) {
        this.embeddingModel = embeddingModel;
    }

    public int measureDimension() {
        float[] vector = embeddingModel.embed(
            "Diagnostic dimension check string without sensitive data."
        );

        if (vector == null || vector.length == 0) {
            throw new IllegalStateException(
                "EmbeddingModel returned an empty vector"
            );
        }

        return vector.length;
    }
}
~~~

Run this check using the exact bean, profile, credentials, and model deployment used by the production service. A script run on a local laptop with a different model does not prove the live application uses the right dimension.

If the provider uses multiple deployments or aliases, log the actual model/deployment ID. An alias can be repointed to a different model revision without any code change.

### 5.3. Comparing Document and Query Embeddings

Under the same configuration, measure dimensions for both input types:

~~~java
float[] documentVector = embeddingModel.embed(
    "Sample content used to check document embedding."
);

float[] queryVector = embeddingModel.embed(
    "Sample question used to check query embedding."
);

if (documentVector.length != queryVector.length) {
    throw new IllegalStateException(
        "Document and query embedding dimensions differ"
    );
}
~~~

This check verifies length only when both calls share the same `EmbeddingModel`. If the system uses two separate models or adapters for documents and queries, inspect each bean and verify they occupy the same embedding space per provider documentation.

### 5.4. Comparing Against Store Dimensions

The model's dimension is not the existing index's dimension. Read both:

| Source | What to Determine |
|---|---|
| `EmbeddingModel` | Dimension produced at runtime |
| PgVector column | `vector(n)` or unconstrained `vector` type |
| Chroma collection | Dimension established by the first vector |
| Qdrant collection | Vector size and distance metric of the named vector |
| Milvus collection | Vector field dimension and collection schema |
| Elasticsearch/OpenSearch | `dims` of the `dense_vector` mapping |
| Pinecone | Dimension declared on the index |

If the store already exists, never infer its dimension solely from the new `EmbeddingModel` config. Inspect the actual backend structure.

### 5.5. Same Dimension, Different Embedding Space

This case is dangerous because it usually throws no exception.

Example:

- Corpus was ingested with model A, 768 dimensions.
- After deployment, queries are embedded with model B, also 768 dimensions.
- The database accepts the query vector.
- Search returns top-k normally, but ranking becomes unreliable.

How to verify:

1. Check the ingestion batch manifest.
2. Check the runtime query model ID/revision.
3. Check task type or input mode.
4. Check preprocessing and normalization.
5. Run a standard query set with relevance labels.
6. Compare `Recall@k`, MRR, or nDCG before and after the change.

Never conclude embedding spaces are compatible merely because queries return `Document` items.

## 6. Diagnosing Schema Mismatches

Schema errors arise when the application targets the wrong database, schema, table, or collection, or when backend structure diverges from the mapping Spring AI expects.

### 6.1. Symptoms

- Table or collection does not exist.
- Missing ID, content, metadata, or embedding column.
- Incorrect embedding data type.
- Missing required extension or index.
- Spring AI fails to initialize `VectorStore`.
- Application starts, yet reads a different table from where ingestion wrote.
- Schema/table permission errors.
- Filters fail due to missing metadata fields or incompatible types.

### 6.2. Checking Configuration Against Actual Schema

Cross-check both sides:

| Application Configuration | Target to Verify |
|---|---|
| JDBC URL / database | Database the connection actually opens |
| `schema-name` | Schema containing the table |
| `table-name` | Vector table name |
| `content-field-name` | Text column |
| `metadata-field-name` | Metadata column |
| `embedding-field-name` | Vector column |
| tenant/database/collection | Exact data scope in the vector database |
| namespace/partition | Exact ingested namespace or partition |

Do not inspect only `application.yml`. Environment variables, profiles, secrets, and config servers can override file-based settings.

### 6.3. `initialize-schema` Is Not a Universal Schema-Repair Tool

Many Spring AI `VectorStore` implementations require explicitly enabling schema initialization. For instance, `PgVectorStore` does not initialize schemas by default unless `initialize-schema` is enabled.

Understand the distinction:

- Initialization can create missing objects according to current config.
- Initialization does not automatically migrate arbitrary legacy schemas to a new structure.
- Initialization does not fix wrong database URLs or wrong collection names.
- Initialization does not fix vector dimensions of existing data.
- If a table already exists with wrong column types, run a controlled migration.

Never enable table-dropping or `remove-existing-table` options merely to silence startup errors. A single flag can drop live data.

## 7. Diagnosing PgVector Schemas

PgVector is a common case in Spring AI because its schema lives in PostgreSQL and can be inspected via SQL.

### 7.1. Required Extensions

Current Spring AI PgVector documentation requires these PostgreSQL extensions:

~~~sql
CREATE EXTENSION IF NOT EXISTS vector;
CREATE EXTENSION IF NOT EXISTS hstore;
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
~~~

Creating extensions requires appropriate privileges. If a DBA manages the database, request extensions through administrative channels. Never grant superuser privileges to the application solely to bypass initialization failures.

### 7.2. Checking Database and `search_path`

~~~sql
SELECT
    current_database() AS database_name,
    current_schema() AS current_schema,
    current_user AS database_user;

SHOW search_path;
~~~

These results confirm which database, user, and schema the connection uses. An application can connect successfully yet land in a different database from the one holding ingested data.

### 7.3. Checking Extensions

~~~sql
SELECT extname, extversion
FROM pg_extension
WHERE extname IN ('vector', 'hstore', 'uuid-ossp')
ORDER BY extname;
~~~

If extensions are missing, verify privileges and PostgreSQL/pgvector versions before installing. Never run extension installation on the wrong database.

### 7.4. Checking Tables and Columns

~~~sql
SELECT table_schema, table_name
FROM information_schema.tables
WHERE table_name = 'vector_store'
ORDER BY table_schema;
~~~

Once you know the actual schema, inspect column types:

~~~sql
SELECT
    column_name,
    data_type,
    udt_name,
    is_nullable
FROM information_schema.columns
WHERE table_schema = 'public'
  AND table_name = 'vector_store'
ORDER BY ordinal_position;
~~~

With default `PgVectorStore`, Spring AI documentation shows `id`, `content`, `metadata`, and `embedding` columns. The `embedding` column typically uses type `vector` with dimensions declared at table creation. If the application uses custom schema/table/column names, cross-check against the corresponding properties.

Inspect full types, including vector dimensions, via PostgreSQL catalogs:

~~~sql
SELECT
    a.attname AS column_name,
    format_type(a.atttypid, a.atttypmod) AS column_type
FROM pg_attribute a
JOIN pg_class c ON c.oid = a.attrelid
JOIN pg_namespace n ON n.oid = c.relnamespace
WHERE n.nspname = 'public'
  AND c.relname = 'vector_store'
  AND a.attnum > 0
  AND NOT a.attisdropped
ORDER BY a.attnum;
~~~

Output can show `embedding` as `vector(1536)`, `vector(768)`, or unconstrained `vector`. Compare this against runtime dimensions and store configuration.

### 7.5. Checking Row Counts and Stored Dimensions

~~~sql
SELECT COUNT(*) AS document_count
FROM public.vector_store;

SELECT
    vector_dims(embedding) AS dimensions,
    COUNT(*) AS row_count
FROM public.vector_store
WHERE embedding IS NOT NULL
GROUP BY vector_dims(embedding)
ORDER BY dimensions;
~~~

The second query works when the `embedding` column stores vectors with queryable dimensions. If the column is declared `vector(n)`, stored data is already constrained to that width. If the column is unconstrained `vector`, inspecting actual rows becomes even more important.

### 7.6. Checking `PgVectorStore` Configuration

Common properties to cross-check:

| Property | Meaning |
|---|---|
| `spring.ai.vectorstore.pgvector.dimensions` | Dimension used when creating the vector column |
| `spring.ai.vectorstore.pgvector.initialize-schema` | Enables schema initialization |
| `spring.ai.vectorstore.pgvector.schema-name` | Schema containing the table |
| `spring.ai.vectorstore.pgvector.table-name` | Table name |
| `spring.ai.vectorstore.pgvector.content-field-name` | Content column |
| `spring.ai.vectorstore.pgvector.metadata-field-name` | Metadata column |
| `spring.ai.vectorstore.pgvector.embedding-field-name` | Vector column |
| `spring.ai.vectorstore.pgvector.schema-validation` | Validates schema/table names |

If `dimensions` is omitted, `PgVectorStore` may derive dimensions from `EmbeddingModel` during schema creation. Dimensions apply when creating the column; changing dimensions later requires a new table structure or migration. Schema validation is helpful when using custom schema/table names.

### 7.7. Testing a Direct Query

Use a sample vector matching the exact column dimension. The example below is strictly for a `vector(3)` test table:

~~~sql
SELECT
    id,
    embedding <=> '[0.1, 0.2, 0.3]'::vector AS cosine_distance
FROM public.vector_store
ORDER BY embedding <=> '[0.1, 0.2, 0.3]'::vector
LIMIT 5;
~~~

Do not run the `vector(3)` literal against a `vector(1536)` column. Substitute a real query embedding generated by the exact model and dimension. The goal is confirming PostgreSQL can read vectors, apply the operator, and return nearest neighbors.

## 8. Schemas of Other VectorStore Backends

Not every backend uses SQL tables. Inspect the provider's native object model.

| Backend | Items to Check |
|---|---|
| Chroma | Host, tenant, database, collection, collection dimension, metadata keys |
| Qdrant | Endpoint, collection, vector name, size, distance, payload schema, and filters |
| Milvus | Endpoint, database, collection, vector field, dimension, scalar fields, index, and load state |
| Elasticsearch/OpenSearch | Index name, mapping, `dense_vector` field, `dims`, similarity, and metadata mapping |
| Pinecone | Index name, dimension, metric, and namespace |
| Redis | Index name, vector field, dimension, algorithm, and key prefix |

Some stores lock dimensions from the first inserted vector; others declare dimensions upfront when creating the collection/index. Some providers validate dimensions before writing, while unconstrained types or settings may leave enforcement to the database. Always inspect existing backend structures rather than inferring from property names or starters.

With Qdrant, check whether the collection uses named vectors or a default vector and ensure requests specify the right vector name. With Milvus, confirm the collection is loaded and the schema's vector field has the right dimension. With Elasticsearch/OpenSearch, index mappings do not automatically change merely because application config changed.

## 9. Diagnosing Empty Results

If no exception occurs yet search returns an empty list, inspect layer by layer below.

### 9.1. Data Layer

- Did the ingestion batch complete?
- Were any `Document` items actually sent to `VectorStore`?
- Were any batches rejected or failed during retries?
- Did `Document` content become empty after parsing/chunking?
- Were IDs written to a different collection?
- Did any delete or cleanup run after ingestion?

Start with backend record counts. If count is 0, investigate ingestion before tuning queries.

### 9.2. Target Layer

Confirm queries hit the exact same:

- Database.
- Schema/table.
- Collection.
- Tenant.
- Namespace.
- Partition.
- Index alias.

A classic bug is the writer targeting collection A while the reader queries collection B. Both operations succeed, yet the reader always returns empty.

### 9.3. Filter Layer

Temporarily remove metadata filters in a controlled test. If results appear, add conditions back one at a time.

Example:

~~~java
SearchRequest baseline = SearchRequest.builder()
    .query(query)
    .topK(10)
    .similarityThreshold(0.0)
    .build();

List<Document> allCandidates =
    vectorStore.similaritySearch(baseline);
~~~

Then test a simple filter:

~~~java
SearchRequest filtered = SearchRequest.builder()
    .query(query)
    .topK(10)
    .similarityThreshold(0.0)
    .filterExpression("language == 'vi'")
    .build();

List<Document> filteredResults =
    vectorStore.similaritySearch(filtered);
~~~

If the baseline returns results while the filtered query returns none, check metadata keys, data types, values, casing, and how the provider translates portable filter expressions into native filters.

Never drop ACL or tenant filters in production to get results. Unfiltered baselines belong only in test data or authorized environments without exposing cross-tenant data.

### 9.4. Threshold and `topK` Layer

Spring AI `SearchRequest` exposes key parameters:

- `query`: search text.
- `topK`: maximum number of results.
- `similarityThreshold`: similarity cutoff.
- `filterExpression`: metadata predicate.

If the threshold is too high, every candidate can be filtered out. For diagnosis, lower the threshold to the minimum supported by the provider or use the store's accept-all setting. Then raise it incrementally while observing result counts.

Do not confuse distance with similarity. Some backends report smaller distances as better; the abstraction may convert them to similarity or apply thresholds using backend-specific rules. Check provider documentation to understand score polarity.

`topK` must be greater than 0. If `topK` is 0 or configured to an invalid value, results may be empty or the request may be rejected.

### 9.5. Embedding Space Layer

If the backend has data and unfiltered queries return results that are irrelevant, revisit the model fingerprint:

- Which model embedded the documents?
- Which model embedded the query?
- Did a model alias change after ingestion?
- Did task type or input mode change?
- Did preprocessing, normalization, or language change?
- Was the query truncated or poorly rewritten?

A mismatched embedding space rarely produces strictly zero results; it usually degrades ranking or returns unrelated chunks. Separate empty results caused by filters/data from quality degradation caused by model mismatches.

## 10. Isolating Filters and Metadata Condition by Condition

Metadata is a frequent source of empty results because a filter expression can be syntactically valid yet match zero records.

Suppose metadata was stored as:

~~~java
Map<String, Object> metadata = Map.of(
    "tenantId", "tenant-a",
    "language", "vi",
    "version", 3,
    "active", true
);
~~~

Filters must preserve exact types:

~~~text
tenantId == 'tenant-a'
language == 'vi'
version == 3
active == true
~~~

These values are not equivalent:

- String `"3"` and number `3`.
- Boolean `true` and string `"true"`.
- `tenant-a` and `TENANT-A` if the backend compares case-sensitively.
- `status = active` and `status = published`.

How to isolate:

1. Inspect actual metadata on a stored `Document`.
2. Test a filter with just one key.
3. Compare result counts.
4. Add the second condition.
5. Add the third condition.
6. Test `AND`/`OR` and `in` operators.
7. Check `null` or missing keys.

If filters are constructed from client inputs, validate keys and values against an allowlist. Never concatenate raw filter strings from untrusted requests.

## 11. Checking Similarity Metrics and Indexes

When data exists and queries return results with poor ranking, verify:

- Configured metric: cosine, dot product, or Euclidean.
- Index created with the matching operator/metric.
- Whether vectors are normalized as expected.
- Whether the embedding model changed.
- Whether candidate `topK` is wide enough.
- Whether metadata filters narrow the candidate pool too aggressively.

With PgVector, index operators and operator classes must match the distance metric. For example, cosine distance uses the corresponding cosine operator class. A mismatched index usually degrades performance rather than returning empty results; do not conclude the schema is broken solely because the query plan uses a sequential scan.

To diagnose, run a direct query against the database with a correctly dimensioned vector and compare:

- Are rows returned?
- Do distances fall within a plausible range?
- Do any filters exclude results?
- Does the query plan use the index?
- What are candidate counts before and after filtering?

If direct queries succeed while Spring AI returns empty, compare the SQL/requests generated by the provider, threshold conversions, and metadata filter mappings.

## 12. Baseline `SearchRequest` Template

A diagnostic baseline should be simple and observable:

~~~java
SearchRequest request = SearchRequest.builder()
    .query("Approved diagnostic test query")
    .topK(10)
    .similarityThreshold(0.0)
    .build();

List<Document> results = vectorStore.similaritySearch(request);

if (results.isEmpty()) {
    // Record empty-result metric and check target/data/filters.
}
~~~

This baseline omits metadata filters and sets a low threshold. Use it only in environments or test corpora permitted by access controls. Once results appear, reintroduce filters and thresholds step by step to pinpoint what causes emptiness.

Do not log full `Document` contents. Logging counts, operations, target aliases, query IDs, thresholds, and filter states suffices for most initial investigations.

## 13. Reconciling Ingestion and Retrieval Counts

Create a reconciliation table for each batch:

| Metric | Source | Question |
|---|---|---|
| `source_count` | Reader | How many input sources exist? |
| `parsed_document_count` | Parser | How many `Document` objects were produced? |
| `chunk_count` | Chunker | How many chunks were produced? |
| `embedding_success_count` | `EmbeddingModel` | How many chunks were embedded? |
| `vector_write_success_count` | `VectorStore` | How many vectors wrote successfully? |
| `vector_write_failure_count` | `VectorStore` | How many vectors were rejected? |
| `backend_row_count` | Backend | How many records currently exist? |
| `retrieval_candidate_count` | Search | How many candidates exist pre-filter/threshold if backend exposes it? |
| `retrieval_result_count` | Search | How many final `Document` items returned? |

Numbers need not be equal: one source yields many chunks, policy may drop some chunks, and some stores use upsert semantics. Every discrepancy, however, must be explainable.

If `vector_write_success_count` is greater than 0 while `backend_row_count` is 0, check target and transaction/commits. If `backend_row_count` is greater than 0 while `retrieval_result_count` is 0, check query path, filters, and thresholds.

## 14. Observing Errors with Logs, Metrics, and Traces

Spring AI provides instrumentation for `VectorStore` operations; metrics can distinguish `add`, `upsert`, `delete`, and `query` alongside providers such as pgvector, Chroma, Qdrant, or Milvus.

Track:

| Metric/Log Field | Meaning |
|---|---|
| `db.system` | Actual provider |
| `db.operation.name` | `add`, `upsert`, `delete`, or `query` |
| `db.collection.name` | Collection/table in traces |
| `db.vector.dimension_count` | Vector dimension when provided by instrumentation |
| operation latency | Duration of each operation |
| error category | Dimension mismatch, schema error, timeout, auth, or filter |
| result count | Returned `Document` count |
| model alias/revision | Model used at runtime |
| ingestion batch ID | Links writes to source batches |

Never put raw queries, high-volume document IDs, unbounded tenant IDs, or embedding payloads into metric labels. Use low-cardinality tags for provider, operation, and outcome; use controlled traces/logs for request details.

When investigating a failure:

1. Locate logs by request ID or trace ID.
2. Inspect embedding and vector query spans.
3. Confirm provider and collection/table.
4. Check latency, retries, and exception category.
5. Compare with metrics from the same time window.
6. Record results of the baseline search and each added filter.

## 15. Remediation When Dimensions Have Changed

If a new model has a different dimension, you cannot simply update a property and keep writing into an old fixed-width table/collection.

A safe migration typically includes:

1. Record the old model, old dimension, and data counts.
2. Create a new table/collection/index with the new dimension.
3. Configure the new `EmbeddingModel` and verify vector width.
4. Re-embed from source material; never reuse old vectors to approximate new vectors.
5. Write data to the new target in checkpointed batches.
6. Compare counts, metadata, and relevance evaluation.
7. Run shadow or canary retrieval.
8. Switch read/write routing to the new target.
9. Retain the old target during a defined rollback window.
10. Delete the old target only after approval and verified backups/retention.

With PgVector, the lower-risk path is usually creating a new table such as `vector_store_v2` rather than dropping the live serving table. With Chroma/Qdrant/Milvus, create a new collection for the new dimension/model and backfill. Clearly configure the new target name in the application.

Never mix vectors from two embedding spaces into the same collection just because they share the same dimension.

## 16. Remediation When Schemas Do Not Match

Pick the remediation matching the root cause:

| Cause | Remediation |
|---|---|
| Wrong database URL | Fix profile/secret/config mapping and verify target |
| Wrong schema/table | Fix property or provision the proper object |
| Missing extension | Request DBA to install required extensions |
| Missing table/collection | Provision via migration or enable `initialize-schema` in permitted environments |
| Wrong column type | Create a migration and backfill into the new structure |
| Wrong metadata field | Standardize mapping and verify filters |
| Wrong namespace/tenant | Fix routing and access permissions |
| Wrong index metric | Create an index matching the chosen metric after verifying data |

With PgVector, custom schema/table names should be validated via schema validation configuration. Default column names can be customized for content, metadata, and embedding, while the ID column has implementation constraints. Read the matching version's documentation before mapping onto a legacy table.

Never let a production application drop tables automatically to resolve schema errors. Use versioned migrations, backups, and rollback plans.

## 17. Remediation When Results Are Empty

If data and schema are already sound, proceed in order:

1. Confirm the reader queries the exact tenant/database/collection.
2. Run an unfiltered baseline with positive `topK`.
3. Set a low threshold per provider semantics.
4. Inspect counts and sample metadata records.
5. Re-add filters one by one.
6. Verify metadata types and values.
7. Verify query embeddings share the same space as document embeddings.
8. Check metrics/distances and threshold conversions.
9. Check whether the collection/index is loaded and ready.
10. Run relevance evaluations with standard queries.

If the baseline returns results that are irrelevant, this is a ranking/embedding-quality issue rather than a pure empty-result issue. Separate the two incidents to avoid unnecessary schema changes or full re-ingestion.

## 18. Anti-Patterns to Avoid

### 18.1. Dropping Tables or Collections Immediately on Error

This can destroy evidence and source data. Check schemas, backups, and ownership before altering anything.

### 18.2. Comparing Dimensions Alone

Matching dimensions do not guarantee matching embedding spaces. Check model, revision, task type, and preprocessing.

### 18.3. Enabling `initialize-schema` in Every Environment

Initialization does not replace migrations and can mask an application pointing at the wrong target. Restrict schema creation permissions appropriately.

### 18.4. Removing All Filters to Fix Production Issues

This risks leaking other tenants' data. Use unfiltered baselines only on authorized test scopes.

### 18.5. Raising `topK` to Cure Every Empty Case

If filters do not match or the collection is wrong, a larger `topK` still yields zero documents. Isolate each layer of causes.

### 18.6. Permanently Lowering Thresholds Just to Get Results

Low thresholds can return irrelevant content. Lower thresholds only temporarily during diagnosis, then calibrate using relevance labels.

### 18.7. Re-Embedding Without Versions or Checkpoints

Jobs risk creating duplicates, losing rollback capability, or mixing models. Use stable IDs, batch checkpoints, and separate target versions.

### 18.8. Relying on "Write Success" Logs Without Checking the Backend

A successful write request does not prove readers target the right store or that transactions committed. Reconcile backend counts and run direct queries.

## 19. Short Production Incident Runbook

| Step | Action | Evidence to Record |
|---|---|---|
| 1 | Classify exception vs. empty result | error category / empty |
| 2 | Record runtime model and dimension | provider, model, dimension |
| 3 | Confirm target | database, schema, table/collection, tenant |
| 4 | Inspect schema | fields, types, dimensions, index |
| 5 | Inspect data count | row/document count |
| 6 | Run safe baseline search | result count, top scores |
| 7 | Add filters step by step | count after each filter |
| 8 | Check threshold | count before/after threshold |
| 9 | Compare embedding space | model revision and task type |
| 10 | Choose remediation | config fix, migration, or re-embedding |
| 11 | Re-evaluate | `Recall@k`, MRR, nDCG, and latency |
| 12 | Archive incident evidence | trace ID, batch ID, changes applied |

Every incident should end with a clear conclusion: dimension mismatch, embedding-space mismatch, schema/target mismatch, missing ingested data, filter mismatch, overly high threshold, or degraded ranking quality. Avoid closing incidents with vague summaries like "vector database error".

## 20. Pre-Closure Checklist

- [ ] Confirmed the database/collection/namespace used by both writer and reader.
- [ ] Measured the dimension of the running `EmbeddingModel`.
- [ ] Verified the dimension of the vector field/index/collection.
- [ ] Verified document and query embeddings share the same embedding space.
- [ ] Recorded model provider, revision, and task type.
- [ ] Checked preprocessing and chunk versions.
- [ ] Confirmed schema, table/collection, and column mappings.
- [ ] Checked extensions and database permissions if using PgVector.
- [ ] Confirmed `initialize-schema` matches the environment.
- [ ] Checked actual `Document` counts in the backend.
- [ ] Ran an unfiltered baseline search within authorized data scope.
- [ ] Checked `topK` and similarity thresholds.
- [ ] Re-applied metadata filters one condition at a time.
- [ ] Verified metadata types and values.
- [ ] Checked distance metric and index configuration.
- [ ] Reconciled ingestion counts against backend counts.
- [ ] Recorded trace/log evidence without exposing sensitive data.
- [ ] If dimensions changed, created a new target and re-embedded with the matching model.
- [ ] If schema changed, prepared migration, backup, and rollback plans.
- [ ] Ran relevance evaluation after the fix.
- [ ] Confirmed no filters or access permissions were unintentionally relaxed.

## 21. Key Takeaways

- Diagnosis must separate embeddings, schema/data, and query conditions.
- Dimension is vector width; embedding space also depends on model, revision, task type, and preprocessing.
- Two models with the same dimension can still produce incompatible vectors without raising exceptions.
- With PgVector, verify database, schema, extensions, table, column types, and actual dimensions.
- `initialize-schema` defaults to off in current `PgVectorStore`; enabling it does not replace migrations for existing misconfigured schemas.
- With collection-based backends, verify tenant, database, collection, namespace, vector name, and dimensions.
- Empty results must be investigated in order across count, target, filters, threshold, and `topK`.
- Run unfiltered baselines only within authorized scopes; never bypass ACLs in production.
- Never drop tables/collections or re-embed an entire corpus without evidence and a rollback plan.
- When changing dimensions or embedding spaces, create a new target, re-embed from sources, and shift traffic incrementally.
- Use logs, metrics, traces, and relevance evaluation to confirm the incident is resolved.

## References

- [Spring AI – Vector Databases](https://docs.spring.io/spring-ai/reference/api/vectordbs.html)
- [Spring AI – PgVector Store](https://docs.spring.io/spring-ai/reference/api/vectordbs/pgvector.html)
- [Spring AI – Vector Store Observability](https://docs.spring.io/spring-ai/reference/observability/)
- [pgvector – PostgreSQL vector similarity search](https://github.com/pgvector/pgvector)
- [Spring AI – Chroma Vector Store](https://docs.spring.io/spring-ai/reference/api/vectordbs/chroma.html)
- [Spring AI – Qdrant Vector Store](https://docs.spring.io/spring-ai/reference/api/vectordbs/qdrant.html)
- [Spring AI – Milvus Vector Store](https://docs.spring.io/spring-ai/reference/api/vectordbs/milvus.html)

Property names, schema initialization behavior, vector dimension validation and provider-specific filter semantics can change between releases. Verify the Spring AI BOM, vector-store implementation and database version used by the application before applying a production migration.
