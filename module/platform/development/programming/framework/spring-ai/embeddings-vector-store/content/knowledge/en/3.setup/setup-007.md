# Configure Multiple EmbeddingModel and VectorStore Beans with Qualifier

A Spring AI application may need multiple embedding models and multiple vector stores at the same time. For example, a customer support system searches a technical guide repository, while a product lookup feature searches a catalog. The two features may use different embedding models, different chunking strategies, different metadata, and separate vector tables.

In Spring, both `EmbeddingModel` and `VectorStore` instances are registered as beans. When there is only one bean of each type, Spring can inject that bean automatically. When multiple beans of the same type exist, Spring cannot tell which bean is appropriate and may throw `NoUniqueBeanDefinitionException`. `@Qualifier` lets you name each bean's role and select the exact bean at the injection point.

This lesson explains how to declare multiple beans, bind each `VectorStore` to the right `EmbeddingModel`, and inject them into services via constructor injection. The examples use OpenAI Embeddings and PostgreSQL with PGvector; the qualifier principle applies similarly to other providers and vector stores supported by Spring AI.

## 1. Understand the Relationship Between EmbeddingModel and VectorStore

`EmbeddingModel` converts text into numerical vectors. `VectorStore` manages storing documents, embeddings, and metadata, and provides similarity search operations. In Spring AI, a vector store is typically configured with one `EmbeddingModel`; when adding documents or searching with a query, the vector store uses that model to compute the corresponding embeddings.

Therefore, when an application has multiple models and multiple vector stores, clearly define which pair goes together:

| Business Domain | EmbeddingModel | VectorStore | Purpose |
|---|---|---|---|
| Support guide search | `supportEmbeddingModel` | `supportVectorStore` | Retrieve procedures, guides, and troubleshooting documents |
| Catalog search | `catalogEmbeddingModel` | `catalogVectorStore` | Retrieve product descriptions, specifications, and details |

Each pair must stay consistent across both data ingestion and querying. If documents are embedded with model A while queries are embedded with model B, the two vectors may belong to different representation spaces. Having the same number of dimensions does not make those two spaces compatible.

Beyond the model, verify vector dimensions, distance metric, text normalization, chunking strategy, and metadata. With PGvector, the dimensions declared in the table configuration must match the dimensions produced by the model. If two models produce different dimensions, use separate vector tables with matching configurations.

## 2. Why Is Qualifier Needed?

Suppose the Spring container has two beans of type `EmbeddingModel`:

```java
@Bean("supportEmbeddingModel")
EmbeddingModel supportEmbeddingModel(...) {
    // Create embedding model for support documentation.
}

@Bean("catalogEmbeddingModel")
EmbeddingModel catalogEmbeddingModel(...) {
    // Create embedding model for catalog.
}
```

If a service requests an `EmbeddingModel` without specifying a bean, Spring sees two candidates and cannot decide. `@Qualifier` resolves the ambiguity by naming the exact bean:

```java
@Service
class SupportIngestionService {

    private final EmbeddingModel embeddingModel;

    SupportIngestionService(
            @Qualifier("supportEmbeddingModel") EmbeddingModel embeddingModel) {
        this.embeddingModel = embeddingModel;
    }
}
```

The name passed to `@Qualifier` must match the registered qualifier or bean name. With `@Bean("supportEmbeddingModel")`, that name serves as a readable, stable identifier for other components to reference. Prefer constructor injection so service dependencies are explicit and verifiable at instantiation time.

If multiple beans of the same type exist without qualifiers, Spring may fail when initializing the context. `@Primary` can designate a default bean for injection points that omit a qualifier, but it does not replace explicit bean selection in services that require a specific configuration.

## 3. Declare Multiple EmbeddingModel Beans

The example below creates two `EmbeddingModel` beans from the same Spring AI-configured `OpenAiApi`. Each bean uses its own model ID. The exact construction depends on the provider; the key point is that each `@Bean` method returns an instance with a well-defined configuration and its own name.

