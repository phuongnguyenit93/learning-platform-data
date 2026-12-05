# Testing Behavior on Duplicate Writes, Dimension Mismatches, and Unsupported Filters

A vector store may handle normal write and search flows well while still failing on edge conditions: the same ID written multiple times, a vector whose dimensionality does not match the index, or a filter using an operator unsupported by the backend. These bugs can duplicate records, overwrite data unexpectedly, fail mid-batch during ingestion, or return records outside the allowed scope.

In the **SPRING_AI_EMBEDDINGS_VECTOR_STORE** module, Spring AI provides the `VectorStore` abstraction for adding, deleting, and searching documents. However, vector databases do not necessarily share identical semantics for every operation. Testing needs to establish the contract of the active backend, inspect state before and after operations, and ensure filters are never silently ignored.

## 1. Test Objectives

| Scenario | Risk | What to Verify |
|---|---|---|
| Duplicate ID write | Duplicate records, accidental overwrites, or retries creating distinct records | `add` behavior, `upsert` replace-by-ID semantics, and idempotency |
| Vector dimension mismatch | Database write errors, incomparable vectors, or inconsistent data | Vectors match collection/index dimensionality before writing and querying |
| Unsupported filter | Backend drops predicates or queries fail with unclear causes | Unsupported filters must be rejected explicitly; supported predicates filter data accurately |

Do not merely check whether a method throws an exception. After each operation, verify the vector store state: which IDs exist, what content is stored, what metadata remains, whether the record count changed, and whether search results obey the filter.

## 2. Choosing the Right Test Layer

Combine unit tests, contract tests, and integration tests:

| Layer | Component | Goal |
|---|---|---|
| Unit test | Service orchestrating `VectorStore`, dimension validator, and filter policy | Verify application logic, exception mapping, and skipping backend calls on invalid input |
| Contract test | A shared suite run against each `VectorStore` implementation | Verify `add`/`upsert`/`delete`/`search` behaviors the application relies on |
| Integration test | Real backend via Testcontainers or isolated test environment | Verify SQL/schema, dimension constraints, payload/filters, and actual semantics |
| End-to-end test | Ingestion through retrieval | Verify IDs, metadata, filters, and final results in a live flow |

Mocks are useful to check whether a service passes the right IDs, filters, or call counts. However, mocks cannot prove the database actually rejects wrong-dimension vectors or that the backend executes filters as expected. Those behaviors require integration tests against the actual vector store.

## 3. Testing Duplicate IDs: Distinguishing add and upsert

In Spring AI 2.1, `VectorStore.add(List<Document>)` adds documents and may generate embeddings via `EmbeddingModel`. Behavior when an ID already exists depends on the underlying implementation. The API notes that backends may check for duplicate IDs and throw an exception; do not assume every store automatically replaces existing records.

`VectorStore.upsert(List<EmbeddedDocument>)` has different semantics: the caller supplies precomputed embeddings; if the ID already exists the old record is replaced, and if it does not exist a new record is created. Upsert is opt-in per implementation; the default method throws `UnsupportedOperationException`. Therefore, verify that the chosen backend supports upsert before relying on those semantics.

| Operation | Behavior to Test |
|---|---|
| `add` with a new ID | Creates the document and vector |
| Repeated `add` with the same ID | Matches backend contract: reject, ignore, or replace if the backend documents it |
| `upsert` with a new ID | Creates one document |
| Repeated `upsert` with same ID, changed text | Replaces content, metadata, and vector for that ID |
| Retrying the same `upsert` batch | Creates no duplicate records |
| Two different IDs with identical text | Both documents remain independent when IDs differ |

Do not infer `upsert` semantics from `add` results, and do not write a generic test expecting every backend to handle duplicate IDs identically.

## 4. Testing Replace-by-ID with EmbeddedDocument

`EmbeddedDocument` pairs a `Document` with a precomputed vector. It serves as the input to `upsert`, letting you test write operations without depending on an external embedding service.

