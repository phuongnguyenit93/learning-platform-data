# Dependencies for QuestionAnswerAdvisor and RetrievalAugmentationAdvisor

Spring AI provides two common integration approaches for injecting retrieval results into requests sent to a chat model: `QuestionAnswerAdvisor` and `RetrievalAugmentationAdvisor`. To use them, the application must declare the right advisor library, chat model, embedding model, and vector store adapter. The two advisors share similar goals yet belong to different modules, so understanding each dependency's role helps avoid missing classes, version conflicts, or configuring a pipeline lacking required beans at runtime.

This lesson focuses on preparing dependencies for a Retrieval-Augmented Generation application using Spring AI. The Maven and Gradle examples follow the artifact naming conventions of the Spring AI 1.x line. Choose a Spring AI version compatible with your project's Spring Boot version and consult the documentation for that exact version before upgrading, as starter names, packages, and APIs can change across release lines.

## 1. Distinguishing the Two Advisors Before Adding Dependencies

`QuestionAnswerAdvisor` is the direct RAG integration with `VectorStore`. The advisor searches using the question, fetches relevant documents, and augments the chat request context with them. It is a concise choice for Q&A flows with a relatively fixed single retrieval step.

`RetrievalAugmentationAdvisor` follows the Modular RAG approach. It orchestrates retrieval and context augmentation components through abstractions such as document retrievers, query augmenters, document joiners, and document post-processors. This enables the application to swap or compose pipeline steps as needed.

| Aspect | `QuestionAnswerAdvisor` | `RetrievalAugmentationAdvisor` |
|---|---|---|
| Primary library | `spring-ai-advisors-vector-store` | `spring-ai-rag` |
| Organization | Advisor queries `VectorStore` directly | Advisor orchestrates RAG components |
| Starting point | You already have a vector store and need context-augmented Q&A | You need to customize query understanding, retrieval, joining, or document processing |
| Orchestration level | Simple, fewer components | More flexible, composable across multiple components |
| Example retrieval component | `VectorStore` | `VectorStoreDocumentRetriever` |

The two advisors are neither AI models nor replacements for a vector store. They are orchestration components at the chat layer. The application still needs a chat model to generate answers, an embedding model to represent queries and documents, and a vector store or corresponding retrieval source.

## 2. Required Dependency Groups

A RAG application using Spring AI typically requires the following groups:

| Group | Example Dependency | Purpose |
|---|---|---|
| Version management | `spring-ai-bom` | Aligns versions across Spring AI modules |
| Chat model and embedding model | `spring-ai-starter-model-openai` or starter for the chosen provider | Provides `ChatModel`, `EmbeddingModel`, and provider connection configuration |
| Vector store | `spring-ai-starter-vector-store-pgvector` or starter for another vector store | Provides the adapter creating the `VectorStore` bean |
| Vector retrieval advisor | `spring-ai-advisors-vector-store` | Provides `QuestionAnswerAdvisor` |
| Modular RAG framework | `spring-ai-rag` | Provides `RetrievalAugmentationAdvisor` and related RAG abstractions |
| Storage infrastructure | JDBC driver, JDBC starter, or corresponding client | Connects to the selected storage system when required by the adapter |

Not every project needs all dependencies in the table. If you only use `QuestionAnswerAdvisor`, the `spring-ai-rag` library may not be needed. If you only use `RetrievalAugmentationAdvisor`, there is no need to add `spring-ai-advisors-vector-store` unless the application also uses `QuestionAnswerAdvisor` or another component from that module. Provider and vector store dependencies are still required in both cases.

### 2.1. BOM for Version Management

Spring AI modules depend on one another. Use the Spring AI BOM (Bill of Materials) so artifacts resolve to the same compatible version. Avoid manually setting different versions for `spring-ai-rag`, advisors, models, and vector stores.

Example `dependencyManagement` section in Maven:

```xml
<properties>
    <spring-ai.version>1.x.y</spring-ai.version>
</properties>

<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.ai</groupId>
            <artifactId>spring-ai-bom</artifactId>
            <version>${spring-ai.version}</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
```

`1.x.y` is a placeholder and should be replaced with the concrete version used in your project. Also check the compatibility matrix between Spring Boot and Spring AI for the release you are using. The BOM manages Spring AI dependency versions; it does not choose providers, create databases, or configure credentials.

