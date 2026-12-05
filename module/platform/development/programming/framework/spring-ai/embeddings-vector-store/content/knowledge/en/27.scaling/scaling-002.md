# Implementing a Custom EmbeddingModel and Mapping Requests, Responses, and Errors

Spring AI provides many `EmbeddingModel` adapters for popular providers. When you need to connect to an internal embedding service, a provider API without a starter, a model running on private infrastructure, or a unified enterprise gateway, the application can implement the `EmbeddingModel` interface directly.

The key point is that the adapter must correctly translate the contract in both directions: accept `EmbeddingRequest` and `EmbeddingOptions`, send requests using the provider's protocol, map each vector in the response back to `EmbeddingResponse`, and translate provider errors into appropriate exception types. If it merely returns a float array while ignoring ordering, dimensions, metadata, and errors, the adapter might work in a small demo but cause hard-to-diagnose failures when used by `VectorStore` during ingestion or retrieval.

Within the `SPRING_AI_EMBEDDINGS_VECTOR_STORE` module, `EmbeddingModel` is the bridge between the `Document` processing pipeline and vector stores such as PGvector, Redis, Qdrant, Milvus, or Neo4j. Implementing a custom adapter allows swapping providers while keeping the code calling the vector store on the same Spring AI abstraction.

## 1. Where does EmbeddingModel fit in Spring AI architecture?

`EmbeddingModel` is part of the general Model API. It accepts an `EmbeddingRequest` and returns an `EmbeddingResponse`. Convenience methods such as `embed(String)`, `embed(List<String>)`, `embed(Document)`, and `embedForResponse(List<String>)` are built around the `call(...)` method.

~~~mermaid
flowchart TD
    A[Document or query text] --> B[EmbeddingModel]
    B --> C[EmbeddingRequest]
    C --> D[Custom provider adapter]
    D --> E[HTTP / SDK / local runtime]
    E --> F[Provider response]
    F --> G[EmbeddingResponse]
    G --> H[float vectors]
    H --> I[VectorStore or application]
~~~

An implementation needs to understand the core classes:

| Component | Role |
|---|---|
| EmbeddingModel | Standard contract for generating vectors from text or Document |
| EmbeddingRequest | List of input texts and options for the call |
| EmbeddingOptions | Common options such as model and dimensions; providers may extend further |
| EmbeddingResponse | List of embedding results along with call-level metadata |
| Embedding | A single float vector, its index position, and result-specific metadata |
| EmbeddingResponseMetadata | Response-level metadata such as model and usage |
| EmbeddingResultMetadata | Metadata attached to a specific vector |

In Spring AI 2.1.0, the interface looks like this:

~~~java
public interface EmbeddingModel
        extends Model<EmbeddingRequest, EmbeddingResponse> {

    EmbeddingResponse call(EmbeddingRequest request);

    float[] embed(Document document);

    // Other convenience methods have default implementations.
}
~~~

The provider adapter code focuses on `call(...)`. Interface shortcuts use the results from this method to produce a single vector or a list of vectors.

## 2. Choosing the implementation approach: EmbeddingModel or AbstractEmbeddingModel?

Two approaches are commonly used:

| Approach | When to use? | Primary responsibility |
|---|---|---|
| Implement EmbeddingModel directly | When you want explicit control over the entire contract, dimensions, and Document handling | Implement call(...), embed(Document), and dimensions() yourself |
| Extend AbstractEmbeddingModel | When you want built-in dimension caching and slightly less boilerplate | Implement the provider call; check the remaining abstract methods for the version in use |

`AbstractEmbeddingModel` provides caching for embedding dimensions. However, it does not replace request/response mapping or provider error handling. For adapters with fixed dimensions, implementing `EmbeddingModel` directly and overriding `dimensions()` is easy to read and test.

Do not let the default `dimensions()` call a remote endpoint on every initialization if the model's vector size is already known. The default implementation may embed a test string to measure dimensions, meaning even a configuration check could incur provider requests and costs.

## 3. Input contract: EmbeddingRequest and EmbeddingOptions

`EmbeddingRequest` holds the list of inputs via `getInstructions()` and options via `getOptions()`. For a batch request, the order of input elements matters: the vector returned at index `i` must correspond to the `i`-th input.