Example verifying an ID is replaced on a second `upsert`:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.List;
import java.util.Map;

import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.junit.jupiter.api.Test;
import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.EmbeddedDocument;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;

@SpringBootTest
class VectorStoreUpsertTest {

    private final VectorStore vectorStore;

    @Autowired
    VectorStoreUpsertTest(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    @Test
    void upsertReplacesExistingId() {
        String testRun = "duplicate-id-contract";

        Document first = new Document(
            "policy-001",
            "Leave policy old version",
            Map.of("testRun", testRun, "version", 1)
        );
        vectorStore.upsert(List.of(
            new EmbeddedDocument(first, new float[] {1.0f, 0.0f, 0.0f})
        ));

        Document replacement = new Document(
            "policy-001",
            "Leave policy new version",
            Map.of("testRun", testRun, "version", 2)
        );
        vectorStore.upsert(List.of(
            new EmbeddedDocument(replacement, new float[] {0.0f, 1.0f, 0.0f})
        ));

        List<Document> stored = vectorStore.similaritySearch(
            SearchRequest.builder()
                .query("leave policy")
                .topK(20)
                .similarityThresholdAll()
                .filterExpression("testRun == 'duplicate-id-contract'")
                .build()
        );

        assertThat(stored)
            .filteredOn(document -> document.getId().equals("policy-001"))
            .singleElement()
            .satisfies(document -> {
                assertThat(document.getText())
                    .isEqualTo("Leave policy new version");
                assertThat(document.getMetadata().get("version")).isEqualTo(2);
            });
    }
}
```

This is a contract test for stores supporting upsert. `similarityThresholdAll()` reads back every record within the test scope regardless of vector ranking. The `testRun` filter isolates test data; for backends that do not support this filter, use a dedicated collection/table or clean up data after each test.

## 5. Testing add Behavior on Duplicate IDs

For `add`, tests must match the implementation's contract. If the backend is configured to reject duplicate IDs, you can write:

```java
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import java.util.List;
import java.util.Map;

import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.junit.jupiter.api.Test;
import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.VectorStore;

@SpringBootTest
class VectorStoreAddDuplicateTest {

    private final VectorStore vectorStore;

