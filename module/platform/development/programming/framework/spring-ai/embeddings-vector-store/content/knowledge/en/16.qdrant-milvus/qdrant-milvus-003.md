# Preparing a Qdrant Collection with Compatible Dimensions and Distance Metric

Before ingesting embeddings into Qdrant, you must create a collection whose vector configuration matches your application's `EmbeddingModel`. The two most important parameters are **dimensions (vector size)** and **distance metric**. The dimensions must equal the exact vector length returned by the model; the metric must match how the model was trained and how the application wants to rank results.

If a collection is created with the wrong dimensions, Qdrant rejects vectors of mismatched length. If the wrong metric is chosen, writes and queries may still run, but result ordering no longer reflects the intended semantic goal. For the `SPRING_AI_EMBEDDINGS_VECTOR_STORE` module, identify the model, verify a sample vector, create the collection, read back the configuration, and only then connect `QdrantVectorStore`.

## 1. Collections, Points, Vectors, and Payloads

Qdrant organizes data by collection. A collection is a set of points; each point has an ID, one or more vectors, and an optional payload.

```mermaid
flowchart TD
    A["Qdrant instance"] --> B["Collection: knowledge_chunks"]
    B --> C["Point 1"]
    B --> D["Point 2"]
    B --> E["Point N"]
    C --> F["Vector: 1536 dimensions"]
    C --> G["Payload: text, sourceId, tenantId..."]
    D --> H["Vector: 1536 dimensions"]
    D --> I["Payload"]
```

For a collection with a single unnamed dense vector, all vectors in the collection must share the same dimensions and are compared using the metric selected at collection creation. The payload holds document content or metadata such as `sourceId`, `tenantId`, `category`, `page`, and `chunkIndex`; the payload does not affect vector dimensions.

Spring AI maps a `Document` to a Qdrant point. Content is stored in the payload field (`doc_content` by default), metadata is stored alongside it, and the embedding is stored in the vector field. The `Document` ID is used as the point identifier according to the `QdrantVectorStore` implementation.

## 2. What Is Vector Size?

Vector size is the number of floating-point elements in an embedding. If a model returns:

```text
[0.12, -0.08, 0.31, 0.44, ...]
```

and the array has 1,536 elements, the vector size is `1536`. Dimensions are not character counts, word counts, chunk counts, or payload sizes.

For instance, one embedding model might return 384-dimensional vectors while another returns 768 or 1,536 dimensions. Even models from the same family can offer multiple output size options. Therefore, never grab a familiar number from an online example and assume it is your active model's dimension.

In a single-vector collection, Qdrant validates vector dimensions on both writes and vector searches. Every submitted vector must have the exact number of elements declared in the collection configuration.

## 3. Determining Dimensions from EmbeddingModel

Spring AI defines `EmbeddingModel.dimensions()` to retrieve embedding dimensions. The default API may call the embedding endpoint to determine the size if the implementation does not know the dimensions upfront; implementations that know them upfront can override this method.

```java
import org.springframework.ai.embedding.EmbeddingModel;

public int getEmbeddingDimensions(EmbeddingModel embeddingModel) {
    return embeddingModel.dimensions();
}
```

When integrating with a provider that supports output dimension reduction, ensure `EmbeddingModel` is configured with that option before reading dimensions. For example, if the base model has 3,072 dimensions but the application requests an output dimension of 1,536, the collection must declare 1,536 and queries must use the same output configuration.

### 3.1. Verifying with a Sample Vector

A direct check is to generate a probe embedding and measure the array length:

```java
import org.springframework.ai.embedding.EmbeddingModel;

public void verifyEmbeddingDimensions(
        EmbeddingModel embeddingModel,
        int expectedDimensions) {

    float[] probe = embeddingModel.embed("Qdrant vector dimension check");

    if (probe.length != expectedDimensions) {
        throw new IllegalStateException(
            "Embedding dimension mismatch: expected " + expectedDimensions
                + " but model returned " + probe.length
        );
    }
}
```

This is a one-time check at initialization or in integration tests, not an operation to repeat on every request. Calling the model for a probe vector can incur requests and cost; in production, you can rely on verified dimensions from the model configuration and re-verify only when changing model/version.

