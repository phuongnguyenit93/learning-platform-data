# Tuning Batch Size by Tokens, Document Count, and Request Payload Size

When ingesting documents into a Spring AI `VectorStore`, each document or chunk must be converted into an embedding before storage. Sending one document at a time increases application and provider overhead; packing too many documents into a single call can exceed token limits, input counts, payload sizes, or processing timeouts. Therefore, batch size must be decided against multiple constraints simultaneously: document count, total tokens, request size, and the processing capacity of both the embedding provider and the vector database.

A well-chosen batch size increases throughput and reduces overhead while keeping latency, memory consumption, and retryability within limits. There is no single batch size suitable for every model or every document type. You need to measure on real data, respect provider limits, and account for the fact that `VectorStore` may perform internal batching of its own.

## 1. Where Does Batching Sit in the Ingestion Pipeline?

In a typical Spring AI flow, the application prepares `Document` instances, splits documents into chunks, and calls `VectorStore.add(...)`. The vector store uses `EmbeddingModel` to generate vectors and writes the documents along with their metadata to the backend.

```mermaid
flowchart TD
    A["Document sources"] --> B["Parse and normalize"]
    B --> C["Chunking"]
    C --> D["Document list"]
    D --> E["Batch planner"]
    E --> F["Batch by tokens + document count + payload"]
    F --> G["VectorStore.add(batch)"]
    G --> H["EmbeddingModel"]
    H --> I["Embedding provider"]
    G --> J["Vector database"]
    I --> G
```

Application-level batching can group multiple `Document` instances into a single `VectorStore.add` call. However, one `add` call does not necessarily correspond to a single HTTP request to the embedding provider. The adapter may split the list further, call the embedding model in separate sub-batches, or write data via multiple database statements. Distinguish the ingestion service's batch from the actual batches received by the provider and database.

## 2. Why Not Rely Solely on Document Count?

Two batches with the same number of documents can carry vastly different workloads. For example, 32 short chunks of 100 tokens each contain only about 3,200 tokens; 32 long chunks of 2,000 tokens each contain about 64,000 tokens. Limiting only `maxDocuments=32` can cause the second batch to exceed the provider's token limit.

Conversely, limiting only total tokens is also insufficient. Providers may cap the number of inputs per request; HTTP clients or gateways may cap payload bytes; vector databases may cap records per insert operation.

Therefore, a batch planner should enforce multiple thresholds simultaneously:

- Maximum number of documents in a batch.
- Maximum estimated total tokens per batch.
- Maximum tokens per individual document/input.
- Maximum payload size in bytes if a limit applies.
- Target processing duration or worker deadline.
- Specific write limits of the vector store/database.

A batch must satisfy all applicable limits. If a single document already exceeds the per-input limit, handle that document separately, split it into smaller chunks, or route it to a dead-letter/error queue; reducing the number of documents per batch cannot solve that case.

## 3. Three Core Limits

### 3.1. Document Count Limit

`maxDocumentsPerBatch` caps the number of `Document` items sent in a single processing unit. This limit helps control overhead, database record count, and the volume of objects held in memory.

For example, setting a maximum of 64 documents closes the batch once 64 documents are reached even if total tokens remain low. A count limit is particularly useful when document lengths vary widely or the backend restricts how many records can be written in one operation.

### 3.2. Token Limit

`maxTokensPerBatch` caps the total tokens of the contents sent to the embedding model in one batch. This is usually the most critical limit when a provider meters quota or cost by tokens.

You must use a tokenizer matching the model/provider if accurate counting is required. Counting characters, words, or dividing uniformly by string length provides only a rough estimate, especially with Vietnamese text, code, URLs, tables, and multilingual text.

In addition to batch total tokens, enforce `maxTokensPerInput` to ensure individual documents do not exceed the model's per-input limit.

### 3.3. Payload Size and Duration Limits

An HTTP payload includes JSON, metadata, IDs, and text content; byte size is not strictly proportional to token count. Unicode text, large metadata, or numerous fields can make a request large even when token counts are modest.

