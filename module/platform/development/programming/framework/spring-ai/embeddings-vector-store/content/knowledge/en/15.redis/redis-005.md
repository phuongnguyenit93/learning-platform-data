# Choosing Dimensions, Distance Metrics, and FLAT or HNSW Algorithms

When using Redis as a vector store, the application must define three core components of a vector index: embedding dimensions, distance metric, and nearest-neighbor search algorithm. These three choices directly affect compatibility with **EmbeddingModel**, ranking quality, memory usage, index build time, and query latency.

In Spring AI, **RedisVectorStore** connects **EmbeddingModel** with Redis Search and Query to store **Document** items alongside vectors and run similarity searches. Redis supports **COSINE**, **L2**, and **IP** metrics and two index algorithms, **FLAT** and **HNSW**, in the RedisVectorStore integration. The dimensions must match the vectors produced by the model exactly; the metric must match how the model was trained; and FLAT vs. HNSW is chosen based on data scale and accuracy/speed requirements.

There is no single best configuration for every application. Choose a well-reasoned initial configuration, then measure using the same representative document set and queries.

## 1. How does RedisVectorStore store and search vectors?

Redis Search and Query can index vectors alongside content and metadata stored in Redis Hash or Redis JSON. A vector field in the index is declared with a data type, dimensions, metric, and search algorithm. When the application adds a **Document**, RedisVectorStore coordinates with **EmbeddingModel** to generate a vector and stores the content, vector, and metadata according to the configuration.

Overall flow:

~~~mermaid
flowchart TD
    A["Document and metadata"] --> B["EmbeddingModel"]
    B --> C["Fixed-DIM vector"]
    A --> D["RedisVectorStore"]
    C --> D
    D --> E["Redis Hash/JSON"]
    E --> F["Redis Search vector index"]
    Q["Query question"] --> M["EmbeddingModel"]
    M --> S["Query vector"]
    S --> F
    F --> R["Ranked KNN results"]
~~~

The vector index must know the dimension count up front in order to validate and compare vectors. When querying, the question vector must also have the same dimensions as the indexed field. The metric determines how proximity is measured, while the index algorithm determines how Redis finds candidate vectors.

## 2. Choosing vector dimensions

### 2.1. What are dimensions?

Dimensions are the number of floating-point elements in an embedding vector. Example:

~~~text
[0.12, -0.08, 0.31, 0.44]
~~~

This illustrative vector has four dimensions. If a model generates vectors with 1,536 elements, the corresponding field in Redis must declare DIM 1536.

Dimensions are not the number of tokens in text, the number of words in a document, or the number of chunks. A short text and a long text can both be represented by vectors of the model's fixed dimension count.

### 2.2. Getting dimensions from EmbeddingModel

The application must determine the actual dimensions produced by the model. You can verify from a sample embedding:

~~~java
float[] vector = embeddingModel.embed("Sample content");
int dimensions = vector.length;
~~~

If the provider or model supports configuring output dimensions, use that exact option when generating embeddings for both documents and queries. Do not truncate or pad vectors manually to force them to match the Redis schema. Those operations alter the representation produced by the model and can break the geometry of the vector space.

Do not assume every model outputs 1,536-dimensional vectors. Size depends on the model, version, and provider options. The 1,536 value in this article is used solely to illustrate configuration.

### 2.3. DIM in Redis must match exactly

In a Redis vector index, the DIM attribute is the width of the vector field. Vectors used for writing or querying must have this exact dimension count. If the index declares 1,536 but the model returns 3,072 elements, the vector is incompatible with the schema.

With RedisVectorStore, current Spring AI documentation highlights a situation that warrants explicit checking: a record with a wrongly sized vector may still be written to Redis without being indexed, so the record exists yet searches never return it. The hash_indexing_failures metric in FT.INFO can help detect this indexing failure. Therefore, verify dimensions before loading data and monitor index status after ingestion.

### 2.4. What does choosing dimensions affect?

More dimensions do not automatically yield better results. Use the dimension size the model was designed or configured to support. When a model allows selecting multiple output sizes, compare them on a labeled query set.