### 3.2. Do Not Confuse Dimensions with Model Identity

Two models can both return 1,536-dimensional vectors yet still produce two incompatible embedding spaces. Matching dimensions only confirm compatible data shape; they do not guarantee vectors are semantically comparable.

Track the following details together:

- Provider, model name, and revision/model snapshot.
- Output dimensions or dimension reduction settings.
- Preprocessing configuration and input type (document/query) if the model distinguishes them.
- The metric the model was trained on or recommends.
- Vector normalization rules if handled by the application itself.

If you switch models while keeping the same dimensions, you still need to re-evaluate retrieval and usually re-generate embeddings. Never mix vectors from two incompatible models just because they share the same element count.

## 4. Distance Metrics Determine How Qdrant Compares Vectors

The metric is declared in the collection's vector configuration. Qdrant supports the following common dense metrics:

| Qdrant Metric | Meaning | Characteristics |
|---|---|---|
| `Cosine` | Similarity based on the angle between two vectors. | Insensitive to vector magnitude; commonly used for text embeddings. Qdrant normalizes vectors on ingest to optimize cosine search. |
| `Dot` | Dot product. | Considers both direction and magnitude; effective when the model outputs unit-normalized vectors trained for dot product. |
| `Euclid` | Euclidean/L2 distance. | Measures absolute geometric distance; sensitive to vector magnitude. |
| `Manhattan` | Sum of absolute differences per dimension (L1). | Suitable when training/model design targets L1. |

Do not pick a metric merely because it sounds popular or yields easy-to-read scores. Follow the embedding model's documentation and benchmark results on a representative query set.

### 4.1. Cosine

Cosine measures the angle between the query vector and stored vectors. For many sentence embedding models, vector direction carries semantic meaning, making cosine a common default.

Qdrant implements cosine using dot product on normalized vectors. Vectors are automatically normalized upon upload into a cosine collection. Thus, there is no need to normalize manually unless your model or pipeline specifically requires it.

### 4.2. Dot Product

Dot product computes the sum of element-wise products. Vector magnitude influences the score. If a model produces vectors with norm 1 and was trained for dot product, ranking may match cosine; however, do not assume this holds for every model.

### 4.3. Euclid

Euclidean distance measures L2 distance. The closer two vectors are, the smaller the distance. This metric is sensitive to vector scale and norm; use it when the model was trained for or recommends L2.

### 4.4. Manhattan

Manhattan distance sums the absolute differences across each dimension. This is an L1 metric, occasionally suited to models or data trained for it. Qdrant has supported `Manhattan` since version 1.7.

## 5. Choosing a Metric Based on the Embedding Model

Selection should follow the model's contract:

1. Read the model documentation to identify the recommended or training metric.
2. Check whether the model normalizes its output vectors.
3. Confirm query embeddings and document embeddings use the exact same model/version and configuration.
4. Build a relevance-labeled query set and test viable metrics if the model docs permit.
5. Compare Recall@K, nDCG@K, Precision@K, and latency.
6. Select the metric, create the collection, and document the decision alongside the model/version.

For a standard sentence embedding model, `Cosine` is a reasonable starting point. For models trained for dot product or L2, use the corresponding metric. Choosing a metric does not replace retrieval evaluation.

## 6. Creating a Collection via the REST API

Suppose the model outputs 1,536-dimensional vectors and the model documentation recommends cosine. You can create the collection via Qdrant's HTTP API:

```bash
curl -X PUT "http://localhost:6333/collections/knowledge_chunks" \
  -H "Content-Type: application/json" \
  -d '{
    "vectors": {
      "size": 1536,
      "distance": "Cosine"
    }
  }'
```

`1536` is illustrative only. Replace it with the verified dimensions from `EmbeddingModel`. When using Qdrant Cloud or an instance with API key authentication enabled, include the `api-key` header according to your environment's security guidelines.

The REST API is typically exposed on HTTP port `6333`; the Spring AI Qdrant client defaults to gRPC on port `6334`. Distinguish the port used to create/inspect collections via REST from the port the Spring AI app uses for gRPC communication.

