# Adding, Searching, Filtering, and Deleting via Spring AI

Redis can act as a vector database when deployed with Redis Search and Query (RediSearch). Spring AI provides RedisVectorStore so applications can store Documents with embeddings, search by similarity, apply metadata filters, and delete data through the VectorStore API.

In the SPRING_AI_EMBEDDINGS_VECTOR_STORE module, Redis is a suitable option when an application already uses Redis or needs to combine vector search with Redis's search capabilities. This guide walks through the full flow of add → similaritySearch → filter → delete.

## 1. Preparing Redis Stack

Redis core provides data structures such as string, hash, list, and set. To index vectors and run KNN search, Redis requires the Search and Query module. Redis Stack ships these components along with RedisInsight.

Redis Vector Store supports storing vectors and metadata, KNN search, range search, full-text search on TEXT fields, COSINE/L2/IP distance metrics, and HNSW/FLAT algorithms.

Example docker-compose.yml for a hands-on environment:

~~~yaml
services:
  redis:
    image: redis/redis-stack:latest
    container_name: redis-vector-store
    ports:
      - "6379:6379"
      - "8001:8001"
    volumes:
      - redis-vector-data:/data
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 10

volumes:
  redis-vector-data:
~~~

Start and verify:

~~~bash
docker compose up -d
docker exec -it redis-vector-store redis-cli ping
~~~

The expected result is PONG. RedisInsight is accessible at http://localhost:8001.

The configuration above is for local development. In actual deployments, pin the image version, enable authentication, restrict network access, and configure persistence/backups. Do not expose the Redis port to the Internet.

## 2. Adding dependencies and configuring the connection

Use the Spring AI BOM to manage dependency versions. With Maven, add the starter:

~~~xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-vector-store-redis</artifactId>
</dependency>
~~~

The application also needs an EmbeddingModel bean from the chosen provider. The Redis starter provides auto-configuration for RedisVectorStore; Spring AI uses EmbeddingModel to generate vectors for documents and queries.

In Spring AI 2.1.x, the Redis starter uses JedisConnectionFactory. When both Jedis and Lettuce are on the classpath, Spring Boot may choose Lettuce by default; set client-type to jedis so RedisVectorStore uses the right connection factory:

~~~yaml
spring:
  data:
    redis:
      client-type: jedis
      host: localhost
      port: 6379
      username: default
      password: ""
~~~

This is a local configuration without a password enabled. Shared/production environments must configure credentials via a secret manager or environment variables. Verify client-type requirements for your project's exact Spring AI/Spring Boot versions.

## 3. Configuring RedisVectorStore and the index

Example application.yml:

~~~yaml
spring:
  data:
    redis:
      client-type: jedis
      host: localhost
      port: 6379
      username: default
      password: ""

  ai:
    vectorstore:
      redis:
        initialize-schema: true
        index-name: spring-ai-index
        prefix: "spring-ai:embedding:"
        dimensions: 1536
        distance-metric: COSINE
        vector-algorithm: HNSW
~~~

| Property | Meaning |
|---|---|
| initialize-schema | Allows Spring AI to create the Redis Search index on initialization |
| index-name | Index name used for searching |
| prefix | Prefix of Redis keys being indexed |
| dimensions | Embedding dimensions expected by the index |
| distance-metric | COSINE, L2, or IP |
| vector-algorithm | HNSW or FLAT |

initialize-schema defaults to false; it must be explicitly enabled if you want Spring AI to create the index in a hands-on environment. Dimensions must match the actual output of EmbeddingModel. Replace 1536 with the dimensions of the model in use.

When schemas/indexes are managed via migrations or dedicated operational tools, set initialize-schema: false and ensure the index already exists with the right name, prefix, dimensions, and metadata fields before the application runs.

## 4. Declaring metadata fields

Redis Search needs to know the type of indexed metadata fields. Spring AI supports three primary types:

