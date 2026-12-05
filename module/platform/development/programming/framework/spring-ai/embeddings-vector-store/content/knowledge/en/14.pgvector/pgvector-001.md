# PostgreSQL Architecture with the pgvector Extension

PostgreSQL can store business data, document content, and vector embeddings in the same database management system. The pgvector extension adds the vector data type, distance metrics, and nearest-neighbor search indexes. Spring AI connects to this architecture via PgVectorStore, EmbeddingModel, and JDBC, enabling applications to add Documents, generate embeddings, perform similarity search, and filter metadata using familiar APIs.

This architecture is suitable when a system wants to keep structured data and vector data in the same PostgreSQL instance, leveraging existing transactions, SQL, JOINs, access controls, backups, and operational tooling. However, search performance depends on dimensionality, metric, index type, filters, and PostgreSQL configuration. It is important to understand which parts belong to PostgreSQL, which parts are added by pgvector, and which parts are handled by Spring AI.

After this lesson, you will be able to:

- Explain the roles of PostgreSQL, the pgvector extension, and Spring AI PgVectorStore.
- Describe the table structure storing ID, content, metadata, and embeddings.
- Understand the ingestion and similarity search flow via EmbeddingModel and JDBC.
- Distinguish between exact nearest-neighbor search and approximate search.
- Choose metrics and HNSW or IVFFlat indexes according to workload.
- Configure PgVectorStore, schema, and embedding dimensions.
- Identify the impact of metadata filters, multi-tenancy, and index limits.
- Operate, monitor, and secure a vector store in PostgreSQL.

## 1. PostgreSQL and pgvector are two different layers

PostgreSQL is a relational database management system. It manages databases, schemas, tables, transactions, roles, connections, WAL, replication, backups, and the SQL query optimizer.

pgvector is an extension installed into PostgreSQL. The extension adds the ability to store and compare vectors directly within PostgreSQL tables. It provides data types such as vector, distance operators, and access methods/indexes such as HNSW and IVFFlat for approximate search.

Spring AI PgVectorStore is an adapter at the application layer. It uses JDBC to read from and write to the vector table, coordinates with EmbeddingModel to convert text into vectors, and provides a common VectorStore API for Java code.

| Component | Responsibility |
|---|---|
| PostgreSQL | Data management, transactions, SQL, permissions, backups, and operations |
| pgvector | Vector type, distance operators, operator classes, and ANN indexes |
| Spring AI PgVectorStore | Maps Document/SearchRequest to JDBC operations and vector queries |
| Spring AI EmbeddingModel | Converts document content or queries into vectors |
| Spring Boot Application | Orchestrates ingestion, retrieval, authorization, and RAG business logic |

pgvector is not a standalone database or an external vector service. Vectors are stored in PostgreSQL tables and queried using SQL through operators provided by the extension.

## 2. Overall Architecture

A Spring AI system combining PostgreSQL and pgvector can be viewed as two flows: ingestion to generate and store vectors, and retrieval to find Documents matching a query.

~~~mermaid
flowchart TB
    subgraph APP["Spring Boot + Spring AI Application"]
        A[DocumentReader / Business Source]
        B[Normalization and chunking]
        C[EmbeddingModel]
        D[PgVectorStore]
        E[SearchRequest]
        F[Result Documents / RAG]
    end
    subgraph PG["PostgreSQL"]
        G[Table: id, content, metadata, embedding]
        H[pgvector extension]
        I[HNSW / IVFFlat index]
        J[SQL, transaction, role, backup]
    end
    A --> B --> C --> D
    D --> G
    G --- H
    H --- I
    J --- G
    E --> D
    D --> F
~~~

On the write path, PgVectorStore receives Documents, requests EmbeddingModel to generate vectors, and writes the ID, content, metadata, and embedding into PostgreSQL. On the read path, SearchRequest contains query text, topK, threshold, and filter. PgVectorStore generates the query embedding, executes a similarity query on pgvector, and maps the resulting rows into Documents.

The key point is that PostgreSQL stores vectors alongside related data. The application can JOIN metadata or business tables, apply transactions, and use familiar PostgreSQL administration tools. However, the extension and vector indexes still require separate configuration; not every regular SQL query automatically utilizes a vector index.