Example creating a request directly:

~~~java
import java.util.List;

import org.springframework.ai.embedding.EmbeddingOptions;
import org.springframework.ai.embedding.EmbeddingRequest;

EmbeddingOptions options = EmbeddingOptions.builder()
    .model("acme-multilingual-v2")
    .dimensions(1024)
    .build();

EmbeddingRequest request = new EmbeddingRequest(
    List.of(
        "Spring AI provides an abstraction for embeddings.",
        "VectorStore stores vectors and metadata."
    ),
    options
);
~~~

Common `EmbeddingOptions` has two important fields:

- `model`: the model name or ID the provider should use.
- `dimensions`: the output dimensionality if the provider allows selecting the size.

Providers may have specific options such as input type, encoding format, task type, or metadata mode. The adapter must recognize the option types it supports. Never silently ignore an option that affects the embedding space, because the application might assume the new setting was applied while the provider actually ran with defaults.

An adapter should define explicit rules:

1. If the request does not pass `model`, use the default model from the adapter configuration.
2. If the request passes `dimensions`, accept it only when the provider supports that dimensionality.
3. If the request passes an unsupported option, reject it explicitly or document that the option does not apply.
4. Never silently change `model`/`dimensions` between ingestion and query.

## 4. Output contract: EmbeddingResponse, Embedding, and metadata

Providers usually return a list of vectors, each with an index corresponding to an input. Spring AI represents each result with `Embedding`:

~~~java
Embedding embedding = new Embedding(vector, index);
~~~

Or with per-result metadata:

~~~java
Embedding embedding = new Embedding(
    vector,
    index,
    EmbeddingResultMetadata.EMPTY
);
~~~

A response contains a list of `Embedding` objects and response-level metadata:

~~~java
EmbeddingResponse response = new EmbeddingResponse(
    embeddings,
    responseMetadata
);
~~~

`EmbeddingResponseMetadata` can contain `model` and `Usage`. For providers that report token usage, the adapter should map token counts into `Usage` so the application can observe costs. If the provider does not supply usage, leave that value empty rather than estimating and recording it as official data.

| Provider data | Spring AI |
|---|---|
| Vector for a single input | Embedding.getOutput() |
| Input position in batch | Embedding.getIndex() |
| Per-vector metadata | Embedding.getMetadata() |
| Actual model executed | EmbeddingResponseMetadata.getModel() |
| Token usage | EmbeddingResponseMetadata.getUsage() |

Do not return an empty response when the provider actually returns fewer vectors than requested. If a request has 5 inputs but the response only has 4 vectors, the adapter must raise a contract error; if it proceeds, vectors could be mismatched with `Document`s and store wrong content.

## 5. Example: building an adapter for an embedding HTTP API

This section uses a hypothetical API named Acme for illustration. The endpoint and JSON represent an illustrative provider contract, not a standard Spring AI API or a specific vendor.

Suppose the provider request is:

~~~json
{
  "model": "acme-multilingual-v2",
  "input": [
    "Spring AI provides an abstraction for embeddings.",
    "VectorStore stores vectors and metadata."
  ],
  "dimensions": 1024
}
~~~

The provider returns:

~~~json
{
  "model": "acme-multilingual-v2",
  "data": [
    { "index": 1, "embedding": [0.12, -0.04, 0.33] },
    { "index": 0, "embedding": [0.08, 0.17, -0.21] }
  ],
  "usage": {
    "prompt_tokens": 28,
    "total_tokens": 28
  }
}
~~~

The example intentionally returns `data` out of input order to highlight the responsibility of sorting by `index`. The vectors in JSON have only 3 elements to illustrate structure; a real implementation must match the configured `dimensions`.

### 5.1. Adapter configuration

Define dedicated configuration properties:

~~~java
import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "app.embedding.acme")
public record AcmeEmbeddingProperties(
    String baseUrl,
    String apiKey,
    String model,
    int dimensions
) {
    public AcmeEmbeddingProperties {
        if (baseUrl == null || baseUrl.isBlank()) {
            throw new IllegalArgumentException("baseUrl must not be blank");
        }
        if (apiKey == null || apiKey.isBlank()) {
            throw new IllegalArgumentException("apiKey must not be blank");
        }
        if (model == null || model.isBlank()) {
            throw new IllegalArgumentException("model must not be blank");
        }
        if (dimensions <= 0) {
            throw new IllegalArgumentException("dimensions must be greater than 0");
        }
    }
}
~~~

