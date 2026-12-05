# Using Remote Embeddings Services via Supported Spring AI Integrations

Spring AI provides the `EmbeddingModel` abstraction so applications can generate vectors from text without depending directly on each provider's proprietary API. When using a remote embeddings service, the application sends content to a provider API such as OpenAI, Google, or Amazon Bedrock, receives the returned vectors, and passes them to `VectorStore` for storage and search.

In the `SPRING_AI_EMBEDDINGS_VECTOR_STORE` module, provider selection affects retrieval quality, supported languages, vector dimensions, input limits, latency, cost, and data governance requirements. Spring AI allows swapping implementations through a shared interface, though each provider still has distinct configuration details and behaviors that must be verified.

## 1. Flow for Calling a Remote Embedding Service

A provider integration typically consists of four parts:

1. **Provider starter or library:** adds the Spring AI implementation to the classpath.
2. **Connection settings:** API key, endpoint, project, region, or cloud authentication credentials.
3. **Model options:** model ID, dimensions, task type, metadata handling, and request limits.
4. **`EmbeddingModel`:** a bean auto-configured by Spring Boot or instantiated manually by the application. This bean executes the API call and maps results to Spring AI's common data types.

```mermaid
flowchart LR
    A["Spring Boot Application"] --> B["EmbeddingModel"]
    B -->|"HTTPS + credentials"| C["Remote Embeddings Service"]
    C -->|"Vector + response metadata"| B
    B --> D["VectorStore"]
    D --> E[("Vector Store")]
```

An application can call `EmbeddingModel` directly to generate vectors. In a `VectorStore` workflow, the vector store typically calls `EmbeddingModel` to generate embeddings both when adding documents and when receiving queries. As a result, document-processing code can depend on `VectorStore` and `EmbeddingModel` rather than calling each vendor's HTTP API directly.

Example of calling the common abstraction:

```java
import org.springframework.ai.embedding.EmbeddingModel;
import org.springframework.stereotype.Service;

@Service
public class TextEmbeddingService {

    private final EmbeddingModel embeddingModel;

    public TextEmbeddingService(EmbeddingModel embeddingModel) {
        this.embeddingModel = embeddingModel;
    }

    public float[] embed(String text) {
        return embeddingModel.embed(text);
    }
}
```

`embed(String)` returns a floating-point vector. When you need to process multiple texts at once or inspect response metadata, you can use `embedForResponse`, `EmbeddingRequest`, and `EmbeddingResponse` according to your Spring AI version's API. Actual batching capabilities depend on the provider's implementation and API limits.

## 2. Commonly Used Remote Service Integrations

Spring AI 2.1.x provides embedding integrations for multiple platforms. The table below highlights typical options; the list of starters, model IDs, and features may vary by version.

| Provider / service | Typical starter | Considerations |
|---|---|---|
| OpenAI | `spring-ai-starter-model-openai` | API key; embedding models such as `text-embedding-3-small` and `text-embedding-3-large`; configurable dimensions on supported model families |
| Google GenAI (Gemini Developer API) | `spring-ai-starter-model-google-genai-embedding` | API key; task type configuration for document retrieval, queries, and other tasks; includes multilingual models |
| Google Vertex AI | `spring-ai-starter-model-vertex-ai-embedding` | Google Cloud project, region, and credentials; suited for managing models via Google Cloud |
| Amazon Bedrock – Cohere | `spring-ai-starter-model-bedrock` | Uses AWS credentials and region; includes multilingual models; distinguishes input types for documents and queries |
| Amazon Bedrock – Titan | `spring-ai-starter-model-bedrock` | Uses AWS credentials and region; includes Titan text/image models; some implementations do not support batch embedding |
| Mistral AI | `spring-ai-starter-model-mistral-ai` | API key; `mistral-embed` for general text and `codestral-embed` for source code search |
| Azure OpenAI / Microsoft Foundry | `spring-ai-starter-model-openai` | Uses the OpenAI integration; configure the Azure endpoint and corresponding deployment, with no separate Azure OpenAI module in the current Spring AI line |
| OpenAI-compatible services | `spring-ai-starter-model-openai` | Can target a custom endpoint via base URL if the service implements the exact embeddings API expected by the client |

