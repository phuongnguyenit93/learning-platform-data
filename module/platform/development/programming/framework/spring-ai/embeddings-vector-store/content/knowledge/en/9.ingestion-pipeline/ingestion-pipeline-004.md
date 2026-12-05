# Distinguishing Document Chunking from Batching

In an ingestion pipeline, **chunking** and **batching** can both produce multiple units from a dataset, yet they solve two different problems. Chunking splits a single document into small, meaningful content segments for accurate embedding and retrieval. Batching groups multiple prepared items into a batch for simultaneous processing, reducing overhead and utilizing resources better.

For the `SPRING_AI_EMBEDDINGS_VECTOR_STORE` module, these two operations must be designed independently and then coordinated within the data ingestion flow. Chunk size determines what content is represented by a single vector; batch size determines how many items are sent or written in a single processing turn. One chunk can sit in a batch alongside many other chunks, and a batch can contain chunks from multiple source documents.

## 1. Chunking Splits Content by Meaning and Model Limits

Chunking is the process of splitting a long document into smaller segments. Each segment typically becomes a `Document` or a separate text unit to embed. The goal is to retain enough context so the vector accurately represents a single idea, while ensuring the segment stays within the embedding model's token limit.

For example, a PostgreSQL guide document has 20 sections. Instead of generating one embedding for the entire document, the pipeline can create chunks per section or group of related paragraphs:

```text
Source document: database-guide.md
  ├── Chunk 1: PostgreSQL overview
  ├── Chunk 2: Installing the PGvector extension
  ├── Chunk 3: Declaring the vector column
  ├── Chunk 4: Creating an HNSW index
  └── Chunk 5: Nearest-neighbor queries
```

Each chunk should have sufficiently self-contained content to be understood when retrieved on its own. You can attach `sourceId`, `headingPath`, `page`, `chunkIndex`, and `sourceRevision` to trace back to the source. If a chunk is too large, the model may reject or truncate the input; if it is too small, context fragments and search results may miss essential information.

Chunking is typically performed after content extraction and normalization, prior to embedding generation. It is a structural decision about search data and directly affects retrieval quality.

## 2. Batching Groups Multiple Items for Single-Turn Processing

Batching is the process of grouping multiple ready items into a unit and sending that group to a processing operation. During ingestion, batching can occur at several stages:

- Reading or extracting multiple source files in one pass.
- Sending multiple strings/chunks in one embedding request.
- Writing multiple `Document` instances to a vector store in one call.
- Reading multiple events from an outbox or queue to process within a single worker cycle.

For example, after chunking 5 documents, the pipeline has 50 chunks. It can group 10 chunks into a batch to send to `VectorStore`:

```text
50 chunks after chunking
  ├── Batch 1: Chunks  1 - 10
  ├── Batch 2: Chunks 11 - 20
  ├── Batch 3: Chunks 21 - 30
  ├── Batch 4: Chunks 31 - 40
  └── Batch 5: Chunks 41 - 50
```

A batch is a temporary processing group. Whether a chunk belongs to batch 1 or batch 4 does not change its content, semantic boundaries, or identifier. Batching primarily affects throughput, latency, memory, request limits, and recovery behavior when a processing turn fails.

## 3. Direct Comparison of Chunking and Batching

| Criterion | Chunking (Splitting) | Batching (Grouping) |
|---|---|---|
| Goal | Create content units suited for embedding and retrieval. | Increase efficiency by processing multiple items in one turn. |
| Input | One document or a long unit of content. | Multiple ready documents, chunks, or events. |
| Output | Multiple chunks with boundaries and metadata. | A group of items processed together. |
| Tuning unit | Tokens, sentences, paragraphs, structure, or semantic units. | Item count, total tokens, payload size, time, or resources. |
| Primary impact | Embedding quality and retrieval accuracy. | Throughput, latency, request cost, and memory. |
| Modifies content? | Yes, since content is segmented and may add context/metadata. | No; merely groups existing items for processing. |
| Model-dependent? | Yes, must respect token limits and embedding model traits. | Potentially, due to provider limits on inputs or total tokens per request. |
| Storage relationship | Chunks are typically the units persisted in the vector store. | Batches are typically not persistent data units. |

