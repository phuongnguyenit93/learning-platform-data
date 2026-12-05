# Testing a Real Data Store with Testcontainers or an Isolated Environment

`VectorStore` is an abstraction that lets Spring AI applications work with multiple backends, yet a unit test that merely mocks `VectorStore` cannot prove that Redis Search, PostgreSQL/PGvector, or a vector database actually stores and queries data properly. Bugs involving extensions, indexes, vector dimensions, metadata types, filter expressions, permissions, and deletion behavior only surface when running against a real backend.

Integration tests should connect to a dedicated, reproducible data store with a controlled lifecycle. Testcontainers lets tests spin up services inside containers directly during test execution, while an isolated environment can be a dedicated database/schema or a test-only service instance. The goal is to verify real vector store behavior without touching development or production data.

In the `SPRING_AI_EMBEDDINGS_VECTOR_STORE` module, you need to test the full `Document -> embedding -> storage -> similarity search`, metadata filtering, and `delete` flow. You can substitute `EmbeddingModel` with deterministic fake embeddings to test the backend reliably, and run a separate group of provider contract tests with a real model to verify external integration.

## 1. What Do Unit Tests and Integration Tests Check?

Each test layer answers a different set of questions:

| Test Type | Real Components | Mocked/Fake Components | Goal |
|---|---|---|---|
| Service unit test | Business logic | `EmbeddingModel`, `VectorStore` | Verify orchestration, validation, and error handling |
| Adapter test | Adapter mapping/configuration | May stub network or provider | Verify `Document`, metadata, and request conversion |
| Vector store integration test | Redis/PGvector/vector database | May fake `EmbeddingModel` | Verify schema, writes, reads, filters, and deletes |
| Provider contract test | Real embedding provider and API | May use a test data store | Verify model, credentials, responses, and dimensions |
| End-to-end test | Core application components | Only out-of-scope services | Verify ingestion and retrieval end-to-end |

Mocking `VectorStore` is useful for verifying that a service calls the right methods, but it cannot verify whether an index was created or whether filters run properly in Redis/PGvector. Conversely, integration tests against a real backend do not need to call an external embedding API in every case; deterministic vectors can reduce cost and prevent flaky tests.

Do not label tests as integration tests if they only use mocks. Test names and CI reports should make clear which backend is actually launched.

## 2. Defining What to Test on the Backend

A vector store test suite should verify key behaviors:

- The application connects and authenticates to the backend.
- Required extensions, modules, or search capabilities are ready.
- Indexes or vector tables are created with the right configuration.
- `Document` records are written with the expected ID, content, and metadata.
- Vectors have the right dimensionality and distance metric.
- Similarity search returns stored `Document` instances.
- Metadata filters narrow the result set accurately.
- `delete` removes `Document` records from subsequent queries.
- Batch `add` and retries do not produce corrupted or duplicate records.
- Schema, permission, and connection errors are surfaced clearly.

For some backends, the common `VectorStore` API does not expose every administrative or read-by-ID operation. You can use a dedicated admin client in tests to inspect indexes or schemas, while still exercising business behavior through `VectorStore`.

## 3. Principles for Isolating Test Data

Never share production databases or indexes with integration tests. A test can delete data, create schemas, alter indexes, or write dummy content; running against a live environment by mistake can cause data loss.

A safe test environment should have:

1. Dedicated endpoints and credentials.
2. A test-only database, schema, index, or namespace.
3. An account granted only the privileges required within the test scope.
4. Synthetic data containing no real customer info or secrets.
5. Identifiers or prefixes distinguishing test runs.
6. Cleanup procedures after tests or container teardown.
7. Safeguards preventing tests from defaulting to production endpoints.

Check the active profile and endpoints before initializing the test context. You can require environment variables such as `VECTOR_TEST_DATABASE_URL` or use endpoints provided by Testcontainers; never fall back to a developer's default config when a required variable is missing.

## 4. How Does Testcontainers Work?

Testcontainers drives Docker to start real services for tests:

1. The test declares the image and container configuration.
2. Testcontainers pulls the image if it is not yet cached locally.
3. The container starts and waits for its readiness condition.
4. The test retrieves dynamically mapped host and port values.
5. Spring Boot receives connection properties via `DynamicPropertySource`.
6. Tests execute against the real backend.
7. The container stops and test resources are reclaimed when the lifecycle ends.

Container ports are usually mapped dynamically. Never assume PostgreSQL is always on port `5432` or Redis is always on port `6379` on the host. Retrieve ports from the container API.

Testcontainers requires Docker or a compatible runtime supported by the test environment. On CI, configure access permissions to the Docker daemon and inspect container logs if tests fail to start.

## 5. Declaring Dependencies for Integration Tests

With Maven, common dependencies include:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-test</artifactId>
        <scope>test</scope>
    </dependency>

    <dependency>
        <groupId>org.testcontainers</groupId>
        <artifactId>junit-jupiter</artifactId>
        <scope>test</scope>
    </dependency>

    <dependency>
        <groupId>org.testcontainers</groupId>
        <artifactId>postgresql</artifactId>
        <scope>test</scope>
    </dependency>

    <dependency>
        <groupId>org.springframework.ai</groupId>
        <artifactId>spring-ai-starter-vector-store-pgvector</artifactId>
    </dependency>
</dependencies>
~~~

Import a Spring AI BOM compatible with your Spring Boot version to manage starter versions. Testcontainers should also be managed via the Testcontainers BOM or your project's dependency management; avoid mixing module versions arbitrarily.

When testing Redis, add Spring AI's Redis vector store starter and a Redis client compatible with the integration version. When testing another backend, use its corresponding driver and Testcontainers module.

Do not place Testcontainers dependencies in the runtime scope. The production application does not need to bundle JUnit or container-control libraries.

## 6. Launching PostgreSQL with pgvector via Testcontainers

You can use a PostgreSQL image preinstalled with pgvector. The following example uses the `pgvector/pgvector` image with PostgreSQL 16:

~~~java
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
class PgVectorContainerSupport {

    @Container
    static final PostgreSQLContainer<?> POSTGRES =
        new PostgreSQLContainer<>("pgvector/pgvector:pg16")
            .withDatabaseName("vector_test")
            .withUsername("test")
            .withPassword("test")
            .withInitScript("db/init-pgvector.sql");
}
~~~

The file `src/test/resources/db/init-pgvector.sql` can contain:

~~~sql
CREATE EXTENSION IF NOT EXISTS vector;
~~~

The image must include the exact PostgreSQL and pgvector versions the application intends to test against. Pin specific tags and avoid `latest` so the same commit does not run against different backend versions over time.

`CREATE EXTENSION` must run under an account with sufficient privileges. If the test environment uses a lower-privilege runtime account, separate schema initialization from runtime permission checks.

## 7. Connecting Spring Boot to the Container

`DynamicPropertySource` registers connection properties once the container exposes its endpoint:

~~~java
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;

@DynamicPropertySource
static void registerDatabaseProperties(
        DynamicPropertyRegistry registry) {

    registry.add("spring.datasource.url", POSTGRES::getJdbcUrl);
    registry.add("spring.datasource.username", POSTGRES::getUsername);
    registry.add("spring.datasource.password", POSTGRES::getPassword);
    registry.add(
        "spring.ai.vectorstore.pgvector.initialize-schema",
        () -> true
    );
    registry.add(
        "spring.ai.vectorstore.pgvector.dimensions",
        () -> 3
    );
}
~~~

This example uses three-dimensional vectors for fast tests with fake embeddings. In a real application, `dimensions` must match the dimensionality produced by `EmbeddingModel`. Do not copy `3` into production config if your live model uses a different dimension count.

`initialize-schema=true` suits an empty, dedicated test database. It allows the integration to create the required vector schema. In production, schemas are typically managed via migrations or controlled deployment steps; do not enable auto-initialization just to make tests easier to run.

