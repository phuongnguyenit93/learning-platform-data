# Reading Dimensions, Model Information, and Token Usage from Responses

When an application generates embeddings, the returned vectors are only part of the result. To operate semantic search reliably and control costs, the application also needs to know how many dimensions each vector has, which model processed the request, and what token usage the provider reported.

In Spring AI, **EmbeddingModel** provides the vector generation API. Convenience methods such as **embed(String)** return vectors directly; when you need to inspect additional details from the call, the application can use **embedForResponse(List<String>)** to obtain an **EmbeddingResponse**. This response contains a list of **Embedding** objects and **EmbeddingResponseMetadata**, from which you can read the model name along with usage data supplied by the provider.

This information is directly tied to the quality and cost of the **SPRING_AI_EMBEDDINGS_VECTOR_STORE** module. Dimensionality must match the vector storage configuration, the model name helps trace embedding changes, and token usage supports estimating cost during batch document ingestion or query processing.

## 1. Request and Response Flow of EmbeddingModel

The application sends texts to **EmbeddingModel**. Spring AI forwards the request to the implementation matching the configured provider, receives the vectors and metadata, and wraps them in an **EmbeddingResponse**.

~~~mermaid
flowchart TD
    A["Input text list"] --> B["EmbeddingModel"]
    B --> C["EmbeddingRequest"]
    C --> D["Provider embedding"]
    D --> E["Vector for each text"]
    D --> F["Model and usage info"]
    E --> G["EmbeddingResponse"]
    F --> G
    G --> H["Embedding.getOutput()"]
    G --> I["EmbeddingResponseMetadata"]
    H --> J["Dimensions and vector data"]
    I --> K["Model name and token usage"]
~~~

### 1.1. Common Invocation Methods

**EmbeddingModel** provides methods suited for different needs:

| Method | Result | When to Use |
|---|---|---|
| **embed(String)** | A **float[]** array | Only need the vector for a single text |
| **embed(List<String>)** | List of vectors | Need to process multiple texts without response metadata |
| **embed(Document)** | A **float[]** array | Need to generate a vector from the content of a Document |
| **embedForResponse(List<String>)** | **EmbeddingResponse** | Need vectors, model info, and usage |
| **call(EmbeddingRequest)** | **EmbeddingResponse** | Need to control the request with specific EmbeddingOptions |

The **embed(...)** methods are convenient for business flows that only need vectors. However, when inspecting model information or token usage, use the full response. Keeping only the **float[]** array leaves the application without the response object to read metadata for that call.

### 1.2. Components Inside EmbeddingResponse

An **EmbeddingResponse** contains a list of results and shared response metadata. Each **Embedding** element corresponds to one input in the batch request.

| Component | Information | How to Use |
|---|---|---|
| **response.getResults()** | List of Embeddings | Iterate over results for each text |
| **embedding.getOutput()** | Float array of the vector | Read the vector and determine dimensionality |
| **embedding.getIndex()** | Corresponding input position | Match results to texts in the batch |
| **embedding.getMetadata()** | Result-specific metadata if present | Read additional info per implementation |
| **response.getMetadata()** | EmbeddingResponseMetadata | Read shared metadata for the call |
| **metadata.getModel()** | Model name reported by the provider | Log and trace the model |
| **metadata.getUsage()** | Provider usage | Track reported tokens |

Not every provider returns every field. Applications must handle cases where metadata or usage data is absent.

## 2. Reading Vector Dimensions

Dimensionality is the number of elements in the vector array. If an embedding looks like:

~~~text
[0.12, -0.08, 0.31, 0.44]
~~~

then that vector has four dimensions. In Java, you can get the dimensionality using the array's **length** property:

~~~java
float[] vector = embedding.getOutput();
int dimensions = vector.length;
~~~

This is the actual dimensionality of the vector generated during that call. When processing batches, verify that all vectors in the same batch share the same dimensionality. Under a consistent model and embedding configuration, vectors must generally have the same size to be stored in the same vector column and compared in the same space.

### 2.1. Distinguishing Dimensions and Token Count

Vector dimensionality and input token count are two different quantities:

- **Dimensionality** is the length of the output vector array. It depends on the embedding model's architecture or configuration.
- **Token count** is the number of units the model's tokenizer uses to represent the input text. It depends on the content and tokenizer.

A longer text typically consumes more tokens, but that does not proportionally lengthen the output vector. For example, two texts of different lengths can both produce 1,536-dimensional vectors if the model and output configuration are the same.

You cannot use the number of elements in a vector to infer billed tokens. Likewise, you cannot use token count to infer dimensionality.

### 2.2. Using EmbeddingModel.dimensions()

Spring AI provides the **EmbeddingModel.dimensions()** method to obtain vector dimensionality. However, the default implementation may call the embedding endpoint with a probe string to determine the size. When the size is already known, an implementation may override this method to return the value without calling the endpoint.

Therefore:

- Once you have a response, use **embedding.getOutput().length** to read the actual dimensionality of the generated vector.
- You can use **embeddingModel.dimensions()** when checking model configuration, but verify whether the specific implementation triggers an API request.
- Avoid calling the dimension-detection method repeatedly on every business request unnecessarily.

### 2.3. Why Does Dimensionality Matter to VectorStore?

A vector store needs to know vector size for storage and index construction. With PostgreSQL and PGvector, vector columns are typically declared with a specific dimensionality, such as **vector(1536)**. If the model returns vectors whose dimensionality differs from the schema, write or query operations can fail.

When changing the model or dimension configuration, check all of the following together:

1. Actual vector size returned by the model.
2. Vector column type and size in the database.
3. Index and metric configuration of the vector store.
4. Whether previously stored vectors belong to the same representation space as the new vectors.

If dimensionality changes, updating application configuration alone is not enough. You typically need to create an appropriate schema or index and re-embed existing data. Never mix vectors from two models or two incompatible spaces in the same index simply because they share the same dimensionality.

## 3. Reading Model Information from Metadata

**EmbeddingResponseMetadata** provides shared information attached to the response by the implementation/provider. The model field can be read via:

~~~java
String modelName = response.getMetadata().getModel();
~~~

The model name in metadata identifies the implementation or model that the provider reports processed the request. This is helpful when investigating retrieval quality, comparing costs, or spotting changes after an upgrade.

### 3.1. Configured Model Name vs. Response Model Name

An application may configure a model name, deployment, or alias. The provider may echo back the actual model name in metadata or omit this field. Distinguish:

- **Configured model:** the value the application requests in configuration or EmbeddingOptions.
- **Response model:** the **getModel()** value returned by the provider in metadata.
- **Deployment version:** version or revision information if supplied separately by the platform.

Do not assume **getModel()** always contains the complete version or revision. With deployment aliases, the response name may identify only the deployment without specifying exact model weights. When reproducibility is needed, also record application configuration, dependency versions, provider, endpoint/deployment, and deployment timestamp appropriately.

### 3.2. Common Metadata vs. Provider-Specific Metadata

Spring AI provides a common abstraction for reading model and usage information. Some providers also return proprietary metadata such as request IDs, token breakdowns, or extra fields. You can access the native usage object via **Usage.getNativeUsage()** when deep inspection is needed.

Proprietary metadata depends on the SDK and provider. Casting to a provider-specific class increases application coupling to that implementation. Do so only when you genuinely require a field absent from the common API, and guard the cast with type checks.

## 4. Reading Token Usage

In Spring AI, **EmbeddingResponseMetadata.getUsage()** returns a **Usage** object if the implementation provides usage data. Common fields include:

| Method | Meaning |
|---|---|
| **getPromptTokens()** | Reported input token count |
| **getTotalTokens()** | Total tokens reported for the request |
| **getCompletionTokens()** | Tokens generated in completion, generally not the primary metric for embeddings |
| **getNativeUsage()** | Provider's native usage object if available |

For embeddings, the model produces vectors rather than generating reply text. Thus, the important usage figure is usually the input text tokens. However, Spring AI's shared field names are designed to span multiple model types; how providers map usage into these fields can vary.

### 4.1. Usage May Be Absent

Not every implementation reports token usage. Depending on the provider, API version, and deployment type, **getUsage()** may return **null**, or certain fields inside usage may lack values.