| Factor | What may happen when increasing dimensions |
|---|---|
| Vector storage size | Increases because each vector holds more elements |
| Index storage size | Increases further due to index structures and metadata |
| Distance computation time | May increase due to processing more coordinates |
| Retrieval quality | May improve or remain unchanged; must be measured on real data |
| Storage and transfer cost | May increase with vector size |

If Redis stores vectors as FLOAT32, raw vector data alone takes roughly dimensions × 4 bytes per vector. For example, 1,536 dimensions corresponds to about 6 KiB for the raw vector. This is not the full footprint of a record: keys, content, metadata, Redis overhead, and index overhead also count; HNSW additionally needs memory for link graphs.

### 2.5. When does the index need to be recreated?

Dimensions are part of the vector field schema. If switching models or output options changes the dimension count, you cannot simply edit dimensions in application configuration and keep using the old index.

A safe migration plan typically includes:

1. Create a new index with the appropriate DIM.
2. Re-generate embeddings for documents using the new model and configuration.
3. Load data into the new index.
4. Run quality tests and verify queries work.
5. Switch the application to the new index after backfill completes.
6. Clean up the old index per retention policy.

If you only change DIM while keeping old vectors, the application may mix data from incompatible representation spaces or lose retrieval capability.

## 3. Choosing a distance metric

The metric determines how distance or similarity is measured between a query vector and document vectors. Redis supports three primary options in RedisVectorStore: **COSINE**, **L2**, and **IP**.

### 3.1. COSINE

Cosine measures the cosine of the angle between two vectors:

\[
\operatorname{cosine}(u,v)=
\frac{u\cdot v}{\|u\|\|v\|}
\]

This metric focuses on vector direction and depends less on vector magnitude. COSINE is often a suitable starting choice for semantic embeddings when the model or model documentation recommends cosine similarity.

Choose COSINE when:

- The model was evaluated or documented for use with cosine similarity.
- Vector magnitude does not carry ranking information the application wants to leverage.
- You want a common, easy-to-interpret configuration for semantic retrieval.

Do not treat COSINE as the universally right default for every model. Check the model's documentation and evaluate on real data.

### 3.2. L2 (Euclidean distance)

L2 measures the Euclidean distance between two vectors:

\[
d_{L2}(u,v)=
\sqrt{\sum_{i=1}^{n}(u_i-v_i)^2}
\]

L2 considers both the direction and magnitude of vectors. Two vectors pointing in the same direction with different magnitudes can have a substantial L2 distance.

Consider L2 when the model or training procedure was designed for comparison with Euclidean distance, or when experimental results show L2 fits the dataset better. Ensure vector normalization, if applied, is applied consistently across both documents and queries.

### 3.3. IP (Inner Product)

Inner Product is based on the dot product:

\[
u\cdot v=\sum_{i=1}^{n}u_i v_i
\]

In Redis's IP distance definition, the value is expressed as 1 - u·v; a smaller distance represents a closer vector under that metric. Inner product depends on both vector direction and magnitude. If a model was trained to rank using dot product, IP can be a suitable choice.

If vectors are normalized to unit length 1, dot product and cosine yield equivalent ranking order. However, do not manually normalize vectors unless the model or provider guidelines call for it; changing the norm alters the meaning of IP.

### 3.4. Comparing the three metrics

| Metric | Measures | Characteristics | When to try |
|---|---|---|---|
| COSINE | Angle between two vectors | Less sensitive to vector magnitude | Semantic embeddings recommended with cosine |
| L2 | Straight-line distance | Sensitive to both magnitude and vector position | Models/tasks designed for Euclidean distance |
| IP | Dot product (Redis uses distance form 1 - dot) | Depends on both direction and norm | Models trained or evaluated with dot product |

Redis computes distance according to the declared metric; smaller distance means closer vectors. Spring AI's RedisVectorStore documentation notes that similarity scores returned at the integration layer are normalized to a 0–1 scale, where 1 indicates the highest similarity. Distinguish adapter-returned scores from raw distance values when inspecting Redis commands or dashboards.

