# Distinguishing Unit, Integration, Contract, and Retrieval Quality Testing

## Context

In the `SPRING_AI_EMBEDDINGS_VECTOR_STORE` module, a Spring AI application transforms documents into embeddings, stores vectors, and searches content by semantic similarity. A typical flow includes normalizing documents, splitting documents into chunks, generating embeddings, writing data along with metadata to a `VectorStore`, and then receiving queries and retrieving matching chunks.

Each step carries a different type of risk. A chunking function might cut off context; vector storage configuration might use the wrong dimensionality; an adapter might send an invalid format required by the provider; and the system might run without errors yet return irrelevant documents. Therefore, a comprehensive test suite needs to distinguish four goals: verifying small pieces of logic, verifying components working together, verifying the agreement across both sides of an interface, and measuring the quality of retrieved results.

## 1. Unit Testing

Unit testing verifies that a small unit of logic behaves correctly when external dependencies are replaced with mocks or stubs. The scope is usually a single method, class, or business rule; the test does not need to connect to a vector database, call a remote embedding service, or start the full Spring context.

In an embeddings and vector store application, suitable targets for unit testing include:

- Chunker: chunk size limits, overlap, chunk ordering, handling empty text, and a trailing chunk shorter than the limit.
- Content normalizer: stripping unnecessary markup, preserving identifiers, and not losing meaningful content.
- Metadata builder: attaching `documentId`, source, version, document type, or `tenantId` according to defined rules.
- Query builder: choosing `topK`, similarity threshold, and metadata filter expressions from application inputs.
- Post-processing logic: deduplicating results, checking access permissions, sorting, or mapping `Document` objects to DTOs.
- Error handling: translating dependency errors into appropriate domain exceptions, preserving necessary causes, and not leaking sensitive information.

For example, a search service might accept a question and the desired number of results, then construct a `SearchRequest` to call `VectorStore`. A unit test can mock `VectorStore`, return a fixed list of `Document` instances, and verify the query, `topK`, filters, and mapped output. This focuses on the application code's decisions. It does not prove that PostgreSQL stored the vector properly or that the database's distance metric works as expected.

Illustrative example with JUnit 5 and Mockito (the fixtures and result types are application-defined classes; adjust accessors for your version of Spring AI):

~~~java
@ExtendWith(MockitoExtension.class)
class KnowledgeSearchServiceTest {

    @Mock
    private VectorStore vectorStore;

    @InjectMocks
    private KnowledgeSearchService searchService;

    @Test
    void passesQueryAndLimitToVectorStore() {
        when(vectorStore.similaritySearch(any(SearchRequest.class)))
            .thenReturn(List.of(documentFixture("guide-1")));

        var results = searchService.search("PGvector configuration", 3);

        assertThat(results)
            .extracting(SearchResult::id)
            .containsExactly("guide-1");

        verify(vectorStore).similaritySearch(argThat(request ->
            "PGvector configuration".equals(request.getQuery())
                && request.getTopK() == 3));
    }
}
~~~

For chunking logic, test invariants that are easily broken: every chunk stays within the limit; reassembling chunks preserves source order; overlap matches configuration; no characters are dropped at boundaries; and empty content is handled according to a clear rule. Edge-case tests usually catch bugs better than a single short text example.

If the application class itself calls `EmbeddingModel` directly, you can mock the model to return a fixed vector and verify how the application uses the result. If `VectorStore` calls the embedding model internally, mock `VectorStore` at the boundary of the service under test; do not assume every `similaritySearch` call goes through an `EmbeddingModel` field held by that class.

**When to use:** run continuously on every code change. Unit tests are fast, make it easy to pinpoint failure causes, and are well suited for covering many edge cases.

## 2. Integration Testing

Integration testing verifies that multiple real components collaborate properly across the boundaries they use at runtime. The scope can be the Spring application together with bean configuration, a Spring AI adapter and PostgreSQL with the `vector` extension, or an ingestion pipeline from start until data becomes searchable.

