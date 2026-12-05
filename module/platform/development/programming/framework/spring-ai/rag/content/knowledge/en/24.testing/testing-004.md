# Testing Mocked Retrievers with Deterministic Document Sets

A retriever is the component that turns a question into a list of documents usable as evidence for a RAG answer. If every test calls a real vector database, results can shift due to indexed data, embedding provider changes, metric configuration, latency, or environment state. That makes unit tests hard to reproduce and hard to diagnose when they fail.

A reliable testing approach is to predefine a deterministic set of `Document` objects and use a mock or fake to return that exact set per scenario. Tests can verify that the application calls the retriever with the proper query, handles the result list correctly, preserves metadata, and excludes out-of-scope documents from context. With Spring AI, you can mock `VectorStore` to test `VectorStoreDocumentRetriever`, or mock `DocumentRetriever` to focus on testing the service layer above it.

Mocked tests verify the application's contract and processing flow. They do not prove that embeddings, similarity metrics, or the vector backend's search algorithm work properly. Those behaviors require separate integration tests with a real vector store and controlled test data.

## Scope of Testing

In Spring AI RAG, the retrieval flow typically includes these steps:

1. Receive a question or `Query` from the application layer.
2. Convert the query into a search request for `VectorStore`.
3. Apply `topK`, similarity threshold, and metadata filters.
4. Receive a list of `Document` objects.
5. Validate results, metadata, and access permissions.
6. Pass valid documents to context construction or post-processing.

Split tests by responsibility:

| Test type | Component under test | Requires a real vector database? |
|---|---|---|
| `VectorStoreDocumentRetriever` unit test | How the retriever builds search requests and forwards results from `VectorStore` | No; mock `VectorStore` |
| Service unit test using retriever | How the application handles `Document` lists, empty results, duplicates, metadata, and context | No; mock `DocumentRetriever` or use a fake |
| Adapter integration test | How the adapter calls the backend, stores vectors, filters metadata, and returns results | Yes |
| Evaluation test | Retrieval quality on a labeled query/document dataset | Usually requires a fixed test index |

Do not rely on a single test to conclude that the entire RAG pipeline works correctly. Mocking at the right boundaries makes it clear which layer owns a failure.

## Create a Deterministic Document Fixture Set

A fixture is test data defined directly in source code or test resource files. A good fixture has stable IDs, recognizable content, and sufficient metadata to assert outcomes.

Example with three documents:

| ID | Content | Notable metadata |
|---|---|---|
| `chunk-mfa-01` | Administrator accounts must enable MFA before accessing production. | `sourceId=policy-access-v3`, `section=4.2`, `tenantId=tenant-a` |
| `chunk-mfa-02` | Service accounts may be exempted from MFA if approval requirements are met. | `sourceId=policy-access-v3`, `section=4.3`, `tenantId=tenant-a` |
| `chunk-audit-01` | The audit team checks the percentage of administrator accounts with MFA enabled each month. | `sourceId=audit-procedure-v2`, `section=7.1`, `tenantId=tenant-a` |

Using the `Document` constructor with an explicit ID, text, and metadata keeps tests independent of auto-generated IDs:

~~~java
import java.util.List;
import java.util.Map;

import org.springframework.ai.document.Document;

final class RetrievalFixtures {

    private RetrievalFixtures() {}

    static List<Document> mfaDocuments() {
        return List.of(
                new Document(
                        "chunk-mfa-01",
                        "Administrator accounts must enable MFA before accessing production.",
                        Map.of(
                                "sourceId", "policy-access-v3",
                                "section", "4.2",
                                "tenantId", "tenant-a",
                                "language", "en")),
                new Document(
                        "chunk-mfa-02",
                        "Service accounts may be exempted from MFA if approval requirements are met.",
                        Map.of(
                                "sourceId", "policy-access-v3",
                                "section", "4.3",
                                "tenantId", "tenant-a",
                                "language", "en")),
                new Document(
                        "chunk-audit-01",
                        "The audit team checks the percentage of administrator accounts with MFA enabled each month.",
                        Map.of(
                                "sourceId", "audit-procedure-v2",
                                "section", "7.1",
                                "tenantId", "tenant-a",
                                "language", "en"))
        );
    }
}
~~~

