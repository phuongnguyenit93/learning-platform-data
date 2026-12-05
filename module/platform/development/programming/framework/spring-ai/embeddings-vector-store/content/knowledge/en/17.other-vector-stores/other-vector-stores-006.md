# Weaviate with Appropriate Schemas, Properties, and Vector Configurations

Weaviate stores data as objects inside collections. Each collection defines properties, how vectors are generated or supplied, the vector index type, the distance metric, and operational options such as multi-tenancy. A well-designed schema keeps stored data consistent, ensures filters work accurately, and provides stable vector search performance.

In Spring AI, `WeaviateVectorStore` connects an application to Weaviate via the `VectorStore` abstraction. Applications can use a Spring AI `EmbeddingModel` to generate vectors and send those vectors alongside `Document`s to Weaviate. When designing a collection, ensure the Weaviate schema matches the application's `Document` structure, metadata, and embedding strategy.

## 1. Collections, Objects, and Schemas in Weaviate

Weaviate organizes data into collections. In older schema APIs, collections were represented using the concept of classes; consequently, Spring AI documentation and some adapter properties still use the name `object-class`. A collection defines the data types of its objects and how Weaviate stores, indexes, and retrieves them.

An object may include:

- Properties such as title, content, category, source, and createdAt.
- One or more vector embeddings.
- System metadata such as UUID and creation/update timestamps.
- A tenant identifier if the collection enables multi-tenancy.

For example, a `KnowledgeChunk` collection might store individual chunked passages:

~~~text
Collection: KnowledgeChunk
  Object A
    content = "Configuring PostgreSQL connection..."
    meta_documentId = "database-guide"
    meta_category = "database"
    vector = [0.12, -0.08, ...]

  Object B
    content = "Setting up connection pool..."
    meta_documentId = "database-guide"
    meta_category = "database"
    vector = [0.03, 0.42, ...]
~~~

The collection schema describes the structure and index settings. Objects are the actual data records belonging to that collection. Do not confuse a collection with an object or with the metadata of a single Spring AI `Document`.

## 2. Main Components of a Collection Schema

A collection definition can include the following components:

| Component | Function |
|---|---|
| Name/class | Collection name |
| Description | Describes intended usage |
| Properties | Declares fields and their data types |
| Vectorizer/vector config | Specifies how vectors are generated or declares application-supplied vectors |
| Vector index type | Selects HNSW, Flat, Dynamic, or other version-supported types |
| Vector index config | Configures distance metric and index parameters |
| Inverted index config | Configures indexes for filtering and keyword search |
| Multi-tenancy config | Enables tenant-level data isolation |
| Replication/sharding config | Controls sharding and replication across the cluster |

Example REST JSON schema using the class-based layout:

~~~json
{
  "class": "KnowledgeChunk",
  "description": "Document chunks used for semantic retrieval",
  "vectorizer": "none",
  "vectorIndexType": "hnsw",
  "vectorIndexConfig": {
    "distance": "cosine",
    "efConstruction": 128,
    "maxConnections": 32
  },
  "properties": [
    {
      "name": "content",
      "dataType": ["text"],
      "indexSearchable": true,
      "indexFilterable": false
    },
    {
      "name": "meta_documentId",
      "dataType": ["text"],
      "indexFilterable": true,
      "indexSearchable": false
    },
    {
      "name": "meta_category",
      "dataType": ["text"],
      "indexFilterable": true,
      "indexSearchable": false
    },
    {
      "name": "meta_year",
      "dataType": ["int"],
      "indexFilterable": true,
      "indexRangeFilters": true
    }
  ]
}
~~~

This illustrates a REST schema definition; with newer Weaviate clients, collection configuration can be expressed via the corresponding client API. Available parameters and schema mutability depend on the Weaviate version.

Collection/class names conventionally use PascalCase and property names use lowercase per Weaviate conventions. Spring AI uses the default class name `SpringAiWeaviate`; if you use a different collection, `object-class` must match the created collection name.

## 3. Designing Properties and Data Types

Properties specify what data is stored with each object. Choose data types based on how the application writes and queries fields.

