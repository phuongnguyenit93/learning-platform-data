# EmbeddingRequest, EmbeddingResponse, and Embedding Result Ordering

In Spring AI, `EmbeddingModel` accepts text to encode and returns embedding vectors. When working with one or more texts, two key data types are `EmbeddingRequest` and `EmbeddingResponse`. The request describes the inputs together with model options; the response contains the embedding results and metadata returned by the model or provider.

Each `Embedding` result is associated with a vector and the index information of its corresponding input. Understanding indices and result ordering is critical when generating embeddings in batches: if the vector of text A is paired with the metadata of text B, the system may store incorrect data in `VectorStore`, causing subsequent queries to return irrelevant documents even though the vectors were computed validly.

This lesson covers request/response structure, how to map each embedding back to its original text, how to handle batching, and the checks required in a Spring AI pipeline.

## 1. Where EmbeddingRequest and EmbeddingResponse Fit in the Flow

`EmbeddingModel` is Spring AI's abstraction for converting text into vectors. An application can invoke the model with an `EmbeddingRequest`, receive an `EmbeddingResponse`, and then use the results for indexing or downstream steps.

```mermaid
flowchart LR
    A[Text list] --> B[EmbeddingRequest]
    B --> C[EmbeddingModel]
    C --> D[Provider embedding API]
    D --> E[EmbeddingResponse]
    E --> F[Embedding list]
    F --> G[Map by index]
    G --> H[Pair with Document and metadata]
    H --> I[VectorStore]
```

Responsibilities of each component:

| Component | Responsibility |
|---|---|
| `EmbeddingModel` | Provides the interface for calling an embedding model, hiding provider-specific connection details |
| `EmbeddingRequest` | Carries the list of input texts and the `EmbeddingOptions` applied to the call |
| `EmbeddingOptions` | Carries supported model options, such as model name or dimensionality configuration if supported by the provider |
| `EmbeddingResponse` | Wraps the list of `Embedding` results and response metadata |
| `Embedding` | Represents one output vector along with the index linking it to its input element |
| `VectorStore` | Stores vectors with content/metadata and supports similarity retrieval |

The request/response boundary sits between the application and the embedding model. `VectorStore` handles storage and search; it does not replace properly pairing vectors with their source texts.

## 2. What Does EmbeddingRequest Contain?

`EmbeddingRequest` represents a single embedding generation request. The input is typically a list of text strings, while options describe settings for the model or provider.

Conceptually, a request has two parts:

- **Instructions / input texts:** the texts to embed. Each element in the list corresponds to one input unit, such as a sentence, a short document, or a prepared chunk.
- **EmbeddingOptions:** options for the call, such as a specific model and parameters supported by the provider.

For example, a request with three texts:

```text
index 0: "Spring AI provides EmbeddingModel."
index 1: "VectorStore stores vectors and metadata."
index 2: "PGvector supports vector search in PostgreSQL."
```

Input indices start at 0 within the list of that call. If the application splits a list into multiple smaller requests, each request has its own local index range; mapping back to the global list must be maintained by the application.

### 2.1. Creating a Request in Spring AI

The example below illustrates creating a request and invoking `EmbeddingModel`. The model name is illustrative; actual configuration must match the provider in use and the project's Spring AI version.

```java
import java.util.List;

import org.springframework.ai.embedding.EmbeddingModel;
import org.springframework.ai.embedding.EmbeddingOptions;
import org.springframework.ai.embedding.EmbeddingOptionsBuilder;
import org.springframework.ai.embedding.EmbeddingRequest;
import org.springframework.ai.embedding.EmbeddingResponse;

public class EmbeddingRequestExample {

    private final EmbeddingModel embeddingModel;

    public EmbeddingRequestExample(EmbeddingModel embeddingModel) {
        this.embeddingModel = embeddingModel;
    }

    public EmbeddingResponse createEmbeddings() {
        List<String> texts = List.of(
                "Spring AI provides EmbeddingModel.",
                "VectorStore stores vectors and metadata.",
                "PGvector supports vector search in PostgreSQL."
        );

        EmbeddingOptions options = EmbeddingOptionsBuilder.builder()
                .withModel("text-embedding-3-small")
                .build();

        EmbeddingRequest request = new EmbeddingRequest(texts, options);
        return embeddingModel.call(request);
    }
}
```