## 3. What does the pgvector extension add?

After installing the extension on the PostgreSQL server, you need to enable the extension in each database that will use it:

~~~sql
CREATE EXTENSION IF NOT EXISTS vector;
~~~

Spring AI PgVectorStore currently requires the database to have the vector, hstore, and uuid-ossp extensions. vector provides the vector data type and vector operations; uuid-ossp can provide the UUID generation function used in the default schema; hstore is one of the integration prerequisites. Installing the extension on the server and running CREATE EXTENSION inside a database are two distinct operations.

~~~sql
CREATE EXTENSION IF NOT EXISTS vector;
CREATE EXTENSION IF NOT EXISTS hstore;
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
~~~

The extensions must be available in the PostgreSQL instance and enabled in the target database. The deployment account needs appropriate privileges to install extensions and create schemas/indexes. In centrally managed environments, a DBA may pre-install the extensions and grant privileges for the application role to use the created objects.

### 3.1. The vector data type

pgvector adds the vector(n) type, where n is the number of dimensions. For example:

~~~sql
CREATE TABLE sample_embeddings (
    id BIGSERIAL PRIMARY KEY,
    embedding VECTOR(3)
);

INSERT INTO sample_embeddings (embedding)
VALUES ('[0.1, 0.2, 0.3]');
~~~

Real-world vectors can have hundreds or thousands of dimensions depending on the embedding model. The dimensionality of every vector in a column constrained as vector(n) must match n. PostgreSQL also supports other pgvector vector types such as halfvec, bit, and sparsevec, each with its own storage characteristics and index limits.

For standard float embeddings, vector is the common starting type. Do not choose dimensions based on SQL examples; take the exact dimensions from the model in use.

### 3.2. Distance operators

pgvector provides operators to order vectors by proximity:

| Operator | Metric | Meaning when sorted ascending |
|---|---|---|
| <-> | Euclidean / L2 distance | Smaller distance means closer |
| <#> | Negative inner product | More negative value corresponds to larger inner product |
| <=> | Cosine distance | Smaller cosine distance means closer |
| <+> | L1 distance | Smaller Manhattan distance means closer |
| <~> | Hamming distance for binary vectors | Fewer differing bits means closer |
| <%> | Jaccard distance for binary vectors | Smaller Jaccard distance means closer |

For text embeddings, cosine distance is a common choice. If vectors are normalized to unit length, inner product or L2 can produce equivalent ordering under the corresponding mathematical conditions. Use the recommended metric for the model and keep the same metric at both index creation and query time.

The <#> operator returns the negative inner product because PostgreSQL requires an operator usable with ascending index scans. If you need a positive inner product value for display, negate the result.

## 4. Storage table of Spring AI PgVectorStore

Spring AI uses a table to store the three main parts of a Document along with its vector embedding:

- id: Document identifier.
- content: text of the Document or chunk.
- metadata: additional key-value attributes.
- embedding: vector generated by EmbeddingModel.

The default schema illustrated in Spring AI documentation is as follows:

~~~sql
CREATE TABLE IF NOT EXISTS vector_store (
    id UUID DEFAULT uuid_generate_v4() PRIMARY KEY,
    content TEXT,
    metadata JSON,
    embedding VECTOR(1536)
);

CREATE INDEX ON vector_store
USING HNSW (embedding vector_cosine_ops);
~~~

1536 is only an example dimension count. The column must match the actual embedding model. Spring AI can infer dimensions from EmbeddingModel if not explicitly configured; when changing dimensions, the vector column schema needs to be recreated or migrated according to the new design.

metadata in the default schema from Spring AI documentation is of type JSON. PostgreSQL also has JSONB with distinct storage and indexing behavior. If you design the table yourself or change the metadata column type, verify compatibility with the PgVectorStore version and how the integration generates filters.

### 4.1. One row corresponds to one Document

For example, a row can represent a chunk:

| Column | Example |
|---|---|
| id | c45d... |
| content | Administrators can revoke access permissions... |
| metadata | {"tenant_id":"tenant-42","source_id":"policy-01","chunk_index":3} |
| embedding | [0.012, -0.034, ...] |

