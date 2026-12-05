# EmbeddingModel Contract and Its Relationship to the Model API

In Spring AI, `EmbeddingModel` is the application contract used to convert text into embedding vectors. This contract enables business code to invoke an embedding model through a unified API, while the specific integration handles communication with the provider's service or runtime. `EmbeddingModel` also participates in Spring AI's general Model API: it accepts a request, calls the model, and returns a structured response.

Understanding this contract helps you design clear boundaries between the application, Spring AI, and provider APIs. An application can use convenience methods to quickly obtain vectors, or work at the request/response level when options, metadata, and usage information are needed. When combined with `VectorStore`, the same embedding configuration must be applied consistently to both documents and queries.

After this lesson, you will be able to:

- Describe the role of EmbeddingModel in Spring AI architecture.
- Explain the relationship between EmbeddingModel, generic Model<I, O>, EmbeddingRequest, and EmbeddingResponse.
- Distinguish Spring AI's contract from provider-specific HTTP APIs or SDKs.
- Choose single embedding, batch embedding, or request/response methods based on your needs.
- Design a service layer, error handling, and tests without coupling business code directly to a provider.

## 1. Where Does EmbeddingModel Fit in the Architecture?

A semantic search application typically includes the following components:

- **Business application:** receives documents, questions, and decides how to process them.
- **EmbeddingModel:** converts text into vectors according to Spring AI's contract.
- **Embedding provider or runtime:** performs computation using the selected model, either in a cloud service or self-managed infrastructure.
- **VectorStore:** stores vectors alongside content and metadata, then searches for vectors close to a query.

The vector generation flow can be visualized as follows:

~~~mermaid
flowchart LR
    A[Spring application] --> B[EmbeddingModel]
    B --> C[Provider-specific adapter]
    C --> D[Model API or model runtime]
    D --> C
    C --> B
    B --> E[Embedding vector]
    E --> F[VectorStore or application]
~~~

EmbeddingModel defines how the rest of the application requests embeddings. The provider adapter translates that request into a request understood by the specific service or runtime, then converts the response back into Spring AI data types. With this boundary, business code does not need to construct URLs, authentication headers, JSON payloads, or provider-specific response parsing logic.

For example, an application can use an EmbeddingModel configured for a remote embedding service or an implementation connecting to a locally running model. The business layer still calls the same contract type, while connection details and configuration are decided at the integration layer.

## 2. Spring AI's General Model API

Spring AI defines a shared abstraction for interacting with models. The general contract can be understood in the following form:

~~~java
public interface Model<I, O> {
    O call(I request);
}
~~~

This is a simplified representation to illustrate the idea: a model accepts a request type I and returns a response type O. In the actual API, request/response types follow Spring AI's interfaces and structures.

Different model types specialize this contract:

| Contract | Input | Output | Purpose |
|---|---|---|---|
| ChatModel | Chat request | Chat response | Generate or exchange conversational content |
| EmbeddingModel | Embedding request | Embedding response | Convert text into vectors |
| ImageModel | Image generation request | Image response | Generate images according to implementation capabilities |

EmbeddingModel specializes the Model API for embedding tasks. Conceptually, its relationship is:

~~~java
public interface EmbeddingModel
        extends Model<EmbeddingRequest, EmbeddingResponse> {
    // Convenience methods for embedding.
}
~~~

This provides two benefits. First, embedding follows the same request/response pattern that Spring AI uses for other model types. Second, EmbeddingModel can offer convenience methods for common tasks, such as passing a string or a list of strings and receiving output vectors.

You should not think of the Model API as a single HTTP endpoint. It is a Java-layer abstraction in Spring AI. Provider HTTP APIs, RPC protocols, or SDKs sit underneath and are used by specific implementations.

## 3. The EmbeddingModel Contract

The EmbeddingModel contract focuses on one task: taking text content and returning its vector representation. Commonly used convenience methods include:

~~~java
float[] vector = embeddingModel.embed("Content to encode");

List<float[]> vectors = embeddingModel.embed(
    List.of("First segment", "Second segment")
);
~~~

The single-string method is suitable when the application needs an embedding for a single question or paragraph. The list-based method is suitable when processing multiple segments during ingestion or when reducing overhead by sending batches, depending on implementation capabilities and provider limits.

At the general contract level, EmbeddingModel also provides the `call(EmbeddingRequest)` operation returning an `EmbeddingResponse`. This approach is useful when the application layer needs to work with request options or retain response information rather than only extracting vector arrays.

### 3.1. Input: EmbeddingRequest and Options