Configuration in `application.yml`:

~~~yaml
app:
  embedding:
    acme:
      base-url: https://embedding.example.internal
      api-key: ${ACME_EMBEDDING_API_KEY}
      model: acme-multilingual-v2
      dimensions: 1024
~~~

In production, retrieve the API key from a secret manager or securely managed environment variable. Never commit secrets to the repository, log tokens, or place API keys into `Document` metadata.

Create the `RestClient` and `EmbeddingModel` beans:

~~~java
import org.springframework.ai.embedding.EmbeddingModel;
import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpHeaders;
import org.springframework.web.client.RestClient;

@Configuration(proxyBeanMethods = false)
@EnableConfigurationProperties(AcmeEmbeddingProperties.class)
public class AcmeEmbeddingConfiguration {

    @Bean
    RestClient acmeEmbeddingRestClient(
        RestClient.Builder builder,
        AcmeEmbeddingProperties properties
    ) {
        return builder
            .baseUrl(properties.baseUrl())
            .defaultHeader(
                HttpHeaders.AUTHORIZATION,
                "Bearer " + properties.apiKey()
            )
            .build();
    }

    @Bean
    EmbeddingModel acmeEmbeddingModel(
        RestClient acmeEmbeddingRestClient,
        AcmeEmbeddingProperties properties
    ) {
        return new AcmeEmbeddingModel(acmeEmbeddingRestClient, properties);
    }
}
~~~

If the application has multiple `EmbeddingModel` beans, inject them with `@Qualifier` or choose `@Primary` intentionally. Never let a `VectorStore` accidentally receive the wrong model because Spring cannot disambiguate multiple beans of the same type.

### 5.2. Implementing AcmeEmbeddingModel

The following adapter illustrates the core responsibilities:

~~~java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

import com.fasterxml.jackson.annotation.JsonProperty;
import org.springframework.ai.chat.metadata.DefaultUsage;
import org.springframework.ai.document.Document;
import org.springframework.ai.embedding.Embedding;
import org.springframework.ai.embedding.EmbeddingModel;
import org.springframework.ai.embedding.EmbeddingOptions;
import org.springframework.ai.embedding.EmbeddingRequest;
import org.springframework.ai.embedding.EmbeddingResponse;
import org.springframework.ai.embedding.EmbeddingResponseMetadata;
import org.springframework.ai.embedding.EmbeddingResultMetadata;
import org.springframework.ai.retry.NonTransientAiException;
import org.springframework.ai.retry.TransientAiException;
import org.springframework.util.StringUtils;
import org.springframework.web.client.ResourceAccessException;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientException;
import org.springframework.web.client.RestClientResponseException;

public final class AcmeEmbeddingModel implements EmbeddingModel {

    private final RestClient restClient;
    private final AcmeEmbeddingProperties properties;

    public AcmeEmbeddingModel(
        RestClient restClient,
        AcmeEmbeddingProperties properties
    ) {
        this.restClient = restClient;
        this.properties = properties;
    }

