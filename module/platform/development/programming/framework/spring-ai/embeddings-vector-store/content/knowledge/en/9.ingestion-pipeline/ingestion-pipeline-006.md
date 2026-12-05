# Balancing Per-Document Token Limits with Total Batch Tokens

When ingesting multiple `Document` instances into a vector store, the application must balance two distinct limits: **the token count of each individual input** and **the total tokens across all inputs in a single embedding request**. A chunk may be valid on its own yet push an entire batch over the limit when combined with other chunks. Conversely, a batch with low total tokens can still fail if one individual input is too long or if the number of inputs exceeds the provider's limit.

With Spring AI, `EmbeddingModel` accepts a string or list of strings to generate vectors; `VectorStore.add(List<Document>)` typically coordinates the embedding model and persists the documents to the vector store. Consequently, the pipeline must control chunk size first, then pack chunks into batches according to the model/provider's token budget and request limits. These two steps are related yet solve different problems.

## 1. Distinguishing Per-Input Limits from Batch Limits

An embedding request can be constrained by several types of limits simultaneously:

| Limit | Scope | Question to Answer |
|---|---|---|
| Max tokens per input | One string or one chunk | Is a single `Document` too long for the model to process? |
| Max total tokens per request | All inputs in the same request | Do the total tokens across chunks in the batch exceed the limit? |
| Max inputs per request | Number of texts in the batch | Does the batch have too many documents even if tokens are low? |
| Payload size | Entire HTTP body | Does the JSON/request exceed transport limits? |
| Request/token rate limit | Per time window | Is the application sending too many requests or tokens per minute? |
| Concurrency limit | Concurrent in-flight requests | Are too many workers calling the provider simultaneously? |

These limits do not substitute for one another. Reducing the input count does not guarantee total tokens are valid; reducing total tokens does not guarantee every individual input is valid. Per-minute rate limits and per-request total-token limits are two separate mechanisms.

For example, suppose an illustrative model configuration has:

- Maximum 4,000 tokens per input.
- Maximum 6,000 total tokens across inputs in one request.
- Maximum 16 inputs in one request.

A 4,500-token chunk violates the per-input limit even as the sole input. Two chunks of 3,500 tokens each are individually valid, yet their combined 7,000 tokens exceed the request limit. Seventeen very short chunks can exceed the input-count limit even with low total tokens.

These numbers are for illustration only. Actual limits depend on the model, provider, API version, and adapter configuration, and can change over time. Consult your model's documentation and configure limits in your application settings.

## 2. Chunk Size and Batch Size Solve Different Problems

**Chunk size** determines how much content sits inside a single embedded `Document`. It affects context, vector focus, retrieval quality, and the per-input token limit.

**Batch size** determines how many `Document` instances are sent in a single embedding call. It affects total tokens per request, inputs per request, network overhead, memory, and throughput.

```mermaid
flowchart TD
    A[Source document] --> B[Chunking]
    B --> C1[Chunk 1: 1,800 tokens]
    B --> C2[Chunk 2: 2,100 tokens]
    B --> C3[Chunk 3: 1,700 tokens]
    B --> C4[Chunk 4: 1,200 tokens]
    C1 --> D[Batch planner]
    C2 --> D
    C3 --> D
    C4 --> D
    D --> E[Batch 1: 5,600 tokens]
    D --> F[Batch 2: 1,200 tokens]
    E --> G[EmbeddingModel]
    F --> G
    G --> H[VectorStore]
```

Never concatenate multiple chunks into one giant string just to reach a batch size. Each chunk must remain a separate input to receive its own vector and preserve its metadata, ID, and source citations. Batching simply groups multiple inputs into the same request or processing run.

A long document is typically split into multiple chunks first. Afterward, a batch planner packs chunks within the total budget. Do not enlarge chunk size just to reduce request counts if doing so mixes multiple topics into one vector or exceeds per-input limits.

## 3. Determining a Safe Token Budget

Before packing batches, determine effective limits for the application. Let:

- `L_i`: token limit of a single input.
- `L_b`: total token limit of a single request.
- `L_n`: maximum number of inputs in a single request.
- `r`: reserve percentage to avoid hitting hard limits.

Effective budgets can be defined as:

\[
 B_i = \lfloor L_i \times (1-r) \rfloor
\]

\[
 B_b = \lfloor L_b \times (1-r) \rfloor
\]

For instance, using a 10% reserve means the application packs only up to 90% of the provider limit. The reserve ratio should be adjusted based on tokenizer accuracy, how the provider counts tokens, and any extra elements the adapter might send. There is no single fixed ratio valid for every model.

If the provider enforces an input-count limit, set `B_n = L_n` or lower for operational headroom. If payload size limits also matter, monitor request byte sizes in addition to token counts.

Tokens must be counted using a tokenizer matching the embedding model in use. Estimating by character count can drift significantly, especially with accented Vietnamese text, source code, URLs, tables, JSON, and multilingual content. If no compatible tokenizer is available yet, use a conservative estimate for planning batches and monitor provider errors; never treat such an estimate as an exact token count.

## 4. Counting Tokens at the Right Stage

For each chunk, count the tokens of the exact content that will be sent to the embedding model. If the application normalizes or prepends prefixes to text before embedding, the counter must include those additions. If the provider or adapter prepends internal instructions/prefixes, verify how the integration counts tokens.

A small abstraction separates token-counting logic from the packing algorithm:

```java
@FunctionalInterface
public interface TokenCounter {
    int countTokens(String text);
}
```

Implement `TokenCounter` using a tokenizer compatible with the model. Do not reuse a tokenizer from another chat model without confirming both models share the same token encoding.

Counting principles:

- Count after content has been normalized and chunking is complete.
- Do not count tokens for the entire document and divide evenly by chunk count; each chunk varies in length.
- Do not add up character counts or word counts and treat them as token counts.
- Cache counts keyed by content hash and tokenizer version if the same chunk is processed repeatedly.
- Record the tokenizer/model version in ingestion configuration so results are reproducible.

## 5. Packing Batches by Total Tokens and Input Count

A simple, controllable algorithm iterates over chunks in order, accumulates tokens in the current batch, and closes the batch before adding the next input if any limit would be exceeded. The algorithm must separately check whether a single chunk exceeds the limit on its own.

Example configuration and data types:

```java
public record EmbeddingBatchLimits(
    int maxTokensPerInput,
    int maxTokensPerBatch,
    int maxInputsPerBatch
) {
    public EmbeddingBatchLimits {
        if (maxTokensPerInput <= 0
                || maxTokensPerBatch <= 0
                || maxInputsPerBatch <= 0) {
            throw new IllegalArgumentException("Batch limits must be positive");
        }
    }
}

public record DocumentBatch(List<Document> documents, int totalTokens) {
    public DocumentBatch {
        documents = List.copyOf(documents);
    }
}
```

Batch planner:

```java
import java.util.ArrayList;
import java.util.List;

import org.springframework.ai.document.Document;

public class EmbeddingBatchPlanner {

    private final TokenCounter tokenCounter;
    private final EmbeddingBatchLimits limits;

    public EmbeddingBatchPlanner(
            TokenCounter tokenCounter,
            EmbeddingBatchLimits limits) {
        this.tokenCounter = tokenCounter;
        this.limits = limits;
    }

    public List<DocumentBatch> plan(List<Document> chunks) {
        List<DocumentBatch> batches = new ArrayList<>();
        List<Document> current = new ArrayList<>();
        int currentTokens = 0;

        for (Document chunk : chunks) {
            String text = chunk.getText();
            if (text == null || text.isBlank()) {
                throw new IllegalArgumentException(
                    "Empty chunk: " + chunk.getId()
                );
            }

            int tokens = tokenCounter.countTokens(text);
            if (tokens <= 0) {
                throw new IllegalArgumentException(
                    "Invalid token count for chunk: " + chunk.getId()
                );
            }
            if (tokens > limits.maxTokensPerInput()
                    || tokens > limits.maxTokensPerBatch()) {
                throw new OversizedChunkException(chunk.getId(), tokens);
            }

            boolean inputLimitReached =
                current.size() >= limits.maxInputsPerBatch();
            boolean tokenBudgetExceeded =
                currentTokens + tokens > limits.maxTokensPerBatch();

            if (!current.isEmpty()
                    && (inputLimitReached || tokenBudgetExceeded)) {
                batches.add(new DocumentBatch(current, currentTokens));
                current = new ArrayList<>();
                currentTokens = 0;
            }

            current.add(chunk);
            currentTokens += tokens;
        }

        if (!current.isEmpty()) {
            batches.add(new DocumentBatch(current, currentTokens));
        }

        return List.copyOf(batches);
    }

    public static class OversizedChunkException extends RuntimeException {
        public OversizedChunkException(String chunkId, int tokenCount) {
            super("Chunk " + chunkId + " exceeds embedding limits: " + tokenCount);
        }
    }
}
```