| Type | Used for | Examples |
|---|---|---|
| TAG | Categories, IDs, exact-match values | tenantId, category, sourceId |
| NUMERIC | Numeric comparisons and value ranges | revision, year, score |
| TEXT | Full-text search on field content | title, description |

With auto-configuration, declare a `List<RedisVectorStore.MetadataField>` bean:

~~~java
import java.util.List;

import org.springframework.ai.vectorstore.redis.RedisVectorStore;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class RedisVectorMetadataConfig {

    @Bean
    List<RedisVectorStore.MetadataField> redisMetadataFields() {
        return List.of(
            RedisVectorStore.MetadataField.tag("tenantId"),
            RedisVectorStore.MetadataField.tag("category"),
            RedisVectorStore.MetadataField.tag("sourceId"),
            RedisVectorStore.MetadataField.numeric("revision"),
            RedisVectorStore.MetadataField.text("sourceTitle")
        );
    }
}
~~~

Fields used in filters must be declared with the right type. If revision uses the `>=` comparison, declare it as NUMERIC; tenantId and category typically use TAG.

Redis stores the metadata keys sent with a document, but search results only return fields declared in metadataFields. Declare fields you need to read back—such as sourceId and sourceTitle—not only fields used for filtering.

If you add a metadata field after the index has been created, the index must be recreated for the new schema to take effect. Adding a metadata bean does not automatically update a running index. For real data, plan schema recreation and data verification carefully.

## 5. Adding Documents with VectorStore.add

Once Redis and EmbeddingModel are ready, inject the VectorStore abstraction. Spring AI generates embeddings and saves the document, vector, and metadata to Redis.

~~~java
import java.util.List;
import java.util.Map;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.stereotype.Service;

@Service
public class RedisKnowledgeService {

    private final VectorStore vectorStore;