EmbeddingRequest represents the input data and options of an embedding call. It can carry one or more strings to encode along with EmbeddingOptions suitable for the implementation.

Common options depending on the provider include:

- Model name or model deployment.
- Output dimensions if the model supports dimension selection.
- Encoding format or output data type.
- Provider-specific parameters.
- Batch limits or task-specific configuration.

Not all providers support the same set of options. An option is meaningful only when the corresponding implementation supports it and forwards it to the model API. If the application passes an unsupported option, the behavior may be rejection, ignoring it, or raising an error depending on the adapter; check the documentation of the implementation you are using.

### 3.2. Output: EmbeddingResponse

EmbeddingResponse is Spring AI's structured response. It contains the embedding results and metadata associated with the call. Each embedding result represents the vector of one input; the response may also hold additional information such as result indices or usage data returned by the provider.

When calling only the convenience method `embed(...)`, the application typically receives `float[]` arrays directly. This is simple for computation or further processing. When metadata, usage, or response details are needed, working at the request/response level is more appropriate.

Not every service returns complete usage or metadata information. An adapter may only map the fields that the provider supplies and the implementation supports. Applications should treat optional fields as data that may be absent.

### 3.3. Invariants to Verify

A protocol-level successful embedding call is not enough to guarantee the data fits your pipeline. Applications should verify:

- The number of returned vectors matches the number of inputs according to the batch contract.
- Each vector has the exact dimensionality expected by the active embedding profile.
- All components are finite numbers, with no NaN or infinity values.
- Result ordering matches the corresponding inputs according to the implementation contract.
- Document vectors and query vectors belong to compatible spaces.
- Normalization and distance metrics match the VectorStore configuration.

If dimensionality changes, the vector store schema and index must also be reviewed. Never silently insert vectors of a different dimension into the same collection.

## 4. EmbeddingModel and Provider Model APIs

There are two layers often broadly referred to as the "Model API":

1. **Spring AI's Model API:** a Java abstraction standardizing how applications invoke models through requests and responses.
2. **Provider's Model API:** the concrete interface exposed by the service or runtime, usually an HTTP endpoint or SDK.

For example, a remote service might require a JSON request containing a list of inputs, a model name, and options; the response might contain a list of vectors, indices, and usage. The corresponding EmbeddingModel implementation is responsible for translating between Spring AI's request/response types and the service's proprietary schema.

| Responsibility | Spring AI EmbeddingModel | Provider Model API |
|---|---|---|
| Data types | EmbeddingRequest, EmbeddingResponse, vector | JSON, protobuf, or provider-specific SDK types |
| Invocation | Java contract methods | HTTP, RPC, or SDK |
| Authentication | Configured via implementation/client | API key, token, workload identity, or custom mechanism |
| Options | Options supported by the implementation | Actual endpoint parameters |
| Errors | Translated by the adapter into Java-layer errors | HTTP status, protocol errors, or SDK errors |
| Results | Vectors and response in Spring AI types | Provider response schema |

An adapter does not give every provider identical capabilities. It only standardizes the shared contract and exposes access to specific capabilities supported by the implementation. When a specialized feature is needed, you may need to configure provider-specific options or use the provider's low-level API behind a controlled boundary.

### When to Use the Abstraction vs. Provider-Specific APIs?

Use EmbeddingModel when the application needs to generate vectors and wants to keep business code provider-independent. This is the right choice for most VectorStore ingestion and query flows.

Use a provider-specific API only when there is a specific requirement that the current abstraction cannot express, such as a specialized parameter, an extra response type, or a model administration operation. Place that specialized integration behind an internal interface so provider-specific types and errors do not leak into the rest of the application.

## 5. Using EmbeddingModel in a Spring Application

A service can receive EmbeddingModel via dependency injection and expose a simple internal API to business layers:

~~~java
import java.util.List;

import org.springframework.ai.embedding.EmbeddingModel;
import org.springframework.stereotype.Service;

@Service
public class TextEmbeddingService {

    private final EmbeddingModel embeddingModel;

    public TextEmbeddingService(EmbeddingModel embeddingModel) {
        this.embeddingModel = embeddingModel;
    }

    public float[] embedOne(String text) {
        if (text == null || text.isBlank()) {
            throw new IllegalArgumentException("Text must not be blank");
        }
        return embeddingModel.embed(text);
    }

    public List<float[]> embedBatch(List<String> texts) {
        if (texts == null || texts.isEmpty()) {
            throw new IllegalArgumentException("Texts must not be empty");
        }
        if (texts.stream().anyMatch(text -> text == null || text.isBlank())) {
            throw new IllegalArgumentException("Texts must not contain blank values");
        }
        return embeddingModel.embed(texts);
    }
}
~~~