Other providers may appear in the ecosystem or as community-maintained integrations. Before choosing, check the Model Providers page and embeddings documentation for your exact Spring AI version to confirm the implementation, starter, and maintenance status.

In Spring AI 2.1.x, several auto-configurations are selected using top-level properties such as `spring.ai.model.embedding` or `spring.ai.model.embedding.text`. For example, OpenAI uses `openai`, Mistral uses `mistral`, Bedrock uses `bedrock-cohere` or `bedrock-titan`, while Google GenAI and Vertex AI use the `.text` property with their respective values. Check the exact properties for your provider and version; do not infer property names solely from starter names. If you need multiple implementations of the same type simultaneously, check the auto-configuration conditions and consider declaring explicit named beans.

## 3. Integrating OpenAI Embeddings

OpenAI provides embedding models for semantic search and text comparison tasks. Spring AI supports auto-configuration through the OpenAI starter.

Add the Maven dependency after importing the Spring AI BOM:

```xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-model-openai</artifactId>
</dependency>
```

Configure `application.yml`:

```yaml
spring:
  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
      embedding:
        model: text-embedding-3-small
        dimensions: 1536
        metadata-mode: EMBED
```

Key properties:

- `spring.ai.openai.api-key`: API key used for authentication. A dedicated key for embeddings can be set via `spring.ai.openai.embedding.api-key`.
- `spring.ai.openai.embedding.model`: embedding model to invoke.
- `spring.ai.openai.embedding.dimensions`: output vector dimensions, applicable only to models supporting this parameter, such as the `text-embedding-3` family.
- `spring.ai.openai.embedding.metadata-mode`: controls how `Document` content is extracted before sending. `EMBED` is the default mode in Spring AI documentation.
- `spring.ai.openai.embedding.base-url`: overrides the endpoint specifically for embeddings when chat and embeddings use different endpoints.

Do not assume all OpenAI models share the same dimension count. If you select `text-embedding-3-small` and request 1,536 dimensions as in the example, the vector column configuration in your vector store must also match 1,536 dimensions. When changing models or dimensions, plan to regenerate embeddings for already indexed data.

Example service using OpenAI without coupling to the specific provider:

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.embedding.EmbeddingModel;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.stereotype.Service;

@Service
public class KnowledgeIndexer {

    private final EmbeddingModel embeddingModel;
    private final VectorStore vectorStore;

    public KnowledgeIndexer(
            EmbeddingModel embeddingModel,
            VectorStore vectorStore) {
        this.embeddingModel = embeddingModel;
        this.vectorStore = vectorStore;
    }

    public void index(String text) {
        Document document = new Document(text);
        vectorStore.add(List.of(document));
    }

    public float[] previewEmbedding(String text) {
        return embeddingModel.embed(text);
    }
}
```

`VectorStore` uses the configured `EmbeddingModel` to generate vectors for both documents and queries. The example above assumes the application has a single matching `EmbeddingModel` bean and `VectorStore` bean.

## 4. Integrating Google GenAI and Vertex AI

Google has two common integration paths in Spring AI:

- **Google GenAI API:** authenticates with a Gemini Developer API key. Well suited for experimentation or API-key-based applications.
- **Vertex AI:** uses a Google Cloud project, region, and Google Cloud credentials. Well suited when your organization manages AI resources and access permissions on Google Cloud.

### Google GenAI via API Key

Add the starter:

```xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-model-google-genai-embedding</artifactId>
</dependency>
```

Configuration:

```yaml
spring:
  ai:
    google:
      genai:
        embedding:
          api-key: ${GOOGLE_API_KEY}
          text:
            model: text-embedding-004
            task-type: RETRIEVAL_DOCUMENT
            dimensions: 768