    @Override
    public EmbeddingResponse call(EmbeddingRequest request) {
        if (request == null || request.getInstructions() == null) {
            throw new NonTransientAiException(
                "Invalid EmbeddingRequest or input list"
            );
        }

        List<String> inputs = request.getInstructions();
        if (inputs.isEmpty()) {
            return new EmbeddingResponse(
                List.of(),
                responseMetadata(properties.model(), null)
            );
        }

        if (inputs.stream().anyMatch(text -> !StringUtils.hasText(text))) {
            throw new NonTransientAiException(
                "Embedding batch contains null or blank input"
            );
        }

        EmbeddingOptions options = request.getOptions();
        String model = options != null && StringUtils.hasText(options.getModel())
            ? options.getModel()
            : properties.model();

        int dimensions = options != null && options.getDimensions() != null
            ? options.getDimensions()
            : properties.dimensions();

        if (dimensions <= 0) {
            throw new NonTransientAiException(
                "Invalid dimensions in EmbeddingOptions"
            );
        }

        if (!model.equals(properties.model())
                || dimensions != properties.dimensions()) {
            throw new NonTransientAiException(
                "Request model/dimensions differ from the configured embedding profile"
            );
        }

        ProviderRequest providerRequest = new ProviderRequest(
            model,
            inputs,
            dimensions
        );

        ProviderResponse providerResponse;
        try {
            providerResponse = restClient.post()
                .uri("/v1/embeddings")
                .body(providerRequest)
                .retrieve()
                .body(ProviderResponse.class);
        }
        catch (RestClientResponseException ex) {
            throw mapHttpError(ex);
        }
        catch (ResourceAccessException ex) {
            throw new TransientAiException(
                "Unable to connect to the embedding provider",
                ex
            );
        }
        catch (RestClientException ex) {
            throw new NonTransientAiException(
                "Unable to decode response from the embedding provider",
                ex
            );
        }

        if (providerResponse == null || providerResponse.data() == null) {
            throw new NonTransientAiException(
                "Embedding provider returned an empty response or missing data"
            );
        }

        if (providerResponse.data().size() != inputs.size()) {
            throw new NonTransientAiException(
                "Returned vector count does not match input count"
            );
        }

        List<Embedding> ordered = new ArrayList<>(
            Collections.nCopies(inputs.size(), null)
        );

        for (ProviderEmbedding item : providerResponse.data()) {
            if (item == null || item.index() == null) {
                throw new NonTransientAiException(
                    "An embedding result is missing its index"
                );
            }

            int index = item.index();
            if (index < 0 || index >= inputs.size() || ordered.get(index) != null) {
                throw new NonTransientAiException(
                    "Embedding result has an out-of-bounds or duplicate index"
                );
            }

            float[] vector = item.embedding();
            validateVector(vector, dimensions);

            ordered.set(index, new Embedding(
                vector,
                index,
                EmbeddingResultMetadata.EMPTY
            ));
        }

        if (ordered.stream().anyMatch(item -> item == null)) {
            throw new NonTransientAiException(
                "Provider did not return vectors for all inputs"
            );
        }

        String actualModel = StringUtils.hasText(providerResponse.model())
            ? providerResponse.model()
            : model;

        return new EmbeddingResponse(
            ordered,
            responseMetadata(actualModel, providerResponse.usage())
        );
    }

    @Override
    public float[] embed(Document document) {
        if (document == null) {
            throw new NonTransientAiException("Document must not be null");
        }

        String content = getEmbeddingContent(document);
        if (!StringUtils.hasText(content)) {
            throw new NonTransientAiException(
                "Document has no content to generate an embedding"
            );
        }

        return embed(content);
    }

    @Override
    public int dimensions() {
        return properties.dimensions();
    }

    private static void validateVector(float[] vector, int expectedDimensions) {
        if (vector == null || vector.length != expectedDimensions) {
            throw new NonTransientAiException(
                "Vector dimensions do not match configuration"
            );
        }

        for (float value : vector) {
            if (!Float.isFinite(value)) {
                throw new NonTransientAiException(
                    "Vector contains NaN or infinite values"
                );
            }
        }
    }

    private static EmbeddingResponseMetadata responseMetadata(
        String model,
        ProviderUsage providerUsage
    ) {
        EmbeddingResponseMetadata metadata = new EmbeddingResponseMetadata();
        metadata.setModel(model);

        if (providerUsage != null) {
            metadata.setUsage(new DefaultUsage(
                providerUsage.promptTokens(),
                null,
                providerUsage.totalTokens(),
                providerUsage
            ));
        }

        return metadata;
    }

    private static RuntimeException mapHttpError(
        RestClientResponseException exception
    ) {
        int status = exception.getStatusCode().value();
        String message = "Embedding provider returned HTTP " + status;

        if (status == 408 || status == 429 || status >= 500) {
            return new TransientAiException(message, exception);
        }

        return new NonTransientAiException(message, exception);
    }

    private record ProviderRequest(
        String model,
        List<String> input,
        Integer dimensions
    ) {
    }

