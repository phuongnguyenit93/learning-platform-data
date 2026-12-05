# Designing Content, Metadata, Identifier, and Vector Columns

When using PGvector with Spring AI, one row in the vector store table represents an indexed `Document` or chunk. The table must store enough information for the system to return content after search, filter by metadata, uniquely identify the chunk, and compute distances between the query embedding and stored embeddings.

Spring AI `PgVectorStore` uses a default schema consisting of four main columns: `id`, `content`, `metadata`, and `embedding`. Each column serves a distinct role. `id` identifies the record; `content` holds the document text; `metadata` holds structured attributes; `embedding` stores the numeric vector produced by `EmbeddingModel`. Properly designing these columns—especially the ID type and vector dimensions—keeps data ingestion, updates, and retrieval consistent.

## 1. Mapping a Document to a PostgreSQL row

Spring AI uses `Document` as the unit of data exchanged across the pipeline. When `VectorStore.add(documents)` writes data into PGvector, the integration coordinates with `EmbeddingModel` to generate embeddings and then stores both the document and vector in the table.

| Element in `Document` | Default PGvector column | Role |
|---|---|---|
| `Document.id` | `id` | Record/chunk identifier in the vector store |
| `Document.text` | `content` | Text returned in search results |
| `Document.metadata` | `metadata` | Source, document type, tenant, page, heading, and filter attributes |
| Vector from `EmbeddingModel` | `embedding` | Numeric representation used for nearest-neighbor search |

For example, a guide chunk can be represented as follows:

```java
import java.util.Map;
import org.springframework.ai.document.Document;

Document chunk = Document.builder()
    .id("f3a9f7b8-2e91-3a6a-8b45-62c1d4e901ab")
    .text("PgVectorStore stores embeddings in PostgreSQL's vector column.")
    .metadata("sourceId", "pgvector-guide")
    .metadata("sourceRevision", "v3")
    .metadata("page", 12)
    .metadata("headingPath", "Spring AI > VectorStore > PGvector")
    .metadata("tenantId", "acme")
    .build();

vectorStore.add(java.util.List.of(chunk));
```

The application supplies the ID, text, and metadata. `EmbeddingModel` generates the vector from the content per the chosen configuration; `PgVectorStore` persists the vector alongside the document. With the standard `add` flow, there is no need to write numeric embedding strings into SQL manually.

## 2. Four columns in the default schema

Spring AI 2.1.0 documentation illustrates the `vector_store` table as follows:

```sql
CREATE EXTENSION IF NOT EXISTS vector;
CREATE EXTENSION IF NOT EXISTS hstore;
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

CREATE TABLE IF NOT EXISTS vector_store (
    id uuid DEFAULT uuid_generate_v4() PRIMARY KEY,
    content text,
    metadata json,
    embedding vector(1536)
);
```

This is the integration's default schema, where `1536` is only an example dimension count. When managing the schema yourself, you can add `NOT NULL`, defaults, or constraints matching your application's data rules, provided the structure remains compatible with your `PgVectorStore` version.

### `id`: document/chunk identifier

`id` is the primary key of a row in the vector store. By default, PGvector uses the `uuid` type and can auto-generate UUIDs via `uuid_generate_v4()` when no ID is supplied. In Spring AI, `Document.id` is a string; if configured with UUID as the ID type, the string supplied by the application must be a valid UUID.

IDs should be stable across ingestion runs if the application wants to rewrite the same chunk without creating duplicate records. You can derive a deterministic UUID from a business key combining source, revision, and chunk position:

```java
import java.nio.charset.StandardCharsets;
import java.util.UUID;

String stableKey = sourceId + ":" + sourceRevision + ":" + chunkIndex;
String documentId = UUID.nameUUIDFromBytes(
    stableKey.getBytes(StandardCharsets.UTF_8)
).toString();
```

Do not generate a fresh random UUID on every retry if the goal is to identify the same chunk. Stable IDs make replacements, deletions, and data reconciliation much easier. Duplicate-ID write behavior should be verified against the API (`add` vs. `upsert`) and backend version in use.

