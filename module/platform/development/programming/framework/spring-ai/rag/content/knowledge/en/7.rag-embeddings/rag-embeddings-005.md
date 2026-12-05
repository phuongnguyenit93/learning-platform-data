# Input Length Limits, Batching, and Rate Throttling for Embedding Generation

In a Retrieval-Augmented Generation (RAG) pipeline, generating embeddings for every chunk is a step that can consume substantial time and cost. When ingesting thousands or millions of chunks, the application must handle the embedding model's input length limit, the limit on the number of items per request, and the provider's rate limits. Sending chunks one by one increases overhead; sending an overly large batch can result in rejections, timeouts, or quota exhaustion.

Therefore, a Spring AI application needs to control three levels simultaneously: **per-input size**, **per-batch size**, and **request rate**. Exact limits depend on the model, provider, account, region, and deployment configuration. You should read the documentation for the model in use, count tokens with the appropriate tokenizer, and design backpressure, retry mechanisms, and resumable ingestion after failures.

This lesson belongs to the **Embeddings for RAG** chapter of the **SPRING_AI_RAG** module. The module teaches how to build Retrieval-Augmented Generation applications with Spring AI, combining document loading and splitting, embeddings, vector stores, retrieval, and context augmentation for language models. The content emphasizes answer quality evaluation, source citation, data protection, pipeline observability, and cost optimization.

After this lesson, learners will be able to:

- Distinguish per-input token limits from per-request item count and total token limits.
- Build batches bounded by both item count and token budget.
- Throttle request rate, token rate, and concurrent requests.
- Safely handle oversized inputs, rate limit errors, timeouts, and retries.
- Integrate batching strategies with Spring AI's `EmbeddingModel` or `VectorStore` flows.
- Monitor throughput, latency, tokens, cost, and error rates to tune configuration.

## 1. Three Groups of Limits to Manage

An embedding API may enforce multiple types of limits. Do not collapse all of them into a single “batch size” number.

| Limit | Scope | Example Scenario | How to Control |
|---|---|---|---|
| Per-input length | One text sent to generate one vector | A chunk exceeds the model's max tokens | Count tokens with the model's tokenizer; re-split oversized chunks |
| Inputs per request | Number of texts in a single API call | A request has too many items | Limit item count per batch |
| Total tokens per request | Sum of tokens across all inputs in one request, if enforced by the provider | Each individual input is valid, but batch total is too large | Use a batch token budget and leave a safety margin |
| Request size | Payload size or body limit | Metadata and content make the request too large | Limit payload size, metadata, and item count |
| Request rate | Number of requests over a time window | Sending too many requests per minute | Request-based rate limiter |
| Token rate | Number of tokens processed over a time window | A few large batches exceed the token quota | Token-based rate limiter or token budget |
| Concurrency | Number of in-flight requests simultaneously | Multiple concurrent workers cause overload | Semaphore or worker limit |
| Periodic quota | Total usage per day, month, or account budget | Long-running ingestion job exhausts quota | Monitor usage, set budgets, and schedule runs |

Limits may be scoped per model, project, organization, API key, region, or account. An application running multiple instances needs to coordinate limits at the actual scope enforced by the provider; a local rate limiter on each instance can cause the combined rate to exceed quota.

**Note:** A chat model's context limit is not the embedding model's input limit. The two models may have different tokenizers, token limits, and quotas. Look up the exact specifications of the embedding model and endpoint being called.

## 2. Count Tokens Instead of Estimating by Characters

Model input limits are typically measured in tokens. A token is not equivalent to a character, a word, or a byte. A Vietnamese word with diacritics, a URL, a code snippet, and a string of symbols can be split into very different numbers of tokens.

For example, two passages with the exact same character length can have different token counts:

```text
"System user guide documentation."
"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
```

