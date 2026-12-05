# Redis Vector Search Capabilities and Environment Requirements

Redis can operate as a vector store when deployed with Redis Search and Query (Redis Query Engine). This search component enables indexing vector fields, K-nearest neighbors (KNN) queries, range search, metadata filtering, and combining vector search with text search. In Spring AI, **RedisVectorStore** connects an **EmbeddingModel** to Redis to store content, vectors, and metadata, and then perform similarity search.

To use it, the application needs a Redis server with the Search and JSON features required by the integration, an embedding model to generate vectors, appropriate Spring AI dependencies, and the right connection configuration. A Redis server that only has basic data structures without Search/JSON will not fully satisfy the requirements of **RedisVectorStore**.

In the **SPRING_AI_EMBEDDINGS_VECTOR_STORE** module, Redis is a vector store option alongside PGvector and SimpleVectorStore. Choosing Redis should be based on search capabilities, data durability requirements, deployment model, memory limits, and operational practices.

## 1. What vector search capabilities does Redis provide?

Redis Search extends Redis to index and query structured data, text, and vectors. With vector search, the application stores embeddings as a vector field of a document; when querying, the application generates an embedding for the question and sends that vector to Redis to find the nearest vectors.

Key capabilities:

- **KNN search:** finds the k nearest vectors to the query vector.
- **Range search:** finds vectors within a specified radius or distance threshold.
- **Metadata filtering:** restricts results by fields such as tenant, document type, language, or status.
- **Full-text search:** searches by keywords on indexed text fields.
- **Hybrid search:** combines text and vector conditions to support both semantic meaning and keywords.
- **Multiple distance metrics:** supports options such as COSINE, L2, and IP depending on configuration.
- **Multiple indexing algorithms:** provides FLAT and HNSW, with different accuracy and performance characteristics.

Redis can store vectors along with content and metadata in Redis JSON documents or Redis hashes, depending on the integration and configuration. Spring AI's **RedisVectorStore** currently uses RedisJSON together with Redis Query Engine to store Documents and create vector indexes.

## 2. Redis Search and RedisJSON are essential requirements

For **RedisVectorStore** to work, the Redis environment needs to satisfy these components:

| Component | Role |
|---|---|
| Redis server | Stores data and provides connections |
| Redis Search / Query Engine | Creates indexes, performs text search, filters metadata, and runs vector queries |
| RedisJSON | Stores JSON documents containing content, metadata, and vectors as used by the integration |
| Redis client | Allows Java/Spring applications to connect to Redis |
| EmbeddingModel | Converts document content and query text into vectors |

With Redis 8 and later, Search and JSON are built directly into Redis. For older Redis versions, you need to use Redis Stack or a distribution with compatible Search and JSON modules installed and enabled. Do not assume that every minimal Redis image or installation package includes the required commands.

The Spring AI reference describes Redis Stack as one deployment option. You can use Redis Cloud or the **redis/redis-stack** Docker image for development environments. When choosing Redis Cloud or a managed service, confirm that the service plan and version support Search, JSON, and vector search before configuring the application.

## 3. Preparing Redis with Docker

For local experimentation, you can run Redis Stack:

~~~bash
docker run -d \
  --name redis-vector \
  -p 6379:6379 \
  -p 8001:8001 \
  -v redis-vector-data:/data \
  redis/redis-stack:latest
~~~

In this example:

- Port **6379** serves Redis connections from the application.
- Port **8001** opens the RedisInsight UI bundled with the Redis Stack image to inspect data and indexes.
- Volume **redis-vector-data** preserves data in the container's data directory across the container lifecycle, according to Redis persistence settings.

A volume alone does not define a durability policy. For environments that must retain data, you need to configure and test RDB or AOF, backup, restore, and index recovery according to the deployed Redis version. For production environments, use an explicitly pinned image version rather than relying on the **latest** tag.

If your environment already has Redis 8 or later, you can use that service instead of Redis Stack after verifying that Search and JSON work. There is no need to run Redis Stack separately just because the integration name contains the word Stack.