## 7. Creating a Collection with the Qdrant Java Client

The Qdrant Java client can create collections directly over gRPC:

```java
import io.qdrant.client.QdrantClient;
import io.qdrant.client.QdrantGrpcClient;
import io.qdrant.client.grpc.Collections.Distance;
import io.qdrant.client.grpc.Collections.VectorParams;

public class QdrantCollectionSetup {

    public void createKnowledgeCollection() throws Exception {
        QdrantClient client = new QdrantClient(
            QdrantGrpcClient.newBuilder("localhost", 6334, false).build()
        );

        client.createCollectionAsync(
            "knowledge_chunks",
            VectorParams.newBuilder()
                .setSize(1536)
                .setDistance(Distance.Cosine)
                .build()
        ).get();
    }
}
```

This example assumes Qdrant is running locally without TLS and that the model actually returns 1,536-dimensional vectors. When connecting to Qdrant Cloud or production environments, configure TLS, API key, timeouts, and client lifecycle management according to your Java client version's documentation.

Do not blindly run collection creation on every startup. In a real application, check whether the collection already exists and verify its configuration; if it already exists, do not recreate it or wipe data just to make startup pass.

## 8. Reading Back Collection Info to Verify

After creating the collection, call the API:

```bash
curl "http://localhost:6333/collections/knowledge_chunks"
```

In the response, inspect `config.params.vectors.size` and `config.params.vectors.distance`. Example expected output:

```json
{
  "result": {
    "config": {
      "params": {
        "vectors": {
          "size": 1536,
          "distance": "Cosine"
        }
      }
    },
    "status": "green"
  },
  "status": "ok"
}
```

The response above is abbreviated for illustration; Qdrant also returns HNSW config, optimizer config, shard counts, and payload schema. `green` indicates the collection is ready; while new data is being optimized, status may temporarily be `yellow`. A `red` status indicates an error requiring investigation.

Do not rely on `points_count` or `indexed_vectors_count` as exact counts immediately after each write. Qdrant documents these fields as approximate metrics that can fluctuate during internal optimization.

## 9. Configuring QdrantVectorStore in Spring AI

Spring AI 2.1 provides the starter:

```xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-vector-store-qdrant</artifactId>
</dependency>
```

Manage versions with the Spring AI BOM compatible with your project's Spring Boot version. Configure the connection in `application.yml`:

```yaml
spring:
  ai:
    vectorstore:
      qdrant:
        host: localhost
        port: 6334
        collection-name: knowledge_chunks
        content-field-name: doc_content
        use-tls: false
        initialize-schema: false
        dimensions: 1536
```

Key fields:

| Property | Role |
|---|---|
| `host` | Qdrant hostname/IP. |
| `port` | gRPC port; defaults to `6334`. |
| `collection-name` | Name of the collection Spring AI will use. |
| `content-field-name` | Payload field storing content; defaults to `doc_content`. |
| `use-tls` | Enable TLS for the connection as appropriate for the environment. |
| `initialize-schema` | Allow Spring AI to create the collection when needed. Current default is `false`. |
| `dimensions` | Collection dimensions; used during schema initialization and for vector validation in certain upsert flows. |

In the example, the collection was manually created with `size=1536` and `distance=Cosine`, so `initialize-schema` is set to `false`. The `dimensions` value must match the collection and the model.

### 9.1. When to Enable initialize-schema?

Spring AI can initialize the schema automatically if `initialize-schema=true` in properties or `.initializeSchema(true)` in the builder. When the collection does not exist yet, `QdrantVectorStore` creates it using cosine similarity and the configured dimensions; if dimensions are not configured, the implementation may obtain them from `EmbeddingModel`.

Auto-creation is convenient for demos or environments requiring automatic cosine initialization. If your model requires `Dot`, `Euclid`, or `Manhattan`, pre-create the collection via the Qdrant API with the exact metric, then point Spring AI to the existing collection. Do not enable auto-initialization assuming it will infer the metric from the model; current Spring AI behavior uses `Cosine` when creating collections automatically.

