# BatchingStrategy and TokenCountBatchingStrategy in Embedding Generation

Once documents have been read and split into smaller `Document` instances, the application must convert their content into embedding vectors. Sending thousands of documents in a single request can exceed the embedding provider's total token limit. Sending one document at a time creates many small requests, increases overhead, and fails to leverage the API's batch processing capabilities.

Spring AI addresses this step with `BatchingStrategy`. The strategy takes a list of `Document` instances and splits them into sub-groups for `EmbeddingModel` to process sequentially. `TokenCountBatchingStrategy` is the built-in implementation, grouping documents according to an estimated token budget. Spring AI-supported vector stores use this strategy by default when calling `VectorStore.add(...)`.

In the `SPRING_AI_EMBEDDINGS_VECTOR_STORE` module, it is important to understand batching at the embedding layer to avoid confusing it with document chunking, requests-per-minute rate limits, or parallel processing. Batching controls the size of each document batch sent to the embedding model; it is part of the ingestion pipeline and affects stability, throughput, and operating cost.

## 1. What Problem Does Batching Solve?

Suppose a document has been split into 1,000 chunks. Each chunk varies in length: some have only a few dozen tokens, while others have nearly a thousand. If the application sends all 1,000 chunks in a single embedding API call, the request's total tokens may exceed provider limits. If it sends each chunk individually, the application issues up to 1,000 requests, increasing network overhead and using the API inefficiently.

Batching groups multiple documents into a single request while keeping total tokens within a configured budget:

```mermaid
flowchart TD
    A[Document list after chunking] --> B[BatchingStrategy]
    B --> C[Batch 1: total tokens within limit]
    B --> D[Batch 2: total tokens within limit]
    B --> E[Batch 3: total tokens within limit]
    C --> F[EmbeddingModel]
    D --> F
    E --> F
    F --> G[Vector list in Document order]
    G --> H[VectorStore saves vectors and metadata]
```

For example, given 6 documents with estimated token counts of 1,200, 2,000, 900, 1,500, 2,100, and 700, with a budget of 4,000 tokens, the strategy can produce groups like:

| Batch | Documents | Estimated Total Tokens |
|---|---|---:|
| 1 | D1, D2 | 3,200 |
| 2 | D3, D4 | 2,400 |
| 3 | D5, D6 | 2,800 |

The exact groupings depend on the algorithm and input order. The goal is keeping each batch's total tokens below the threshold, not making every batch have an equal number of documents.

## 2. Distinguishing Chunking, Batching, and Concurrency

These three concepts solve three different problems:

| Concept | Processing Unit | Goal | Example |
|---|---|---|---|
| Chunking | Content of a single document | Create meaningful segments for embedding and retrieval | Split a long PDF into 700-token chunks |
| Batching | Multiple existing `Document`s | Group documents into requests without exceeding token budgets | Group 4 chunks totaling 3,500 tokens into one request |
| Concurrency | Multiple requests or tasks | Process simultaneously to increase throughput | Send at most 3 embedding requests concurrently |

Chunking alters content boundaries. Batching only changes how existing documents are grouped when calling the model. Concurrency controls how many tasks execute at the same time.

Do not use batching as a substitute for chunking. If a single document exceeds the model limit, a batching strategy cannot split that content into semantic segments; `TokenCountBatchingStrategy` will throw an error when a document exceeds the configured threshold. Overly long documents must be processed with a splitter before batching.

Nor is batching a rate limiter. A batch within the token limit can still violate provider limits on inputs per request, requests per minute, tokens per minute, or concurrency. Those limits must be managed separately using model configuration, rate limiters, queues, or appropriate retry mechanisms.

## 3. BatchingStrategy in Spring AI

`BatchingStrategy` lives in the `org.springframework.ai.embedding` package. It is a small interface with a single method:

```java
package org.springframework.ai.embedding;

import java.util.List;
import org.springframework.ai.document.Document;

public interface BatchingStrategy {

    List<List<Document>> batch(List<Document> documents);
}
```

The input is the list of documents to embed. The output is a list of batches, each of which is a list of documents. `EmbeddingModel` uses this result to call the provider group by group.

