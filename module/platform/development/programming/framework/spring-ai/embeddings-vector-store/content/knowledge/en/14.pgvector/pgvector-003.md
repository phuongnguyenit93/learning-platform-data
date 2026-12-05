# Configuring PgVectorStore via Starter or Builder

Spring AI can use PostgreSQL together with the PGvector extension to store embeddings, document content, and metadata in a familiar database management system. `PgVectorStore` connects an `EmbeddingModel` with a vector table: on ingestion, it generates embeddings for documents and writes them into PostgreSQL; on search, it generates an embedding for the query and runs a similarity query on the vector column.

There are two common configuration approaches. **Starter and auto-configuration** fit when the application uses a standard PGvector setup and wants to declare most settings in `application.yml`. **Builder** fits when you need explicit bean creation, custom schema/table names, separate configurations for multiple vector stores, or programmatic control in Java. Both approaches require a PostgreSQL `DataSource` and an `EmbeddingModel` compatible with the vector column's dimensionality.

## 1. Where does PGvector sit in the Spring AI architecture?

PGvector is a PostgreSQL extension that adds the vector data type, distance operators, and index types for nearest-neighbor search. Spring AI provides `PgVectorStore` so applications work with PGvector through the `VectorStore` abstraction.

```mermaid
flowchart TD
    A["Ingestion service"] --> B["Document + metadata"]
    B --> C["PgVectorStore"]
    C --> D["EmbeddingModel"]
    D --> C
    C --> E[("PostgreSQL + PGvector")]
    F["Search service"] --> G["SearchRequest"]
    G --> C
    C --> D
    E --> C
    C --> H["Nearest Documents"]
```

Applications typically only need to inject `VectorStore`. `PgVectorStore` is responsible for calling the configured `EmbeddingModel`, translating operations to PostgreSQL, and mapping results back to `Document` instances. As a result, business services do not need to write vector SQL manually for standard ingestion and similarity search operations.

## 2. Preparing PostgreSQL and the PGvector extension

Before configuring Spring AI, you need a PostgreSQL instance with PGvector installed. The extension version must be compatible with PostgreSQL and the features the application plans to use.

You can run a development environment using a PostgreSQL image bundled with PGvector:

```bash
docker run --name pgvector-dev \
  -e POSTGRES_DB=knowledge \
  -e POSTGRES_USER=app \
  -e POSTGRES_PASSWORD=change-me \
  -p 5432:5432 \
  -d pgvector/pgvector:pg16
```

Choose an image tag matching the PostgreSQL and pgvector versions tested in your project. Do not use illustrative passwords in shared or production environments.

Connect to the database and check the extensions:

```sql
CREATE EXTENSION IF NOT EXISTS vector;
CREATE EXTENSION IF NOT EXISTS hstore;
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

SELECT extname, extversion
FROM pg_extension
WHERE extname IN ('vector', 'hstore', 'uuid-ossp');
```

Required extensions may vary by Spring AI version and chosen schema. Spring AI's PGvector documentation currently instructs preparing `vector`, `hstore`, and `uuid-ossp`; verify against your project's release. The database account needs permission to create extensions when using automatic schema initialization. For production environments, a DBA or migration account can install extensions beforehand and grant the application least-privilege access.

## 3. Choosing an EmbeddingModel and determining dimensions

`PgVectorStore` requires an `EmbeddingModel` to generate vectors. The model's output dimensionality must match the dimensions declared on the vector column. For example, if the model returns 1,536-dimensional vectors, the table needs a `vector(1536)` column.

When selecting a model, record:

- Provider and model ID, such as an OpenAI or Ollama embedding model.
- Specific revision or model tag if the provider supports versioning.
- Actual output vector dimensionality.
- Text normalization and preprocessing rules.
- Language and content types the model was evaluated on.

Do not infer dimensions solely from the model name. Some providers allow requesting custom dimensions; that configuration must be applied consistently at both ingestion and query time. Even two models with the same dimensionality do not necessarily produce vectors in the same representation space.

