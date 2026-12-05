# Distinguish Shared Configuration from Provider-Specific Properties

When integrating Spring AI, an application may use an `EmbeddingModel` to generate vectors and a `VectorStore` to store and search those vectors. Spring AI provides shared abstractions so business code can call these components consistently. However, each model provider and each storage backend still has its own connection details, model names, options, and limits. Putting all properties into a single generic configuration group makes the application error-prone when switching providers or makes it hard to tell which settings actually take effect.

In the **SPRING_AI_EMBEDDINGS_VECTOR_STORE** module, you need to distinguish three layers: shared platform and application configuration; embedding-provider-specific configuration; and `VectorStore`-backend-specific configuration. Separating these layers keeps configuration clear, supports per-environment deployment, and lets you swap storage or model components with minimal impact.

## 1. What Does Shared Configuration Mean?

Shared configuration describes decisions belonging to the application or the Spring Boot platform that are not tied to a specific embedding service. For example:

- **Spring Boot database connection:** URL, username, password, and connection pool settings are typically placed under `spring.datasource.*` when the backend uses JDBC and Spring Boot's datasource.
- **Application document processing rules:** chunk size, overlap, input size limits, content normalization, and metadata fields to retain.
- **Application retrieval policy:** `top-k` result count, similarity threshold, and filters by tenant, document source, or effective status.
- **How the application uses Spring AI abstractions:** injecting `EmbeddingModel`, `VectorStore`, `Document`, and search APIs instead of coupling business logic directly to a vendor SDK.
- **Shared operational configuration:** profile layout, environment variables, secret management, logging, monitoring, and retry policies where supported by Spring AI or Spring Boot.

"Shared" does not mean every property keeps the same name across all Spring AI versions. You must distinguish Spring Boot properties, custom shared properties defined by your application, and properties exposed by Spring AI at the abstraction level. For instance, `app.rag.retrieval.top-k` may be a property defined by your own application; it does not automatically become a standard Spring AI property.

A useful rule of thumb is to put in the shared group only decisions that remain meaningful when changing providers. If a value only makes sense for a specific API or backend, put it in that component's configuration group.

## 2. Embedding-Provider-Specific Properties

`EmbeddingModel` is the abstraction used by document ingestion and query processing. The provider behind the abstraction can be an external API service, a locally running model, or an internal enterprise AI platform. Depending on the provider, required properties may include:

- **Connection and authentication details:** API key, endpoint, base URL, project, region, deployment, or provider-specific authentication credentials.
- **Model identifier:** model ID, deployment name, or model version to invoke.
- **Embedding options:** output dimensions if configurable by the API, task type, vector normalization, input handling, or model-specific parameters.
- **Service limits:** token limits, batch limits, rate limits, timeouts, and integration-level retry policies.

These properties cannot be carried over verbatim from one provider to another by default. One provider may require an API key and model ID; another may need an internal server address, a loaded model name, or a region. Even when two providers output vectors with the same dimension count, their embeddings still belong to different representation spaces.

Spring AI typically organizes properties under the specific integration's namespace. Illustrative example with OpenAI:

```yaml
spring:
  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
      embedding:
        options:
          model: text-embedding-3-small
```

In this configuration, `spring.ai.openai.*` belongs to the OpenAI integration. The model name and authentication setup must be checked against the Spring AI version and API in use. When moving to another integration, the application must configure the namespace, credentials, endpoint, and options required by the new integration; you cannot merely change the `model` value and assume the remaining properties stay valid.

## 3. VectorStore and Backend-Specific Properties

`VectorStore` is the abstraction for adding, deleting, and searching documents by vector. The backend implementing the abstraction determines how connections, data storage, indexing, and query execution work. With PGvector on PostgreSQL, backend-specific properties may include:

- Schema and table name for storing vectors.
- Dimensions of the vector column.
- Vector index type and distance metric.
- Whether to initialize the schema/table on application startup.
- Batch size when writing data and integration-specific options.

