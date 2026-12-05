# Initializing an In-Memory Vector Store with EmbeddingModel

`SimpleVectorStore` is a simple implementation of the `VectorStore` interface in Spring AI. It stores vectors, document content, and metadata directly in the memory of the Java process, making it possible to experiment with embedding and similarity search flows without installing a separate vector database.

To initialize `SimpleVectorStore`, the application provides an `EmbeddingModel` bean. The store uses this model to generate vectors when adding documents and when searching with text queries. Then, the application can use the unified `VectorStore` interface to add documents, perform similarity search, and filter by metadata.

In the `SPRING_AI_EMBEDDINGS_VECTOR_STORE` module, `SimpleVectorStore` is well suited for learning how `EmbeddingModel`, `Document`, and `VectorStore` work together before moving to PGvector or another persistent storage backend.

## 1. How Does SimpleVectorStore Work?

`SimpleVectorStore` implements the `VectorStore` interface and stores records in a `ConcurrentHashMap`. Each entry is identified by a document ID and holds the content, metadata, and embedding vector.

Ingestion flow:

1. The application creates one or more `Document` instances with content and metadata.
2. The application calls `vectorStore.add(documents)`.
3. `SimpleVectorStore` uses the `EmbeddingModel` passed into the builder to generate a vector for each document.
4. The store saves the vector along with the content and metadata in memory.

Search flow:

1. The application sends a query via `SearchRequest`.
2. The store uses the same `EmbeddingModel` to convert the query into a query vector.
3. `SimpleVectorStore` computes cosine similarity between the query vector and the stored vectors.
4. The store returns up to `topK` matching documents, optionally applying a similarity threshold and metadata filter.

```mermaid
flowchart TD
    A["Document + metadata"] --> B["VectorStore.add()"]
    E["EmbeddingModel"] --> B
    B --> C["Embedding vector"]
    C --> D[("SimpleVectorStore in RAM")]
    Q["Query"] --> F["SearchRequest"]
    E --> F
    F --> G["Generate query embedding"]
    D --> H["Cosine similarity + metadata filter"]
    G --> H
    H --> I["Top-k Documents"]
```

The key point is that `VectorStore.add()` automatically invokes the embedding model. When using the search API with query text, the vector store also generates the query embedding automatically. The application does not need to call `embeddingModel.embed()` manually and pass vectors into `add()` in a typical flow.

## 2. Preparing Dependencies

`SimpleVectorStore` resides in Spring AI's common vector store module. The application needs the `spring-ai-vector-store` dependency and an `EmbeddingModel` implementation, such as OpenAI.

Maven example with the Spring AI 2.1.0 BOM:

```xml
<properties>
    <spring-ai.version>2.1.0</spring-ai.version>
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

<dependencies>
    <dependency>
        <groupId>org.springframework.ai</groupId>
        <artifactId>spring-ai-vector-store</artifactId>
    </dependency>

    <dependency>
        <groupId>org.springframework.ai</groupId>
        <artifactId>spring-ai-starter-model-openai</artifactId>
    </dependency>
</dependencies>
```

If your application already uses a different embedding provider, replace the OpenAI starter with the corresponding starter. Import the BOM so that all Spring AI modules use the same version. Spring AI 2.1.x requires Java 17 or later and Spring Boot 4.2.x; for older Spring Boot lines, choose a compatible Spring AI line.

Example configuration in `application.yml`:

```yaml
spring:
  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
      embedding:
        model: text-embedding-3-small
```

API keys should come from environment variables or a secret manager, never committed directly to the repository. If using a local provider, configure the endpoint and model according to the corresponding starter.

## 3. Initializing SimpleVectorStore with EmbeddingModel

`SimpleVectorStore` has a static builder that accepts an `EmbeddingModel`. You can declare the bean in a Spring configuration class:

```java
import org.springframework.ai.embedding.EmbeddingModel;
import org.springframework.ai.vectorstore.SimpleVectorStore;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class VectorStoreConfiguration {

    @Bean
    VectorStore vectorStore(EmbeddingModel embeddingModel) {
        return SimpleVectorStore.builder(embeddingModel).build();
    }
}
```

Spring Boot auto-configures the `EmbeddingModel` bean from the provider starter. When creating the `ApplicationContext`, Spring passes that bean into the `vectorStore(...)` method and registers `SimpleVectorStore` under the `VectorStore` interface type.