Some providers have their own options builders or support different sets of parameters. Only configure properties that the current model and adapter actually support. If the application relies on the default configuration of the `EmbeddingModel` bean, model selection can live in provider configuration while requests are constructed with options matching the API of the version in use.

### 2.2. Choosing the Input Unit

Each input element should correspond to the unit the application wants to store and retrieve. In a RAG pipeline, that unit is usually a chunk rather than necessarily the entire original document.

Before creating a request, the application should:

1. Normalize text using rules that do not strip meaningful content.
2. Remove blank items or handle them according to business rules.
3. Keep document ID, chunk ID, and metadata outside the text list.
4. Check the provider's input size and token limits.
5. Preserve input ordering or a stable mapping key.

Do not hold only a `List<String>` and lose the link to the original `Document`. When the response arrives, the application needs to know which vector belongs to which chunk so the right data is written to `VectorStore`.

## 3. EmbeddingResponse and the List of Embeddings

`EmbeddingResponse` encapsulates the results returned by the model. The primary part an application reads is the `Embedding` list via `getResults()`. The response may also carry call metadata, depending on the provider and adapter.

An `Embedding` contains the output vector and the index of the input item it represents. With the standard Spring AI API, these properties can be read via `getOutput()` and `getIndex()`.

```java
EmbeddingResponse response = embeddingModel.call(request);

List<Embedding> results = response.getResults();
for (Embedding embedding : results) {
    Integer inputIndex = embedding.getIndex();
    float[] vector = embedding.getOutput();

    // Use inputIndex to locate the corresponding source text.
}
```

`getOutput()` is the numeric vector generated by the model. The length of the vector is the embedding dimensionality. Vectors must be compatible in model, dimensionality, and generation configuration with the index settings in the vector store. Do not assume all providers use the same dimensionality or the same vector space.

Response metadata can supply additional information such as usage data or model details if supported by the provider. The structure and completeness of metadata depend on the adapter. Do not rely on an optional metadata field as if it were always present across every provider.

## 4. Result Ordering and the Meaning of Index

This is the most important detail to watch when sending multiple texts in one request. Suppose the application sends the list:

| Input Position | Text | Chunk ID |
|---:|---|---|
| 0 | Spring AI provides EmbeddingModel. | `chunk-a` |
| 1 | VectorStore stores vectors and metadata. | `chunk-b` |
| 2 | PGvector supports vector search. | `chunk-c` |

Each embedding result must be matched back to the right input position. The `index` property of `Embedding` represents the corresponding input position in the request. For example, a result with `index = 2` belongs to the third text, regardless of where it sits in the `getResults()` list.

Illustration:

```text
Request inputs:
  [0] chunk-a
  [1] chunk-b
  [2] chunk-c

Response results (illustrative return order):
  result(index=2) -> vector of chunk-c
  result(index=0) -> vector of chunk-a
  result(index=1) -> vector of chunk-b

Match by index:
  chunk-a <-> result(index=0)
  chunk-b <-> result(index=1)
  chunk-c <-> result(index=2)
```

The ordering example above illustrates how mapping works and does not imply every provider returns results out of order. An adapter may preserve whatever order the provider returned. When the response includes an index, use the index as an explicit linking key instead of relying on an element's current position in `results`.

### 4.1. Do Not Match Blindly by Position

The following code can cause bugs if the response list is not in the same order as the input list:

```java
for (int i = 0; i < texts.size(); i++) {
    String text = texts.get(i);
    float[] vector = response.getResults().get(i).getOutput();

    // May mismatch vector and text if ordering does not match.
}
```

If the application relies on a specific adapter's contract guaranteeing order, document that assumption and test it when upgrading versions. When `index` is present, mapping by index expresses intent clearly and catches missing, duplicate, or out-of-range cases.

### 4.2. Validating Indices Before Storing

A valid response for a batch of N items must contain results for all expected inputs. When the provider supplies indices, the application can verify:

- Does the result count equal the number of inputs processed?
- Is every index within the range 0 to N - 1?
- Does any index appear more than once?
- Is any index missing?
- Is any output vector empty or wrong in dimensionality?

Example of validation and mapping:

```java
import java.util.HashMap;
import java.util.List;
import java.util.Map;

import org.springframework.ai.embedding.Embedding;
import org.springframework.ai.embedding.EmbeddingResponse;

public class EmbeddingResultMapper {

    public Map<Integer, Embedding> mapByInputIndex(
            int inputCount,
            EmbeddingResponse response) {

        List<Embedding> results = response.getResults();
        if (results.size() != inputCount) {
            throw new IllegalStateException(
                    "Embedding result count does not match input count");
        }

        Map<Integer, Embedding> byIndex = new HashMap<>();
        for (Embedding embedding : results) {
            Integer index = embedding.getIndex();
            if (index == null || index < 0 || index >= inputCount) {
                throw new IllegalStateException("Invalid embedding input index");
            }
            if (byIndex.putIfAbsent(index, embedding) != null) {
                throw new IllegalStateException("Duplicate embedding input index");
            }

            float[] output = embedding.getOutput();
            if (output == null || output.length == 0) {
                throw new IllegalStateException("Empty embedding vector");
            }
        }

        if (byIndex.size() != inputCount) {
            throw new IllegalStateException("Missing embedding result index");
        }

        return byIndex;
    }
}
```

This is an example of application-layer validation. If an adapter does not supply indices, rely on that adapter's documented ordering contract or send smaller requests to keep mapping simple. Never synthesize indices based on completion order of asynchronous tasks.

## 5. Pairing Embedding Results with Source Documents

In real applications, text usually comes with IDs and metadata. You can maintain a `Document` list or a custom structure before sending the text content to `EmbeddingModel`.

Example of mapping back to the source list by index:

```java
List<Document> chunks = List.of(
        new Document("Spring AI provides EmbeddingModel.",
                Map.of("chunkId", "chunk-a")),
        new Document("VectorStore stores vectors and metadata.",
                Map.of("chunkId", "chunk-b")),
        new Document("PGvector supports vector search.",
                Map.of("chunkId", "chunk-c"))
);

List<String> texts = chunks.stream()
        .map(Document::getText)
        .toList();

EmbeddingResponse response = embeddingModel.call(
        new EmbeddingRequest(texts, embeddingOptions));

Map<Integer, Embedding> embeddingsByIndex =
        resultMapper.mapByInputIndex(texts.size(), response);

for (int i = 0; i < chunks.size(); i++) {
    Document source = chunks.get(i);
    Embedding embedding = embeddingsByIndex.get(i);

    String chunkId = (String) source.getMetadata().get("chunkId");
    float[] vector = embedding.getOutput();

    // Store the vector along with the corresponding chunkId, content, and metadata.
}
```

This snippet focuses on illustrating the relationship between the source list and results. Writing to `VectorStore` can use the `Document` persistence API of the Spring AI version being deployed; the `VectorStore` abstraction typically invokes its configured embedding model automatically when adding documents. If the application calls `EmbeddingModel` manually as shown, use an appropriate backend API to store the generated vectors and avoid unintentionally generating embeddings a second time.

A simpler alternative is letting `VectorStore` manage the embedding step when adding `Document` instances. In that case, the application only needs to ensure each document's content and metadata are accurate. Calling `EmbeddingModel` directly is appropriate when you need fine-grained pipeline control, batch handling, vector validation, or integration with a custom backend.

## 6. Ordering When Partitioning Batches and Running in Parallel

A large document can be split into many chunks, and the chunk count can exceed a provider's per-request limit. Applications typically split the list into smaller batches.

Example of a total list of 7 chunks with a batch size of 3:

| Batch | Global Position | Local Index in Request |
|---|---|---|
| 1 | 0, 1, 2 | 0, 1, 2 |
| 2 | 3, 4, 5 | 0, 1, 2 |
| 3 | 6 | 0 |

Indices within each batch request typically reset to 0. Therefore, you cannot take `Embedding.getIndex()` from the second batch and use it directly as a global index. You must track an offset or a lookup table mapping local indices back to chunk IDs/global positions.