Processing duration should also be bounded. Overly large batches can take a long time to embed and write to the database; if an operation fails, the entire batch must be retried or re-analyzed. Smaller batches narrow the blast radius of failures at the expense of more requests and higher overhead.

## 4. Calculating the Practical Token Budget

Suppose a provider limits total tokens per request to `T`; the application should reserve headroom rather than running right up against the cap. We can define:

\[
T_{usable} = T_{provider} \times safetyFactor
\]

Here `safetyFactor` is less than 1, for example 0.8 or 0.9 depending on token counter accuracy and payload variability. This buffer protects against discrepancies between the application's tokenizer and the provider's tokenizer, or extra content injected into the request by the adapter.

Illustrative example: if the verified limit is 100,000 tokens and the safety factor is 0.85, the application budget is 85,000 tokens. This figure is meaningful only after verifying the provider limit for the exact model and endpoint.

Do not include metadata tokens in the embedding input budget if metadata is not sent to the model. Conversely, if the pipeline prepends titles, section paths, or prefixes to the text before embedding, include those tokens in the count.

## 5. Selecting Batch Size Across Multiple Thresholds

A batch planner can apply closing conditions as follows:

```text
close batch when any condition is true:
  documentCount >= maxDocumentsPerBatch
  totalTokens + nextDocumentTokens > maxTokensPerBatch
  estimatedPayloadBytes + nextPayloadBytes > maxPayloadBytes
```

When adding a new document would exceed the budget, close the current batch and start the next batch with that document. If the new document itself exceeds `maxTokensPerInput` or `maxPayloadBytes`, route it to a separate handling path.

Example initial configuration:

| Parameter | Trial Value | Purpose |
|---|---:|---|
| `maxDocumentsPerBatch` | 32 | Limit document count |
| `maxTokensPerBatch` | 40,000 | Limit total tokens |
| `maxTokensPerInput` | Per selected model | Limit each document |
| `maxPayloadBytes` | Per provider/gateway | Limit request size |
| `safetyFactor` | 0.85 | Buffer for estimator variance |

Values in this table are starting points for benchmarking, not Spring AI defaults or universal provider limits.

## 6. The Token Estimator Must Match the Embedding Model

Do not write a `text.length() / 4` function and treat it as an exact token count. The character-to-token ratio varies with language, Unicode characters, code, numbers, URLs, and the model's tokenizer.

Extract token counting behind an abstraction:

```java
public interface TokenEstimator {
    int countTokens(String text);
}
```

An implementation can use a tokenizer matching the model, a provider-supplied library, or an estimator calibrated against real data. If the provider does not publish its tokenizer, use a sufficiently conservative safety factor and monitor input-too-large errors to tune it.

When embedding content includes prefixes or templates, count tokens on the exact final string sent to the model:

```java
String embeddingInput = title + "\n" + sectionPath + "\n" + chunkText;
int tokenCount = tokenEstimator.countTokens(embeddingInput);
```

If `EmbeddingModel` or an adapter adds prefixes automatically, understand that behavior clearly to avoid undercounting or double counting. Never assume the text seen by the application is identical to the final payload sent to the provider.

## 7. Example Batch Planner by Tokens and Document Count

The example below illustrates splitting a `Document` list according to two basic limits. `TokenEstimator` is an application-provided abstraction; the batch planner does not depend on a specific tokenizer.