This service takes responsibility for business-level input validation and delegates vector generation to EmbeddingModel. Provider configuration, credentials, and the specific model should be placed in the application configuration layer according to the starter/implementation documentation being used.

The example above illustrates how to call the contract without prescribing a model name or dimensionality. Those values depend on the implementation and must match both the embedding profile and the VectorStore schema.

### Using Request/Response When Detailed Information Is Needed

When passing options or preserving response metadata is required, the integration layer can call `call` with an EmbeddingRequest constructed from inputs and appropriate options:

~~~java
EmbeddingResponse response = embeddingModel.call(embeddingRequest);
~~~

`embeddingRequest` in this example is a request initialized according to the API and options of the Spring AI version in use. How the request is constructed depends on the constructors/builders provided in that version and the corresponding EmbeddingOptions type. After receiving the response, the application can read the embedding list and metadata returned by the implementation.

Do not convert the entire response into an internal type and discard usage information if the system needs cost tracking. Conversely, if you only need vectors to store in the vector store, the `embed(...)` method is usually cleaner and sufficient.

## 6. Batching, Input Size, and Performance

Batch embedding allows sending multiple text segments in a single call. It can reduce network requests and overhead, but batch size must respect the model API's limits. Limits may be measured by input count, total tokens, payload size, or a combination of these factors.

When processing large documents:

1. Split documents into chunks before embedding.
2. Group chunks into batches within provider limits.
3. Call EmbeddingModel to generate vectors for each batch.
4. Verify the output vector count and dimensionality.
5. Pair each vector with the right chunk, ID, and metadata.
6. Write to VectorStore in batches if the backend supports it.

Do not create unbounded batches simply because the method accepts `List<String>`. If a batch is too large, the provider may return limit errors, request timeouts, or cause high memory consumption. If a batch is too small, network overhead increases and throughput drops.

### Example of Grouped Batch Processing

~~~java
import java.util.ArrayList;
import java.util.List;

public class EmbeddingBatcher {

    public static <T> List<List<T>> partition(List<T> items, int batchSize) {
        if (items == null) {
            throw new IllegalArgumentException("Items must not be null");
        }
        if (batchSize <= 0) {
            throw new IllegalArgumentException("Batch size must be positive");
        }

        List<List<T>> batches = new ArrayList<>();
        for (int start = 0; start < items.size(); start += batchSize) {
            int end = Math.min(start + batchSize, items.size());
            batches.add(items.subList(start, end));
        }
        return batches;
    }
}
~~~

`batchSize` in the example is an application-chosen limit. The actual value must be based on provider limits, average token length, latency, and memory. In a production pipeline, use bounded retries and handle failed inputs individually rather than retrying the entire batch indefinitely.

## 7. Errors, Timeouts, and Model API Limits

Calling an embedding model is an external resource dependency when the model runs remotely. Potential failure scenarios include:

- Invalid credentials or insufficient permissions.
- Model/deployment does not exist or is not ready.
- Empty input, overly long input, or exceeding token limits.
- Batch exceeding request limits.
- Rate limits or exhausted quota.
- Network failures, DNS errors, or timeouts.
- Provider returning incomplete or malformed responses.
- Actual dimensionality mismatching the vector store configuration.

Applications should classify errors by recoverability. Authentication, model configuration, and invalid input errors typically require fixing configuration or data; immediate retries rarely solve them. Rate limits and transient errors can be retried with exponential backoff, jitter, and a maximum retry count. Timeouts should be tuned appropriately for batch size and SLA.

Do not retry indefinitely. Each embedding request can consume quota or incur cost per execution. If only a few inputs in a batch fail, consider isolating the failing inputs for separate handling while preserving the link between vectors and source documents.

### Operational Observability

Metrics to monitor include:

- Request count and number of embedded inputs.
- Token count or usage reported by the provider, if available.
- Average latency and high percentiles.
- Error rate by error type and provider.
- Retry, rate-limit, and timeout rates.
- Estimated cost by model/profile.
- Number of invalid or mismatched-dimension vectors rejected.

Logs should include request/correlation ID, model profile, and batch size for traceability. Avoid logging API keys, authentication tokens, or full sensitive document contents.

## 8. Testing the EmbeddingModel Contract

Tests should verify that the application uses the contract properly without depending on network access or provider accounts in every test.

### Unit Testing with Mocks

You can mock EmbeddingModel to verify that the service layer passes the right content and handles results properly:

~~~java
import static org.junit.jupiter.api.Assertions.assertArrayEquals;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.Test;
import org.springframework.ai.embedding.EmbeddingModel;

class TextEmbeddingServiceTest {

    @Test
    void delegatesTextToEmbeddingModel() {
        EmbeddingModel model = org.mockito.Mockito.mock(EmbeddingModel.class);
        float[] expected = new float[] {0.1f, 0.2f, 0.3f};
        when(model.embed("spring ai")).thenReturn(expected);

        TextEmbeddingService service = new TextEmbeddingService(model);
        assertArrayEquals(expected, service.embedOne("spring ai"));
        verify(model).embed("spring ai");
    }
}
~~~

This test verifies delegation and returned results. It does not verify semantic quality of the model or network communication with the provider.

### Integration Testing with Real Implementations

A separate suite of integration tests should verify:

- Model configuration and credentials are valid.
- Actual requests are accepted by the provider.
- Returned vectors have the expected dimensionality.
- Batch responses match input ordering per the implementation contract.
- Options such as model or dimensions are applied correctly when supported by the provider.
- Timeouts and provider errors are handled according to application policy.

Integration tests can use a test account or a locally running model. Do not make unit tests depend on remote services because results will be affected by network conditions, quotas, and provider availability.

### Testing Embedding Quality

Checking that vectors have the right dimensionality is not enough to conclude a model is suitable. Use a labeled set of sentence pairs or query-document pairs to measure how well it distinguishes relevant content. When changing models or revisions, compare Recall@k, MRR, or nDCG on the same dataset.

Do not test vectors by requiring exact numerical equality across calls if the provider does not guarantee determinism and bit-for-bit stability. Check structure, finiteness, dimensionality, and quality using business metrics.

## 9. Relationship Between EmbeddingModel and VectorStore

EmbeddingModel generates vectors. VectorStore manages storage of vectors, documents, and metadata, then provides similarity search operations. In a typical integration flow, VectorStore is configured with an EmbeddingModel to embed documents upon insertion and embed queries during search.

~~~java
vectorStore.add(documents);

List<Document> results = vectorStore.similaritySearch(
    SearchRequest.builder()
        .query(question)
        .topK(5)
        .build()
);
~~~

The snippet shows two operations at the VectorStore layer. The application does not need to manually call `EmbeddingModel.embed(...)` for each operation if the VectorStore implementation already manages the embedding step. If the application performs manual embedding and writes vectors through a low-level API, it must ensure queries go through the same embedding profile and processing rules.

Do not configure ingestion and query with two independent EmbeddingModels simply because both return the same dimensionality. They must be the same model/configuration or an encoder pair trained for compatibility. When changing models, re-embed documents or maintain a separate index for the new profile.

## 10. Common Design Mistakes

| Mistake | Consequence | Resolution |
|---|---|---|
| Calling provider APIs directly across multiple business layers | Provider SDK, schema, and error dependencies spread throughout | Place adapters behind EmbeddingModel or an internal interface |
| Extracting only float[] and discarding response metadata | Loss of usage information or metadata useful for operations | Use request/response when detailed tracking is needed |
| Assuming every provider supports the same options | Configuration may be silently ignored or rejected | Check the capabilities of the specific implementation |
| Sending unbounded batches | Rate limits, timeouts, or oversized payloads | Split batches according to input/token limits |
| Skipping dimensionality checks | Vectors mismatch schema or profile | Verify dimensions before writing to the store |
| Retrying all errors | Increases cost and worsens configuration errors | Classify errors and use bounded retries for transient failures |
| Using different models for queries and documents | Similarity scores become unreliable | Use compatible profiles and version your data |
| Mocking at every testing level | Configuration or provider communication bugs go undetected | Add controlled integration tests |

## Key Takeaways

- EmbeddingModel is the specialized Spring AI contract for converting text into vectors.
- EmbeddingModel connects to the generic Model<I, O> through the EmbeddingRequest and EmbeddingResponse pair.
- The `embed(...)` method is convenient when you only need vectors; request/response is useful when options and metadata are needed.
- Spring AI's Model API is a Java abstraction; the provider API is the concrete interface at the underlying integration layer.
- Not every implementation supports the same options, usage fields, or batch limits.
- VectorStore can use EmbeddingModel for both ingestion and querying; both sides must use compatible embedding profiles.
- Testing should include unit tests, controlled integration tests, and retrieval quality evaluation.
- Monitor latency, usage, errors, quotas, and cost to operate the embedding pipeline reliably.