Consequently, a rule like “at most 4,000 characters per chunk” does not guarantee the chunk stays within the token limit. Counting tokens with a tokenizer matching the model is much more reliable. If the provider offers an official token-counting endpoint or library, prefer that. Otherwise, use a compatible tokenizer and set a limit below the maximum to leave headroom.

When counting tokens, determine the exact content being sent to the API. If an adapter adds instructions, prefixes, task markers, or other content, the actual token count may be higher than the token count of `Document.getText()`.

### 2.1. Per-Input Limit

Suppose the embedding model allows at most `Tmax` tokens per input. Each chunk must satisfy:

\[
\operatorname{tokens}(chunk_i) \leq T_{max} - margin
\]

Here, `margin` is the buffer for tokenizer differences, prefixes, or how the provider counts tokens. Do not set `margin` to 0 if the application's token counter is only an estimate.

If a chunk exceeds the limit:

1. Re-split along headings, paragraphs, sentences, or semantic boundaries.
2. Preserve source metadata and positional info for the sub-chunks.
3. Re-check the token count of each sub-chunk.
4. If a unit cannot be reasonably split, route it to a manual review queue or a defined exception policy.

Do not cut strings at a fixed character index or silently truncate the tail. Doing so can remove important conditions, exceptions, or conclusions from the document.

### 2.2. Total Token Limit in a Batch

If the provider caps total tokens per request, a batch must simultaneously satisfy:

\[
\sum_{i=1}^{n} \operatorname{tokens}(chunk_i) \leq T_{batch}
\]

and:

\[
n \leq N_{batch}
\]

Here, `Tbatch` is the internal token budget per request and `Nbatch` is the maximum number of inputs in a batch. Even if a provider only publishes an input count limit, the application can still set a lower `Tbatch` to control payload size, latency, and cost.

## 3. What Is Batching and Why Use It?

Batching groups multiple inputs into a single embedding request. Instead of making one API call per chunk, the application sends a group of chunks together. This typically reduces network overhead and makes better use of the provider's batch processing capability.

Batches that are too small can increase request count and overhead. Batches that are too large can exceed request limits, increase latency, consume excessive buffer memory, and cause a single failure to impact more chunks. The goal is to choose batches large enough for good throughput while staying within limits and keeping retries and progress tracking straightforward.

Batches must be bounded along at least two dimensions:

- **Input count:** e.g., at most `Nbatch` texts in one request.
- **Estimated total tokens:** e.g., at most `Tbatch` tokens across all texts in the request.

Payload byte size can also be a separate constraint. If metadata is large or content contains many multi-byte characters, byte count cannot be accurately inferred from token count.

## 4. Building Batches by Input Count and Tokens

Suppose the pipeline already has a list of `Chunk` items with ID, text, and metadata. The batcher appends chunks to the current batch until adding the next item would exceed either threshold.

Example data model:

```java
record Chunk(String id, String text, Map<String, Object> metadata) {}
```

Example simple batcher:

```java
static List<List<Chunk>> createBatches(
        List<Chunk> chunks,
        int maxItems,
        int maxTokens,
        ToIntFunction<String> tokenCounter) {

    List<List<Chunk>> batches = new ArrayList<>();
    List<Chunk> current = new ArrayList<>();
    int currentTokens = 0;

    for (Chunk chunk : chunks) {
        int tokens = tokenCounter.applyAsInt(chunk.text());

        if (tokens > maxTokens) {
            throw new IllegalArgumentException(
                "Chunk exceeds batch budget: " + chunk.id());
        }

        boolean itemLimitReached = current.size() >= maxItems;
        boolean tokenLimitReached = currentTokens + tokens > maxTokens;

        if (!current.isEmpty() && (itemLimitReached || tokenLimitReached)) {
            batches.add(List.copyOf(current));
            current.clear();
            currentTokens = 0;
        }

        current.add(chunk);
        currentTokens += tokens;
    }

    if (!current.isEmpty()) {
        batches.add(List.copyOf(current));
    }

    return batches;
}
```

