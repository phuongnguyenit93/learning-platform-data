# Generating Vectors from Strings, Documents, and Text Lists

In Spring AI, `EmbeddingModel` provides methods to convert text into embedding vectors. You can pass a single string when processing one piece of content, pass a `Document` when content is accompanied by metadata, or pass a list of strings to generate multiple vectors in a single API call. The result is typically `float[]`, where each element is a coordinate of the vector in the embedding space.

The `SPRING_AI_EMBEDDINGS_VECTOR_STORE` module uses embeddings as input for semantic search. During document ingestion, the application generates vectors for content segments; during search, the application generates a vector for the query using a compatible model and compares it against stored vectors. `EmbeddingModel` handles vector generation. `VectorStore` often combines the embedding step with storage and search, so you need to distinguish when to call the model directly and when to delegate that work to the vector store.

## 1. What Does EmbeddingModel Accept and Return?

`EmbeddingModel` is Spring AI's abstraction for embedding models. Applications work with this interface rather than depending directly on each provider's proprietary SDK. As a result, business code can keep a similar invocation pattern when switching providers, although configuration, limits, and certain options still depend on the implementation.

Commonly used methods:

| Method | Input | Result | When to Use |
|---|---|---|---|
| `embed(String text)` | A text string. | A `float[]`. | Generate a vector for a question or a content segment. |
| `embed(Document document)` | A Spring AI `Document`. | A `float[]`. | Generate a vector from document content when keeping data in Document form across the pipeline. |
| `embed(List<String> texts)` | A list of strings. | A `List<float[]>`. | Generate vectors for multiple sentences or chunks. |
| `embedForResponse(List<String> texts)` | A list of strings. | An `EmbeddingResponse`. | When you need both the list of vectors and response metadata returned by the model/provider. |
| `call(EmbeddingRequest request)` | An embedding request containing inputs and options. | An `EmbeddingResponse`. | When you need request/options control at the model API level. |

A vector has a fixed dimensionality determined by the model and embedding configuration in use. For instance, if a model returns vectors with 1,536 dimensions, then every output under that same configuration must have exactly 1,536 elements. The exact count depends on the model and can change when switching models or output configuration.

## 2. Preparing EmbeddingModel in a Spring Service

Typically, Spring AI auto-configures an `EmbeddingModel` bean when the application includes the appropriate starter and provider configuration. The business service only needs to inject this abstraction via constructor injection.

```java
import org.springframework.ai.embedding.EmbeddingModel;
import org.springframework.stereotype.Service;

@Service
public class TextEmbeddingService {

    private final EmbeddingModel embeddingModel;

    public TextEmbeddingService(EmbeddingModel embeddingModel) {
        this.embeddingModel = embeddingModel;
    }
}
```

This example focuses on how to invoke the API. The actual bean is created by the Spring AI configuration for the provider chosen by the application; property names, model IDs, credentials, and starter dependencies vary by provider and Spring AI version.

## 3. Generating a Vector from a String

When the input is just a single sentence or paragraph, call `embed(String)`:

```java
public float[] embedText(String text) {
    if (text == null || text.isBlank()) {
        throw new IllegalArgumentException("Text must not be blank");
    }

    return embeddingModel.embed(text);
}
```

The result is an array of floating-point numbers. A simplified illustrative example:

```text
Input:  "Spring AI supports generating embeddings for text."

Output: [0.0182, -0.2041, 0.7315, ..., 0.0927]
         |       |        |             |
         +-------+--------+-------------+-- vector dimensions
```

The numbers above only illustrate the shape of the data; actual vectors are returned by the model and should not be manually constructed or modified by arbitrarily changing elements.

Key points to remember:

- `embed(String)` returns a vector, not a summarized string or classification label.
- You cannot directly read an individual dimension to infer a specific word or topic. Meaning is expressed through relationships between vectors under an appropriate distance metric.
- Empty or whitespace-only strings carry no business value for embedding; validate inputs before calling the provider.
- Overly long text may exceed the model's token limit. Documents must be split into chunks before generating embeddings.
- Each call can incur latency, rate-limit consumption, and provider cost. Avoid repeated calls for the same content when valid vectors can be reused.

## 4. Generating a Vector from a Document

`Document` is Spring AI's data type for representing content alongside metadata. For example, a chunk may contain text content and metadata identifying the source document, page, section, or tenant.

```java
import java.util.Map;

import org.springframework.ai.document.Document;

public float[] embedDocument() {
    Document document = new Document(
        "PGvector extends PostgreSQL for storing and searching vectors.",
        Map.of(
            "sourceId", "postgres-guide",
            "page", 12,
            "section", "vector-search"
        )
    );

    return embeddingModel.embed(document);
}
```

From a business perspective, `Document` helps keep content and source information in the same object. However, metadata does not automatically become part of the embedded text in every implementation. By default in the API, the text to embed is retrieved via `Document.getText()`. Some implementations support `MetadataMode`, which can format metadata into the content sent to the model according to its configuration. Therefore, verify the behavior of the provider and metadata mode in use.

This establishes an important distinction:

- **Embedded content:** the text portion the model actually receives to convert into a vector.
- **Management metadata:** attributes used for filtering, access control, traceability, and source display.

For example, `tenantId`, `sourceId`, or `page` are usually stored for filtering and source attribution. Do not arbitrarily concatenate all metadata into the embedded text. If the model needs to understand a contextual attribute, deliberately design the input formatting and evaluate its impact on vector quality.

## 5. Generating Vectors from a List of Texts

When you have multiple sentences or chunks, use `embed(List<String>)` instead of writing a loop calling `embed(String)` for each item:

```java
import java.util.List;

public List<float[]> embedTexts(List<String> texts) {
    if (texts == null || texts.isEmpty()) {
        throw new IllegalArgumentException("Texts must not be empty");
    }

    if (texts.stream().anyMatch(text -> text == null || text.isBlank())) {
        throw new IllegalArgumentException("Texts must not contain blank values");
    }

    return embeddingModel.embed(texts);
}
```

Example:

```java
List<String> chunks = List.of(
    "Embeddings convert text into numeric vectors.",
    "VectorStore stores vectors alongside content and metadata.",
    "PGvector supports nearest-neighbor queries in PostgreSQL."
);

List<float[]> vectors = embeddingModel.embed(chunks);

System.out.println("Number of texts: " + chunks.size());
System.out.println("Number of vectors: " + vectors.size());
System.out.println("First vector dimensions: " + vectors.get(0).length);
```

For a valid request, the number of returned vectors must match the number of inputs. Each vector in the list is paired with its corresponding input text in batch order. If the application handles `EmbeddingResponse` directly, it can inspect each `Embedding` result and its index for detailed reconciliation.

Batching reduces overhead compared to calling the provider separately for every text, but it does not mean the provider accepts unlimited texts in a single request. Providers commonly enforce limits on input count, tokens per input, total tokens, request size, or processing time.

### 5.1. Preserving the Relationship Between Text and Vector

Do not store a raw list of vectors and lose the link to their source texts. Maintain a clear pairing structure, for example:

```java
record EmbeddedChunk(String text, float[] vector, int position) {}

List<String> chunks = List.of(
    "First chunk",
    "Second chunk",
    "Third chunk"
);

List<float[]> vectors = embeddingModel.embed(chunks);

List<EmbeddedChunk> embeddedChunks = java.util.stream.IntStream
    .range(0, chunks.size())
    .mapToObj(index -> new EmbeddedChunk(
        chunks.get(index),
        vectors.get(index),
        index
    ))
    .toList();
```

In this example, `position` preserves the chunk's position in the batch. Production systems typically also need `documentId`, `chunkId`, source version, and metadata to support updates, deletions, or data traceability.