### 3.5. The metric must align with the model and index

Do not create an index with COSINE yet interpret results as L2, or compare scores from two indexes with different metrics as if they shared the same scale.

When changing metrics:

- Check the model and provider guidelines.
- Create a new index with the appropriate metric if the current schema cannot be altered in a supported manner.
- Ensure document and query vectors use the same model, version, and preprocessing rules.
- Re-run the evaluation suite to calibrate thresholds and result ordering.

## 4. How do FLAT and HNSW differ?

Redis supports FLAT and HNSW for vector indexing in the RedisVectorStore integration. The two algorithms locate neighbors differently and serve different requirements.

### 4.1. FLAT: exact search

FLAT performs brute-force search: it compares the query vector against vectors in the evaluated dataset and selects the closest matches. Because it examines all candidates in the search scope, FLAT can deliver exact nearest-neighbor results according to the chosen metric.

Advantages:

- Exact results under the configured metric.
- Simple configuration, with no graph parameters to tune.
- Useful as a baseline to measure Recall@K of approximate algorithms.
- Suitable for small datasets or when exact accuracy is a key requirement.

Limitations:

- Search work scales roughly linearly with the number of vectors examined.
- Latency can grow rapidly when vector count is large or concurrency is high.
- Still stores vectors and index metadata; FLAT does not eliminate storage costs.

### 4.2. HNSW: approximate nearest-neighbor search

HNSW (Hierarchical Navigable Small World) builds a multi-layer graph. Upper layers contain a subset of data points; when querying, the algorithm traverses the layers to reach neighborhoods likely to hold relevant vectors.

HNSW is an approximate nearest neighbor (ANN) algorithm. It typically reduces the amount of data inspected compared to a full scan, improving latency and scalability on large datasets. In return, results are not guaranteed to match FLAT's exact top K; quality depends on build and query parameters.

Advantages:

- Faster search on many large datasets.
- Tunable trade-off among recall, latency, and memory.
- Suited to systems requiring high throughput and fast responses.

Limitations:

- Consumes extra memory for the graph structure.
- Building the index can take more time and resources.
- Recall must be measured since results are approximate.
- HNSW parameters can significantly change latency and quality.

### 4.3. Comparing FLAT and HNSW

| Criterion | FLAT | HNSW |
|---|---|---|
| Search method | Scans and compares vectors in scope | Traverses a multi-layer graph |
| Result type | Exact nearest neighbors per metric | Approximate nearest neighbors |
| Latency as data grows | Grows with vectors examined | Typically scales better |
| Memory | Vectors and index structures | Vectors plus link graph |
| Build time | Relatively simple | Has graph construction cost |
| Tuning parameters | Minimal | M, EF_CONSTRUCTION, EF_RUNTIME |
| Typical role | Small datasets, exact baseline | Large datasets, speed-oriented workloads |

Do not rely on a fixed vector-count threshold to pick an algorithm. Redis documentation offers reference scale points, yet the actual crossover depends on vector dimensions, hardware, concurrent query volume, metadata filters, recall targets, and memory budget.

## 5. Tuning HNSW

Spring AI RedisVectorStore exposes common parameters for tuning HNSW. Default values in current Spring AI documentation are M = 16, EF_CONSTRUCTION = 200, and EF_RUNTIME = 10. These are starting points, not an optimal configuration for every system.

### 5.1. M

M is the maximum number of connections a node has to other nodes within a graph layer. A larger M generally produces a denser graph:

- Can improve recall.
- Increases memory used for links.
- Makes index building more resource-intensive.

Try multiple M values on a representative dataset while tracking recall and memory together.

### 5.2. EF_CONSTRUCTION

EF_CONSTRUCTION controls the number of candidates considered during graph construction:

- Higher values can produce a higher-quality graph and improve recall.
- Index build time and resource usage increase.
- Primarily affects the quality of the constructed index structure.

If ingestion runs in large batches, a high EF_CONSTRUCTION can prolong load and index-rebuild times. Factor this cost into data update workflows.