Fixtures should be small enough that readers immediately grasp what each document represents. Avoid random data or calling an LLM to generate content during tests, as results become hard to reproduce. For special cases, create dedicated fixtures rather than modifying shared data across many tests.

### Properties to Fix

- The ID of each `Document`.
- Text and language.
- `sourceId`, version, section/page, or citation anchor.
- Tenant and authorization metadata under test.
- Result list order when ordering is part of the contract.
- Edge cases such as empty lists, missing metadata, or malformed data.

There is no need to add fake vector embeddings to metadata if the test only checks `Document` propagation. If you are testing a custom similarity algorithm, create fixed numeric vectors and test it separately.

## Mock VectorStore to Test VectorStoreDocumentRetriever

Spring AI provides `VectorStoreDocumentRetriever` to use `VectorStore` as a source of `Document` objects. You can mock `VectorStore.similaritySearch(SearchRequest)` with Mockito to return a deterministic fixture list.

The example below uses JUnit 5, Mockito, and AssertJ. These test libraries are typically provided via `spring-boot-starter-test` in a Spring Boot project:

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import java.util.List;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import org.springframework.ai.document.Document;
import org.springframework.ai.rag.Query;
import org.springframework.ai.rag.retrieval.search.VectorStoreDocumentRetriever;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;

@ExtendWith(MockitoExtension.class)
class VectorStoreDocumentRetrieverTest {

    @Mock
    private VectorStore vectorStore;

    @Test
    void shouldReturnTheDocumentsProvidedByVectorStore() {
        List<Document> fixture = RetrievalFixtures.mfaDocuments();
        when(vectorStore.similaritySearch(any(SearchRequest.class)))
                .thenReturn(fixture);

        var retriever = VectorStoreDocumentRetriever.builder()
                .vectorStore(vectorStore)
                .topK(3)
                .similarityThreshold(0.65)
                .build();

        List<Document> actual = retriever.retrieve(
                new Query("What are the MFA requirements for administrator accounts?"));

        assertThat(actual)
                .extracting(Document::getId)
                .containsExactly(
                        "chunk-mfa-01",
                        "chunk-mfa-02",
                        "chunk-audit-01");

        assertThat(actual.get(0).getMetadata())
                .containsEntry("sourceId", "policy-access-v3")
                .containsEntry("section", "4.2")
                .containsEntry("tenantId", "tenant-a");

        verify(vectorStore).similaritySearch(any(SearchRequest.class));
    }

    @Test
    void shouldBuildSearchRequestFromTheIncomingQueryAndSettings() {
        when(vectorStore.similaritySearch(any(SearchRequest.class)))
                .thenReturn(List.of());

        var retriever = VectorStoreDocumentRetriever.builder()
                .vectorStore(vectorStore)
                .topK(4)
                .similarityThreshold(0.72)
                .build();

        String queryText = "How is MFA compliance checked?";
        retriever.retrieve(new Query(queryText));

        ArgumentCaptor<SearchRequest> captor =
                ArgumentCaptor.forClass(SearchRequest.class);
        verify(vectorStore).similaritySearch(captor.capture());

        SearchRequest request = captor.getValue();
        assertThat(request.getQuery()).isEqualTo(queryText);
        assertThat(request.getTopK()).isEqualTo(4);
        assertThat(request.getSimilarityThreshold()).isEqualTo(0.72);
    }

    @Test
    void shouldReturnAnEmptyListWhenVectorStoreHasNoMatches() {
        when(vectorStore.similaritySearch(any(SearchRequest.class)))
                .thenReturn(List.of());

        var retriever = VectorStoreDocumentRetriever.builder()
                .vectorStore(vectorStore)
                .topK(5)
                .similarityThreshold(0.7)
                .build();

        List<Document> actual = retriever.retrieve(
                new Query("Policy that does not exist in fixture"));

        assertThat(actual).isEmpty();
    }
}
~~~