### 5.2. Processing Large Batches

If the list contains tens of thousands of chunks, do not send them all in a single request. Split them into batches sized within provider limits and monitor total tokens, latency, retries, and rate limits.

```java
import java.util.ArrayList;
import java.util.List;

public List<float[]> embedInBatches(List<String> texts, int batchSize) {
    if (texts == null || texts.isEmpty()) {
        return List.of();
    }
    if (batchSize <= 0) {
        throw new IllegalArgumentException("batchSize must be positive");
    }

    List<float[]> allVectors = new ArrayList<>(texts.size());

    for (int start = 0; start < texts.size(); start += batchSize) {
        int end = Math.min(start + batchSize, texts.size());
        List<String> batch = texts.subList(start, end);
        allVectors.addAll(embeddingModel.embed(batch));
    }

    return allVectors;
}
```

`batchSize` in the example is an illustrative parameter. In production, choose batch sizes based on both input count and the provider's token limits. If a batch fails, determine whether to retry the entire batch or only the failing inputs; use retries with backoff and a maximum retry count to avoid hammering an overloaded provider.

When running multiple batches concurrently, limit concurrency. Sending too many requests simultaneously can exceed rate limits, increase timeouts, or trigger excessive retries. Also persist checkpoints or ingestion state so processing can resume after failures without creating duplicate records.

## 6. When You Need EmbeddingResponse Instead of Only Vectors

The `embed(String)`, `embed(Document)`, and `embed(List<String>)` methods are convenient when business logic only needs vectors. If you need additional information from the model call, use `embedForResponse(List<String>)` or invoke `call(EmbeddingRequest)` directly.

```java
import java.util.List;

import org.springframework.ai.embedding.Embedding;
import org.springframework.ai.embedding.EmbeddingResponse;

public EmbeddingResponse embedWithResponse(List<String> texts) {
    EmbeddingResponse response = embeddingModel.embedForResponse(texts);

    for (Embedding result : response.getResults()) {
        float[] vector = result.getOutput();
        Integer index = result.getIndex();

        System.out.printf(
            "Input index=%s, dimensions=%d%n",
            index,
            vector.length
        );
    }

    return response;
}
```

`EmbeddingResponse` contains the embedding results and response-level metadata. Each `Embedding` represents one vector and may carry an index and result metadata. Usage information or model-specific metadata depends on the provider; do not assume every provider returns the same fields or level of detail.

Choose the API based on your needs:

- Need only one vector: `embed(String)` or `embed(Document)`.
- Need multiple vectors: `embed(List<String>)`.
- Need response metadata or result indices: `embedForResponse(List<String>)`.
- Need low-level customization of requests/options: `call(EmbeddingRequest)` with version- and provider-appropriate `EmbeddingOptions`.

## 7. Validating Vectors After Generation

After calling the model, the application should validate basic properties before storing or using the vectors.

```java
public void validateVector(float[] vector, int expectedDimensions) {
    if (vector == null || vector.length == 0) {
        throw new IllegalStateException("Embedding vector is empty");
    }

    if (vector.length != expectedDimensions) {
        throw new IllegalStateException(
            "Unexpected embedding dimensions: " + vector.length
        );
    }

    for (float value : vector) {
        if (!Float.isFinite(value)) {
            throw new IllegalStateException("Embedding contains a non-finite value");
        }
    }
}
```

`expectedDimensions` should come from the agreed-upon model configuration or vector schema. If using `EmbeddingModel.dimensions()`, check how the implementation obtains that value; in some default implementations, determining dimensions may require calling the model. Avoid calling this method repeatedly for every text.

Beyond dimensions, verify:

- Whether the number of returned vectors matches the input count.
- Whether vector ordering still corresponds to text ordering.
- Whether input texts were properly normalized and chunked.
- Whether the model, version, configuration, and preprocessing are consistent between ingestion and querying.
- Whether the database schema and vector type share the same dimensionality as the model's output.

