# Configuring MilvusVectorStore and Connection Components

**MilvusVectorStore** is the Spring AI adapter that connects the **VectorStore** abstraction to Milvus. The adapter accepts **Document** instances, uses **EmbeddingModel** to generate vectors, stores content and metadata in a collection, and performs similarity search when the application submits queries. To integrate properly, you must prepare the Milvus server, connection credentials, database/collection, dimensions, metric, and index matching your embedding model.

Spring AI provides two main configuration approaches: using Spring Boot auto-configuration with the **spring-ai-starter-vector-store-milvus** starter, or manually creating a **MilvusServiceClient** and passing it to the **MilvusVectorStore** builder. In both approaches, the application works against **VectorStore** for common operations like adding Documents and running similarity search. When Milvus-specific capabilities are required, the adapter also exposes access to the native client or **MilvusSearchRequest**.

## 1. Connection Architecture

Milvus is a vector database deployable in Standalone or Cluster mode. Java applications connect to Milvus via the client SDK. In Spring AI, MilvusVectorStore handles mapping between Document objects, embeddings, and Milvus data structures.

~~~mermaid
flowchart TD
    A["Source document"] --> B["Chunking"]
    B --> C["Document + metadata"]
    C --> D["EmbeddingModel"]
    D --> E["Vector embeddings"]
    C --> F["MilvusVectorStore"]
    E --> F
    F --> G["Milvus Java client"]
    G --> H["Milvus database"]
    H --> I["Collection / Partition"]
    I --> J["Vector index + scalar fields"]
    Q["Question"] --> M["EmbeddingModel"]
    M --> V["Query vector"]
    V --> F
    F --> J
    J --> R["Nearest Documents"]
~~~

Each component serves a distinct role:

| Component | Role |
|---|---|
| EmbeddingModel | Generates vectors for Document content and user questions |
| MilvusServiceClient | Connects to Milvus and sends operations via the SDK |
| MilvusVectorStore | Translates VectorStore API calls into Milvus insert, search, and delete operations |
| Database | Groups collections within a management scope |
| Collection | Holds schema and entities consisting of ID, content, metadata, and vector |
| Partition | Splits a collection into data subsets to bound operations |
| Vector index | Accelerates nearest-neighbor search by metric |
| Metadata filter | Filters entities by attributes such as tenant, source, document type, or status |

Spring AI handles application-layer integration. The Milvus server still requires infrastructure provisioning, authentication, resource allocation, and database/collection lifecycle management.

## 2. Preparing Milvus and Connection Details

### 2.1. Choosing a Deployment Mode

Milvus can run as:

- **Standalone:** suitable for development, testing, and moderate-scale systems.
- **Cluster:** suitable when scaling out and separating data, query, and coordination components.
- **Milvus-compatible service:** can be a managed service, with endpoints and credentials supplied by the provider.

The Spring application needs an endpoint reachable by the client. In common local deployments, the Milvus proxy listens on port 19530; production environments may use a different hostname, port, or URI.

### 2.2. Required Details

Before configuring Spring AI, prepare:

| Detail | Illustrative Example | Purpose |
|---|---|---|
| URI or host/port | http://localhost:19530 | Milvus proxy address |
| Username | app_user | Connection account when authentication is enabled |
| Password or token | Retrieved from secret manager | Client authentication |
| Database | default | Database containing the collection |
| Collection | knowledge_chunks | Storage location for Documents |
| Embedding dimension | 1536 | Vector dimensions of the model |
| Metric | COSINE | Similarity measurement method |
| Index type | IVF_FLAT | Search acceleration structure |

Do not use the default administrative account in production. Create a dedicated application user/service account with least-privilege permissions and store credentials in a secret manager or environment variables.

### 2.3. Verifying Connectivity Before Ingestion

The Milvus client communicates with the server over gRPC. Ensure that:

- DNS and network routes from the application to the Milvus endpoint work properly.
- The proxy port is open in firewalls, network policies, or service meshes.
- The URI uses the exact scheme and endpoint published by the provider.
- Credentials have permission to access the target database/collection.
- TLS is configured when connecting over untrusted networks or when required by the service.
- Connection and RPC timeouts fit network latency.

A successful connection alone does not prove the collection exists or is ready for search. Verify database, collection, schema, and index status separately.

