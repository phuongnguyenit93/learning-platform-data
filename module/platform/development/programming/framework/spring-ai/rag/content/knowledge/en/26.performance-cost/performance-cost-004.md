# Batch Embedding, Concurrency Limits, and Rate-Limit Handling

When ingesting thousands or millions of chunks into a RAG system, calling the embedding API sequentially one chunk at a time usually slows down ingestion and increases orchestration overhead. Sending every chunk in a single request is not safe either: providers enforce limits on input count, tokens per request, payload size, and API call rate. Firing too many concurrent requests can trigger HTTP 429 errors, timeouts, cascading retries, or resource exhaustion.

In **SPRING_AI_RAG**, you must coordinate four distinct mechanisms: batching to group an appropriate amount of input per call; concurrency limits to cap in-flight requests; rate limiting to respect time-window quotas; and backpressure to throttle pending work. These mechanisms complement one another. Increasing batch size does not replace a rate limiter; lowering concurrency does not automatically satisfy tokens-per-minute limits; uncontrolled retries can worsen overload.

This lesson covers how to design an embedding pipeline with steady throughput, enforce request and token quotas, recover from errors safely, persist checkpoints for safe restarts, and ensure no single tenant starves shared capacity.

## 1. Distinguishing Batching, Concurrency, and Rate Limiting

Three concepts are often collapsed into one setting, yet they solve different problems.

- **Batching:** grouping multiple texts into a single embedding request. The goal is reducing per-call overhead and utilizing the provider's multi-input capability.
- **Concurrency:** capping how many requests are actively running at the same time. The goal is protecting the application, provider connections, and local resources.
- **Rate limiting:** capping how many requests or tokens are sent within a time window. The goal is staying within the provider's RPM, TPM, or quota.
- **Backpressure:** slowing down producers when consumers cannot keep up. The goal is preventing unbounded queue growth and out-of-memory failures.

For example, suppose batch size is 64 inputs, concurrency is 4, and the limit is 120 requests/minute. The application can have at most four embedding requests in flight, each carrying up to 64 inputs, while still ensuring total requests stay at or below 120/minute and total tokens stay within TPM.

| Mechanism | Primary limit | Does not solve by itself |
|---|---|---|
| Batch size | Inputs/tokens per request | RPM/TPM over time |
| Concurrency | In-flight requests | Per-minute quotas |
| Rate limiter | Requests/tokens over time | Unbounded queues and memory |
| Backpressure | Pending work and producer rate | Provider quota without a limiter |

A resilient pipeline needs all four working together.

## 2. Understanding Embedding Provider Limits

No single set of limits applies to every embedding model. Read the contract for the specific provider and model you use.

Common limits include:

| Limit | Meaning | When exceeded |
|---|---|---|
| Max tokens per input | Maximum tokens in a single text | Input is rejected or truncated |
| Max inputs per request | Maximum texts in a single batch | Invalid request |
| Max tokens per request | Total tokens across all inputs in a request | Request is rejected |
| Requests per minute (RPM) | Requests sent per minute | May receive 429 |
| Tokens per minute (TPM) | Total tokens processed per minute | May receive 429 |
| Concurrent requests | Requests running simultaneously | Queuing, throttling, or errors |
| Payload size | HTTP request byte size | Request too large |
| Daily/monthly quota | Periodic allowance | Requests blocked until reset or quota increase |

Limits may be scoped by API key, project, organization, deployment, model, or region. Never assume all keys share one bucket or that every model has identical quotas.

### Distinguishing Per-Input and Per-Request Limits

A chunk may be below max tokens per input while the entire batch exceeds max tokens per request. Conversely, total batch tokens may be low while a single oversized chunk exceeds the model's input limit.

Therefore, check all of the following:

1. Token count of each individual chunk.
2. Number of chunks in the batch.
3. Estimated total tokens of the batch.
4. Payload size if the provider enforces byte limits.

If a chunk exceeds the single-input limit, split it again during document chunking or apply an evaluated long-input policy. Do not rely silently on auto-truncation when the end of a document may contain critical facts.

## 3. Count-Based vs. Token-Based Batching

Count-based batching is simple: pack up to N chunks into one request. It is easy to implement, but it cannot control total tokens when chunk lengths vary widely.

Example:

| Chunk | Estimated tokens |
|---|---:|
| A | 120 |
| B | 180 |
| C | 1,800 |
| D | 2,100 |
| E | 250 |

With a batch of these 5 chunks, the total is 4,450 tokens. Another batch with the same 5-chunk count where each chunk is 2,000 tokens totals 10,000 tokens. Same batch size, vastly different provider load.

Token-based batching accumulates inputs until either a total token threshold or input count limit is reached. This is usually the better choice when chunk lengths fluctuate.

### Greedy Token Packing

A simple algorithm iterates sequentially through the chunk list, adding a chunk to the current batch if doing so does not exceed limits. If adding it would exceed a limit, close the current batch and open a new one.