This example assumes `Document`, `TokenCounter`, `EmbeddingBatchLimits`, and `DocumentBatch` reside in appropriate packages. The code preserves the `Document` objects, keeping metadata and IDs attached to chunks throughout packing. An oversized chunk raises a dedicated exception so the pipeline can split it further or route it to a manual handling queue.

The algorithm above packs batches in input order. It does not reorder chunks to fill every remaining token gap; preserving order simplifies logging, retries, and batch reconciliation. For pipelines requiring advanced bin-packing optimization, another strategy may be used provided chunk ID mappings and metadata relationships remain intact.

## 6. Example: Calculating Batches by Token Count

Suppose effective limits are configured as follows:

| Parameter | Value |
|---|---:|
| Max tokens per input | 4,000 |
| Max total tokens per batch | 6,000 |
| Max inputs per batch | 16 |

Given an ordered list of chunks with token counts of 1,800, 2,100, 1,700, and 1,200:

| Chunk | Tokens | Total if Added to Current Batch | Decision |
|---|---:|---:|---|
| A | 1,800 | 1,800 | Add to batch 1 |
| B | 2,100 | 3,900 | Add to batch 1 |
| C | 1,700 | 5,600 | Add to batch 1 |
| D | 1,200 | 6,800 | Exceeds 6,000; close batch 1 and put D in batch 2 |

Result:

- Batch 1 contains A, B, and C with 5,600 tokens.
- Batch 2 contains D with 1,200 tokens.

If chunk D had 4,500 tokens, the planner must reject that chunk even when the current batch is empty, because the per-input limit is only 4,000. The application must split chunk D and run the planner again.

This example shows why you cannot simply set `batchSize = 16` and assume every batch is valid. For the exact same number of inputs, total tokens can vary dramatically because chunk lengths differ.

## 7. Handling Chunks That Exceed the Per-Input Limit

When a chunk exceeds the per-input token limit, handle it at the chunking step. Do not push the raw chunk into a batch and wait for the provider to reject it. Nor should you truncate the string by arbitrary character counts, which can slice mid-sentence, mid-table, or mid-structure.

Handling workflow:

1. Identify the oversized chunk ID and token count.
2. Inspect the current splitter and chunk size configuration.
3. Split the chunk along natural boundaries such as headings, paragraphs, sentences, or tables.
4. Preserve `sourceId`, `sourceVersion`, `tenantId`, and location metadata.
5. Generate new IDs for child chunks based on parent chunk, position, chunking version, and content hash.
6. Re-count tokens for each child chunk before feeding them into the batch planner.

If the content is an indivisible block that cannot be split without losing meaning, route it to an `OVERSIZED_INPUT` state for special handling, controlled summarization, or requesting another source format. Never silently truncate the tail, as important conditions or evidence can be lost.

Overlap between child chunks helps preserve boundary context, but also increases total tokens to embed. When tuning overlap, recalculate both individual chunk tokens and total batch tokens; do not look solely at chunk counts.

## 8. Calling EmbeddingModel or VectorStore by Planned Batch

If the application manages embedding itself, it can extract text per batch and call `EmbeddingModel`:

```java
for (DocumentBatch batch : planner.plan(chunks)) {
    List<String> texts = batch.documents().stream()
        .map(Document::getText)
        .toList();

    List<float[]> vectors = embeddingModel.embed(texts);

    // Save each vector with its corresponding Document ID and metadata
    vectorRepository.save(batch.documents(), vectors);
}
```

`vectorRepository` is an application-implemented storage class illustrating how each vector is paired with its document. When managing embeddings manually, ensure returned vector order matches input order or use an explicit ID mapping mechanism before saving.