```java
import org.springframework.ai.document.MetadataMode;
import org.springframework.ai.embedding.EmbeddingModel;
import org.springframework.ai.openai.OpenAiEmbeddingModel;
import org.springframework.ai.openai.OpenAiEmbeddingOptions;
import org.springframework.ai.openai.api.OpenAiApi;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class EmbeddingModelsConfiguration {

    @Bean("supportEmbeddingModel")
    EmbeddingModel supportEmbeddingModel(OpenAiApi openAiApi) {
        return new OpenAiEmbeddingModel(
                openAiApi,
                MetadataMode.EMBED,
                OpenAiEmbeddingOptions.builder()
                        .model("text-embedding-3-small")
                        .build());
    }

    @Bean("catalogEmbeddingModel")
    EmbeddingModel catalogEmbeddingModel(OpenAiApi openAiApi) {
        return new OpenAiEmbeddingModel(
                openAiApi,
                MetadataMode.EMBED,
                OpenAiEmbeddingOptions.builder()
                        .model("text-embedding-3-large")
                        .build());
    }
}
```

In this example, both beans share the `OpenAiApi` client and credentials, but have different model IDs. `text-embedding-3-small` typically returns 1,536 dimensions and `text-embedding-3-large` returns 3,072 dimensions by default. If you configure the `dimensions` option at the provider level, you must use that exact requested dimension count when creating the vector table.

Declare the API key outside source code, such as via environment variables and Spring Boot configuration:

```yaml
spring:
  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
```

The configuration snippet above assumes the application uses the OpenAI starter and auto-configuration provides `OpenAiApi`. If the models require different endpoints, accounts, or API keys, declare separate clearly named provider clients and inject the matching client into each `EmbeddingModel` factory method. Never put secret keys directly in source code or committed config files.

Constructors and packages of provider classes can vary across Spring AI versions. Use the Spring AI BOM to align starter versions, then verify the provider constructor signature in the version your project uses. The principles of naming beans and injecting with `@Qualifier` do not depend on a specific provider.

## 4. Create Multiple VectorStore Beans and Pair the Right EmbeddingModel

Each vector store must receive the right embedding model via a `@Qualifier`-annotated parameter. With PGvector, the following example creates two independent tables. The support table stores 1,536-dimensional vectors, while the catalog table stores 3,072-dimensional vectors.

```java
import org.springframework.ai.embedding.EmbeddingModel;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.ai.vectorstore.pgvector.PgVectorStore;
import org.springframework.ai.vectorstore.pgvector.PgVectorStore.PgDistanceType;
import org.springframework.ai.vectorstore.pgvector.PgVectorStore.PgIndexType;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.jdbc.core.JdbcTemplate;

@Configuration
class VectorStoresConfiguration {

    @Bean("supportVectorStore")
    VectorStore supportVectorStore(
            JdbcTemplate jdbcTemplate,
            @Qualifier("supportEmbeddingModel") EmbeddingModel embeddingModel) {

        return PgVectorStore.builder(jdbcTemplate, embeddingModel)
                .vectorTableName("support_vectors")
                .dimensions(1536)
                .distanceType(PgDistanceType.COSINE_DISTANCE)
                .indexType(PgIndexType.HNSW)
                .initializeSchema(true)
                .build();
    }

    @Bean("catalogVectorStore")
    VectorStore catalogVectorStore(
            JdbcTemplate jdbcTemplate,
            @Qualifier("catalogEmbeddingModel") EmbeddingModel embeddingModel) {

        return PgVectorStore.builder(jdbcTemplate, embeddingModel)
                .vectorTableName("catalog_vectors")
                .dimensions(3072)
                .distanceType(PgDistanceType.COSINE_DISTANCE)
                .indexType(PgIndexType.HNSW)
                .initializeSchema(true)
                .build();
    }
}
```

`@Qualifier` on the `embeddingModel` parameter guarantees that `supportVectorStore` always uses `supportEmbeddingModel`, while `catalogVectorStore` always uses `catalogEmbeddingModel`. The two `VectorStore` beans also have distinct names so services can select the right store.

The example uses a single `JdbcTemplate` because both tables reside in the same PostgreSQL database. You can use separate datasources if the two vector stores require infrastructure or permission isolation. In that case, name the `DataSource`/`JdbcTemplate` beans and inject them with qualifiers in the same way.

Options such as `vectorTableName`, `dimensions`, `distanceType`, `indexType`, and `initializeSchema` must be checked against the PGvector integration version in use. The project must have the PostgreSQL JDBC driver, the PGvector extension, and the corresponding starter/dependencies. If the system manages schemas with Flyway or Liquibase, consider letting migrations create the tables and setting `initializeSchema(false)` instead of having the application initialize schemas automatically in production.

## 5. Inject VectorStore into Services

Typically, a search service only needs to receive a `VectorStore`. Because the vector store is already paired with its embedding model, the service does not need to generate query vectors manually with another `EmbeddingModel`.