`tokenCounter` must use a tokenizer compatible with the embedding model. `maxTokens` in the example is the application-defined batch budget; in a real system, ensure each individual chunk also satisfies the model's per-input limit. The batcher should also validate that `maxItems` and `maxTokens` are positive and handle empty chunks according to the ingestion policy.

Illustrative example:

| Chunk | Estimated Tokens | Batch |
|---|---:|---|
| A | 300 | 1 |
| B | 450 | 1 |
| C | 200 | 1 |
| D | 500 | 2 |
| E | 350 | 2 |

If `maxTokens=1,000` and `maxItems=3`, batch 1 holds A, B, C totaling 950 tokens; batch 2 holds D, E totaling 850 tokens. These numbers are only meant to illustrate how batches are packed.

A production batcher may add byte limits, batch-assembly wait timeouts, job priorities, and batch splitting when the provider returns size-related errors. If a single chunk already exceeds `maxTokens`, handle that chunk before placing it into a batch.

## 5. Integrating Batching with Spring AI

Spring AI provides the `EmbeddingModel` abstraction for applications to generate embeddings and `VectorStore` to store and search `Document` objects. Distinguish between two usage patterns:

1. Calling `EmbeddingModel` directly when the application wants explicit control over input batches, receiving vectors, and orchestrating its own storage step.
2. Calling `VectorStore.add(List<Document>)` when the vector store is configured to generate embeddings for documents automatically. In that case, batching may live inside the vector store or embedding provider adapter; do not assume one `add` call maps one-to-one to a single API request.

### 5.1. Calling `EmbeddingModel` with a List of Inputs

Spring AI's API supports generating embeddings for text; exact overloads may vary by release. In versions providing a list overload, a batch can be sent as follows:

```java
List<String> texts = batch.stream()
    .map(Chunk::text)
    .toList();

List<float[]> vectors = embeddingModel.embed(texts);

if (vectors.size() != batch.size()) {
    throw new IllegalStateException("Vector count does not match input count");
}
```

After receiving vectors, the application must match each vector with the right chunk ID, verify vector dimensions, and write to a storage backend that supports storing precomputed vectors. If the provider returns results with input indexes, use those indexes for matching rather than assuming order when the API does not guarantee it.

Do not call `embeddingModel.embed(...)` and then pass the raw `Document` objects into `VectorStore.add(...)` if the vector store adapter will generate embeddings again. Doing so can duplicate embeddings and double costs. Choose one path: either the vector store embeds automatically, or the application embeds manually and uses a precomputed-vector storage mechanism supported by the infrastructure.

### 5.2. Letting `VectorStore` Manage Embeddings

For a simpler flow, the application can construct a batch of `Document` objects and call:

```java
vectorStore.add(batchDocuments);
```

This method typically accepts `Document` objects, and the vector store uses its configured embedding model to generate vectors before saving. Check the documentation of your specific implementation for batch limits, request splitting, retries, and metadata filter support. If you want tighter control over rate limits or batch size, wrap this call in an ingestion service or use the direct embedding flow.

Not every vector store or provider adapter handles batching the same way. Check your Spring AI version, chosen implementation, and provider configuration before relying on internal behavior.

## 6. Rate Throttling: Request Rate, Token Rate, and Concurrency

Batching controls how much data goes into one request. Rate limiting controls how fast requests are sent over time. The two mechanisms complement each other.

For example, a provider may enforce:

- at most `R` requests per minute;
- at most `T` tokens per minute;
- at most `C` concurrent in-flight requests.

A worker sending 500-token batches might stay within the request rate yet burn through the token rate quickly if batches are sent continuously. Conversely, tiny batches might stay below the token rate yet breach the request rate due to excessive call frequency.

### 6.1. Token Bucket

Token bucket is a common algorithm for rate limiting. A bucket has a maximum capacity and refills at a defined rate. Each request consumes a corresponding amount of quota tokens; if the bucket lacks sufficient tokens, the request must wait or be rejected.