For `VectorStore`, worthwhile integration checks include:

- Database connectivity, authentication, migrations, and schema initialization.
- Whether the vector column type and dimensionality are compatible with the generated embeddings.
- Writing documents, reading back metadata, and updating or deleting by identifier.
- Whether similarity queries return the expected documents under the configured metric and index.
- Whether metadata filters are translated into the right query predicates.
- Transactions, rollbacks, and behavior when the database loses connection or receives invalid input.

A common option is running PostgreSQL with pgvector support via Testcontainers. The test initializes the application configuration against a dedicated test database, writes sample documents through `VectorStore`, searches, and verifies IDs, content, and metadata. Deterministic fake embeddings should be used when the goal is to verify database storage and querying. This keeps results independent of network issues, quotas, or changes in an external embedding service.

Example integration test flow at the Spring AI API level:

~~~java
@Test
void storesAndFindsDocument() {
    vectorStore.add(List.of(documentFixture("guide-1")));

    List<Document> found = vectorStore.similaritySearch(
        SearchRequest.builder()
            .query("how to configure vector storage")
            .topK(3)
            .build());

    assertThat(found)
        .extracting(Document::getId)
        .contains("guide-1");
}
~~~

This is an illustrative example; `vectorStore` must be configured with a real test database and `documentFixture` must produce data compatible with the embedding dimensions. For stable results, design fixtures so that the target document has a vector closer to the query than distractor documents, rather than relying on an arbitrary threshold.

Not every integration test needs to call an external model. You can split into two scopes: adapter integration with an HTTP stub or fake embeddings to test the flow and database; and end-to-end tests calling a real provider run separately with controls for credentials, cost, runtime, and quotas. When using a real model, avoid asserting exact equality of vector values across runs unless the provider guarantees that determinism.

**When to use:** when changing Spring configuration, adapters, schemas, migrations, library versions, vector store types, or how components exchange data. Integration tests are usually slower than unit tests and require supporting environments, but they catch wiring, configuration, and real interaction bugs.

## 3. Contract Testing

Contract testing verifies that both sides of an interface agree on the format, rules, and semantics of exchanged data. The provider commits to producing a structure or behavior; the consumer relies on that commitment to process it. Tests focus on the agreed contract, often using controlled examples or stubs, so they do not necessarily need to boot the entire system.

In a system using Spring AI, contracts can appear at several boundaries:

| Boundary | Content to agree on |
|---|---|
| Internal API between ingest service and query service | Field names, data types, document IDs, metadata, errors, and API versioning |
| Adapter with embedding provider API | Request/response structure, authentication, input limits, vector representation, and possible errors |
| Embedding pipeline with vector store | Dimensionality, numeric type, model or model version, vector normalization rules, and search metric |
| Document writer component with filter component | Metadata key names, value types, semantics of `tenantId`, access permissions, and deletion rules |

For example, the ingest pipeline generates 1,536-dimensional vectors while the vector store configuration only accepts 768 dimensions. Each component may pass its own unit tests, yet the contract between them is incompatible. A contract check should verify that the declared dimensionality and storage configuration match, and also verify that vectors contain no `NaN` or infinite values. Do not assume every model normalizes vectors to unit length; only assert that when required by the model contract and application configuration.

For inter-service APIs, you can use Spring Cloud Contract or Pact to describe requests, responses, and required fields. For HTTP adapters calling providers, WireMock or a similar HTTP stub can return sample responses to verify the adapter builds valid requests and maps both success and error responses. When testing an external contract, response samples should be based on the provider's documentation or verified examples.

An embedding data contract should document at a minimum:

- The provider and model identifier/version in use.
- Vector dimensionality and accepted numeric data type.
- Vector normalization rules, if any.
- How empty, oversized, or invalid inputs and provider errors are handled.
- Compatibility rules between the model, stored data, vector store configuration, and search metric.