When reading usage, check for null before using it. Never assume a null value means the request consumed zero tokens. It may mean the provider did not send metrics or the adapter did not map them into the shared abstraction.

### 4.2. Batch Token Usage

When sending multiple texts in one request, usage metadata typically describes usage for the request or batch as reported by the provider. Do not divide total tokens by the number of texts and treat the result as the exact token count for each individual text.

If per-document cost attribution is needed, you can:

- Send controlled batch sizes and record total tokens alongside the input list.
- Use a compatible tokenizer to estimate tokens for each text prior to sending.
- Send texts individually when exact per-input usage is strictly required and the extra request overhead is acceptable.
- Reconcile total usage against the provider's invoice or dashboard.

Tokenizer estimates are useful for internal cost allocation, while provider-reported figures or billing invoices are the proper source of truth for reconciling actual spend.

### 4.3. Usage Is Not Equal to Cost

Token usage is an input to cost calculation, not the monetary charge itself. Cost also depends on the pricing schedule at the time of use, model, account tier, region, batching, discounts, or provider-specific policies.

To calculate cost, combine token usage with a versioned pricing table specifying the currency. Do not hardcode a fixed price in code if pricing can change. For self-hosted models, cost may also include CPU/GPU, memory, power, and infrastructure operations rather than API token billing.

## 5. Example: Reading Vector Dimensions, Model, and Token Usage

The following example uses **embedForResponse(...)** to fetch the full response for a batch. The code checks each vector's dimensionality, reads the model name, and handles cases where the provider omits usage.

~~~java
import java.util.List;

import org.springframework.ai.chat.metadata.Usage;
import org.springframework.ai.embedding.Embedding;
import org.springframework.ai.embedding.EmbeddingModel;
import org.springframework.ai.embedding.EmbeddingResponse;
import org.springframework.stereotype.Service;

@Service
public class EmbeddingDiagnosticsService {

    private final EmbeddingModel embeddingModel;

    public EmbeddingDiagnosticsService(EmbeddingModel embeddingModel) {
        this.embeddingModel = embeddingModel;
    }

    public void inspect(List<String> texts) {
        if (texts == null || texts.isEmpty()) {
            return;
        }

        EmbeddingResponse response = embeddingModel.embedForResponse(texts);
        var metadata = response.getMetadata();

        System.out.println("Reported model: " + metadata.getModel());

        Integer dimensions = null;
        for (Embedding embedding : response.getResults()) {
            float[] vector = embedding.getOutput();
            int currentDimensions = vector.length;

            if (dimensions == null) {
                dimensions = currentDimensions;
            } else if (dimensions != currentDimensions) {
                throw new IllegalStateException(
                        "Embedding vectors in one batch have different dimensions");
            }

            System.out.printf(
                    "Input index: %s, dimensions: %d%n",
                    embedding.getIndex(),
                    currentDimensions
            );
        }

        Usage usage = metadata.getUsage();
        if (usage == null) {
            System.out.println("Token usage is not available in this response.");
            return;
        }

        System.out.println("Reported input tokens: " + usage.getPromptTokens());
        System.out.println("Reported total tokens: " + usage.getTotalTokens());
    }
}
~~~

In this example:

1. **embedForResponse(texts)** sends a batch and returns an **EmbeddingResponse**.
2. **response.getMetadata().getModel()** reads the model name reported by the provider.
3. **getResults()** returns each embedding. **getOutput().length** reports the actual dimensionality.
4. **getIndex()** helps identify the corresponding input position in the batch.
5. **getUsage()** retrieves usage figures. If absent, the service logs an unavailable status instead of treating usage as zero.

This snippet uses **System.out** for illustration. In real applications, use a logger and metrics system to record model, dimensions, token usage, processing time, and input count. Avoid logging entire vectors or sensitive text.

## 6. Using Response Information to Operate VectorStore

Fields in the response can be used to govern ingestion and retrieval pipelines.

### 6.1. Verifying Schema Compatibility

Before writing data into a vector store, the application or deployment pipeline should verify that vector dimensions match the schema. With PGvector, the **vector(n)** type must match the size returned by the model. If multiple models exist, manage separate collections or tables for each compatible vector space.