Two independent limiters can be used:

- One bucket counting requests.
- One bucket counting estimated tokens in the batch.

Before sending a batch, the application requests permission from both limiters. Only when both allow it is the request sent. With multiple instances, limiters should be shared or coordinated via a distributed system so the combined rate across all instances does not exceed the shared quota.

### 6.2. Concurrency Limits

A rate limiter does not automatically cap the number of requests waiting for a response. If requests have high latency, many workers can simultaneously hold payloads and buffer memory. Use a semaphore, bounded executor, or worker cap to control concurrency.

When queues fill up, the system needs backpressure: pause accepting new work, record a waiting status, or slow down the producer. Avoid unbounded queues that cause out-of-memory failures when the provider slows down.

### 6.3. Configuring Against Real Limits

Do not set limiters right at the published quota without headroom. Other jobs, retries, online users, or other instances may share the same quota. Start at a conservative level, observe 429s, latency, and throughput, and then scale up gradually with metrics.

If the provider enforces quotas per model, each model may need its own limiter. If quotas apply per project or organization, models sharing a quota must draw from a single shared limiter at that exact scope.

## 7. Retrying on Rate Limits and Transient Errors

Providers may return `429 Too Many Requests` when rate limits or temporary quotas are exceeded. Some `5xx` errors, timeouts, or connection errors may also be transient. Do not retry every error the same way.

| Error Type | Recommended Handling |
|---|---|
| HTTP 429 | Read `Retry-After` if present; wait and reduce rate or concurrency |
| HTTP 5xx | Bounded retries with exponential backoff and jitter |
| Timeout or network error | Bounded retries; check whether the provider may have already processed the request |
| Oversized input | Re-split the chunk or route to review queue; do not retry the same request |
| Malformed request or invalid parameters | Fix data or configuration; retrying verbatim rarely helps |
| Authentication or permission error | Check credentials and permissions; do not loop requests repeatedly |
| Periodic quota exhausted | Pause job, alert, or wait for next quota window; short backoff will not resolve it |

Exponential backoff increases the wait time after each failure. Jitter adds randomness so multiple workers do not retry simultaneously in lockstep.

```text
delay = min(maxDelay, baseDelay * 2^attempt)
wait  = random(0, delay)
```

If the response includes `Retry-After`, honor that value per the provider's contract while combining it with internal retry limits. Set a maximum retry count, a maximum total retry duration, and a terminal failure state. Do not block a user-facing HTTP thread during long retry waits; ingestion should run as a resumable background job.

### 7.1. Do Not Retry Data Errors

Oversized inputs, invalid strings, unsupported models, or malformed requests are errors that require fixing inputs or configuration. Retrying the exact same payload will not solve the problem and wastes quota.

### 7.2. Handling Timeouts and Uncertain Outcomes

If the client times out after sending a request, you do not always know whether the provider processed the request. Generating embeddings typically does not mutate business state on the provider side, but the application's vector storage step could be repeated. Use stable chunk IDs and upsert or idempotent writes so retries never create duplicate records.

## 8. Splitting Batches When a Request Fails

If a batch is rejected for exceeding size limits, you can split the batch into two halves and retry each part, but only when the error is confirmed to be caused by batch size or payload size. Do not use a split-in-half strategy for authentication errors or periodic quota exhaustion.

```text
process(batch):
    try:
        embed(batch)
    catch BatchTooLarge:
        if batch contains one item:
            mark item as oversized
        else:
            split batch into left and right
            process(left)
            process(right)
```

For a single item exceeding the limit, split the content into structural sub-chunks. Splitting batches only resolves item count or total payload size; it cannot make an overly long single input valid.

When splitting a batch, preserve each chunk's ID and metadata so vectors match back to the right source. Log the parent batch, child batches, attempt count, and split reason to investigate documents that repeatedly cause errors.

## 9. Handling Partial Failures and Persisting Ingestion Progress