Declaring the bean as `VectorStore` keeps services dependent on the common abstraction. When switching to PGvector or another backend, services can continue using the same API; changes are mostly confined to bean configuration and dependencies.

If you need to call `SimpleVectorStore`-specific methods such as `save()` or `load()`, you can declare the concrete bean type:

```java
@Bean
SimpleVectorStore simpleVectorStore(EmbeddingModel embeddingModel) {
    return SimpleVectorStore.builder(embeddingModel).build();
}
```

In this case, the `SimpleVectorStore` bean can still be injected into parameters of type `VectorStore` because the class implements that interface. Register only one vector store bean for the same purpose to avoid injection conflicts.

## 4. Adding Documents and Generating Embeddings

Once the `VectorStore` bean is available, the application can create documents and add them to the store:

```java
import java.util.List;
import java.util.Map;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.stereotype.Service;

@Service
public class KnowledgeIndexer {

    private final VectorStore vectorStore;

    public KnowledgeIndexer(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    public void indexSampleDocuments() {
        List<Document> documents = List.of(
            new Document(
                "Employees must be granted permissions according to approved roles.",
                Map.of("category", "access-control", "source", "policy-001")
            ),
            new Document(
                "When an employee leaves the company, their account must be disabled.",
                Map.of("category", "identity-lifecycle", "source", "policy-002")
            )
        );

        vectorStore.add(documents);
    }
}
```

`add()` accepts a list of documents, generates embeddings for their content, and stores the vectors together with metadata. Metadata does not automatically replace the content to be embedded; it is stored for traceability or filtering during search.

If you need a stable identifier for a document, pass an explicit ID when creating the `Document`:

```java
Document document = new Document(
    "policy-003",
    "Access permission approval workflow.",
    Map.of("source", "access-policy")
);
```

In a real ingestion pipeline, manage consistent source IDs to identify, update, or delete the exact record. With `SimpleVectorStore`, data lives in a map keyed by document ID; do not rely on auto-generated IDs if the application needs to recognize the same document across multiple ingestion runs.

## 5. Similarity Search

After adding documents, you can search with `similaritySearch`:

```java
import java.util.List;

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

    public List<Document> search(String question) {
        SearchRequest request = SearchRequest.builder()
            .query(question)
            .topK(5)
            .similarityThreshold(0.70)
            .build();

        return vectorStore.similaritySearch(request);
    }
}
```

`topK(5)` requests at most five results. `similarityThreshold(0.70)` sets a similarity threshold for returned results. An appropriate threshold value should be evaluated on real data and queries; do not treat a single fixed number as a universal standard for every embedding model.

`SimpleVectorStore` uses cosine similarity for ranking. Because the implementation compares against vectors held in memory, search time grows with the number of vectors. This is an important characteristic when evaluating scalability.

## 6. Combining Metadata Filters

`SimpleVectorStore` also supports filter expressions on metadata. For example, searching only documents in the `access-control` category:

```java
SearchRequest request = SearchRequest.builder()
    .query("Who is allowed to access the system?")
    .topK(5)
    .filterExpression("category == 'access-control'")
    .build();

List<Document> results = vectorStore.similaritySearch(request);
```

Multiple conditions can be combined:

```java
SearchRequest request = SearchRequest.builder()
    .query("Permission grant workflow")
    .topK(5)
    .filterExpression("category == 'access-control' && source == 'policy-001'")
    .build();
```

Filters narrow down documents by metadata before consuming results. When moving to another vector store, verify the set of filter operators supported by that backend.

## 7. Saving and Reloading Data with JSON

By default, `SimpleVectorStore` holds data in the process's memory. When the application stops, the contents of the map no longer exist. To preserve a snapshot across runs, the class provides `save(File)` and `load(File)`; there is also a `load(Resource)` overload.

Example of saving a snapshot:

```java
import java.io.File;

simpleVectorStore.save(new File("data/knowledge-vectors.json"));
```

Loading the snapshot on application startup:

```java
import java.io.File;
import java.nio.file.Files;
import java.nio.file.Path;

Path snapshot = Path.of("data/knowledge-vectors.json");

if (Files.exists(snapshot)) {
    simpleVectorStore.load(snapshot.toFile());
}
```

`save()` serializes the store contents to JSON; `load()` reads the JSON data and restores it into memory. This is a simple snapshot mechanism, not a database with transactions, backups, replication, or multi-instance synchronization. The application must explicitly determine when to save, the file location, access permissions, and the recovery procedure.