| Data Type | Use Case |
|---|---|
| `text` | Content, titles, category names |
| `int` | Counts, years, levels |
| `number` | Scores, decimal values |
| `boolean` | Active/published flags |
| `date` | Creation timestamps, effective dates |
| `uuid` | Business identifiers |
| `text[]` | Lists of tags or keywords |

Example chunk metadata:

~~~json
{
  "content": "Connection pools allow reusing database connections...",
  "meta_documentId": "database-guide",
  "meta_version": 4,
  "meta_language": "vi",
  "meta_isPublished": true
}
~~~

In practice, decide upfront which metadata fields need filtering. Do not store every value as `text`: if you need year-range filtering or numeric comparisons, use an appropriate numeric type. Values written from Spring AI must be compatible with the property types declared in Weaviate.

### Indexing Properties for Filtering and Keyword Search

Weaviate maintains inverted indexes for filtering and keyword search. Common settings include:

- `indexFilterable`: creates an index for filtering on the property.
- `indexSearchable`: creates an index for full-text keyword search on `text` properties.
- `indexRangeFilters`: enables range filtering for supported data types and versions.

Not every property needs every index type. Long chunk content may need `indexSearchable` for keyword search; `documentId` or tenant metadata typically needs `indexFilterable`; display-only fields may not need search indexes at all.

Indexes speed up queries but consume memory and disk space. Enable indexes based on actual workload requirements rather than indexing every field by habit.

## 4. Choosing a Vectorizer: Should Weaviate or Spring AI Generate Vectors?

Weaviate can integrate with model providers to vectorize properties automatically. Alternatively, an application can compute embeddings externally and pass vectors into Weaviate; this is commonly called bring-your-own-vectors.

With Spring AI's `WeaviateVectorStore`, the application provides an `EmbeddingModel`. When `VectorStore.add(documents)` is called, Spring AI computes embeddings and sends both data and vectors to Weaviate. In this model, the collection should be configured to accept application-provided vectors, typically setting vectorizer to `none`.

Spring AI embedding flow:

~~~mermaid
flowchart TD
    A["Document + metadata"] --> B["Spring AI EmbeddingModel"]
    B --> C["Embedding vector"]
    A --> D["WeaviateVectorStore"]
    C --> D
    D --> E["Weaviate collection"]
    F["Query text"] --> G["Spring AI EmbeddingModel"]
    G --> H["Query vector"]
    H --> I["Weaviate vector search"]
    E --> I
    I --> J["Result Documents"]
~~~

If a server-side vectorizer is enabled while the application also submits vectors, understand the collection and adapter behavior to avoid double-vectorization or inconsistent vectors. Never configure Weaviate to use model A while Spring AI uses model B and assume the two vectors inhabit the same space.

When switching embedding models, check dimensions, metrics, named vectors, and compatibility with existing stored data. If the new model produces a different embedding space, create a new collection/version, re-ingest vectors, and switch queries after verification.

## 5. Single Vector or Multiple Named Vectors?

A collection can use a single default vector or multiple named vectors. Named vectors allow the same object to carry distinct embeddings, each with its own vectorizer, source properties, index, and settings.

For example, a document might carry:

- `title_vector`: embedding derived solely from the title.
- `content_vector`: embedding derived from the body content.
- `title_country_vector`: embedding combining title and country.

Named vectors are useful when one object must be queried from multiple perspectives. However, the application must specify the vector name on writes and queries. Not every abstraction or Spring AI adapter version exposes all of Weaviate's named-vector parameters.

With `WeaviateVectorStore`, inspect the API and options for your exact version before designing a multi-named-vector collection. If the adapter only operates on the default vector, you may need the native Weaviate client or a custom adapter to target specific vector names.

## 6. Choosing the Right Vector Index

Weaviate supports several vector index types depending on version and configuration:

| Index | Characteristics | When to Consider |
|---|---|---|
| HNSW | Graph-based ANN, fast retrieval on large datasets | Default choice for most workloads |
| Flat | Linear comparison, no ANN graph overhead | Small datasets or tenant shards with few objects |
| Dynamic | Can switch from Flat to HNSW at a threshold | Growing workloads; check feature status in your version |
| HFresh | Newer index type optimized for specific workloads | Select only when supported by your version and metric |

HNSW is typically the default choice for collections with many objects. Flat can fit small collections or small tenant shards where graph maintenance overhead is disproportionate to data size.