### 5.3. EF_RUNTIME

EF_RUNTIME controls the number of candidates considered during search:

- Higher values generally increase the likelihood of finding true neighbors.
- Query latency and CPU work may increase.
- Can be tuned to meet SLAs and query load.

EF_RUNTIME is well suited for experimenting with trade-offs during operations. Measure p50, p95, and p99 latency alongside Recall@K rather than looking only at average duration.

### 5.4. Parameter table and tuning guidance

| Parameter | Spring AI reference default | Increasing it may | What to monitor |
|---|---:|---|---|
| M | 16 | Increase connections, potentially raising recall and memory | RAM, index build time, Recall@K |
| EF_CONSTRUCTION | 200 | Improve graph quality, increase build time | Ingestion/rebuild time, Recall@K |
| EF_RUNTIME | 10 | Examine more candidates, potentially raising recall and latency | p95 latency, CPU, Recall@K |

Do not raise all three parameters simultaneously and then guess which one produced an improvement. Change one controlled group at a time while keeping the query set, model, metric, topK, and filters constant across comparisons.

## 6. Configuring RedisVectorStore in Spring AI

### 6.1. Dependency and Redis requirements

With Spring Boot auto-configuration, the current starter is:

~~~xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-vector-store-redis</artifactId>
</dependency>
~~~

The application must also configure an **EmbeddingModel**. Redis must provide Redis Search and Query along with the storage capabilities used by the adapter; Spring AI documentation requires a Redis Stack instance or compatible service.

### 6.2. application.yml configuration

The following example illustrates a 1,536-dimensional index with COSINE and HNSW:

~~~yaml
spring:
  data:
    redis:
      host: localhost
      port: 6379
  ai:
    vectorstore:
      redis:
        initialize-schema: true
        index-name: knowledge-index
        prefix: "knowledge:"
        dimensions: 1536
        distance-metric: COSINE
        vector-algorithm: HNSW
        hnsw-m: 16
        hnsw-ef-construction: 200
        hnsw-ef-runtime: 10
~~~

The dimensions, index name, and HNSW parameters in this example must be replaced with verified settings for your application. Specifically, dimensions = 1536 is only valid if EmbeddingModel actually returns 1,536-dimensional vectors.

Some important RedisVectorStore defaults in current Spring AI documentation:

| Property | Reference default |
|---|---|
| initialize-schema | false |
| index-name | spring-ai-index |
| prefix | embedding: |
| distance-metric | COSINE |
| vector-algorithm | HNSW |
| hnsw-m | 16 |
| hnsw-ef-construction | 200 |
| hnsw-ef-runtime | 10 |

Schema initialization is opt-in. In development environments it can be enabled for experimentation. In production, manage index creation and changes as a controlled migration to prevent multiple application instances from altering schemas on their own.

### 6.3. Builder configuration

If not using auto-configuration, you can construct RedisVectorStore with the builder:

~~~java
import org.springframework.ai.embedding.EmbeddingModel;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.ai.vectorstore.redis.RedisVectorStore;
import org.springframework.ai.vectorstore.redis.RedisVectorStore.Algorithm;
import org.springframework.ai.vectorstore.redis.RedisVectorStore.DistanceMetric;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import redis.clients.jedis.RedisClient;

@Configuration
public class RedisVectorStoreConfiguration {

    @Bean
    RedisClient redisClient() {
        return RedisClient.builder()
                .hostAndPort("localhost", 6379)
                .build();
    }

    @Bean
    VectorStore vectorStore(
            RedisClient redisClient,
            EmbeddingModel embeddingModel
    ) {
        return RedisVectorStore.builder(redisClient, embeddingModel)
                .indexName("knowledge-index")
                .prefix("knowledge:")
                .dimensions(1536)
                .distanceMetric(DistanceMetric.COSINE)
                .vectorAlgorithm(Algorithm.HNSW)
                .hnswM(16)
                .hnswEfConstruction(200)
                .hnswEfRuntime(10)
                .initializeSchema(true)
                .build();
    }
}
~~~