## 3. Declaring Dependencies with Maven

The following example uses OpenAI as the provider for chat and embeddings, PostgreSQL with pgvector as the vector store, and prepares both advisors so the application can pick either flow:

```xml
<dependencies>
    <!-- ChatModel and EmbeddingModel -->
    <dependency>
        <groupId>org.springframework.ai</groupId>
        <artifactId>spring-ai-starter-model-openai</artifactId>
    </dependency>

    <!-- VectorStore using PostgreSQL and pgvector -->
    <dependency>
        <groupId>org.springframework.ai</groupId>
        <artifactId>spring-ai-starter-vector-store-pgvector</artifactId>
    </dependency>

    <!-- QuestionAnswerAdvisor -->
    <dependency>
        <groupId>org.springframework.ai</groupId>
        <artifactId>spring-ai-advisors-vector-store</artifactId>
    </dependency>

    <!-- RetrievalAugmentationAdvisor and RAG abstractions -->
    <dependency>
        <groupId>org.springframework.ai</groupId>
        <artifactId>spring-ai-rag</artifactId>
    </dependency>

    <!-- JDBC driver for PostgreSQL -->
    <dependency>
        <groupId>org.postgresql</groupId>
        <artifactId>postgresql</artifactId>
        <scope>runtime</scope>
    </dependency>
</dependencies>
```

This configuration snippet assumes the BOM has already been imported in `dependencyManagement`. If using MySQL, Redis, Milvus, Chroma, Elasticsearch, or another vector store, replace the pgvector dependency with the corresponding starter/adapter and declare the client or driver required by that adapter. If the chat provider and embedding provider differ, add the starter for each model you use.

In a Spring Boot project, DataSource configuration may be supplied by `spring-boot-starter-jdbc` or an appropriate data starter. Inspect the dependency tree of the adapter in use to see what is pulled in transitively, and declare directly the infrastructure libraries your application explicitly uses.

## 4. Declaring Dependencies with Gradle

With Gradle, you can import the BOM via `platform` and declare the modules similarly:

```groovy
dependencies {
    implementation platform("org.springframework.ai:spring-ai-bom:${springAiVersion}")

    implementation "org.springframework.ai:spring-ai-starter-model-openai"
    implementation "org.springframework.ai:spring-ai-starter-vector-store-pgvector"
    implementation "org.springframework.ai:spring-ai-advisors-vector-store"
    implementation "org.springframework.ai:spring-ai-rag"

    runtimeOnly "org.postgresql:postgresql"
}
```

Declare `springAiVersion` in your project's Gradle configuration file or in a version catalog, and set it to the chosen compatible version. With Gradle Kotlin DSL (`build.gradle.kts`), string syntax and property declarations differ slightly, though you still use `platform(...)` to import the BOM and `implementation(...)` for dependencies.

If the application only needs one advisor, keep only the dependency corresponding to that advisor. Adding both modules only makes sense when source code actually uses both or needs to compare both implementations within the same application.

## 5. Dependencies for Each Advisor

### 5.1. QuestionAnswerAdvisor

The direct dependency for `QuestionAnswerAdvisor` in the Spring AI 1.x line is:

```xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-advisors-vector-store</artifactId>
</dependency>
```

In addition to this library, the application needs:

- A `ChatModel` bean so `ChatClient` can call the LLM.
- A `VectorStore` bean configured using the storage provider's adapter.
- An embedding model compatible with the indexed vectors. The vector store adapter may use `EmbeddingModel` to vectorize queries or documents on insertion.
- Data already ingested into the vector store before Q&A begins.

Example advisor configuration:

```java
QuestionAnswerAdvisor questionAnswerAdvisor =
    QuestionAnswerAdvisor.builder(vectorStore)
        .searchRequest(SearchRequest.builder()
            .topK(5)
            .similarityThreshold(0.7)
            .build())
        .build();

ChatClient chatClient = ChatClient.builder(chatModel)
    .defaultAdvisors(questionAnswerAdvisor)
    .build();
```

In this example, `vectorStore` and `chatModel` are beans already configured by Spring. `topK` limits the maximum number of results; `similarityThreshold` sets the similarity threshold according to the vector store's interpretation. An appropriate threshold must be calibrated on real data, because similarity score is not the probability of an answer being correct.