    private record ProviderResponse(
        String model,
        List<ProviderEmbedding> data,
        ProviderUsage usage
    ) {
    }

    private record ProviderEmbedding(
        float[] embedding,
        Integer index
    ) {
    }

    private record ProviderUsage(
        @JsonProperty("prompt_tokens") Integer promptTokens,
        @JsonProperty("total_tokens") Integer totalTokens
    ) {
    }
}
~~~

This is a sample adapter for a provider with a matching JSON contract. In a real implementation, replace the DTOs, URI, authentication, and status code rules according to the provider's official documentation. Do not assume every API returns `index`, `usage`, or `dimensions` fields identically to this example.

This example pins one `model` and `dimensions` per bean. If `EmbeddingOptions` passes a different `model` or `dimensions` than the configured profile, the adapter rejects the request. When you need a different model/dimensions, create a separate bean/profile and vector index; never change the embedding space per request on the same `VectorStore`.

Key highlights:

1. `call(...)` reads inputs via `getInstructions()` and options via `getOptions()`.
2. The request sends the model and dimensions selected from the request or default configuration.
3. The response is mapped by `index`, without relying on network return order.
4. The adapter validates result count, duplicate indexes, dimensions, and non-finite float values.
5. Response-level metadata stores the actual model and usage when provided by the provider.
6. Network errors, timeouts, rate limits, and server errors are classified separately from request/configuration errors.
7. `dimensions()` returns the known configured value instead of calling the provider just to measure dimensionality.

## 6. Document mapping and MetadataMode

The `embed(Document)` method does not necessarily send the entire `Document` object to the provider. The adapter must decide which part of the content is used to generate the vector.

By default, `getEmbeddingContent(Document)` returns `Document.getText()`. Some implementations supporting `MetadataMode` override this method to use `Document.getFormattedContent(...)` and can include selected metadata in the text sent to the provider.

Example:

~~~java
@Override
public String getEmbeddingContent(Document document) {
    return document.getFormattedContent(MetadataMode.EMBED);
}
~~~

Only use this if the metadata truly should influence the embedding. Do not arbitrarily include tenant IDs, access permissions, API keys, or sensitive metadata in the embedded text. Metadata used for filtering and authorization should remain structured metadata in `VectorStore`.

A useful rule of thumb:

- Text that carries semantic meaning: include in embedding content.
- Metadata used for filtering or authorization: keep as metadata fields.
- Information that must not be sent to the provider: strip before calling the model.

If you change how metadata is formatted or how text is preprocessed, the stored embedding profile must be treated as changed. Never mix vectors generated from two different formatting schemes in the same index without a migration plan.

## 7. Batching, token limits, and preserving order

Many providers limit the number of inputs per request, tokens per input, or total tokens per batch. An adapter that only handles a single input will not serve `VectorStore` paths well when ingesting many `Document`s.

Spring AI provides `BatchingStrategy` for:

~~~java
List<float[]> vectors = embeddingModel.embed(
    documents,
    options,
    batchingStrategy
);
~~~

`BatchingStrategy` splits the `Document` list into batches within limits. The contract requires returned vectors to preserve exact order matching the input `Document` list. `TokenCountBatchingStrategy` can split batches by token count rather than document count alone.

When implementing `call(...)` yourself, pay attention to:

- Providers may return `data` in a different order than inputs; use `index` to restore order.
- Never drop a failed input and return a shorter list silently.
- If splitting batches manually, reassemble results into their original positions.
- Never send a batch exceeding the provider's token or input count limits.
- Record batch size, token count, and processing time to tune throughput.
- When a batch fails, decide explicitly whether to retry the whole batch or only failed inputs according to provider capabilities.

Example merging results from multiple batches:

~~~java
List<float[]> allVectors = new ArrayList<>();

for (List<String> batch : batches) {
    EmbeddingResponse response = embeddingModel.call(
        new EmbeddingRequest(batch, options)
    );

    allVectors.addAll(
        response.getResults().stream()
            .map(Embedding::getOutput)
            .toList()
    );
}
~~~

This snippet is only valid when every batch returns all vectors and order within each batch has been preserved by the adapter. If the provider returns `index`, sort inside the adapter before returning `EmbeddingResponse`.