## 3. Selecting the Right Spring AI Dependency

For Spring Boot auto-configuration in Spring AI 2.1.0, use the starter:

~~~xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-vector-store-milvus</artifactId>
</dependency>
~~~

Or with Gradle:

~~~groovy
dependencies {
    implementation 'org.springframework.ai:spring-ai-starter-vector-store-milvus'
}
~~~

Manage Spring AI versions with the BOM matching your Spring Boot version and other starters. The application also needs an EmbeddingModel implementation, such as from your project's chosen embeddings provider.

If configuring MilvusVectorStore manually without auto-configuration, the integration artifact is:

~~~xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-milvus-store</artifactId>
</dependency>
~~~

Do not manually add an arbitrary Milvus SDK version when the starter already manages a compatible dependency. If overriding the SDK is necessary, inspect the dependency tree and verify compatibility with the active Spring AI adapter.

## 4. Configuring via Spring Boot application.yml

### 4.1. Basic Configuration

Example configuration for a local Milvus instance, default database, knowledge_chunks collection, 1,536-dimensional vectors, and cosine metric:

~~~yaml
spring:
  ai:
    vectorstore:
      milvus:
        client:
          host: ${MILVUS_HOST:localhost}
          port: ${MILVUS_PORT:19530}
          username: ${MILVUS_USERNAME:root}
          password: ${MILVUS_PASSWORD}
        database-name: default
        collection-name: knowledge_chunks
        embedding-dimension: 1536
        index-type: IVF_FLAT
        metric-type: COSINE
        index-parameters: '{"nlist":1024}'
        initialize-schema: true
~~~

Configuration values are injected via environment variables. In production, passwords and credentials should be supplied by a secret manager rather than written directly in committed files.

In this example, 1536 is illustrative only. The dimension must match the actual vector length returned by EmbeddingModel. If the model produces 768-dimensional vectors or another size, configure that exact size and the corresponding collection schema.

initialize-schema defaults to false in current Spring AI. Only set it to true when you want the adapter to initialize the required schema automatically and the environment permits the application to do so. In production, manage schemas as a dedicated migration to prevent multiple instances from concurrently initializing or altering collection structure unexpectedly.

### 4.2. URI and TLS

If Milvus is accessed via a URI or requires TLS, use the corresponding client properties:

~~~yaml
spring:
  ai:
    vectorstore:
      milvus:
        client:
          uri: ${MILVUS_URI}
          token: ${MILVUS_TOKEN}
          secure: true
          connect-timeout-ms: 10000
          keep-alive-time-ms: 55000
          keep-alive-timeout-ms: 20000
~~~

When using a URI, do not simultaneously configure conflicting host/port values. Choose the credential type required by the Milvus instance: username/password or token. TLS certificate paths are only required when the deployment uses one-way or mutual TLS authentication.

Never commit passwords, tokens, or private keys to a repository. In production, use secret injection from the deployment platform; never log credentials when handling connection errors.

### 4.3. Key Properties

| Property | Meaning | Reference Default |
|---|---|---|
| database-name | Milvus database | default |
| collection-name | Collection storing vectors | vector_store |
| partition-name | Existing partition used for insert, delete, and search | Unset |
| initialize-schema | Allow adapter to initialize schema | false |
| embedding-dimension | Vector dimensions | 1536 |
| index-type | Vector index type | IVF_FLAT |
| metric-type | Similarity metric | COSINE |
| index-parameters | Index build parameters in JSON | {"nlist":1024} |
| id-field-name | ID field name | doc_id |
| auto-id | Use Milvus-generated IDs | false |
| content-field-name | Content field name | content |
| metadata-field-name | Metadata field name | metadata |
| embedding-field-name | Vector field name | embedding |

Common client properties include host, port, uri, username, password, token, secure, connect timeout, keep-alive settings, and TLS certificate paths. Check the configuration reference for your exact Spring AI version before overriding defaults.

## 5. Manual Configuration with MilvusServiceClient

When you need explicit control over client creation or are not using Spring Boot auto-configuration, create a MilvusServiceClient and pass it to the builder.

### 5.1. Creating the Client

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

import io.milvus.client.MilvusServiceClient;
import io.milvus.param.ConnectParam;

@Configuration
public class MilvusClientConfiguration {