## 4. Checking the server before connecting Spring

Before configuring the application, confirm that Redis accepts connections and provides the Search/JSON commands.

Check the connection:

~~~bash
redis-cli -h localhost -p 6379 PING
~~~

The expected result is **PONG**. If Redis requires authentication, use the assigned account and login mechanism; do not put real passwords in commands saved in shell history or shared documentation.

You can check for the presence of required commands:

~~~bash
redis-cli -h localhost -p 6379 COMMAND INFO FT.SEARCH
redis-cli -h localhost -p 6379 COMMAND INFO JSON.SET
~~~

If the server returns command metadata, this indicates that the corresponding features are available. The account used for checking must have permission to invoke the commands. For module-based Redis Stack, **MODULE LIST** can help view loaded modules; for Redis 8 with built-in features, do not rely solely on **MODULE LIST** as the only criterion because Search and JSON may not appear as external modules.

After Spring AI creates the index, you can use a Search command to list indexes:

~~~bash
redis-cli -h localhost -p 6379 FT._LIST
~~~

Command names and observability capabilities may depend on the Redis Search version. Do not use Redis returning **PONG** as proof that vector search is ready; PING only confirms basic connectivity.

## 5. Preparing EmbeddingModel

Redis stores and searches vectors, but it does not decide how text is converted into embeddings. Spring AI needs an **EmbeddingModel** bean to:

1. Generate a vector for each Document before storing it.
2. Generate a vector for the query when performing similarity search.
3. Ensure that document vectors and query vectors belong to the same embedding space.

You can use a model from an API provider or a locally running model. If using an API service, configure the access key and usage limits according to the provider's guidelines. For Vietnamese documents, you should test embedding quality on a real set of queries, including synonyms, domain terminology, product names, and diacritical spelling.

### 5.1. Vector dimensions must be compatible

A Redis index is created with a fixed number of vector dimensions. Stored vectors and query vectors must have that exact same dimension count. For example, a model might produce 1,536-dimensional vectors by default, but you should not assume this number applies to every model.

When changing models or modifying dimension options:

- Verify the actual vector dimensions returned by the model.
- Recreate the index with the matching dimensions if the old schema is incompatible.
- Re-generate embeddings for searchable data using the new model.
- Do not mix vectors from different models in the same space just because they happen to have the same dimension count.

Some implementations may store a document without indexing a vector of the wrong dimension. Therefore, a successful write operation is not enough to confirm that the data is searchable; you need to check indexing error metrics and run test queries.

## 6. Declaring dependencies for Spring AI

With the current Spring AI line, you can use the Redis Vector Store starter and Spring Boot's Redis Data starter. Add the starter for the embedding provider chosen by your project; the example below uses OpenAI for illustration:

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.ai</groupId>
            <artifactId>spring-ai-bom</artifactId>
            <version>SPRING_AI_VERSION</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>

<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-data-redis</artifactId>
    </dependency>

    <dependency>
        <groupId>org.springframework.ai</groupId>
        <artifactId>spring-ai-starter-vector-store-redis</artifactId>
    </dependency>

    <dependency>
        <groupId>org.springframework.ai</groupId>
        <artifactId>spring-ai-starter-model-openai</artifactId>
    </dependency>
</dependencies>
~~~

Replace **SPRING_AI_VERSION** with a Spring AI version compatible with the Spring Boot version in your project. Starter artifact names have changed across Spring AI releases; do not mix starters and manual modules from different versions. If using Ollama or another provider, replace the model starter with the corresponding integration.

The Redis integration currently uses Jedis. When Spring Boot has both Jedis and Lettuce on the classpath, you need to select the appropriate client type so auto-configuration creates a **JedisConnectionFactory**. Otherwise, the application may start with a different default client and lack the bean required by the Redis vector store.

## 7. Configuring the Redis connection and RedisVectorStore

Example configuration in **application.yml** for locally running Redis:

~~~yaml
spring:
  data:
    redis:
      host: localhost
      port: 6379
      username: default
      password: ${REDIS_PASSWORD:}
      client-type: jedis
      timeout: 2s

  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
      embedding:
        options:
          model: text-embedding-3-small

    vectorstore:
      redis:
        initialize-schema: true
        index-name: spring-ai-index
        prefix: embedding:
        dimensions: 1536
        distance-metric: COSINE
        vector-algorithm: HNSW
~~~

Key properties:

| Property | Purpose |
|---|---|
| **spring.data.redis.host** | Redis host |
| **spring.data.redis.port** | Redis port |
| **spring.data.redis.username** | ACL username if required by the server |
| **spring.data.redis.password** | Password, which should come from an environment variable or secret manager |
| **spring.data.redis.client-type** | Selects Jedis for an integration requiring Jedis |
| **spring.ai.vectorstore.redis.initialize-schema** | Allows Spring AI to create the required index |
| **spring.ai.vectorstore.redis.index-name** | Search index name |
| **spring.ai.vectorstore.redis.prefix** | Prefix of keys managed by the vector store |
| **spring.ai.vectorstore.redis.dimensions** | Vector dimensions of the index |
| **spring.ai.vectorstore.redis.distance-metric** | Distance metric |
| **spring.ai.vectorstore.redis.vector-algorithm** | Vector indexing algorithm |

**initialize-schema** defaults to **false** in the documented configuration. Setting it to **true** is convenient locally or in test environments so Spring AI initializes the index. In production, schema/index management should follow deployment procedures and operational permissions; only enable auto-initialization when system policy permits.

The API key and password in the example are environment variables. Do not commit secret values to Git or write them to logs. For Redis Cloud or production environments, configure TLS, ACLs, private networking, and timeouts as required by the service.

## 8. Creating an index and storing Documents

Once the schema is ready and Spring Boot can create both **EmbeddingModel** and **VectorStore**, you can add documents:

~~~java
import java.util.List;
import java.util.Map;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.VectorStore;

Document document = new Document(
    "Redis supports vector search with KNN and metadata filtering.",
    Map.of(
        "source", "redis-vector-guide",
        "language", "vi",
        "documentType", "technical-guide"
    )
);

vectorStore.add(List.of(document));
~~~

In this flow, Spring AI uses the configured **EmbeddingModel** to generate a vector for the content and then saves the Document along with metadata to Redis. If the application uses another **VectorStore** at the same time, qualify the appropriate bean or explicitly configure the injected implementation.

The index needs to know the vector field name, dimensions, and the metadata fields to index. Once an index has been created, changing metadata or vector schemas usually requires an index recreation process; do not assume updating configuration properties will automatically modify an existing index.

## 9. FLAT and HNSW: choosing an indexing algorithm

Redis supports common vector algorithms:

| Algorithm | Characteristics | When to consider |
|---|---|---|
| FLAT | Exact comparison against vectors in the searched set; work scales with set size | Small corpus, exact results needed, or as an evaluation baseline |
| HNSW | Approximate search via a multi-layer graph; typically improves speed on large datasets with recall and memory trade-offs | Larger corpus, lower latency needed, and ANN is acceptable |

HNSW has parameters that affect building and searching:

- **hnsw-m:** maximum number of connections per node in the graph.
- **hnsw-ef-construction:** number of candidates considered when building the index; higher values can improve index quality but increase build cost.
- **hnsw-ef-runtime:** number of candidates considered during search; higher values typically improve recall and query cost.

Properties and default values depend on the Spring AI/Redis version. Start with the documented defaults, then benchmark on your actual corpus and queries. Do not choose HNSW solely based on the speed of a small demo; measure recall, latency, RAM, and index build time.

## 10. Choosing a distance metric

Redis supports multiple vector metrics, commonly including:

- **COSINE:** compares the direction of two vectors; commonly used for text embeddings.
- **L2:** Euclidean distance between two vectors.
- **IP:** inner product, depending on the model and how vectors are normalized.