### Key Requirement: Preserve Order

Document order must be preserved across all batches. Spring AI maps returned vectors back according to the input document order. If a custom strategy reorders, drops, or duplicates documents, vectors can become mismatched with source content or metadata.

For example, given input `[D1, D2, D3, D4]`, a strategy may return `[[D1, D2], [D3], [D4]]`. When reassembling results, vector order must correspond to `[V1, V2, V3, V4]`. A strategy should not return `[[D3, D1], [D2, D4]]` unless the calling layer has an explicit mechanism to identify and restore order.

`BatchingStrategy` specifies only how to group items. It does not call providers itself, generate embeddings, store vectors, or decide how to split a long document into chunks.

## 4. How TokenCountBatchingStrategy Works

`TokenCountBatchingStrategy` is the default implementation based on estimated token counts. It uses a `TokenCountEstimator` to estimate the content of each `Document`, then groups documents according to the batch's total token budget.

General flow:

1. Receive the list of `Document` instances in their original order.
2. Determine the content to tokenize and estimate token counts for each document.
3. Compute the effective token budget from the input limit and reserve percentage.
4. Iterate through documents sequentially. If adding the next document causes total tokens to exceed the budget, close the current batch and start a new one.
5. If an individual document exceeds the configured limit, throw `IllegalArgumentException` because it cannot fit into any valid batch.
6. Return the list of batches in the original input order.

This means one batch can hold many short documents while another holds only one or two long documents. The strategy tracks total tokens rather than balancing document counts across batches.

## 5. Token Limits and Reserve Percentage

Current Spring AI documentation describes the default configuration of `TokenCountBatchingStrategy` based on the 8,191-token input limit of OpenAI embedding models, reserving 10% as headroom.

Formula for computing the effective budget:

\[
T_{batch}=T_{max}\times(1-r)
\]

Where:

- `T_max` is the configured `maxInputTokenCount`.
- `r` is `reservePercentage`, expressed as a ratio from 0 to 1.
- `T_batch` is the token budget the strategy uses to group documents.

With the documented default configuration:

\[
8191\times(1-0.1)=7371.9\approx7371\text{ tokens}
\]

The 10% reserve reduces the risk of requests exceeding limits due to discrepancies in token estimation, formatters, or unaccounted overhead. The numbers 8,191 and 7,371 are reference defaults tied to OpenAI, not universal limits for all embedding providers.

If your provider allows only 2,048 tokens per input or has a lower total-token limit per request, configure it according to your provider's actual limits. Also check the maximum number of items per request; a token budget does not replace an input-count limit.

### Distinguishing Per-Document Limits from Batch-Wide Limits

Two cases must be handled separately:

- **A single document is too long:** the document itself exceeds the allowed budget. `TokenCountBatchingStrategy` can throw `IllegalArgumentException`. Split the document beforehand with `TokenTextSplitter` or an appropriate chunking strategy.
- **Multiple documents together are too long:** each individual document is valid, but their combined tokens exceed the budget. The strategy closes the current batch and starts a new batch.

Example with a 7,000-token budget:

| Document | Estimated Tokens | Outcome |
|---|---:|---|
| D1 | 2,000 | Can be added to current batch |
| D2 | 2,500 | Total 4,500, still valid |
| D3 | 2,800 | Total 7,300, must move to a new batch |
| D4 | 7,500 | Exceeds budget on its own; must be re-chunked or handled per policy |

## 6. Token Estimator and Encoding

Token counts depend on the tokenizer. The same passage can be tokenized into different token counts across models or encodings. `TokenCountBatchingStrategy` provides a constructor accepting `EncodingType` and uses `JTokkitTokenCountEstimator` to estimate tokens.

Common encodings in JTokkit include `CL100K_BASE`, `P50K_BASE`, and `O200K_BASE`. Choose an encoding close to your embedding model's tokenizer. If the provider uses a different tokenizer or counts limits differently, you can pass a custom `TokenCountEstimator` implementation.

Do not use character counts or word counts as a proxy for token counts. Accented Vietnamese text, URLs, source code, numbers, symbols, and compound words can be split into varying numbers of tokens by a tokenizer. Inaccurate estimation can cause batches to exceed limits even when configuration appears safe.