```

`task-type` describes the intended use of the embedding. Supported values can include `RETRIEVAL_DOCUMENT`, `RETRIEVAL_QUERY`, `SEMANTIC_SIMILARITY`, `CLASSIFICATION`, `CLUSTERING`, `QUESTION_ANSWERING`, and `FACT_VERIFICATION`. Choose the appropriate task type per provider documentation and verify whether separate configurations can be passed for documents versus queries in your `VectorStore` flow.

The `text-multilingual-embedding-002` model is an option worth evaluating when data spans multiple languages. Do not conclude a model handles Vietnamese well solely from a multilingual name; test it on your application's Vietnamese queries and documents.

### Google Vertex AI

Add the dedicated starter:

```xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-model-vertex-ai-embedding</artifactId>
</dependency>
```

Configure project and region:

```yaml
spring:
  ai:
    vertex:
      ai:
        embedding:
          project-id: ${GOOGLE_CLOUD_PROJECT}
          location: ${GOOGLE_CLOUD_LOCATION}
          text:
            model: text-embedding-004
            task-type: RETRIEVAL_DOCUMENT
            output-dimensionality: 768
```

The application must authenticate using Google Cloud credentials authorized to invoke Vertex AI. During development, Application Default Credentials can be used. In deployed environments, prefer a service identity mechanism suitable for your runtime platform; avoid bundling service account files containing private keys into images or repositories.

Google GenAI API and Vertex AI share some similar model and task concepts, but use different starters and connection properties. Do not copy properties verbatim from one integration to the other.

## 5. Integrating Amazon Bedrock: Cohere and Titan

Amazon Bedrock lets you invoke embedding models served through AWS. Spring AI uses the Bedrock starter and allows selecting the embedding model via top-level properties.

Add the dependency:

```xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-model-bedrock</artifactId>
</dependency>
```

### Cohere Multilingual Embeddings

Example configuration:

```yaml
spring:
  ai:
    model:
      embedding: bedrock-cohere
    bedrock:
      aws:
        region: ${AWS_REGION:ap-southeast-1}
      cohere:
        embedding:
          model: cohere.embed-multilingual-v3
          input-type: SEARCH_DOCUMENT
```

Spring AI can resolve credentials from the AWS credential provider chain, such as a local profile or an IAM role attached to the workload. If an environment requires explicit credentials, configure them through an organization-approved secret management mechanism. Never store access keys and secret keys directly in a committed `application.yml`.

Cohere supports distinguishing input text types. When indexing documents, the model can use `SEARCH_DOCUMENT`; when embedding search queries, it may require `SEARCH_QUERY`. This is a key characteristic of retrieval models: document vectors and query vectors must be generated in the compatible manner specified by the provider. If your `VectorStore` integration does not support passing separate options for the two stages, verify the implementation's capabilities or design a custom adapter.

### Amazon Titan Embeddings

Titan is invoked through the same Bedrock starter by selecting a different model:

```yaml
spring:
  ai:
    model:
      embedding: bedrock-titan
    bedrock:
      aws:
        region: ${AWS_REGION:ap-southeast-1}
      titan:
        embedding:
          model: amazon.titan-embed-text-v2:0
```

Some Titan models support different content types, including text or image depending on the model. Spring AI documentation explicitly notes that the current Titan implementation does not support batch embedding, which affects bulk ingestion throughput and queue design. Verify the model ID, input types, and batching capabilities of your specific model before deployment.

`spring.ai.model.embedding` is the property that selects the Bedrock implementation in the examples above. The values `bedrock-cohere` and `bedrock-titan` correspond to two distinct model integrations; you cannot enable both at once by setting two values on the same property. If you need both in the same application, configure the implementations as separate beans and inject them with explicit qualifiers.

## 6. Integrating Mistral AI

Spring AI provides a Mistral AI starter configured via an API key. Two models highlighted in Mistral AI documentation are:

- `mistral-embed`: general-purpose embeddings for documents and natural language text, 1,024-dimensional vectors.
- `codestral-embed`: optimized for code search and source code content, 1,536-dimensional vectors.

Add the dependency:

```xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-model-mistral-ai</artifactId>
</dependency>
```

Configuration for general text:

```yaml
spring:
  ai:
    mistralai:
      api-key: ${MISTRALAI_API_KEY}
      embedding:
        model: mistral-embed
```

If you are building a code search system, consider evaluating `codestral-embed`:

```yaml
spring:
  ai:
    mistralai:
      api-key: ${MISTRALAI_API_KEY}
      embedding:
        model: codestral-embed