```text
Global chunk index:  0  1  2 | 3  4  5 | 6
Batch number:        1  1  1 | 2  2  2 | 3
Local input index:   0  1  2 | 0  1  2 | 0
Global offset:       0        3        6
```

When processing in parallel, batches may complete out of submission order. For instance, batch 3 might return before batch 1. Do not append results in completion order and zip them with the initial chunk list. Tag each batch with its own ID/offset, then map each result within the batch back to the right chunk.

Rules to preserve:

- Each batch has a stable ID or global offset.
- Local indices are meaningful only within their respective request.
- Store results by chunk key or global position, never by task completion order.
- When retrying a batch, never overwrite vectors from another batch by mistake.
- Mark a batch complete only after verifying all results and persisting data successfully.

## 7. Batch Size, Provider Limits, and Partial Failures

Sending multiple texts in one request can reduce network overhead and improve throughput. However, an overly large batch can exceed the provider's limits on input count, tokens per input, or total tokens. Exact limits vary by model and service.

When choosing a batch size, consider:

- Number of texts per request.
- Token count per text and total tokens per batch.
- Output vector size and transient memory usage.
- Request limits, rate limits, and provider quotas.
- Response times and allowable concurrency.
- Ability to retry without creating duplicate records or mismatching data.

There is no single optimal batch size for all models. Measure on representative data and tune against the provider's documented limits. If a batch fails, you can split it smaller to isolate the offending text or reduce load, while keeping the original chunk mapping intact.

### 7.1. Controlled Retries

Timeouts or rate-limit errors can occur during embedding generation. Retries should be bounded, use backoff, and handle errors per batch. Distinguish transient failures from input-data errors such as oversized or invalid texts.

When retrying:

1. Preserve the batch ID and original chunk list.
2. Retry only the portions that do not yet have valid results.
3. Do not append duplicate vectors if a previous attempt succeeded in writing but the client never received acknowledgment.
4. Verify index completeness before marking the batch complete.
5. Log provider, model, input count, duration, errors, and retry count; avoid logging unnecessary sensitive content.

If recovery after process restarts is required, persist batch state and idempotency keys at the orchestration layer. Do not rely on response order to guess which batches succeeded.

## 8. Validating Vector Quality Before Storing

Even after mapping texts accurately, the application still needs to validate vectors and compatibility with the vector store.

### 8.1. Dimensionality Checks

Vectors in the same index must have dimensionality compatible with the vector column and index configuration. For example, if a PGvector schema was created for 1536-dimensional vectors, vectors with 768 or 3072 dimensions cannot be stored as that same column type.

When changing models or dimension configurations, plan how to regenerate embeddings and rebuild indices. Do not mix vectors from two different models just because they share the same dimensionality; identical dimensionality does not imply the same semantic space.

### 8.2. Value Checks

Depending on system requirements, you can validate:

- Vector is non-null and non-empty.
- Every element is a finite number, not `NaN` or infinity.
- Dimensionality matches configuration.
- Vector is paired with the right model, version, and source content.
- No duplicate chunks are written due to retries or re-ingestion runs.

Do not normalize or truncate vectors manually unless you understand the model's and metric's requirements. Improper vector transformations can alter search ranking.

### 8.3. Storing Provenance Information

Store the information needed to know how and from what a vector was created:

| Attribute | Purpose |
|---|---|
| `documentId`, `chunkId` | Link the vector to source content |
| `model` and model version | Identify which model generated the vector |
| `dimensions` | Verify schema compatibility |
| `contentHash` or content version | Detect when content has changed |
| `createdAt` | Track when the embedding was created |
| Business metadata | Filter by the right scope and source |

Specific fields depend on your application schema. Not all metadata needs to go into the vector store; sensitive fields must comply with data governance and access-control policies.

## 9. Common Mistakes When Handling Request/Response