This is an illustrative configuration; use the exact Spring AI and Jedis versions matching your project's BOM. Production Redis credentials should come from secret/configuration management rather than being hardcoded in source code.

### 6.4. Adding and searching Documents

Once configured, business services can work through the **VectorStore** abstraction:

~~~java
import java.util.List;
import java.util.Map;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.stereotype.Service;

@Service
public class RedisKnowledgeService {

    private final VectorStore vectorStore;

    public RedisKnowledgeService(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    public void index() {
        List<Document> documents = List.of(
                new Document(
                        "Redis supports vector storage and nearest-neighbor search.",
                        Map.of("category", "database")
                ),
                new Document(
                        "HNSW uses a multi-layer graph for approximate vector search.",
                        Map.of("category", "vector-search")
                )
        );

        vectorStore.add(documents);
    }

    public List<Document> search(String question) {
        SearchRequest request = SearchRequest.builder()
                .query(question)
                .topK(5)
                .build();

        return vectorStore.similaritySearch(request);
    }
}
~~~

With RedisVectorStore, calling add(...) coordinates with EmbeddingModel to generate embeddings and save Documents into Redis. When searching, a query vector is generated from the question and compared against indexed vectors using the configured metric and algorithm.

## 7. Choosing FLAT or HNSW by use case

You can use the following guidelines to pick an initial configuration:

| Context | Choice to try first | Reason |
|---|---|---|
| Small dataset, exact top K required | FLAT | Exact results, simple setup |
| Baseline needed to evaluate recall | FLAT | Reference standard for comparing ANN |
| Fast-growing data, low latency needed | HNSW | Approximate search with scalability |
| High query load, recall/latency tuning needed | HNSW | Exposes runtime parameters for tuning |
| Unclear scale and SLA requirements | Try both | Measure on representative data and load |

An experimental workflow:

1. Generate the same set of embeddings and metadata.
2. Build a FLAT index and run the evaluation query suite to obtain exact results.
3. Build an HNSW index with default settings.
4. Compare HNSW's Recall@K against FLAT's results.
5. Tune M, EF_CONSTRUCTION, and EF_RUNTIME step by step.
6. Measure p50/p95 latency, throughput, memory, and ingestion time.
7. Choose the configuration that satisfies both quality and operational requirements.

Do not compare two indexes using different models, dimensions, or metrics to conclude which algorithm is better. Keep data and other conditions identical in comparisons.

## 8. Evaluating quality and performance

### 8.1. Recall@K

For HNSW, Recall@K can be computed by comparing the set of K results against the exact K results from FLAT on the same query:

\[
\operatorname{Recall@K}=
\frac{|R_{HNSW}\cap R_{FLAT}|}{K}
\]

Where R_HNSW is the set of IDs returned by HNSW and R_FLAT is the exact set of IDs from FLAT. If fewer than K results are actually returned, define a consistent calculation method across the entire evaluation.

Recall@K measures how well HNSW recovers exact candidates. It does not directly measure whether a document answers the business question accurately; therefore, a labeled dataset is still required to evaluate real retrieval quality.

### 8.2. Latency and throughput

Track at least:

- p50, p95, and p99 latency.
- Queries per second (QPS).
- Redis CPU and memory.
- Index build or update time.
- Error and timeout rates.

Measure under near-production conditions: concurrent client count, dataset size, metadata filters, and matching topK. A configuration that shows low latency for a single isolated query may not hold up as concurrent load increases.

### 8.3. Memory footprint

Estimate raw vector capacity first from dimensions and data type. Then measure actual Redis memory because HNSW requires extra graph links, and content and metadata also consume memory.

If memory is the primary constraint, consider reducing dimensions when supported by the model, choosing a vector data type supported by your Redis version, and evaluating compression options supported by Redis. Changes to data types or compression must be verified for compatibility with both Redis and the Spring AI adapter before adoption.

## 9. Configuration changes and index lifecycle management

DIM, metric, and algorithm properties belong to the vector field definition. Changing any of these properties can require creating a new index and reloading data. Do not assume a Spring Boot restart will automatically convert an existing index.

Manage indexes by version:

- knowledge-v1: initial model, dimensions, metric, and algorithm.
- knowledge-v2: new index with the evaluated configuration.

Migration workflow:

1. Record the model, version, dimensions, metric, and algorithm of the current index.
2. Create a new index with its own name and prefix.
3. Backfill all documents and embeddings into the new index.
4. Check record counts, indexing errors, and retrieval quality.
5. Run production-like test queries against both indexes.
6. Cut over the application to the new index.
7. Retain the old index during the policy-defined rollback window before cleaning up.

In Spring AI, initialize-schema defaults to false in current documentation. Enabling automatic schema creation should be weighed by environment. Production should have explicit index migration and verification procedures.

## 10. Common issues

| Symptom | Possible cause | Resolution |
|---|---|---|
| Document written but missing from search | Vector width does not match DIM so it is not indexed | Check actual vectors, schema, and hash_indexing_failures in FT.INFO |
| Error when adding vectors | Model or options return different dimensions than index | Align model dimensions and create a matching index |
| Unreasonable ranking results | Metric does not match the model | Evaluate COSINE, L2, and IP on the same query set |
| HNSW returns different results from FLAT | HNSW is ANN and does not guarantee exact top K | Measure Recall@K and tune parameters |
| HNSW consumes high RAM | High M or large graph | Measure memory; try lowering M if recall remains acceptable |
| Slow index build | High EF_CONSTRUCTION or large batch/ingestion | Evaluate the trade-off between build time and recall |
| High query latency | High EF_RUNTIME, high concurrency, or expensive filters | Measure p95, tune runtime, and inspect filters |
| Dimensions changed but old data not found | Index/schema and embeddings have mismatched sizes | Create a new index and re-embed |
| Schema not created | initialize-schema not enabled or missing permissions | Check configuration and Redis permissions |
| Metadata missing in results | Metadata field to return is not declared in RedisVectorStore | Declare required metadata fields and inspect schema |

## 11. Configuration selection checklist

- Confirm the model and actual embedding dimensions.
- Declare DIM matching the output vectors.
- Never manually truncate, pad, or mix vectors from incompatible spaces.
- Choose COSINE, L2, or IP based on model guidelines and evaluation data.
- Understand that Redis treats smaller distance as closer; verify how the Spring AI adapter normalizes similarity scores.
- Use FLAT as an exact baseline when measuring ANN recall.
- Choose HNSW when scaling search and approximate trade-offs are acceptable.
- Tune M, EF_CONSTRUCTION, and EF_RUNTIME via controlled experiments.
- Measure Recall@K, Precision@K, p95 latency, QPS, RAM, and index build time.
- Check FT.INFO and indexing failure metrics after ingestion.
- Manage changes to DIM, metric, and algorithm as index migrations.
- Re-test full retrieval before shifting traffic to a new index.

## 12. Conclusion

The three critical choices when configuring a Redis vector index are dimensions, distance metric, and search algorithm. Dimensions must match the vectors generated by **EmbeddingModel** exactly. The COSINE, L2, or IP metric must align with how the model represents and ranks vectors. FLAT provides exact search, while HNSW uses a graph for approximate nearest-neighbor search with tunable trade-offs among recall, latency, and memory.

In Spring AI, **RedisVectorStore** lets you configure these properties via application properties or the builder. Verify schema initialization, dimensions, and indexing status; when changing foundational settings, create a new index, reload embeddings, and evaluate before switching the application.

The final choice must be grounded in the same representative dataset and queries. Once recall, latency, throughput, memory, and index build costs are measured, the development team can pick a Redis configuration that fits the application's semantic search requirements.

## References

- [Spring AI – Redis Vector Store](https://docs.spring.io/spring-ai/reference/api/vectordbs/redis.html)
- [Redis – Vector search concepts](https://redis.io/docs/latest/develop/ai/search-and-query/vectors/)
- [Redis – Search and indexing concepts](https://redis.io/docs/latest/develop/ai/redisvl/concepts/search-and-indexing/)