`DynamicPropertySource` must reside in the test class or a support class recognized by Spring. Ensure the container starts before Spring creates the datasource and vector store beans.

## 8. Testing PGvector with a Deterministic EmbeddingModel

When the goal is to test PGvector persistence and querying, replace `EmbeddingModel` with a mock returning fixed vectors. Tests still exercise real PostgreSQL/pgvector without calling external embedding services.

Example test structure:

~~~java
import static org.mockito.ArgumentMatchers.anyList;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.Mockito.when;
import static org.assertj.core.api.Assertions.assertThat;

import java.util.List;
import java.util.Map;
import java.util.UUID;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.ai.document.Document;
import org.springframework.ai.embedding.EmbeddingModel;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.mock.mockito.MockBean;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class PgVectorStoreIntegrationTest extends PgVectorContainerSupport {

    @MockBean
    EmbeddingModel embeddingModel;

    @Autowired
    VectorStore vectorStore;

    private static final float[] TEST_VECTOR = {1.0f, 0.0f, 0.0f};

    @BeforeEach
    void configureEmbeddingModel() {
        when(embeddingModel.embed(anyString()))
            .thenReturn(TEST_VECTOR);

        when(embeddingModel.embed(anyList()))
            .thenAnswer(invocation -> {
                List<String> texts = invocation.getArgument(0);
                return texts.stream()
                    .map(text -> TEST_VECTOR.clone())
                    .toList();
            });
    }

    @Test
    void storesAndRetrievesDocument() {
        String id = UUID.randomUUID().toString();
        Document document = Document.builder()
            .id(id)
            .text("Refund requests can be submitted within seven days.")
            .metadata(Map.of("category", "policy"))
            .build();

        vectorStore.add(List.of(document));

        List<Document> results = vectorStore.similaritySearch(
            SearchRequest.builder()
                .query("refund request deadline")
                .topK(5)
                .build()
        );

        assertThat(results)
            .extracting(Document::getId)
            .contains(id);
    }
}
~~~

This pattern applies to Spring Boot/Spring AI versions providing `MockBean` and the corresponding `EmbeddingModel.embed` overloads. Depending on your version, replace `MockBean` with `MockitoBean` and stub the exact overloads invoked by `VectorStore`. When upgrading versions, check API signatures and ensure the mock returns one vector per input.

Fixed vectors verify reads/writes, dimensionality, and filters, but do not test semantic ranking quality since every text receives the same vector. Never use this test result to conclude that an embedding model or ranking is good.

## 9. Testing Metadata Filters on a Real Backend

Insert multiple `Document` instances with distinct metadata, then use filter expressions to confirm the backend returns only documents in the allowed set:

~~~java
@Test
void appliesMetadataFilter() {
    String policyId = UUID.randomUUID().toString();
    String faqId = UUID.randomUUID().toString();

    vectorStore.add(List.of(
        Document.builder()
            .id(policyId)
            .text("Refund policy allows requests within seven days.")
            .metadata(Map.of(
                "category", "policy",
                "tenantId", "tenant-a"
            ))
            .build(),
        Document.builder()
            .id(faqId)
            .text("Refund questions are answered by customer support.")
            .metadata(Map.of(
                "category", "faq",
                "tenantId", "tenant-a"
            ))
            .build()
    ));

    List<Document> results = vectorStore.similaritySearch(
        SearchRequest.builder()
            .query("refund")
            .topK(10)
            .filterExpression("category == 'policy'")
            .build()
    );

    assertThat(results)
        .extracting(Document::getId)
        .contains(policyId)
        .doesNotContain(faqId);
}
~~~

For filters to work, fields must be declared in the backend's metadata schema with appropriate types. For PGvector, check the metadata filter settings in your Spring AI version; for Redis, declare corresponding `MetadataField` definitions such as `TAG` or `NUMERIC`. Do not test expressions only in unit tests, since syntax and filter capabilities ultimately depend on the backend.

In multi-tenant tests, insert at least two tenants and verify that querying tenant A never returns tenant B's data. Tenant values in tests should flow from authenticated context or the service boundary in the same way the application enforces them.