The metric must match how the embedding model produces vectors and the index configuration. Do not arbitrarily change the distance metric after storing data without re-evaluating. When creating a new index or switching metrics, re-run your evaluation query suite to compare ranking and result quality.

Distance scores and similarity scores may be interpreted in opposite directions. With cosine distance, smaller distance values indicate closer vectors; do not directly interpret every returned score as a correctness probability.

## 11. Metadata fields and filtering results

Metadata lets you filter documents by tenant, document type, language, or status. Redis Search needs to know the type of indexed fields, such as TAG, NUMERIC, or TEXT. **RedisVectorStore** supports declaring metadata fields to build the schema and enable filter expressions.

Example of declaring typed metadata fields:

~~~java
import java.util.List;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ai.vectorstore.redis.RedisVectorStore;

@Configuration
class RedisVectorMetadataConfiguration {

    @Bean
    List<RedisVectorStore.MetadataField> redisMetadataFields() {
        return List.of(
            RedisVectorStore.MetadataField.tag("language"),
            RedisVectorStore.MetadataField.tag("documentType"),
            RedisVectorStore.MetadataField.numeric("year")
        );
    }
}
~~~

Example of searching with a filter:

~~~java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;

class RedisSearchService {

    private final VectorStore vectorStore;

    RedisSearchService(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    List<Document> search(String question) {
        SearchRequest request = SearchRequest.builder()
            .query(question)
            .topK(5)
            .filterExpression(
                "language == 'vi' && documentType == 'technical-guide'"
            )
            .build();

        return vectorStore.similaritySearch(request);
    }
}
~~~

Field names in a filter must be declared and supported by the Redis vector store schema. The TAG type is suitable for categorical values or labels; NUMERIC is suitable for comparable numbers; TEXT is used for text fields that need word-based search.

In documented versions, Redis stores metadata written with the Document, but search results only return fields declared in **metadataFields**. Therefore, declare both fields needed for filtering and fields that need to be read back in results. Verify this behavior for the integration version you are using.

Do not use client-supplied metadata filters as an authorization mechanism. Construct tenant and access-scope conditions from an authenticated server-side identity, and verify permissions before returning content.

## 12. Checking common errors

| Symptom | Possible cause | How to check |
|---|---|---|
| JedisConnectionFactory not found | Spring Boot selected Lettuce or Jedis configuration is missing | Check client dependencies and spring.data.redis.client-type=jedis |
| SEARCH_INDEX_NOT_FOUND | Index has not been created or wrong index name | Check initialize-schema, index name, and schema creation status |
| FT.SEARCH command does not exist | Redis lacks compatible Search/Query Engine | Check Redis version, Redis Stack, or service plan |
| JSON.SET command does not exist | Redis lacks RedisJSON or version does not support it | Check the server's Search/JSON capabilities |
| Vector dimension error | Model dimensions differ from index dimensions | Compare configured dimensions with actual vector dimensions |
| Document written but does not appear in search | Vector may not be indexed, wrong filter, or index not updated | Check FT.INFO, indexing errors, metadata fields, and test queries |
| Filter reports identifier not allowed | Filter field not declared in metadata schema | Declare metadata field with the right type and recreate index if needed |
| Application timeout | Network, TLS, Redis load, or overly expensive query | Check latency, connections, batch size, and index parameters |
| Data loss after restart | Persistence not configured or snapshot is stale | Check RDB/AOF, volume, backups, and restore procedure |

One noteworthy case: Redis may accept a document while failing to index the vector if the vector width does not match the index. In some versions, this error is reflected via the **hash_indexing_failures** counter in **FT.INFO**. Therefore, verify both the record count and vector searchability after ingestion.

## 13. Operational and security requirements

Redis typically stores data and indexes in memory, so you need to budget RAM for:

- Vectors based on document count and dimensions.
- Text content and metadata.
- FLAT or HNSW index structures.
- Auxiliary data, keys, and Redis overhead.
- Batch ingestion and concurrent queries.

HNSW adds memory overhead for the index graph. Actual memory usage is not just the number of dimensions multiplied by bytes per vector element. Benchmark with a near-production corpus and monitor memory usage, latency, key count, index health, and error rates.

Redis supports persistence mechanisms such as RDB and AOF depending on version/configuration, yet the application still needs to define RPO/RTO, backup schedules, backup storage locations, restore procedures, and post-recovery index verification. With Redis Cluster or managed services, verify module limitations, sharding, replication, and vector query behavior across shards.

For security:

- Enable ACL authentication and grant only necessary permissions to the application account.
- Use TLS when connecting over untrusted networks or according to infrastructure policy.
- Restrict Redis to a private network; do not expose the database port directly to the Internet.
- Do not store passwords, tokens, or sensitive data in metadata.
- Isolate namespaces/indexes/prefixes per application or tenant when needed.
- Set timeouts, limit batch sizes, and monitor queries to avoid resource exhaustion.

## 14. When is Redis suitable as a vector store?

Redis is worth considering when:

- The system already operates Redis and wants to use the same platform for cache, data, and search.
- You need to combine vector search with metadata filters or full-text search.
- You need KNN, range search, or hybrid search within a Redis Search system.
- The application requires low latency and has an adequate RAM budget.
- The team already has operational skills for Redis, indexes, and persistence.

Consider evaluating PGvector or another vector database when workloads require deep relational transactions, vector scales larger than available RAM, specific durability policies, or distribution/search capabilities that the current Redis deployment cannot satisfy. Compare using the same dataset, embedding model, filters, topK, and labeled query set.

## 15. Pre-integration environment checklist

Before connecting Spring AI with Redis, verify:

1. The Redis server version and deployment package support Redis Search/Query Engine and RedisJSON.
2. The application account can connect to host/port and has the necessary permissions.
3. Required Search and JSON commands are available.
4. Network, TLS, ACLs, and timeouts are properly configured.
5. Spring AI BOM is compatible with Spring Boot.
6. The Redis vector store starter and Redis data client are declared.
7. Jedis is selected if the integration version requires JedisConnectionFactory.
8. EmbeddingModel works and returns vectors with a known dimension count.
9. Index name, prefix, distance metric, algorithm, and dimensions are explicitly chosen.
10. Metadata fields needed for filtering and returning are declared.
11. Persistence, backup, restore, and monitoring are designed according to data requirements.
12. A test exists to ingest a Document, search for it by query, and verify metadata.

## 16. RedisVectorStore integration flow

Overall flow:

~~~mermaid
flowchart TD
    A["Spring Boot application"] --> B["EmbeddingModel"]
    A --> C["RedisVectorStore"]
    C --> D["Redis client / Jedis"]
    D --> E["Redis server"]
    E --> F["RedisJSON documents"]
    E --> G["Redis Search index"]
    B --> H["Embedding vector"]
    H --> C
    C --> I["KNN / range / metadata filter"]
    I --> J["Document results"]
~~~

During ingestion, **EmbeddingModel** generates vectors for the content; **RedisVectorStore** writes the Document, metadata, and vector to Redis, while using the Search index for querying. During search, the same embedding model generates a vector for the question, Redis executes KNN or the appropriate query, and then returns the matching Documents.

## 17. References

- [Spring AI Redis Vector Store Reference](https://docs.spring.io/spring-ai/reference/api/vectordbs/redis.html)
- [Redis with Spring AI](https://redis.io/docs/latest/integrate/spring-ai/)
- [Redis Vector Search](https://redis.io/docs/latest/develop/ai/search-and-query/query/vector-search/)
- [Redis Search and Query](https://redis.io/docs/latest/interact/search-and-query/)

Artifact names, configuration properties, and APIs may change across Spring AI versions. When implementing, use the documentation for your exact BOM version and cross-check the running Redis/Redis Stack version.