~~~text
currentBatch = []
currentTokens = 0

for each chunk in inputOrder:
    tokens = estimateTokens(chunk)

    if tokens > maxTokensPerInput:
        sendToRechunkQueue(chunk)
        continue

    if currentBatch is not empty
       and (currentTokens + tokens > maxTokensPerBatch
            or currentBatch.size == maxInputsPerRequest):
        emit(currentBatch)
        currentBatch = []
        currentTokens = 0

    currentBatch.add(chunk)
    currentTokens += tokens

if currentBatch is not empty:
    emit(currentBatch)
~~~

The algorithm must preserve the mapping between chunk ID and input position in the batch. Some APIs return results by index; some adapters map by order. Never rely on ordering if the provider contract does not guarantee it.

### Leaving a Safety Reserve in Thresholds

Do not set `maxTokensPerBatch` equal to the exact published limit. Your local token estimator may differ from the provider's tokenizer, metadata may be prepended to embedded text, and requests carry framing overhead.

A configuration formula:

\[
BatchTokenBudget = ProviderTokenLimit \times (1 - ReserveRatio)
\]

For example, with an 8,000-token limit and a 10% reserve, the batch budget is 7,200 tokens. The reserve ratio should be measured and tuned for your model, tokenizer, and formatting setup.

## 4. Batching in Spring AI

Spring AI provides `EmbeddingModel` to generate vectors for a string, a `Document`, or a list of texts. Its batch API allows sending multiple inputs in one abstraction call.

Example:

~~~java
List<float[]> vectors = embeddingModel.embed(
    List.of(
        "First chunk content",
        "Second chunk content",
        "Third chunk content"
    )
);
~~~

This is batching at the `EmbeddingModel` layer. The provider adapter still decides how requests are dispatched to the underlying API and must obey provider-specific limits.

For a list of `Document` objects, Spring AI provides an overload that explicitly accepts a `BatchingStrategy`:

~~~java
List<float[]> vectors = embeddingModel.embed(
    documents,
    EmbeddingOptions.EMPTY,
    embeddingBatchingStrategy
);
~~~

This overload splits `documents` into sub-batches according to the supplied strategy and returns vectors in an order matching the input list. Verify the API signature for your exact dependency version, as overloads and configuration options can change across releases.

Spring AI also provides `BatchingStrategy` to split a list of `Document` instances into sub-batches by token count. `TokenCountBatchingStrategy` is a built-in implementation. The strategy takes a list of `Document` objects and returns a list of smaller batches.

Configuration example:

~~~java
@Bean
BatchingStrategy embeddingBatchingStrategy() {
    return new TokenCountBatchingStrategy(
        EncodingType.CL100K_BASE,
        8191,
        0.10
    );
}
~~~

In this example, 8,191 is an illustrative limit for a model configuration compatible with that tokenizer; the 10% reserve creates safety headroom. Do not copy this limit blindly to another model. Pick `EncodingType` and `maxInputTokenCount` to match your actual model and provider.

If your `VectorStore` implementation supports `BatchingStrategy`, you can configure the strategy in its builder or expose it as a bean for Spring AI auto-configuration in your version:

~~~java
@Bean
VectorStore vectorStore(
        JdbcTemplate jdbcTemplate,
        EmbeddingModel embeddingModel,
        BatchingStrategy embeddingBatchingStrategy) {

    return PgVectorStore.builder(jdbcTemplate, embeddingModel)
        .batchingStrategy(embeddingBatchingStrategy)
        .build();
}
~~~

Specific builders and configuration options depend on the `VectorStore` implementation and Spring AI version. Check the documentation for your exact dependency version.

When calling `VectorStore.add(List<Document>)`, the vector store typically coordinates embedding and vector storage internally. If you call `EmbeddingModel` yourself and then pass `Document` instances without attached vectors into `VectorStore`, you can accidentally embed twice. Pick one clear path: either let `VectorStore` manage embedding with its batching strategy, or manage embedding yourself and write through an adapter that persists precomputed vectors.

### BatchingStrategy Must Preserve Ordering

Spring AI requires the strategy to preserve the order of input `Document` instances because returned embeddings are mapped back to documents by position. If you sort chunks by length to improve packing efficiency, keep the original index and restore the mapping before persisting vectors.

Never use list position as a durable identifier. Every chunk needs a stable ID and metadata containing document ID, chunk index, source version, and tenant scope.

## 5. Do Not Confuse Batch Size with Concurrency

Suppose you have 1,000 chunks, batch size 50, and concurrency 4:

- Expected number of batches: 20.
- Maximum concurrent requests: 4.
- One wave can process up to 4 batches.
- About 5 waves are needed if each batch takes similar time and has no retries.

Raising batch size from 50 to 100 cuts requests to about 10, but each request is larger and risks hitting token limits or taking longer to finish. Raising concurrency from 4 to 20 can raise throughput up to a point, yet can also breach RPM/TPM or trigger provider throttling.