## 8. Mapping provider errors to Spring AI exceptions

Not every error should be retried. A request with the wrong model or invalid dimensions will keep failing if sent again unchanged. Conversely, rate limits or temporary provider unavailability may succeed when retried after a delay.

Spring AI has two important exception categories:

| Exception | Meaning | Examples |
|---|---|---|
| TransientAiException | Temporary error that may succeed on retry | HTTP 408, HTTP 429, HTTP 5xx, connection errors or timeouts |
| NonTransientAiException | Error requiring request/configuration fixes before retrying | HTTP 400, 401, 403, 404, 422, non-existent model, invalid dimensions |

Specific mappings must follow the provider contract:

| Provider failure | Typical classification | Action |
|---|---|---|
| 400 / 422: bad input, token limit exceeded | Non-transient | Fix input or split into smaller batches |
| 401 / 403: bad API key or permissions | Non-transient | Fix secret/permissions |
| 404: model or endpoint does not exist | Non-transient | Fix model ID or URL |
| 408: request timeout | Transient | Retry with bounded backoff |
| 429: rate limit | Transient | Honor Retry-After if returned by provider |
| 500–599 | Usually transient | Retry with backoff; monitor provider outages |
| DNS/connect/read timeout | Transient | Check network and retry |
| Response missing vectors or wrong dimensions | Non-transient | Check schema/model/config; do not retry blindly |

Do not turn all 4xx errors into transient errors. Retrying a 401 or 422 request repeatedly only increases cost and load without fixing the root cause.

### 8.1. Retries do not appear automatically just by implementing EmbeddingModel

Spring AI includes retry support and `ResponseErrorHandler` for certain integrations. Other providers may use their own SDK retries. A custom `EmbeddingModel` calling `RestClient` directly does not automatically inherit all `spring.ai.retry` properties simply by implementing the interface.

Custom adapters must choose one place to manage retries:

- Use the SDK's retry mechanism if the SDK already defines a clear policy.
- Wrap provider calls with `RetryTemplate` or the corresponding Spring Framework retry mechanism.
- Retry at the worker/job layer if idempotency and checkpoints are already in place.

Do not enable multiple retry layers simultaneously with large retry counts without calculating total request attempts. For example, 3 retries in the SDK multiplied by 5 in the worker can trigger far more calls than intended.

### 8.2. Backoff, Retry-After, and retry limits

For HTTP 429, providers may return `Retry-After`. Prefer honoring the provider-requested wait time when valid; otherwise, use exponential backoff with jitter. Bound the total retry attempts and total wait duration according to ingestion SLAs.

Never retry continuously with an overly short fixed interval. When a provider is overloaded, synchronized retries increase load and prolong the incident.

## 9. Validating the response contract before returning to VectorStore

The adapter is the integration boundary, so responses must be validated right here instead of letting bad data flow down to the vector database.

| Check | Reason |
|---|---|
| Vector count equals input count | No results may be dropped in a batch |
| Index within [0, inputCount) | Prevent mapping vectors to the wrong document |
| No duplicate indexes | One input must not receive two vectors in the same response |
| All indexes present | Do not return responses missing vectors |
| Dimensions match configuration | Vector stores require a consistent vector width |
| Finite float values | NaN/Infinity breaks similarity calculations or gets rejected by the database |
| Model ID matches profile | Avoid accidentally mixing embedding spaces |
| Usage mapped when present | Supports cost and quota tracking |

If the provider supports multiple dimensions, treat dimensions as part of the embedding profile. Do not allow a request to arbitrarily change dimensions if the vector store maintains a fixed-dimension index.

## 10. Registering multiple EmbeddingModels and choosing models explicitly

An application may use multiple models for different scopes, such as a multilingual model for a general knowledge base and a domain-specific model for technical documentation. Each bean needs its own profile, and vectors must not be mixed across profiles.

~~~java
@Bean("acmeVietnameseEmbeddingModel")
EmbeddingModel vietnameseEmbeddingModel(
    @Qualifier("vietnameseRestClient") RestClient client,
    @Qualifier("vietnameseEmbeddingProperties") AcmeEmbeddingProperties properties
) {
    return new AcmeEmbeddingModel(client, properties);
}