    public RedisKnowledgeService(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    public List<String> addDocuments() {
        List<Document> documents = List.of(
            new Document(
                "Redis Search supports vector and full-text search on indexes.",
                Map.of(
                    "tenantId", "tenant-a",
                    "category", "guide",
                    "sourceId", "redis-search-guide",
                    "revision", 1,
                    "sourceTitle", "Redis Search Guide"
                )
            ),
            new Document(
                "Spring AI provides RedisVectorStore to store and retrieve embeddings.",
                Map.of(
                    "tenantId", "tenant-a",
                    "category", "spring-ai",
                    "sourceId", "spring-ai-redis",
                    "revision", 2,
                    "sourceTitle", "Spring AI Redis Integration"
                )
            ),
            new Document(
                "Another tenant's documents are stored in the same Redis index.",
                Map.of(
                    "tenantId", "tenant-b",
                    "category", "guide",
                    "sourceId", "tenant-b-guide",
                    "revision", 1,
                    "sourceTitle", "Tenant B Guide"
                )
            )
        );

        vectorStore.add(documents);
        return documents.stream().map(Document::getId).toList();
    }
}
~~~

The Document(text, metadata) constructor lets Spring AI generate an ID if the application does not supply one. When stable identifiers per chunk are needed, create Documents with IDs managed by the ingestion pipeline. Save the IDs after adding so they can be deleted precisely later.

vectorStore.add(documents) is a synchronous operation in the standard API. For large document sets, batch appropriately within the embedding provider's token limits and the adapter's batching configuration; do not send the entire document corpus in a single request.

## 6. Semantic search with similaritySearch

similaritySearch accepts a text query. Redis Vector Store uses EmbeddingModel to generate a query vector, and then Redis Search executes a KNN search on the index.

~~~java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;

public List<Document> search(String query) {
    SearchRequest request = SearchRequest.builder()
        .query(query)
        .topK(5)
        .similarityThreshold(0.70)
        .build();

    return vectorStore.similaritySearch(request);
}
~~~

- query: the question or content to search for.
- topK: maximum number of results to return.
- similarityThreshold: similarity threshold to filter out results that do not meet the requirement.

Redis Vector Store supports COSINE, L2, and IP; COSINE is usually the default. The Redis adapter normalizes similarity scores on a 0 to 1 scale. The 0.70 threshold is only illustrative; evaluate on a representative query set to pick an appropriate threshold.

For example, with the question "How does Redis store and search embedding vectors?", results can include documents about Redis Search and Spring AI Redis integration even if the question does not use the exact words in the documents.

## 7. Filtering metadata during search

Metadata filters restrict results to a specific tenant, category, or document revision. The Redis adapter translates Spring AI's portable filter expression into a Redis Search query.

You can use an expression string:

~~~java
SearchRequest request = SearchRequest.builder()
    .query("how to search embeddings in Redis")
    .topK(10)
    .filterExpression(
        "tenantId == 'tenant-a' && category == 'guide' && revision >= 1"
    )
    .build();

List<Document> results = vectorStore.similaritySearch(request);
~~~

Or build the expression using the DSL:

~~~java
import org.springframework.ai.vectorstore.filter.Filter;
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;

FilterExpressionBuilder b = new FilterExpressionBuilder();

Filter.Expression filter = b.and(
    b.eq("tenantId", "tenant-a"),
    b.eq("category", "guide"),
    b.gte("revision", 1)
).build();

SearchRequest request = SearchRequest.builder()
    .query("how to search embeddings in Redis")
    .topK(10)
    .filterExpression(filter)
    .build();

List<Document> results = vectorStore.similaritySearch(request);
~~~

The example uses TAG for tenantId and category, and NUMERIC for revision. These fields must be declared in the metadata schema before the index is created.

In a multi-tenant application, obtain tenantId from a server-side principal or security context. Never take an arbitrary tenant from a query parameter and pass it directly into a filter. Filters narrow results, while document read authorization must still be enforced at the business layer.

Do not manually concatenate filter strings from user input. Prefer FilterExpressionBuilder to represent keys, operators, and values as separate components; allow only fields and operators defined by the application.

## 8. Deleting Documents by ID

When document IDs are already known, use delete(List<String>). This is appropriate when deleting a specific chunk or group of chunks accurately.

~~~java
public void deleteByIds(List<String> documentIds) {
    vectorStore.delete(documentIds);
}
~~~

You can use IDs returned from addDocuments() or IDs tracked in an ingestion catalog. If an ID does not exist, the adapter may ignore unmatched records; do not treat method completion as proof that every input ID existed.

For documents split into multiple chunks, store the list of chunk IDs by sourceId and sourceVersion so everything can be deleted completely. Each chunk needs its own ID.

## 9. Deleting by metadata filter

When a list of IDs is not available, you can delete by Filter.Expression. Example of deleting all chunks belonging to a source within a tenant:

~~~java
public void deleteSource(String tenantId, String sourceId) {
    FilterExpressionBuilder b = new FilterExpressionBuilder();

    Filter.Expression filter = b.and(
        b.eq("tenantId", tenantId),
        b.eq("sourceId", sourceId)
    ).build();

    vectorStore.delete(filter);
}
~~~

tenantId and sourceId must be present in the metadata of all relevant chunks and declared in the Redis index.

Deleting by filter is a data-mutating operation. Before executing it, run a verification query with the same condition to inspect the scope of affected records. For administrative tasks, record an audit log containing actor, tenant, source ID, timestamp, and outcome. Never accept arbitrary filter DSL from clients.

After deleting, verify using semantic search with the same filter:

~~~java
import org.springframework.ai.vectorstore.filter.Filter;
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;
import org.springframework.ai.vectorstore.SearchRequest;

FilterExpressionBuilder b = new FilterExpressionBuilder();
Filter.Expression verifyFilter = b.and(
    b.eq("tenantId", "tenant-a"),
    b.eq("sourceId", "redis-search-guide")
).build();

SearchRequest verifyRequest = SearchRequest.builder()
    .query("Redis Search vector")
    .topK(20)
    .filterExpression(verifyFilter)
    .build();

List<Document> remaining = vectorStore.similaritySearch(verifyRequest);
~~~

This is a smoke check via semantic search. For sources with many chunks or when full deletion must be confirmed, cross-check counts/IDs in the source catalog or run a native query by metadata; semantic search's topK is not a full listing of all records. If documents from the deleted source still appear, check metadata ingestion, index schema, and filter conditions.

## 10. Updating documents and handling stable IDs

When document content changes, the embedding must also be regenerated from the new content. Do not replace only text or metadata while keeping the old vector, as the vector no longer represents the content accurately.

VectorStore.add(...) is the general API for adding documents. Do not assume every vector store has identical upsert semantics when an ID already exists. Redis Vector Store has a dedicated upsert(List<EmbeddedDocument>) API for cases where the application computed embeddings externally and sends documents along with their vectors. Per the Redis implementation, writing the same ID replaces the existing row.

If using the specialized upsert API, ensure vectors are produced from the exact model and dimensions of the Redis index. In a standard pipeline, you can manage document versions by adding new chunk IDs for the new version, verifying results, and then deleting the old version's chunk IDs or by filter.

A safe version replacement workflow:

1. Read the source and create new chunks.
2. Generate embeddings with the active model.
3. Add the new chunks to Redis.
4. Verify counts, metadata, and semantic search.
5. Switch the source catalog to the new version.
6. Delete the old version after verification.

## 11. Inspecting the index with Redis CLI

You can inspect schema and index statistics using the Redis Search command:

~~~bash
docker exec -it redis-vector-store redis-cli FT.INFO spring-ai-index
~~~

FT.INFO provides index info, declared fields, and indexing statistics. If documents were written yet do not appear in search results, check:

- Does index name match spring.ai.vectorstore.redis.index-name?
- Does key prefix match spring.ai.vectorstore.redis.prefix?
- Do embedding dimensions match the vector field in the index?
- Were metadata fields needed for filtering/returning declared before creating the index?
- Does Redis Search report hash_indexing_failures?

According to Spring AI's Redis Vector Store documentation, a vector whose width does not match the index may still be written as a Redis hash without being indexed for search. The record can exist in Redis without showing up in semantic search; the hash_indexing_failures counter in FT.INFO helps investigate.

If adding metadata fields to an existing index, plan to recreate the index. For live data, determine how to preserve document hashes, create the new index, verify, and then switch the application; do not drop indexes or data casually.

## 12. Choosing HNSW vs. FLAT and distance metrics

Redis Vector Store defaults to HNSW for approximate nearest neighbor search. You can choose FLAT for small datasets or when exact results via full scan are required.

| Configuration | Characteristics | When to consider |
|---|---|---|
| HNSW | Fast approximate search, requires memory and index build time | Large vector sets, low latency needed |
| FLAT | Sequential comparison, exact results under the metric | Small sets, baselines, or validating ANN |
| COSINE | Compares angle between two vectors | Common for text embeddings |
| L2 | Euclidean distance | When model and task suit this metric |
| IP | Inner product | When the embedding model is designed for inner product |

HNSW has M, EF_CONSTRUCTION, and EF_RUNTIME parameters. Raising these parameters can improve recall at the cost of higher memory, index build time, or query latency. Start with defaults, measure on real data, and tune one parameter at a time.

## 13. End-to-end hands-on workflow

Once Redis Stack and the Spring Boot application are running:

1. Confirm EmbeddingModel works and dimensions match the Redis index.
2. Start the application with initialize-schema: true in the hands-on environment.
3. Call addDocuments() to add three sample documents.
4. Record the returned IDs.
5. Run an unfiltered semantic search to verify results appear.
6. Search with tenantId == 'tenant-a' and check no tenant-b documents appear.
7. Search by category and revision to verify metadata filtering works.
8. Delete one document by ID.
9. Delete an entire source using a filter containing both tenant ID and source ID.
10. Re-run a verification query after deletion.

| Operation | Expected outcome |
|---|---|
| Add three documents | Redis receives three documents and creates embeddings |
| Semantic search | Returns relevant documents |
| Filter tenant-a | Does not return tenant-b documents |
| Filter category/revision | Returns only documents matching conditions |
| Delete one ID | Corresponding document no longer appears in results |
| Delete by source ID | All chunks belonging to that source in the tenant are deleted |
| Search after delete | No results remain from the deleted scope |

Integration tests should run against a real Redis Stack instance. Mocking VectorStore only checks method calls; it does not verify that the RediSearch index, metadata types, dimensions, or filter queries work properly.

## 14. Common errors

| Symptom | Possible cause | Resolution |
|---|---|---|
| Unable to create RedisVectorStore bean | Redis connection factory has wrong client type or Redis is not running | Check Redis health and spring.data.redis.client-type for your version |
| add throws connection error | Wrong host, port, credentials, or Redis not ready | Check connection settings and container status |
| Add succeeds but search returns no results | Index not created, wrong prefix, or vectors not indexed | Check initialize-schema, FT.INFO, and hash_indexing_failures |
| Filter does not work | Metadata field undeclared or wrong TAG/NUMERIC/TEXT type | Declare exact schema and recreate index if needed |
| Results lack expected metadata | Field not listed in metadataFields | Declare fields to return in the index schema |
| Dimension mismatch | Model returns vectors with different dimensions than index | Check actual dimensions and configure dimensions |
| Delete by source misses records | Chunks missing sourceId or tenantId | Standardize metadata across all chunks and verify filter before delete |
| Index does not pick up new field | Old index created before metadata field declaration | Recreate index following migration plan |
| Search slows down as data grows | HNSW not tuned or Redis resource sizing insufficient | Measure latency/recall, check index, and adjust parameters methodically |

## 15. Security and operations

Redis can contain full chunk contents, metadata, and vector embeddings. Protect Redis like an application data store:

- Enable authentication and encrypt connections when Redis runs over a network.
- Allow access only to authorized applications and operations teams.
- Do not put Redis passwords in Git; use a secret manager or environment variables.
- Separate prefixes/indexes across applications or environments to prevent data overwrites.
- Always attach tenant metadata and enforce filters from the server-side security context.
- Record audit logs for delete operations by ID or filter.
- Monitor memory, key counts, index size, latency, indexing errors, and backup/restore.
- Verify Redis persistence and backup policies; never assume in-memory Redis automatically preserves data across all failures.

If using Redis as both a cache and vector database on one cluster, carefully allocate memory, eviction policies, and load limits. An inappropriate eviction policy can evict vector/index data. For critical data, evaluate persistence, replication, and recovery options before going to production.

## 16. Key takeaways

- Redis Vector Store requires Redis Stack or Redis with Search and Query, not just Redis core.
- Use spring-ai-starter-vector-store-redis and a configured EmbeddingModel.
- initialize-schema is off by default; enable it only when you want Spring AI to create the index.
- Declare metadata fields with exact TAG, TEXT, or NUMERIC types before creating the index.
- VectorStore.add adds documents; similaritySearch searches by vector and supports metadata filters.
- Delete by ID when exact chunk IDs are known; delete by filter when revoking a group of data.
- Model dimensions must match index dimensions; inspect FT.INFO if documents exist yet cannot be found.
- Protect tenants, credentials, Redis memory, and data deletion workflows.

Once you master adding, searching, filtering, and deleting, you can integrate Redis Vector Store into a Spring AI pipeline in a controlled way while leveraging Redis Search for semantic search and metadata filtering.

## References

- [Spring AI – Redis Vector Store](https://docs.spring.io/spring-ai/reference/api/vectordbs/redis.html)
- [Spring AI – Vector Databases](https://docs.spring.io/spring-ai/reference/api/vectordbs.html)
- [Redis Search and Query](https://redis.io/docs/latest/develop/ai/search-and-query/)
- [Redis Stack Docker image](https://hub.docker.com/r/redis/redis-stack)