A metadata contract should define key names, value types, and the meaning of each field. For example, `source` might be the source path, `documentId` a stable identifier, and `tenantId` the data scope. If the two sides interpret a field differently, filtered queries can miss records or expose documents outside the allowed scope.

Contract tests differ from integration tests in the question they answer. Contract tests verify whether both sides adhere to the same agreement; integration tests verify whether real components can connect and work together in a runtime environment. A stub passing a contract test does not prove the real service is running or reachable.

**When to use:** when changing APIs, schemas, adapters, model versions, embedding dimensions, metadata, or data-exchange rules across teams/services. Running contract tests on both consumer and provider sides helps catch breaking compatibility changes before deployment.

## 4. Retrieval Quality Testing

Retrieval quality testing evaluates whether the system finds the right documents or content chunks for a query. This is outcome-quality testing, typically based on a labeled query set and a predetermined list of relevant documents. A query succeeding without errors, the database returning `topK` results, or vectors having valid distances does not prove the results are useful.

### Building an evaluation dataset

Each evaluation sample should include a query, relevant documents, relevance grades if needed, context filters, and a scenario category. For example:

~~~json
{
  "query_id": "q-001",
  "query": "How do I check metadata during vector search?",
  "relevant_document_ids": ["guide-metadata", "search-filter"],
  "relevance": {
    "guide-metadata": 3,
    "search-filter": 2
  },
  "filters": {
    "tenantId": "tenant-a"
  },
  "category": "metadata-filter"
}
~~~

The evaluation dataset should reflect real-world queries and cover diverse forms: exact-terminology questions, synonymous phrasings, typos, short queries, multi-part questions, multilingual queries, near-duplicate documents, newly updated data, and queries with no answer in the corpus. Include test cases for tenant or access-permission filters to verify the system does not return documents outside the permitted scope.

Relevance labels need clear guidelines. You can use binary labels (relevant/not relevant) or a graded scale, such as 0 for not relevant, 1 for marginally relevant, 2 for relevant, and 3 for highly relevant. For critical queries, have reviewers audit labels and resolve cases where annotators disagree.

### Common metrics

Let `Relevant(q)` be the set of documents labeled relevant for query `q`, and `TopK(q)` be the list of k documents returned by the system.

| Metric | Interpretation | When useful |
|---|---|---|
| Precision@k | Number of relevant documents in top k divided by k | Measures how focused the result list is |
| Recall@k | Number of relevant documents found in top k divided by total labeled relevant documents | Measures ability not to miss needed documents |
| HitRate@k | Fraction of queries with at least one relevant document in top k | Quick check on whether at least one useful result is found |
| MRR | Mean reciprocal rank of the first relevant result | Evaluates how early a useful document appears |
| nDCG@k | Normalized discounted cumulative gain by rank and relevance grade | Suitable when labels have multiple relevance levels |

For a query with 4 relevant documents where the system finds 3 in the top 5, `Recall@5 = 3/4 = 0.75` and `Precision@5 = 3/5 = 0.60`. If the first relevant document appears at rank 2, the reciprocal rank for that query is `1/2`. MRR averages the reciprocal rank across the entire query set; queries with no relevant results score 0.

There is no single Precision, Recall, or MRR threshold that fits every system. Acceptance thresholds must be based on product goals, a representative dataset, and the current baseline. When comparing two configurations, use the same query set, the same labels, and the same filtering rules so results remain meaningful.

### Designing retrieval experiments

When evaluating a change, deliberately vary only specific factors such as the embedding model, chunking strategy, chunk size and overlap, `topK`, similarity threshold, metadata filters, or distance metric. Record the configuration for each run so you know which change produced the difference in results.

Evaluate retrieval quality separately before evaluating model-generated answers. If a RAG answer is wrong, the root cause could be missing retrieved documents, irrelevant retrieved documents, or the generation step misinterpreting the context. Separating the two measurements helps isolate the issue. Metrics like Recall@k and nDCG@k measure document retrieval; answer accuracy requires a separate evaluation suite.