`PgVectorStore` also defines `PgIdType` with options `UUID`, `TEXT`, `INTEGER`, `SERIAL`, and `BIGSERIAL`. The default is `UUID`. If the system needs to store string IDs directly such as `policy-2026-chunk-007`, you can configure `idType(PgVectorStore.PgIdType.TEXT)` when constructing the builder and create the table with `id text PRIMARY KEY`. Verify this builder option for your Spring AI version; do not assume every version or auto-configuration property exposes the exact same option.

Example builder configuration using a text ID type:

```java
import org.springframework.ai.embedding.EmbeddingModel;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.ai.vectorstore.pgvector.PgVectorStore;
import org.springframework.jdbc.core.JdbcTemplate;

@Bean
VectorStore vectorStore(JdbcTemplate jdbcTemplate, EmbeddingModel embeddingModel) {
    return PgVectorStore.builder(jdbcTemplate, embeddingModel)
        .schemaName("knowledge")
        .vectorTableName("document_vectors")
        .idType(PgVectorStore.PgIdType.TEXT)
        .dimensions(1536)
        .initializeSchema(false)
        .build();
}
```

If choosing `TEXT`, the migration-managed schema must declare `id text PRIMARY KEY`; do not leave a `uuid` column and pass arbitrary string IDs. The `id` column is the required identifier column for `PgVectorStore`; its column name is not among the customizable names controlled by `content-field-name`, `metadata-field-name`, and `embedding-field-name`.

### `content`: retrieved source text

`content` typically uses the `text` type to store chunk text. This is the text returned on search, used for display or as context for the downstream RAG step.

Store normalized text chunked at the exact granularity the application wants to retrieve. Storing an entire document in one row makes search results imprecise. Storing chunks that are too short without headings or surrounding context can make returned passages hard to understand on their own.

Do not use the `content` column as a substitute for source metadata. Filename, page, revision, heading, and tenant should reside in metadata so they can be filtered and traced without re-parsing text.

### `metadata`: structured attributes

Spring AI's default schema creates the `metadata` column as type `json`. This column stores the `Document` metadata map as JSON, for example:

```json
{
  "sourceId": "pgvector-guide",
  "sourceRevision": "v3",
  "page": 12,
  "headingPath": "Spring AI > VectorStore > PGvector",
  "tenantId": "acme",
  "documentType": "guide",
  "status": "PUBLISHED"
}
```

Metadata can serve several purposes:

- **Source traceability:** `sourceId`, `sourceRevision`, `sourceUri`, `page`, `headingPath`, `chunkId`.
- **Business filtering:** `tenantId`, `department`, `documentType`, `status`, `visibility`.
- **Ingestion management:** `chunkerVersion`, `embeddingProfile`, `ingestedAt`.

Only include fields needed for filtering, traceability, or presentation. Do not store API keys, passwords, tokens, confidential secrets, or unnecessary personal data. Metadata is returned alongside search results and may appear in logs, so manage read permissions with the same rigor as other sensitive data.

Keep data types consistent across documents. For instance, `page` should always be an integer; `tenantId` should always be a string; `published` should always be a boolean. Storing numbers in one document and numeric strings in another causes inconsistent filter and comparison behavior.

Spring AI translates metadata filter expressions into PostgreSQL JSON path expressions. Filtering capability and performance should still be verified against your data types, PostgreSQL version, and actual query plans.

### `embedding`: fixed-dimension vector

`embedding` uses the pgvector extension's `vector(n)` type, where `n` is the dimensionality of the embedding model. For example, `vector(1536)` stores a vector with exactly 1,536 elements.

The dimensionality must match the actual output of `EmbeddingModel`. If the model returns 1,024 dimensions while the column is `vector(1536)`, writes or queries will fail due to incompatibility. You cannot fix this by padding zeros or truncating vectors arbitrarily; both sides must share the same embedding space.