## 10. Testing Delete and Document Lifecycle

After writing a `Document`, call `delete` by ID and search again:

~~~java
@Test
void deletesDocumentFromVectorStore() {
    String id = UUID.randomUUID().toString();
    Document document = Document.builder()
        .id(id)
        .text("Temporary test document for deletion.")
        .metadata(Map.of("testRun", "delete-test"))
        .build();

    vectorStore.add(List.of(document));
    vectorStore.delete(List.of(id));

    List<Document> results = vectorStore.similaritySearch(
        SearchRequest.builder()
            .query("temporary test document")
            .topK(10)
            .build()
    );

    assertThat(results)
        .extracting(Document::getId)
        .doesNotContain(id);
}
~~~

Do not merely check that `delete` throws no exception. Confirm the `Document` no longer appears in query results. If the backend exhibits eventual consistency or asynchronous index updates, use a bounded condition wait rather than a fixed `Thread.sleep`.

When deleting by metadata or `sourceId`, verify that deletion scope does not touch documents belonging to other sources or tenants.

## 11. Testing Schema and Vector Dimensions

Document vector dimensions must be compatible with the index schema. A misconfiguration can cause the backend to reject writes or queries.

Checks to include:

- Vector extension/module is available.
- Index or table is created.
- Vector column has the right dimensionality.
- Distance metric and index algorithm match configuration.
- Filterable metadata fields are declared.
- Runtime account has read/write/query privileges.

For PGvector, you can run a read-only SQL query in tests to check the extension and schema:

~~~sql
SELECT extname
FROM pg_extension
WHERE extname = 'vector';
~~~

To check the vector column's dimensionality, inspect schema or catalog views appropriate for your PostgreSQL/pgvector version. Avoid hardcoding default table/column names if the application allows custom schema configuration.

Dimension mismatch tests should verify the operation is rejected and the error is clearly reported. Do not catch all exceptions and treat the test as passing; verify the error actually originates from the dimension mismatch and does not corrupt previously stored data.

## 12. Testing Redis Search / Redis Stack

When the backend is `RedisVectorStore`, the container must provide vector search capabilities and the metadata types used by the application. A plain Redis server offering only basic key/value commands is insufficient for testing Redis Search.

You can use `GenericContainer` with a version-pinned Redis Stack Server image:

~~~java
import org.testcontainers.containers.GenericContainer;
import org.testcontainers.utility.DockerImageName;

static final GenericContainer<?> REDIS =
    new GenericContainer<>(
        DockerImageName.parse(System.getProperty("redis.stack.image"))
    )
    .withExposedPorts(6379);
~~~

Pass `redis.stack.image` from test/CI configuration with a specific, verified image tag. Never default to `latest`, and never use a Redis image lacking Search/JSON if the integration requires those features.

Register the Spring Boot connection properties:

~~~java
@DynamicPropertySource
static void registerRedisProperties(DynamicPropertyRegistry registry) {
    registry.add("spring.data.redis.host", REDIS::getHost);
    registry.add(
        "spring.data.redis.port",
        () -> REDIS.getMappedPort(6379)
    );
    registry.add(
        "spring.ai.vectorstore.redis.initialize-schema",
        () -> true
    );
}
~~~

Property names and client types must match your Spring Boot/Spring AI version. If Redis requires ACLs or TLS, configure the test with proper username/password or certificates rather than accidentally testing an unauthenticated environment.

Test steps:

1. Confirm the server has the required Search/Query Engine and JSON modules.
2. Initialize `RedisVectorStore` and create the index.
3. Write `Document` records with vectors and metadata.
4. Run similarity search.
5. Verify declared `TAG`/`NUMERIC`/`TEXT` filters.
6. Verify returned IDs and metadata.
7. Delete `Document` records and confirm they no longer appear.

You can inspect indexes with `FT._LIST` and `FT.INFO` via `redis-cli` or a corresponding admin client. These are backend-specific checks complementing tests run through `VectorStore`.