    @Bean
    MilvusServiceClient milvusServiceClient() {
        String uri = System.getenv("MILVUS_URI");
        String username = System.getenv("MILVUS_USERNAME");
        String password = System.getenv("MILVUS_PASSWORD");

        ConnectParam connectParam = ConnectParam.newBuilder()
                .withUri(uri)
                .withAuthorization(username, password)
                .build();

        return new MilvusServiceClient(connectParam);
    }
}
~~~

This is the configuration approach for the current Spring AI adapter using MilvusServiceClient. If the environment has authentication disabled, configure the client with the provided endpoint and omit authorization. Do not leave default credentials in source code.

### 5.2. Creating MilvusVectorStore via Builder

~~~java
import org.springframework.ai.embedding.EmbeddingModel;
import org.springframework.ai.embedding.TokenCountBatchingStrategy;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.ai.vectorstore.milvus.MilvusVectorStore;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

import io.milvus.client.MilvusServiceClient;
import io.milvus.param.IndexType;
import io.milvus.param.MetricType;

@Configuration
public class MilvusVectorStoreConfiguration {

    @Bean
    VectorStore vectorStore(
            MilvusServiceClient milvusServiceClient,
            EmbeddingModel embeddingModel
    ) {
        return MilvusVectorStore.builder(milvusServiceClient, embeddingModel)
                .databaseName("default")
                .collectionName("knowledge_chunks")
                .embeddingDimension(1536)
                .indexType(IndexType.IVF_FLAT)
                .metricType(MetricType.COSINE)
                .indexParameters("{\"nlist\":1024}")
                .batchingStrategy(new TokenCountBatchingStrategy())
                .initializeSchema(true)
                .build();
    }
}
~~~

TokenCountBatchingStrategy splits the Document list into batches by token count prior to embedding. Choose another batching strategy if your application needs limits based on record count or request payload size. Dimensions, index type, metric, and index parameters must match the created collection schema.

The builder also lets you configure partitionName, autoId, ID/content/metadata/embedding field names, and an observation registry. Only configure a partition when that partition already exists and the application intends to scope operations to it.

## 6. MilvusClientV2 and MilvusServiceClient

The Milvus Java SDK currently offers the V2 API MilvusClientV2, whereas Spring AI 2.1.0's MilvusVectorStore builder accepts MilvusServiceClient from the client API currently used by the adapter.

These two client types belong to different APIs:

| Client | Characteristics | When to Use |
|---|---|---|
| MilvusServiceClient | Client directly accepted by current MilvusVectorStore.builder(...) | Integrating via Spring AI MilvusVectorStore |
| MilvusClientV2 | Current V2 API of the Milvus Java SDK | Direct integration using the native Milvus SDK V2 |

Do not pass MilvusClientV2 to a builder expecting MilvusServiceClient; the two types are not directly interchangeable. If a project requires capabilities only available in SDK V2, build a dedicated adapter using MilvusClientV2, or check whether a newer Spring AI version supports that client. Avoid casting or wiring both clients without a clear reason.

## 7. Collections, Schemas, and Vector Indexes

### 7.1. Database and Collection

A database is a container for collections. A collection resembles a table with a schema containing fields such as:

- Primary key / Document ID.
- Text content.
- Metadata.
- Vector embedding.

Under Spring AI MilvusVectorStore's defaults, the logical fields are typically named doc_id, content, metadata, and embedding. Field names can be customized via corresponding builder properties, provided the existing schema matches the adapter configuration.

### 7.2. Dimensions

The vector field's dimensions must match EmbeddingModel output. For example, if a model produces 1,536 dimensions, the vector field in the collection must declare exactly 1,536 dimensions.

Do not mix vectors from two models with different dimensions or representation spaces in the same vector field. If changing models or dimensions, plan for creating a new collection/index, re-embedding, and shifting traffic cleanly.

### 7.3. Metric

MilvusVectorStore supports COSINE, L2, and IP metrics:

| Metric | Meaning | Notes |
|---|---|---|
| COSINE | Measures cosine between two vectors | Usually fits semantic embeddings when the model recommends cosine |
| L2 | Euclidean distance | Smaller distance indicates closer vectors |
| IP | Inner product | Must align with how the model produces and normalizes vectors |

The metric must be consistent between the index and queries. Do not compare scores from two different metrics as if they shared the same scale.

