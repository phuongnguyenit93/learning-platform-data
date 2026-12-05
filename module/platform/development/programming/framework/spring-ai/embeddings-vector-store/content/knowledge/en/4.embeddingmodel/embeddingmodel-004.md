# EmbeddingOptions and the Difference Between Default and Per-Request Options

A Spring AI application typically generates embeddings for many documents and queries. In most cases, the application wants every call to use the same model and the same vector representation rules. However, sometimes a pipeline needs to pass custom options for a single request, such as selecting a model or output embedding dimensionality supported by the provider. Spring AI expresses these settings via `EmbeddingOptions` and provider-specific option classes.

In the **SPRING_AI_EMBEDDINGS_VECTOR_STORE** module, understanding default options versus per-request options helps you configure `EmbeddingModel` intentionally, control API call behavior, and keep embedding data compatible with `VectorStore`. A small change such as switching models or dimensions can alter the vector space and affect all indexed data.

## 1. What Is EmbeddingOptions?

`EmbeddingOptions` is the abstraction describing the options used when requesting a model to generate embeddings. It enables Spring AI to pass settings related to the embedding process through a common API. Common properties may include the model name and output dimensions; the actual properties depend on the specific abstraction and provider.

Some providers offer their own options class, extending or adding parameters supported by their API. For example, the OpenAI integration provides `OpenAiEmbeddingOptions` to represent model, dimensions, and API-specific fields. Other providers may have different option types and property sets.

Distinguish three concepts:

- **`EmbeddingModel`:** the component that executes embedding requests and returns results.
- **`EmbeddingOptions`:** the set of options passed with a request at the general abstraction level.
- **Provider-specific options:** specialized options for an integration, used when controlling provider-specific capabilities.

`EmbeddingOptions` is not where text content is stored, nor is it the configuration of the vector store. Content is sent to `EmbeddingModel`; options determine how the provider processes the request; the returned vectors are then passed by the application into `VectorStore` or used in subsequent steps.

## 2. Default EmbeddingModel Options

Default options are the settings an application intends to apply to ordinary embedding calls. In Spring Boot, these values are typically configured under the active provider's namespace. For example, with OpenAI:

```yaml
spring:
  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
      embedding:
        model: text-embedding-3-small
        dimensions: 1536
```

In this Spring AI 2.x example, `model` and `dimensions` are the default choices for the OpenAI integration. In Spring AI 1.x, these properties typically resided under `spring.ai.openai.embedding.options`, such as `spring.ai.openai.embedding.options.model` and `spring.ai.openai.embedding.options.dimensions`. When upgrading to 2.x, the property structure moved to `spring.ai.openai.embedding.model` and `spring.ai.openai.embedding.dimensions`; check the upgrade notes for your exact version before changing configuration. If a provider or model does not support choosing dimensionality, you cannot force a different output size simply by adding a property.

When the application calls a simple method such as `embeddingModel.embed(text)` or `embeddingModel.embed(documents)`, Spring AI creates a request with empty call-level options; the provider implementation applies the model's default configuration. This is the right approach for standard document ingestion and query pipelines, where all vectors must be generated under the same configuration.

Default options should be treated as part of deployment configuration. When changing the model or dimensions, evaluate the impact on stored vectors, backend schema, and retrieval results. Therefore, manage these changes as versioned updates to the embedding pipeline rather than arbitrarily tweaking values in a running environment.

## 3. Per-Request Options

Spring AI allows passing options alongside an `EmbeddingRequest`. In that case, the request carries the content to embed and the set of options applicable to that specific call. With the OpenAI integration, runtime options in the request can override default model values. This is useful when an application has multiple embedding flows, needs to experiment with different models, or needs provider-specific capabilities for a particular task.

A general example using OpenAI's options API:

```java
import java.util.List;

import org.springframework.ai.embedding.EmbeddingRequest;
import org.springframework.ai.embedding.EmbeddingResponse;
import org.springframework.ai.openai.OpenAiEmbeddingOptions;

String text = "Vector store usage guide documentation.";

var requestOptions = OpenAiEmbeddingOptions.builder()
    .model("text-embedding-3-small")
    .dimensions(1536)
    .build();

EmbeddingRequest request = new EmbeddingRequest(
    List.of(text),
    requestOptions
);

EmbeddingResponse response = embeddingModel.call(request);
```

This snippet illustrates the shape of a request with custom options. The package and builder names here follow the OpenAI integration; exact API details should still be confirmed against the Spring AI version in use. In real applications, `embeddingModel` is a Spring-configured and injected bean.

When default options suffice, calling the simpler API is more concise. When per-request options are needed, construct `EmbeddingRequest` explicitly so readers can see which model or parameters are applied. Do not build a custom request for every paragraph if they all share the same default configuration; that adds code to maintain without providing any benefit.

## 4. Comparing Default and Per-Request Options

| Aspect | Default Options | Per-Request Options |
|---|---|---|
| Scope | Applies to standard calls of the configured model/integration | Bound to a specific `EmbeddingRequest` |
| Where declared | Application configuration, usually `application.yml` or profiles | When constructing the request in application code |
| Typical invocation | `embeddingModel.embed(text)` | `embeddingModel.call(request)` |
| Purpose | Keep behavior consistent for the main pipeline | Control a special flow or individual request |
| Change management | Via environment configuration and pipeline versioning | Via request-building logic and provider-supported capabilities |
| Primary risk | Changes can affect bulk calls and newly ingested data | Can produce vectors incompatible with the current index or hinder traceability if used indiscriminately |

Do not assume per-request options always override every default value under the exact same rules across all providers. The OpenAI integration documents a runtime-options mechanism that overrides default configuration; other integrations may support different field sets or merging rules. Check the documentation and test the specific provider, especially when passing only partial options.

To avoid ambiguity, if a request requires a specific model or dimensionality, declare the critical values explicitly in the request. Do not rely on the assumption that an omitted field will definitely inherit from default configuration unless the integration's documentation confirms that behavior.

## 5. Common Option Types

### Model

`Model` specifies the embedding model. Different models vary in supported languages, quality, latency, input limits, cost, and vector space. The model name is usually the most important attribute to keep stable across the pipeline.

During document ingestion, the model used to generate vectors must be compatible with the model used to turn questions into query vectors. If the two sides use different models, vector distances may lose meaningfulness even when output dimensions are equal.

### Dimensions

`Dimensions` specifies the number of elements in an embedding vector. Some APIs allow requesting an output dimensionality from a supported set of values. Dimensionality directly affects storage size, index memory, and compatibility with the backend's vector column.

With OpenAI, the `dimensions` option is only supported by models in the `text-embedding-3` family and newer. Do not assume this property works with every embedding model.

For example, if a PGvector column was created for 1536-dimensional vectors, 1024-dimensional vectors cannot be written into that column as if they had the same structure. If a provider supports reducing dimensions, the schema and index must be configured accordingly, and data must be embedded using that exact chosen dimensionality.

### Provider-Specific Properties

Providers may support additional parameters such as encoding format, user identifier, input type, task type, deployment, or endpoint. These properties do not necessarily exist in the generic `EmbeddingOptions`. Use them only when the integration in use publicly supports them and the documentation confirms their semantics.

Do not place a provider-specific property into shared application configuration merely because it is useful in one scenario. If the application needs to switch providers, keep business logic independent and place provider-specific parameters inside the corresponding integration's configuration or adapter.

## 6. Batching and Consistency Across Calls

Embeddings are commonly generated in batches to reduce network round-trips and take advantage of provider batch limits. A single request can contain multiple text segments; the provider returns one corresponding embedding for each input element. When batching, ensure the mapping between input texts and returned results preserves ordering per the API contract.

Batch size should be based on element count limits, total tokens, payload size, timeouts, and provider rate limits. Oversized batches can be rejected or increase wait times; undersized batches increase call count and overhead. These limits are characteristics of the provider and model and cannot be inferred from generic `EmbeddingOptions` alone.