These two concepts do not replace each other. Chunking answers “what content does each vector represent?”; batching answers “how many items are processed in one turn?”.

## 4. Why Both Are Needed in One Pipeline

Suppose a system receives 100 documents averaging 8,000 tokens each. The embedding model accepts at most 512 tokens per input. Sending whole documents would cause requests to fail or content to be truncated. Thus, the pipeline needs chunking to break each document into suitably sized segments.

After chunking, suppose 2,000 chunks are produced at roughly 350 tokens each. Calling the provider 2,000 separate times increases network overhead and request cost. The pipeline can group 16 chunks into an embedding batch, if allowed by the provider, and then group multiple `Document` instances for writing to the vector store.

```mermaid
flowchart TD
    A["100 source documents"] --> B["Extract and normalize"]
    B --> C["Chunk each document"]
    C --> D["2,000 chunks"]
    D --> E["Batch within request limits"]
    E --> F["EmbeddingModel / provider"]
    F --> G["VectorStore writes in batches"]
    G --> H["Retrievable chunks"]
```

A real pipeline may batch at both the embedding step and the database write step. When using `VectorStore.add(List<Document>)`, the vector store typically invokes the configured embedding model and performs persistence according to its backend implementation. The application can split the chunk list into `Document` batches and call `add` per batch.

## 5. Example: Chunking a Document Before Batching

Suppose the application receives a `Document` representing a source document. A `DocumentChunker` component holds application logic or a configured splitter to divide content by structure and token limits.

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.VectorStore;

public class IngestionService {

    private final DocumentChunker documentChunker;
    private final VectorStore vectorStore;

    public IngestionService(
            DocumentChunker documentChunker,
            VectorStore vectorStore) {
        this.documentChunker = documentChunker;
        this.vectorStore = vectorStore;
    }

    public void ingest(Document sourceDocument) {
        // Step 1: split one document into meaningful chunks.
        List<Document> chunks = documentChunker.split(sourceDocument);

        // Step 2: group chunks into batches for writing.
        int batchSize = 16;
        for (int start = 0; start < chunks.size(); start += batchSize) {
            int end = Math.min(start + batchSize, chunks.size());
            List<Document> batch = chunks.subList(start, end);

            vectorStore.add(batch);
        }
    }
}
```

`DocumentChunker` in the example is an application-defined interface; `batchSize = 16` is merely illustrative. In practice, batch limits should be based on chunk count, total token count, provider limits, payload size, and database resources. `VectorStore.add` is typically responsible for generating embeddings and saving documents according to the backend configuration. Avoid calling `EmbeddingModel.embed` beforehand unless the application needs to keep the vectors separately.

The key point is that chunking finishes before batching begins. Batches hold chunks whose boundaries and metadata are already finalized; batching never re-splits chunk content.

## 6. Example: Batching Multiple Strings for EmbeddingModel

If the application calls `EmbeddingModel` directly, it can pass a list of strings via `embed(List<String>)`:

```java
import java.util.List;