### Metadata and Tokenized Content

`TokenCountBatchingStrategy` supports `ContentFormatter` and `MetadataMode` parameters in its full constructor. They determine how content is formatted and how metadata is handled during token estimation. The three-argument constructor uses the default `Document` formatter and `MetadataMode.NONE`.

An important check is that the content counted by the batching strategy closely matches the content the embedding adapter actually sends to the provider. If the application includes metadata in the embedded text while batching counts only the body text, the estimated budget may undercount the actual payload. Configure the matching formatter/mode and verify adapter behavior for your Spring AI version. Setting `MetadataMode` in the batching strategy only adjusts counting; by itself it does not guarantee metadata will be sent to the provider if the embedding model does not do so.

## 7. Configuring TokenCountBatchingStrategy in Spring Boot

In a Spring Boot application using auto-configuration, Spring AI-supported vector stores use `TokenCountBatchingStrategy` by default. You can provide a `BatchingStrategy` bean to override the default configuration.

The following example sets a base limit of 8,000 tokens, a 10% reserve, and uses `CL100K_BASE` encoding:

```java
import com.knuddels.jtokkit.api.EncodingType;
import org.springframework.ai.embedding.BatchingStrategy;
import org.springframework.ai.embedding.TokenCountBatchingStrategy;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class EmbeddingBatchingConfiguration {

    @Bean
    BatchingStrategy embeddingBatchingStrategy() {
        return new TokenCountBatchingStrategy(
            EncodingType.CL100K_BASE,
            8_000,
            0.1
        );
    }
}
```

The effective budget in this example is roughly 7,200 tokens. This value is only suitable if the model and endpoint in use support corresponding limits. If the model has a lower limit, reduce `maxInputTokenCount`.

When this bean is present in the Spring context, vector store auto-configuration uses the custom strategy instead of the default one. Per Spring AI documentation, this shared bean applies to auto-configured vector stores in the application context. If the application has multiple vector stores using models with different limits, avoid sharing a single undifferentiated budget; configure each vector store manually.

## 8. Attaching a Batching Strategy When Manually Building VectorStore

If the application builds `PgVectorStore` manually, you can pass the strategy directly into the builder:

```java
import javax.sql.DataSource;

import org.springframework.ai.embedding.BatchingStrategy;
import org.springframework.ai.embedding.EmbeddingModel;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.ai.vectorstore.pgvector.PgVectorStore;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class PgVectorStoreConfiguration {

    @Bean
    VectorStore vectorStore(
        DataSource dataSource,
        EmbeddingModel embeddingModel,
        BatchingStrategy batchingStrategy
    ) {
        JdbcTemplate jdbcTemplate = new JdbcTemplate(dataSource);

        return PgVectorStore.builder(jdbcTemplate, embeddingModel)
            .batchingStrategy(batchingStrategy)
            .build();
    }
}
```

Vector store builders support the `batchingStrategy(...)` method. This is useful when specifying a dedicated strategy for one store or when not using auto-configuration. Avoid declaring multiple `VectorStore` and `BatchingStrategy` beans without explicit qualifiers, as Spring may be unable to resolve the right bean.

If vector stores use different embedding models, construct each store with its matching strategy directly inside its configuration. Model A's token limit should not be used by default for Model B simply because both implement `EmbeddingModel`.

## 9. Verifying Batch Partitioning Locally

You can invoke `batch(...)` directly to inspect how the strategy groups documents before connecting to a provider:

```java
import java.util.List;
import java.util.Map;

import com.knuddels.jtokkit.api.EncodingType;
import org.springframework.ai.document.Document;
import org.springframework.ai.embedding.TokenCountBatchingStrategy;

public class BatchingPreview {

    public static void main(String[] args) {
        TokenCountBatchingStrategy strategy =
            new TokenCountBatchingStrategy(
                EncodingType.CL100K_BASE,
                8_000,
                0.1
            );

        List<Document> documents = List.of(
            new Document("Content of the first document", Map.of("id", "D1")),
            new Document("Content of the second document", Map.of("id", "D2")),
            new Document("Content of the third document", Map.of("id", "D3"))
        );

        List<List<Document>> batches = strategy.batch(documents);

        for (int i = 0; i < batches.size(); i++) {
            List<String> ids = batches.get(i).stream()
                .map(document -> (String) document.getMetadata().get("id"))
                .toList();

            System.out.printf("Batch %d: %s%n", i + 1, ids);
        }
    }
}
```

