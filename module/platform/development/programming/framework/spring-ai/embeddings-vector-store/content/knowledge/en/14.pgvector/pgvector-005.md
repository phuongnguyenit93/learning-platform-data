# Matching Embedding Model Dimensions with an Existing Schema

Every embedding is a vector with a fixed number of elements, called its dimensionality (dimension). A vector column in PGvector can also declare a fixed dimensionality, such as `vector(1536)`. These two values must match: if the model produces 1,024-dimensional vectors while the column expects 1,536 dimensions, writes will fail. Even when dimensions match, vectors from two different models or two different embedding spaces still cannot be semantically compared against each other.

In Spring AI, `EmbeddingModel` generates vectors and `PgVectorStore` stores and queries them in PostgreSQL. When integrating with an existing schema, determine the model's true dimensionality, inspect the existing column type, configure `PgVectorStore` to match the schema, and plan data regeneration if switching models or dimensions.

## 1. What is dimension and why must it match?

An embedding is a floating-point array representing content. If a model returns an array of 1,536 elements, the vector has 1,536 dimensions. PGvector stores those values in the `vector` type. A `vector(1536)` column accepts only vectors with exactly 1,536 dimensions.

Example:

| Component | Dimension |
|---|---:|
| Embedding model generates vectors | 1,536 |
| PGvector column declared as `vector(1536)` | 1,536 |
| Vector written to database | 1,536 |
| Query vector used for search | 1,536 |

Three sides must align:

1. The model generating embeddings for documents.
2. The PGvector schema and index storing the vectors.
3. The model generating embeddings for search queries.

If any side mismatches, errors may occur immediately on write/query or search results may become semantically wrong.

```mermaid
flowchart LR
    A[EmbeddingModel<br/>1536 dimensions] --> B[Document embedding<br/>1536 values]
    B --> C[PGvector column<br/>vector(1536)]
    D[Query EmbeddingModel<br/>1536 dimensions] --> E[Query vector<br/>1536 values]
    E --> F[Similarity search]
    C --> F
    F --> G[Ranked Documents]
```

Dimensionality only describes vector length. It does not capture the full meaning of the vector. Two models can both produce 1,536-dimensional vectors yet learn completely different representation spaces. Therefore, equal dimensionality is a necessary condition for storage and distance computation, but insufficient on its own to guarantee meaningful semantic search results.

## 2. Determining the actual dimension of EmbeddingModel

Do not infer dimensions solely from model names or online examples. The same model family can support multiple output sizes; some models have fixed dimensions while others allow configuring dimensionality reduction.

Spring AI provides the `EmbeddingModel.dimensions()` method. Per the API, this method returns the embedding dimensionality. The default implementation may generate a probe embedding to determine the length, so calling it can issue a request to the provider. Some implementations know the dimension upfront and override this method.

Direct inspection example:

```java
import org.springframework.ai.embedding.EmbeddingModel;
import org.springframework.stereotype.Component;

@Component
public class EmbeddingDimensionInspector {

    private final EmbeddingModel embeddingModel;

    public EmbeddingDimensionInspector(EmbeddingModel embeddingModel) {
        this.embeddingModel = embeddingModel;
    }

    public int inspect() {
        return embeddingModel.dimensions();
    }
}
```

Another explicit check is generating an embedding from a short string:

```java
float[] probe = embeddingModel.embed("dimension-check");
int actualDimensions = probe.length;
```

Only perform probes deliberately, such as at startup or during deployment checks. Do not call the model on every request merely to query its dimensions. If the provider bills per token, probe requests also incur a small cost.

You can record the following details in configuration or an ingestion manifest:

- Exact provider and model name.
- Specific model version or revision if published by the provider.
- Configured output dimensions.
- Embedding task type if the model distinguishes between document and query.
- Verification timestamp and target environment.

If a model accepts an output dimension parameter, verify the actual dimensionality after applying that parameter. Do not take the model's default dimension and assume runtime requests use that value.

## 3. Configuring dimensions for the embedding provider

Some models allow choosing output dimensions. For example, OpenAI models in the `text-embedding-3` family support configurable dimensions; not every embedding model offers this option.

Illustrative configuration example with an OpenAI embedding model:

```yaml
spring:
  ai:
    openai:
      embedding:
        model: text-embedding-3-small
        dimensions: 1536
```

If the provider does not support dimensionality reduction, omit the provider's dimensions property and use the actual dimension returned by the model. Property syntax may vary by Spring AI version and starter in use; check documentation for your exact project release.

Do not confuse the two configurations:

- **EmbeddingModel** dimensions determine how many elements the model returns.
- **PgVectorStore/schema** dimensions determine the vector size stored by the database.