The first test verifies that the retriever returns the exact `Document` objects supplied by the mocked vector store with metadata intact. The second test uses `ArgumentCaptor` to inspect the query text, `topK`, and threshold forwarded by the retriever to `VectorStore`. The third test confirms that no matches are handled as an empty list.

Package names, builders, and getters must match the Spring AI version in your project. APIs can vary across versions; adjust imports or retriever construction to match your actual dependency. The test objective remains the same: mock right at the `VectorStore` boundary, fix inputs and outputs, and inspect the constructed search request.

### Limitations of Tests Using a Mocked VectorStore

In the example above, Mockito returns the fixture regardless of the `topK` or threshold on the search request. Consequently:

- The test proves the retriever passed the query and configuration correctly.
- The test proves the application handles returned `Document` objects properly.
- The test does not prove the real backend filters by threshold accurately.
- The test does not prove semantically close embeddings rank correctly.
- The test does not prove metadata filters are enforced accurately in the database.

Never assert that documents below the threshold are excluded if your mock always returns a fixed list. To verify that behavior, use a fake with explicit logic or an integration test against the backend.

## Mock DocumentRetriever to Test Upper Service Layers

Many applications do not invoke `VectorStoreDocumentRetriever` directly everywhere. Business services typically depend on the `DocumentRetriever` abstraction. When testing a service, mock this abstraction to focus on service logic without pulling vector store details into the test.

Example context-building service:

~~~java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.rag.Query;
import org.springframework.ai.rag.retrieval.DocumentRetriever;

public class EvidenceContextService {

    private final DocumentRetriever retriever;

    public EvidenceContextService(DocumentRetriever retriever) {
        this.retriever = retriever;
    }

    public List<Document> findEvidence(String question) {
        if (question == null || question.isBlank()) {
            throw new IllegalArgumentException("Question must not be blank");
        }

        return retriever.retrieve(new Query(question));
    }
}
~~~

Testing the service with a fixed fixture:

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.argThat;

import java.util.List;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import org.springframework.ai.document.Document;
import org.springframework.ai.rag.Query;
import org.springframework.ai.rag.retrieval.DocumentRetriever;

@ExtendWith(MockitoExtension.class)
class EvidenceContextServiceTest {

    @Mock
    private DocumentRetriever retriever;

    @Test
    void shouldPassTheQuestionAndReturnRetrievedEvidence() {
        List<Document> fixture = RetrievalFixtures.mfaDocuments();
        when(retriever.retrieve(any(Query.class))).thenReturn(fixture);

        var service = new EvidenceContextService(retriever);
        List<Document> actual = service.findEvidence(
                "What are the MFA exemption conditions for service accounts?");

        assertThat(actual)
                .extracting(Document::getId)
                .containsExactly(
                        "chunk-mfa-01",
                        "chunk-mfa-02",
                        "chunk-audit-01");

        verify(retriever).retrieve(argThat(
                query -> query.text().equals(
                        "What are the MFA exemption conditions for service accounts?")));
    }
}
~~~

This test verifies that the service forwards the exact question and returns the evidence from the retriever. If the service performs additional filtering, grouping, sorting, or context limiting, write separate tests for each rule using fixtures with clear expected results. Do not mock internal components unrelated to the behavior under test.

## Fake Retrievers for Controlling Multiple Scenarios

Mocks work well when you need to verify invocations and arguments. Fakes work well when you want a substitute object with simple, deterministic behavior reusable across many tests.

Example fake implementing `DocumentRetriever`:

~~~java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.rag.Query;
import org.springframework.ai.rag.retrieval.DocumentRetriever;

public class FixedDocumentRetriever implements DocumentRetriever {

    private final List<Document> documents;
    private Query lastQuery;

    public FixedDocumentRetriever(List<Document> documents) {
        this.documents = List.copyOf(documents);
    }

    @Override
    public List<Document> retrieve(Query query) {
        this.lastQuery = query;
        return documents;
    }