| Change | Positive effect | Risk |
|---|---|---|
| Increase batch size | Fewer requests, lower per-request overhead | Oversized batches, timeouts, token caps |
| Increase concurrency | More parallel processing | 429s, queuing, connection pressure |
| Decrease batch size | Smaller payload per request | More requests, higher RPM |
| Decrease concurrency | Less concurrent pressure | Throughput may drop |
| Increase retries | Can recover transient errors | Retry storms, higher cost and latency |

Benchmark these variables independently first, then inspect how they interact.

## 6. Calculate Throughput Before Setting Concurrency

A simple estimate uses Little's Law:

\[
Concurrency \approx Throughput \times AverageLatency
\]

If the target is 2 requests/second and average latency is 0.8 seconds, needed concurrency is around 1.6 requests; an initial setting of 2 or 3 provides headroom.

If each request carries 40,000 tokens and the target is 2 requests/second, the token rate is 80,000 tokens/second, or 4.8 million tokens/minute. If the TPM quota is far lower, that concurrency cannot be sustained.

Check both constraints simultaneously:

\[
RequestsPerSecond \leq \frac{RPM}{60}
\]

\[
TokensPerSecond \leq \frac{TPM}{60}
\]

If a batch averages B tokens:

\[
RequestRate \leq
\min\left(
\frac{RPM}{60},
\frac{TPM}{60 \times B}
\right)
\]

This is a theoretical ceiling. In practice, reserve capacity for other traffic, input length variance, retries, and shared quotas within the same project.

## 7. Rate-Limit Both Requests and Tokens

Providers typically enforce RPM and TPM independently. Using only a concurrency semaphore does not guarantee requests stay within per-minute quotas.

Before dispatching a batch, a scheduler should verify:

- Is a request permit available in the current window?
- Is there enough token budget for the estimated tokens?
- Is a concurrency slot available?
- Does the job deadline allow waiting?
- Has the current tenant exceeded its internal quota?

Token buckets provide a useful model. A bucket has a capacity and a refill rate. Each request consumes one request permit; each batch consumes its estimated token permits. When permits are insufficient, the scheduler waits until the bucket refills.

You can maintain two buckets:

1. Request bucket: caps requests per time interval.
2. Token bucket: caps total tokens dispatched.

Note that providers may use fixed windows, sliding windows, or custom quota algorithms. Application-side token buckets are an approximation for pacing; they do not replace handling actual quota responses from the provider.

### Token Estimation

Pre-request token counts are only estimates. Record actual usage from responses when returned by the provider. Compare estimates against actuals to calibrate your reserve factor.

If the provider does not return token usage for embeddings, rely on a matching tokenizer and application telemetry, clearly marking those figures as estimated usage.

## 8. Bounding Concurrency with a Bounded Executor

Do not spawn one `CompletableFuture` per chunk of an ingestion job and call `allOf` over millions of tasks. That retains too many objects, fills the heap, and balloons queues.

Use a bounded worker pool with an explicit queue capacity. When the queue is full, the producer must wait, slow down, or persist work to a durable queue.

Executor configuration example:

~~~java
@Bean
ThreadPoolTaskExecutor embeddingExecutor() {
    ThreadPoolTaskExecutor executor =
        new ThreadPoolTaskExecutor();

    executor.setCorePoolSize(4);
    executor.setMaxPoolSize(4);
    executor.setQueueCapacity(100);
    executor.setThreadNamePrefix("embedding-");
    executor.setRejectedExecutionHandler(
        new ThreadPoolExecutor.CallerRunsPolicy()
    );
    return executor;
}
~~~

Four workers and a queue capacity of 100 are illustrative values. Spring manages the lifecycle of `ThreadPoolTaskExecutor` when declared as a `@Bean`, so you do not need to call `initialize()` manually inside the `@Bean` method. `CallerRunsPolicy` applies backpressure by forcing the submitting thread to execute the task when the queue is full; for web request threads, weigh this carefully because request threads can be held for long durations. Large ingestion jobs should generally use dedicated workers and a durable queue.

Never let an executor create unbounded threads. Nor should you use an unbounded queue, which turns transient overload into ever-growing latency and memory consumption.

## 9. Bounded Queues and Backpressure

Backpressure paces producers to match consumer speed. When the embedding provider slows down or the rate limiter waits, ingestion should not keep loading chunks into heap memory.

Strategies include:

- Blocking the producer when the queue reaches capacity.
- Pausing reads from the upstream source.
- Writing batches to a durable queue or staging table.
- Throttling chunk generation speed.
- Prioritizing interactive requests over backfill jobs.
- Rejecting or deferring new jobs during overload.

Queues should be bounded by job count, batch count, estimated token count, or bytes. Bounding solely by item count can be insufficient because batch sizes vary.