### 6.2. Tracking Model Changes

Record both the configured model and response model along with the embedding timestamp. When a model or revision changes, you can compare retrieval quality before and after the change. If old and new vectors are incompatible, plan to regenerate embeddings and rebuild the index.

### 6.3. Tracking Tokens and Cost per Batch

Each batch can record text count, provider-reported total tokens, model, processing duration, and success status. From that data, engineering teams can:

- Estimate document ingestion cost by source or import run.
- Detect anomalous documents with high token counts.
- Compare cost across models or configurations.
- Tune batch sizes to balance throughput, request limits, and retryability.
- Track data growth trends and embedding budget.

If a provider does not return token usage, you can store tokenizer-estimated tokens and clearly tag the metric source as **estimated**. Never merge estimated counts with actual usage without distinguishing them.

### 6.4. Avoid Leaking Data in Logs

Vectors and input texts can contain business or personal data. Operational logs typically only need model, dimensions, token usage, input count, processing duration, request ID, and controlled document source identifiers. Do not log API keys, full contents, or raw vectors without explicit need and appropriate protection policies.

## 7. Common Pitfalls When Reading Metadata

| Symptom | Possible Cause | Remediation |
|---|---|---|
| Model name missing | Provider omits the model field or adapter does not map it | Record configured model and inspect native metadata if needed |
| Usage is null | Provider does not support or return token usage for the endpoint | Mark as unavailable; use a tokenizer to estimate if needed |
| Token count lower than expected | Provider reports usage per request, batch, or custom rules | Reconcile payload, tokenizer, and provider dashboard |
| Vectors in a batch have different dimensions | Inconsistent model/options or anomalous response | Halt batch write and inspect configuration/model |
| Error writing to PGvector | Vector size differs from **vector(n)** in schema | Compare actual vectors against schema/index |
| Model changed and search quality degrades | Old and new vectors are not in the same representation space | Re-embed and rebuild the corresponding index |
| Cost does not match token count | Confusing dimensions, estimated tokens, or outdated pricing tables | Separate metric sources and reconcile with the provider |

When errors occur, inspect the raw response and mapped metadata before jumping to conclusions. Never infer usage from dimensionality, never infer an exact version from the model name alone, and never treat missing metadata as zero.

## 8. Implementation Checklist

- Use **embedForResponse(...)** or **call(EmbeddingRequest)** wherever metadata needs to be read.
- Read actual dimensionality from **Embedding.getOutput().length**.
- Verify all vectors in a batch share the same dimensionality before writing to the store.
- Cross-check dimensionality against the vector store schema and index.
- Read the model name via **EmbeddingResponseMetadata.getModel()** and also record application configuration.
- Read usage via **EmbeddingResponseMetadata.getUsage()** after checking for null.
- Distinguish provider-reported token usage from tokenizer-estimated token counts.
- Never divide batch usage evenly to claim exact token counts for individual documents.
- Calculate cost from usage, model, and a versioned pricing table.
- Log necessary metadata without storing raw vectors or sensitive content unnecessarily.

## 9. Conclusion

Responses from **EmbeddingModel** contain valuable information beyond the vectors themselves. **Embedding.getOutput().length** tells you the actual dimensionality; **EmbeddingResponseMetadata.getModel()** reports the model name returned by the provider; **EmbeddingResponseMetadata.getUsage()** provides usage when supported by the implementation.

Dimensionality must match the vector store schema and index. Model metadata helps trace configurations and model changes. Token usage helps monitor consumption and estimate costs, though you must account for batch scope, provider support, and the difference between usage and monetary cost.

When applications systematically read, validate, and record these fields, engineering teams can catch vector incompatibility issues early, track model changes, and manage embedding costs much more reliably.

## References

- [Spring AI – Embeddings Model API](https://docs.spring.io/spring-ai/reference/api/embeddings.html)
- [Spring AI – EmbeddingResponseMetadata API](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/embedding/EmbeddingResponseMetadata.html)
- [Spring AI – Usage API](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/chat/metadata/Usage.html)
- [Spring AI – OpenAI Embeddings](https://docs.spring.io/spring-ai/reference/api/embeddings/openai-embeddings.html)