### 7.4. Index Type and Index Parameters

Milvus supports multiple vector index types. With the current adapter defaults, IVF_FLAT is the default choice and indexParameters defaults to the JSON {"nlist":1024}.

nlist is the number of clusters created in an IVF index. At search time, nprobe determines how many clusters are probed. nlist belongs to index build configuration; nprobe is a query-time parameter.

Choose the index type based on data scale, recall requirements, latency, and memory. Different index types have distinct parameters; do not apply IVF_FLAT's JSON parameters to HNSW or another index type unless valid per Milvus documentation.

## 8. Schema Creation and Collection Management

### 8.1. Auto Schema Initialization

You can enable:

~~~yaml
spring:
  ai:
    vectorstore:
      milvus:
        initialize-schema: true
~~~

Or call initializeSchema(true) on the builder. In current Spring AI, schema initialization is not enabled by default. When enabled, the adapter can create the necessary collection structure if deployment conditions allow.

### 8.2. Schema Management in Production

In production, clearly assign responsibility for creating databases, collections, fields, and indexes:

- If the application auto-initializes, enable it only in a controlled provisioning workflow.
- If a DBA/platform team manages schemas, set initialize-schema: false and run migrations before starting the service.
- Do not let multiple application replicas execute schema migrations concurrently without a locking mechanism.
- Verify dimensions, metric, index type, and field names before starting ingestion.

Do not treat successful Spring context startup as proof that the collection has the proper index or is loaded for search. Implement dedicated health/readiness checks for Milvus.

### 8.3. Partitions

Partitions divide a collection into data subsets. Spring AI lets you configure partition-name to restrict insert, delete, and search operations to the specified partition. If left unset, the adapter uses Milvus's default behavior.

Partitions must be created and managed according to Milvus schema procedures. Never treat a partition name as tenant authorization; the application must still authenticate users and determine which partitions they may access. For multi-tenant data, design partitions or metadata filters so cross-tenant retrieval is impossible.

## 9. Adding Documents and Searching via VectorStore

Once the client and collection are configured, the application can use the VectorStore abstraction:

~~~java
import java.util.List;
import java.util.Map;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.stereotype.Service;

@Service
public class KnowledgeSearchService {

    private final VectorStore vectorStore;