Dynamic and HFresh carry specific version requirements. Do not assume every Weaviate Cloud cluster or self-hosted release supports them identically.

### HNSW Parameters

Key parameters:

| Parameter | Meaning | Trade-off |
|---|---|---|
| `maxConnections` | Maximum connections per node in the graph | Higher values can boost recall at the cost of RAM |
| `efConstruction` | Candidate list size when building the graph | Higher values improve graph quality but increase ingestion time |
| `ef` | Search list size at query time | Higher values generally increase both recall and latency |
| `dynamicEfMin` / `dynamicEfMax` | Bounds for dynamic `ef` where supported | Controls search cost per workload |

Do not blindly copy HNSW parameters from another environment without re-measuring. Dimensions, vector count, data distribution, metric, and hardware all affect behavior.

## 7. Choosing a Distance Metric and Understanding Score Direction

Weaviate supports distance metrics such as `cosine`, `dot`, `l2-squared`, `hamming`, and `manhattan`, depending on the index type.

| Metric | Meaning | Better Value |
|---|---|---|
| `cosine` | Angular distance, typically `1 - cosine similarity` | Lower |
| `dot` | Negative dot product | Lower |
| `l2-squared` | Squared Euclidean distance | Lower |
| `hamming` | Number of differing dimensions in binary vectors | Lower |
| `manhattan` | Sum of absolute differences across dimensions | Lower |

In Weaviate, smaller distances indicate closer vectors. For `cosine`, `0` means two vectors point in the same direction; values approach `2` when vectors point in opposite directions. For `dot`, Weaviate uses the negative dot product so that lower distances consistently mean closer matches.

The metric configuration must match how `EmbeddingModel` generates vectors and how the application interprets scores. Never compare Weaviate's native distance directly against similarity scores normalized by a different adapter. In Spring AI, verify how the adapter converts distances to `Document` scores and applies similarity thresholds in your running version.

## 8. Configuring Spring AI WeaviateVectorStore

Spring AI 2.1.0 documentation provides both a manual integration module and a Spring Boot auto-configuration starter.

Dependency for manual integration:

~~~xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-weaviate-store</artifactId>
</dependency>
~~~

Starter for Spring Boot auto-configuration:

~~~xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-vector-store-weaviate</artifactId>
</dependency>
~~~

Manage Spring AI versions through your project's BOM. Do not mix artifact names from older documentation with newer starters.

Connection configuration in `application.yml`:

~~~yaml
spring:
  ai:
    vectorstore:
      weaviate:
        host: "@@WEAVIATE_HOST@@"
        scheme: https
        api-key: "@@WEAVIATE_API_KEY@@"
        object-class: KnowledgeChunk
        content-field-name: content
        meta-field-prefix: meta_
        consistency-level: QUORUM
        filter-field:
          documentId: text
          category: text
          year: number
    openai:
      api-key: "@@OPENAI_API_KEY@@"
~~~

Key properties:

| Property | Meaning | Default |
|---|---|---|
| `host` | Weaviate server host | `localhost:8080` |
| `scheme` | Connection protocol | `http` |
| `api-key` | Weaviate API key if required | Empty |
| `object-class` | Collection/class storing `Document`s | `SpringAiWeaviate` |
| `content-field-name` | Property name holding content | `content` |
| `meta-field-prefix` | Prefix for metadata properties | `meta_` |
| `consistency-level` | Consistency level for reads/writes | `ONE` |
| `filter-field.<name>` | Declares metadata fields permitted for filtering and their types | None |

Metadata filter fields must be declared with the right type. For instance, `documentId` and `category` are `text`, while `year` is `number`. The metadata prefix in the schema must match `meta-field-prefix`. For pre-created collections, ensure the corresponding properties already exist with compatible types.

Weaviate's API key and the `EmbeddingModel` API key are separate credentials. Store them in a secret manager or environment variables; never commit keys to a repository.

## 9. Defining Metadata Filters with the Builder

Spring AI supports portable metadata filters. Example:

~~~java
SearchRequest request = SearchRequest.builder()
        .query("How to configure database connection pool")
        .topK(5)
        .filterExpression(
                "category == 'database' && year >= 2024")
        .build();

List<Document> results = vectorStore.similaritySearch(request);
~~~