Monitor queue age, not just queue depth. A queue of 20 batches where the oldest batch has waited 30 minutes may already signal an ingestion SLA breach.

## 10. Handling HTTP 429 and Retry-After

HTTP 429 usually signals rate limiting or temporary quota exhaustion. Responses may include `Retry-After` or quota/reset headers depending on the provider.

When receiving 429:

1. Read `Retry-After` if present.
2. Pause requests belonging to the matching quota scope.
3. Do not immediately resend the entire batch backlog.
4. Use exponential backoff with jitter when no specific retry delay is provided.
5. Cap retry attempts and total wait time.
6. Record metrics and log reason codes.
7. If a long-term quota is exhausted, move the job to a delayed state instead of retrying continuously.

Exponential backoff:

\[
Delay_n = \min(Delay_{max}, Delay_{base} \times 2^n)
\]

Full jitter:

\[
Wait_n = Random(0, Delay_n)
\]

Jitter prevents many workers from retrying in lockstep at the exact same instant.

If the provider returns `Retry-After`, honor that value; you may add a small positive jitter after the suggested time to avoid thundering-herd effects. Never retry earlier than the provider requests.

Per HTTP specifications, `Retry-After` may be specified as delay seconds or an HTTP-date. Clients must parse both formats properly, account reasonably for clock skew, and enforce job deadlines. If the header is malformed, log the anomalous response and fall back to policy-defined backoff with jitter.

## 11. Classifying Errors Before Retrying

Not every error is recoverable through retries.

| Error | Recommended action |
|---|---|
| 429 rate limit | Wait for `Retry-After` or back off |
| Transient 5xx | Limited retries with backoff |
| Network timeout | Retry if the operation is safe and deadline remains |
| Connection reset | Limited retries |
| 400 invalid input | Do not retry as-is; inspect input |
| Input too long | Rechunk or handle per policy |
| 401/403 | Stop and fix credentials/permissions |
| Monthly quota exhausted | Pause job, alert, or switch quota per procedure |
| Model unavailable | Fall back only to compatible, approved models |
| Vector store error on upsert | Retry with idempotency and checkpoints |

Retrying the same malformed request only adds load and cost. Classify errors at the adapter/provider layer and route business/data errors to a dead-letter queue or actionable state.

## 12. Avoiding Retry Storms and Load Amplification

Suppose 20 workers receive 429 simultaneously and all retry after exactly 1 second. The provider gets hammered again and returns more 429s. That is a retry storm.

Mitigations:

- Centralized rate limiter per quota scope.
- Shared cooldown when any worker receives a throttling signal.
- Exponential backoff with jitter.
- Cap on max attempts.
- Circuit breaker on sustained errors.
- Bulkhead so embeddings do not exhaust interactive request threads.
- Overall job deadline.
- Retry budget so retries never dominate total traffic.

Do not stack multiple retry layers without multiplying worst-case calls. For instance, 3 HTTP client retries × 3 service retries × 3 job-runner retries can produce up to 27 attempts for a single batch.

Record retry attempts and causes so actual cost is accurately accounted for.

## 13. Splitting Batches on Size or Input Errors

A batch can fail because total tokens exceed limits, input count exceeds limits, or a single input is invalid.

Handling depends on the failure mode:

- If the batch total is too large: split the batch into two smaller halves.
- If a single input is too long: send that input alone to rechunking.
- If a single input is malformed: quarantine the chunk rather than endlessly failing the whole document.
- If the provider fails the entire batch: do not assume any items succeeded.
- If the provider supports partial results: use index/result metadata to identify which items succeeded.

Recursive splitting can be used for size errors:

~~~text
embedBatch(batch):
    result = callProvider(batch)
    if result succeeds:
        persistAll(result)
        return

    if error is payload_or_batch_too_large and batch.size > 1:
        left, right = split(batch)
        embedBatch(left)
        embedBatch(right)
        return

    if error is one_invalid_input:
        isolateOrRechunk(batch)
        return

    classifyAndRetryOrFail(batch, error)
~~~

Do not split batches for every 429 error. Splitting batches increases request count and can exhaust RPM even faster. On 429, slow down and wait for quota recovery first; only shrink batches if evidence indicates per-request token limits or oversized batches caused the throttling.

## 14. Guaranteeing Accurate Chunk-to-Vector Mapping

Embedding outputs must match the exact chunk they came from. Order mismatches can store document A's vector under document B's ID, creating hard-to-detect retrieval bugs.

Every input should carry metadata:

| Field | Purpose |
|---|---|
| `chunkId` | Stable chunk identifier |
| `documentId` | Source document |
| `tenantId` | Verified tenant scope |
| `chunkIndex` | Position within document |
| `sourceVersion` | Content version |
| `embeddingModel` | Model that produced the vector |
| `embeddingVersion` | Pipeline/model version |
| `contentHash` | Detect content changes |
| `batchId` | Track processing run |

