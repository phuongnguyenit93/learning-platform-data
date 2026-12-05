# Validating Empty Inputs, Token Limits, and Output Vector Validity

`EmbeddingModel` converts text into numeric vectors so applications can index and search semantically. Vector quality depends directly on the content sent, the limits supported by the model, and the validity of returned results. An empty string, a chunk exceeding token limits, or a vector with mismatched dimensions can corrupt indexing or cause retrieval to return unreliable results.

In a Spring AI application, data must be validated at three points: before calling the model, when batching inputs, and after receiving embeddings. This validation is especially critical when content comes from user-uploaded files, automated crawlers, or high-volume document processing pipelines.

## 1. Three Groups of Conditions to Guard

| Stage | Conditions to Verify | Consequence If Skipped |
|---|---|---|
| Before calling the model | Content is `null`, empty, whitespace-only, or meaningless after preprocessing | Wasted API calls, provider errors, or storing vectors representing worthless content |
| Before and during batching | Token count per input and total tokens per request stay within model/provider limits | Requests rejected, truncated, or forced into repeated retries |
| After receiving results | Response contains the expected vector count; vectors are non-empty, match expected dimensions, and hold finite values | Vector persistence failures, broken distance calculations, or inaccurate search results |

These conditions are related but do not substitute for one another. A valid text can still be too long; a valid request can still receive an error response; a vector with the right dimensions can still come from the wrong model or embedding space.

## 2. Validating Inputs Before Embedding

### Distinguishing `null`, Empty Strings, and Whitespace-Only Strings

The following three cases carry different meanings at the Java layer:

```java
String missing = null;
String empty = "";
String whitespace = "   \t\n  ";
```

- `null` indicates no string value exists.
- `""` is a string of length 0.
- `isBlank()` returns `true` for empty strings or strings containing only whitespace.

Never send these cases to an embedding provider. For documents extracted from PDF, HTML, or Office files, empty content can occur when a page contains only images, the parser fails to read the text layer, or a cleaning step strips all content. Skip empty chunks and record the reason so the source document can be reprocessed.

Spring AI provides shortcuts such as `EmbeddingModel.embed(String)` and `embed(List<String>)`. In the default implementation, `embed(String)` checks that the string is non-`null`, and `embed(List<String>)` checks that the list is non-`null`. Those checks do not replace business validation for blank strings, empty lists, token counts, or provider-specific limits. Therefore, applications should validate inputs before calling the model.

### Input Validation Rules

A basic validation function can perform these steps:

1. Reject `null` or empty lists.
2. Reject `null` elements.
3. Strip or reject whitespace-only strings per application policy.
4. Normalize content according to agreed rules, such as trimming leading/trailing whitespace and normalizing newlines.
5. Check character length limits to protect APIs and application resources before estimating tokens.
6. Estimate tokens using a tokenizer matching the embedding model prior to sending requests.

Do not automatically merge empty strings into adjacent text without preserving chunk boundaries. In a document pipeline, each chunk needs source and position metadata for traceability when embedding fails.

Service-layer validation example:

```java
import java.util.List;

public final class EmbeddingInputValidator {

    private EmbeddingInputValidator() {
    }

    public static void validate(List<String> texts) {
        if (texts == null || texts.isEmpty()) {
            throw new IllegalArgumentException(
                "Embedding text list must not be empty"
            );
        }

        for (int i = 0; i < texts.size(); i++) {
            String text = texts.get(i);

            if (text == null) {
                throw new IllegalArgumentException(
                    "Text at index " + i + " must not be null"
                );
            }

            if (text.isBlank()) {
                throw new IllegalArgumentException(
                    "Text at index " + i + " must not be blank"
                );
            }
        }
    }
}
```

This is a basic validation class and does not yet check token counts or request size. For APIs accepting user-submitted data, enforce maximum size limits before queuing texts for embedding to avoid holding oversized payloads in memory.

## 3. Properly Understanding Embedding Model Token Limits

### Tokens Are Neither Characters Nor Words

Providers enforce input limits in tokens according to the model's tokenizer. A single word can split into multiple tokens; punctuation, source code, URLs, numbers, and accented Vietnamese text also affect token counts. Thus, an 8,000-token limit is not equivalent to 8,000 characters or 8,000 words.

Do not use `String.length()` to determine whether text exceeds a model's limit. Character count remains useful for payload limits or initial input sanity checks, but it cannot replace a token estimator.

### Limits Vary by Model and Provider

Each embedding model has its own per-input limit. Providers may also enforce maximum input counts, maximum total tokens per request, rate limits, and payload size caps. These limits can change across models or API versions.

For example, Spring AI documentation describes `TokenCountBatchingStrategy` with a default limit based on the 8,191-token cap of OpenAI's embedding model family and a 10% reserve buffer. The effective batching threshold under the default configuration is:

\[
8191 \times (1 - 0.1) \approx 7371 \text{ tokens}
\]

This is the default configuration value of Spring AI's batching strategy, not a universal limit for all embedding models. When using Ollama, Bedrock, Vertex AI, Mistral, or an OpenAI-compatible endpoint, verify the actual model's limits and choose an appropriate tokenizer/estimator.

### Distinguishing Per-Input Limits and Batch Limits

Suppose three chunks contain 2,000, 2,500, and 3,000 tokens respectively. Each chunk falls under the model's individual limit, yet the total of 7,500 tokens can exceed the configured batch budget. Conversely, a single 9,000-token chunk can exceed the per-input limit even when it is the sole item in the request.

Therefore, manage two levels:

- **Per-input limit:** maximum tokens allowed for a single text.
- **Per-request/batch limit:** maximum total tokens or item count in one request, per provider rules and batching configuration.

## 4. Batching with TokenCountBatchingStrategy

Spring AI includes the `BatchingStrategy` abstraction to split a `Document` list into smaller batches. `TokenCountBatchingStrategy` estimates each document's token count and groups them into batches that stay within the configured token budget. This strategy also detects individual documents exceeding the configured limit and can throw an `IllegalArgumentException`.

With Spring Boot auto-configuration, vector stores are configured to use the default `TokenCountBatchingStrategy`. If your application's model uses a different tokenizer or limit, you can supply a custom `BatchingStrategy` bean.

The example below illustrates configuring a model that uses a tokenizer compatible with `CL100K_BASE`:

```java
import com.knuddels.jtokkit.api.EncodingType;
import org.springframework.ai.embedding.BatchingStrategy;
import org.springframework.ai.embedding.TokenCountBatchingStrategy;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class EmbeddingBatchConfiguration {

    @Bean
    BatchingStrategy embeddingBatchingStrategy() {
        return new TokenCountBatchingStrategy(
            EncodingType.CL100K_BASE,
            8191,
            0.1
        );
    }
}
```

With this configuration, the strategy reserves roughly a 10% buffer and splits documents into batches based on estimated token counts. The `CL100K_BASE` tokenizer and 8,191 limit follow the OpenAI example; do not copy this configuration verbatim for a model with a different tokenizer. Configure an appropriate `TokenCountEstimator` or `BatchingStrategy` when a provider counts tokens differently.

One detail to watch: `EmbeddingModel.embed(List<String>)` is a shortcut that sends a single `EmbeddingRequest` for the string list. Do not assume this direct call automatically partitions the list using the vector store's `BatchingStrategy`. When processing large string lists, the application must split them into explicitly bounded batches. For `Document` and vector store flows, use the batching strategy supported by the Spring AI integration.

### Choosing Between Chunking and Truncation

When a document exceeds the limit, there are two handling options:

| Approach | How It Works | Impact |
|---|---|---|
| Chunking | Splits content into multiple smaller segments prior to embedding | Preserves all content and creates multiple independently retrievable vectors |
| Truncation | Cuts off excess content according to model/provider rules | Reduces request errors but can lose information at the end of the document |

For RAG, chunking is usually preferable because the application needs to retrieve evidence located anywhere in a document. Truncation should only be used when you clearly understand what content may be dropped and accept that trade-off. Some providers support auto-truncation; this behavior depends on the adapter and model configuration.

When chunking, balance length against semantic completeness. Overly short chunks drop subjects or sentence conditions; overly long chunks inflate tokens and mix unrelated topics into one vector. Moderate overlap can preserve continuity across chunk boundaries, while avoiding excessive overlap that causes duplication and higher costs.

### Metadata Can Also Consume Tokens

`EmbeddingModel.getEmbeddingContent(Document)` determines what content is sent for embedding. By default it reads `Document.getText()`, though implementations supporting `MetadataMode` can format metadata into the content sent to the provider.

Therefore, if a model is configured to embed metadata as well, token estimation must measure the formatted content, including any metadata injected into the embedding prompt. Counting only the raw text can underestimate the actual request size.

## 5. Validating Output Vectors

An embedding is an array of floating-point numbers, typically represented as `float[]` in Spring AI. Applications should not assume every response has a valid structure simply because the provider call did not throw an exception.

### Basic Validation Checks

| Check | Valid Condition | Reason |
|---|---|---|
| Response | Non-`null` | Ensures results exist to process |
| Result count | Equals number of inputs sent | Prevents mismatching vectors with source documents |
| Vector | Non-`null` and at least one element | Empty vectors cannot be used for similarity calculations |
| Dimensionality | Equals configured dimensions for model/index | Vector backends generally require fixed sizes |
| Element values | Every element is finite, not `NaN` or infinity | Prevents corrupting distance calculations and ranking |
| Embedding space | Same model/version and preprocessing as indexed data | Identical dimensions do not guarantee the same vector space |