Both configurations must match. Setting only `spring.ai.vectorstore.pgvector.dimensions` without configuring the provider's output dimension does not make the model output that size unless the provider/model is separately configured to do so.

## 4. Inspecting dimensions of an existing PGvector column

For an existing schema, check the column type before initializing the store. For example, a typical schema with a `vector_store` table and `embedding` column:

```sql
SELECT
    n.nspname AS table_schema,
    c.relname AS table_name,
    a.attname AS column_name,
    format_type(a.atttypid, a.atttypmod) AS column_type
FROM pg_attribute a
JOIN pg_class c ON c.oid = a.attrelid
JOIN pg_namespace n ON n.oid = c.relnamespace
WHERE n.nspname = 'public'
  AND c.relname = 'vector_store'
  AND a.attname = 'embedding'
  AND a.attnum > 0
  AND NOT a.attisdropped;
```

The result might show `vector(1536)`. Replace the schema, table, and column names according to your actual system configuration.

If you need to inspect dimensions of stored vectors, use PGvector's function:

```sql
SELECT id, vector_dims(embedding) AS dimensions
FROM public.vector_store
LIMIT 20;
```

This query only returns dimensions of existing rows. If the table is empty, there are no rows to inspect. In that case, check the column type via PostgreSQL metadata as in the first query.

A column declared simply as `vector` without a dimension constraint can accept vectors of varying lengths. That does not mean an application should mix dimensions within one dataset. Indexes, distance operators, and cross-vector comparisons still have compatibility requirements; an unconstrained column can cause errors to surface later at query or index time rather than during insert. For a consistent embedding space, specify an explicit dimension in the schema.

## 5. Declaring a new schema with the right dimension

When creating a new table, the embedding column type must use the model's actual dimensionality. The following example illustrates a 1,536-dimensional schema:

```sql
CREATE EXTENSION IF NOT EXISTS vector;
CREATE EXTENSION IF NOT EXISTS hstore;
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

CREATE TABLE IF NOT EXISTS public.vector_store (
    id uuid DEFAULT uuid_generate_v4() PRIMARY KEY,
    content text,
    metadata json,
    embedding vector(1536)
);

CREATE INDEX IF NOT EXISTS vector_store_embedding_hnsw_idx
ON public.vector_store
USING hnsw (embedding vector_cosine_ops);
```

Replace `1536` with the actual dimension. This is a common schema example; table name, ID type, column names, extensions, and indexes must match your Spring AI version, PGvector version, and application configuration. If the adapter manages the schema, do not manually create a different table from an example without verifying what the adapter expects.

Certain index limits depend on vector type, PGvector version, and operator class. Current Spring AI PGvector documentation states a maximum of 2,000 dimensions for HNSW indexes on the `vector` type; verify specific limits against your PGvector version and storage type. If a model produces vectors larger than the chosen index limit, check PGvector version capabilities, appropriate storage/index types, or select a lower output dimension if supported by the model.

## 6. Configuring Spring AI PgVectorStore with an existing schema

Spring AI can auto-configure `PgVectorStore` via its Boot starter. With an existing schema managed by migrations, configuration typically sets dimensions to match the existing column and disables automatic schema initialization:

```yaml
spring:
  datasource:
    url: jdbc:postgresql://localhost:5432/knowledge
    username: DB_USERNAME
    password: DB_PASSWORD
  ai:
    vectorstore:
      pgvector:
        dimensions: 1536
        initialize-schema: false
        schema-name: public
        table-name: vector_store
        index-type: HNSW
        distance-type: COSINE_DISTANCE
```

In this example, dimension `1536` must match both the embedding model output and the `embedding vector(1536)` column. `initialize-schema: false` is appropriate when the schema is already created and managed separately. Never enable dropping existing tables on startup in environments holding data to preserve.

When using manual configuration, the builder can declare dimensions:

```java
import org.springframework.ai.embedding.EmbeddingModel;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.ai.vectorstore.pgvector.PgVectorStore;
import org.springframework.context.annotation.Bean;
import org.springframework.jdbc.core.JdbcTemplate;

@Bean
VectorStore vectorStore(
        JdbcTemplate jdbcTemplate,
        EmbeddingModel embeddingModel) {

    return PgVectorStore.builder(jdbcTemplate, embeddingModel)
        .dimensions(1536)
        .initializeSchema(false)
        .build();
}
```

Package names, builder methods, and properties may change across Spring AI releases. Use the exact artifacts and APIs of the installed version. When dimensions are unspecified, current `PgVectorStore` versions can obtain dimensions from `EmbeddingModel` when creating schemas; when using an existing schema, verify how the adapter resolves dimensions and validates vectors against the existing index.

## 7. Why doesn't an existing schema automatically change dimensions?

Suppose a table currently has the column:

```sql
embedding vector(1536)
```