When calling `chatClient.prompt().user(question).call().content()`, the advisor performs retrieval and augments the context with relevant content as configured. If you need to vary `SearchRequest` per request, you can configure the advisor at call scope according to the API of the version in use.

### 5.2. RetrievalAugmentationAdvisor

The direct dependency for the modular RAG framework is:

```xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-rag</artifactId>
</dependency>
```

If using `VectorStoreDocumentRetriever`, the application still needs a `VectorStore` and the vector store adapter dependencies. The RAG advisor does not supply a database, embedding provider, or indexed data on its own.

Example of creating a retriever from a vector store and passing it into the advisor:

```java
VectorStoreDocumentRetriever documentRetriever =
    VectorStoreDocumentRetriever.builder()
        .vectorStore(vectorStore)
        .similarityThreshold(0.73)
        .topK(5)
        .build();

RetrievalAugmentationAdvisor retrievalAdvisor =
    RetrievalAugmentationAdvisor.builder()
        .documentRetriever(documentRetriever)
        .build();

ChatClient chatClient = ChatClient.builder(chatModel)
    .defaultAdvisors(retrievalAdvisor)
    .build();
```

`RetrievalAugmentationAdvisor` provides an extension point for configuring Modular RAG steps. Depending on the problem, the application can add query augmenters to rewrite or expand queries, document joiners to merge results, document post-processors to filter/transform documents, and other retriever components. Not every pipeline needs all steps; start with an appropriate retriever and only add components when a specific requirement calls for them.

Package names, builder methods, and detailed configuration capabilities depend on the Spring AI version. Common imports in this API line include:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.rag.advisor.RetrievalAugmentationAdvisor;
import org.springframework.ai.rag.retrieval.search.VectorStoreDocumentRetriever;
import org.springframework.ai.vectorstore.VectorStore;
```

For `QuestionAnswerAdvisor`, common imports are:

```java
import org.springframework.ai.chat.client.advisor.vectorstore.QuestionAnswerAdvisor;
import org.springframework.ai.vectorstore.SearchRequest;
```

Use your IDE or Javadoc for the exact dependency version to confirm imports and API signatures when upgrading. If a class cannot be found, first check whether the artifact has been added to the classpath and whether the BOM shares the same version.

## 6. Runtime Configuration for Models and Vector Store

Declaring dependencies only adds libraries to the classpath. The application still needs connection settings for the model provider and vector store. The example below illustrates OpenAI with PostgreSQL/pgvector; check exact property names against the starter and version in use.

```yaml
spring:
  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
      chat:
        options:
          model: ${OPENAI_CHAT_MODEL}
      embedding:
        options:
          model: ${OPENAI_EMBEDDING_MODEL}
    vectorstore:
      pgvector:
        initialize-schema: true
  datasource:
    url: ${RAG_DB_URL}
    username: ${RAG_DB_USERNAME}
    password: ${RAG_DB_PASSWORD}