A batch may fail completely, or the API may return partial results depending on the provider. The application must clearly understand the response contract and never assume every item always succeeds together.

Safe procedure:

1. Assign a stable ID to each chunk based on document, version, and position.
2. Record a pending-embedding status for the chunks.
3. Send the batch and verify vector count, ordering, or index of each result.
4. Mark a chunk as succeeded only after its vector is durably written to the vector store.
5. Separately record failed chunks along with error code and attempt count.
6. When the job resumes, process only unfinished chunks or chunks needing regeneration.

If vector writes succeed but updating the job status fails, a subsequent rerun could write duplicates. Use stable IDs and upsert by ID if the vector store supports it; otherwise, use a reconciliation check before inserting.

Do not mark an entire document as complete simply because its first batch succeeded. Document status must reflect that every required chunk has been processed, verified, and saved successfully.

## 10. Choosing Batch Size and Tuning Throughput

Optimal batch size depends on average chunk length, provider limits, network latency, concurrency, payload size, and vector store capacity.

A practical tuning process:

1. Start with small batches and low concurrency.
2. Measure processing time per batch, tokens consumed, successful input count, and error count.
3. Incrementally raise item count or token budget while staying within published limits.
4. Observe 429 rates, timeouts, 5xx errors, and p95/p99 latency.
5. Tune concurrency to boost throughput without letting queues or memory grow out of control.
6. Test on representative data containing short chunks, long chunks, Vietnamese text, tables, and structured content.

Useful metrics:

| Metric | Meaning |
|---|---|
| Chunks per second | Number of chunks completed per second |
| Tokens per second / minute | Actual token processing throughput |
| Requests per minute | Number of requests sent to the provider |
| Batch utilization | Average utilization relative to batch limits |
| p50 / p95 / p99 latency | Latency distribution per request or batch |
| 429 rate | Percentage of requests hit by rate limiting |
| Retry rate | Percentage of requests requiring retries |
| Failure rate | Percentage of chunks failing to embed successfully |
| Cost per 1,000 chunks | Relative cost to process a unit volume of chunks |
| Queue depth and age | Pending job count and oldest wait duration |

High throughput accompanied by rising 429s is not a stable configuration. Optimize successful completion throughput, latency, and cost under real quota constraints.

## 11. Example Batch Orchestration in an Ingestion Job

Suppose an application receives 20,000 chunks from a document update batch. The job can operate along this flow:

```mermaid
flowchart TD
    A[Pending chunk list] --> B[Count tokens per chunk]
    B --> C{Chunk exceeds input limit?}
    C -->|Yes| D[Split chunk structurally]
    D --> B
    C -->|No| E[Pack into batches by item and token budget]
    E --> F[Request and token rate limiters]
    F --> G[Concurrency cap]
    G --> H[Embedding provider]
    H --> I{Result}
    I -->|Success| J[Validate vectors and save by ID]
    I -->|429 or transient error| K[Backoff, jitter, bounded retry]
    K --> F
    I -->|Input error| L[Mark data error]
    J --> M[Update ingestion progress]
    L --> M
```

A production job should persist state durably rather than keeping it only in memory. If the application restarts, the job can resume from unfinished chunks. States should distinguish `PENDING`, `IN_PROGRESS`, `SUCCEEDED`, `RETRY_WAIT`, and `FAILED_PERMANENT`, or equivalent system states.

## 12. Optimizing Cost and Avoiding Duplicate Embedding

Embedding cost generally correlates with total tokens sent and processing count. Several strategies help lower costs:

- Only generate embeddings for new documents or changed content sections.
- Use a normalized content hash combined with document ID, version, chunker, and embedding model to detect unchanged chunks.
- Cache embeddings under keys containing model/version, embedding config, normalization, and content; never share caches across models with different vector spaces.
- Strip empty content, repeated headers/footers, and duplicate copies before embedding.
- Choose suitable chunk sizes to avoid creating excessive tiny chunks or rejected oversized chunks.
- Group into batches to reduce request overhead while respecting token budgets.
- Track costs by tenant, document source, and job to detect anomalies.