```

The two models produce vectors with different dimensions. When migrating a store from `mistral-embed` to `codestral-embed`, you must regenerate embeddings and update the vector store configuration. Never mix vectors from two models in the same index if they do not share the same embedding space.

## 7. Using Azure OpenAI and OpenAI-Compatible Endpoints

In the current Spring AI line, OpenAI models deployed on Azure/Microsoft Foundry are accessed through the OpenAI module. There is no longer a separate Azure OpenAI module in this integration line. The application configures the endpoint, credentials, and deployment name per Azure's guidance alongside Spring AI's OpenAI Embeddings configuration.

For third-party services or inference servers exposing an OpenAI-compatible API, you can use the OpenAI starter if the endpoint genuinely implements the embeddings API format expected by the Spring AI client. Example custom endpoint configuration:

```yaml
spring:
  ai:
    openai:
      embedding:
        base-url: ${EMBEDDING_API_BASE_URL}
        api-key: ${EMBEDDING_API_KEY}
        model: ${EMBEDDING_MODEL_NAME}
```

`base-url` must be the root endpoint expected by the client; do not arbitrarily append `/embeddings` if the library appends the path automatically. An OpenAI-compatible endpoint for chat does not necessarily support embeddings. Confirm that the server provides an embedding route, valid model names, matching request/response formats, authentication handling, and input limits.

The `spring.ai.openai.embedding.base-url` and `spring.ai.openai.embedding.api-key` properties can override the shared OpenAI configuration. This is useful when your chat model and embedding model use different endpoints or separate accounts.

## 8. Selecting a Provider Based on System Requirements

Do not select a provider based solely on vector dimensions or the results of a few test questions. Build an evaluation set representative of real-world data, then compare models using the same chunking pipeline and criteria.

| Criterion | Question to answer |
|---|---|
| Language | Does the model retrieve well on Vietnamese, English, and mixed terminology? |
| Quality | What Recall@k, MRR, or nDCG scores does it achieve on the test query set? |
| Vector size | Do the dimensions fit your vector database's limits and storage budget? |
| Input context | What is the per-input token limit and how does it handle long chunks? |
| Batching | Does the API accept multiple inputs per request; what are the item and token limits? |
| Latency | What are the p50/p95 response times under normal and high load? |
| Cost | What are the per-token/request prices, quotas, rate limits, and retry costs? |
| Data region | In which region are requests processed; does it meet data residency and processing rules? |
| Operations | What are the authentication mechanisms, IAM, credential rotation, SLAs, and incident support? |
| Replaceability | Can you switch models and re-index within an acceptable downtime window? |

For Vietnamese content, create query-passage pairs with varied phrasing. For example, a document may contain the phrase “register an account” while the query uses “create a new user”; the evaluation set should test whether the model ranks the right passage near the top. Include queries with no matching results to verify the system does not return passages that are only loosely similar.

Useful metrics include:

- **Recall@k:** how many relevant documents are found within the top-k results.
- **MRR:** the average reciprocal rank of the first relevant result.
- **nDCG:** evaluates ranking quality when multiple graded relevance levels exist.
- **Latency and cost per query:** measures time and cost per query under realistic load.

Similarity scores returned by a provider are not calibrated probabilities. Evaluate retrieval results with relevance judgments and verify end-to-end answer quality at the application layer if the system uses RAG.

## 9. Managing Models, Dimensions, and Index Lifecycle

A vector store should record metadata about the model and embedding configuration used to generate its vectors. At a minimum, capture:

- Provider and model ID.
- Vector dimensions.
- Version or date of configuration changes.
- Task type / input type if the provider distinguishes documents from queries.
- Metadata mode and text normalization rules.

Whenever you change the provider, model, task type, or preprocessing logic, treat it as a new embedding version. Old vectors may no longer be compatible in representation space, even when two models share the same dimension count. A typical migration workflow involves creating a new index, re-embedding documents, testing retrieval, shifting traffic, and then cleaning up the old index.

Do not swap a production model via a configuration property and keep querying against old vectors without evaluation. If the new model has different dimensions, the vector database may reject inserts/queries or require a schema change. If dimensions match, queries will still execute, yet search results can become semantically broken because the vectors inhabit two different spaces.

In systems with multiple providers, bind each `VectorStore` to a specific `EmbeddingModel` with clear bean names. Use `@Qualifier` to avoid injecting the wrong model. Every index must enforce a consistent embedding convention from data ingestion through query time.

## 10. Safe Operations and Cost Control

Because every remote embedding call incurs a network request, design your invocation strategy around service limits:

- **Protect credentials:** load API keys from environment variables or a secret manager, apply least privilege, and rotate regularly. Never commit keys to Git or expose them in logs or exception messages.
- **Batch within provider limits:** group multiple chunks in a single request when supported by the model, while respecting item, token, and payload size limits.
- **Controlled retries:** retry transient errors such as timeouts or HTTP 429 using exponential backoff and jitter. Do not retry indefinitely or retry non-recoverable 4xx errors such as invalid API keys, invalid model IDs, or malformed inputs.
- **Timeouts and concurrency:** configure timeouts, cap concurrent requests, and use queues for large indexing jobs to prevent saturating the application.
- **Versioned caching:** cache embeddings keyed by normalized content, model ID, and embedding options. When changing models or preprocessing, rotate the cache key.
- **Cost observability:** track input counts, tokens, batch sizes, retries, latency, errors by provider, and estimated spend. Do not log sensitive document content purely for debugging.
- **Data protection:** clarify which data may be sent to external providers, processing regions, retention policies, and terms of service before indexing internal data.

Spring AI offers shared retry settings under `spring.ai.retry.*`; providers may also expose their own timeout, retry, or connection options. Read the specific implementation's documentation to avoid overlapping retries across the SDK, Spring AI, and the HTTP layer. Retries should depend on error semantics and request idempotency.

## 11. Example: Verifying a Provider Before Connecting VectorStore

Before ingesting thousands of documents, test calling the model with a Vietnamese sentence and inspect the returned vector. You can write a small integration test:

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.ai.embedding.EmbeddingModel;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class EmbeddingProviderSmokeTest {

    @Autowired
    EmbeddingModel embeddingModel;

    @Test
    void shouldCreateVietnameseEmbedding() {
        float[] vector = embeddingModel.embed(
            "Chính sách cấp quyền truy cập cho nhân viên"
        );

        assertThat(vector).isNotEmpty();
        for (float value : vector) {
            assertThat(Float.isFinite(value)).isTrue();
        }
    }
}
```