    public Query lastQuery() {
        return lastQuery;
    }
}
~~~

This fake always returns the same list and records the last query. It is useful for testing services or context builders. If tests run in parallel against the same instance, do not share mutable `lastQuery` state; create a new fake per test or use a mock with an argument captor.

You can cover many scenarios by passing different fixtures:

| Scenario | Fixture | What to verify |
|---|---|---|
| Matches found | Three MFA Documents | Context includes all evidence and retains citation metadata |
| No matches | Empty list | Service returns a no-evidence state |
| Single match | One specific Document | Code never assumes the list always has multiple elements |
| Missing metadata | Document missing `sourceId` or `section` | Validation detects insufficient data for citations |
| Cross-tenant | Documents from `tenant-a` and `tenant-b` | Out-of-scope documents never enter context |
| Duplicate results | Two elements with the same ID | Deduplication rules trigger if required by the product |
| Multiple sources | Documents from multiple `sourceId` values | Context and citations preserve each individual source |

## Testing Metadata Filters and Tenant Isolation

A mock returning a fixture does not evaluate metadata filters on its own. If a fixture contains documents from multiple tenants, tests can verify that the application layer excludes out-of-scope documents from context. However, this check does not replace integration tests proving the backend enforces filters.

Example defensive filtering helper at the application layer:

~~~java
import java.util.List;

import org.springframework.ai.document.Document;

public List<Document> retainTenantDocuments(
        List<Document> documents,
        String authenticatedTenantId) {

    return documents.stream()
            .filter(document -> authenticatedTenantId.equals(
                    document.getMetadata().get("tenantId")))
            .toList();
}
~~~

`authenticatedTenantId` must come from the server-side security context. Never read the tenant ID from the query text or user-supplied metadata. In real systems, filters should be applied directly at the retriever/vector store to avoid fetching unauthorized data; post-retrieval defensive checks are only a secondary safeguard.

With Spring AI, filter expressions are configured via the `VectorStore` adapter API. Inspect the outgoing request to confirm the expected filter is attached, then run integration tests against a real backend to verify the filter actually excludes other tenants' documents. A unit test that only inspects the filter string cannot prove database-level authorization.

## Testing Ordering, Deduplication, and Result Limits

Not every service is allowed to reorder results. If retriever ordering represents relevance ranking, altering the order can change the context. When order is part of the contract, use `containsExactly` assertions to verify both elements and positions. If only the set of IDs matters, use order-independent assertions and state why.

When the application enforces deduplication rules, define the deduplication key:

- `Document.id` if the same chunk is returned multiple times.
- `sourceId + section` if multiple copies represent the same source location.
- `contentHash` if detecting duplicate content across sources.

Do not automatically merge two documents merely because their text is identical; they may differ in version, access permissions, attribution, or authority. Tests must reflect the product's deduplication policy.

If the application caps the number of documents after retrieval, test boundary values `0`, `1`, at the limit, and above the limit. Also verify that citation metadata remains intact after selection or re-ranking.

## Testing Failure Cases and Anomalous Data

Beyond happy paths, define behavior for:

- `VectorStore` returning `null` if an adapter or mock is misconfigured. The application should detect the contract violation rather than silently treating it as zero results.
- `Document` missing an ID or having empty text.
- Metadata missing `sourceId`, URI, version, or section needed for citations.
- Timeouts or exceptions from the vector store.
- Results containing expired content.
- Results with mistyped metadata or invalid values.

Not every error should be converted into an empty list. An empty list means the query found no matches; a timeout or connection failure means retrieval did not complete. Distinguishing the two prevents the system from responding "no documentation found" when the database is actually failing.

Example test for proper exception propagation:

Place this method in `VectorStoreDocumentRetrieverTest` above; `vectorStore` is the mocked field on that test class.

~~~java
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.Mockito.when;
import static org.mockito.ArgumentMatchers.any;

import org.junit.jupiter.api.Test;
import org.springframework.ai.rag.Query;
import org.springframework.ai.vectorstore.SearchRequest;