Or build `Filter.Expression` programmatically:

~~~java
FilterExpressionBuilder b = new FilterExpressionBuilder();

Filter.Expression filter = b.and(
        b.eq("category", "database"),
        b.gte("year", 2024)
).build();

SearchRequest request = SearchRequest.builder()
        .query("How to configure database connection pool")
        .topK(5)
        .filterExpression(filter)
        .build();
~~~

Spring AI translates portable filter expressions into Weaviate `where` filters. Fields referenced in filters must be declared via `filter-field` or `filterMetadataFields` when configuring manually. If a metadata field is unregistered or typed incorrectly, queries may fail or behave unexpectedly.

Never concatenate filter strings directly from user input. For tenant IDs or access scopes, the backend must read values from the security context and construct filters via the builder.

## 10. Manual Configuration and the Native Client

When you need direct control over the client or filter fields, construct `WeaviateVectorStore` using its builder. Conceptual example based on the Spring AI API:

~~~java
@Bean
VectorStore vectorStore(
        WeaviateClient weaviateClient,
        EmbeddingModel embeddingModel) {

    return WeaviateVectorStore.builder(weaviateClient, embeddingModel)
            .consistencyLevel(ConsistentLevel.QUORUM)
            .filterMetadataFields(List.of(
                    MetadataField.text("documentId"),
                    MetadataField.text("category"),
                    MetadataField.number("year")))
            .build();
}
~~~

This snippet shows how filter fields and consistency level are configured; exact constructors and package imports depend on the compatible Spring AI and Weaviate Java client artifacts in your project.

When you need Weaviate features not exposed on `VectorStore`, the adapter provides `getNativeClient()` to obtain `WeaviateClient` where available. Use the native client for collection administration, tenant operations, named vectors, or server-specific capabilities.

Keep the native client inside a dedicated integration layer. Business services should depend on internal abstractions or `VectorStore` to avoid coupling the entire application to Weaviate APIs.

## 11. Multi-Tenancy and Data Partitioning

Weaviate supports collection-level multi-tenancy. When enabled, each tenant resides in its own shard and one tenant's data is invisible to other tenants. This is well suited for multi-customer SaaS applications.

Key considerations:

- Multi-tenancy must be enabled at collection creation time; it cannot simply be toggled on later for an existing collection.
- Every read, search, update, or delete on a multi-tenant collection must specify the tenant.
- Tenant names should be managed and normalized by the backend.
- `autoTenantCreation` can automatically create tenants during ingestion, though typos and unexpected tenant names must be guarded against.
- Tenant states such as `ACTIVE` and `INACTIVE` depend on Weaviate version; starting in v1.26, `HOT`/`COLD` were renamed to `ACTIVE`/`INACTIVE`.

The generic Spring AI `WeaviateVectorStore` may not expose all tenant-specific Weaviate parameters. Before adopting multi-tenancy, check your adapter version. If the common API path does not pass the tenant on queries, use the native client or a dedicated adapter; never omit tenant scoping and expect metadata filters to replace shard isolation.

## 12. Managing Schema Changes and Collection Lifecycle

A schema is a contract between the application and the data store. Some changes can be added incrementally, whereas altering data types, vectorizers, or vector configurations may be restricted depending on the Weaviate version.

Before changing a schema:

1. Check which properties are allowed to be added or modified.
2. Determine whether the existing collection holds production data.
3. Create a new collection/version if incompatible structural changes are needed.
4. Ingest data and new vectors into the target collection.
5. Verify object counts, metadata, dimensions, and sample queries.
6. Switch the application to the new collection or an appropriate alias.
7. Retain a rollback path and delete the old collection only after the recovery window closes.

Never delete and recreate a collection simply to fix a schema error when data must be preserved. A collection may hold vectors that were expensive to embed; ensure backups/exports or a reindexing process exist before destructive changes.

## 13. Performance and Operability

Schema and index settings directly influence ingestion, search, and cost.

| Decision | Impact to Monitor |
|---|---|
| HNSW parameters | Recall, latency, RAM, and build time |
| Distance metric | Ranking quality and index eligibility |
| Property indexes | Filter/keyword speed and inverted index size |
| Named vectors | Number of vector indexes per object and storage cost |
| Multi-tenancy | Shard count, tenant states, and operational overhead |
| Replication | Availability, consistency, and cluster resources |
| Batch ingestion | Throughput, memory, retries, and per-object errors |