The documents in this example are short and can fit together in one batch. To test thresholds, generate sample data with varying token lengths using the appropriate tokenizer, then verify:

- Estimated total tokens per batch do not exceed the budget.
- An individual document exceeding the threshold throws a clear error.
- No documents are dropped or duplicated.
- Document order after flattening batches matches input order.
- Results remain valid when metadata is enabled/disabled in embedded content.

Do not test using only `String.length()`, because character counts do not equal token counts.

## 10. When Do You Need a Custom TokenCountEstimator?

Built-in encodings are suitable when the model's tokenizer matches an encoding supported by JTokkit. If a provider uses a proprietary tokenizer, a different token counting method, or a custom formatter, you can implement `TokenCountEstimator` and pass it to the full constructor:

```java
import org.springframework.ai.document.Document;
import org.springframework.ai.document.MetadataMode;
import org.springframework.ai.embedding.TokenCountBatchingStrategy;
import org.springframework.ai.tokenizer.TokenCountEstimator;

TokenCountEstimator estimator = new ProviderTokenCountEstimator();

TokenCountBatchingStrategy strategy = new TokenCountBatchingStrategy(
    estimator,
    4_000,
    0.1,
    Document.DEFAULT_CONTENT_FORMATTER,
    MetadataMode.NONE
);
```

`ProviderTokenCountEstimator` in this example is an application-provided implementation, not a built-in Spring AI class. This implementation must accurately count the content received by the model. For providers with a remote token-counting API, avoid calling that endpoint per document if doing so adds significant latency or cost; consider a local tokenizer, result caching, or an estimation rule with headroom.

A custom `BatchingStrategy` can also enforce a maximum document count per batch, group by model, or handle custom business rules. Whatever approach you choose, preserve input order and guarantee every document is returned exactly once.

## 11. Auto-Truncation and Edge Cases

Some embedding providers support automatically truncating content that exceeds limits, such as `autoTruncate`. When enabled, the provider may cut off excess text and still return an embedding. In that scenario, `TokenCountBatchingStrategy` might still reject the document before the provider receives the request if the batching strategy's limit is lower than the document length.

Spring AI documentation describes a special configuration for this case: when intentionally using auto-truncation, set `TokenCountBatchingStrategy`'s `maxInputTokenCount` much higher than the model limit so the strategy does not reject the document upfront, letting the provider truncate it. This is an exceptional configuration and should only be used when content loss is acceptable.

The Spring AI documentation's illustrative example uses a batching limit of 132,900 tokens for a Vertex AI model with an actual limit of 20,000 tokens when `autoTruncate(true)` is enabled. Do not copy these numbers to other providers. Verify the exact model limits and truncation capabilities of the adapter in use.

Auto-truncation can silently drop the end of a document without raising a clear error. For RAG workloads that must preserve evidence, chunk documents before embedding. If truncation is still used, monitor warnings, evaluate truncated content, and document the policy in operational configuration.

## 12. What BatchingStrategy Does Not Solve

`BatchingStrategy` is a small component in the pipeline. It does not replace the following mechanisms:

| Need | Appropriate Mechanism |
|---|---|
| Long documents exceeding a single-input limit | `TokenTextSplitter` or a structural/semantic chunker |
| Limiting requests per minute | Rate limiter or quota controller |
| Limiting concurrent requests | Concurrency limiter, worker pool, or queue |
| Retrying on transient timeouts or rate limits | Retry policy with backoff and jitter |
| Avoiding re-embedding identical content | Checksum, cache, or idempotent ingestion |
| Updating/deleting vectors by document version | ID management, metadata filters, and index lifecycle |
| Evaluating embedding and retrieval quality | Query evaluation datasets, Recall@K, Precision@K, and citation checks |