@Test
void shouldPropagateVectorStoreFailure() {
    when(vectorStore.similaritySearch(any(SearchRequest.class)))
            .thenThrow(new IllegalStateException("Vector store unavailable"));

    var retriever = VectorStoreDocumentRetriever.builder()
            .vectorStore(vectorStore)
            .topK(3)
            .similarityThreshold(0.7)
            .build();

    assertThatThrownBy(() -> retriever.retrieve(
            new Query("Find MFA documentation")))
            .isInstanceOf(IllegalStateException.class)
            .hasMessage("Vector store unavailable");
}
~~~

Depending on resilience policy, exceptions may be translated into domain errors or retried with bounded backoff at the service layer. Tests must verify the chosen behavior, avoiding infinite retries or turning infrastructure errors into empty results.

## Testing Stability and Independence

Mocked retriever tests should run fast and produce the same outcome on every run. To achieve this:

1. Never call real embedding APIs, LLM providers, or vector databases in unit tests.
2. Never use current timestamps, random UUIDs, or randomly generated data in expected results.
3. Never depend on the iteration order of `HashMap` or unordered collections.
4. Create fresh fixtures for each test if a test may mutate metadata or lists.
5. Never share stateful mocks or fakes across parallel tests.
6. Stub only the calls needed; verify interactions that belong to the contract.
7. Keep tests focused on observable behavior rather than private implementation details.

If you need to test the ranking logic of a custom retriever, use fixed vectors or scores. Define the formula and expected order explicitly. Never simulate similarity by relying on non-deterministic outputs from an embedding model in unit tests.

## From Unit Tests to Integration Tests

Once unit tests confirm the application handles fixtures properly, add a small set of integration tests against a real vector store to verify the adapter and backend:

| Aspect | Mocked unit test | Integration test |
|---|---|---|
| Building `SearchRequest` | Yes | Observable via behavior |
| Handling `Document` lists | Yes | Yes |
| Embeddings and dimensions | No | Yes |
| Similarity metric and ranking | No | Yes |
| Backend metadata filter execution | No | Yes |
| Connectivity, schema, and index | No | Yes |
| Database-tier tenant isolation | Insufficient | Must be verified |
| Performance on large datasets | No | Requires dedicated benchmark |

Integration tests should use an isolated namespace/schema or collection, fixture data with deterministic IDs, and cleanup after tests. Never use a production index. When ranking reproducibility is required, pin the embedding model, revision, metric, chunking, dataset, and search parameters.

A well-balanced test suite typically contains many fast unit tests and a focused set of integration tests covering backend behaviors that mocks cannot prove. Whenever you change the vector database or embedding model, re-run the corresponding integration and evaluation suites.

## Mocked Retriever Testing Checklist

- Use `Document` fixtures with deterministic IDs and metadata.
- Mock `VectorStore` when testing `VectorStoreDocumentRetriever`.
- Capture `SearchRequest` to assert query, topK, and similarity threshold.
- Verify result ordering and IDs per contract.
- Check that provenance and citation metadata are preserved.
- Test empty result lists and vector store failures.
- Mock `DocumentRetriever` or use a fake when testing upper service layers.
- Include cross-tenant fixtures to verify out-of-scope data never enters context.
- Test deduplication, result caps, and missing metadata if the application enforces those rules.
- Never claim mock tests verify backend embeddings, ranking, or metadata filtering.
- Add integration tests with a real vector store for similarity, filters, indexes, and tenant isolation.
- Keep unit tests deterministic, isolated, and free of external service calls.

Testing retrievers with deterministic `Document` sets gives teams full control over inputs, outputs, and edge cases without depending on vector database state. Mocking `VectorStore` fits testing how `VectorStoreDocumentRetriever` constructs search requests; mocking or faking `DocumentRetriever` fits testing services and context builders. When test boundaries are well defined and integration tests verify backend behaviors, a Spring AI RAG pipeline can evolve safely while preserving repeatability and root-cause traceability.