For reproducibility, store with each report: the evaluation dataset version, list of documents and identifiers, embedding model, dimensionality, chunking configuration, vector store and metric configuration, filters, `topK`, similarity threshold, and the timestamp or version of indexed data. For remote models that may change over time, do not record only the provider name while omitting the version identifier if the provider supplies it.

**When to use:** when changing the embedding model, chunking approach, source data, metadata, query configuration, or index; when comparing two configurations; and when detecting search quality regressions after a data update.

## 5. Comparing the Four Test Types

| Test Type | Primary Question | Common Dependencies | What It Must Prove |
|---|---|---|---|
| Unit | Is this component's logic correct? | Mocks, stubs, fixed data | Processing rules and edge cases are correct |
| Integration | Do real components work together properly? | Spring context, PostgreSQL/pgvector, test adapters or services | Connectivity, configuration, storage, and querying work |
| Contract | Do both sides adhere to the same interface and data rules? | Contracts, fixtures, provider stubs | Compatibility of requests/responses, schema, and data semantics |
| Retrieval quality | Are returned results relevant to the query? | Labeled query set, corpus, evaluation configuration | Relevance metrics meet targets and do not regress beyond thresholds |

The four test types complement one another. A unit test can verify that a filter builder creates the right conditions; a contract test verifies that filter field names and types match between ingest and query; an integration test verifies that the filter is actually applied in pgvector; and a retrieval quality test verifies that after filtering, the system still retrieves relevant documents. No single type replaces the other three.

## 6. Organizing Them in the Development Workflow

A practical workflow can organize tests by cost and scope:

1. **On every code change:** run unit tests for chunking, metadata, query building, result mapping, and error handling.
2. **When changing interfaces or data structures:** run contract tests for APIs, metadata, embedding formats, and related adapters.
3. **In branch or pull-request CI:** run integration tests against PostgreSQL/pgvector using an isolated test environment, reproducible data, and fake embeddings where appropriate.
4. **When changing models, chunking, indexes, or data:** run the retrieval quality suite on a versioned evaluation dataset, compare against the baseline, and archive the report.
5. **On a schedule or before release:** run end-to-end tests with real provider dependencies if needed to verify configuration, credentials, limits, and live behavior.

Not every commit needs to run the entire large evaluation dataset or call paid embedding APIs. Keep a small, stable evaluation set for fast feedback and a more comprehensive set for changes that directly affect retrieval quality. Release-gating thresholds should be grounded in baseline data and product tolerance; if metrics drop, the report should show which query categories or document types were affected.

## 7. Common Misconceptions

- **Mocking everything in a test labeled as an integration test:** when every dependency is a mock, the test only proves how mocks are invoked. At least one real integration boundary is needed to verify configuration or interaction.
- **Calling a real embedding model in unit tests:** this makes tests slow, costly, and flaky due to network or provider variance. Use fixed vectors for logic testing.
- **Treating contract tests as availability checks:** a stub that satisfies a contract does not prove the real endpoint is up. Integration or smoke tests are needed for that goal.
- **Assuming returning `topK` results means good retrieval:** result count does not measure relevance. A labeled dataset and metrics such as Recall@k, MRR, or nDCG@k are required.
- **Comparing vectors by exact equality across model calls:** provider-side version or deployment updates can alter vectors. Check contracts on dimensionality, data types, and committed invariants; evaluate relevance at the result level.
- **Evaluating only a single sample query:** one example does not represent user phrasing, noisy documents, unanswerable queries, or access-permission boundaries.
- **Conflating retrieval quality with answer quality:** accurate retrieval is a critical prerequisite, but it does not guarantee the generative model produces a correct answer. Measure both stages separately to isolate root causes.

When goals are properly categorized, the team can choose the right test and interpret results accurately: unit tests catch logic bugs, integration tests catch coordination bugs, contract tests catch compatibility bugs, and retrieval quality tests show whether the system actually finds the knowledge needed.