For example, `spring.ai.vectorstore.pgvector.*` is the namespace for the PGvector integration. PostgreSQL connection details are typically provided via Spring Boot's datasource, while table and index settings belong to PGvector:

```yaml
spring:
  datasource:
    url: ${VECTOR_DB_URL:jdbc:postgresql://localhost:5432/knowledge}
    username: ${VECTOR_DB_USERNAME:knowledge_app}
    password: ${VECTOR_DB_PASSWORD}
  ai:
    vectorstore:
      pgvector:
        initialize-schema: true
        dimensions: 1536
        index-type: HNSW
        distance-type: COSINE_DISTANCE
```

This is an illustrative configuration for a development environment. The value `dimensions: 1536` is only valid if the embedding model actually returns 1536-dimensional vectors. `initialize-schema: true` can be convenient during prototyping or initializing a fresh environment; for production, clearly decide how schema management and migrations are handled so the application does not alter data structures outside your controlled deployment process. Property names and supported enum values must match the exact Spring AI and PGvector starter version used by the project.

If replacing PGvector with another backend, properties for connection details, collection/index names, partitions, metrics, index types, or write policies may change. The `VectorStore` API keeps business calling code relatively stable, but it does not make operational configurations identical across backends.

## 4. Configuration Classification Table

| Group | Examples | Common Configuration Location | When Switching Provider/Backend |
|---|---|---|---|
| Spring Boot and environment | datasource URL, connection pool, profiles | `spring.datasource.*`, environment variables, secret manager | Keep if connection platform stays the same; update when changing database type or environment |
| RAG business rules | chunk size, overlap, top-k, retrieval threshold | Application-specific namespace, e.g. `app.rag.*` | Usually kept, though quality and cost should be re-evaluated |
| Embedding provider | API key, endpoint, model ID, region, model options | Provider namespace, e.g. `spring.ai.openai.*` | Must be reconfigured for the new provider |
| VectorStore backend | table, schema, dimensions, index, distance metric | Backend namespace, e.g. `spring.ai.vectorstore.pgvector.*` | Must be configured for the new backend; data migration may be needed |
| Operational configuration | retry, timeout, logging, metrics | Spring AI/Spring Boot config or application config | Check supported scope and behavior of the new integration |

Do not infer from group names that every property is automatically supported by Spring AI. Check the configuration documentation for your exact starter, version, and backend; values like chunk size or metadata filtering policies are typically managed by your application pipeline.

## 5. Example of Layered Configuration

An application using OpenAI to generate embeddings and PostgreSQL/PGvector to store vectors can split its configuration into three sections within `application.yml`: Spring Boot's datasource, the embedding provider, and the vector store backend. Application-managed RAG parameters are placed under their own namespace.

```yaml
spring:
  datasource:
    url: ${VECTOR_DB_URL}
    username: ${VECTOR_DB_USERNAME}
    password: ${VECTOR_DB_PASSWORD}
  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
      embedding:
        options:
          model: text-embedding-3-small
    vectorstore:
      pgvector:
        initialize-schema: false
        dimensions: 1536
        index-type: HNSW
        distance-type: COSINE_DISTANCE

app:
  rag:
    ingestion:
      chunk-size: 800
      chunk-overlap: 120
    retrieval:
      top-k: 5
      similarity-threshold: 0.72
```

The chunk size, overlap, top-k, and similarity threshold values above are initial examples only. Adjust them according to your data, model, backend, and evaluation results. In particular, similarity scores can have different scales and ordering directions depending on the metric and integration; do not apply a single fixed threshold across every system.

You can bind your application-specific configuration using `@ConfigurationProperties` so document processing code does not depend on provider property names:

```java
import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "app.rag")
public record RagProperties(
    Ingestion ingestion,
    Retrieval retrieval
) {
    public record Ingestion(int chunkSize, int chunkOverlap) {}

    public record Retrieval(int topK, double similarityThreshold) {}
}
```