    public KnowledgeSearchService(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    public void indexDocuments() {
        List<Document> documents = List.of(
                new Document(
                        "Milvus is a vector database supporting similarity search.",
                        Map.of(
                                "source_id", "milvus-intro",
                                "category", "database",
                                "language", "en"
                        )
                ),
                new Document(
                        "Spring AI provides the VectorStore abstraction for Milvus.",
                        Map.of(
                                "source_id", "spring-ai-guide",
                                "category", "framework",
                                "language", "en"
                        )
                )
        );

        vectorStore.add(documents);
    }

    public List<Document> search(String question) {
        SearchRequest request = SearchRequest.builder()
                .query(question)
                .topK(5)
                .similarityThreshold(0.70)
                .build();

        return vectorStore.similaritySearch(request);
    }
}
~~~

vectorStore.add(...) uses EmbeddingModel to generate vectors for content and write Documents to Milvus. similaritySearch(...) generates a query vector, searches the configured collection/partition, and returns matching Documents.

similarityThreshold must be calibrated for your model, metric, and adapter. Do not treat similarity scores as probabilities of a correct answer. If the returned list is empty, handle the no-results state at the business layer.

## 10. Metadata Filtering

MilvusVectorStore supports Spring AI's portable filter expressions. Example restricting results by language and document category:

~~~java
SearchRequest request = SearchRequest.builder()
        .query("How does Milvus store vectors?")
        .topK(5)
        .filterExpression("language == 'en' && category == 'database'")
        .build();

List<Document> results = vectorStore.similaritySearch(request);
~~~

Filters can also be constructed using the DSL:

~~~java
import org.springframework.ai.vectorstore.filter.Filter;
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;

FilterExpressionBuilder b = new FilterExpressionBuilder();
Filter.Expression filter = b.and(
        b.eq("language", "en"),
        b.eq("category", "database")
).build();

SearchRequest request = SearchRequest.builder()
        .query("Milvus vector search")
        .topK(5)
        .filterExpression(filter)
        .build();
~~~

Spring AI translates portable filters into equivalent Milvus expressions. Metadata must be stored with consistent field names and data types. When reading back numeric metadata, Gson may deserialize integers as Long and decimals as Double; handle them via Number or their actual types rather than casting everything to Double.

In multi-tenant applications, the tenant scope must come from the server-side security context. Never accept arbitrary filter expressions from clients, and never drop authorization conditions when a query returns no results.

## 11. MilvusSearchRequest and Backend-Specific Search Parameters

MilvusSearchRequest extends SearchRequest to configure Milvus-specific capabilities, including:

- nativeExpression: filter expression using Milvus syntax.
- searchParamsJson: JSON containing query parameters dependent on the index type.

Example with IVF_FLAT:

~~~java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.ai.vectorstore.milvus.MilvusSearchRequest;

// vectorStore is an injected VectorStore bean.
MilvusSearchRequest request = MilvusSearchRequest.milvusBuilder()
        .query("How to optimize search on Milvus?")
        .topK(5)
        .similarityThreshold(0.70)
        .searchParamsJson("{\"nprobe\":64}")
        .build();

List<Document> results = vectorStore.similaritySearch(request);
~~~

With IVF_FLAT, nprobe controls how many clusters are probed during search. Spring AI documentation notes that nprobe defaults to 1 if unspecified; this can lead to poor recall or fail to return expected results. The value 64 is illustrative only; benchmark on your actual data and workload.

When using nativeExpression, note that per the MilvusSearchRequest contract, it overrides filterExpression if both are set. Do not configure both assuming they will automatically be combined with AND.

Native filter example:

~~~java
MilvusSearchRequest request = MilvusSearchRequest.milvusBuilder()
        .query("Document retention policy")
        .topK(5)
        .nativeExpression("metadata['category'] == 'policy'")
        .searchParamsJson("{\"nprobe\":64}")
        .build();
~~~

Use native expressions only when Milvus-specific capabilities are genuinely required. For standard logic and portability across vector stores, prefer SearchRequest.filterExpression.

## 12. Batching and Ingestion Performance

When ingesting many Documents, avoid sending a single unbounded request. A batching strategy splits data into appropriately sized batches to reduce the risk of exceeding payload limits, timeouts, or memory pressure.

Builder example:

~~~java
MilvusVectorStore.builder(milvusServiceClient, embeddingModel)
        .batchingStrategy(new TokenCountBatchingStrategy())
        .build();
~~~

When choosing a batch size, consider:

- Content size and average token count per Document.
- Vector dimensions and size.
- Client/server request limits.
- Embedding generation and write latency.
- Concurrent load from other ingestion jobs.

Track succeeded Document counts, error counts, per-batch duration, and retries. For large jobs, checkpoint progress by source/version so failures can resume without creating duplicate records. Use stable IDs if the application needs idempotent upserts or precise chunk deletions.

## 13. Accessing the Native Milvus Client

When you need operations not exposed by VectorStore, you can obtain the native client from MilvusVectorStore:

~~~java
import java.util.Optional;

import org.springframework.ai.vectorstore.milvus.MilvusVectorStore;
import io.milvus.client.MilvusServiceClient;

public Optional<MilvusServiceClient> getNativeClient(
        MilvusVectorStore vectorStore
) {
    return vectorStore.getNativeClient();
}
~~~

The native client is useful for specialized operations such as inspecting collections, managing indexes, or running Milvus-specific queries. Encapsulate these operations in a dedicated administrative service rather than letting business controllers invoke the client directly.

If the application uses SDK V2 MilvusClientV2, treat that as a separate integration path. Keep a clean boundary between the client consumed by the Spring AI adapter and any V2 client managed directly by the application.

## 14. Operations, Security, and Observability

### 14.1. Securing Connections

- Use an application account with least-privilege permissions.
- Enable authentication in shared environments.
- Use TLS when connecting over untrusted networks or when required by the service.
- Manage passwords, tokens, and certificates via a secret manager.
- Restrict network access to the Milvus proxy.
- Never log credentials or sensitive content.

### 14.2. Readiness and Health Checks

An effective readiness check should verify:

- The Milvus endpoint is reachable.
- Credentials remain valid.
- Target database and collection exist.
- Collection is loaded and the index is ready as expected.
- Dimensions and metric match EmbeddingModel configuration.

Checking only that a TCP port is open is insufficient to conclude Milvus can serve vector queries.

### 14.3. Operational Metrics

Monitor at least:

- Connect, insert, search, and delete error rates.
- RPC latency and timeouts.
- Document/vector counts per collection and partition.
- Ingestion duration and batch retry counts.
- Search latency p50/p95/p99.
- Rate of queries returning empty results.
- CPU, memory, disk, and collection index/load status on the Milvus side.

When queries return empty results, check collection, partition, dimensions, metric, filters, and nprobe before concluding data is missing.

## 15. Common Pitfalls

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Cannot connect to Milvus | Wrong URI, host/port, or network policy | Check endpoint, DNS, firewall, and proxy port |
| Authentication failed | Incorrect username/password or token | Verify secret and account permissions |
| Builder rejects client | Passing MilvusClientV2 instead of MilvusServiceClient | Use the exact client type required by the adapter |
| Dimension error | embedding-dimension mismatches model | Confirm actual vector size and collection schema |
| Collection does not exist | Schema not created or initialize-schema is false | Provision the collection or enable controlled schema initialization |
| Search returns no results | Wrong collection/partition, overly strict filter, or data not loaded | Check query scope and collection load state |
| Low IVF_FLAT recall | nprobe too low | Use MilvusSearchRequest.searchParamsJson to tune nprobe |
| Native filter behaves unexpectedly | nativeExpression overrides filterExpression | Combine logic into a single properly formatted expression |
| Numeric metadata casting error | Integers deserialized as Long, decimals as Double | Handle via Number or exact expected type |
| Slow ingestion or timeouts | Batches too large or high Milvus load | Tune batching, concurrency, and timeouts |
| Wrong results after model change | Old and new vectors belong to different spaces | Create a new collection/index and re-embed |
| Partition not found | Partition name does not exist or misconfigured | Verify partition existence before binding to vector store |

## 16. Deployment Checklist

- Choose Milvus Standalone, Cluster, or a compatible managed service.
- Prepare endpoint, credentials, and TLS/network policies.
- Use the matching Spring AI starter and BOM.
- Configure EmbeddingModel and verify actual dimensions.
- Declare the proper database, collection, metric, and index type.
- Clarify schema ownership; initialize-schema defaults to false.
- Verify collection, partition, and index readiness before ingestion.
- Choose a batching strategy and size batches to data limits.
- Keep metadata schema consistent and build filters from authenticated data.
- Tune nprobe when using IVF_FLAT.
- Do not confuse MilvusClientV2 with MilvusServiceClient.
- Manage IDs, retries, ingestion checkpoints, and deletions by source/version.
- Monitor RPC errors, latency, collection state, and retrieval quality.

## 17. Conclusion

To configure **MilvusVectorStore**, a Spring AI application requires a running Milvus instance, an EmbeddingModel, a valid client connection, and a collection whose schema matches the vectors. The Spring Boot starter auto-configures most components; the builder suits cases needing explicit control over MilvusServiceClient, database, collection, dimensions, metric, index, and batching strategy.

Collections and vector indexes must be prepared with matching dimensions and metrics. initialize-schema is not enabled by default, so schema ownership should be clearly defined per environment. Metadata filters can use portable expressions; MilvusSearchRequest adds native expressions and search parameters to fine-tune Milvus-specific behavior.

By keeping the client type accurate, managing credentials securely, aligning schemas with EmbeddingModel, and monitoring collection/index state, applications can use Milvus as a vector backend through the VectorStore abstraction while retaining access to native APIs for specialized features.

## References

- [Spring AI 2.1.0 – Milvus Vector Store](https://docs.spring.io/spring-ai/reference/api/vectordbs/milvus.html)
- [Spring AI – MilvusVectorStore.Builder API](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/vectorstore/milvus/MilvusVectorStore.Builder.html)
- [Milvus 2.6 – Connect to Milvus Server](https://milvus.io/docs/v2.6.x/connect-to-milvus-server.md)
- [Milvus Java SDK 2.6 – About and Quick Start](https://milvus.io/api-reference/java/v2.6.x/About.md)
- [Milvus Java SDK 2.6 – Create Collection](https://milvus.io/api-reference/java/v2.6.x/v2/Collections/createCollection.md)