For example, when using the OpenAI embedding starter, you can declare the model in provider configuration:

```yaml
spring:
  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
      embedding:
        options:
          model: text-embedding-3-small
```

This is an illustrative provider configuration; verify the model ID and dimensions according to your actual choice. If using Ollama or another provider, add the corresponding starter and configure `EmbeddingModel` according to that provider's documentation.

## 4. First approach: configuring with a Spring Boot starter

The starter enables Spring Boot to auto-configure `PgVectorStore` from `DataSource`, `JdbcTemplate`, `EmbeddingModel`, and properties. This is usually the simplest approach when the application needs a single vector store with standard settings.

### 4.1. Declaring dependencies

With Maven, add the PGvector starter and an embedding model starter. Example using OpenAI:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.ai</groupId>
        <artifactId>spring-ai-starter-vector-store-pgvector</artifactId>
    </dependency>

    <dependency>
        <groupId>org.springframework.ai</groupId>
        <artifactId>spring-ai-starter-model-openai</artifactId>
    </dependency>

    <dependency>
        <groupId>org.postgresql</groupId>
        <artifactId>postgresql</artifactId>
        <scope>runtime</scope>
    </dependency>
</dependencies>
```

Manage Spring AI versions with the BOM matching your project's Spring Boot release. Do not assign different versions individually to each starter because Spring AI modules must stay aligned. If using Ollama, replace the embedding starter with the appropriate Ollama starter.

### 4.2. Configuring datasource and PgVectorStore

Declare PostgreSQL connectivity along with vector store options in `application.yml`:

```yaml
spring:
  datasource:
    url: jdbc:postgresql://localhost:5432/knowledge
    username: ${POSTGRES_USER:app}
    password: ${POSTGRES_PASSWORD}

  ai:
    vectorstore:
      pgvector:
        initialize-schema: true
        schema-name: public
        table-name: knowledge_vectors
        dimensions: 1536
        distance-type: COSINE_DISTANCE
        index-type: HNSW
        max-document-batch-size: 500
```

These values are development examples for an embedding model outputting 1,536 dimensions. `initialize-schema: true` tells Spring AI to initialize the required schema if it does not exist. In current releases, schema initialization is opt-in; the default is `false`. Older releases may have different defaults, so check upgrade notes when upgrading.

Important properties:

| Property | Purpose |
|---|---|
| `initialize-schema` | Allows `PgVectorStore` to create required extensions/schema/table according to implementation |
| `schema-name` | PostgreSQL schema containing the vector table |
| `table-name` | Name of the table storing documents, metadata, and embeddings |
| `dimensions` | Dimensionality of the embedding column |
| `distance-type` | Metric used during search, such as `COSINE_DISTANCE` |
| `index-type` | Nearest-neighbor index type: `HNSW`, `IVFFlat`, or `NONE` |
| `max-document-batch-size` | Maximum number of documents processed in a single batch |
| `remove-existing-vector-store-table` | Option to drop the existing table on startup; use with extreme caution |

Property names and default values may change across releases. Consult the configuration properties list for your exact Spring AI version rather than copying configuration from an old example.

### 4.3. Injecting and using VectorStore

Once auto-configuration succeeds, you can inject `VectorStore` into a service:

```java
import java.util.List;
import java.util.Map;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.stereotype.Service;

@Service
class KnowledgeService {

    private final VectorStore vectorStore;

