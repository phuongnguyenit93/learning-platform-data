# Creating SearchRequest with the Builder and Configuring Retrieval Parameters

In Spring AI, `SearchRequest` describes a search request sent to a `VectorStore`. Instead of invoking search with only a query string, the application can create a request using `SearchRequest.builder()` to control the query content, maximum number of results, similarity threshold, and metadata filtering conditions.

These parameters directly affect the returned set of documents. `query` describes what the user wants to find; `topK` limits the number of results; `similarityThreshold` excludes results whose similarity is below the threshold; `filterExpression` narrows the data by metadata. Understanding each parameter and how they work together is essential to balance precision, recall, latency, and cost in a Spring AI application using `EmbeddingModel` and `VectorStore`.

## 1. Where Does SearchRequest Fit in the Retrieval Flow?

When the application calls `VectorStore.similaritySearch(SearchRequest)`, the vector store receives the request, uses the configured `EmbeddingModel` to generate a vector for the text query, and then sends the vector along with retrieval conditions to the backend. The backend performs similarity search and returns matching documents.

```mermaid
flowchart TD
    A["Question and business conditions"] --> B["SearchRequest.builder()"]
    B --> C["SearchRequest"]
    C --> D["VectorStore.similaritySearch()"]
    D --> E["EmbeddingModel: generate query vector"]
    E --> F["Vector database"]
    F --> G["Apply filter and similarity ranking"]
    G --> H["Up to topK Documents"]
```

`SearchRequest` is an object describing retrieval parameters, not an embedding vector. The application provides the question as text; in a typical semantic search flow, the vector store calls `EmbeddingModel` to generate the query embedding. Creating the request does not invoke the model or access the database; the search process starts when the service calls `similaritySearch(request)`.

## 2. Creating a Basic Request with the Builder

Minimal example:

```java
import org.springframework.ai.vectorstore.SearchRequest;

SearchRequest request = SearchRequest.builder()
        .query("How to configure a PostgreSQL connection in Spring Boot?")
        .build();
```

The builder lets you set each parameter and then call `build()` to create an immutable request object used for the retrieval operation. In business code, place the request close to where `VectorStore` is called so readers can clearly see the question and the applied search policy.

Complete service example:

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.stereotype.Service;

@Service
class KnowledgeSearchService {

    private final VectorStore vectorStore;