Some APIs or vector stores automatically reject empty vectors or vectors containing `NaN`/infinity. However, validation behavior differs across adapters and backends; validating at the application layer catches errors early, produces clearer diagnostics, and avoids relying solely on storage validation.

### Why Check Dimensionality?

Dimensionality is the number of elements in a vector. If the embedding model returns 1,536-dimensional vectors while a PGvector column was created with 3,072 dimensions, write or query operations will fail due to type incompatibility.

When using OpenAI `text-embedding-3` and newer models supporting configurable dimensions, `spring.ai.openai.embedding.dimensions` can change the output vector size. This setting must match the vector column/index dimensions and remain consistent between document embeddings and query embeddings.

`EmbeddingModel.dimensions()` provides the model's dimensionality. The default implementation may call the embedding endpoint with a test string to detect dimensionality; avoid calling this method on every request. Determine it ahead of time or read it once at startup, then compare every vector against the configured value. When changing models or dimensions, plan to create a new index or re-index existing data.

### Checking Numeric Values

In Java, `Float.isFinite(value)` returns `false` if the value is `NaN`, positive infinity, or negative infinity. Such values can arise from data conversion bugs, numerical issues, or adapters mishandling responses. Reject any vector containing non-finite elements before saving.

Do not automatically normalize every vector by dividing by its norm. Normalization depends on the model and distance metric used in the vector store. If the model already returns normalized vectors, re-normalizing may be redundant; if the model requires preserving magnitude, normalizing alters the data. Check norms or apply normalization only according to the specific model's contract and search configuration.

## 6. Example Service Validating Input and Output with Spring AI

The following example uses `EmbeddingModel.embedForResponse(...)` to retain the `EmbeddingResponse`, validating result counts and each vector before passing them to the persistence layer. Dimensionality is injected via configuration to match the embedding model and vector index.

```java
import java.util.ArrayList;
import java.util.List;

import org.springframework.ai.embedding.Embedding;
import org.springframework.ai.embedding.EmbeddingModel;
import org.springframework.ai.embedding.EmbeddingResponse;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Service;

@Service
public class ValidatedEmbeddingService {

    private final EmbeddingModel embeddingModel;
    private final int expectedDimensions;

    public ValidatedEmbeddingService(
        EmbeddingModel embeddingModel,
        @Value("${app.embedding.dimensions}") int expectedDimensions
    ) {
        if (expectedDimensions <= 0) {
            throw new IllegalArgumentException(
                "app.embedding.dimensions must be greater than 0"
            );
        }

        this.embeddingModel = embeddingModel;
        this.expectedDimensions = expectedDimensions;
    }

    public List<float[]> embed(List<String> texts) {
        validateInputs(texts);

        EmbeddingResponse response = embeddingModel.embedForResponse(texts);
        if (response == null || response.getResults() == null) {
            throw new IllegalStateException("Embedding provider returned an empty response");
        }

        List<Embedding> results = response.getResults();
        if (results.size() != texts.size()) {
            throw new IllegalStateException(
                "Returned vector count does not match input count: "
                    + results.size() + " / " + texts.size()
            );
        }

        List<float[]> vectors = new ArrayList<>(results.size());
        for (int i = 0; i < results.size(); i++) {
            Embedding result = results.get(i);
            if (result == null) {
                throw new IllegalStateException(
                    "Embedding result at index " + i + " is null"
                );
            }

            Integer resultIndex = result.getIndex();
            if (resultIndex != null && resultIndex != i) {
                throw new IllegalStateException(
                    "Embedding index out of order at index " + i
                );
            }

            float[] vector = result.getOutput();
            validateVector(vector, i);
            vectors.add(vector);
        }

        return List.copyOf(vectors);
    }

    private static void validateInputs(List<String> texts) {
        if (texts == null || texts.isEmpty()) {
            throw new IllegalArgumentException("Input list must not be empty");
        }

        for (int i = 0; i < texts.size(); i++) {
            String text = texts.get(i);
            if (text == null || text.isBlank()) {
                throw new IllegalArgumentException(
                    "Input at index " + i + " must not be blank"
                );
            }
        }
    }

    private void validateVector(float[] vector, int inputIndex) {
        if (vector == null || vector.length == 0) {
            throw new IllegalStateException(
                "Vector at index " + inputIndex + " is empty"
            );
        }

        if (vector.length != expectedDimensions) {
            throw new IllegalStateException(
                "Dimension mismatch at index " + inputIndex + ": expected "
                    + expectedDimensions + ", got " + vector.length
            );
        }

        for (int dimension = 0; dimension < vector.length; dimension++) {
            if (!Float.isFinite(vector[dimension])) {
                throw new IllegalStateException(
                    "Vector contains non-finite value at input "
                        + inputIndex + ", dimension " + dimension
                );
            }
        }
    }
}
```