Later the application switches to a model returning 1,024 elements. Changing the Spring AI property to `dimensions: 1024` does not automatically alter the existing column from 1,536 to 1,024 dimensions. The database schema is an already-created structure; configuration properties do not migrate existing data.

The following actions do not solve the problem:

- Only changing the dimension in `application.yml`.
- Only changing the model name while keeping old vectors.
- Truncating the last 512 elements from old vectors.
- Adding zero padding to reach the new length.
- Keeping old embeddings while changing how query vectors are generated.

Old vectors were created in the old embedding space. Truncating or zero-padding is not equivalent to the model generating embeddings in the new space. The proper solution is to regenerate embeddings from source content using the new model and configuration.

## 8. Distinguishing dimension errors from embedding-space mismatches

There are two critical scenarios:

**Dimension mismatch:** the model returns 1,024 dimensions while the column expects 1,536. The database or adapter typically raises an error during writes or distance computation. This error can be caught by checking vector length.

**Matching dimensions but different embedding spaces:** both the old and new models return 1,536 dimensions, yet their training or representation differs. The database may accept vectors and run queries without errors, yet semantic search results become meaningless or degrade sharply. The database cannot automatically know two vectors came from different models.

Therefore, beyond dimensions, metadata or a manifest should record the embedding model and version. Every set of vectors shared for querying should be produced in the same embedding space using the same processing rules. For asymmetric retrieval models, apply the corresponding document and query task types/configurations per the provider's guide.

## 9. Compatibility check workflow before writing

Perform a compatibility check during deployment or startup before allowing ingestion to run:

1. Read the desired model and dimension configuration.
2. Determine the actual dimensionality from the model or a controlled probe.
3. Read the embedding column type in the current schema.
4. Compare model dimensions against column dimensions.
5. Verify the model/version embedding space matches the existing data's manifest.
6. Confirm the index/operator class supports that dimensionality.
7. Enable ingestion and retrieval only after mandatory checks pass.

Example output dimension check:

```java
import org.springframework.ai.embedding.EmbeddingModel;
import org.springframework.stereotype.Component;

@Component
public class EmbeddingCompatibilityCheck {

    private final EmbeddingModel embeddingModel;

    public EmbeddingCompatibilityCheck(EmbeddingModel embeddingModel) {
        this.embeddingModel = embeddingModel;
    }

    public void verify(int schemaDimensions) {
        int modelDimensions = embeddingModel.dimensions();

        if (modelDimensions != schemaDimensions) {
            throw new IllegalStateException(
                "Embedding dimension mismatch: model="
                    + modelDimensions
                    + ", schema="
                    + schemaDimensions
            );
        }
    }
}
```

This snippet illustrates an application-layer check. `embeddingModel.dimensions()` may trigger a probe embedding depending on implementation; if the application already tracks verified dimensions in configuration and manifests, compare those values and run probes during a dedicated health check or deployment step.

Checking model dimensions does not inspect the PGvector column dimension automatically. Obtain `schemaDimensions` from controlled migrations/configuration or PostgreSQL metadata queries. Avoid hard-coding the same number in multiple places without a single authoritative source of truth.

## 10. Migration when changing dimensions

When migrating from 1,536 to 1,024 dimensions, treat it as a full data re-indexing operation. Do not alter the column while the application is still writing or querying with the old model.

A safe workflow can follow these steps:

1. **Record current state:** model, version, dimensions, document/chunk count, schema, index, and backup snapshot.
2. **Create target schema:** create a new table or schema/version with appropriately sized `embedding vector(1024)` and index.
3. **Configure new model:** confirm the provider actually returns 1,024-dimensional vectors.
4. **Re-embed:** re-read source content, chunk according to chosen rules, and regenerate all embeddings with the new model.
5. **Load and verify:** confirm all vectors have 1,024 dimensions, verify chunk counts, metadata, and sample queries.
6. **Evaluate quality:** run a benchmark query set comparing Recall@K, MRR, or nDCG against the baseline.
7. **Shift traffic:** update configuration so queries and ingestion both use the new schema/model.
8. **Retire old data:** drop the old table/index only after confirming cutover success and completing the rollback window.

```mermaid
flowchart TD
    A[Old schema: vector 1536] --> B[Create new table: vector 1024]
    B --> C[New EmbeddingModel: 1024]
    C --> D[Re-read source and generate embeddings]
    D --> E[Validate dimensions and metadata]
    E --> F[Evaluate retrieval]
    F --> G{Results acceptable?}
    G -- No --> H[Keep traffic on old schema]
    G -- Yes --> I[Switch application to new schema]
    I --> J[Monitor and keep rollback window]
    J --> K[Decommission old schema after confirmation]
```