```java
import java.util.ArrayList;
import java.util.List;

import org.springframework.ai.document.Document;

public class DocumentBatchPlanner {

    private final TokenEstimator tokenEstimator;
    private final int maxDocuments;
    private final int maxTokens;
    private final int maxTokensPerDocument;

    public DocumentBatchPlanner(
            TokenEstimator tokenEstimator,
            int maxDocuments,
            int maxTokens,
            int maxTokensPerDocument) {
        this.tokenEstimator = tokenEstimator;
        this.maxDocuments = maxDocuments;
        this.maxTokens = maxTokens;
        this.maxTokensPerDocument = maxTokensPerDocument;
    }

    public List<List<Document>> plan(List<Document> documents) {
        List<List<Document>> batches = new ArrayList<>();
        List<Document> current = new ArrayList<>();
        int currentTokens = 0;

        for (Document document : documents) {
            int tokens = tokenEstimator.countTokens(document.getText());

            if (tokens > maxTokensPerDocument) {
                throw new IllegalArgumentException(
                        "A document exceeds the per-input token limit");
            }

            boolean countLimitReached = current.size() >= maxDocuments;
            boolean tokenLimitReached = !current.isEmpty()
                    && currentTokens + tokens > maxTokens;

            if (countLimitReached || tokenLimitReached) {
                batches.add(List.copyOf(current));
                current.clear();
                currentTokens = 0;
            }

            current.add(document);
            currentTokens += tokens;
        }

        if (!current.isEmpty()) {
            batches.add(List.copyOf(current));
        }

        return batches;
    }
}
```

This is a minimal implementation covering document count and token limits. Production code should add positive-configuration validation, payload byte limits, empty document handling, logging, metrics, and a strategy to send oversized inputs to a dead-letter queue instead of aborting the entire batch.

## 8. Sending Batches Through VectorStore in Spring AI

After batch planning, the ingestion service can call `VectorStore.add(...)` for each batch:

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.stereotype.Service;

@Service
public class BatchedIngestionService {

    private final VectorStore vectorStore;
    private final DocumentBatchPlanner batchPlanner;

    public BatchedIngestionService(
            VectorStore vectorStore,
            DocumentBatchPlanner batchPlanner) {
        this.vectorStore = vectorStore;
        this.batchPlanner = batchPlanner;
    }

    public void ingest(List<Document> documents) {
        for (List<Document> batch : batchPlanner.plan(documents)) {
            vectorStore.add(batch);
        }
    }
}
```

In this flow, the application limits the volume of data passed into each `add` call. The vector store remains responsible for calling `EmbeddingModel` and writing to the backend. Check the implementation's documentation to see whether it enforces its own batch size; for example, `PgVectorStore` provides batch size options in supported versions.

Even if the vector store batches internally by document count rather than tokens, an application-side batch planner remains useful for capping total tokens. Both layers must be coordinated so an outer setting does not allow batches larger than what the provider can accept.

## 9. Limiting Payload Bytes

When a provider or gateway restricts request size, estimate payload size. A straightforward method is computing the UTF-8 byte length of serialized text and metadata, plus reserved overhead for JSON and the request envelope.

```java
import java.nio.charset.StandardCharsets;