```java
import java.util.List;
import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Service;

@Service
class SupportSearchService {

    private final VectorStore vectorStore;

    SupportSearchService(
            @Qualifier("supportVectorStore") VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    List<Document> search(String question) {
        SearchRequest request = SearchRequest.builder()
                .query(question)
                .topK(5)
                .build();
        return vectorStore.similaritySearch(request);
    }
}
```

The catalog service has the same structure, but injects `@Qualifier("catalogVectorStore")`. Each service therefore searches the right table and uses the right embedding model bound to that table.

If a component genuinely needs to call `EmbeddingModel` directly—for example, to compute embeddings for a separate workflow—inject the exact model with a qualifier:

```java
@Service
class CatalogVectorInspectionService {

    private final EmbeddingModel embeddingModel;
    private final VectorStore vectorStore;

    CatalogVectorInspectionService(
            @Qualifier("catalogEmbeddingModel") EmbeddingModel embeddingModel,
            @Qualifier("catalogVectorStore") VectorStore vectorStore) {
        this.embeddingModel = embeddingModel;
        this.vectorStore = vectorStore;
    }
}
```

Only inject both when the service has a clear need for both abstractions. If the goal is simply adding documents or running similarity searches, calling the `VectorStore` API keeps the embedding pipeline consistent.

## 6. Use Primary and Qualifier Appropriately

`@Primary` marks a bean to prefer when Spring needs to pick a default candidate among multiple beans of the same type. For instance, if most of the application uses `supportVectorStore`, you can mark that bean as primary:

```java
@Bean("supportVectorStore")
@Primary
VectorStore supportVectorStore(...) {
    // Configure the support vector store.
}
```

Injection points without a qualifier receive the primary bean. Injection points with `@Qualifier("catalogVectorStore")` still receive the catalog store. Even so, for services tied tightly to a specific domain, specify the qualifier right in the constructor so intent does not rely on a global default choice.

There is no need to mark `@Primary` if every injection point selects a bean explicitly. Avoid marking multiple beans as primary for the same type, as that reintroduces ambiguity.

## 7. Organize Bean and Qualifier Names by Business Domain

Bean names should reflect their functional role rather than generic technical names like `model1`, `model2`, `storeA`, or `storeB`. Domain-oriented naming helps readers recognize the link between a service, embedding model, and vector store.

| Bean | Suggested Name | Where Used |
|---|---|---|
| Support embedding model | `supportEmbeddingModel` | `supportVectorStore`, support doc ingestion pipeline |
| Support vector store | `supportVectorStore` | `SupportSearchService`, `SupportIngestionService` |
| Catalog embedding model | `catalogEmbeddingModel` | `catalogVectorStore`, catalog ingestion pipeline |
| Catalog vector store | `catalogVectorStore` | `CatalogSearchService`, `CatalogIngestionService` |

For systems with more business domains, you can create custom qualifier annotations to avoid repeating string names and improve compile-time safety. For example:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import org.springframework.beans.factory.annotation.Qualifier;

@Target({ElementType.FIELD, ElementType.PARAMETER, ElementType.METHOD, ElementType.TYPE})
@Retention(RetentionPolicy.RUNTIME)
@Qualifier
public @interface SupportKnowledgeBase {
}
```

You can place this annotation on the `@Bean` method that creates the store and use it on constructor parameters. If you adopt this approach, apply it consistently to beans in the same domain; do not mix multiple naming conventions without reason.

## 8. Application Configuration and Verification Points

For the example to work, the application must align Spring AI versions through the BOM and declare the required dependencies. With Maven, the starter names commonly used in the Spring AI 1.x line are:

```xml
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
        <groupId>org.postgresql</groupId>
        <artifactId>postgresql</artifactId>
        <scope>runtime</scope>
    </dependency>