Example dimension configuration:

```yaml
app:
  embedding:
    dimensions: 1536 # Example; must match actual model and vector index
```

The service above validates the basic contract between inputs and outputs. Token count checks should run prior to calling `embedForResponse`, using the appropriate tokenizer and batching strategy. For large lists, do not pass all inputs in a single call as in the simplified example; split them into batches bounded by model/provider limits.

## 7. Ensuring Document Vectors and Query Vectors Are Compatible

A subtle bug occurs when document vectors and query vectors share the same dimensionality yet were produced by two different embedding models. The backend can still store vectors and compute distances, but results no longer reflect true semantic relationships because the vectors reside in two incompatible representation spaces.

To maintain consistency, manage:

- Embedding model name and model version.
- Vector size and dimension options.
- Tokenizer, text cleaning methods, and input normalization rules.
- `MetadataMode` or how metadata is formatted into embedded content.
- Chunking version and source metadata structure.

You can record these details in document metadata or an index management table. When changing models, changing dimensions, or substantially altering preprocessing, re-evaluate retrieval and re-index whenever the same embedding space is no longer guaranteed.

## 8. Error Handling and Safe Operations

Not every embedding error should be retried. Empty inputs, exceeding token limits, invalid dimension configuration, or malformed requests are deterministic errors; resending the same payload will not fix the root cause. Fix the data or configuration before retrying.

Timeouts, connection drops, or rate limits can be transient. Use bounded retries with exponential backoff and jitter, following the provider's retry guidance. Do not retry indefinitely because doing so increases costs and can stall ingestion queues.

When logging, capture diagnostic fields such as model/version, input count, estimated tokens, dimensions, duration, result count, error type, and provider request ID if available. Avoid logging API keys or full sensitive document contents. When tracing content is needed, prefer document IDs, chunk IDs, and data source identifiers.

### Common Errors Table

| Symptom | Common Cause | Resolution |
|---|---|---|
| Provider reports empty input | Parser emitted empty chunks or whitespace-only strings | Check `null`/`isBlank()`, log skipped chunks |
| Request exceeds token limit | Chunk too long or batch exceeded budget | Estimate tokens, split chunks, or reduce batch size |
| Request silently truncated without explicit error | Model/provider has auto-truncation enabled | Inspect truncation settings and logs; prefer chunking to preserve full content |
| Vector count differs from input count | Anomalous response, mapping bug, or adapter issue | Inspect `EmbeddingResponse`, indices, and result ordering |
| Dimension error saving to PGvector | Vector size mismatches column/index | Synchronize model and vector store dimensions; rebuild index if needed |
| Retrieval returns nonsense with no errors | Data and queries use different models or preprocessing | Verify model/version, dimensions, metadata mode, and normalization rules |
| Distance calculation returns NaN | Vector contains `NaN` or infinity values | Validate every element prior to saving and discard bad vectors |

## 9. Checklist Before Storing Embeddings

- [ ] Inputs are non-`null`, non-empty, and not whitespace-only.
- [ ] Text is cleaned consistently without stripping meaningful content.
- [ ] Token counts are estimated using a tokenizer appropriate for the model.
- [ ] Each input and batch total remain within model/provider limits.
- [ ] Oversized documents are chunked along semantic boundaries or handled with intentional truncation.
- [ ] Vector count in the response matches submitted input count with accurate index mapping.
- [ ] Vectors are non-empty, match expected dimensionality, and contain only finite elements.
- [ ] Model/version and dimensions are compatible with the target index.
- [ ] Deterministic errors are not retried fruitlessly; transient errors use bounded retries.
- [ ] Logs include adequate operational metrics without exposing sensitive content or API keys.

Input validation, token management, and output vector verification form part of the data contract between the application and the embedding provider. Enforcing these steps allows a Spring AI pipeline to catch defects right at the integration boundary, protect the vector store from invalid data, and maintain consistency between document embeddings and query embeddings.

## 10. References

- [Spring AI — Embeddings Model API](https://docs.spring.io/spring-ai/reference/api/embeddings.html): `EmbeddingModel`, `EmbeddingRequest`, `EmbeddingResponse`, `Embedding`, and `dimensions()`.
- [Spring AI — Vector Databases and Batching Strategy](https://docs.spring.io/spring-ai/reference/api/vectordbs.html): `BatchingStrategy`, `TokenCountBatchingStrategy`, token limits, auto-truncation, and vector storage considerations.
- [Spring AI — TokenCountBatchingStrategy API](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/embedding/TokenCountBatchingStrategy.html): configuring token limits and reserve budgets.
- [Spring AI — OpenAI Embeddings](https://docs.spring.io/spring-ai/reference/api/embeddings/openai-embeddings.html): configuring OpenAI models, dimensions, and request options.