Do not reuse embeddings based on text alone if the embedding model or configuration has changed. Vectors from two different models usually do not inhabit the same representation space. When changing embedding models or dimensions, plan a re-embedding and re-indexing rollout, typically into a separate collection or namespace, then switch retrieval after validation.

## 13. Pipeline Observability and Data Protection

To troubleshoot batching and quota issues, each job should carry an `ingestionJobId`, `batchId`, model identifier, input count, estimated total tokens, start/end timestamps, attempt count, and outcome. A trace ID can be propagated across parsing, chunking, embedding, and vector writing steps.

Metrics and details worth observing:

- Maximum, average, and percentile token counts across individual chunks.
- Batch size in input count, tokens, and bytes.
- Requests waiting on limiters, quota wait time, and current concurrency.
- Provider error codes, retry-after values, retry counts, and backoff duration.
- Counts of chunks embedded, saved, pending, and failed.
- Duration and cost broken down by model, tenant, or source type.

Do not log full document text just to monitor batches. Use IDs, sizes, hashes, and required operational metadata. Document content may contain personal or confidential data; logs and traces must enforce appropriate access policies, retention periods, and masking.

If multiple tenants share a quota, allocate budgets fairly so one massive ingestion job does not starve online requests. You can use per-tenant queues, weighted fair scheduling, or workload-specific quotas. Isolating ingestion traffic from query traffic also helps keep application latency under control during large ingestion runs.

## 14. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| Chunks under a fixed character count are always valid | Model limits are measured in tokens; use the right tokenizer and a safety margin |
| Larger batches are always faster | Oversized batches can hit limits, raise latency, and make retries expensive |
| Input limits and batch limits are the same thing | One input can be too long even in a single-item batch; a batch can be too large even if every input is valid |
| Limiting requests per minute is sufficient | Providers can enforce request rate, token rate, concurrency, and periodic quotas simultaneously |
| Every error can be retried | Input, auth, or configuration errors require fixing the root cause; retries only suit transient faults |
| `VectorStore.add` always sends a single embedding request | Batching behavior depends on the vector store and provider adapter; inspect the exact implementation |
| You can manually embed and then call `VectorStore.add` normally | The vector store may embed again; pick a path for storing precomputed vectors if embedding manually |
| Changing the embedding model only requires updating config | Dimensions and vector space must be considered; re-embedding and re-indexing data is usually required |

## 15. Implementation Checklist

- [ ] Per-input token limit of the embedding model has been identified.
- [ ] Per-request input count, total token, and payload size limits have been identified.
- [ ] Request rate, token rate, concurrency, and periodic quotas have been identified.
- [ ] A matching tokenizer is used to count tokens, with a safety margin.
- [ ] Batcher limits both input count and total tokens simultaneously.
- [ ] Oversized chunks are split structurally while preserving source metadata.
- [ ] Rate limiters, bounded concurrency, and backpressure are in place.
- [ ] Retries are bounded with exponential backoff, jitter, and respect `Retry-After`.
- [ ] Input and configuration errors are not retried indefinitely.
- [ ] Chunk IDs are stable and vector writes can be safely rerun.
- [ ] Actual batching behavior of the Spring AI provider adapter or `VectorStore` in use has been verified.
- [ ] Throughput, latency, 429s, retries, tokens, and cost are monitored.
- [ ] Logs and traces do not expose sensitive document content.

Input limits, batching, and rate throttling form three distinct control layers in an embedding pipeline. With Spring AI, decide clearly whether `EmbeddingModel` or `VectorStore` manages vector generation, enforce token and item count limits, throttle requests and concurrency, and persist progress with stable IDs. Sound configuration yields steady ingestion throughput, controlled costs, and reliable recovery when providers throttle requests or encounter transient faults.