If letting `VectorStore` manage both embedding and storage, call it batch by batch:

```java
for (DocumentBatch batch : planner.plan(chunks)) {
    vectorStore.add(batch.documents());
}
```

Vector store adapters may have an internal batching strategy. Batching at the application layer bounds workload size and tracks progress; it does not replace checking adapter/provider limits. Verify whether the adapter splits requests, limits input counts, or applies its own token batching to avoid conflicting configurations across two batching layers.

Never call `embeddingModel.embed(texts)` first and then `vectorStore.add(documents)` for the same content if the vector store generates embeddings automatically. Doing so embeds content twice, inflating token usage and cost.

## 9. Batching, Concurrency, and Rate Limits

Batch size controls input volume per request; concurrency controls how many requests run simultaneously. A valid batch can still be rejected by a provider if the application fires too many batches simultaneously or exceeds a per-minute token quota.

For example, if each batch has 5,500 tokens and 8 workers run concurrently, the system can send a huge volume of tokens in a short burst. Both worker count and dispatch rate must be throttled.

Operational principles:

- Start with low concurrency and moderate batches; measure latency, throughput, and error rates before scaling up.
- Use an executor with bounded worker count and bounded queue; never spawn a new thread per batch.
- Apply a requests-per-minute or tokens-per-minute rate limiter if the provider enforces corresponding quotas.
- Monitor queue wait time to spot batches waiting longer than processing capacity allows.
- Stop accepting new work or apply backpressure when queues fill up.
- Do not increase batch size and concurrency simultaneously without telemetry to isolate the effect of each change.

Smaller batches usually reduce blast radius when a request fails and are easier to retry, though they can add network overhead. Larger batches can increase throughput up to a point, yet easily hit total-token limits, raise processing time, and increase the data volume requiring retransmission on failure. Choose based on real measurements.

## 10. Root-Cause-Aware Retries and Error Handling

Not every error calls for shrinking the batch. Distinguish input-limit errors, request-limit errors, rate limits, and service errors:

| Error Type | Common Symptoms | Mitigation |
|---|---|---|
| Single input too long | Provider reports input exceeds token limit | Split that chunk further and recount |
| Batch total too large | Request rejected due to total tokens or payload size | Lower `maxTokensPerBatch`, split into smaller batches, and resend |
| Too many inputs | Provider reports input count exceeded | Lower `maxInputsPerBatch` |
| Rate limit | HTTP 429 or quota message | Backoff with jitter, slow dispatch rate or lower concurrency; no need to split chunks |
| Timeout or network error | No response received in time | Bounded retries; check whether the request may already have succeeded before resending |
| Auth/model error | Invalid API key, permissions, or model name | Fix configuration; do not keep retrying |
| Vector database error | Embedding succeeded but persistence failed | Retry storage if possible; avoid re-embedding when vectors are already safely held |

When a provider rejects a request as too large, you can split the batch in half and retry. If the error pinpoints a specific oversized input, rechunk that input instead of repeatedly splitting the whole batch. For 429s, use exponential backoff and jitter while adjusting the rate limit. Infinite retries worsen overload.

Persist state per batch and per chunk ID so you know which items succeeded. If a timeout occurs after the provider processed the request while the client missed the response, resending can incur duplicate charges. If embedding and vector storage are decoupled, temporarily staging vectors by ID before writing to the database avoids re-calling the model when only storage fails.

## 11. Monitoring Cost and Performance

Token count is the basis for estimating embedding cost, though billable token counts and pricing rules depend on the provider. Track metrics at both the batch and document levels:

| Metric | Purpose |
|---|---|
| `inputTokenCount` | Tokens per chunk to detect abnormal inputs |
| `batchTokenCount` | Total tokens sent in one request |
| `batchInputCount` | Document count in one batch |
| `batchUtilization` | Percentage of batch budget used |
| `oversizedChunkCount` | Count of chunks needing re-splitting or special handling |
| `provider429Count` | Number of rate-limit responses |
| `embeddingLatency` | Embedding call duration |
| `queueWaitTime` | Time a batch spends waiting for a worker |
| `embeddingCost` | Cost by model and processed token volume |