public List<float[]> embedBatch(List<Document> documents) {
    List<String> texts = documents.stream()
        .map(Document::getText)
        .toList();

    return embeddingModel.embed(texts);
}
```

The result is a list of vectors corresponding positionally to the input text list. The application must preserve the mapping between inputs, vectors, chunk IDs, and metadata. If you generate embeddings yourself and wish to store vectors, the exact persistence mechanism depends on backend API support; do not call `embeddingModel.embed` and then pass those documents to `vectorStore.add(documents)` if `add` embeds again, as the same content would be embedded twice.

Batch embedding reduces request count and leverages the provider's multi-input throughput. However, providers do not accept unlimited inputs. Both maximum input count and total tokens per request must be considered.

## 7. Chunk Size and Batch Size Are Two Separate Parameters

This is the easiest point to confuse when configuring ingestion. Chunk size is typically measured in tokens or content structure. Batch size is typically measured in document/chunk count, total tokens, payload bytes, or resource limits.

| Parameter | Example | Question to Answer |
|---|---:|---|
| `chunkSize` | 400 tokens | How many tokens does one chunk hold for the embedding model? |
| `chunkOverlap` | 40 tokens | How many tokens overlap between two consecutive chunks? |
| `batchSize` | 16 chunks | How many chunks does one embedding or vector store call contain? |
| `maxBatchTokens` | 6,000 tokens | Do the total tokens across inputs in one request exceed limits? |
| `maxPayloadBytes` | 1 MB | Does the request payload exceed network/provider limits? |
| `maxConcurrency` | 4 batches | How many batches are processed concurrently? |

Numbers in the table are examples illustrating parameter separation. Obtain real limits from the model/provider/backend in use and measure against real data.

For instance, a batch of 16 chunks averaging 400 tokens each totals around 6,400 input tokens, excluding special tokens or provider-specific overhead. If the provider caps total request tokens below that level, the batch must shrink even though every individual chunk is valid.

Conversely, if chunk size increases from 400 to 800 tokens, you may need to reduce the number of chunks per batch to keep total tokens under the cap. Adjusting batch size does not mean splitting content further; adjusting chunk size does not necessarily require changing how database writes are batched in every case.

## 8. Types of Batch Limits to Check

A batch may be valid at one layer yet fail at another. The pipeline should independently check the following limits:

| Layer | Common Limits | Mitigation |
|---|---|---|
| Embedding model | Max tokens per single input. | Chunk and check token count per chunk. |
| Embedding provider | Max input count, total tokens, payload size, or request rate. | Split batches under multiple constraints; retry with backoff. |
| Spring AI abstraction | API takes a list of inputs; implementations may batch internally. | Check provider limits and implementation behavior in use. |
| VectorStore backend | Records per insert, statement size, or transaction size. | Partition write batches to fit the backend. |
| Database | Bind parameter limits, statement size, transaction duration, and connection pool. | Reduce records per transaction; throttle concurrency. |
| Worker/runtime | Heap, native memory, queue capacity, and processing time. | Bound batch size and concurrent batches. |

Do not limit batches by item count alone. Sixteen very short chunks and sixteen chunks near the token limit have completely different costs. For providers with a total-token limit, track per-input token counts and total batch tokens before sending.

## 9. Multi-Constraint Batching

A safe strategy adds an item to a batch only while both the item-count limit and total-token limit are satisfied. The example below shows how to group `Document` instances using pre-computed token counts.

```java
import java.util.ArrayList;
import java.util.List;

public List<List<Document>> createBatches(
        List<Document> chunks,
        int maxItems,
        int maxTokens,
        TokenCounter tokenCounter) {

    if (maxItems <= 0 || maxTokens <= 0) {
        throw new IllegalArgumentException("Batch limits must be positive");
    }

    List<List<Document>> batches = new ArrayList<>();
    List<Document> current = new ArrayList<>();
    int currentTokens = 0;

    for (Document chunk : chunks) {
        int chunkTokens = tokenCounter.count(chunk.getText());

        if (chunkTokens > maxTokens) {
            throw new IllegalArgumentException(
                "A chunk exceeds the maximum batch token budget"
            );
        }

        boolean itemLimitReached = current.size() >= maxItems;
        boolean tokenLimitReached = currentTokens + chunkTokens > maxTokens;

        if (!current.isEmpty() && (itemLimitReached || tokenLimitReached)) {
            batches.add(List.copyOf(current));
            current.clear();
            currentTokens = 0;
        }

        current.add(chunk);
        currentTokens += chunkTokens;
    }

    if (!current.isEmpty()) {
        batches.add(List.copyOf(current));
    }

    return batches;
}
```

`TokenCounter` is an illustrative abstraction; the implementation must use a tokenizer matching the embedding model or token counting rules published by the provider. If the provider computes total tokens differently, leave headroom. The example above does not enforce payload byte limits or concurrency; those constraints should be applied at the request orchestration layer.

For very long content, the chunker must still guarantee each chunk stays within the model's individual input limit. `maxTokens` in this function is the batch's total budget, not a replacement for the per-input limit.

## 10. Metadata and Ordering During Batching

A batch may hold chunks from multiple source documents. This improves request and worker utilization, but requires each chunk to carry enough metadata to identify its source.

Example of a batch:

```text
Batch 12
  ├── article-42:v7:chunk-001
  │     sourceId=article-42, chunkIndex=1
  ├── article-42:v7:chunk-002
  │     sourceId=article-42, chunkIndex=2
  ├── handbook-08:v3:chunk-001
  │     sourceId=handbook-08, chunkIndex=1
  └── faq-19:v2:chunk-004
        sourceId=faq-19, chunkIndex=4