Parallel tables can minimize cutover downtime. During this phase, bind each table to its own model/dimensions. Never query a table holding a mix of old and new embeddings merely because their dimensions happen to match.

## 11. Can ALTER COLUMN change vector(n)?

PostgreSQL can change column types via migrations, but altering the type does not regenerate embeddings for a new model. Old vectors with a different element count than the target dimension cannot be meaningfully converted via casting alone.

If the table is empty, changing the column type or recreating the table can be straightforward. If the table already holds data, regenerate vectors from source content first. Never drop production tables or enable remove-existing-table options just to experiment with dimension changes without backups and a rollback plan.

Some systems create a new table and swap names or update the configured table name. The exact cutover approach must account for foreign keys, permissions, indexes, views, ingestion jobs, and running applications. Use versioned migrations inside a controlled deployment pipeline.

## 12. Benefits and tradeoffs of choosing smaller dimensions

Some embedding models support customizable output dimensions. Lower dimensions can reduce storage footprint, RAM/cache usage, and distance calculation cost. However, reducing dimensions may discard information and impact retrieval quality.

| Factor | Lower dimensions | Higher dimensions |
|---|---|---|
| Vector size | Smaller | Larger |
| Storage and transfer cost | Potentially lower | Potentially higher |
| Distance computation | Fewer operations | More operations |
| Semantic quality | May degrade depending on model/task | May retain more information, not guaranteed always better |
| Index limits | Easier to stay within limits | More likely to hit type/index limits |

Do not choose dimensions solely to save storage. Evaluate on a representative query set with ground truth or relevance judgments. Compare Recall@K, Precision@K, MRR, nDCG, and latency; pick dimensions that meet business quality requirements at acceptable cost.

## 13. Common issues

| Symptom | Possible cause | Resolution |
|---|---|---|
| Insert reports vector dimension mismatch | Model output does not match vector(n) | Verify actual dimensions, model config, and schema |
| Search throws dimension error | Query embedding differs in length from stored vectors | Use model/config compatible with stored data |
| Insert succeeds but search quality is poor | New model has same dimension but different embedding space | Re-embed all data using one unified model/version |
| Property changed but schema keeps old dimension | Configuration does not auto-migrate existing tables | Create a new schema or migration with re-embedding |
| EmbeddingModel.dimensions() triggers unexpected API calls | Default implementation probes with a sample input | Call deliberately, cache result, or use a verified manifest |
| Index creation fails for large dimensions | Index/operator class or PGvector version limits | Check version, vector type, and index limits |
| Some documents write while others fail | Mixed dimensions in embedding data or multiple models in pipeline | Validate entire batch before writing and separate stores by embedding space |
| Search runs but similarity comparison is inaccurate | Documents and queries use different task types/preprocessing | Align document/query config per model guidelines |

## 14. Checklist before putting PGvector into use

- [ ] Identify exact provider, model, and embedding output settings.
- [ ] Measure or verify the model's true dimensionality.
- [ ] Inspect the embedding column in the existing schema.
- [ ] Confirm vector(n) matches model dimensions.
- [ ] Verify the index and operator class support that dimensionality.
- [ ] Set spring.ai.vectorstore.pgvector.dimensions to the exact value.
- [ ] Disable automatic schema initialization if migrations manage the existing schema.
- [ ] Verify model/version provenance of stored vectors.
- [ ] Run test inserts, queries, and filters on a real database.
- [ ] Maintain re-embedding, backup, and rollback plans for model or dimension changes.

## 15. Key Takeaways

- Dimension is the number of elements in an embedding vector; a vector(n) column must receive that exact count.
- EmbeddingModel.dimensions() helps verify dimensions, though default implementations may call the model to probe.
- Model dimensions, schema dimensions, and query dimensions must match.
- Matching dimensions does not guarantee matching embedding spaces; track model/version explicitly.
- Changing configuration properties does not alter schemas or convert already-stored vectors.
- When changing dimensions or embedding spaces, regenerate embeddings from source content and re-evaluate retrieval.
- Managing migrations with new tables/versions makes verification and rollback safer.
- Choose dimensions based on measured retrieval quality, storage footprint, and performance.

By validating dimensions across configuration and schema from the start, a Spring AI application avoids vector write failures, keeps documents and queries in the same embedding space, and evolves models safely on PGvector.

## References

- [Spring AI – PGvector Vector Store](https://docs.spring.io/spring-ai/reference/api/vectordbs/pgvector.html)
- [Spring AI – Embeddings Model API](https://docs.spring.io/spring-ai/reference/api/embeddings.html)
- [Spring AI – OpenAI Embeddings](https://docs.spring.io/spring-ai/reference/api/embeddings/openai-embeddings.html)
- [pgvector – PostgreSQL vector similarity search](https://github.com/pgvector/pgvector)