A long document is typically split into multiple chunks before writing. Each chunk has its own ID, its own content, and metadata pointing back to the source document. This allows retrieving specific passages instead of always returning the entire document.

### 4.2. Stable identifiers

Stable IDs allow the pipeline to update the same Document when ingestion re-runs. If random UUIDs are generated on every reload, old versions may remain in the table and appear in search results.

For a document with multiple chunks, IDs can be derived from source ID, version, and chunk index, or a content hash. A strategy is needed to delete old chunks when the document structure changes.

## 5. How does PostgreSQL perform similarity search?

Given a query vector, pgvector can sort rows by a distance operator and limit results using LIMIT.

Example finding the five closest vectors to the query vector by cosine distance:

~~~sql
SELECT
    id,
    content,
    metadata,
    embedding <=> '[0.1, 0.2, 0.3]'::vector AS distance
FROM vector_store
ORDER BY embedding <=> '[0.1, 0.2, 0.3]'::vector
LIMIT 5;
~~~

The three-dimensional vector in the example only illustrates syntax. It does not match the VECTOR(1536) column in the schema example. In a real application, the query vector must have the same dimensions as the column and must be bound via JDBC in the manner supported by the driver/integration.

<=> returns cosine distance, so smaller values indicate closer matches. To compute cosine similarity for display, you can take 1 - distance. When an index is needed, keep the operator expression directly in ORDER BY and LIMIT following the pattern supported by pgvector; wrapping the expression in another transformation may prevent the planner from using the right index.

### 5.1. Exact nearest-neighbor search

When no suitable ANN index exists, pgvector can perform exact nearest-neighbor search by computing distances against the entire set of candidate vectors. This approach has exact recall for the given metric and query conditions, but cost grows with the number of rows and dimensions.

Exact search is useful when:

- The dataset is still small.
- Ground-truth results are needed as an evaluation baseline.
- The query has a highly selective filter leaving few remaining rows.
- Accuracy matters more than latency.

It is not always necessary to create an ANN index right at the start. Measure latency and resource usage at actual data scale before deciding.

### 5.2. Approximate nearest-neighbor search

An ANN index reduces the number of vectors that must be examined by building a search structure. It trades some recall for speed and resource efficiency. Results may differ from exact search because the algorithm only traverses an approximate candidate set.

pgvector supports two common index types: HNSW and IVFFlat. Creating an index requires choosing the operator class corresponding to the metric used in queries.

## 6. HNSW and IVFFlat

The two index types have different characteristics and costs:

| Criterion | HNSW | IVFFlat |
|---|---|---|
| Structure | Multi-layer graph | Partitions vectors into lists/clusters |
| Index build | Slower, uses more memory | Typically builds faster and uses less memory |
| Data preparation | Can create index when table is empty | Should be created after table has representative data |
| Querying | Usually has a good speed-recall tradeoff | Must choose appropriate number of lists and probes |
| Query tuning | hnsw.ef_search and iterative scan | ivfflat.probes and iterative scan |
| Best suited for | Workloads needing good recall and frequent data changes | Workloads with relatively stable data distribution needing lower index build cost |

### 6.1. Creating an HNSW index

Example index for cosine distance:

~~~sql
CREATE INDEX vector_store_embedding_hnsw_idx
ON vector_store
USING HNSW (embedding vector_cosine_ops);
~~~

Commonly used operator classes:

| Metric | Query operator | Operator class |
|---|---|---|
| L2 | <-> | vector_l2_ops |
| Inner product | <#> | vector_ip_ops |
| Cosine | <=> | vector_cosine_ops |
| L1 | <+> | vector_l1_ops |

HNSW has index build parameters such as m and ef_construction. m controls the maximum number of connections per layer; ef_construction controls the size of the dynamic candidate list during graph construction. Increasing these parameters can improve recall at the cost of longer build time, slower writes, or larger size.

At query time, hnsw.ef_search controls the size of the candidate search list. Increasing the value typically improves recall but increases query time. You can use SET LOCAL inside a transaction to apply the setting for a single query instead of changing the entire session.

### 6.2. Creating an IVFFlat index

Example:

~~~sql
CREATE INDEX vector_store_embedding_ivfflat_idx
ON vector_store
USING IVFFlat (embedding vector_cosine_ops)
WITH (lists = 100);
~~~

IVFFlat partitions vectors into lists through a clustering process. At query time, ivfflat.probes determines how many lists are probed. Probing more lists usually increases recall but increases search time.

Create IVFFlat after the table has enough data to represent the vector distribution. If created when the table has too little data, clustering quality may be poor. After data grows or distribution shifts significantly, re-evaluate the number of lists, probes, and whether to rebuild the index.

### 6.3. Choosing an index type in Spring AI

PgVectorStore supports NONE, HNSW, and IVFFlat options via the index-type configuration. NONE uses exact search without relying on an ANN index created by PgVectorStore; HNSW is the default in current documentation; IVFFlat is suitable when the operations team wants to control the list/probe strategy.

Choose the index by benchmarking on representative queries. Do not decide based solely on row count, because vector length, filter selectivity, update frequency, RAM, and recall targets all affect the outcome.

## 7. Dimension limits and vector types

The model's dimensionality must be compatible with the column and index. pgvector has different limits between storage types and index types. According to current pgvector documentation, HNSW/IVFFlat support up to 2,000 dimensions for vector, 4,000 dimensions for halfvec, and 64,000 dimensions for bit; sparsevec has its own limit on non-zero elements. These limits depend on data type, index type, and extension version.

This means a vector might be storable in a column yet unable to be indexed by ANN under the same type. If a model returns dimensions exceeding the chosen index limit, evaluate one of these options:

- Use a model or configure lower dimensions if the model supports it.
- Use the halfvec type or a quantization strategy if appropriate.
- Use an expression index or custom SQL if the integration supports it.
- Use exact search or another index strategy when scale allows.

Do not truncate vectors or pad with zeros to make dimensions fit the column. Doing so breaks the embedding space and renders similarity results meaningless.

## 8. Integrating Spring AI PgVectorStore

Spring AI provides a starter for PostgreSQL/pgvector:

~~~xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-vector-store-pgvector</artifactId>
</dependency>
~~~

With Gradle:

~~~groovy
dependencies {
    implementation 'org.springframework.ai:spring-ai-starter-vector-store-pgvector'
}
~~~

Dependency versions should be managed by the Spring AI BOM matching the project's Spring Boot/Spring AI version. The application also needs an EmbeddingModel implementation, such as the starter for the embedding provider in use.

### 8.1. Connection and PgVectorStore configuration

Example application.yml:

~~~yaml
spring:
  datasource:
    url: jdbc:postgresql://localhost:5432/knowledge
    username: \${DB_USERNAME}
    password: \${DB_PASSWORD}
  ai:
    vectorstore:
      pgvector:
        initialize-schema: true
        index-type: HNSW
        distance-type: COSINE_DISTANCE
        dimensions: 1536
        max-document-batch-size: 256
        schema-name: public
        table-name: vector_store
        schema-validation: true
~~~

These values are examples for a development environment. dimensions must equal the dimensionality of the EmbeddingModel. If unconfigured, PgVectorStore can obtain dimensions from the provided model. max-document-batch-size limits the number of Documents processed in a single batch, not the token limit of the embedding provider.

initialize-schema currently defaults to false; the application must explicitly enable it via property or constructor if you want PgVectorStore to create the required schema and extensions. In production, many teams manage extensions, tables, and indexes via Flyway/Liquibase or dedicated migrations, then let the application use the prepared schema.

Do not enable remove-existing-vector-store-table in environments with data that must be preserved. This option can drop the existing vector table on startup. When using a custom schema/table, consider enabling schema-validation so the integration verifies that the schema/table names are valid and exist.

### 8.2. Writing Documents to PostgreSQL

When calling vectorStore.add(documents), PgVectorStore coordinates with EmbeddingModel to generate vectors and write the Documents:

~~~java
import java.util.List;
import java.util.Map;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.stereotype.Service;

@Service
public class KnowledgeIngestionService {

    private final VectorStore vectorStore;

