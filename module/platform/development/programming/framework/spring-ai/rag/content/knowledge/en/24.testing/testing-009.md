# Integration Testing Against Real Vector Stores with Testcontainers When Appropriate

A RAG test can pass with a mocked `VectorStore` yet still fail when connected to a real vector database. Mocks cannot catch bugs in extension setup, schemas, vector column types, embedding dimensions, metadata filters, SQL queries, index configuration, or behavioral differences between development and production environments. For those components, integration testing against a real vector store running in a container catches issues close to the deployment environment.

Testcontainers lets you launch dependent services such as PostgreSQL with pgvector, Qdrant, or another vector database within the test lifecycle. The application connects to the container via test configuration, performs real operations—writing documents, similarity search, metadata filtering, and deletion—and tears down resources afterward. Not every test needs a container: unit tests should still use lightweight mocks or fakes; Testcontainers fits when you must verify the integration contract with a real backend.

This lesson belongs to the **Testing** chapter of the **SPRING_AI_RAG** module. The module teaches how to build Retrieval-Augmented Generation applications with Spring AI, combining document loading and splitting, embeddings, vector stores, retrieval, and context augmentation for language models. It emphasizes answer quality evaluation, citations, data protection, pipeline observability, and cost optimization.

After this lesson, learners will be able to:

- Distinguish unit tests, fake-backed integration tests, and integration tests using a real vector database.
- Identify when Testcontainers should be used for a vector store.
- Launch PostgreSQL/pgvector with Testcontainers and configure Spring Boot to connect to it.
- Construct a Spring AI `VectorStore` backed by a real database in tests.
- Test writes, retrieval, metadata filtering, deletion, and schema/index behavior.
- Use deterministic test embeddings to control results without depending on external APIs.
- Isolate data across tests, manage container lifecycles, and handle parallel test execution.
- Evaluate reliability, execution time, and trade-offs of integration testing.

## 1. Why Test Against a Real Vector Store?

A mock can return a hardcoded list of documents. That is useful for verifying that a service invokes the retriever properly, but it does not prove that a real vector database can store and search data under the application's configuration.

Bugs that typically surface only during real backend integration:

- Required extensions or vector data types are not installed.
- Schemas are generated incorrectly or lack metadata columns.
- Database vector dimensions do not match the embedding model.
- Cosine distance, inner product, or Euclidean distance settings are misconfigured.
- Metadata filters translate into backend queries differently than expected.
- Documents are written yet not found due to indexes, transactions, or collection configuration.
- Delete operations fail to remove the intended IDs or filter conditions.
- Connection pool, timeout, or credential configurations fail at runtime.
- Production database versions differ from what tests simulated.

Testcontainers verifies these behaviors against a real containerized service. Tests avoid shared developer or CI databases, enabling isolated datasets and clean teardown after each run.

## 2. Choose the Right Test Type for Each Goal

Do not replace all unit tests with Testcontainers. Each testing tier answers a different set of questions:

| Test type | Dependencies | What to verify |
|---|---|---|
| Unit test | Mock/fake `VectorStore`, `EmbeddingModel`, or retriever | Query selection logic, result handling, fallbacks, and business conditions |
| Integration test with fake embeddings | Real vector database and deterministic embeddings | Schema, vector read/write, similarity search, filtering, deletion, and persistence |
| Integration test with real embedding provider | Vector database and embedding provider | Model compatibility, dimensions, embedding quality, and external connectivity |
| End-to-end RAG test | Application, vector store, chat model, and related components | Ingest/retrieval/generation flow, citations, and API behavior |

A balanced suite typically has many fast unit tests, a focused set of Testcontainers integration tests, and a controlled set of end-to-end tests. There is no need to call an external LLM in every integration test merely to prove the vector store works.

## 3. When Should You Use Testcontainers?

Testcontainers fits when a property depends on real service behavior:

- The application uses PostgreSQL with the pgvector extension and must verify schemas or vector queries.
- The application uses Qdrant, Milvus, Weaviate, Elasticsearch/OpenSearch, or another backend with distinct filter/search semantics.
- You need to test migrations, indexes, persistence, deletions, or metadata filters.
- You need to verify the application connects using the right driver, URL, credentials, and TLS/network settings.
- You need to reproduce bugs specific to a backend version.