Register the configuration class using `@ConfigurationPropertiesScan` or the appropriate enable mechanism in the application. Services can receive `RagProperties` via constructor injection, while `EmbeddingModel` and `VectorStore` are injected via Spring AI abstractions. That way, chunking and retrieval policies remain in application config; credentials and model names remain in provider config; and table and index parameters remain in backend config.

## 6. Managing Profiles, Environment Variables, and Secrets

Credentials should never be written directly into configuration files committed to Git. Use environment variables or your deployment platform's secret manager, such as `OPENAI_API_KEY`, `VECTOR_DB_PASSWORD`, and `VECTOR_DB_URL`. Default values should only be used for non-sensitive settings in development environments.

Profiles allow changing values per environment without modifying source code. For example, `application-local.yml` can enable schema initialization and point to a local database; `application-prod.yml` can disable automatic initialization, pull connection details and credentials from a secret manager, and use pool and monitoring settings suited to production load. Never let the production profile accidentally inherit a sample secret or a localhost endpoint.

When multiple providers or backends are needed in the same application, make it explicit which bean serves each flow. If multiple `EmbeddingModel` or `VectorStore` beans exist, configure dedicated beans, qualifiers, or purpose-built services; avoid relying on implicit initialization order for bean selection. Also, never log API keys, passwords, or authorization headers when diagnosing errors.

## 7. Notes When Changing Providers

Switching the embedding provider and switching the vector store backend are two independent changes. When changing the embedding provider, verify:

1. Dependencies/starters and auto-configuration behavior of the new integration.
2. Credentials, endpoint, model ID, region, and model options.
3. Output vector dimensions, input limits, supported languages, latency, and cost.
4. Retrieval quality across a representative set of test queries.

When changing the vector store backend, verify dependencies, connectivity, schema, table/collection names, indexes, distance metrics, metadata filters, batching, and backup/restore procedures. If the new backend cannot read the old data format or structure, plan an export, re-load, and record-count verification workflow.

In particular, vectors generated by two different embedding models are not automatically comparable. Even when the dimension count is the same, the vector spaces can differ. If switching embedding models, the safe approach is usually to re-embed all documents with the new model, write them to a corresponding index, test the results, and then switch query traffic to the new index. If only changing dimensions, the schema and vector index must be adjusted accordingly as well. Avoid mixing old and new vectors in the same search space without a verified compatibility design.

## 8. Configuration Verification Workflow

Before deploying, you can verify in the following order:

1. Confirm dependencies or starters match the selected embedding provider and vector store backend.
2. Cross-check property names against the documentation for the exact Spring AI version managed in the project.
3. Check the active profile and confirm environment variables/secrets are provided.
4. Start the application and verify `EmbeddingModel` and `VectorStore` beans are created properly; resolve any missing bean, wrong prefix, or conflicting configuration errors.
5. Generate a test embedding and verify the output dimension count; compare it with the backend's vector column configuration.
6. Add a `Document` with metadata, search using a semantically similar question, and verify results, filters, top-k, and response time.
7. Test document updates and deletions, behavior when the provider/backend is temporarily unavailable, and logs to ensure no secrets leak.

If the application does not pick up a property, verify the namespace, auto-configuration dependency, Spring AI version, and whether manual configuration caused the corresponding auto-configuration to back off. If vector writes fail due to a dimension mismatch, compare the actual embedding output against the VectorStore schema rather than merely changing a number in YAML.

## 9. Conclusion

Shared configuration should capture application and platform policies; embedding provider configuration should hold connection details, model IDs, and model-specific options; VectorStore configuration should describe the backend, schema, index, and retrieval metric. In Spring AI, `EmbeddingModel` and `VectorStore` create a useful abstraction boundary for application code, while each integration's property namespace reflects operational differences. Clear configuration layering, per-environment secret management, and embedding dimension compatibility checks make integration, provider changes, and system operations much easier to control.