In Spring AI 2.1, schema initialization is opt-in and defaults to `false`; older versions may have different default behavior. Always check documentation matching your project's exact BOM version.

### 9.2. Using QdrantVectorStore in a Service

Once the `EmbeddingModel` and Qdrant beans are configured, services can use the common interface:

```java
import java.util.List;
import java.util.Map;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.stereotype.Service;

@Service
public class KnowledgeVectorService {

    private final VectorStore vectorStore;

    public KnowledgeVectorService(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    public void index() {
        vectorStore.add(List.of(
            new Document(
                "qdrant-intro-001",
                "Qdrant stores vectors in collections and searches by distance metric.",
                Map.of("sourceId", "qdrant-guide", "section", "intro")
            )
        ));
    }

    public List<Document> search(String question) {
        return vectorStore.similaritySearch(
            SearchRequest.builder()
                .query(question)
                .topK(5)
                .build()
        );
    }
}
```

When `add` is called, Spring AI uses the configured `EmbeddingModel` to generate vectors for `Document` instances and sends points to the collection. When searching with query text, the corresponding model generates the query vector. Both flows must use an embedding space compatible with the stored vectors.

## 10. Verifying Dimensions Before Writing Data

A startup or deployment check can verify configuration from three sides:

1. Dimensions declared in application configuration.
2. Dimensions returned by the embedding model or sample vector.
3. Dimensions read from Qdrant's collection info.

Example checklist table:

| Source | Example Value | Expected Outcome |
|---|---:|---|
| `spring.ai.vectorstore.qdrant.dimensions` | 1536 | Agreed value in configuration. |
| `embeddingModel.dimensions()` | 1536 | Matches expected dimensions. |
| `embeddingModel.embed(text).length` | 1536 | Sample vector has exact length. |
| Qdrant `config.params.vectors.size` | 1536 | Collection accepts model vectors. |

If any value differs, halt indexing and fix the configuration. Never try to force vectors to fit by zero-padding, truncating elements, or altering dimensions; doing so corrupts the representation produced by the model.

If using named vectors, verify dimensions per vector name rather than checking a single global `size` for the entire collection.

## 11. Named Vectors When Multiple Embeddings Are Needed per Point

Qdrant supports named vectors. Each vector name within the same point can have its own dimensions and metric. This feature is useful when one point needs multiple representations, such as a text vector, an image vector, or two embedding models serving different query styles.

Example creating a collection with two dense named vectors:

```json
{
  "vectors": {
    "text_v1": {
      "size": 1536,
      "distance": "Cosine"
    },
    "image_v1": {
      "size": 768,
      "distance": "Dot"
    }
  }
}
```

Each point can store vectors under their respective names. When querying with the Qdrant API, the request must select the appropriate vector name. You cannot take a 1,536-dimensional text vector and search against the 768-dimensional `image_v1` configuration.

Spring AI's `QdrantVectorStore` abstraction in the basic setup targets a single vector space configured for the store. If you need named vector selection or Qdrant-specific multi-vector queries, check the capabilities of your exact Spring AI version; if the adapter does not expose that option, use the Qdrant native client inside a dedicated adapter instead of assuming `VectorStore` selects vector names automatically.

## 12. Changing Dimensions or Metric: Planning a Migration

For an existing single-vector collection, you cannot simply send vectors of a different dimension or request a different metric and expect Qdrant to mutate the schema. Vector size and distance are fixed parts of the created vector configuration.

If a new model changes dimensions or metric, there are two common paths:

### 12.1. Create a New Collection and Switch via Alias

1. Create a new collection with the right dimensions and metric for the new model.
2. Re-embed source data and write to the new collection.
3. Run evaluation queries to confirm quality and latency.
4. Update the alias to point from the old collection to the new collection using Qdrant's alias operation.
5. Monitor post-cutover, retain the old collection during a rollback window, and only then delete it.

Example creating an alias:

```json
{
  "actions": [
    {
      "create_alias": {
        "collection_name": "knowledge_chunks_v2",
        "alias_name": "knowledge_chunks_current"
      }
    }
  ]
}
```

Qdrant supports atomic alias updates. Applications can reference a stable alias instead of hard-coding versioned collection names.