    @Autowired
    VectorStoreAddDuplicateTest(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    @Test
    void addRejectsDuplicateIdWhenBackendContractRequiresIt() {
        Document first = new Document(
            "doc-duplicate",
            "First content",
            Map.of("testRun", "add-duplicate")
        );
        Document second = new Document(
            "doc-duplicate",
            "Second content",
            Map.of("testRun", "add-duplicate")
        );

        vectorStore.add(List.of(first));

        assertThatThrownBy(() -> vectorStore.add(List.of(second)))
            .isInstanceOf(IllegalStateException.class);
    }
}
```

`IllegalStateException` above is only an example if the adapter/backend defines and normalizes duplicates into that exception type. If the backend throws `DuplicateKeyException`, a specific HTTP error, or documents ignore/replace semantics, test the actual contract. Do not force every vector store to throw the exact same exception class.

After a duplicate operation, read back the data to verify that old content remains intact if the backend rejects/ignores, or that new content replaced it if the backend specifies replace. Merely asserting an exception without checking post-failure state can miss cases where a batch partially succeeded.

## 6. Idempotent Retries and Partial Batch Writes

A batch can fail after the backend has already written some points. On retry, if new random IDs are generated per run, the system may create duplicates. Using deterministic IDs and replace-by-ID `upsert` makes re-running the same batch safer.

Cases to test:

1. `upsert` a batch once, then `upsert` the exact same batch again.
2. `upsert` the same ID with unchanged payload/text.
3. `upsert` the same ID with updated content.
4. Simulate a failure after part of a batch, then retry the full batch.
5. Verify the count of unique IDs and final content after retry.

Spring AI 2.1 includes `AbstractVectorStoreUpsertTests`, a shared contract test suite for implementations supporting upsert. It tests `replaceById`, writing across multiple batches, `retryIdempotent`, `wrongDimensionRejectedBeforeWrite`, and content reference round-trips. For custom vector stores, implement a similar contract suite rather than testing only the happy path.

## 7. Vector Dimensions as a Collection Contract

An embedding is a floating-point array with a fixed element count. If a collection is created with `dimensions = 1536`, every vector written and every query vector must have exactly 1,536 elements. Vectors of 1,535 or 1,537 dimensions cannot be compared directly in the same vector space.

Dimension sources to reconcile:

- `EmbeddingModel.dimensions()` — the dimension count the model declares it produces.
- Vector store `dimensions` configuration.
- Dimensions in the existing schema/index/collection.
- Actual length of each `float[]` returned by an embedding call.
- Query vector dimensions if the application computes query vectors itself.

Do not check only once at startup. Model endpoints can be reconfigured, batch inputs can originate from another pipeline, or a new model can have different dimensions. When accepting caller-supplied embeddings, validate every vector prior to upsert.

## 8. Checking Empty Vectors, Wrong Dimensions, and Non-Finite Values

| Input | Expectation |
|---|---|
| `null` or empty vector | Reject before writing |
| Fewer dimensions than collection | Reject, create no record |
| More dimensions than collection | Reject, create no record |
| Contains `NaN` | Reject |
| Contains `Infinity` or `-Infinity` | Reject |
| Exact dimensions, all finite elements | Allow to proceed |

`EmbeddedDocument` in Spring AI 2.1 validates upon creation that the vector is non-empty and contains no `NaN` or infinite values. Stores supporting `upsert` and query-embedding search also validate vector width against the configured dimension or existing index before sending to the backend. Even so, integration tests should still verify no partial records are written when dimensions are wrong.

Example application-layer validator:

```java
public final class EmbeddingDimensionValidator {

    private final int expectedDimensions;

    public EmbeddingDimensionValidator(int expectedDimensions) {
        if (expectedDimensions <= 0) {
            throw new IllegalArgumentException("expectedDimensions must be positive");
        }
        this.expectedDimensions = expectedDimensions;
    }

    public void validate(float[] vector) {
        if (vector == null || vector.length == 0) {
            throw new IllegalArgumentException("Embedding must not be empty");
        }
        if (vector.length != expectedDimensions) {
            throw new IllegalArgumentException(
                "Expected " + expectedDimensions + " dimensions but got " + vector.length
            );
        }
        for (float value : vector) {
            if (!Float.isFinite(value)) {
                throw new IllegalArgumentException("Embedding contains a non-finite value");
            }
        }
    }
}
```

This validator does not replace the vector store's checks. It surfaces clear errors at the application boundary and stops bad data from traveling deeper into the pipeline.

## 9. Testing Dimensions Before Writing

You can write unit tests for the validator:

```java
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.assertj.core.api.Assertions.assertThatCode;

import org.junit.jupiter.api.Test;

class EmbeddingDimensionValidatorTest {

    private final EmbeddingDimensionValidator validator =
        new EmbeddingDimensionValidator(3);

    @Test
    void acceptsExpectedDimension() {
        assertThatCode(() -> validator.validate(new float[] {0.1f, 0.2f, 0.3f}))
            .doesNotThrowAnyException();
    }

    @Test
    void rejectsShortVector() {
        assertThatThrownBy(() -> validator.validate(new float[] {0.1f, 0.2f}))
            .isInstanceOf(IllegalArgumentException.class);
    }

    @Test
    void rejectsLongVector() {
        assertThatThrownBy(() -> validator.validate(new float[] {0.1f, 0.2f, 0.3f, 0.4f}))
            .isInstanceOf(IllegalArgumentException.class);
    }