This is a smoke test that invokes the live service, so it requires valid credentials, model permissions, network connectivity, and quota. When running tests in CI, use a dedicated test account/model and monitor incurred costs. Also verify the actual output dimension and compare it against your vector store configuration before writing data.

After the smoke test, index a small batch of documents, run queries phrased differently from the source text, and inspect the top-k results. Scale up to the full dataset only once quality, cost, and latency meet your requirements.

## References

- [Spring AI – Embeddings Model API](https://docs.spring.io/spring-ai/reference/api/embeddings.html)
- [Spring AI – OpenAI Embeddings](https://docs.spring.io/spring-ai/reference/api/embeddings/openai-embeddings.html)
- [Spring AI – Google GenAI Text Embeddings](https://docs.spring.io/spring-ai/reference/api/embeddings/google-genai-embeddings-text.html)
- [Spring AI – Google Vertex AI Text Embeddings](https://docs.spring.io/spring-ai/reference/api/embeddings/vertexai-embeddings-text.html)
- [Spring AI – Amazon Bedrock Cohere Embeddings](https://docs.spring.io/spring-ai/reference/api/embeddings/bedrock-cohere-embedding.html)
- [Spring AI – Amazon Bedrock Titan Embeddings](https://docs.spring.io/spring-ai/reference/api/embeddings/bedrock-titan-embedding.html)
- [Spring AI – Mistral AI Embeddings](https://docs.spring.io/spring-ai/reference/api/embeddings/mistralai-embeddings.html)
- [Spring AI – Model Providers](https://docs.spring.io/spring-ai/reference/integrations/models/index.html)
- [Spring AI – Azure and Microsoft Foundry](https://docs.spring.io/spring-ai/reference/integrations/models/openai/azure.html)