    KnowledgeSearchService(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    List<Document> search(String question) {
        SearchRequest request = SearchRequest.builder()
                .query(question)
                .topK(5)
                .similarityThreshold(0.70)
                .build();

        return vectorStore.similaritySearch(request);
    }
}
```

The numbers in the example are only illustrative starting points. `topK` and `similarityThreshold` values need to be tuned using actual query data. The builder API may change across Spring AI releases; synchronize dependencies via the BOM and check the documentation for the exact version used by the project.

## 3. Core Parameters of SearchRequest

In a text-based similarity search flow, the commonly used parameters include:

| Parameter | Meaning | Impact on Results |
|---|---|---|
| `query` | Text the user wants to search for | Embedded to generate the query vector |
| `topK` | Maximum number of results to retrieve | Limits the number of returned documents |
| `similarityThreshold` | Minimum similarity threshold | Excludes results that do not meet the required similarity |
| `filterExpression` | Metadata filtering condition | Narrows the set of documents eligible for consideration |

Do not confuse these parameters. `topK` controls the maximum number of results; `similarityThreshold` controls the minimum similarity level; `filterExpression` controls the data scope. A request can use each parameter individually or combine all three.

## 4. query: What to Search For

`query` is the sentence or text phrase used for searching. In semantic search, this content is converted into an embedding and compared against the vectors of stored documents.

Example:

```java
SearchRequest request = SearchRequest.builder()
        .query("How do I restore a database connection after changing the password?")
        .topK(5)
        .build();
```

The query should express enough intent and context for the embedding model to produce a useful representation. A query that is too short like `database` can cover too many topics. A query with too much irrelevant content can dilute the main signal.

Guidelines when preparing a query:

- Preserve error codes, API names, versions, and identifiers if they are important criteria.
- State the symptom or goal clearly rather than providing only a generic keyword.
- Do not add unrelated information just to make the question longer.
- Use a language suitable for the data and embedding model; if the corpus is multilingual, evaluate cross-language queries.
- Check for empty or whitespace-only queries before building the request.

Semantic search works well when users express the same meaning with different wording than the documents. For identifiers or phrases requiring exact matches, you can combine keyword search or metadata filters instead of relying solely on vectors.

## 5. topK: Limiting the Maximum Number of Results

`topK` specifies the maximum number of documents the application wants to receive from a single search. For example, `.topK(5)` requests at most the five highest-ranked results satisfying the retrieval conditions.

```java
SearchRequest request = SearchRequest.builder()
        .query("How to configure a connection pool for PostgreSQL?")
        .topK(8)
        .build();
```

`topK` is an upper bound, not a guarantee that the full count will always be returned. The backend may return fewer if the index contains few documents, a filter narrows the scope, or the similarity threshold filters out the remaining candidates.

### Choosing topK Based on Goal

| Relative Value | When to Consider | Trade-off |
|---|---|---|
| Small | Narrow question, UI shows only a few results, need to reduce context size | Faster and more concise, but may miss relevant documents |
| Medium | General knowledge search | Balances coverage and the number of results to process |
| Large | Building a candidate set for reranking or multi-source analysis | Can increase coverage, but increases latency and data volume to process |

For RAG applications, `topK` is usually chosen based on the total context budget of the answer-generation model. If each chunk is long, retrieving too many results can push the prompt past limits or inject redundant content into context. If too few are retrieved, the system may lack necessary conditions or evidence.

Do not increase `topK` to compensate for poor chunking or a noisy index. Inspect chunk quality and ranking before increasing the result count.

## 6. similarityThreshold: Minimum Similarity Threshold

`similarityThreshold` specifies the minimum similarity level a result must achieve to be retained. In the Spring AI API, the value is expressed on a normalized similarity scale; examples commonly use numbers between 0.0 and 1.0. The exact meaning of the score and how the backend converts between similarity and distance depend on the vector store implementation.

Example:

```java
SearchRequest request = SearchRequest.builder()
        .query("Procedure for handling database authentication errors")
        .topK(10)
        .similarityThreshold(0.75)
        .build();
```

A higher threshold generally tightens results, reducing marginally relevant documents, though it can also exclude useful documents phrased differently. A lower threshold can increase recall but makes the result list noisier.

### Threshold Is Not Correctness Probability

A similarity score of 0.75 does not mean the document has a 75% probability of answering the question correctly. It is a ranking signal computed from vectors according to the implementation's metric and mapping. A high-scoring document can still be for the wrong version, wrong condition, or merely on the same topic without answering the intended question.

Do not copy the exact same numeric threshold across every embedding model and vector database. The same threshold can produce different result distributions when changing the model, metric, or adapter. Evaluate with a labeled query set and inspect how the implementation applies the threshold.

### When Should You Use a Threshold?

- When you want to filter out semantically distant results.
- When the system needs to return a "not enough matching content found" state instead of always returning a fixed number of documents regardless of quality.
- When you have a representative query set to calibrate the threshold.
- When the use case accepts returning fewer results if no documents meet the required relevance level.

If the threshold is set too high, a query may return an empty list even though the index still contains data. In that case, inspect the threshold, model, query, metadata filter, and document quality before concluding no information exists.

## 7. filterExpression: Filtering by Metadata

`filterExpression` restricts which documents the vector store is allowed to consider based on metadata. For example, the system may want to search only published documents for the current tenant or only within guide documents.

```java
SearchRequest request = SearchRequest.builder()
        .query("How to configure a PostgreSQL connection?")
        .topK(5)
        .similarityThreshold(0.65)
        .filterExpression("tenantId == 'tenant-a' && status == 'PUBLISHED'")
        .build();
```

The expression above illustrates filtering by two metadata fields: `tenantId` and `status`. The corresponding metadata must be stored with the document during ingestion. If a field does not exist, has the wrong data type, or is not supported for filtering by the backend, results may not match expectations or the request may fail.

### How Does a Filter Differ from a Query?

`query` is embedded to find semantically similar content. `filterExpression` is used as a structural condition to restrict the candidate record set. For example:

- Query: "Guide for troubleshooting database connection errors".
- Filter: `tenantId == 'tenant-a' && status == 'PUBLISHED'`.

Query answers "which content is close to the search intent?". Filter answers "which records are allowed to participate in the search?". Do not put tenant ID or status into the query text instead of a filter, because embeddings do not guarantee authorization enforcement or exact filtering.

### Filter Syntax Depends on the Backend

Spring AI provides filter expressions at the abstraction layer, but capabilities and how expressions are translated depend on the vector store. Common operators may include equality/inequality, numeric comparisons, boolean combinations, and set membership checks; not every backend supports the full identical syntax set.

Check the documentation for the adapter in use, metadata data types, and how the backend implements filtering. Spring AI filter expressions are not arbitrary SQL and should not be concatenated directly from user-submitted strings.

In multi-tenant applications, tenant values and access permissions must come from the authenticated security context. Never trust a client-supplied `tenantId`. Filters help restrict retrieval but do not replace authorization checks at the business layer.

## 8. Combining topK, threshold, and filterExpression

These three parameters solve three different problems and are often used together:

1. Filter defines the scope of documents allowed to be considered.
2. Similarity search ranks documents by proximity to the query.
3. Threshold excludes results that do not reach the minimum similarity level.
4. TopK limits the maximum number of returned results.

Example request for an internal knowledge base:

```java
SearchRequest request = SearchRequest.builder()
        .query("How to recover the service after a database secret expires?")
        .topK(6)
        .similarityThreshold(0.68)
        .filterExpression("tenantId == 'tenant-a' && visibility == 'INTERNAL'")
        .build();

List<Document> results = vectorStore.similaritySearch(request);
```

This request asks for at most six documents, with similarity meeting the chosen threshold and within the specified metadata scope. Actual results may be fewer than six.

Do not interpret the internal execution order as a fixed sequence for every backend. A vector store may push filters down to the database, apply the threshold in the query, or handle part of it in the adapter. What matters at the application layer is understanding the desired conditions and verifying that the implementation returns results satisfying those conditions.

## 9. Building SearchRequest from Business Parameters

In real applications, `topK`, threshold, and filters often depend on the search type. You can centralize this policy in a service to avoid each controller setting different values independently.

```java
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.stereotype.Component;

@Component
class SearchRequestFactory {