Never use batch index as a permanent ID. If the provider returns indices, validate they are in bounds, unique, and map back to the right inputs.

Before upserting, verify that vector count matches successful input count and dimensions match the index schema. If counts mismatch, quarantine the batch instead of partially saving based on guessed ordering.

## 15. Idempotency and Checkpoints for Resumable Ingestion

An ingestion job may stop mid-way between calling embeddings and writing vectors. Upon restart, the application must know which chunks are already done.

One pattern:

1. Derive a stable chunk ID from document ID, source version, and chunk position or content hash.
2. Track chunk states: `PENDING`, `EMBEDDING`, `EMBEDDED`, `INDEXED`, `FAILED`.
3. Record `batchId` and attempt count.
4. Mark `INDEXED` only after the vector store confirms upsert success.
5. On restart, fetch only chunks not yet `INDEXED` or requiring reprocessing by version.
6. Upsert using stable IDs so reruns do not create duplicates.

Never mark a chunk complete as soon as the embedding provider returns vectors before the vectors are persisted. Conversely, if upsert succeeds and the app crashes before checkpointing, idempotent upserts make reruns safe.

### Separating Embedding and Indexing States

Successful embedding does not mean the vector is already indexed. Distinguish:

- `EMBEDDED`: vector generated and optionally staged.
- `INDEXED`: vector upserted into the vector store.
- `VERIFIED`: verification query confirms the vector is readable with expected metadata/version.

Separating states helps isolate failures between the provider and the vector database.

## 16. Partial Failures and Dead-Letter Queues

A large job may span thousands of batches; a few failed batches should not force reprocessing the entire corpus.

Track status per batch and chunk. Once retries are exhausted:

- Move the batch to a dead-letter queue.
- Record error category and provider request ID if available.
- Store affected chunk IDs.
- Store attempt count and last failure timestamp.
- Support selective reprocessing after remediation.
- Alert if failure rate crosses a threshold.

Do not store raw document content or access tokens in dead-letter payloads unnecessarily. Payloads should reference the ACL-protected source data.

If a batch mixes multiple tenants, be extra cautious: never let one tenant's failure or retry leak another tenant's payload into logs or unsegregated queues. For multi-tenant workloads, batching within a single tenant scope or equivalent isolation policy is usually preferable.

## 17. Per-Tenant Fairness and Quotas

In systems sharing a provider key, one tenant can submit a huge backfill and consume the entire quota, slowing down other tenants' requests.

Fairness mechanisms include:

- Per-tenant queues.
- Per-tenant rate caps.
- Weighted fair scheduling.
- Reserved capacity for interactive queries.
- Caps on concurrent running backfill jobs.
- A global provider limiter sitting above per-tenant limiters.

One architecture:

~~~mermaid
flowchart TD
    A["Tenant A queue"] --> D["Fair scheduler"]
    B["Tenant B queue"] --> D
    C["Tenant C queue"] --> D
    D --> E["Global RPM + TPM limiter"]
    E --> F["Concurrency bulkhead"]
    F --> G["Embedding provider"]
    G --> H["VectorStore upsert"]
~~~

Per-tenant limiters do not replace a global limiter. If each tenant gets 100 RPM and there are 10 tenants, combined traffic can reach 1,000 RPM even if the project quota is only 300 RPM.

For tenants on different service tiers, weights can be applied while still enforcing a global cap and reserved capacity. Ensure small tenants do not starve when large tenants have continuous backlogs.

## 18. Isolating Ingestion Backfill from Interactive Requests

Ingestion embeddings can usually run in the background; query embeddings for interactive requests demand low latency.

If both workloads share one executor and limiter, a re-index wave can consume all capacity and stall live search.

Separate:

- Interactive query embedding pool.
- Document ingestion/backfill pool.
- Re-index/migration pool.
- Retry/dead-letter recovery pool.

Pools may share a provider quota, but they need a coordinated scheduler to allocate budget. Reserve a slice of RPM/TPM for interactive traffic while backfill uses the remainder.

When quota nears exhaustion, throttle or pause backfill before degrading live user requests.

## 19. Adaptive Concurrency and Batch Tuning

A fixed concurrency setting may not remain optimal as provider latency, quotas, and chunk lengths change.

You can gradually raise concurrency when:

- 429 rate is low.
- p95 latency is stable.
- Queue age is within SLA.
- Token budget has headroom.
- Error rate is low.

Cut concurrency faster when:

- 429s spike.
- p95 latency crosses thresholds.
- The provider returns long `Retry-After` delays.
- Timeouts or 5xx errors climb.
- Queue age rises steadily.

A simple strategy is additive increase / multiplicative decrease: increment slightly after a stable interval, and cut proportionally upon overload signals. This is a feedback controller, not a replacement for provider rate limiters.

Batch sizes should also adapt to token distributions. If chunks become longer after changing a splitter, count-based batch size should shrink or token packing parameters must be updated.