In a consistent pipeline, pin the model and dimensions for each dataset/index. If multiple models serve different purposes, separate indices or namespaces and store pipeline version details in metadata or your data management system. This makes it clear which model and configuration generated each vector and enables regeneration when needed.

## 7. Combining Options with VectorStore

`EmbeddingModel` is responsible for generating vectors; `VectorStore` is responsible for storing and retrieving vectors alongside documents/metadata. The two components are linked through dimensionality and the embedding space. `VectorStore` does not automatically know which model or options produced a vector unless the application manages that metadata.

The ingestion and query flows must use compatible embedding configurations:

```mermaid
flowchart TD
    A[Model and dimensions configuration] --> B[EmbeddingModel]
    B --> C[Document vector]
    C --> D[VectorStore]
    E[User question] --> F[EmbeddingModel with compatible configuration]
    F --> G[Query vector]
    G --> D
    D --> H[Search results]
```

Suppose the system has stored one million document chunks using `text-embedding-3-small` with 1536 dimensions. If a request suddenly generates a query vector with a different model or different dimensions, search results may be semantically wrong or structurally incompatible. Keep the same embedding configuration for all data within the same index, or intentionally migrate the entire pipeline and data to a new version.

When changing models or dimensions, a controlled migration workflow typically includes:

1. Select the new model and dimensions; verify limits, quality, cost, and provider support.
2. Create a new index or storage area with the appropriate schema.
3. Re-embed source data with the new configuration and ingest it into the new index.
4. Run an evaluation question set, comparing retrieval quality, latency, and cost.
5. Switch the query flow to the new index after verification; record the configuration version for traceability.

## 8. Choosing the Right Option Scope in Practice

Prefer default options when the entire application uses one model and one vector size for the same dataset. This keeps configuration simple, observable, and prevents accidentally creating incompatible groups of vectors.

Pass per-request options only when there is a clear reason, for example:

- An experimental task comparing two models on the same set of questions.
- An independent pipeline using a different model and writing results to a separate index.
- A provider allowing per-request dimensions selection where the application has designed schemas accordingly.
- An integration supporting a specialized property required for a specific data type.

If the application runs multiple models, make explicit which model serves ingestion, which serves querying, and which index each maps to. You can encapsulate these choices in clearly named services or beans rather than scattering ad-hoc options throughout the codebase.

## 9. Verification and Diagnostics

When configuring embeddings, check the following:

1. Confirm the active model ID and provider in the current environment.
2. Observe actual dimensions from embedding results and compare them against the `VectorStore` schema.
3. Test calling a method using default options, then test a request with explicit options to confirm the integration applies values as expected.
4. Check input limits, batch size, rate limits, timeouts, and provider error handling.
5. Ensure documents and query questions use the same embedding configuration for a given index.
6. Evaluate retrieval quality using a test set of questions with expected results rather than only checking that the API returns vectors successfully.

Common errors include invalid model IDs, providers not supporting the requested dimensions, missing credentials, exceeding batch limits, or vectors having a different dimensionality than the schema. If request-level options do not take effect as expected, check whether the method being called accepts an `EmbeddingRequest` or only uses default options, and verify that the implementation supports that field.

## 10. Conclusion

`EmbeddingOptions` describes how an embedding generation request is executed. Default options suit primary pipelines requiring consistency and are typically declared in Spring Boot provider configuration. Per-request options are passed through `EmbeddingRequest` when a flow needs distinct behavior and the provider supports it. Either way, model and dimensions must remain consistent across document ingestion, query vector generation, and the `VectorStore` schema. Versioning options and evaluating before making changes helps semantic search systems maintain quality, compatibility, and predictable costs.

## Official References

- [Spring AI Embeddings Model API](https://docs.spring.io/spring-ai/reference/api/embeddings.html)
- [Spring AI OpenAI Embeddings](https://docs.spring.io/spring-ai/reference/api/embeddings/openai-embeddings.html)
- [Spring AI Upgrade Notes](https://docs.spring.io/spring-ai/reference/upgrade-notes.html)