The snapshot file may contain document content, metadata, and embedding vectors. Protect the file just like source data, restrict read/write permissions, and never store it in a public directory. If you need data durability or concurrent access from multiple instances, use an appropriate vector database.

## 8. Ensuring a Consistent EmbeddingModel

`SimpleVectorStore` receives an `EmbeddingModel` upon initialization. That model is used to generate vectors for both documents and query text. Vectors must reside in the same embedding space for similarity measurements to be meaningful.

Things to keep consistent:

- Use the same provider and model version for both document ingestion and searching.
- Do not change the embedding model and continue searching against old vectors without regenerating embeddings.
- Ensure the vector dimensions match the selected model.
- Keep text preprocessing rules and chunking strategies identical between ingestion and querying.
- When changing the model or embedding configuration, rebuild the snapshot/index from source documents.

If the application uses a remote embedding model, each document addition or text query search may trigger a request to the provider. Ingest data in batches, avoid redundant embeddings, and monitor provider costs and quotas.

## 9. Quick Testing with Spring Boot

You can write a small integration test to verify that the bean is initialized and the write/search flow works:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class SimpleVectorStoreIntegrationTest {

    @Autowired
    VectorStore vectorStore;

    @Test
    void shouldIndexAndRetrieveDocument() {
        vectorStore.add(List.of(
            new Document("Access permissions must be approved according to roles.")
        ));

        List<Document> results = vectorStore.similaritySearch(
            SearchRequest.builder()
                .query("Who approves access permissions?")
                .topK(1)
                .build()
        );

        assertThat(results).isNotEmpty();
    }
}
```

The test above invokes a real embedding model, so it requires provider configuration, credentials, and network connectivity if using a remote service. In CI, use a test account or a mock/stub embedding model to avoid external quota and cost dependencies.

## 10. Limitations of SimpleVectorStore

`SimpleVectorStore` is designed for testing and demonstration purposes, not for production. Key limitations include:

- Data lives in the heap of a single process; memory grows with the number and size of vectors as well as content/metadata.
- Cosine similarity search compares against all stored vectors without using a dedicated vector index such as HNSW or IVF.
- There are no transactions, replication, sharding, or synchronization mechanisms across multiple instances.
- Data is lost when the process stops if the application does not explicitly save and load JSON snapshots.
- JSON snapshots do not replace a database's backup, migration, and disaster recovery strategy.
- Embedding requests still depend on `EmbeddingModel`; an in-memory store does not eliminate provider latency or cost.

Therefore, use `SimpleVectorStore` to learn the API, build demos, write tests, or validate a small pipeline. When data must persist long-term, be accessed concurrently by multiple instances, meet operational requirements, or support fast queries at scale, migrate to a dedicated vector store such as PGvector.

## 11. Adoption Workflow

1. Choose a provider and configure an `EmbeddingModel` bean.
2. Add the `spring-ai-vector-store` module and create a `SimpleVectorStore.builder(embeddingModel).build()` bean.
3. Prepare `Document` instances with appropriate content and metadata needed for traceability/filtering.
4. Call `VectorStore.add()` so the store generates embeddings and saves documents in memory.
5. Search using `SearchRequest`, tuning `topK`, thresholds, and filters against a test query set.
6. If data must persist across runs, explicitly call `save()` and `load()` with a protected snapshot file.
7. Evaluate vector count, heap usage, latency, and embedding costs.
8. Move to a dedicated vector database when the application grows beyond demo or testing scope.

`SimpleVectorStore` clearly illustrates how `EmbeddingModel` and `VectorStore` collaborate: the model creates vectors, the store holds vectors alongside documents, and search runs via cosine similarity. Once you grasp this flow, the application can switch to another storage backend while keeping most of the logic working with `Document` and `VectorStore`.

## References

- [Spring AI 2.1.0 – Vector Databases and SimpleVectorStore](https://docs.spring.io/spring-ai/reference/api/vectordbs.html)
- [Spring AI 2.1.x API – SimpleVectorStore](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/vectorstore/SimpleVectorStore.html)
- [Spring AI 2.1.x API – EmbeddingModel](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/embedding/EmbeddingModel.html)
- [Spring AI 2.1.0 – Project Setup](https://docs.spring.io/spring-ai/reference/getting-started.html)