@Bean("acmeTechnicalEmbeddingModel")
EmbeddingModel technicalEmbeddingModel(
    @Qualifier("technicalRestClient") RestClient client,
    @Qualifier("technicalEmbeddingProperties") AcmeEmbeddingProperties properties
) {
    return new AcmeEmbeddingModel(client, properties);
}
~~~

Inject with `@Qualifier`:

~~~java
public KnowledgeIndexService(
    @Qualifier("acmeVietnameseEmbeddingModel")
    EmbeddingModel embeddingModel
) {
    this.embeddingModel = embeddingModel;
}
~~~

If two models differ in model ID, revision, dimensions, normalization, or task type, use separate vector indexes or store profile metadata to manage migrations. Do not swap a runtime bean to a different model and keep writing vectors into the old index.

## 11. Observability and what to record

A production adapter must provide enough telemetry to investigate latency, quotas, errors, and vector quality.

| Category | Data to monitor |
|---|---|
| Request | Model ID, input count, token estimate, dimensions, batch ID |
| Response | Actual model, vector count, dimensions, usage if provided |
| Latency | Connection time, provider processing time, total request time |
| Error | HTTP status, exception class, provider request ID, retry count |
| Capacity | Batch size, queue depth, concurrency, rate-limit events |
| Correctness | Vector count mismatch, index mismatch, dimension mismatch, non-finite values |
| Cost | Prompt/input tokens, total tokens, and cost per provider pricing |

Do not log full document content or API keys. Use controlled request IDs and document IDs for tracing. If content contains personal data or business secrets, log only approved operational metadata.

Spring AI provides observability for the Model API. Custom adapters must check how instrumentation is configured in the application; if calling an HTTP client directly without model instrumentation, add appropriate observations/metrics so visibility is not lost compared to official provider starters.

## 12. Contract testing the adapter

Do not just test that `embed` returns a float array. Test request mapping, response mapping, and error mapping using mocked responses.

| Test case | Expected result |
|---|---|
| Single input, single vector | Response contains one Embedding with index 0 |
| Multiple inputs, ordered response | Each vector matches its corresponding input |
| Multiple inputs, out-of-order response with index | Adapter sorts into input order |
| Response missing a vector | Throws NonTransientAiException |
| Response with duplicate or out-of-bounds index | Throws NonTransientAiException |
| Vector with wrong dimensions | Throws NonTransientAiException |
| Vector containing NaN or Infinity | Throws NonTransientAiException |
| Provider returns 400 or 401 | Does not auto-retry as a transient error |
| Provider returns 429 or 503 | Maps to TransientAiException for policy-driven retry |
| Network timeout or connection reset | Maps to transient error |
| Provider returns actual model ID | EmbeddingResponseMetadata preserves model ID |
| Provider returns usage | Usage is mapped with exact token counts |
| Request passes model/dimensions override | Adapter sends valid options or rejects unsupported ones |
| Empty or null document | Clear input error without sending meaningless requests |

Use `MockRestServiceServer`, WireMock, or an HTTP test server to verify request JSON and response JSON. With provider SDKs, use a mock transport or mock client at the adapter boundary. Beyond unit tests, run a controlled integration test against the real provider to verify authentication, endpoints, dimensions, model ID, and batch limits.

### Example checking vector ordering

~~~java
List<String> inputs = List.of("text A", "text B");

EmbeddingResponse response = embeddingModel.call(
    new EmbeddingRequest(inputs, null)
);

assertThat(response.getResults()).hasSize(2);
assertThat(response.getResults().get(0).getIndex()).isEqualTo(0);
assertThat(response.getResults().get(1).getIndex()).isEqualTo(1);
~~~

This test verifies that the adapter returns results in input order after processing provider indexes. You can also assert mocked vector values to ensure index 0 genuinely carries the vector for `text A`, not just the right count.

## 13. Common mistakes when implementing a custom EmbeddingModel