With HNSW, increasing search parameters typically improves recall at the expense of latency. Increasing connectivity or graph construction parameters can improve index quality but demands more RAM and ingestion time.

Monitor at minimum:

- Object and vector counts per collection/tenant.
- Batch insert failure rates and retry durations.
- Query p50/p95 latency.
- Recall@k on an evaluation query set.
- RAM usage, index size, and data growth rate.
- Authentication, timeout, and consistency errors.
- Collection, shard, and tenant health status.

## 14. Common Issues

**Collection name does not match `object-class`.** Spring AI writes to the default class while the application created a differently named collection. Align `object-class` with the actual collection name.

**Missing property or type mismatch.** Metadata is sent as a number while the schema declares `text`. Standardize the metadata schema and validate prior to ingestion.

**Undeclared filter field.** Spring AI lacks a matching metadata field type or the property is not filterable. Register the field in both the adapter configuration and the Weaviate schema.

**Conflicting vectorizer configuration.** Spring AI computes embeddings while the collection also has an incompatible vectorizer enabled. Explicitly choose either BYOV or a server-side vectorizer and verify end-to-end flow.

**Dimension mismatch.** `EmbeddingModel` changed models or dimensions while the collection/index still uses old settings. Create a new collection/version and re-embed when needed.

**Inappropriate metric.** The model or application assumes cosine similarity while Weaviate returns native distance. Verify the metric and score convention before setting thresholds.

**Tenant omitted on multi-tenant collection.** The collection requires a tenant, yet the adapter does not pass one on queries. Use a supporting native client/adapter and test tenant isolation.

**Excessive property indexing.** Indexing every field inflates storage and update overhead. Only index fields actually used in filters or keyword searches.

**Mixing legacy schema configs with newer clients.** Weaviate's collection APIs and client libraries evolve across releases. Consult compatible server/client documentation and avoid copying snippets from mismatched versions.

## 15. Production Readiness Checklist for Weaviate

- [ ] Collection and property names follow conventions.
- [ ] Schema declares complete data types for content and metadata.
- [ ] Identified exactly which properties require `indexFilterable` and `indexSearchable`.
- [ ] Explicitly chose server-side vectorizer vs. bring-your-own-vectors.
- [ ] `EmbeddingModel`, dimensions, and metric are compatible with the collection.
- [ ] Vector index type fits scale and workload.
- [ ] HNSW parameters are benchmarked rather than copied from defaults.
- [ ] Spring AI `object-class`, `content-field-name`, and `meta-field-prefix` match the schema.
- [ ] Filter fields are declared with matching types in both the adapter and Weaviate.
- [ ] Verified whether the adapter supports required named vectors and multi-tenancy.
- [ ] API keys are stored securely and TLS is enabled over the network.
- [ ] Migration, reindex, backup, and rollback procedures are in place.
- [ ] Tested writes, searches, filters, and deletes using production-like credentials.
- [ ] Measured Recall@k, latency, throughput, and resource usage before routing traffic.

A Weaviate schema is the contract between application data and the vector index. Design properties around filtering/search needs, align the vectorizer with `EmbeddingModel`, and choose metrics and indexes based on benchmarks. Spring AI streamlines integration through `WeaviateVectorStore`, while collections, named vectors, multi-tenancy, and advanced capabilities still require verification against your exact Weaviate and adapter versions.

## References

- [Spring AI 2.1.0 — Weaviate VectorStore](https://docs.spring.io/spring-ai/reference/api/vectordbs/weaviate.html)
- [Weaviate — Collection Definition](https://docs.weaviate.io/weaviate/config-refs/collections)
- [Weaviate — Vectorizer and Vector Index Configuration](https://docs.weaviate.io/weaviate/manage-collections/vector-config)
- [Weaviate — Vector Index](https://docs.weaviate.io/weaviate/config-refs/indexing/vector-index)
- [Weaviate — Distance Metrics](https://docs.weaviate.io/weaviate/config-refs/distances)
- [Weaviate — Multi-tenancy Operations](https://docs.weaviate.io/weaviate/manage-collections/multi-tenancy)