## 8. Calling EmbeddingModel Directly vs. Using VectorStore

These two abstractions serve different levels of responsibility.

| Need | Suitable Approach | Explanation |
|---|---|---|
| Inspect the vector of a single string | `EmbeddingModel.embed(text)` | Directly returns the vector for inspection, calculation, or custom flows. |
| Generate a vector from a `Document` | `EmbeddingModel.embed(document)` | Keeps content in Spring AI's Document type. |
| Manage vector storage manually | `EmbeddingModel` paired with custom persistence | The application is responsible for storing vectors, content, metadata, and record lifecycle. |
| Ingest documents into a vector store | `VectorStore.add(documents)` | The vector store typically calls its configured embedding model and stores vectors alongside Documents. |
| Search by natural-language query | `VectorStore.similaritySearch(request)` | The vector store accepts the query and performs embedding/search using its configured backend. |

Example of ingesting documents through `VectorStore`:

```java
List<Document> documents = List.of(
    new Document(
        "Embeddings represent text as vectors.",
        Map.of("sourceId", "guide-01", "section", "embedding")
    ),
    new Document(
        "PGvector stores vectors in PostgreSQL.",
        Map.of("sourceId", "guide-02", "section", "database")
    )
);

vectorStore.add(documents);
```

In this flow, you normally do not need to call `embeddingModel.embed` beforehand and then pass those Documents to `vectorStore.add`. The vector store generates embeddings according to its configuration. Generating embeddings beforehand only makes sense when the application genuinely needs the vectors separately or is implementing a custom controlled storage workflow.

## 9. Common Mistakes

- **Calling the model per item in a loop:** creates too many small requests, increasing overhead and rate-limit risk. Use `embed(List<String>)` or bounded batches.
- **Sending overly large batches:** the provider rejects requests due to input/token limits or timeouts. Partition batches within practical limits and monitor token sizes.
- **Not validating empty content:** requests carry no value or are rejected by the provider. Validate inputs before calling.
- **Assuming metadata is always embedded:** metadata may only be stored alongside the Document. Check `getEmbeddingContent` and `MetadataMode` of the implementation in use.
- **Losing the mapping between inputs and outputs:** vectors become detached from their source chunks. Preserve batch order, IDs, and result indices.
- **Using a different model at query time:** query vectors and stored data vectors reside in incompatible embedding spaces. Use the same model/configuration or re-embed data when changing models.
- **Storing vectors with mismatched dimensions:** database schema mismatches model dimensionality. Verify dimensions before writing and during migrations.
- **Re-embedding unchanged content:** increases cost and ingestion time. Consider caching keyed by normalized content plus model/version/config.
- **Generating embeddings before calling VectorStore.add:** accidentally invokes the model twice. Designate a single place responsible for generating embeddings in the ingestion flow.

## 10. Self-Assessment Checklist

- [ ] Can explain the role of `EmbeddingModel` in Spring AI.
- [ ] Can call `embed(String)` and explain the `float[]` data type.
- [ ] Can generate vectors from a `Document` and distinguish content from metadata.
- [ ] Can call `embed(List<String>)` to process multiple texts.
- [ ] Can preserve the mapping between each input, vector, and source metadata.
- [ ] Know when `EmbeddingResponse` and `embedForResponse` are needed.
- [ ] Can split batches within provider limits, handle retries, and bound concurrency.
- [ ] Validate dimensionality, vector values, and result count before persisting.
- [ ] Distinguish calling `EmbeddingModel` directly from ingesting documents via `VectorStore.add`.
- [ ] Ensure model and embedding configuration compatibility between ingestion and retrieval.

## References

- [Spring AI Reference: Embeddings Model API](https://docs.spring.io/spring-ai/reference/api/embeddings.html)
- [Spring AI API: EmbeddingModel](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/embedding/EmbeddingModel.html)