Testcontainers may be unnecessary when:

- A test only verifies that a service calls `VectorStore.similaritySearch()` with expected parameters.
- A test checks pure Java citation formatting or metadata mapping logic.
- A small fake fully models the behavior under test.
- CI lacks a container runtime and the test does not verify database-dependent behavior.
- A test evaluates prompt-level answer quality without needing real persistence.

Choose the exact backend your application deploys to. If production runs Qdrant, a pgvector test only proves PostgreSQL integration; it does not prove Qdrant filtering or ranking behaves identically.

## 4. Testcontainers and Required Components

Testcontainers provides a JUnit Jupiter library and modules for services such as PostgreSQL. For PostgreSQL with pgvector, use an image pre-installed with the vector extension.

Example Gradle dependencies (versions managed by your project's Spring Boot/Testcontainers BOM):

```kotlin
dependencies {
    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.testcontainers:junit-jupiter")
    testImplementation("org.testcontainers:postgresql")

    // Vector store module/starter must match the project's Spring AI BOM.
    implementation("org.springframework.ai:spring-ai-starter-vector-store-pgvector")
}
```

With Maven, add the equivalent dependencies for `spring-boot-starter-test`, `org.testcontainers:junit-jupiter`, `org.testcontainers:postgresql`, and Spring AI's PgVector module. Do not pin separate versions if the project manages them via a BOM; use the exact artifacts for your Spring AI release, since starter/module names can differ across versions.

Test runners need a Docker-compatible runtime. In CI, runners must have permission to use Docker or Testcontainers Cloud. If the runtime is unavailable, tests should clearly report the missing environment prerequisite rather than silently falling back to mocks and marking integration tests as passed.

## 5. Starting PostgreSQL with pgvector

Example using a `pgvector/pgvector` image compatible with PostgreSQL 16:

```java
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.utility.DockerImageName;

static final DockerImageName PGVECTOR_IMAGE = DockerImageName
    .parse("pgvector/pgvector:pg16")
    .asCompatibleSubstituteFor("postgres");

static final PostgreSQLContainer<?> POSTGRES =
    new PostgreSQLContainer<>(PGVECTOR_IMAGE)
        .withDatabaseName("rag_test")
        .withUsername("test")
        .withPassword("test");
```

This image includes the pgvector extension. Calling `asCompatibleSubstituteFor("postgres")` tells Testcontainers this substitute image is compatible with the PostgreSQL container type. Pin image tags or digests in CI rather than using floating tags, and pick a version close to production.

Never assume the extension is already enabled merely because the image ships pgvector. Schema initializers or migrations must run `CREATE EXTENSION IF NOT EXISTS vector` under appropriate privileges. Tests should verify this step succeeds.

## 6. Configuring Spring Boot to Connect to the Container

`@DynamicPropertySource` injects the JDBC URL, username, and password assigned when the container starts into the Spring `ApplicationContext`:

```java
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.context.annotation.Import;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
@SpringBootTest
@Import(PgVectorTestConfiguration.class)
class PgVectorStoreIntegrationTest {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>(PGVECTOR_IMAGE)
            .withDatabaseName("rag_test")
            .withUsername("test")
            .withPassword("test");

    @DynamicPropertySource
    static void databaseProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }
}
```

Declaring the container `static` lets the JUnit Testcontainers extension manage it at the class lifecycle level. Spring creates the datasource from dynamic properties once the container is ready. Never hardcode host ports, because Testcontainers binds dynamic ports.

If the application needs PgVectorStore-specific properties such as dimensions, distance type, or schema initialization, configure them via test properties or a dedicated test bean. Ensure both the datasource and the vector store point to the same containerized database.

## 7. Creating PgVectorStore Against a Real Database

You can rely on Spring AI auto-configuration or build `PgVectorStore` explicitly. Constructing the bean directly makes dimension and schema initialization behavior explicit in the test:

```java
import org.springframework.ai.embedding.EmbeddingModel;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.ai.vectorstore.pgvector.PgVectorStore;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.jdbc.core.JdbcTemplate;

@TestConfiguration
class PgVectorTestConfiguration {

    @Bean
    VectorStore testVectorStore(
            JdbcTemplate jdbcTemplate,
            EmbeddingModel embeddingModel) {

        return PgVectorStore.builder(jdbcTemplate, embeddingModel)
            .dimensions(3)
            .distanceType(PgVectorStore.PgDistanceType.COSINE_DISTANCE)
            .indexType(PgVectorStore.PgIndexType.HNSW)
            .initializeSchema(true)
            .build();
    }
}
```

This example uses three-dimensional vectors to keep deterministic test embeddings concise. Production must use dimensions matching the real embedding model. Enums, builder options, and packages for `PgVectorStore` must match the Spring AI release in your BOM; if your release uses different properties or constructors, keep the test goal intact and adapt the API to your version.

If production manages schemas via Flyway/Liquibase, write a dedicated test verifying migrations create the extension, tables, indexes, and metadata columns. Avoid letting migrations create schemas while simultaneously enabling the initializer to recreate the same objects without verifying ordering and idempotency.

## 8. Using Deterministic Embeddings for Stable Tests

A vector store integration test does not need to call a real embedding provider. You can supply a test-double `EmbeddingModel` that produces deterministic vectors from text content. The database remains real and performs real vector storage and search, while embedding inputs stay reproducible across runs.

Example 3D vector convention for a test dataset:

| Test content | Vector |
|---|---|
| Leave policy | `[1, 0, 0]` |
| Leave request procedure | `[0.98, 0.02, 0]` |
| Delivery policy | `[0, 1, 0]` |

A test embedding model should:

- Return identical vectors for identical text on every run.
- Return the exact dimension count configured on `PgVectorStore`.
- Define clear rules for both single-text and batch embedding.
- Depend on zero timestamps, unseeded randomness, or network services.
- Never be used to evaluate production embedding quality.

You can implement a `DeterministicEmbeddingModel` adapter implementing `EmbeddingModel` for your Spring AI release. The adapter maps test content to fixed vectors and returns a properly structured `EmbeddingResponse`. Signatures for `call(EmbeddingRequest)`, `Embedding` construction, and default methods may vary by version; implement against the interface in your project's BOM.

If using Mockito instead of an adapter, stub both single and batch embedding methods actually called by `VectorStore`. Stubbing only one overload can cause tests to hit an unconfigured default method or receive empty vectors.

## 9. Testing Writes and Similarity Search Retrieval

A basic integration test should verify that a written document can be retrieved via vector similarity search:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.List;
import java.util.Map;
import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.beans.factory.annotation.Autowired;

@Autowired
VectorStore vectorStore;

@Test
void storesAndFindsRelevantDocument() {
    String testId = UUID.randomUUID().toString();
    Document document = Document.builder()
        .id("it-" + testId)
        .text("Annual leave policy defines the conditions for requesting leave.")
        .metadata(Map.of(
            "testId", testId,
            "tenantId", "tenant-test",
            "category", "leave-policy"))
        .build();

    vectorStore.add(List.of(document));

    List<Document> results = vectorStore.similaritySearch(
        SearchRequest.builder()
            .query("Conditions for requesting annual leave")
            .topK(3)
            .build());

    assertThat(results)
        .extracting(Document::getId)
        .contains("it-" + testId);
}
```

This snippet is a test skeleton; place fields and methods inside a test class and configure the embedding test double before running. `Document.builder()` and `SearchRequest.builder()` must match your Spring AI release's API.

Do not assert only that the result list is non-empty. Verify exact document IDs, metadata, and relevance ordering using test datasets with well-separated vectors. Under cosine distance, vectors pointing in the same direction should rank closer than orthogonal vectors; exact results also depend on distance/index settings and backend scoring.

## 10. Testing Metadata Filters and Tenant Isolation

Metadata filtering is critical in multi-tenant RAG. Tests must verify that the real backend enforces filters accurately, not just that a service passed a filter string.

Example:

```java
@Test
void searchRespectsTenantFilter() {
    vectorStore.add(List.of(
        Document.builder()
            .id("leave-tenant-a")
            .text("Employee leave policy")
            .metadata(Map.of("tenantId", "tenant-a"))
            .build(),
        Document.builder()
            .id("leave-tenant-b")
            .text("Employee leave policy")
            .metadata(Map.of("tenantId", "tenant-b"))
            .build()
    ));

    List<Document> results = vectorStore.similaritySearch(
        SearchRequest.builder()
            .query("Leave policy")
            .topK(10)
            .filterExpression("tenantId == 'tenant-a'")
            .build());

    assertThat(results)
        .extracting(document -> document.getMetadata().get("tenantId"))
        .containsOnly("tenant-a");
}
```

Filter expressions must use syntax supported by your vector store and Spring AI release. Different backends map metadata filters to JSONB, payload filters, or custom DSLs; never assume an identical expression behaves identically across stores.

In production, tenant filters must be constructed server-side from an authenticated identity. This test proves filter semantics at the vector store; it does not replace service/controller authorization tests.

## 11. Testing Deletion and Data Lifecycle

Tests should verify that a document can be deleted by ID and no longer appears in search afterward:

```java
@Test
void deletesDocumentById() {
    String id = "delete-it-" + UUID.randomUUID();
    vectorStore.add(List.of(
        new Document(id, "Document for deletion test", Map.of("testId", id))));

    vectorStore.delete(List.of(id));

    List<Document> results = vectorStore.similaritySearch(
        SearchRequest.builder()
            .query("Document for deletion test")
            .topK(10)
            .build());

    assertThat(results).noneMatch(document -> id.equals(document.getId()));
}
```

Depending on the backend, deletion may be asynchronous or index updates may lag slightly. For eventually consistent stores, use bounded waits or status checks supported by official APIs; avoid long fixed `Thread.sleep()` calls that mask race conditions.

When testing delete by filter, create dedicated records tagged with `testId` and delete only that scope. Never call `deleteAll()` on a database or collection shared across tests.

## 12. Testing Schemas, Extensions, and Dimensions

Testcontainers is particularly effective for verifying initialization conditions:

- The `vector` extension can be created and used.
- Embedding and metadata tables exist.
- Indexes are created as configured.
- Vector columns match the expected dimensions.
- Migrations succeed on a fresh database.
- Restarting `ApplicationContext` does not break schemas or lose data.

With pgvector, use `JdbcTemplate` in tests to inspect extensions or schemas:

```java
@Autowired
JdbcTemplate jdbcTemplate;

@Test
void pgvectorExtensionIsAvailable() {
    String version = jdbcTemplate.queryForObject(
        "select extversion from pg_extension where extname = 'vector'",
        String.class);

    assertThat(version).isNotBlank();
}
```

This test confirms the extension is enabled. Specific index or table checks must match the schema created by `PgVectorStore` or your migrations; avoid hardcoding internal names that are not stable application contracts.

Test dimension mismatches by initializing a store with a different dimension than the embedding output and verifying writes fail per backend behavior. Never swallow these errors; dimension mismatches can break all production ingestion.

## 13. Testing Persistence Across Two Store Instances

A test can write a document with one store instance and retrieve it with a fresh instance pointing to the same database. This verifies data persists in the backend rather than sitting in an in-memory cache of the active object.

Workflow:

1. Create the first `PgVectorStore` connected to the containerized database.
2. Write a document with a unique ID and metadata.
3. Create a second instance sharing the same datasource and embedding config.
4. Search using the second instance.
5. Verify document ID, content, and metadata.

If the application uses connection pools or Spring singletons, test by recreating the `VectorStore` bean or closing/reopening the `ApplicationContext` appropriately. Do not infer durability solely from calling `add()` then `similaritySearch()` on the same instance when your goal is testing instance-independent persistence.

## 14. Isolating Data Between Tests

Sharing one container across a test class cuts startup time, but tests can interfere with each other if they reuse fixed IDs or run unfiltered queries.

Isolation techniques:

- Generate IDs with UUIDs or test-specific prefixes.
- Attach `testId` to metadata and scope all assertions to that test.
- Clean up created documents in `@AfterEach` using tracked IDs.
- Use separate databases/schemas/collections per test suite if supported by the backend.
- Never call `deleteAll()` on a store shared across classes.
- Never assume test execution order.

Cleanup example:

```java
private final List<String> insertedIds = new ArrayList<>();

@AfterEach
void cleanUp() {
    if (!insertedIds.isEmpty()) {
        vectorStore.delete(List.copyOf(insertedIds));
        insertedIds.clear();
    }
}
```

Record IDs into `insertedIds` after each `add`. If an assertion fails before cleanup, JUnit still invokes `@AfterEach` under normal framework execution. Combine this with class-scoped databases so container teardown wipes all remaining state.

## 15. Parallel Test Execution and Container Lifecycle

When parallel test execution is enabled, multiple tests may hit the same database container simultaneously. Concurrent collection, migration, or index mutations can cause contention.

Mitigations:

- Assign unique IDs and metadata per test.
- Avoid running schema-mutating tests concurrently.
- Use resource locks when a test requires exclusive access.
- Provision separate databases/schemas per worker or test class if the backend permits.
- Avoid spinning up unnecessary heavy containers.
- Pin image versions for deterministic behavior.

`@Testcontainers` and `@Container` bind container lifecycles to JUnit. Singleton containers can be shared across classes, provided you manage lifecycles explicitly and prevent tests from overwriting each other's data. Enable container reuse only locally when you understand leftover state risks; CI should run clean, reproducible environments.

## 16. Testing Backends Other Than PostgreSQL

If production uses Qdrant, use the corresponding Testcontainers module or `GenericContainer` with the Qdrant image. For Milvus, Weaviate, or OpenSearch, start any required sidecar/dependent services per image documentation, which may involve multiple containers.

The principles remain identical:

1. Use a backend version close to production.
2. Wait for health checks or readiness endpoints before initializing clients.
3. Inject dynamic URLs, ports, and credentials via the property registry.
4. Initialize collections/indexes matching application config.
5. Test vector writes, search, filters, deletion, and metadata.
6. Tear down test-created collections or namespaces.

Never extrapolate pgvector test results to conclude Qdrant shares identical filtering, distance, score threshold, or deletion semantics. Spring AI abstractions unify the application API, but each backend retains distinct behaviors.

## 17. Separating Vector Store Tests from Embedding Provider Tests

A vector store integration test should focus on the vector database and its adapter. Using deterministic embeddings eliminates flakiness from providers, networks, quotas, or model updates.

Maintain a separate test suite for embedding integration when you need to verify:

- API keys and provider connectivity.
- Real model IDs and dimensions.
- Batch embedding and request limits.
- Token/usage tracking, retries, and rate limits.
- Multilingual content and vector quality.

Never call paid embedding APIs on every routine unit/integration test run. Run a small smoke test on a schedule or gated pipeline with explicit credentials, budgets, and controls.

## 18. Integrating Testcontainers with Spring AI RAG Pipelines

After testing `VectorStore` directly, test `DocumentRetriever` or `RetrievalAugmentationAdvisor` backed by the same real store. This verifies Spring AI integration wiring, not just raw vector store calls.

A retriever-level test can:

1. Write documents with metadata into the containerized vector store.
2. Construct `VectorStoreDocumentRetriever` with `topK` and filters.
3. Call `retrieve(Query)` with an appropriate question.
4. Verify returned documents and preserved metadata.
5. Verify tenant/version filters exclude non-matching candidates.

When testing `RetrievalAugmentationAdvisor`, use a fake chat model to verify context assembled from retrieved documents. When the test target is the vector store, skip calling a real chat model; decouple retrieval tests from generation tests so failures stay localized.

Example retriever configuration:

```java
var retriever = VectorStoreDocumentRetriever.builder()
    .vectorStore(vectorStore)
    .topK(5)
    .build();

List<Document> documents = retriever.retrieve(
    new Query("Annual leave policy"));
```

Retriever packages and builders must align with your project's Spring AI version. If your version exposes filter expressions, thresholds, or post-processors, test those parameters individually since they directly shape retrieval outputs.

## 19. Testing Migrations and Schema Changes

Vector store schemas are part of your application. If production uses Flyway or Liquibase, execute migrations against a clean containerized database in tests.

Scenarios to verify:

- An empty database runs all migrations cleanly.
- The extension is created before vector column types are referenced.
- Tables and indexes have the right dimensions.
- Metadata columns support required filters.
- Re-running migrations loses zero data.
- Upgrades from prior schema versions complete cleanly.
- Rollback or recovery procedures are defined if a migration fails.

Do not merely check that migration files exist. Boot a real empty database and let the migration tool execute. For upgrade migrations, seed an older schema version with sample data, migrate to the new version, and verify data remains intact.

## 20. Lightweight Performance Checks and Interpretation Limits

Testcontainers can catch gross regressions or run smoke checks, but it never produces reliable production benchmarks. CI runners have different CPU, RAM, disk, and network profiles than production.

Useful measurements:

- Schema/index initialization time.
- Document batch write latency.
- Similarity search latency at fixed `topK`.
- Metadata filter latency.
- Error and timeout rates.
- Resource utilization as document counts grow.

Never extrapolate throughput from a test run with a few dozen documents to production capacity claims. Real benchmarks require controlled datasets, vector counts, dimensions, indexes, concurrency, warm-up, and production-grade hardware. Routine integration tests should use generous thresholds that catch major failures without flaking over millisecond CI variance.

## 21. Handling Environment Errors and CI Stability

Testcontainers can fail before tests even run due to a stopped Docker daemon, unreachable images, registry rate limits, or resource exhaustion. Distinguish environment failures from application bugs.

Best practices:

- Pin image versions and prefer images mirrored in your CI registry.
- Cache images where the pipeline supports it.
- Configure reasonable startup timeouts without making them excessive.
- Capture container logs whenever startup fails.
- Wait on readiness/health checks rather than arbitrary sleeps.
- Use test credentials with zero production access.
- Never rely on shared databases or developer-local data.
- Run integration tests in a CI stage provisioned with Docker support.
- If Docker is unavailable, mark tests skipped via explicit environment conditions; never report a false PASS.

## 22. Common Pitfalls

| Symptom | Possible cause | Fix |
|---|---|---|
| Container fails to start | Docker daemon, image, or registry issue | Verify runtime, pin images, and inspect container logs |
| `type vector does not exist` | `pgvector` extension not enabled | Use a pgvector image and run `CREATE EXTENSION` in migration/initializer |
| Dimension mismatch error | Store dimensions differ from embedding output | Align dimensions across model, schema, and test fixtures |
| Search returns unexpected documents | Indistinct test vectors, bad filter, or leftover data | Use deterministic vectors, unique IDs, and `testId` filters |
| Tests pass alone but fail in suite | Shared data or schema, order dependency | Isolate data and schemas; remove ordering assumptions |
| Metadata filter fails to filter | Filter syntax or metadata type unsupported by backend | Test against backend DSL and inspect Spring AI mapping |
| Document still found after delete | Eventual consistency or wrong delete ID | Verify delete API, use bounded waits, and re-verify state |
| Tests run very slowly | Restarting containers repeatedly or calling live embedders | Share containers per class and use deterministic embeddings |
| CI lacks Docker | Runner has no container runtime | Route integration stage to Docker-capable runners or supported Testcontainers service |
| Schema created twice | Both migration and initializer manage schema | Pick one schema owner and test initialization order |

## 23. Implementation Checklist

- [ ] Confirmed the test goal depends on real vector backend behavior.
- [ ] Selected the right container image and version close to production.
- [ ] Configured Testcontainers dependencies and JUnit extension.
- [ ] Container enforces readiness checks and uses dedicated test credentials.
- [ ] Spring datasource/client receives dynamic URL and port from the container.
- [ ] Extension, schema, index, and dimensions initialize properly.
- [ ] Deterministic embedding test double or isolated provider test chosen deliberately.
- [ ] Verified add, similarity search, metadata filtering, and deletion.
- [ ] Verified tenant isolation and required metadata preservation.
- [ ] Test data isolated via unique IDs/schemas/collections.
- [ ] Parallel tests do not delete or overwrite each other's data.
- [ ] Migrations tested against a clean containerized database.
- [ ] Docker environment errors separated from application failures.
- [ ] Small container benchmarks never cited as production capacity proof.
- [ ] CI provides a container runtime and never reports false PASS on skipped tests.

Testcontainers is valuable whenever you must verify real vector database behaviors such as schemas, extensions, dimensions, similarity search, metadata filters, persistence, and deletion. With Spring AI, you can launch the target backend in a container, inject dynamic connection properties into datasources/clients, and use deterministic embeddings for repeatable runs. Keep fast unit tests for pure logic, integration tests for real backend contracts, and end-to-end tests for the full RAG pipeline; this layering pinpoints bugs quickly while controlling execution time and cost.