| Mistake | Cause | Prevention |
|---|---|---|
| Vector attached to the wrong document | Pairing `results.get(i)` with `inputs.get(i)` when ordering is not guaranteed | Use `Embedding.getIndex()` or a verified ordering contract |
| Missing chunks | Incomplete response results or partial batch failure | Check result count and index set before persisting |
| Duplicate vector writes | Retrying after timeout when the prior write actually succeeded | Use idempotency keys and upsert by chunk ID/version |
| Out-of-bounds index | Confusing local indices with global indices | Maintain an offset or mapping per batch |
| Dimensionality mismatch | Model or dimensions setting changed | Validate dimensions and plan re-embedding/re-indexing |
| Empty or invalid vectors | Provider failure, malformed input, or adapter bug | Check null, length, and finite values |
| Mixed outputs across models | Writing vectors from different models into the same index | Tag model/version and separate indices when needed |
| Unexpected cost spikes | Re-sending unchanged text or overly small batches | Use content hashes, sensible batch sizes, and usage tracking |

A bug that pairs a vector with the wrong text can be hard to detect because the vector still has the right dimensionality and saves cleanly. Therefore, validating mapping by ID and index is an essential safeguard, not merely a minor technical check.

## 10. Example of a Complete Application-Level Workflow

Suppose the application receives a list of prepared chunks. Each chunk has a `chunkId`, content, and metadata. The pipeline should retain the mapping before calling the model:

```java
record ChunkInput(String chunkId, String text, Map<String, Object> metadata) {}

List<ChunkInput> chunks = loadPreparedChunks();
List<String> texts = chunks.stream()
        .map(ChunkInput::text)
        .toList();

EmbeddingRequest request = new EmbeddingRequest(texts, embeddingOptions);
EmbeddingResponse response = embeddingModel.call(request);

Map<Integer, Embedding> byIndex = resultMapper.mapByInputIndex(
        chunks.size(), response);

for (int inputIndex = 0; inputIndex < chunks.size(); inputIndex++) {
    ChunkInput source = chunks.get(inputIndex);
    Embedding result = byIndex.get(inputIndex);

    vectorRepository.upsert(
            source.chunkId(),
            source.text(),
            result.getOutput(),
            source.metadata());
}
```

`loadPreparedChunks()` and `vectorRepository.upsert()` are application-defined components used to illustrate the flow. When implementing, add transactions or batch commit mechanisms suited to your backend. When saving in batches, ensure a chunk is marked complete only after both its vector and metadata have been persisted successfully.

This workflow maintains a clear relationship:

\[
\text{chunkId}_i \longleftrightarrow \text{text}_i
\longleftrightarrow \text{Embedding}_{index=i}
\longleftrightarrow \text{vector}_i
\]

If that relationship is broken, all subsequent searches can return content that does not match the indexed vector.

## 11. Operational Checklist

Before promoting an embedding pipeline to production, verify:

- [ ] Requests contain the right list of texts and correct model options.
- [ ] Every text has a source ID or stable mapping.
- [ ] Result count matches the number of processed inputs.
- [ ] Each result's index is valid, non-duplicate, and complete when the adapter provides indices.
- [ ] If the adapter does not provide indices, result ordering is documented and tested.
- [ ] Parallel batches are reconciled by ID/offset, never by completion order.
- [ ] Vectors have valid dimensionality and finite values.
- [ ] The vector's model/version is compatible with the target index.
- [ ] Retries do not create duplicate records or overwrite the wrong chunk.
- [ ] Metadata, permissions, and content provenance are stored alongside the right chunk.
- [ ] Usage, latency, errors, and retry counts are monitored to optimize cost.

## 12. Key Takeaways

- `EmbeddingRequest` carries the text list and options for one embedding call.
- `EmbeddingResponse` contains the `Embedding` list along with response metadata if supplied by the adapter.
- Each `Embedding` represents an output vector and an index linking it to its corresponding input.
- When processing multiple texts, use indices or a verified ordering contract to pair results with the right document/chunk.
- Indices within a batch are usually local; when partitioning batches or running in parallel, track stable offsets and IDs.
- Validate count, indices, dimensionality, vector values, and model/version before writing to `VectorStore`.
- If `VectorStore` manages embedding automatically on document insertion, avoid invoking the model a second time unless clearly required.

Mastering requests, responses, and ordering relationships helps an `EmbeddingModel` pipeline produce vectors aligned with source content while minimizing silent bugs during batching, retrying, persistence, and data updates in Spring AI systems.