| Mistake | Consequence | Fix |
|---|---|---|
| Implementing only embed(String) and skipping call(...) | Fails Model contract and batch paths | Implement call(EmbeddingRequest) as the entry point |
| Relying on response order without reading index | Vectors can attach to the wrong Document | Sort by index and check duplicates/missing entries |
| Returning a vector list with missing elements | Documents get misaligned or ingestion fails late | Assert result count equals input count |
| Skipping dimension checks | Vector store rejects writes or searches inaccurately | Validate each vector before returning response |
| Calling the provider from dimensions() on every startup | Adds unnecessary latency and cost | Override dimensions when size is known |
| Swallowing provider errors and returning zero vectors | Produces plausible-looking but semantically wrong data | Throw typed exceptions; never fake successful vectors |
| Retrying all HTTP 4xx errors | Increases load without fixing request/auth errors | Distinguish transient vs non-transient |
| Not handling 429 | Batch ingestion fails en masse when hitting rate limits | Backoff, jitter, concurrency limits, and Retry-After |
| Ignoring EmbeddingOptions | Sends wrong model or dimensions | Map options explicitly; reject unsupported options |
| Dropping response usage | Cannot track provider cost | Map Usage whenever provider supplies it |
| Sharing one index across multiple model profiles | Mixes embedding spaces | Separate indexes or generations per profile |
| Logging API keys and request text | Leaks secrets or sensitive data | Redact headers/bodies and log safe metadata only |

## 14. Production readiness checklist for custom EmbeddingModels

- [ ] Defined provider request schema, endpoint, authentication, and model ID clearly.
- [ ] Implemented `call(EmbeddingRequest)` and mapped `EmbeddingResponse`.
- [ ] Handled `EmbeddingOptions.model` and `dimensions`.
- [ ] Preserved vector ordering according to provider `index`.
- [ ] Checked input count, duplicate/missing indexes, and null responses.
- [ ] Validated dimensions and finite float values before returning results.
- [ ] Overrode `dimensions()` when dimensions are known ahead of time.
- [ ] Decided how text is extracted from `Document` and `MetadataMode`.
- [ ] Supported batching within provider token/input limits.
- [ ] Mapped model and usage metadata when available.
- [ ] Classified `TransientAiException` vs `NonTransientAiException`.
- [ ] Configured retry, backoff, jitter, and timeouts at a single controlled layer.
- [ ] Bounded concurrency to respect provider quotas.
- [ ] Used a secret manager and log redaction.
- [ ] Tested request/response mapping, ordering, dimensions, errors, and retries.
- [ ] Tested integration with `VectorStore` and verified the embedding profile.

Implementing a custom `EmbeddingModel` is how you extend Spring AI to connect proprietary providers or runtimes while keeping a unified API for ingestion and retrieval. Treat `call(EmbeddingRequest)` as the contract boundary: map inputs and options completely, return an `EmbeddingResponse` with explicit order and metadata, validate vectors before returning, and classify errors so retries only happen when recovery is plausible. A solid adapter keeps `VectorStore` and upper services insulated from the HTTP/SDK details of each provider.

## 15. References

- [Spring AI 2.1.0 — Embeddings Model API](https://docs.spring.io/spring-ai/reference/api/embeddings.html): EmbeddingModel, EmbeddingRequest, EmbeddingResponse, EmbeddingOptions, batching, and dimensions.
- [Spring AI 2.1.x — EmbeddingModel Javadoc](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/embedding/EmbeddingModel.html): contract for call, embed, embedForResponse, getEmbeddingContent, and dimensions.
- [Spring AI 2.1.x — EmbeddingRequest Javadoc](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/embedding/EmbeddingRequest.html): input instructions and options.
- [Spring AI 2.1.x — EmbeddingResponse Javadoc](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/embedding/EmbeddingResponse.html): result list and response metadata.
- [Spring AI 2.1.x — EmbeddingResponseMetadata Javadoc](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/embedding/EmbeddingResponseMetadata.html): model and usage metadata.
- [Spring AI 2.1.x — AbstractEmbeddingModel Javadoc](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/embedding/AbstractEmbeddingModel.html): dimension caching and base implementation.
- [Spring AI 2.1.x — Retry](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/resilience/retry.html): TransientAiException, NonTransientAiException, retry, and backoff.
- [Spring Framework — REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html): RestClient and synchronous HTTP calls.