## 13. When Not Using Testcontainers

Some CI environments or developer machines lack Docker. You can still run integration tests against a separately provisioned isolated service:

- A dedicated PostgreSQL database for tests.
- A separate PostgreSQL schema per pipeline run.
- A dedicated Redis instance or dedicated key prefix/index.
- A test-dedicated vector database project, collection, or namespace.
- A service running in a CI service container or pipeline-managed Docker Compose.

The application should accept endpoints via environment variables or a test profile, for example:

~~~yaml
spring:
  datasource:
    url: ${VECTOR_TEST_JDBC_URL}
    username: ${VECTOR_TEST_DB_USER}
    password: ${VECTOR_TEST_DB_PASSWORD}
~~~

Never put credentials in source code or commit `.env` files containing secrets. If a required environment variable is missing, tests should fail loudly rather than falling back to a local or production database.

Isolated environments must have clear provisioning and teardown procedures. If using a shared CI service, allocate namespaces/schemas per build ID and clean them up when the job finishes.

## 14. Designing Fixtures and Test Data

Test data should be small, understandable, and representative of business cases:

| Document | Content | Metadata |
|---|---|---|
| policy-refund | Refund conditions and deadlines | category=policy, language=vi |
| faq-refund | Frequently asked questions about refunds | category=faq, language=vi |
| manual-payment | Payment instructions | category=manual, language=vi |
| policy-en | Refund policy in English | category=policy, language=en |

Fixtures should include:

- A document clearly matching the query.
- A topically adjacent document that is not directly relevant.
- A document with a different `category` to verify filtering.
- A document with a different `language` or tenant.
- An empty-content or missing-metadata case to verify pipeline-layer validation.
- Stable IDs in shared test fixtures or unique UUIDs per test.

Avoid uncontrolled random data that causes results to vary between runs. When testing semantic ranking, use a fixed embedding model and fixed corpus; when testing only persistence/filtering, use deterministic fake vectors to avoid external model dependencies.

## 15. Separating Fake Embeddings from Real Embedding Providers

`VectorStore` integration tests need to test the backend. A fake embedding can return fixed vectors to verify:

- Vectors are written under the right schema.
- `Document` records can be retrieved.
- Metadata is stored and filterable.
- `delete` works.
- Dimensionality is controlled.

However, fixed vectors cannot prove semantic similarity works properly. To evaluate the real model, write separate provider contract tests:

1. Read the API key from CI secrets or a protected test environment.
2. Call the real model with a small set of texts.
3. Verify the response is non-empty and vector dimensions and values are valid.
4. Write and search in an isolated vector store.
5. Record the model/version and request cost if supplied by the provider.
6. Do not run these tests on every unit test run or with sensitive data.

You can categorize tests with tags, such as `vector-integration` and `embedding-provider-contract`, so CI runs them on appropriate schedules or pipelines. Real-provider tests are slower and subject to quotas and costs; do not let them make the core backend test suite depend on Internet access.

## 16. Testing Similarity Ranking

When testing ranking, use meaningful embeddings and a fixed dataset. A test that only checks whether a `Document` appears in results does not prove ranking order is appropriate.

You can structure the test as follows:

1. Ingest two documents with strong vs. weak relevance to the query.
2. Generate embeddings using the same model and settings.
3. Query with a `topK` large enough to retrieve both documents.
4. Assert the strongly relevant document ranks higher per the chosen criterion.
5. Record the model version and corpus fixture.

Do not assert a rigid absolute rank if the model provider may change server-side implementations. For providers where versions cannot be pinned, use thresholds or evaluate metrics over a query set instead of brittle exact-order assertions.

Evaluating Precision@K, Recall@K, MRR, and nDCG on a query/qrels dataset belongs to retrieval quality testing. Backend integration tests should focus on storage, filtering, and querying accuracy under the configured setup.

## 17. Testing Batches, Retries, and Partial Data

Batch ingestion can fail after the backend has already written part of the data. Tests should verify how the pipeline recovers:

- Write a batch with multiple IDs and verify state after a partial failure.
- Simulate a timeout after the backend has accepted the operation.
- Retry with deterministic IDs and verify no unexpected duplicates occur.
- Read the ingestion manifest or state to identify completed chunks.
- Rewrite only unverified chunks.
- Do not activate a new generation while required chunks are missing.

Do not assume `VectorStore.add(List<Document>)` is atomic across all backends. To test transactional behavior, examine the specific implementation and how the backend commits. For backends with different semantics, write adapter-specific integration tests.

## 18. Cleaning Up Data and Preventing Cross-Test Interference

Three common strategies exist:

| Strategy | Usage | Notes |
|---|---|---|
| Container per class/suite | Destroy the entire database when the suite ends | Faster than starting a container per test |
| Schema/index per test run | Create a dedicated namespace per build ID | Must clean up schema/index after the job |
| Unique IDs and fixture-level delete | Delete each created `Document` | Must run cleanup even when a test fails |

Do not rely solely on test transaction rollbacks to clean up the vector store. Depending on the implementation, the vector store may use a different connection or transaction than the test method. Verify transaction boundaries or use a dedicated database/container torn down after testing.

When running tests in parallel:

- Use UUIDs or unique prefixes for IDs.
- Never let two tests create/delete the same index simultaneously.
- Use separate schemas/databases if tests mutate schemas.
- Do not wipe the entire index in `AfterEach` while other tests are still using it.
- Share a container only when data and schemas are safely isolated.

## 19. Testing Permissions and Environment Configuration

Test the backend using a runtime account with production-equivalent privileges:

- Can connect and authenticate.
- Has privileges to write and query required data.
- Has privileges to read required metadata.
- Lacks broader administrative privileges if the application does not need them.
- Index/schema creation privileges are separated if required by the architecture.

For Redis, check ACL commands and key patterns; for PostgreSQL, check database roles, schema/table privileges, and extension permissions; for managed services, check API keys, projects, and collections.

Permission tests should include negative cases: an under-privileged account must receive a clear error. Never mask `NOPERM` or `permission denied` errors by running all tests with an admin account.

## 20. Waiting for Backend Readiness and Avoiding Flaky Tests

A container in `running` state is not necessarily ready to serve queries. PostgreSQL may not have finished init scripts; Redis Search may not have built its index yet; the application may connect before the extension is installed.

Best practices:

- Use a wait strategy tailored to the image and service.
- Run health/readiness checks before initializing the Spring context if needed.
- Verify extensions or modules before writing data.
- Wait for indexes to become ready using an observable condition.
- Use bounded retries for readiness checks.
- Collect container logs whenever startup or queries fail.

Do not use a fixed `Thread.sleep` to guess when the backend is ready. Too short a wait causes flakiness; too long slows down the suite. Wait on an observable condition with a maximum timeout.

## 21. Running Integration Tests in CI

A CI pipeline can be split into groups:

1. Fast unit tests requiring no Docker.
2. Backend integration tests launching PostgreSQL/PGvector or Redis Stack via Testcontainers.
3. Provider contract tests running on a schedule or upon model config changes, using protected secrets.
4. Retrieval benchmarks running against a versioned corpus/query set.

CI should archive:

- Container image versions.
- Spring Boot, Spring AI, and Testcontainers versions.
- Backend logs on test failure.
- Test results and execution durations.
- Fixture/schema versions.
- Model/provider versions for contract tests.

If CI does not support Docker, use a dedicated test service provisioned by the pipeline. Never substitute development or production endpoints just to make tests pass.

