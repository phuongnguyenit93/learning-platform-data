# Auto-Configuration and Manual Bean Declaration in Spring Boot

Spring AI integrates with Spring Boot through starters and the auto-configuration mechanism. When you add the right embedding provider or vector store starter, Spring Boot can automatically create the required beans for constructor injection in your application. When you need control over initialization, custom options, or integration with a component that is not auto-configured, you can declare beans manually using `@Configuration` and `@Bean`.

In the `SPRING_AI_EMBEDDINGS_VECTOR_STORE` module, two key beans are:

- `EmbeddingModel`: calls the embedding model to convert text into vectors.
- `VectorStore`: stores documents along with vectors and provides a similarity search API. When adding documents or searching, the vector store implementation typically uses the injected `EmbeddingModel` to generate vectors.

The examples below use OpenAI as the embedding provider and PGvector as the vector store. You can swap these two integrations for another provider and vector store supported by Spring AI; the bean configuration principles in Spring Boot remain the same.

## 1. How Does Spring Boot Auto-Configuration Work?

Auto-configuration is the mechanism by which Spring Boot detects libraries on the classpath, reads configuration, and registers matching beans in the `ApplicationContext`. Auto-configuration classes are loaded from starter libraries. They commonly use conditions such as:

- `@ConditionalOnClass`: applies only when the required class or library is on the classpath.
- `@ConditionalOnProperty`: applies only when a property has a matching value.
- `@ConditionalOnBean`: applies only when a dependent bean already exists.
- `@ConditionalOnMissingBean`: creates a default bean when the application has not already provided one.

Thanks to these conditions, a starter can supply default configuration while still allowing application customization. When you add the OpenAI starter, Spring AI can create `EmbeddingModel` and configure it from `spring.ai.openai.*`. When you add the PGvector starter, Spring AI can create `VectorStore` based on `DataSource`, `JdbcTemplate`, `EmbeddingModel`, and the `spring.ai.vectorstore.pgvector.*` properties.

Auto-configuration does not mean external services appear automatically. The application still needs the right dependencies, valid connection details, an API key if required by the provider, and a PostgreSQL instance with the PGvector extension installed. Beans are only created when the necessary conditions are satisfied.

A typical Spring Boot application does not need to add `@EnableAutoConfiguration` separately if the main class already uses `@SpringBootApplication`, because this annotation already includes auto-configuration.

## 2. Prepare Dependencies and Versions

Spring AI provides a BOM to manage module and starter versions in sync. You should import the BOM and then declare dependencies without specifying individual versions for each starter.

Maven example for OpenAI EmbeddingModel and PGvector VectorStore:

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
        <artifactId>spring-ai-starter-model-openai</artifactId>
    </dependency>

    <dependency>
        <groupId>org.springframework.ai</groupId>
        <artifactId>spring-ai-starter-vector-store-pgvector</artifactId>
    </dependency>

    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-jdbc</artifactId>
    </dependency>

    <dependency>
        <groupId>org.postgresql</groupId>
        <artifactId>postgresql</artifactId>
        <scope>runtime</scope>
    </dependency>