Batch token utilization can be calculated as:

\[
 U_b = \frac{\text{batchTokenCount}}{B_b} \times 100\%
\]

If utilization stays chronically low, batches may be split too small. If it hovers near 100% and limit errors occur, increase headroom or reduce the batch budget. However, never optimize utilization by merging chunks in ways that break semantic boundaries.

Do not log full document text or raw vectors just to measure tokens. Logging chunk ID, source ID, token count, batch ID, model, duration, and status suffices for most operational needs.

## 12. Testing Token Limits and the Batch Planner

The batch planner should be unit-tested independently with a mock `TokenCounter` to verify edge cases:

| Test Case | Expected Outcome |
|---|---|
| Input exactly equals per-input limit | Accepted if within effective budget |
| Input exceeds per-input limit | Flagged oversized and no batch created containing it |
| Total tokens exactly hit batch limit | Accepted |
| Adding an input exceeds batch token limit | Current batch closed and new batch started |
| Input count exactly hits limit | Accepted |
| Adding an input exceeds input count limit | Current batch closed and new batch started |
| Empty chunk | Blocked before calling embedding |
| Empty input list | Returns empty batch list |
| Re-running same data | Chunk order and ID mappings preserved |

Example testing logic with synthetic data:

```java
import java.util.List;
import java.util.Map;

import org.springframework.ai.document.Document;

TokenCounter counter = text -> Integer.parseInt(text);
EmbeddingBatchLimits limits = new EmbeddingBatchLimits(4_000, 6_000, 3);
EmbeddingBatchPlanner planner = new EmbeddingBatchPlanner(counter, limits);

List<Document> chunks = List.of(
    new Document("1800", Map.of("sourceId", "source-a")),
    new Document("2100", Map.of("sourceId", "source-a")),
    new Document("1700", Map.of("sourceId", "source-a")),
    new Document("1200", Map.of("sourceId", "source-a"))
);

List<DocumentBatch> batches = planner.plan(chunks);
// Expected: batch 1 has 3 inputs / 5,600 tokens; batch 2 has 1 input / 1,200 tokens.
```

`TokenCounter` in this test reads mock token counts from text content to verify the packing algorithm. Never use this counting approach in production. Real tests should include a model-compatible tokenizer and representative Vietnamese, English, source code, table, and JSON samples.

## 13. Common Pitfalls

| Symptom | Possible Cause | Mitigation |
|---|---|---|
| Single chunk succeeds but batch fails | Total batch tokens exceed limit | Pack by total tokens, not only input count |
| Low-token batch rejected | One input is too long or input count is too high | Validate per-input limits and input counts separately |
| Intermittent failures | Inaccurate token estimate or content modified after counting | Count after normalization using a compatible tokenizer |
| Rising cost on retries | Resending batches already processed by provider after client timeout | Track batch IDs, status, and received embedding results |
| Frequent 429 errors | Concurrency or dispatch rate exceeds quota | Apply rate limiting, backoff, and worker limits |
| Low throughput | Batches too small or too few workers | Measure latency and scale parameters one at a time |
| One large document repeatedly fails | Chunk size exceeds per-input limit | Split by structure and recount every chunk |
| Metadata misaligned after batching | Separating text list from Document list without keeping mapping | Preserve order or match vectors using explicit chunk IDs |

## 14. Key Takeaways

- Per-input token limits are distinct from total batch tokens and inputs per request.
- Chunk size governs the length of one `Document`; batch size governs how many inputs are sent together.
- Count tokens using a tokenizer matching the embedding model after content normalization.
- Pack batches using both total tokens and input count, leaving headroom for estimation error and provider changes.
- If a chunk is too long, split it further while preserving source metadata; never truncate content arbitrarily.
- Concurrency and rate limits must be controlled independently of batch size.
- Retry according to error cause, track state by batch/chunk ID, and avoid redundant re-embedding.
- Monitor per-input tokens, total batch tokens, latency, provider errors, and cost to tune configuration.

When per-document limits are properly balanced with the overall batch token budget, a Spring AI pipeline can ingest data more reliably, make efficient use of embedding requests, and control costs while preserving the boundaries and metadata of every chunk.