Never automatically increase concurrency solely because application CPU is idle; the bottleneck may be the provider's quota.

## 20. Controlled Ingestion Pipeline Architecture

A general pipeline:

~~~mermaid
flowchart TD
    A["Read source"] --> B["Parse and chunk"]
    B --> C["Validate content and metadata"]
    C --> D["Estimate token count"]
    D --> E["Token-aware batch builder"]
    E --> F["Bounded queue"]
    F --> G["Request + token rate limiter"]
    G --> H["Concurrency bulkhead"]
    H --> I["EmbeddingModel"]
    I --> J{"Vector count and dimensions valid?"}
    J -->|No| K["Quarantine batch"]
    J -->|Yes| L["Idempotent vector upsert"]
    L --> M["Checkpoint INDEXED"]
    K --> N["Retry / rechunk / dead-letter"]
~~~

Each stage should have its own state and metrics. When errors happen, you can tell whether they came from the parser, tokenizer, scheduler, provider, or vector store.

### Operational Rules

- Validate tenant and metadata before enqueueing.
- Drop empty or invalid chunks.
- Estimate tokens using an appropriate tokenizer.
- Keep oversized chunks out of regular batches.
- Use bounded queues.
- Wait for both request and token permits.
- Call the provider with timeouts.
- Retry according to error classification.
- Verify vector counts and dimensions.
- Upsert with stable IDs.
- Checkpoint only after persistence succeeds.

## 21. Application-Layer Batch Orchestration Service Example

The example below illustrates composing application-defined abstractions. It is not a built-in service provided by Spring AI.

~~~java
public record EmbeddingWorkItem(
    String chunkId,
    String tenantId,
    String text,
    int estimatedTokens
) {}

public interface EmbeddingQuota {
    void acquire(int estimatedTokens, Duration deadline);
}

public interface EmbeddingGateway {
    List<float[]> embed(List<String> texts);
}

public interface VectorWriter {
    void upsert(
        String tenantId,
        List<EmbeddingWorkItem> items,
        List<float[]> vectors
    );
}
~~~

A worker processing a batch:

~~~java
public void processBatch(
        List<EmbeddingWorkItem> batch,
        int expectedDimensions) {
    if (batch.isEmpty()) {
        return;
    }

    String tenantId = batch.get(0).tenantId();
    if (batch.stream().anyMatch(item ->
            !tenantId.equals(item.tenantId()))) {
        throw new IllegalArgumentException(
            "A batch must contain one tenant scope"
        );
    }

    int estimatedTokens = batch.stream()
        .mapToInt(EmbeddingWorkItem::estimatedTokens)
        .sum();

    quota.acquire(estimatedTokens, Duration.ofSeconds(30));

    List<String> texts = batch.stream()
        .map(EmbeddingWorkItem::text)
        .toList();

    List<float[]> vectors = embeddingGateway.embed(texts);

    if (vectors.size() != batch.size()) {
        throw new IllegalStateException(
            "Embedding result count does not match input count"
        );
    }

    if (vectors.stream().anyMatch(vector ->
            vector.length != expectedDimensions)) {
        throw new IllegalStateException(
            "Embedding dimensions do not match index schema"
        );
    }

    vectorWriter.upsert(
        tenantId,
        batch,
        vectors
    );
}
~~~

The example uses `expectedDimensions` obtained from a verified schema/index configuration. Batches are scoped to a single tenant so scopes never mix. Production implementations must also verify vector ordering relative to inputs, enforce deadlines, handle retries, and record checkpoints.

### Do Not Hold Concurrency Slots While Waiting Unnecessarily

If `quota.acquire` waits for a long time, avoid tying up concurrency workers when the scheduler can hold the batch before acquiring a worker slot. Better yet, have the scheduler dispatch a batch only when both a token permit and a concurrency slot are available. This prevents thread pools from filling up with tasks merely sleeping on quotas.

## 22. Timeouts, Deadlines, and Cancellation

A single HTTP request timeout differs from a job-wide deadline.

- Connect timeout: maximum time to establish a connection.
- Read/response timeout: time waiting for the provider to return a response.
- Per-attempt timeout: limit for each invocation attempt.
- Job deadline: overall time budget for the batch or ingestion task.
- Cancellation: halting work that is no longer needed.

If each attempt times out at 30 seconds and retries 5 times, a job can drag on for several minutes plus backoff. Compute total elapsed time and stop retrying once the deadline expires.

When a job is cancelled, stop enqueueing new batches. In-flight provider requests may not abort immediately; mark state accordingly and ensure late results never overwrite newer versions.

## 23. Controlling Dimensions and Model Versions

Vector stores typically require every vector in a collection to share the same dimensions. When changing embedding models or dimensions, you cannot mix new and old vectors arbitrarily.

Record in metadata or index configuration:

- Embedding model ID and revision.
- Dimensions.
- Normalization policy.
- Tokenizer/encoding.
- Chunker version.
- Source version.
- Index schema version.