    @Test
    void rejectsNonFiniteValues() {
        assertThatThrownBy(() -> validator.validate(new float[] {0.1f, Float.NaN, 0.3f}))
            .isInstanceOf(IllegalArgumentException.class);
    }
}
```

For integration tests, send an `EmbeddedDocument` with a wrong-dimension vector to a store configured with a specific dimension, verify the operation is rejected, and read back to prove that ID does not exist. When testing on PGvector, PostgreSQL's `vector(n)` column acts as a final line of defense; however, database errors can be less friendly than early validation at the application/store layer.

## 10. Changing Embedding Models and Dimensions

Two models with identical dimensionality do not necessarily produce vectors in the same semantic space. Switching models can render old and new vectors incompatible even when widths match. Conversely, changing dimensionality definitely requires an index/schema of matching width.

Migration tests should verify:

- The old collection/table rejects new vectors with mismatched dimensions.
- The new index is created with the new dimensionality.
- Vectors from two incompatible models/profiles are never mixed in the same space.
- Query embeddings use the same model/profile as the searched data.
- Cutover to the new index happens only after backfill and verification complete.

Never alter the dimensionality of an existing populated collection and assume old vectors convert automatically. A safe workflow typically creates a new generation/index, re-embeds content, verifies retrieval, and only then switches traffic.

## 11. Filter Expressions Are Portable but Do Not Cover Every Backend

Spring AI provides `FilterExpressionBuilder` and filter strings to express metadata predicates partially independent of vector store native syntax. Common operators include:

- Comparisons `==`, `!=`, `>`, `>=`, `<`, `<=`.
- `IN`, `NOT IN`.
- Logical combinations `AND`, `OR`, `NOT`.
- Certain null-check expressions.

However, not every vector store implements every operator. Spring AI documentation notes that `IS NULL` and `IS NOT NULL` are not yet supported across all implementations. Backends may also have native capabilities such as full-text, nested filters, geo filters, or specialized payload operators.

Consequently, a filter that runs on `PgVectorStore` does not prove it runs on Qdrant, Milvus, Redis, or every other adapter. Maintain a capability matrix for each backend supported by your application.

## 12. Testing Supported Filters

Create fixtures with documents across different tenants and statuses:

| ID | tenantId | status | category |
|---|---|---|---|
| a-1 | acme | PUBLISHED | policy |
| a-2 | acme | DRAFT | policy |
| b-1 | globex | PUBLISHED | policy |
| a-3 | acme | PUBLISHED | guide |

Example of a supported filter:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.List;

import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.junit.jupiter.api.Test;
import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.ai.vectorstore.filter.Filter;
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;

@SpringBootTest
class VectorStoreFilterIntegrationTest {

    private final VectorStore vectorStore;

    @Autowired
    VectorStoreFilterIntegrationTest(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    @Test
    void combinesTenantAndStatusFilters() {
        FilterExpressionBuilder b = new FilterExpressionBuilder();
        Filter.Expression filter = b.and(
            b.eq("tenantId", "acme"),
            b.eq("status", "PUBLISHED")
        ).build();

        List<Document> results = vectorStore.similaritySearch(
            SearchRequest.builder()
                .query("HR regulations")
                .topK(20)
                .similarityThresholdAll()
                .filterExpression(filter)
                .build()
        );

        assertThat(results)
            .allSatisfy(document -> {
                assertThat(document.getMetadata().get("tenantId")).isEqualTo("acme");
                assertThat(document.getMetadata().get("status")).isEqualTo("PUBLISHED");
            });
    }
}
```

The test above verifies every returned result satisfies the filter. In a real test suite, ingest fixtures before running and assert `a-1` and `a-3` are the allowed IDs while `a-2` and `b-1` are strictly excluded. Use `similarityThresholdAll()` so similarity thresholds do not alter the candidate set under test.

## 13. Testing Unsupported Filters

Example with `IS NULL`:

```java
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.junit.jupiter.api.Test;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.ai.vectorstore.filter.Filter;
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;

@SpringBootTest
class UnsupportedFilterIntegrationTest {

    private final VectorStore vectorStore;

    @Autowired
    UnsupportedFilterIntegrationTest(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    @Test
    void rejectsNullCheckWhenBackendDoesNotSupportIt() {
        Filter.Expression unsupported =
            new FilterExpressionBuilder().isNull("optionalField").build();

        assertThatThrownBy(() -> vectorStore.similaritySearch(
            SearchRequest.builder()
                .query("user guide document")
                .filterExpression(unsupported)
                .build()
        )).isInstanceOf(UnsupportedOperationException.class);
    }
}
```

`UnsupportedOperationException` above is just an illustrative adapter contract test. Real backends may throw a converter exception or backend-specific exception. Assert the exception type standardized in your project's adapter or verified for your backend version. What matters is that the filter never vanishes silently and the query never returns records outside the intended conditions.

For security-critical tenant/ACL filters, if a backend does not support an expression, the application must reject the query or fall back to a verified alternative strategy. Never strip the predicate and proceed with the search.

## 14. Capability Matrix per VectorStore

Document filter capabilities by backend and version:

| Capability | PgVector | Qdrant | Milvus | Other Backends |
|---|---|---|---|---|
| Equality | Test | Test | Test | Test |
| Range | Test | Test | Test | Test |
| IN / NOT IN | Test | Test | Test | Test |
| AND / OR | Test | Test | Test | Test |
| IS NULL | Per adapter/version | Per adapter/version | Per adapter/version | Per adapter/version |
| Nested/array filter | Native/adapter-specific | Native/adapter-specific | Native/adapter-specific | Native/adapter-specific |
| Full-text/geo filter | Native/adapter-specific | Native/adapter-specific | Native/adapter-specific | Native/adapter-specific |

This table is a test-tracking template, not a claim that every backend supports every feature. Fill in verified results after running contract tests against your exact library and server versions.

## 15. Never Let Filters Be Silently Ignored

A severe bug occurs when an adapter does not understand an operator yet still sends a query missing part of the predicate. For example, the application requests:

```text
tenantId == 'acme' AND optionalField IS NULL
```

If the backend executes only `tenantId == 'acme'` and drops `IS NULL`, results may still look valid while containing unauthorized documents. Tests must catch this scenario.

Key principles:

1. Validate filter capabilities before calling the backend if the application knows the backend lacks support for an operator.
2. If the backend returns a conversion/unsupported error, translate it into a clear application error and do not retry it as a transient fault.
3. Never fall back to an unfiltered query when filtering fails.
4. For security filters, include negative-control records belonging to other tenants.
5. Emit metrics on filter rejections and log the operator, backend, and version without logging sensitive data.

## 16. Using Testcontainers to Test Real Backends

Testcontainers lets you run PostgreSQL with pgvector within the integration test lifecycle, without connecting to a shared database. Testcontainers supports the `pgvector/pgvector` image and JDBC URLs formatted as `jdbc:tc:pgvector:pg16:///databaseName`.

Typical test dependencies using Maven and the Spring AI 2.1 BOM:

```xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-test</artifactId>
    <scope>test</scope>
</dependency>
<dependency>
    <groupId>org.testcontainers</groupId>
    <artifactId>postgresql</artifactId>
    <scope>test</scope>
</dependency>
<dependency>
    <groupId>org.testcontainers</groupId>
    <artifactId>junit-jupiter</artifactId>
    <scope>test</scope>
</dependency>
```

Example configuring a 3-dimensional store in tests:

```java
import org.springframework.ai.test.vectorstore.FixedDimensionEmbeddingModel;
import org.springframework.ai.vectorstore.pgvector.PgVectorStore;
import org.springframework.jdbc.core.JdbcTemplate;

PgVectorStore createTestStore(JdbcTemplate jdbcTemplate) {
    return PgVectorStore.builder(
            jdbcTemplate,
            new FixedDimensionEmbeddingModel(3)
        )
        .dimensions(3)
        .vectorTableName("vector_store_contract_test")
        .initializeSchema(true)
        .build();
}
```

`FixedDimensionEmbeddingModel` produces deterministic vectors without calling a hosted embedding service, keeping tests reproducible and free of API costs. Dimension tests must deliberately pass matching and mismatched vector fixtures; avoid relying on a live model and external responses.

Example container initialization:

```java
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
            .withPassword("test");
}
```

When creating a `DataSource` manually, obtain the JDBC URL, username, and password from the container; run `CREATE EXTENSION IF NOT EXISTS vector` if required by the image/schema setup. Use a dedicated table for tests, clean up between cases, and never accidentally connect to development or production databases.

## 17. Leveraging Spring AI's Contract Tests

Spring AI 2.1 provides two helpful abstract test suites:

- `BaseVectorStoreTests`: shared tests for delete by ID, delete by filter, and delete with filter strings.
- `AbstractVectorStoreUpsertTests`: tests for replace-by-ID, writing across multiple batches, idempotent retries, rejecting wrong dimensions before write, and content reference round-trips.

An implementation can extend the appropriate suite, supply a configured `VectorStore` inside `executeTest(...)`, and specify the required dimensions via `embeddingDimensions()`. This allows the same contract suite to run across multiple backends and catches behavioral differences when upgrading versions.

Example upsert test skeleton:

```java
import java.util.function.Consumer;

import org.springframework.ai.test.vectorstore.AbstractVectorStoreUpsertTests;
import org.springframework.ai.vectorstore.VectorStore;

class PgVectorStoreUpsertContractTest extends AbstractVectorStoreUpsertTests {

    @Override
    protected int embeddingDimensions() {
        return 3;
    }

    @Override
    protected void executeTest(Consumer<VectorStore> testFunction) {
        VectorStore store = createIsolatedPgVectorStore();
        testFunction.accept(store);
    }

    private VectorStore createIsolatedPgVectorStore() {
        // Create a store using Testcontainers, a dedicated table, and dimension = 3.
        // Return a PgVectorStore with initialized schema.
        throw new UnsupportedOperationException("Provide test fixture");
    }
}
```

This is an integration skeleton; `createIsolatedPgVectorStore()` must be wired to your project's Testcontainers fixture. Never share tables across parallel tests if tests may delete or modify the same IDs.

## 18. Isolating Test Data and Avoiding Flaky Tests

Vector search ranks results by vector similarity, so tests should not depend on a single item ranking first when the goal is to verify persistence or filtering. Best practices:

- Use namespaced IDs per test or test run.
- Use `testRunId` metadata to filter test records when the backend supports it.
- Use `similarityThresholdAll()` when checking record existence rather than ranking.
- Use deterministic embeddings and intentional vector fixtures.
- Wait for write completion if the backend executes asynchronously.
- Verify post-write state instead of relying solely on the write command response.
- Clean up only the IDs created by the test; avoid broad filter deletes that could wipe other tests' data.
- Create separate collections/tables when running in parallel or testing different schemas.

Never use random vectors in tests without a fixed seed. Never use a remote embedding model in unit tests, as latency, quotas, network errors, and model revisions can make outcomes fluctuate.

## 19. Recommended Test Matrix

| Group | Test Case | Expected Outcome |
|---|---|---|
| Add | New ID | Exactly one document exists |
| Add duplicate | Same ID, same content | Follows backend contract |
| Add duplicate | Same ID, different content | Does not overwrite outside contract |
| Upsert | New ID | Creates document |
| Upsert | Existing ID, new content | Replace-by-ID |
| Retry | Resend same upsert batch | No duplicate IDs |
| Batch | Partial batch failure followed by retry | Consistent final state |
| Dimension | Vector shorter than index | Rejected before write |
| Dimension | Vector longer than index | Rejected before write |
| Dimension | Contains `NaN`/`Infinity` | Rejected |
| Query vector | Dimension mismatch with collection | Rejected without querying backend improperly |
| Filter | Supported equality/range | Returns only matching documents |
| Filter | Unsupported operator | Clear error or rejected at application boundary |
| Filter | Tenant filter | Never returns another tenant's documents |
| Filter | Unsupported filter in security query | Never falls back to unfiltered query |
| Version | Spring AI/backend upgrade | Contract suite still passes |

## 20. Troubleshooting Common Failures

| Symptom | Possible Cause | How to Verify |
|---|---|---|
| Rewriting the same ID creates an extra row | Unstable ID or backend does not upsert | Count unique IDs and check which write API is called |
| `add` throws duplicate exception | Backend enforces unique IDs | Inspect post-error state and use `upsert` if appropriate |
| `upsert` throws `UnsupportedOperationException` | Implementation has not opted in | Check supported backends list and version capabilities |
| Wrong-dimension write fails in DB | Dimensions not validated at store/app layer | Test pre-write guards and inspect schema |
| Query returns no results after model change | Old vectors and new queries are in different semantic spaces | Verify model profile and dimensions |
| Filter is not applied | Operator/field unsupported by backend or converter bug | Test with multi-tenant negative-control fixtures |
| Filter returns another tenant's results | Predicate dropped or metadata not written | Inspect metadata payload and fail-closed behavior |
| Flaky pass/fail tests | Non-deterministic ranking, shared data, or non-deterministic embeddings | Use isolated IDs, threshold-all, and fixed embeddings |

## 21. Checklist Before Releasing an Adapter / Vector Store

- [ ] Duplicate ID contract for `add` is documented and verified.
- [ ] Whether the backend supports `upsert` has been verified.
- [ ] `upsert` with the same ID properly replaces content, metadata, and embedding.
- [ ] Batch retries do not create duplicate records.
- [ ] Empty vectors, wrong dimensions, `NaN`, and `Infinity` are rejected.
- [ ] Dimension mismatches leave no partial records behind.
- [ ] Query embeddings match the collection's width.
- [ ] Filter operators are inventoried per backend and version.
- [ ] Unsupported filters are explicitly rejected without silently dropping predicates.
- [ ] Tenant/ACL tests prove zero cross-tenant leakage.
- [ ] Integration tests run against a real backend via Testcontainers or an isolated environment.
- [ ] Spring AI's contract suite runs for operations supported by the backend.
- [ ] Test data is isolated and cleaned up by ID/namespace.

## 22. Conclusion

Vector store testing must verify each backend's specific contract. `add` has no uniform duplicate semantics; `upsert` in Spring AI 2.1 provides replace-by-ID semantics but works only on implementations that support it. Dimensions must match the index/collection and be validated prior to writes or queries. The Filter DSL lets you share portions of metadata expressions, yet not every backend supports every operator; unsupported filters must be rejected explicitly, especially when enforcing tenant or ACL boundaries. Combining unit tests, contract tests, Testcontainers, and post-operation state verification helps catch duplicate records, wrong-dimension vectors, and dropped filter predicates early.

## Official References

- [Spring AI VectorStore API — add, upsert, delete](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/vectorstore/VectorStore.html)
- [Spring AI EmbeddedDocument API](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/vectorstore/EmbeddedDocument.html)
- [Spring AI AbstractVectorStoreUpsertTests](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/test/vectorstore/AbstractVectorStoreUpsertTests.html)
- [Spring AI FixedDimensionEmbeddingModel](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/test/vectorstore/FixedDimensionEmbeddingModel.html)
- [Spring AI Metadata Filters](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/rag/vector-store/filters.html)
- [Spring AI PGvector](https://docs.spring.io/spring-ai/reference/api/vectordbs/pgvector.html)
- [Spring AI 2.1 Upgrade Notes — vector dimensions and upsert](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/upgrading/spring-ai-2-1.html)
- [Testcontainers PostgreSQL and pgvector](https://java.testcontainers.org/modules/databases/postgres/)