```

Do not rely on an item's position in a batch to infer its source document. Batches can be retried, split, recombined, or processed in parallel. Store `sourceId`, `sourceRevision`, `chunkId`, `chunkIndex`, and required metadata inside every `Document`.

A batch does not necessarily keep adjacent chunks of the same document together. If a business workflow requires processing all chunks of a document together, group by `sourceId`; if prioritizing embedding throughput, mix chunks from multiple documents. Either way, metadata must never be separated from its chunk.

## 11. Batch Error Handling and Retries

Batching reduces request counts, but it also widens the blast radius when a request fails. If a batch of 20 chunks fails at the request level, all 20 chunks may remain unprocessed. Some APIs return per-input results while others only report request-level errors; behavior depends on the provider.

The pipeline must define:

- Which errors are retryable: timeouts, transient network errors, rate limits, or service errors.
- Which errors go to dead-letter or mark invalid data: over-limit inputs, empty content, or unsupported formats.
- Whether to retry the whole batch or only failed items, based on API semantics.
- How to avoid duplicate writes if a batch succeeded remotely while the worker lost the response.
- How to record status by `chunkId` or `batchId` to resume after a worker restart.

For vector stores, never assume `add(List<Document>)` is always atomic across the entire list. Backends may write in internal sub-batches, transactions, or custom mechanisms. If a request fails partway through, rely on stable IDs, upsert semantics where supported, and a reconciliation step to determine what already exists.

Example retry strategy:

1. Build batches from chunks not yet marked complete.
2. Send the request and record per-chunk results if provided by the API.
3. Mark confirmed chunks as succeeded.
4. For transient errors, retry with exponential backoff and jitter, up to a bounded limit.
5. For permanent errors, save the cause and route the chunk to an error-handling path.
6. When the worker restarts, fetch only incomplete chunks or chunks needing reconciliation.

Stable chunk IDs derived from `sourceId`, revision, and position or content hash make writes safer to repeat. Avoid generating a new UUID on every retry if the backend treats it as a new record.

## 12. Concurrency and Backpressure

Increasing the number of concurrent batches improves throughput until a resource becomes the bottleneck. Exceeding provider limits, connection pools, or memory can cause latency and retry counts to spike sharply.

Distinguish two parameters:

- `batchSize`: item count or token volume in a single batch.
- `maxConcurrency`: number of batches processed simultaneously.

For example, a batch size of 16 and concurrency of 4 can result in up to 64 chunks actively in flight at once, excluding buffers and queued requests. Increasing both simultaneously multiplies memory pressure and load rapidly.

Apply backpressure when queues grow or providers return rate limits. Workers should cap in-flight batches, apply sensible timeouts, and avoid loading entire datasets into the heap when sources are large. Use pagination, streaming, or queues to ingest incrementally.

## 13. Measuring Performance and Tuning Configuration

There is no universally optimal batch size or chunk size. Measure the impact of each parameter individually and then in combination.

| Metric | Where to Measure | Purpose |
|---|---|---|
| Chunk count per source | After chunking | Know how many vectors are generated per document. |
| Token count p50/p95/max | Before embedding | Detect overly long chunks or skewed distributions. |
| Embedding latency per batch | Provider/model | Evaluate overhead and batch processing duration. |
| Tokens per second | Embedding stage | Measure token processing throughput. |
| Insert latency per batch | Vector store/database | Evaluate write cost. |
| Retry/rate-limit rate | Provider and worker | Detect batches or concurrency exceeding capacity. |
| Queue lag | Ingestion worker | Measure time from document receipt to completed indexing. |
| Memory/RSS | Worker/JVM | Detect batches and concurrency causing memory pressure. |
| Retrieval quality | After indexing | Verify chunking preserves search quality. |

Tuning workflow:

1. Fix the document set, model, tokenizer, and vector store configuration.
2. Choose a chunk size/overlap configuration as a baseline.
3. Test several batch sizes within provider limits.
4. Measure throughput, p50/p95 latency, token count, retries, RSS, and cost.
5. Hold the best batch size temporarily, then vary chunk size and overlap.
6. Evaluate Recall@K or Precision@K to ensure chunk changes do not degrade retrieval.
7. Increase concurrency gradually while monitoring rate limits, queue lag, and memory.

Never optimize throughput by enlarging chunk size if doing so degrades precise passage retrieval. Also avoid inflating batches endlessly just to cut request counts; huge batches make retries more expensive and increase wait time for the first item in the batch.

## 14. Common Pitfalls

- **Using batching instead of chunking:** sending a long document inside a batch does not make it shorter. Split documents before batching.
- **Using chunk size as batch size:** one parameter governs content semantics, while the other governs workload grouping. Configure and measure them separately.
- **Limiting by item count only:** a batch can exceed total tokens or payload bytes even with few chunks. Check input count, total tokens, and request bytes.
- **Making chunks too small just to fit batches:** destroys context and inflates vector counts. Size chunks around content and model limits first.
- **Batching while losing metadata:** unable to tell which document a chunk belongs to after parallel processing. Every chunk must carry source IDs and metadata.
- **Assuming batches are always atomic:** some backends process part of a batch before failing. Use stable IDs, processing states, and reconciliation.
- **Uncontrolled full-batch retries:** can re-embed or re-write items that already succeeded. Track per-chunk results if the API supports it.
- **Ramping concurrency too quickly:** exhausts rate limits, connection pools, or RAM. Enforce concurrency limits and backpressure.
- **Measuring throughput while ignoring retrieval quality:** fast batches do not guarantee good chunking. Evaluate retrieval on a labeled query set.
- **Not separating batching per layer:** embedding providers and databases have different limits. Design separate batch sizes for each stage.

## 15. Ingestion Design Checklist

- [ ] Can explain how chunking and batching solve two distinct problems.
- [ ] Split documents by structure/semantics and token limits before creating batches.
- [ ] Retain source metadata on each chunk without relying on batch position.
- [ ] Configure chunk size and overlap based on embedding model and retrieval quality.
- [ ] Configure embedding batch size based on provider input count, total tokens, and payload limits.
- [ ] Configure vector store write batches based on backend/database limits.
- [ ] Control concurrency, timeouts, retries, and backpressure.
- [ ] Handle partial batch failures or ambiguous outcomes after timeouts.
- [ ] Use stable chunk IDs to support retries and idempotent indexing.
- [ ] Measure throughput, latency, RSS, retries, queue lag, and cost.
- [ ] Evaluate Recall@K/Precision@K after chunking changes.

Chunking determines the quality and boundaries of embedded data; batching determines how efficiently those units move through each stage. When each step is configured independently and measured against real workloads, the pipeline preserves context well, respects provider limits, and ingests data with steady throughput.