    SearchRequest knowledgeRequest(String query, String trustedTenantId) {
        if (query == null || query.isBlank()) {
            throw new IllegalArgumentException("Query must not be blank");
        }

        // Illustrative example; tenant must come from an authenticated context.
        String filter = "tenantId == '" + trustedTenantId + "'";

        return SearchRequest.builder()
                .query(query.trim())
                .topK(5)
                .similarityThreshold(0.70)
                .filterExpression(filter)
                .build();
    }
}
```

This is a minimal example. In production, do not concatenate filter strings from unvalidated input or input not escaped according to Spring AI's grammar. Validate the tenant ID from the security context, check its format, or use the typed `Filter.Expression` API if the release and adapter in use support it. Only allow fields and operators actively managed by the application.

You can define a separate policy per use case:

| Use case | Starting topK to try | Threshold | Filter |
|---|---:|---|---|
| Direct FAQ display search | 3–5 | Can be set higher after evaluation | Language, published status |
| RAG for technical documentation | 5–10 | Calibrated so evidence is not missed | Tenant, view permissions, active version |
| Candidate retrieval before reranking | 10–30 | Can be relaxed to increase recall | Business scope and access permissions |
| Lookup within a narrow dataset | 3–5 | Depends on similarity distribution of the small set | Document type, project, or source ID |

These numbers are only initial experimentation ranges, not standard configurations. Measure latency, quality, and downstream token counts before choosing operational values.

## 10. Handling Empty Results or Too Many Results

A request may return an empty list. That does not necessarily mean the data store lacks the sought information. Common causes include:

- Documents have not been ingested or embeddings were not written successfully.
- The query is too generic or phrased very differently from the source content.
- `similarityThreshold` is too high.
- `filterExpression` excludes all documents due to wrong tenant, status, field, or data type.
- Query embeddings and document embeddings were generated by incompatible models/configurations.
- Chunking lost context or key content was not extracted.

When there are no results, inspect the filter, threshold, index state, and query quality in turn. You can run a test request in a controlled environment with a lower threshold or without non-essential filters to isolate the cause; never bypass access-control checks in production requests.

If there are too many noisy results, inspect the query, raise the threshold based on evaluation, narrow the metadata filter, or improve chunking. Reducing `topK` makes the list shorter but does not automatically fix ranking or remove wrong content if those results still appear near the top.

## 11. Tuning Parameters with Evaluation Data

Do not choose `topK` and threshold based solely on a few developer-invented queries. Create a query set representative of real users, record relevant documents and their relevance levels, and test multiple configurations on the same dataset.

Example experiment matrix:

| Run | topK | Threshold | Observation Goal |
|---|---:|---:|---|
| A | 3 | 0.80 | Are results highly focused yet missing documents? |
| B | 5 | 0.70 | How are precision and recall balanced? |
| C | 10 | 0.60 | How much does recall increase and how much does noise increase? |

Values in the table are only for illustrating experiment design. Similarity score distributions depend on the embedding model, data, metric, and adapter; 0.60, 0.70, or 0.80 cannot be treated as universal thresholds.

Useful metrics include:

- **Precision@k:** among the top k results, the proportion of documents that are actually relevant.
- **Recall@k:** among known relevant documents, the proportion found within the top k results.
- **MRR:** evaluates the rank position of the first relevant result.
- **nDCG:** evaluates ranking order when multiple relevance grades exist.
- **Latency:** time to generate the query embedding and backend search time.
- **Context cost:** total number of tokens across chunks passed to the answer-generation model.

Evaluate each query group separately: natural questions, queries containing error codes, multilingual queries, questions with negation conditions, and queries using metadata filters. A configuration with a good average score may still fail on a critical business group.

## 12. Notes on Spring AI Versions and Vector Store Implementations

`SearchRequest` is a Spring AI abstraction, but execution behavior for each parameter depends on the adapter and version. Before using in production, verify:

- The Spring AI BOM version and package of `SearchRequest`.
- Supported builder methods, including `query`, `topK`, `similarityThreshold`, and `filterExpression`.
- Valid ranges for `topK` and threshold in the version in use.
- Whether the backend supports metadata filters and which operators are supported.
- How the adapter maps `similarityThreshold` to the backend's metric or distance.
- Whether the backend returns score/distance in metadata, and what that score means.
- `topK` limits, timeouts, pagination, or backend-specific options.

Do not rely on a request compiling successfully to conclude that all parameters are executed identically by the backend. Check adapter documentation, query logs, and integration tests with a real database or Testcontainers.

## 13. Testing SearchRequest

You can test at two levels:

**Unit tests for request construction:** verify that the query is trimmed, `topK` and threshold match policy, and filters are built from authenticated information. If using the builder directly in a service, mock `VectorStore` to verify the service sends a request with the expected configuration.

**Integration tests with VectorStore:** create several documents with different content and metadata, write them to the backend, and run requests with different `topK`, threshold, and filter values. Verify that results have the expected scope, maximum count, and relevance.

Illustrative integration test example:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.List;
import java.util.Map;

import org.junit.jupiter.api.Test;
import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;

class SearchRequestIntegrationTest {

    private final VectorStore vectorStore;

    SearchRequestIntegrationTest(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    @Test
    void shouldLimitResultsAndApplyMetadataFilter() {
        vectorStore.add(List.of(
                new Document(
                        "Guide to configuring PostgreSQL for Spring Boot.",
                        Map.of("tenantId", "tenant-a", "status", "PUBLISHED")),
                new Document(
                        "Guide to configuring datasource and connection pool.",
                        Map.of("tenantId", "tenant-a", "status", "PUBLISHED")),
                new Document(
                        "Internal PostgreSQL deployment documentation.",
                        Map.of("tenantId", "tenant-b", "status", "PUBLISHED"))));

        SearchRequest request = SearchRequest.builder()
                .query("How to configure PostgreSQL in an application?")
                .topK(2)
                .similarityThreshold(0.0)
                .filterExpression("tenantId == 'tenant-a' && status == 'PUBLISHED'")
                .build();

        List<Document> results = vectorStore.similaritySearch(request);

        assertThat(results).hasSizeLessThanOrEqualTo(2);
        assertThat(results).allSatisfy(document ->
                assertThat(document.getMetadata().get("tenantId"))
                        .isEqualTo("tenant-a"));
    }
}
```

This is an integration example requiring a configured `VectorStore` and isolated test data. The `0.0` threshold only helps illustrate the `topK` limit and metadata filter; confirm how your backend interprets the threshold in the release you use. In real tests, clean up data after each run or use a separate collection/schema to avoid results from previous tests interfering.

## 14. Common Configuration Pitfalls

- **Not setting topK explicitly:** the application relies on default values that may change across versions or not fit the use case.
- **Setting topK too low:** misses relevant documents before reranking or answer synthesis.
- **Setting topK too high:** increases latency, duplicate data, and token volume sent to RAG.
- **Treating threshold as correctness probability:** misinterprets similarity scores and mistakenly excludes useful results.
- **Setting threshold too high:** requests frequently return empty lists.
- **Not validating filters:** missing or wrongly typed metadata causes results to be excluded or filters not to work as expected.
- **Concatenating filter strings from untrusted input:** can produce invalid expressions or unintentionally broaden data scope.
- **Using filters instead of authorization:** filters must rely on authenticated identities and permissions.
- **Not evaluating by query group:** a configuration good for FAQs may perform poorly on error codes or multilingual documents.
- **Assuming backends behave identically:** threshold, filter, and score behavior can vary by adapter.

## 15. Workflow for Choosing Application Parameters

1. Identify query types and the target document scope.
2. Normalize the query and validate non-empty input.
3. Determine filters from trusted tenant, access permissions, and data status.
4. Choose an initial `topK` according to UI or RAG context budget.
5. Choose an initial threshold based on backend capabilities and test data.
6. Create `SearchRequest` with the builder and call `VectorStore.similaritySearch(request)`.
7. Evaluate Precision@k, Recall@k, MRR/nDCG, latency, and context cost.
8. Tune `topK`, threshold, and filters per query group; re-test when changing the model or vector store.

`SearchRequest.builder()` groups retrieval parameters into a clear, controllable object. Use `query` for search intent, `topK` for the result count limit, `similarityThreshold` for minimum similarity, and `filterExpression` for metadata conditions. By calibrating each parameter with evaluation data and verifying exact backend behavior, a Spring AI application can return more relevant documents while keeping retrieval latency and cost under control.