Spring AI can infer dimensions from `EmbeddingModel` if not explicitly configured. Once the table is created, dimensionality is fixed in the column type. When changing models or dimensions, create a compatible schema/index and re-embed; do not just edit a property in `application.yml` and keep writing to the old column.

## 3. Data types and constraints to design

An application schema can add constraints to catch invalid data earlier:

```sql
CREATE SCHEMA IF NOT EXISTS knowledge;

CREATE TABLE IF NOT EXISTS knowledge.document_vectors (
    id uuid DEFAULT uuid_generate_v4() PRIMARY KEY,
    content text NOT NULL,
    metadata json NOT NULL DEFAULT '{}'::json,
    embedding vector(1536) NOT NULL
);
```

The schema above illustrates a UUID ID, JSON metadata, and a 1536-dimensional vector. `NOT NULL` enforces that every row has content, metadata, and a vector; `DEFAULT '{}'::json` lets documents without metadata still store an empty object. If your application has different rules, adjust constraints to match actual data and check the Spring AI version's schema validator.

Spring AI illustrates `metadata json` by default. PostgreSQL also offers `jsonb`, which suits JSONB operations and GIN indexes. However, if changing the column type from `json` to `jsonb`, verify mapping, filtering, and schema validation compatibility on your exact `PgVectorStore` version before deploying. Do not change the type solely because `jsonb` sounds faster.

## 4. Choosing vector dimensions and distance metric

Two critical settings must be designed together:

1. **Dimensions:** the number of elements in the vector, which must match the embedding model.
2. **Distance type:** the metric used to rank nearby vectors, which must be compatible with the index operator class.

Spring Boot configuration example:

```yaml
spring:
  datasource:
    url: ${VECTOR_DB_URL:jdbc:postgresql://localhost:5432/knowledge}
    username: ${VECTOR_DB_USERNAME:knowledge_app}
    password: ${VECTOR_DB_PASSWORD}
  ai:
    vectorstore:
      pgvector:
        dimensions: 1536
        distance-type: COSINE_DISTANCE
        index-type: HNSW
        initialize-schema: false
        schema-name: knowledge
        table-name: document_vectors
        schema-validation: true
        max-document-batch-size: 1000
```

These values are examples and must match your model, schema, and Spring AI version. `initialize-schema` defaults to `false` in current releases; you must explicitly enable it if you want Spring AI to create extensions, tables, and indexes. In production, manage DDL via Flyway or Liquibase and keep schema initialization disabled for controlled structural changes.

Common metrics:

| Spring AI distance type | pgvector operator class | Meaning |
|---|---|---|
| `COSINE_DISTANCE` | `vector_cosine_ops` | Cosine distance; commonly used for text embeddings |
| `EUCLIDEAN_DISTANCE` | `vector_l2_ops` | Euclidean/L2 distance |
| `NEGATIVE_INNER_PRODUCT` | `vector_ip_ops` | Negative inner product; suitable when the pipeline/model follows corresponding inner product conventions |

Do not create an HNSW index with a cosine operator class and then configure queries to use L2 or inner product without verification. pgvector requires an index matching the query's distance operator.

## 5. Designing indexes for the embedding column

If using cosine distance, an HNSW index can be created as follows:

```sql
CREATE INDEX IF NOT EXISTS document_vectors_embedding_hnsw
ON knowledge.document_vectors
USING hnsw (embedding vector_cosine_ops);
```

For L2 distance, use `vector_l2_ops`; for inner product, use `vector_ip_ops`:

```sql
CREATE INDEX IF NOT EXISTS document_vectors_embedding_l2_hnsw
ON knowledge.document_vectors
USING hnsw (embedding vector_l2_ops);
```

Do not create multiple indexes merely to experiment unless necessary; each index increases storage footprint and write overhead. Create the index matching your primary query metric, then measure latency and recall.

PGvector supports exact nearest-neighbor search without an approximate index. HNSW and IVFFlat speed up approximate search while trading off some recall for speed:

| Option | Characteristics | When to consider |
|---|---|---|
| `NONE` | Exact search, full recall for the metric; can be slow on large data | Small datasets, baseline testing, or verifying exact ground-truth results |
| `HNSW` | Multi-layer graph, typically strong speed/recall; slower builds and higher memory than IVFFlat; no prior training required | Common choice when fast queries and frequent index updates are needed |
| `IVFFlat` | Partitions vectors into lists and probes a subset; faster builds and less memory than HNSW but lower speed/recall tradeoff | Large, stable datasets suitable for cluster training where memory must be constrained |

Spring AI's PGvector documentation notes that HNSW indexes on the `vector` type support up to 2,000 dimensions. If a model outputs more dimensions, evaluate alternative vector/index types and verify both extension and integration support before designing the schema. Do not assume simply raising `dimensions` is supported by every index.

## 6. Metadata indexing and filtered queries

Metadata often contains fields like `tenantId`, `status`, `documentType`, or `sourceId`. On large datasets, metadata filters can become a costly part of the query. The PGvector store translates Spring AI's portable filter expressions into PostgreSQL JSON path expressions.

You can consider expression indexes for frequently filtered scalar fields:

```sql
CREATE INDEX IF NOT EXISTS document_vectors_tenant_idx
ON knowledge.document_vectors ((metadata ->> 'tenantId'));

CREATE INDEX IF NOT EXISTS document_vectors_status_idx
ON knowledge.document_vectors ((metadata ->> 'status'));
```

These are examples of JSON expression indexes; there is no guarantee every filter generated by Spring AI will use them. Run `EXPLAIN (ANALYZE, BUFFERS)` on real queries to see which indexes the planner chooses. If heavy JSONB or containment queries are needed, evaluate switching metadata to `jsonb` with a GIN index in a custom schema, and verify `PgVectorStore` compatibility before adopting it.

Metadata used for filtering must be written from trusted sources. For example, `tenantId` must come from a server-side identity system; never treat client-supplied values as proof of access rights. Filters narrow query scope but do not replace authentication and authorization.

## 7. Custom schema, table, and column names

Spring AI allows configuring the schema name and table name. In Spring AI 2.1.0, you can rename the content, metadata, and embedding columns to integrate with an existing table; the `id` column name cannot be changed. Column names are unquoted, so PostgreSQL treats identifiers as lowercase; columns created with quoted mixed-case names are not supported.

Table/column naming configuration example:

```yaml
spring:
  ai:
    vectorstore:
      pgvector:
        schema-name: knowledge
        table-name: document_vectors
        content-field-name: body
        metadata-field-name: attributes
        embedding-field-name: vector_data
        schema-validation: true
```

With this configuration, the table must contain `id`, `body`, `attributes`, and `vector_data` with matching data types. If using auto-configuration, verify the exact property names in your starter/version. If constructing `PgVectorStore` via builder, the corresponding methods are `schemaName`, `vectorTableName`, `contentFieldName`, `metadataFieldName`, and `embeddingFieldName`.

`schema-validation=true` validates schema/table names and reduces the risk of misconfigured object names. It does not replace migrations or perform exhaustive validation of data types, dimensions, and index operator classes.

## 8. Schema initialization and migrations

Spring AI can create extensions, tables, and indexes when `initialize-schema` is enabled. In current releases, schema initialization is opt-in; the default is `false`. This puts structural changes under explicit application control.

In development environments, you can enable it:

```yaml
spring:
  ai:
    vectorstore:
      pgvector:
        initialize-schema: true
```

In production, manage DDL with Flyway/Liquibase or your organization's migration workflow. Never enable `remove-existing-vector-store-table` in environments containing data to preserve, as this property can drop the vector store table on application startup. Before changing dimensions, ID type, column names, or metadata schema, plan migrations and backups carefully.

A safe dimension-change workflow typically includes:

1. Select the new model and dimensions; confirm pgvector index limits.
2. Create a new table or schema with `embedding vector(n)` sized appropriately.
3. Create the index with the operator class matching the metric.
4. Re-embed source data using the single new embedding profile.
5. Compare row counts, metadata, dimensions, and retrieval results.
6. Cut the application over to the new index after verification, then schedule cleanup of the old index.

You cannot convert `vector(1536)` to `vector(1024)` merely via `ALTER COLUMN TYPE` while keeping existing vectors intact. Vectors must be regenerated with the new model/dimensions.

## 9. Verifying the schema after deployment

You can use the following PostgreSQL queries to verify structure and data:

```sql
-- Check columns and data types.
SELECT column_name, data_type, udt_name, is_nullable
FROM information_schema.columns
WHERE table_schema = 'knowledge'
  AND table_name = 'document_vectors'
ORDER BY ordinal_position;

-- Check installed extensions.
SELECT extname, extversion
FROM pg_extension
WHERE extname IN ('vector', 'hstore', 'uuid-ossp');

-- Check row counts and metadata.
SELECT COUNT(*) AS total_rows,
       COUNT(*) FILTER (WHERE content IS NULL) AS missing_content,
       COUNT(*) FILTER (WHERE metadata IS NULL) AS missing_metadata,
       COUNT(*) FILTER (WHERE embedding IS NULL) AS missing_embedding
FROM knowledge.document_vectors;

-- Check vector dimensions.
SELECT vector_dims(embedding) AS dimensions, COUNT(*)
FROM knowledge.document_vectors
GROUP BY vector_dims(embedding);
```

These queries use the default column names `content`, `metadata`, and `embedding`. If you configured custom column names, substitute your actual schema names. For tables created with Spring AI's default schema, the vector column has a fixed dimension so `vector_dims` results should be uniform.

Beyond DDL checks, ingest a few `Document` entries with deterministic IDs and metadata, then search with a semantically similar query. Verify that returned results carry the expected text, IDs, and metadata. Seeing rows in SQL does not prove embeddings were generated from the right model or data version.

## 10. Table design checklist

Before putting PGvector into operation, confirm:

- [ ] `id` has a type matching application-supplied IDs; if using UUID, every custom ID is a valid UUID.
- [ ] `content` holds clean chunk text with enough standalone context.
- [ ] `metadata` stores source, revision, position, and required filter fields with consistent data types.
- [ ] `embedding vector(n)` matches the exact dimensionality of `EmbeddingModel`.
- [ ] `distance-type` and the index operator class use the same metric.
- [ ] HNSW/IVFFlat/NONE is selected based on scale, write speed, memory, and retrieval quality.
- [ ] Schema/table/column names align between DDL and Spring AI configuration.
- [ ] Schema initialization and migrations are explicitly governed; table-drop options are never accidentally enabled.
- [ ] Tenant/filter checks and access controls are verified at the application layer.
- [ ] Backups, re-embedding workflows, and index cutover plans exist for model or dimension changes.

## 11. Conclusion

Spring AI's PGvector schema maps a `Document` into four components: `id` for identity, `content` for text, `metadata` for structured attributes, and `embedding vector(n)` for similarity search. Design must align ID type, metadata schema, dimensions, distance metric, and index operator class. In Spring AI 2.1.0, the default table uses UUID IDs, text content, JSON metadata, and vector embeddings; some column names can be customized while `id` keeps its name. Managing schemas through migrations, verifying mappings, and planning re-embedding for model changes keep vector data traceable, updatable, and reliably searchable.

## Official References

- [Spring AI PGvector VectorStore](https://docs.spring.io/spring-ai/reference/api/vectordbs/pgvector.html)
- [Spring AI PgVectorStore Builder API](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/vectorstore/pgvector/PgVectorStore.PgVectorStoreBuilder.html)
- [Spring AI PgVectorStore.PgIdType API](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/vectorstore/pgvector/PgVectorStore.PgIdType.html)
- [pgvector README — Vector types, operators and indexes](https://github.com/pgvector/pgvector/blob/master/README.md)