When switching models, plan for re-embedding and migration. You can build a new collection/index, ingest data, verify recall, and then switch aliases or routing. Never write vectors of different dimensions into the same index unless the backend explicitly supports it.

Batch embeddings must stay consistent by model version. If a batch retries after model configuration changed, do not write vectors from the new model into an index holding old vectors without version tracking.

## 24. Observability for Batching and Rate Limiting

You cannot tune effectively if you only know how long the ingestion job took overall. You need per-stage metrics.

| Metric | Meaning |
|---|---|
| `embedding_batch_size` | Inputs per batch |
| `embedding_batch_tokens` | Estimated tokens per batch |
| `embedding_requests_total` | Total embedding requests |
| `embedding_tokens_total` | Total tokens sent/estimated |
| `embedding_success_total` | Successful batches |
| `embedding_failures_total` | Failed batches by error category |
| `embedding_retries_total` | Retry count |
| `embedding_rate_limit_total` | Count of 429 responses |
| `embedding_concurrency` | In-flight requests |
| `embedding_queue_depth` | Waiting batches |
| `embedding_queue_age` | Oldest waiting batch age or percentile |
| `embedding_latency` | Per-request latency |
| `embedding_throughput` | Chunks or tokens processed per second |
| `vector_upsert_latency` | Vector persistence duration |
| `ingestion_checkpoint_lag` | Gap between source and indexed state |

Track p50, p95, and p99 latency. Record estimated and actual tokens when the provider returns usage. Monitor 429s by provider/model/quota scope while avoiding high-cardinality tenant ID labels in metrics.

### Logs and Traces

Each batch should carry batch ID, job ID, provider request ID, model version, input count, token estimate, attempt number, and outcome. Emit trace spans for tokenization, queue wait, rate limiter wait, provider calls, and vector upserts.

Do not log full chunk text in default metrics or logs. When content debugging is needed, use controlled access workflows and redaction.

## 25. Optimizing Cost and Throughput

Batching generally lowers fixed per-request overhead and takes advantage of provider batch endpoints. However, do not assume token pricing is cheaper just because multiple inputs share one request. Token pricing depends on your provider contract.

An estimation formula:

\[
TotalCost =
EmbeddingInputTokens \times UnitPrice
+ RetryCost
+ ComputeCost
+ VectorStoreWriteCost
\]

Batching reduces request overhead, yet retrying a whole large batch when only one input failed can raise repeat token costs. Making batches too small increases RPM and request overhead.

Track:

- Cost per million tokens.
- Cost per thousand indexed chunks.
- Retry token ratio.
- Batch utilization: actual tokens / batch budget.
- Embedding throughput.
- Re-embedding cost after model/chunker updates.
- Cost from duplicate chunks or repeated ingestion.

Very low batch utilization can indicate an undersized batch cap or highly variable chunk lengths. Very high utilization can increase errors from estimation drift or provider overhead.

## 26. Batch and Quota Calculation Example

Assume a hypothetical provider configuration:

- RPM: 120 requests/minute.
- TPM: 600,000 tokens/minute.
- Max inputs/request: 128.
- Max tokens/request: 8,000.
- Max tokens/input: 2,000.
- Batch reserve: 10%.

Batch token budget:

\[
8,000 \times (1 - 0.10) = 7,200
\]

Suppose chunks average 300 tokens and max inputs is 128. The token budget allows roughly 24 chunks (7,200 / 300), which is tighter than the 128-input cap. The batch builder should close batches near 7,200 tokens, or around 24 inputs in this scenario.

If each batch averages 7,000 tokens, theoretical TPM allows:

\[
600,000 / 7,000 \approx 85.7
\]

That translates to about 85 batches/minute under the token budget, which is below the 120 RPM limit. Token quota is the bottleneck. If chunks average only 100 tokens and a batch holds 72 inputs, tokens still sit near 7,200; maximum requests under TPM remain around 83/minute.

These numbers are illustrative only. Providers may enforce additional concurrency caps, burst limits, model-specific caps, or shared quotas across other services. Always reserve quota headroom for non-ingestion traffic.

## 27. Hands-On Exercise: Stable Ingestion Under Rate Limits

Create a dataset of at least 10,000 chunks of varying lengths. Use an appropriate embedding model and `VectorStore` in a test environment.

1. Record the model's tokens/input, inputs/request, RPM, and TPM limits.
2. Build a token estimator aligned with the tokenizer.
3. Configure `TokenCountBatchingStrategy` or a custom batch builder.
4. Preserve the mapping between chunk ID and input index.
5. Create a bounded executor and a capacity-limited queue.
6. Add a request bucket and a token bucket.
7. Add a concurrency bulkhead.
8. Simulate HTTP 429 responses with `Retry-After`.
9. Verify exponential backoff and jitter.
10. Simulate 5xx errors, timeouts, oversized inputs, and 400 invalid inputs.
11. Split batches on size errors; rechunk oversized inputs.
12. Persist checkpoints by chunk and batch.
13. Stop the job mid-run and restart it; confirm no duplicate vectors are created.
14. Run two tenants ingesting concurrently; verify fairness.
15. Measure throughput, queue age, p95 latency, retry ratio, and cost.
16. Adjust concurrency up and down systematically to locate the saturation point.
17. Compare count-based batching against token-based batching.
18. Verify vector count, dimensions, and metadata before marking `INDEXED`.