### 12.2. Add a New Named Vector If Your Qdrant Version Supports It

Starting with Qdrant 1.18.0, named vectors can be added to or removed from an existing collection schema. This supports model migration: add a new vector name with the new dimensions/metric, re-embed points into the new vector, switch queries to the new vector, and remove the old vector once complete.

This does not modify the old vector's dimensions/metric in place. You are adding a new vector space alongside the existing one. Ensure all points have been populated with the new vector before switching queries; points that have not been re-embedded will lack values for the new named vector.

## 13. Common Mistakes When Creating Collections

- **Hard-coding dimensions from examples:** the actual model may return a different dimension count. Measure vectors from `EmbeddingModel` and inspect collection info.
- **Guessing dimensions from the model name:** models have multiple variants or custom output dimension options. Check the actual runtime configuration.
- **Choosing a metric by gut feeling:** a metric misaligned with model training can degrade ranking. Follow model documentation and retrieval benchmarks.
- **Enabling initialize-schema expecting automatic metric detection:** Spring AI creates collections with cosine when auto-initializing. Pre-create the collection if another metric is required.
- **Enabling initialize-schema on an existing collection:** may trigger unwanted initialization behavior depending on version/implementation. Set `false` when the collection is managed separately.
- **Using the wrong port:** REST API is usually on `6333`, while the Spring AI client defaults to gRPC `6334`. Verify endpoint and TLS settings.
- **Inconsistent indexing and query models:** vectors with identical dimensions can still belong to different embedding spaces. Use the exact same model/version and configuration.
- **Changing dimensions while keeping the old collection:** Qdrant rejects vectors of the wrong size. Create a new collection or add a new named vector following a migration plan.
- **Confusing payload fields with vector fields:** `content-field-name` only configures the text field, not dimensions or metric.
- **Creating unnecessary collections:** each collection incurs management and resource overhead. Evaluate payload-based multi-tenancy before splitting collections per tenant.
- **Skipping post-creation verification:** actual settings may differ from property files. Fetch collection info and verify `size`/`distance`.

## 14. Pre-Ingestion Checklist

- [ ] Identified embedding provider, model, revision, and output dimensions.
- [ ] Verified dimensions via `EmbeddingModel.dimensions()` or a sample vector.
- [ ] Checked model docs to select cosine, dot, Euclid, or Manhattan.
- [ ] Aligned model/version and metric between indexing and querying.
- [ ] Created collection with exact `vectors.size` and `vectors.distance`.
- [ ] Called `GET /collections/{name}` to verify configuration after creation.
- [ ] Configured `collection-name`, gRPC port, TLS, and API key for the target environment.
- [ ] Set `initialize-schema=false` if the collection is created/managed outside Spring AI.
- [ ] Configured `dimensions` matching the model and collection when using Spring AI 2.1.
- [ ] Confirmed `content-field-name` matches the payload schema when using an existing collection.
- [ ] Decided whether named vectors are needed or a single dense vector suffices.
- [ ] Prepared a reindex/alias plan in case the model, dimensions, or metric changes.
- [ ] Tested add/search with a few `Document` items before ingesting the entire corpus.

A Qdrant collection acts as the storage contract for vectors: dimensions define the accepted vector shape, while the distance metric defines how ranking works. When these two parameters match the embedding model and are verified prior to ingestion, Spring AI can reliably add and retrieve `Document` instances without hitting schema errors midway through a large data load.

## References

- [Qdrant Documentation: Collections](https://qdrant.tech/documentation/manage-data/collections/)
- [Qdrant Documentation: Vectors](https://qdrant.tech/documentation/manage-data/vectors/)
- [Qdrant Documentation: Distance Metrics](https://qdrant.tech/course/beginners/module-2/distance-metrics/)
- [Qdrant API: Create Collection](https://api.qdrant.tech/api-reference/collections/create-collection)
- [Spring AI Reference: Qdrant Vector Store](https://docs.spring.io/spring-ai/reference/api/vectordbs/qdrant.html)
- [Spring AI API: EmbeddingModel](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/embedding/EmbeddingModel.html)