    public KnowledgeIngestionService(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    public void indexPolicy(String policyId, String tenantId, String content) {
        Document document = new Document(
            content,
            Map.of(
                "source_type", "policy",
                "source_id", policyId,
                "tenant_id", tenantId
            )
        );

        vectorStore.add(List.of(document));
    }
}
~~~

The example illustrates a short Document. For long documents, chunk them before writing and attach stable IDs and metadata such as source_id, chunk_index, and version to update or delete the right segments.

### 8.3. Searching Documents

VectorStore.similaritySearch takes a SearchRequest. Given query text, PgVectorStore uses the configured EmbeddingModel to create the query vector, then executes the search:

~~~java
SearchRequest request = SearchRequest.builder()
    .query("Access revocation procedure")
    .topK(5)
    .similarityThreshold(0.72)
    .filterExpression("tenant_id == 'tenant-42' && source_type == 'policy'")
    .build();

List<Document> results = vectorStore.similaritySearch(request);
~~~

topK is the maximum number of results requested. Threshold and filter may cause the actual number of returned results to be fewer than K. Spring AI metadata filters are translated by PgVectorStore into PostgreSQL JSON path expressions. For multi-tenant applications, the tenant ID must come from the server-side security context, not directly from user-supplied queries or request bodies.

### 8.4. Upserting pre-computed embeddings

In some pipelines, the application already generated embeddings in another system or needs separate control over the embedding process. PgVectorStore supports upsert(List<EmbeddedDocument>), allowing content to be written along with the supplied vectors. Using stable IDs enables rewriting with the same ID to replace the existing row instead of creating duplicates.

## 9. Metadata filters and SQL

One benefit of storing vectors in PostgreSQL is the ability to combine similarity search with metadata predicates. Metadata often contains tenant, document type, status, source, and update timestamp.

Illustrative SQL example:

~~~sql
SELECT id, content, metadata
FROM vector_store
WHERE metadata ->> 'tenant_id' = 'tenant-42'
  AND metadata ->> 'source_type' = 'policy'
ORDER BY embedding <=> '[0.1, 0.2, 0.3]'::vector
LIMIT 5;
~~~

The three-dimensional query vector is for illustration only. In a real application, the dimensions must match the schema. The exact SQL generated by PgVectorStore may differ; Spring AI uses its own filter translator to convert Filter.Expression into PostgreSQL JSON path expressions.

When filters are frequent predicates, design appropriate indexes for metadata. With a self-managed schema using JSONB, you can consider GIN indexes or expression indexes on queried paths. If using Spring AI's default JSON column, verify the column type and how the translator builds expressions before applying indexes. Do not create an index just because a field exists; indexes increase storage footprint and write cost.

## 10. Filters and ANN indexes can affect result count

With exact search, PostgreSQL can apply the WHERE clause and compute distances over the matching rows. With an ANN index, pgvector may scan the vector index first and apply the filter afterward. Therefore, a highly selective filter can leave fewer results than topK.

For example, if a filter matches only 10% of records, a single ANN scan with a small candidate list might leave only a few rows after filtering. This is not necessarily a bug in SearchRequest; it may be a consequence of filter ordering and the number of candidates inspected by the index.

Starting with pgvector 0.8.0, iterative index scans can continue scanning the index when filtering leaves too few results, until enough results are found or a scan limit is reached. HNSW provides hnsw.iterative_scan; IVFFlat provides ivfflat.iterative_scan. Specific settings must be applied in the proper transaction/session scope and tested on the running extension version.

For multi-tenant workloads:

- Attach tenant metadata to every Document starting at ingestion.
- Always apply the server-side tenant filter on every query.
- Create indexes on frequently filtered metadata fields when appropriate.
- Consider partitioning by tenant or separating tables when dedicated isolation and performance are needed.
- Evaluate recall per tenant; a shared ANN index can let vectors from other tenants affect speed and recall.

A metadata filter is a query predicate, not an automatic replacement for authorization. Protect search, update, and delete operations; never allow clients to omit or alter authorization filters.

## 11. Combining pgvector with SQL and business data

Because vectors live inside PostgreSQL, applications can combine similarity results with other relational data. For example, a chunk having source_id pointing to a business document table:

~~~sql
SELECT
    vs.id,
    vs.content,
    vs.metadata,
    d.title,
    d.status
FROM vector_store vs
JOIN knowledge_document d
  ON d.id = (vs.metadata ->> 'source_id')::uuid
WHERE d.status = 'PUBLISHED'
ORDER BY vs.embedding <=> :query_vector
LIMIT 10;
~~~

This query illustrates a schema with UUID-formatted source_id. Validate data before casting and use parameter binding for the query vector. In real systems, if JOINs and business filters are complex, a dedicated SQL repository may be needed rather than trying to express everything through VectorStore.similaritySearch.

PostgreSQL also provides full-text search. You can combine full-text and vector retrieval into hybrid search, then merge rankings with Reciprocal Rank Fusion (RRF) or a reranker. This helps when queries contain identifiers, exact terms, or proper nouns that semantic search alone might rank poorly.

## 12. Operating PostgreSQL with pgvector

### 12.1. Connection pool and transactions

PgVectorStore uses JDBC and therefore shares the connection pool and connection limits with the rest of the application. If ingestion generates embeddings slowly or sends large batches, do not hold a database transaction open for the duration of external model calls. Separate embedding generation from database writes when needed to avoid holding connections for too long.

Size batches appropriately for:

- Token limits and rate limits of the EmbeddingModel.
- max-document-batch-size of PgVectorStore.
- JVM memory and JDBC payload size.
- Transaction duration and PostgreSQL write load.

Larger batches reduce round-trips but can increase memory usage and processing time. Benchmark using realistic chunk lengths and document counts.

### 12.2. Building and maintaining indexes

Creating HNSW on a large table can consume significant time and RAM. pgvector uses maintenance_work_mem during index builds; setting it too high can exhaust server memory. In production, indexes can be created with CREATE INDEX CONCURRENTLY to minimize write blocking, subject to the transaction constraints of that statement.

After bulk data loads, run ANALYZE so the planner has accurate statistics. Monitor index creation progress through PostgreSQL progress views. With HNSW, VACUUM operations can take time; pgvector documentation suggests considering REINDEX before VACUUM in certain maintenance scenarios.

### 12.3. Measuring query performance

Use EXPLAIN (ANALYZE, BUFFERS) to confirm whether PostgreSQL uses the intended vector index and metadata indexes:

~~~sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT id, content
FROM vector_store
ORDER BY embedding <=> :query_vector
LIMIT 10;
~~~

Monitor:

- Similarity search p50, p95, and p99 latency.
- Rows scanned and rows returned.
- Ratio of queries with metadata filters.
- ANN recall compared to exact search.
- Table, vector index, and metadata index sizes.
- Index build time, insert/upsert/delete throughput, and RAM usage.
- Connection pool wait times, CPU, I/O, and PostgreSQL cache hit ratio.

Do not evaluate ANN solely on latency. Compare results against exact search on a representative query set to measure recall degradation.

### 12.4. Backup, WAL, and recovery

Vector and Document data are PostgreSQL data and should be included in the database's backup/restore, replication, and point-in-time recovery strategy. When restoring to a new instance, ensure a compatible pgvector version is available and the extension is installed/enabled in the target database.

ANN indexes can be rebuilt from vector data if needed, but doing so consumes resources and time. Disaster recovery plans should account for index rebuild time and post-recovery query quality verification.

## 13. Security and schema governance

A PostgreSQL architecture shared between business data and vectors requires database-level access management:

- Use separate roles for the application and for migrations/DBA tasks.
- Grant only necessary privileges on schemas and vector tables.
- Do not use a superuser account in the application.
- Protect connection credentials via a secret manager or environment variables.
- Use TLS when connecting over untrusted networks.
- Control access to native JdbcTemplate since it can execute broader SQL than the VectorStore API.
- Keep tenant/access metadata consistent and test data isolation.

When using a custom schema/table, enable schema-validation where appropriate and verify column names. According to Spring AI documentation, the id column name cannot be changed via field-name properties; column names are unquoted and PostgreSQL treats them as lowercase. Column names created with quoted mixed-case identifiers are not supported by these field-name settings.

In production, manage extensions, tables, constraints, and indexes using versioned migrations. Avoid having multiple application instances concurrently attempt unintended schema modifications on startup.

## 14. When is PostgreSQL + pgvector a good fit?

| Scenario | Fit | Reason |
|---|---|---|
| Application already uses PostgreSQL for business data | High | Leverages existing infrastructure and operational model |
| Need to JOIN vector results with relational data | High | SQL and transactions reside in the same DBMS |
| Medium or large data, workload can be benchmarked and tuned | High | HNSW/IVFFlat provide ANN support |
| Want to keep permissions, backups, and monitoring in PostgreSQL | High | Avoids needing a separate vector service for baseline use cases |
| Need to scale vector search independently at massive scale | Needs evaluation | May require partitioning, replicas, sharding, or a specialized service |
| Need specialized native vector database features | Needs evaluation | pgvector has its own feature scope and indexing approach |
| Embedding dimensions exceed chosen index limit | Needs design | Must evaluate halfvec, quantization, dimensionality reduction, or exact search |

The choice should not rely on vector count alone. Consider dimensions, metadata size, write rate, query concurrency, filter selectivity, target recall, RAM capacity, and PostgreSQL operational expertise.

## 15. Common pitfalls

| Pitfall | Consequence | Mitigation |
|---|---|---|
| Treating pgvector as a standalone database | Misconfiguring where extensions are installed and managed | Install the extension in PostgreSQL and enable it per database |
| Forgetting to enable vector or Spring AI prerequisites | PgVectorStore fails to create or query the schema | Verify extensions before application startup |
| Leaving initialize-schema at default and expecting auto-creation | Tables/indexes do not appear | Explicitly enable initialization or run migrations |
| Using dimensions different from the model | Write/query errors or incompatible vectors | Lock embedding profile and schema to the same dimensionality |
| Choosing an operator class mismatched with the metric | Index unused or wrong query strategy | Pair each distance operator with its matching operator class |
| Creating IVFFlat before table has representative data | Poor recall | Load data first, then create/tune the index |
| Measuring only latency without measuring recall | Fast ANN that misses relevant documents | Compare against exact search on a benchmark query set |
| Filtering tenant after ANN without considering scan behavior | Returning fewer results than topK | Evaluate iterative scans, metadata indexes, and partitioning |
| Calling the model inside a long transaction | Holding connections and locks too long | Separate embedding generation from write transactions |
| Using remove-existing-vector-store-table in the wrong environment | Loss of vector data | Never enable table-drop options on data that must be kept |
| Lacking an extension/index backup plan | Recovery completes but search is not ready | Prepare extensions and allocate time for index rebuilds |

## Key Takeaways

- PostgreSQL manages the database; pgvector adds vector types, operators, and indexes; Spring AI PgVectorStore connects those pieces via JDBC.
- A vector store row typically contains ID, content, metadata, and embedding.
- EmbeddingModel generates vectors; pgvector stores and searches them.
- Exact search provides exact recall by default; HNSW and IVFFlat trade some recall for speed.
- Metric and operator class must match: cosine uses <=> and vector_cosine_ops, L2 uses <-> and vector_l2_ops, inner product uses <#> and vector_ip_ops.
- Dimensions must be consistent across model, column, and index; index limits vary by vector type and pgvector version.
- Spring AI currently requires enabling schema initialization explicitly; initialize-schema defaults to false.
- Metadata filters are translated to PostgreSQL JSON paths; filtered ANN queries may return fewer results if scans do not inspect enough candidates.
- Benchmark both latency and recall, use EXPLAIN, and manage migrations, backups, roles, and tenant scope.

## References

- [Spring AI Reference – PGvector](https://docs.spring.io/spring-ai/reference/api/vectordbs/pgvector.html): starter, extension prerequisites, schema, PgVectorStore configuration, metadata filters, and native JDBC client.
- [Spring AI Reference – Vector Databases](https://docs.spring.io/spring-ai/reference/api/vectordbs.html): VectorStore API, Document, SearchRequest, EmbeddingModel, and retrieval.
- [pgvector – Official README](https://github.com/pgvector/pgvector): vector types, operators, exact search, HNSW, IVFFlat, filtering, iterative scans, and operations.