int textBytes = text.getBytes(StandardCharsets.UTF_8).length;
```

This is only the text byte count, not the full HTTP request size. With large metadata, include serialized metadata and field names as well. A safe technique is serializing a sample request using the same structure the adapter uses and measuring its bytes, if the application has visibility into the payload. Otherwise, use a lower cap and monitor for payload-too-large errors.

Do not rely solely on Java character counts because `String.length()` counts UTF-16 code units, not bytes sent over the wire. Accented Vietnamese characters and emojis can take more UTF-8 bytes than ASCII characters.

## 10. How Does Chunk Size Affect Batch Size?

Chunking and batching are two distinct decisions:

- Chunking decides the size and context of a single unit of content to be embedded.
- Batching decides how many units of content are sent together in one request/wave.

If chunks are too large, a single document can exceed per-input token limits. If chunks are too small, document counts surge, forcing batches to process more items and increasing database/index overhead. Therefore, tune chunking prior to or alongside batch size.

For example, given the same 100,000-token document:

| Chunk Size | Approximate Chunks | Impact on Batching |
|---:|---:|---|
| 500 tokens | 200 | Many small documents, easy to close batches by count |
| 1,000 tokens | 100 | Balances item count and context |
| 2,000 tokens | 50 | Fewer items, but each input is heavier |

These numbers illustrate simple division without accounting for overlap or heading/prefix tokens. Chunk size should be chosen based on document structure and retrieval quality; batch size is then tuned to provider and backend capacity.

## 11. Batch Size and Embedding Provider Limits

A provider may enforce several independent limits:

- Maximum inputs per request.
- Maximum tokens per input.
- Maximum total tokens per request.
- Requests-per-minute and tokens-per-minute quotas.
- Payload bytes, timeouts, and concurrency.

Do not take a single number from model documentation to represent all limits. Verify against the exact model ID, endpoint, region, and account tier. Limits may change across providers or API versions.

If a batch exceeds a limit, the provider may reject the entire request. The application should record which limit was violated and avoid retrying the exact same payload indefinitely. For input-too-long errors, re-chunk or route the input to special handling; for too-many-inputs errors, split the batch; for rate limits, throttle request rate and concurrency.

## 12. Batch Size and Vector Database Write Capacity

Once embeddings are generated, the vector store still has to persist vectors, text, and metadata. Large batches can increase insert throughput, but they create long-running transactions, retain more intermediate data, and increase pressure on WAL and connection pools.

Factors to measure:

- Time for the embedding provider to process the batch.
- Time to insert/upsert into the vector database.
- Rows written per second.
- Average vector and metadata size.
- Connection pool saturation and lock contention.
- WAL volume, index maintenance, and replication lag when using PostgreSQL.

With PGvector, large write batches can boost throughput while increasing database load. Benchmark on a schema, index, and data volume close to production. If ingestion runs concurrently with online queries, measure query latency as well so batch jobs do not starve connections or I/O.

## 13. Concurrency and Rate Limiting

Increasing concurrent batches can raise throughput until the provider or database hits its limit. Beyond that threshold, higher concurrency only increases timeouts, retries, and queue depth.

Limit concurrency for both the provider and the database:

- A semaphore or bounded executor for embedding requests.
- A rate limiter by requests-per-minute or tokens-per-minute if required by the provider.
- Connection pool limits and capped concurrent write batches.
- Bounded queues to prevent unbounded document accumulation in RAM.
- Backpressure when the provider or database slows down.

Do not spawn a thread per document. Process in batches and use bounded executors. When the provider rate-limits requests, slow down dispatch rates rather than increasing concurrent retries.

## 14. Retries and Failed Batch Handling

Large batches reduce overhead but widen the scope of data that must be reprocessed on failure. Some errors allow retrying the whole batch; others require splitting or isolating the offending input.

| Error Type | Suggested Handling |
|---|---|
| HTTP 429 / rate limit | Backoff with jitter; reduce concurrency or token rate |
| Transient timeout | Bounded retry; consider smaller batches if timeouts recur |
| Input exceeds token limit | Do not retry identical payload; split chunks or move to dead-letter |
| Too many inputs | Split batch by document count |
| Payload too large | Split batch by bytes or trim metadata/payload |
| Transient database error | Retry per transaction/batch with stable IDs |
| Dimension/schema mismatch | Stop and fix configuration; do not retry indefinitely |

Persist checkpoints per batch or per chunk. If the provider already generated embeddings but the database insert failed, a retry might call the embedding API again; idempotent IDs and checkpoints help curb duplicates and control costs.

## 15. Idempotency During Batching

The batch planner must not change document IDs across runs. If IDs are generated randomly on each ingestion run, retries can create duplicate records. Derive stable IDs from source ID, document version, and chunk identity; record run IDs for traceability.

A batch can be identified by:

```text
batchId = hash(sourceVersion + chunkingConfig + orderedChunkIds)
```

This identifier helps recognize previously processed batches, but it does not replace per-chunk checks. If a batch succeeds partially, per-document/chunk states must be recorded so the next run processes only the remaining portion.

With `VectorStore`, `add` and upsert semantics depend on the implementation. Verify how the backend handles existing IDs. Do not assume calling `add` twice always overwrites or always creates new records identically across every adapter.

## 16. Measuring and Tuning Batch Size

Do not pick a batch size solely from throughput in a short run. Test multiple configurations against the same corpus snapshot, model, chunking settings, and database.

Example benchmark matrix:

| Configuration | Documents/batch | Tokens/batch | Concurrency |
|---|---:|---:|---:|
| A | 8 | 8,000 | 1 |
| B | 16 | 16,000 | 2 |
| C | 32 | 32,000 | 2 |
| D | 64 | 48,000 | 4 |

These values are illustrative test cases; adjust them for model/provider limits and real data sizes.

Track at least:

- Documents and tokens processed per second.
- p50/p95 batch duration.
- Embedding request count and billable tokens.
- Error rates by category, retry count, and batch split count.
- Database insert throughput and connection pool utilization.
- RAM, queue depth, and worker wait time.
- Document/chunk completion rate and dead-letter queue item count.

Choose a configuration that achieves strong throughput while keeping latency, errors, RAM, and database load within SLOs. If increasing batch size raises throughput only marginally while causing p95 and retries to spike, that configuration hurts the overall pipeline.

## 17. Observability for Batch Processing

Each batch should carry an `ingestionRunId` and `batchId` to correlate logs, metrics, and traces. Useful fields include document count, estimated tokens, payload bytes, embedding duration, database write duration, and batch outcome.

Metrics can include:

- `ingestion.batch.documents`.
- `ingestion.batch.tokens`.
- `ingestion.batch.payload.bytes`.
- `ingestion.batch.duration`.
- `ingestion.batch.retries`.
- `ingestion.batch.failures`.
- `ingestion.queue.depth`.

Do not attach high-cardinality `batchId`, `sourceId`, or document IDs as metric tags. Use controlled logs/traces to trace individual batches; metrics should only use bounded tags such as provider, backend, outcome, or document type.

Do not log raw text or API keys in batch logs. Record only approved counters and identifiers.

## 18. Batch Size Selection Checklist

- [ ] Identified exact embedding model, endpoint, and quotas.
- [ ] Identified maximum inputs per request.
- [ ] Identified token limits per input and total tokens per request.
- [ ] Token estimator matches the model or uses a sufficiently large safety factor.
- [ ] Batch planner caps both document count and total tokens.
- [ ] Payload bytes accounted for if the provider/gateway enforces size limits.
- [ ] Chunk size and overlap evaluated independently.
- [ ] VectorStore adapter does not construct internal batches exceeding provider limits.
- [ ] Concurrency, rate limiters, and queues are all bounded.
- [ ] Retries distinguish rate limits, timeouts, oversized inputs, and configuration errors.
- [ ] Stable IDs and checkpoints support idempotent retries.
- [ ] Benchmarked with production-like corpus, model, and database.
- [ ] Metrics exist for throughput, latency, retries, tokens, and database load.
- [ ] Dedicated handling exists for oversized documents and a dead-letter queue.

## 19. Recommended Implementation Workflow

1. Select the embedding model and verify input, request, token, payload, and quota limits.
2. Determine chunk size so no document exceeds the per-input limit.
3. Implement a token estimator tailored to the model or use an estimate with a safety factor.
4. Build a batch planner that simultaneously caps document count, total tokens, and payload bytes.
5. Call `VectorStore.add(batch)` with controlled batches.
6. Bound concurrency, request rates, and queues to protect the provider and database.
7. Use stable IDs, checkpoints, and backoff retries to avoid duplicates.
8. Measure throughput, latency, errors, tokens, RAM, and database load.
9. Test multiple configurations on the same corpus snapshot and pick the one meeting SLOs.
10. Re-monitor after changing the model, chunking, provider quota, or vector store.

Batch size in Spring AI must be tuned according to total tokens, document count, and request payload size. Cap individual inputs first, then cap total batch size and concurrency; also verify the internal batching behavior of provider adapters and the vector database. Combining a token estimator, safety factor, checkpoints, controlled retries, and benchmarks on realistic workloads increases throughput while keeping cost, latency, and ingestion pipeline stability under control.