## 22. Common Issues When Testing Vector Stores

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Container fails to start | Docker daemon unavailable or image cannot be pulled | Check Docker, permissions, and image tag |
| PostgreSQL lacks `vector` type | `pgvector` extension not installed or created | Use an image with pgvector and run `CREATE EXTENSION` |
| Redis rejects `FT` commands | Redis image lacks Search/Query Engine | Use Redis Stack or a compatible image |
| Spring cannot connect to container | Misconfigured dynamic properties or container not started | Check container lifecycle and `DynamicPropertySource` |
| Dimension mismatch | Index config differs from embedding dimensions | Synchronize `dimensions` with the test model |
| Filter does not work | Field undeclared or wrong type | Check metadata schema and expression |
| Test passes alone but fails in suite | Shared data or index | Use unique IDs/schemas and isolate cleanup |
| Delete test still sees `Document` | Delete incomplete or query uses stale index | Check backend behavior and wait for consistency |
| Unstable ranking results | Model, data, or index changed | Pin model/corpus or use deterministic test vectors |
| CI timeout | Slow image pull, slow startup, or overloaded backend | Cache images, adjust timeouts reasonably, and inspect logs |
| Test hits the wrong database | Profile or environment variable fallback | Fail fast if the test endpoint is unconfigured |

## 23. End-to-End Integration Testing Workflow

~~~mermaid
flowchart TD
    A["Choose backend and pinned image version"] --> B["Start container or isolated environment"]
    B --> C["Wait for health/readiness"]
    C --> D["Install extension and initialize schema/index"]
    D --> E["Configure Spring with test endpoint"]
    E --> F["Provide deterministic embeddings"]
    F --> G["Write Documents with ID and metadata"]
    G --> H["Read back via similarity search"]
    H --> I["Verify filters, dimensions, and content"]
    I --> J["Test delete and retry behavior"]
    J --> K["Collect logs and results"]
    K --> L["Clean up data or destroy environment"]
~~~

Execute in order:

1. Select the target backend and supported image/version.
2. Start the container or provision an isolated test environment.
3. Wait for backend readiness.
4. Create extensions, schemas, or indexes.
5. Register endpoints and credentials in the Spring test context.
6. Use deterministic fake embeddings for backend tests.
7. Write `Document` records and verify content/metadata.
8. Run filter, delete, dimension, and batch tests.
9. Run separate provider contract tests if real-model verification is needed.
10. Collect logs, clean up data, and tear down the environment.

## 24. Checklist Before Accepting Integration Tests

- Tests connect to a real backend, without mocking `VectorStore`.
- Backend and image versions are pinned.
- Test environment has dedicated endpoints and credentials.
- Falling back to production is impossible.
- PostgreSQL has the `pgvector` extension, or Redis has Search/JSON as required.
- Schema/index is initialized and verified.
- Dimensions match the test embedding model.
- Tests exist for writing and retrieving `Document` records.
- Tests exist for metadata filtering.
- Tests exist for `delete` and post-deletion verification.
- Tests exist for schema/permission or dimension errors.
- Batch/retry behavior is tested according to backend semantics.
- Data and indexes are isolated across tests.
- Cleanup runs even when tests fail.
- Real providers are tested separately with controlled secrets/quotas.
- CI preserves backend logs and configuration versions on failure.

## 25. Principles to Apply

When testing real data stores with Testcontainers or an isolated environment:

1. Use a real backend to verify persistence, indexing, filtering, and deletion behavior.
2. Use Testcontainers when Docker is available and self-managed test lifecycles are needed.
3. Use a dedicated database/schema/namespace when CI provisions external test services.
4. Never allow tests to connect automatically to production data.
5. Pin image, extension, and backend versions.
6. Use deterministic embeddings to test the backend; test real models via separate contract tests.
7. Verify content, IDs, metadata, dimensions, and filters.
8. Do not assume atomic batch writes, synchronous deletes, or spanning transaction rollbacks across every backend.
9. Isolate data and clean up safely under parallel execution.
10. Collect backend logs and version configs to reproduce failures.

Testcontainers or an isolated environment lets you verify behaviors that mocks cannot confirm. Running Spring AI against real PostgreSQL/PGvector, Redis Search, or vector databases helps teams catch schema, dimension, filter, permission, and data-lifecycle bugs early. Combining backend tests using deterministic embeddings with separate provider contract tests yields a reliable test suite that runs reproducibly on both developer machines and CI.