Never inflate a batch's token budget just to cut API call counts if doing so exceeds provider limits. Large batches reduce overhead, but they also increase request size, wait time, error risk, and the number of documents impacted when a request fails.

## 13. Error Handling and Operational Observability

Common issues:

| Symptom | Cause | Mitigation |
|---|---|---|
| `IllegalArgumentException` during batching | A single document exceeds the token budget | Check token counts and chunk documents before batching |
| Provider reports request too large | Tokenizer estimate mismatch, uncounted metadata, or different provider limit | Use a matching tokenizer, lower the budget, and verify actual payload |
| HTTP 429 / rate limit | Request rate or volume exceeds quota | Add rate limiter, queue, and retry with backoff; reduce concurrency |
| Timeout on large batches | Request contains too many documents or provider responds slowly | Lower budget, monitor latency, and tune concurrency |
| Vectors mismatched to documents | Custom strategy altered order or dropped documents | Preserve order; verify IDs and mappings after every batch |
| Embeddings missing metadata content | Content counted for tokens differs from what the model actually receives | Check `ContentFormatter`, `MetadataMode`, and adapter behavior |
| One failed batch halts ingestion | No per-batch status tracking mechanism | Persist batch ID, document IDs, and status to resume safely |

Track the following metrics during ingestion:

- Input document count and count assigned to batches.
- Number of batches created and document count per batch.
- Estimated tokens per document and total tokens per batch.
- Processing duration, retry count, error types, and provider request IDs if available.
- Actual token usage returned by the provider, if exposed by the adapter.
- Counts of succeeded, failed, and pending-retry documents.

Never log API keys or full sensitive document contents. Use document IDs, chunk IDs, and batch IDs for tracing.

## 14. Checklist for Choosing and Implementing a Batching Strategy

- [ ] Identified the model/provider and actual token limits.
- [ ] Distinguished per-input token limit, total tokens per request, and inputs per request.
- [ ] Selected an appropriate tokenizer or `TokenCountEstimator`.
- [ ] Set `maxInputTokenCount` less than or equal to the model limit, with headroom.
- [ ] Verified that tokenized content counted matches the content sent to the provider.
- [ ] Confirmed overly long documents are chunked before batching.
- [ ] Custom strategies preserve order and neither drop nor duplicate documents.
- [ ] Tested batching with data of varying token lengths.
- [ ] Configured separate strategies if multiple vector stores use models with different limits.
- [ ] Separated batching from rate limits, concurrency, and retry policies.
- [ ] Added logs/metrics for batch size, tokens, latency, errors, and token usage.
- [ ] Evaluated cost, throughput, and failure rate on realistic ingestion data.

`BatchingStrategy` provides an extension point for Spring AI to partition document lists into suitable groups before calling the embedding model. `TokenCountBatchingStrategy` is a useful default when the tokenizer and model limits align with its configuration. Tune the token budget per provider, preserve document order, handle oversized documents separately, and monitor request/rate/concurrency limits to keep the ingestion pipeline stable.

## 15. References

- [Spring AI — Vector Databases: Batching Strategy](https://docs.spring.io/spring-ai/reference/api/vectordbs.html): batching mechanism, default configuration, customization, auto-truncation, and vector store integration.
- [Spring AI — Embeddings Model API](https://docs.spring.io/spring-ai/reference/api/embeddings.html): `EmbeddingModel`, `embed(List<Document>, EmbeddingOptions, BatchingStrategy)`, and `EmbeddingResponse`.
- [Spring AI — BatchingStrategy API](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/embedding/BatchingStrategy.html): `batch(List<Document>)` contract and ordering requirements.
- [Spring AI — TokenCountBatchingStrategy API](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/embedding/TokenCountBatchingStrategy.html): constructors, token estimator, limits, and reserve percentage.
- [Spring AI — VectorStore.Builder API](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/vectorstore/VectorStore.Builder.html): configuring `batchingStrategy(...)` when manually constructing a vector store.
- [Spring AI — Embedding Model implementations](https://docs.spring.io/spring-ai/reference/api/embeddings.html#_available_implementations): providers usable with `EmbeddingModel`.