</dependencies>
```

This example follows the Spring AI 2.1.x line; this line requires Spring Boot 4.2.x and Java 17 or later. If your application uses Spring Boot 3.x, pick a Spring AI line compatible with your Boot version and verify artifact names in the upgrade guide. Do not mix starters from different Spring AI lines in the same application.

If using Gradle, declare the corresponding BOM and starters:

```groovy
dependencies {
    implementation platform("org.springframework.ai:spring-ai-bom:2.1.0")
    implementation "org.springframework.ai:spring-ai-starter-model-openai"
    implementation "org.springframework.ai:spring-ai-starter-vector-store-pgvector"
    implementation "org.springframework.boot:spring-boot-starter-jdbc"
    runtimeOnly "org.postgresql:postgresql"
}
```

In an application that already has JDBC via another data starter, inspect the dependency tree before adding it again. For a different vector store, replace the PGvector starter with the starter for that storage backend. If the application needs RAG answer generation, add a `ChatModel` starter; embedding and vector retrieval operations alone do not require a chat model.

## 3. Auto-Configuration for EmbeddingModel and PGvector

Once the two starters are added, configure embedding provider credentials and PostgreSQL connection details in `application.yml`.

```yaml
spring:
  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
      embedding:
        model: text-embedding-3-small
    vectorstore:
      pgvector:
        dimensions: 1536
        distance-type: COSINE_DISTANCE
        index-type: HNSW
        initialize-schema: true
        max-document-batch-size: 1000
  datasource:
    url: ${DB_URL:jdbc:postgresql://localhost:5432/knowledge}
    username: ${DB_USERNAME:postgres}
    password: ${DB_PASSWORD}
```

Meaning of the values above:

- `spring.ai.openai.api-key`: API key for Spring AI to call the embedding service. You can use `spring.ai.openai.embedding.api-key` if you need a separate key for embeddings.
- `spring.ai.openai.embedding.model`: selects the embedding model. `text-embedding-3-small` can produce 1,536-dimensional vectors under the default configuration in this example.
- `spring.datasource.*`: JDBC connection details for PostgreSQL. You can use environment variables or your deployment environment's secret manager.
- `dimensions`: number of dimensions for vectors in the PGvector table. The value must match the vectors generated by the model.
- `distance-type`: distance metric used to rank results; cosine is a common choice for text embeddings.
- `index-type`: nearest-neighbor index type. HNSW is often suitable for low-latency approximate queries; the exact choice should be evaluated against dataset size, resources, and recall requirements.
- `initialize-schema`: allows PGvector to initialize the required extensions and table on startup. This property defaults to `false` in current Spring AI lines.
- `max-document-batch-size`: limits the number of documents processed per batch when adding data.

In the example, `initialize-schema: true` is convenient for development environments. In production environments, it is usually better to create extensions, tables, and indexes through a controlled migration process, then set `initialize-schema: false`. The application account might not have privileges to install extensions or alter database structures.

PGvector requires PostgreSQL to have the `vector` extension; Spring AI's standard configuration also uses `hstore` and `uuid-ossp`. If the database does not yet have these extensions, an administrator can pre-install them:

```sql
CREATE EXTENSION IF NOT EXISTS vector;
CREATE EXTENSION IF NOT EXISTS hstore;
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
```

When schema initialization runs automatically, PGvector can create the `vector_store` table and required indexes. If managing the schema manually, ensure the vector type and column dimensions match the embedding model. Changing dimensions typically requires recreating the table structure and re-indexing the data.

## 4. Inject Auto-Configured Beans

After the application starts successfully, you can inject `EmbeddingModel` and `VectorStore` via constructor injection. There is no need to instantiate objects manually or look up beans by name.

```java
import java.util.List;
import java.util.Map;

import org.springframework.ai.document.Document;
import org.springframework.ai.embedding.EmbeddingModel;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.stereotype.Service;

@Service
public class KnowledgeSearchService {

    private final EmbeddingModel embeddingModel;
    private final VectorStore vectorStore;

    public KnowledgeSearchService(
            EmbeddingModel embeddingModel,
            VectorStore vectorStore) {
        this.embeddingModel = embeddingModel;
        this.vectorStore = vectorStore;
    }

    public float[] embed(String text) {
        return embeddingModel.embed(text);
    }

    public void index(String content, String source) {
        Document document = new Document(
            content,
            Map.of("source", source)
        );
        vectorStore.add(List.of(document));
    }

    public List<Document> search(String question) {
        return vectorStore.similaritySearch(
            SearchRequest.builder()
                .query(question)
                .topK(5)
                .build()
        );
    }
}
```

`VectorStore.add()` takes documents, and the PGvector implementation uses the configured embedding model to compute vectors and store the data. `similaritySearch()` also needs the embedding model to turn the question into a query vector before searching. Therefore, in typical workflows, the application may inject only `VectorStore`; inject `EmbeddingModel` separately when you need to generate vectors directly, test the model, or implement custom embedding logic.

## 5. When Should You Declare Beans Manually?

Manual declaration is appropriate in the following cases:

- You need builder options that auto-configuration does not expose as properties.
- You want a custom `VectorStore` setup, such as a specific schema, table name, or batch size.
- You are integrating a provider or vector database that lacks a suitable Spring Boot starter.
- You want to register multiple beans of the same type for different data sources or models.
- You need control over lifecycle and initialization dependencies of third-party clients.

With PGvector, you can use the library module directly and build the `VectorStore` bean yourself. When switching to manual configuration, the usual dependencies are `spring-ai-pgvector-store`, `spring-boot-starter-jdbc`, and the PostgreSQL driver. You do not need to add the PGvector starter if you are intentionally configuring this implementation via the library module.

Maven dependency example for manually configuring the vector store:

```xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-pgvector-store</artifactId>
</dependency>
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-jdbc</artifactId>
</dependency>
<dependency>
    <groupId>org.postgresql</groupId>
    <artifactId>postgresql</artifactId>
    <scope>runtime</scope>
</dependency>
```

Example of declaring a PGvector bean:

```java
import org.springframework.ai.embedding.EmbeddingModel;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.ai.vectorstore.pgvector.PgVectorStore;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.jdbc.core.JdbcTemplate;

@Configuration(proxyBeanMethods = false)
public class VectorStoreConfiguration {

    @Bean
    VectorStore vectorStore(
            JdbcTemplate jdbcTemplate,
            EmbeddingModel embeddingModel) {
        return PgVectorStore.builder(jdbcTemplate, embeddingModel)
            .dimensions(1536)
            .initializeSchema(true)
            .build();
    }
}
```

Spring manages `JdbcTemplate` based on `DataSource` and passes both `JdbcTemplate` and `EmbeddingModel` into the `@Bean` method. The returned bean is registered in the `ApplicationContext`, and services can then inject it via the `VectorStore` interface. In production environments, consider letting migrations manage the schema and setting `initializeSchema` to `false`.

### Creating EmbeddingModel Manually

If you want to control model creation in Java, you can declare a bean from the provider's concrete implementation. The following example illustrates the OpenAI builder API in Spring AI 2.1.x:

When using the `spring-ai-openai` module instead of the model starter, the application needs to create the bean manually as shown below. If you keep the OpenAI starter on the classpath but want to disable embedding auto-configuration, Spring AI 2.1.x provides the property `spring.ai.model.embedding=none`; confirm this property against the version line you are using.

Dependency for the OpenAI implementation when creating the bean manually:

```xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-openai</artifactId>
</dependency>
```

```java
import org.springframework.ai.embedding.EmbeddingModel;
import org.springframework.ai.document.MetadataMode;
import org.springframework.ai.openai.OpenAiEmbeddingModel;
import org.springframework.ai.openai.OpenAiEmbeddingOptions;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class EmbeddingModelConfiguration {

    @Bean
    EmbeddingModel embeddingModel() {
        return OpenAiEmbeddingModel.builder()
            .metadataMode(MetadataMode.EMBED)
            .options(OpenAiEmbeddingOptions.builder()
                .apiKey(System.getenv("OPENAI_API_KEY"))
                .model("text-embedding-3-small")
                .build())
            .build();
    }
}
```

When creating a model bean this way, you need the `spring-ai-openai` module and must configure the client according to the API of your exact Spring AI version. If the application also has auto-configuration enabled for the same provider, check bean creation conditions to avoid unintentionally registering two `EmbeddingModel` beans. Never hardcode API keys in source code; read values from environment variables or a secure secret source.

## 6. Combine Auto-Configuration and Custom Beans

You do not have to manually configure the entire system when you only need to customize one component. You can let starters create `EmbeddingModel`, `DataSource`, and `JdbcTemplate`, and then declare a custom `VectorStore` bean. This is a common combination because model connectivity stays on standard configuration while storage is customized to application needs.

When you provide a bean of the same type as a default bean, the outcome depends on the condition used by that module's auto-configuration. Spring Boot typically uses `@ConditionalOnMissingBean` so it only creates the default bean if the application has not already declared one. Check the conditions of your specific starter and inspect the auto-configuration conditions report when conflicts arise; do not assume every starter has the exact same back-off policy.

If the application has multiple models or multiple vector stores, give beans clear names and select them with `@Qualifier`:

```java
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.stereotype.Service;

@Service
public class MultiStoreSearchService {

    private final VectorStore policyStore;

    public MultiStoreSearchService(
            @Qualifier("policyVectorStore") VectorStore policyStore) {
        this.policyStore = policyStore;
    }
}
```

The snippet above requires importing `org.springframework.beans.factory.annotation.Qualifier`. When using `@Primary`, import the corresponding annotation from `org.springframework.context.annotation.Primary`.

You can use `@Primary` to mark a default bean for injection by type. However, `@Qualifier` is usually clearer when a service needs a specific store. With multiple embedding models, ensure each vector store uses the exact model and vector space used when indexing its data.

Custom configuration can also be enabled only under a specific profile:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Profile;

@Configuration(proxyBeanMethods = false)
@Profile("pgvector")
public class PgVectorConfiguration {
    // Declare beans used only in the pgvector profile.
}
```

Import `org.springframework.context.annotation.Profile` to use this annotation.

Spring loads this configuration only when running with the matching profile. Profiles are useful for separating local, test, and production configuration or selecting a vector store type per environment.

## 7. Verify Beans and Troubleshoot Initialization Errors

After configuration, verify that beans are created and perform a test embedding call along with a write/read test against a test database.

Example verifying dependency injection with Spring Boot Test:

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.ai.embedding.EmbeddingModel;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class EmbeddingVectorStoreContextTest {

    @Autowired
    EmbeddingModel embeddingModel;

    @Autowired
    VectorStore vectorStore;

    @Test
    void shouldCreateEmbeddingAndVectorStoreBeans() {
        assertThat(embeddingModel).isNotNull();
        assertThat(vectorStore).isNotNull();
        assertThat(embeddingModel.embed("Test embedding generation"))
            .isNotEmpty();
    }
}
```

This test checks the application context and calls the real model, so it requires a valid API key and network connectivity. Integration tests with PGvector should use a dedicated test database, such as Testcontainers with a PGvector-enabled image. Never run write tests against a production database.

Common errors and how to investigate them:

| Symptom | Common Cause | How to Check |
|---|---|---|
| No `EmbeddingModel` bean | Missing model starter, wrong model-enabling property, or invalid provider config | Check dependencies, API key, model properties, and condition report |
| No `VectorStore` bean | Missing vector-store starter or missing required `EmbeddingModel`/`DataSource` | Check starter, datasource, and auto-configuration conditions |
| Multiple beans of the same type | Manual bean declared while auto-configuration or another config also creates a bean | Use `@Qualifier`, `@Primary`, and inspect beans registered in context |
| Cannot connect to PostgreSQL | Wrong URL, credentials, network issue, or database not ready | Check JDBC URL, access permissions, and connection logs |
| Cannot create extension or table | Missing DDL privileges or `initialize-schema` not enabled | Install extension and run migrations with proper account; check property |
| Vector dimension mismatch error | PGvector column dimensions do not match embedding model | Check model configuration, `dimensions`, and existing schema |
| Dependency resolution or class errors | Mixing Spring AI, Spring Boot, or old/new artifact versions | Import the right BOM and check the upgrade guide |

To see why a configuration was enabled or skipped, enable the debug condition report when starting the application with `--debug`. This report helps identify which auto-configurations matched, lacked classes, lacked beans, or were disabled by properties. You can also use the Actuator conditions endpoint in a properly secured development environment.

Do not enable the `remove-existing-vector-store-table` property in an environment with data you want to keep. This property can drop the existing vector table on application startup. Always check active profiles and database privileges before enabling initialization operations that modify data.

## 8. Workflow for Choosing a Configuration Approach

You can apply the following workflow for a new Spring AI application:

1. Choose compatible Spring Boot and Spring AI lines; import the BOM to manage dependencies consistently.
2. Choose an embedding provider and vector database. Add the right model starter and vector-store starter.
3. Configure the API key, `DataSource`, model, vector dimensions, and vector store properties.
4. Let auto-configuration create the default beans, and inject `EmbeddingModel` and `VectorStore` via constructor injection.
5. Declare beans manually only when you need custom initialization or integration; avoid registering duplicate beans with the same role.
6. Inspect the condition report, run a test embedding, and run write/read tests on a dedicated test database.
7. Separate configuration by profile, manage secrets outside source code, and manage production schemas with migrations.

For most initial applications, starters reduce configuration boilerplate and keep integrations consistent. When specific requirements call for custom builders, multiple models, or multiple vector stores, `@Configuration` and `@Bean` let you extend individual parts while still leveraging infrastructure beans managed by Spring Boot.

## References

- [Spring AI – Getting Started and Dependency Management](https://docs.spring.io/spring-ai/reference/getting-started.html)
- [Spring AI – OpenAI Embeddings](https://docs.spring.io/spring-ai/reference/api/embeddings/openai-embeddings.html)
- [Spring AI – PGvector, Auto-Configuration and Manual Configuration](https://docs.spring.io/spring-ai/reference/api/vectordbs/pgvector.html)
- [Spring Boot – Auto-configuration and bean creation conditions](https://docs.spring.io/spring-boot/reference/features/developing-auto-configuration.html)