The exercise succeeds when ingestion keeps progressing under quota, avoids retry storms, preserves chunk-to-vector mappings, avoids unbounded queue growth, and resumes safely after worker or application restarts.

## 28. Common Failures

| Symptom | Cause | Fix |
|---|---|---|
| 429 despite low concurrency | RPM/TPM still exceeded | Rate-limit both requests and tokens |
| 400 due to input too long | Individual chunk max tokens unchecked | Rechunk and validate |
| Same-count batches succeed sometimes and fail others | Variable chunk lengths | Switch to token-based batching |
| Continuous retries | Ignoring `Retry-After` or missing jitter | Shared cooldown and backoff |
| Heap grows during large ingestion | Spawning tasks for entire corpus | Bounded queues and producer backpressure |
| Vector attached to wrong chunk | Lost ordering or mapping | Stable chunk IDs and index mapping |
| Reruns create duplicates | Non-idempotent upsert / missing checkpoints | Stable IDs and post-upsert checkpoints |
| One tenant delays another | No fairness controls | Per-tenant queues/weights and global cap |
| Search slows down during re-index | Backfill exhausts quota | Separate interactive/backfill capacity |
| Retries waste many tokens | Retrying huge batches wholesale | Classify errors and retry only needed sub-batches |
| Inconsistent vector dimensions | Embedding model changed without migration | Version indexes and re-embed |
| Small queue yet long batch waits | Too few workers or overly tight limiter | Monitor queue age and throughput |

## 29. Pre-Release Checklist

- [ ] Input token, tokens/request, inputs/request, RPM, and TPM limits are identified.
- [ ] Batch builder checks both per-input tokens and total batch tokens.
- [ ] Token estimator matches the model and includes a safety reserve ratio.
- [ ] Batches preserve exact `Document`/chunk/vector mapping.
- [ ] Checked whether the `VectorStore` implementation uses `BatchingStrategy`.
- [ ] Verified no accidental double-embedding occurs when calling `VectorStore.add`.
- [ ] Concurrency is explicitly bounded.
- [ ] Executors and queues have finite capacity.
- [ ] Backpressure activates when consumers fall behind.
- [ ] Both request rate limiter and token rate limiter are in place.
- [ ] Quota scope is mapped by provider/project/model/credential.
- [ ] 429 responses honor `Retry-After` and apply jitter.
- [ ] 5xx/timeout retries are capped and bound by deadlines.
- [ ] 400/401/403 errors are classified and not retried verbatim.
- [ ] Circuit breaker or shared cooldown protects overloaded providers.
- [ ] Stacked retry layers cannot multiply calls uncontrollably.
- [ ] Partial failures are isolated per batch/chunk.
- [ ] Dead-letter queue and reprocessing flow exist.
- [ ] Stable chunk IDs and idempotent upserts are used.
- [ ] Checkpoints complete only after vectors are stored.
- [ ] Tenant scope is preserved across queues and data paths.
- [ ] Per-tenant fairness and reserved interactive capacity are configured.
- [ ] Cancellation, restarts, and retries have been tested.
- [ ] Metrics track batch size, tokens, 429s, retries, concurrency, queue age, and latency.
- [ ] Cost accounting includes retries, re-embeddings, and vector writes.
- [ ] Vector dimensions and model versions are controlled.

Batching decides how much content each request carries; concurrency decides how many requests run at once; rate limiters pace dispatch against quotas; backpressure slows producers when consumers fall behind. In **SPRING_AI_RAG**, combine token-aware batching, bounded queues and concurrency, dual RPM and TPM pacing, jittered retries, and idempotent checkpoints. Coordinating these layers keeps ingestion throughput high while remaining stable across large corpora, changing quotas, and transient provider overload.

## 30. References

- Spring AI Reference — Embeddings Model API: https://docs.spring.io/spring-ai/reference/api/embeddings.html
- Spring AI Reference — Vector Databases, Batching Strategy: https://docs.spring.io/spring-ai/reference/api/vectordbs.html
- Spring AI API — TokenCountBatchingStrategy: https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/embedding/TokenCountBatchingStrategy.html
- Spring AI API — BatchingStrategy: https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/embedding/BatchingStrategy.html
- Resilience4j Documentation — RateLimiter: https://resilience4j.readme.io/docs/ratelimiter
- Resilience4j Documentation — Bulkhead: https://resilience4j.readme.io/docs/bulkhead