    KnowledgeService(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    void index() {
        Document document = new Document(
                "Spring AI can store document embeddings in PostgreSQL using PGvector.",
                Map.of("source", "spring-ai-guide", "language", "en"));

        vectorStore.add(List.of(document));
    }

    List<Document> search(String question) {
        SearchRequest request = SearchRequest.builder()
                .query(question)
                .topK(5)
                .build();

        return vectorStore.similaritySearch(request);
    }
}
```

When `add` is called, the vector store generates embeddings for the document content and persists them to PGvector. When `similaritySearch` is called, it generates an embedding for the query using the same configured model and retrieves the closest documents. These operations require both the database and the embedding provider to be available.

## 5. Second approach: explicit configuration via PgVectorStore builder

The builder fits when you want programmatic control over creating `PgVectorStore` in Java—for example, choosing custom schemas/tables, setting batch sizes, managing multiple vector stores, or keeping configuration explicit rather than relying solely on auto-configuration.

### 5.1. Dependencies for manual configuration

When not using the PGvector starter, declare the dependencies for JDBC and the PGvector implementation:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-jdbc</artifactId>
    </dependency>

    <dependency>
        <groupId>org.springframework.ai</groupId>
        <artifactId>spring-ai-pgvector-store</artifactId>
    </dependency>

    <dependency>
        <groupId>org.postgresql</groupId>
        <artifactId>postgresql</artifactId>
        <scope>runtime</scope>
    </dependency>
</dependencies>
```

The application still needs an embedding model bean, supplied either by a provider starter or manual configuration. The BOM must keep Spring AI modules aligned.

### 5.2. Creating a bean with the builder

Example configuring a vector store:

```java
import org.springframework.ai.embedding.EmbeddingModel;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.ai.vectorstore.pgvector.PgVectorStore;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.jdbc.core.JdbcTemplate;

@Configuration
class PgVectorConfiguration {

    @Bean
    VectorStore knowledgeVectorStore(
            JdbcTemplate jdbcTemplate,
            EmbeddingModel embeddingModel) {

        return PgVectorStore.builder(jdbcTemplate, embeddingModel)
                .dimensions(1536)
                .distanceType(PgVectorStore.PgDistanceType.COSINE_DISTANCE)
                .indexType(PgVectorStore.PgIndexType.HNSW)
                .initializeSchema(true)
                .schemaName("public")
                .vectorTableName("knowledge_vectors")
                .maxDocumentBatchSize(500)
                .build();
    }
}
```

The builder accepts `JdbcTemplate` and `EmbeddingModel`. Common options include:

- `dimensions(...)`: declares the vector column dimensionality.
- `distanceType(...)`: selects the distance metric.
- `indexType(...)`: selects the nearest-neighbor index.
- `initializeSchema(...)`: enables or disables automatic schema initialization.
- `schemaName(...)`, `vectorTableName(...)`: specifies the schema and table.
- `maxDocumentBatchSize(...)`: caps batch size when adding documents.

Some releases also provide options to rename fields/columns or enable schema validation. Check the builder Javadoc for your exact release before using those methods. The enums in the example are `PgVectorStore.PgDistanceType` and `PgVectorStore.PgIndexType` from current releases; older packages may differ.

### 5.3. When using multiple vector stores

If an application has multiple data domains, you can define separate beans with their corresponding tables and embedding models:

Place the following `@Bean` methods inside a class annotated with `@Configuration`:

```java
import org.springframework.ai.embedding.EmbeddingModel;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.ai.vectorstore.pgvector.PgVectorStore;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.jdbc.core.JdbcTemplate;

@Configuration
class MultiVectorStoreConfiguration {

@Bean("supportVectorStore")
VectorStore supportVectorStore(
        JdbcTemplate jdbcTemplate,
        @Qualifier("supportEmbeddingModel") EmbeddingModel embeddingModel) {
    return PgVectorStore.builder(jdbcTemplate, embeddingModel)
            .vectorTableName("support_vectors")
            .dimensions(768)
            .distanceType(PgVectorStore.PgDistanceType.COSINE_DISTANCE)
            .indexType(PgVectorStore.PgIndexType.HNSW)
            .initializeSchema(false)
            .build();
}

@Bean("catalogVectorStore")
VectorStore catalogVectorStore(
        JdbcTemplate jdbcTemplate,
        @Qualifier("catalogEmbeddingModel") EmbeddingModel embeddingModel) {
    return PgVectorStore.builder(jdbcTemplate, embeddingModel)
            .vectorTableName("catalog_vectors")
            .dimensions(1536)
            .distanceType(PgVectorStore.PgDistanceType.COSINE_DISTANCE)
            .indexType(PgVectorStore.PgIndexType.HNSW)
            .initializeSchema(false)
            .build();
}
}
```

The example illustrates two tables with different dimensions; replace dimensions with the actual output of each model. When injecting these beans into services, use `@Qualifier` to ensure the right domain store is wired. If each store uses a different datasource, name and inject the corresponding `JdbcTemplate`.

Do not unintentionally combine a starter auto-configured store and a manual store of the same name/type. Declaring both can create multiple `VectorStore` beans and make injection ambiguous. Choose one clear bean management strategy per store.

## 6. Comparing starter and builder

| Criterion | Starter / auto-configuration | Manual builder |
|---|---|---|
| Declaration | Dependencies and `application.yml` | Java `@Configuration` and `@Bean` |
| Number of stores | Convenient for one standard store | Flexible when managing multiple stores |
| Customization | Properties exposed by auto-configuration | Builder options supported by the release |
| Spring Boot integration | Uses auto-config and `DataSource` | Still uses DI while constructing the store explicitly |
| Bean control | Governed by auto-configuration conditions | Explicit bean names and wiring |
| Best suited for | Simple apps configured per environment | Multiple schemas/tables, multiple models, or custom setups |

You can start with the starter to minimize configuration. When you need multiple stores or specialized settings, the builder expresses the relationship between `EmbeddingModel`, `JdbcTemplate`, and each table more explicitly.

## 7. Schema initialization and migration management

`PgVectorStore` can create required extensions and tables when schema initialization is enabled. This is convenient for local development, demos, or integration tests. In production, schemas should typically be managed via Flyway, Liquibase, or DBA workflows so changes are reviewed, versioned, and rolled out in a controlled manner.

Simple illustrative schema for a vector table:

```sql
CREATE EXTENSION IF NOT EXISTS vector;
CREATE EXTENSION IF NOT EXISTS hstore;
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

CREATE TABLE IF NOT EXISTS knowledge_vectors (
    id uuid DEFAULT uuid_generate_v4() PRIMARY KEY,
    content text,
    metadata json,
    embedding vector(1536)
);

CREATE INDEX IF NOT EXISTS knowledge_vectors_embedding_hnsw_idx
    ON knowledge_vectors
    USING hnsw (embedding vector_cosine_ops);
```

This is an illustrative schema. Column names, metadata type, ID generation, and indexes must match what your `PgVectorStore` version expects. When managing migrations yourself, check the DDL for your exact release rather than assuming every version shares the same schema.

When using migrations, set `initialize-schema: false` or `.initializeSchema(false)` so the application does not attempt schema changes on startup. Never enable the option to drop existing tables in environments with data that must be retained. `remove-existing-vector-store-table` should only be used in test scenarios where data can be regenerated and the impact is clearly understood.

### Changing dimensions

The vector column's dimensionality is fixed when the table is created, e.g., `vector(1536)`. If switching to a model with a different dimensionality, changing a property in `application.yml` is not enough to alter the existing column. You must create a new schema/table or index generation, re-embed all documents, test retrieval, and switch the application to the new table after validation.

Do not mix vectors from two models with different embedding spaces in the same index merely because they share the same dimensionality. Store the model ID/revision and pipeline version in metadata or governance records to trace vector provenance.

## 8. Choosing the right distance type

The distance type defines how distance between the query vector and document vectors is measured. Spring AI PGvector typically offers these options:

| Distance type | Meaning | When to consider |
|---|---|---|
| `COSINE_DISTANCE` | Cosine distance, based on the angle between two vectors | Common choice for text embeddings |
| `EUCLIDEAN_DISTANCE` | L2 distance between two vector points | When the model or evaluation pipeline is designed for L2 |
| `NEGATIVE_INNER_PRODUCT` | Distance based on the negative inner product | When using inner product and vectors follow appropriate normalization rules |

Do not choose a metric just because it sounds popular. Use the metric suited to the model, vector normalization, and retrieval evaluation. When changing metrics, ensure the matching index operator class is used and re-measure retrieval quality.

With PGvector, operators and operator classes typically correspond as follows:

| Metric | PostgreSQL operator | Operator class |
|---|---|---|
| L2 / Euclidean | `<->` | `vector_l2_ops` |
| Cosine distance | `<=>` | `vector_cosine_ops` |
| Negative inner product | `<#>` | `vector_ip_ops` |

When creating indexes manually, the operator class must match the metric used by queries. An index mismatched with the metric may not be used by the planner as intended.

## 9. Choosing an index type: NONE, HNSW, or IVFFlat

PGvector supports exact nearest-neighbor search when no approximate index is used, alongside HNSW and IVFFlat approximate indexes.

| Index type | How it works | Pros | Tradeoffs |
|---|---|---|---|
| `NONE` | Scans and computes distances across matching vectors | Exact results, full recall | Can be slow when vector count is large |
| `HNSW` | Organizes vectors into a multi-layer graph for neighbor lookup | Generally good speed/recall tradeoff, no index training step | Higher RAM usage, build time, and update cost |
| `IVFFlat` | Partitions vectors into clusters and searches only nearby clusters | Builds faster and uses less memory than HNSW | Needs data to train clusters; recall depends on lists/probes |

### Starting with NONE

For small datasets or when exact results are needed as a baseline, you can start without creating an approximate index. Exact scans evaluate retrieval quality without approximate-index misses. Add an index only when measured latency needs improvement.

### Choosing HNSW

HNSW fits when fast queries and strong recall are needed, especially when data is queried frequently and memory budget allows. HNSW does not require a cluster-training step, so the index can be created even when the table is empty.

Key HNSW parameters on the PostgreSQL side include:

- `m`: maximum connections per node per layer; increasing `m` can improve searchability at the cost of a larger index.
- `ef_construction`: number of candidates evaluated during graph construction; higher values can improve recall but slow index builds.
- `hnsw.ef_search`: dynamic candidate list size at query time; higher values typically improve recall at the cost of higher latency.

Example creating an HNSW index for cosine distance:

```sql
CREATE INDEX knowledge_vectors_embedding_hnsw_idx
    ON knowledge_vectors
    USING hnsw (embedding vector_cosine_ops)
    WITH (m = 16, ef_construction = 64);
```

The values in the example are common pgvector defaults, not optimal settings for every workload.

### Choosing IVFFlat

IVFFlat fits when you want lower memory overhead or faster index builds and can accept a recall tradeoff. It partitions vectors into lists; queries search only a subset of lists close to the query vector.

Unlike HNSW, IVFFlat needs representative data to construct clusters. Load a sufficient volume of data before creating the index. Retrieval quality depends on `lists` at index creation and `probes` at query time.

Example:

```sql
CREATE INDEX knowledge_vectors_embedding_ivfflat_idx
    ON knowledge_vectors
    USING ivfflat (embedding vector_cosine_ops)
    WITH (lists = 100);
```

The `lists` value should reflect vector count and distribution. After creating the index, adjust `ivfflat.probes` to tune the speed-recall tradeoff.

## 10. Optimizing queries and verifying index usage

Do not assume that creating an index guarantees every query will use it. The PostgreSQL planner chooses plans based on statistics, table size, filter predicates, operators, and configuration. Run `EXPLAIN (ANALYZE, BUFFERS)` on queries resembling real workloads to inspect the plan.

Example direct cosine distance query:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT id, content
FROM knowledge_vectors
ORDER BY embedding <=> '[0.01, 0.02, 0.03]'::vector
LIMIT 5;
```

The illustrative vector above has three dimensions; real queries must use the index's exact dimensionality. When an index exists, the operator in `ORDER BY` must be compatible with the operator class. Wrapping the distance in another expression or sorting by a transformed score can prevent the planner from using the index.

With HNSW, you can increase `hnsw.ef_search` to improve recall. With IVFFlat, you can increase `ivfflat.probes`. These settings can be scoped to a session or transaction; using `SET LOCAL` inside a transaction limits the effect to that single query:

```sql
BEGIN;
SET LOCAL hnsw.ef_search = 100;

SELECT id, content
FROM knowledge_vectors
ORDER BY embedding <=> '[...]'::vector
LIMIT 5;

COMMIT;
```

Higher values can increase coverage but also increase search latency. Measure both latency and recall on an evaluation query set before rolling out broadly.

## 11. Metadata filtering and approximate indexes

`PgVectorStore` can store metadata alongside documents and translate filter expressions into PostgreSQL query predicates according to release capabilities. For example, an application may want to search only documents belonging to a specific tenant or content type.

```java
SearchRequest request = SearchRequest.builder()
        .query("How to handle database connection errors")
        .topK(5)
        .filterExpression("tenantId == 'tenant-a' && status == 'PUBLISHED'")
        .build();

List<Document> results = vectorStore.similaritySearch(request);
```

With approximate indexes, an important detail is that filters may be applied after the index has already selected the nearest candidates. If a filter retains only a small fraction of records, the final result count may be smaller than `topK`, even when many matching documents exist in the table. This commonly happens in queries filtering by tenant, category, or status.

Mitigations to evaluate:

- Create PostgreSQL indexes on frequently filtered metadata fields when the data type and generated SQL allow it.
- Increase `hnsw.ef_search` or `ivfflat.probes` to inspect more candidates.
- On supported pgvector versions, consider iterative index scans to continue scanning when filtering yields too few results.
- Use partial indexes for fixed value subsets with dedicated workloads.
- Partition tables by tenant or data scope when scale and isolation requirements fit.
- Measure recall and latency with realistic filters, not only unfiltered queries.

Do not remove tenant or access-control filters to boost result counts. Index optimization must preserve security and business-scope constraints.

## 12. Batch inserts and ingestion operations

`max-document-batch-size` or `.maxDocumentBatchSize(...)` limits the number of documents processed by the vector store in one configured batch. Larger values can improve throughput but also increase memory usage, embedding request size, and per-batch duration. Smaller values bound resource usage and retry scope but can add overhead.

When choosing a batch size, consider:

- Embedding provider input/batch limits.
- Average chunk length and total tokens per batch.
- Application and database RAM.
- Provider and JDBC timeouts.
- Ingestion pipeline retry, checkpointing, and idempotency capabilities.

Monitor submitted document counts, successfully written vectors, embedding latency, database insert latency, and error rates. For large-scale ingestion, split sources into checkpointed batches so processing can resume after failures without re-reading and re-embedding everything.

## 13. Multiple models or multiple vector tables

An application can store different data domains across multiple PGvector tables. Each table needs its corresponding dimensions, metric, and embedding model configuration. With the manual builder, you can declare multiple `VectorStore` beans and inject them with qualifiers.

For instance, a support table might use a 768-dimensional model, while a catalog table uses a 1,536-dimensional model. The two stores require separate tables because their vector schemas have different dimensions. Even with identical dimensions, models from different embedding spaces should still use separate indexes or dedicated model-space management.

Also note index limits: for the standard `vector` type, pgvector currently caps HNSW/IVFFlat indexing at 2,000 dimensions. If a model outputs higher dimensions, check the capabilities of your pgvector and Spring AI versions, consider reducing dimensions if the model supports it, or choose another storage type supported by both the backend and the adapter. A column being able to store a vector does not mean every index type can index it.

Recording the model ID/revision and preprocessing version helps identify which configuration produced each vector. When changing models, re-embed and cut over to a new table/index after evaluation; never mix old and new vectors just because the column has the same dimensionality.

## 14. Post-startup configuration verification

After configuring the starter or builder, verify connectivity and the actual data flow.

### Checking tables and indexes

```sql
SELECT table_schema, table_name
FROM information_schema.tables
WHERE table_name = 'knowledge_vectors';

SELECT indexname, indexdef
FROM pg_indexes
WHERE tablename = 'knowledge_vectors';
```

Confirm the table resides in the right schema, the embedding column has the right dimensions, and the index uses the expected operator class.

### Checking dimensions

```sql
SELECT vector_dims(embedding) AS dimensions, count(*)
FROM knowledge_vectors
GROUP BY vector_dims(embedding);
```

This query detects vectors of differing dimensions if the schema permits variable-length vectors. With a `vector(n)` column, the database normally enforces dimensionality at the schema level.

### Verifying ingestion and search from Spring AI

```java
Document sample = new Document(
        "PGvector stores embeddings and supports vector search in PostgreSQL.");

vectorStore.add(List.of(sample));

List<Document> results = vectorStore.similaritySearch(
        SearchRequest.builder()
                .query("Which database supports storing vectors via an extension?")
                .topK(3)
                .build());
```

Verify that the document is persisted and retrievable via a semantically related query. In automated tests, use an isolated database/schema and clean up data afterward so prior runs do not affect subsequent assertions.

## 15. Common configuration mistakes

- **Missing `vector` extension:** PostgreSQL does not recognize the vector type or PGvector operators.
- **Missing permissions to create extensions/schemas:** `initialize-schema: true` fails when the account lacks sufficient privileges.
- **Schema initialization not enabled:** The application targets an uncreated table; run migrations or enable initialization in an appropriate environment.
- **Dimension mismatch:** The model outputs vectors whose length differs from `dimensions` or the `vector(n)` column.
- **Mismatched distance type and operator class:** The index does not serve the query properly or the planner skips the index.
- **IVFFlat created before data exists:** Clusters fail to represent the actual vector distribution.
- **Insufficient resources for HNSW:** Index builds or queries consume more RAM and time than anticipated.
- **Filters reducing result count:** Approximate scans retrieve too few candidates before metadata filters are applied.
- **Mixing embedding models:** Document vectors and query vectors live in different spaces, making rankings meaningless.
- **Accidental table deletion:** Enabling `remove-existing-vector-store-table` in an environment holding data that must be retained.
- **Combining starter and builder ambiguously:** Produces multiple `VectorStore` beans or ambiguous injection.
- **Skipping query plan inspection:** An index exists, yet PostgreSQL still chooses a sequential scan due to statistics or an operator-class mismatch.

## 16. Implementation checklist

1. Choose PostgreSQL and PGvector versions suited to your environment.
2. Install required extensions and verify database privileges.
3. Select the embedding model, recording model ID and dimensions.
4. Add the PGvector starter for auto-configuration, or `spring-ai-pgvector-store` for the builder.
5. Configure the datasource and `EmbeddingModel`.
6. Choose schema initialization or manage schemas via migrations.
7. Select dimensions, distance type, index type, and batch size.
8. Create the `VectorStore` bean and confirm wiring with the right model.
9. Ingest sample data and verify the table, dimensions, index, and metadata.
10. Evaluate retrieval with realistic queries, realistic filters, and `EXPLAIN ANALYZE`.
11. Monitor latency, recall, index size, batch throughput, and operational errors.
12. When changing models or dimensions, rebuild indexes in a controlled manner and cut over after testing.

## References

- [Spring AI – PGvector Vector Store](https://docs.spring.io/spring-ai/reference/api/vectordbs/pgvector.html)
- [Spring AI 2.0 – PGvector Vector Store](https://docs.spring.io/spring-ai/reference/2.0/api/vectordbs/pgvector.html)
- [Spring AI – Vector Databases](https://docs.spring.io/spring-ai/reference/api/vectordbs.html)
- [pgvector – Indexing, operators, and query options](https://github.com/pgvector/pgvector#indexing)