```

Environment variables holding credentials and connection addresses are supplied when running the application. Do not commit API keys or passwords to the repository. In production, manage secrets using the appropriate mechanism for your deployment environment.

With pgvector, the database must have the `vector` extension and the connecting user must have the required privileges. The `initialize-schema` flag is useful during experimentation or initializing a new environment; for production, manage schema changes with a migration workflow and proper database permissions. The storage column's vector dimensions must match the embedding model in use. When changing embedding models or dimensions, plan for re-indexing.

## 7. Choosing Dependencies by Scenario

| Scenario | Dependencies to Focus On |
|---|---|
| Using `QuestionAnswerAdvisor` with pgvector and OpenAI | `spring-ai-advisors-vector-store`, model starter, pgvector starter, and JDBC driver |
| Using `RetrievalAugmentationAdvisor` with a pgvector-based retriever | `spring-ai-rag`, model starter, pgvector starter, and JDBC driver |
| Using both advisors to compare or serve separate flows | Both `spring-ai-advisors-vector-store` and `spring-ai-rag`, plus model and vector store dependencies |
| Using Modular RAG with a custom retrieval source | `spring-ai-rag`, any Spring AI modules needed by the custom retriever, and the data source connection library |
| Changing the model provider | Replace or add the appropriate model starter, keep abstractions, and verify embedding compatibility |
| Changing the vector store | Replace the adapter/starter and corresponding driver; re-verify filters, metrics, deletion, and query behavior |

If you only want `QuestionAnswerAdvisor`, do not add `RetrievalAugmentationAdvisor` just because both mention "RAG". Likewise, using `RetrievalAugmentationAdvisor` does not require pulling in `spring-ai-advisors-vector-store` if you do not use that module.

Do not register both advisors as defaults on the same `ChatClient` without an explicit reason. Both may perform retrieval and context augmentation, leading to duplicate searches, duplicated evidence in prompts, or higher costs. If you need to compare them, create two separate configurations/clients or choose the advisor per business flow.

## 8. Verifying Dependencies After Declaration

After adding dependencies, confirm that Maven or Gradle resolved the right artifacts and that multiple Spring AI versions do not coexist.

With Maven:

```bash
mvn dependency:tree -Dincludes=org.springframework.ai
```

With Gradle:

```bash
./gradlew dependencies --configuration runtimeClasspath
```

You can quickly check for the following signs:

- `QuestionAnswerAdvisor` resolves from `spring-ai-advisors-vector-store`.
- `RetrievalAugmentationAdvisor` and RAG abstractions resolve from `spring-ai-rag`.
- The model starter creates `ChatModel` and `EmbeddingModel` beans for the configured provider.
- The vector store starter creates a `VectorStore` bean and connects to the storage backend.
- The JDBC driver or corresponding client is present on the runtime classpath.
- Spring AI modules are managed by the same BOM/version train.

Having the dependency tree display the right artifacts does not prove the system works end-to-end. Start the application with valid runtime configuration, confirm beans are created, ingest some test documents, and send a query to verify the actual retrieval flow.

## 9. Common Errors and Troubleshooting

| Symptom | Common Cause | How to Check |
|---|---|---|
| Cannot import `QuestionAnswerAdvisor` | Missing `spring-ai-advisors-vector-store` or using a package from a different version | Check dependency tree, artifact, and imports against Javadoc |
| Cannot import `RetrievalAugmentationAdvisor` | Missing `spring-ai-rag` or mismatched versions | Check BOM and runtime/compile classpath |
| `NoSuchMethodError` at runtime | Spring AI modules have mismatched versions or a transitive dependency overrode a version | Use BOM, inspect dependency tree, and remove unnecessary version overrides |
| Missing `ChatModel` bean | Model starter not added or provider configuration missing | Check starter, API key, and model configuration |
| Missing `VectorStore` bean | Adapter/starter not added or store configuration invalid | Check vector store dependency, DataSource/client, and auto-configuration |
| No retrieval results | No documents ingested, incompatible embeddings, overly strict filter, or threshold too high | Check vector count, metadata, model, and SearchRequest |
| Database connection error | Missing driver, wrong URL/credentials, extension not enabled, or database not ready | Check DataSource, permissions, extension, and database status |
| Advisor retrieves twice | Both advisors attached to the same chat flow | Check `defaultAdvisors` and per-request advisors |

When upgrading Spring AI, upgrade all modules along the same release train, then recompile and test the RAG flow. Do not fix classpath errors by arbitrarily pinning a separate version on a single artifact, as that can create runtime compatibility issues.

## 10. Environment Preparation Checklist

Before implementing advisors, verify the following items:

1. Selected compatible Spring Boot and Spring AI versions.
2. Imported the Spring AI BOM and did not pin mismatched versions for individual modules.
3. Selected chat model and embedding model providers; configured secrets via environment variables.
4. Selected a vector store and added the proper starter/adapter along with the required driver or client.
5. Added `spring-ai-advisors-vector-store` if using `QuestionAnswerAdvisor`.
6. Added `spring-ai-rag` if using `RetrievalAugmentationAdvisor`.
7. Verified `ChatModel`, `EmbeddingModel`, and `VectorStore` are configured as beans.
8. Confirmed embedding dimensions, search metrics, metadata filters, and indexed data compatibility.
9. Ran the dependency tree check and confirmed no conflicting Spring AI versions exist.
10. Tested ingesting documents and sending a question to verify the advisor retrieves evidence.

When dependencies and runtime configuration are properly prepared, `QuestionAnswerAdvisor` enables a quick start for vector-store-backed Q&A flows, while `RetrievalAugmentationAdvisor` provides the foundation for building modular RAG pipelines. Module selection should be based on the level of orchestration the application requires, while keeping model, vector store, and infrastructure dependencies in a consistent, compatible configuration.