</dependencies>
```

Artifact names and BOM declaration details can vary across Spring AI versions. Use the documentation for the exact release your project selects; do not mix starters or modules from different versions.

Before running, check the following prerequisites:

- PostgreSQL has the PGvector `vector` extension installed and enabled.
- `DataSource` points to the right database; the application account has required privileges on the vector tables.
- The dimensions in each table configuration match the actual embedding model dimensions.
- Vector store table names differ if they have different schemas or dimensions.
- Each ingestion service and search service uses the exact same model/store pair.
- Metadata filters and access control rules are applied consistently per data store.
- API keys and endpoints come from secrets or environment variables, not stored in the repository.

If Spring Boot reports `NoUniqueBeanDefinitionException`, inspect constructor parameters or `@Bean` methods injecting `EmbeddingModel` or `VectorStore` without a qualifier. If it reports no bean found, check qualifier names, component scanning, `@Configuration` setup, and starter auto-configuration conditions.

## 9. Test Correct Bean Wiring

Do not just verify that the application starts. Confirm that each service receives the intended vector store, and each vector store is configured with the expected embedding model. You can verify the context with a Spring Boot test, then run retrieval tests against sample data isolated to each store.

An integration test should verify the following:

1. The Spring context starts when multiple `EmbeddingModel` and `VectorStore` beans exist.
2. `SupportSearchService` receives `supportVectorStore`; `CatalogSearchService` receives `catalogVectorStore`.
3. Documents added through the support store appear in support queries and are not mistakenly written to the catalog store.
4. Catalog queries use the right model, table, and configured dimensions.
5. Metadata filters and access rules prevent one domain from reading another domain's data.

Example verifying qualified beans in a test:

```java
@SpringBootTest
class VectorStoreConfigurationTest {

    @Autowired
    @Qualifier("supportEmbeddingModel")
    EmbeddingModel supportEmbeddingModel;

    @Autowired
    @Qualifier("catalogEmbeddingModel")
    EmbeddingModel catalogEmbeddingModel;

    @Autowired
    @Qualifier("supportVectorStore")
    VectorStore supportVectorStore;

    @Autowired
    @Qualifier("catalogVectorStore")
    VectorStore catalogVectorStore;

    @Test
    void shouldCreateAllNamedBeans() {
        assertNotNull(supportEmbeddingModel);
        assertNotNull(catalogEmbeddingModel);
        assertNotNull(supportVectorStore);
        assertNotNull(catalogVectorStore);
        assertNotSame(supportEmbeddingModel, catalogEmbeddingModel);
        assertNotSame(supportVectorStore, catalogVectorStore);
    }
}
```

The test above verifies that the beans exist and are distinct instances. It does not prove the provider returns valid vectors or retrieves the right data; add integration tests with PostgreSQL/PGvector and the embedding provider, or use test doubles when testing only Spring context wiring.

## 10. Common Configuration Mistakes

- **Forgetting the qualifier when injecting a type with multiple beans:** Spring cannot pick a candidate and throws `NoUniqueBeanDefinitionException`.
- **Misnamed qualifier:** the name in `@Qualifier` does not match the bean name or custom qualifier on the bean.
- **Mismatched model and store:** the model used at ingestion differs from the model used at query time, degrading or breaking vector comparison.
- **Wrong dimension declaration:** dimensions in PGvector do not match the embedding model's output, causing errors during writes or searches.
- **Sharing a table across models with different vector spaces:** matching dimensions do not mean vectors produced by different models can be compared directly.
- **Letting auto-configuration create unexpected beans:** when declaring multiple beans manually, inspect the auto-configuration conditions of your Spring AI version and place explicit qualifiers at injection points.
- **Using `@Primary` to mask ambiguous injection points:** a service may silently receive the default bean even when the business flow requires a different store.
- **Failing to re-index after changing models:** changing the model, dimensions, or preprocessing may require regenerating embeddings and vector data.

When changing an embedding model, treat it as a data format change for the vector store. Record the model ID, version, dimensions, and preprocessing steps in configuration or operational metadata. Plan embedding regeneration, validate retrieval quality, and only then switch services to the new store. Do not mix old and new vectors in the same search space unless compatibility has been verified.

## 11. Recommended Implementation Workflow

1. List the business domains needing search and choose the appropriate embedding model for each.
2. Declare each `EmbeddingModel` as a clearly named bean.
3. Declare each `VectorStore` as a separate bean and use `@Qualifier` to bind the right embedding model.
4. Select the table, dimensions, distance metric, index, and metadata appropriate for each store.
5. Inject `VectorStore` into services using constructor injection and `@Qualifier`.
6. Test the Spring context, ingestion flow, queries, filters, and access control.
7. Monitor latency, embedding cost, index size, and retrieval quality per business domain.

In Spring AI, `@Qualifier` is a clear way to manage multiple `EmbeddingModel` and `VectorStore` beans in a single application. Name beans after business roles, bind models to stores right in configuration, and inject the right store into each service. Combining this practice with proper dimension configuration, metadata, access controls, and integration testing allows multiple vector stores to coexist without mixing up data or embedding models.
