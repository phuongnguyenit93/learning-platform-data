# DocumentRetriever Contract and Custom Retriever Design

In a Spring AI RAG application, the retriever is responsible for turning a query into a list of documents that can serve as evidence. The data source may be a vector store, a relational database, a full-text search engine, a graph-based knowledge store, or an internal search service. When the data source is not just a vector store, or when multiple search methods and custom access policies must be combined, the application can implement a custom `DocumentRetriever`.

`DocumentRetriever` creates a clear boundary between the retrieval stage and the rest of RAG. The component accepts a `Query`, finds matching `Document` instances, and returns the result list. It is not responsible for generating answers, building prompts, or ingesting data into a store. Maintaining this boundary allows the retriever to be tested independently, swap data sources without rewriting the generation flow, and be reused with `RetrievalAugmentationAdvisor`.

## 1. The DocumentRetriever Contract

In Spring AI 2.1.0, `DocumentRetriever` belongs to the `org.springframework.ai.rag.retrieval.search` package and has the following form:

```java
public interface DocumentRetriever
        extends Function<Query, List<Document>> {

    List<Document> retrieve(Query query);

    // apply(Query) is provided as a default method.
}
```

The contract has two main parts:

| Component | Role |
|---|---|
| `Query` | Input describing the retrieval request, including text, conversation history, and context |
| `List<Document>` | Output containing the documents considered relevant to the query |
| `retrieve(Query)` | Method the retriever implements to perform the search |
| `apply(Query)` | Default method inherited from `Function`, delegating to `retrieve` |

Because `DocumentRetriever` is compatible with `Function<Query, List<Document>>`, it can be used in APIs that accept a function. However, when writing application code, calling `retrieve(query)` usually expresses intent more clearly.

`DocumentRetriever` does not enforce a specific search algorithm. Nor does it define a shared relevance score scale, tie-break order, retry policy, authorization rules, or error-handling strategy. Those decisions belong to the implementation and the application's business contract. A custom retriever should specify these behaviors clearly so callers can predict its results.

## 2. What Information Does Query Carry?

Spring AI's `Query` is a record in the `org.springframework.ai.rag` package with three components:

| Component | Data Type | Meaning |
|---|---|---|
| `text` | `String` | Content to search for |
| `history` | `List<Message>` | Conversation messages related to the query |
| `context` | `Map<String, Object>` | Additional information supporting RAG modules |

Example of creating a simple query:

```java
Query query = new Query(
    "What conditions must be met before deploying the application?"
);

List<Document> documents = documentRetriever.retrieve(query);
```

When passing history and context is needed:

```java
Query query = Query.builder()
    .text("And what is its limit?")
    .history(
        new UserMessage("What is an Embedding model in Spring AI?"),
        new AssistantMessage("An embedding model converts text into vectors.")
    )
    .context(Map.of("locale", "en", "product", "customer-portal"))
    .build();
```

The retriever can use `query.text()` as the search string. If follow-up questions need clarification, a `QueryTransformer` step should clarify the query beforehand, or the retriever can use `history()` according to a specific policy. `context()` can carry application-validated retrieval parameters, such as filters or business scopes.

Do not treat `Query.context()` as a source of authentication. Clients can send untrusted data; tenant, permission groups, and allowed scopes must come from the server-side security context. Context should only contain verified values or business hints permitted by the application.

## 3. What Information Should Document Retain?

The returned result is Spring AI's `Document`. In addition to content, each document should retain enough metadata for downstream steps to verify source, permissions, and version.

Commonly needed fields:

| Metadata | Purpose |
|---|---|
| `source_id` | Stable identifier of the source document |
| `source_version` | Version of the retrieved content |
| `chunk_id` or `Document.id` | Identifier of the content chunk |
| `source_uri` | Link to the original document if the user is permitted to open it |
| `section_id`, `page_number` or `start_line` | Location of the evidence within the source |
| `tenant_id`, `access_groups` | Ownership scope and read permissions |
| `retrieval_source` | Search source that produced the result, such as `vector`, `keyword`, or `catalog-db` |

Not every retriever has all metadata fields. If a source does not provide page numbers, do not fabricate placeholder values. Keep the fields that genuinely exist and document the locator types the system supports. Metadata must be preserved through join, post-processing, and citation builder steps.

A retriever may return the same `Document` stored in a vector store or convert records from another system into `Document` instances. During conversion, use a stable ID to enable deduplication and traceability. Returned content should provide enough context for the model to understand, without stuffing an entire oversized source document into a single `Document`.

## 4. Built-in Retriever for Vector Stores

If the application only needs semantic search in a vector store, `VectorStoreDocumentRetriever` is usually the right choice. It implements `DocumentRetriever` and supports `topK`, a similarity threshold, and metadata filters.

```java
DocumentRetriever retriever = VectorStoreDocumentRetriever.builder()
    .vectorStore(vectorStore)
    .similarityThreshold(0.73)
    .topK(5)
    .filterExpression(new FilterExpressionBuilder()
        .eq("document_type", "runbook")
        .build())
    .build();

List<Document> documents = retriever.retrieve(
    new Query("How do we handle errors during service deployment?")
);
```

Filters can be configured statically or supplied dynamically with `Supplier<Filter.Expression>`. The dynamic approach is useful when conditions depend on the current tenant or identity:

```java
DocumentRetriever retriever = VectorStoreDocumentRetriever.builder()
    .vectorStore(vectorStore)
    .topK(5)
    .filterExpression(() -> new FilterExpressionBuilder()
        .eq("tenant_id", tenantContext.currentTenantId())
        .build())
    .build();
```

`tenantContext` in the example is a server-side component that resolves the tenant from the authenticated principal. Do not use a tenant arbitrarily supplied by the client in the query. If per-request filtering is needed, Spring AI also allows passing `VectorStoreDocumentRetriever.FILTER_EXPRESSION` via `Query.context()`. When using this approach, the application must construct the expression from validated policies; do not pass raw client-submitted filter strings into the query.

`VectorStoreDocumentRetriever` is the built-in implementation for vector search. Write a custom retriever only when you need to query other sources, combine multiple sources, apply specialized logic, or transform data according to a custom contract.

## 5. When Should You Design a Custom Retriever?

A custom retriever is useful when retrieval goes beyond pure similarity search.

| Need | Suitable Design |
|---|---|
| Finding content in business tables with exact keys and conditions | Retriever using JDBC or a repository to run SQL queries |
| Searching by name, error code, class name, or exact phrase | Retriever using full-text search or a search engine |
| Finding relationships between entities and documents | Retriever querying a knowledge graph or graph database |
| Combining keyword and vector search | Hybrid retriever merging two candidate lists |
| Searching across multiple knowledge stores | Retriever orchestrating multiple adapters and merging results |
| Returning only documents matching specialized permissions or scopes | Retriever applying server-side policies and filters |
| Calling an internal search service | Adapter converting service requests/responses into `Document` |

If you only need to reorder or filter already retrieved documents, consider `DocumentPostProcessor`. If you need to combine results from multiple queries or multiple sources, `DocumentJoiner` may be more appropriate. `DocumentRetriever` focuses on finding and returning candidate documents from a source or retrieval strategy.

## 6. Designing a Custom Retriever with a Clear Contract

The example below illustrates a retriever querying an internal document catalog through a repository. The repository returns chunks selected by the question and access scope.

```java
public record RetrievalScope(
    String tenantId,
    Set<String> allowedGroups,
    String locale
) {}

public record CatalogChunk(
    String id,
    String text,
    String sourceId,
    String sourceVersion,
    String sourceUri,
    String sectionId,
    String tenantId
) {}

public interface CatalogSearchPort {
    List<CatalogChunk> search(
        String queryText,
        RetrievalScope scope,
        int limit
    );
}

public interface RetrievalScopeProvider {
    RetrievalScope currentScope();
}
```

Implementation:

```java
public final class CatalogDocumentRetriever implements DocumentRetriever {

    private final CatalogSearchPort searchPort;
    private final RetrievalScopeProvider scopeProvider;
    private final int maxResults;

    public CatalogDocumentRetriever(
            CatalogSearchPort searchPort,
            RetrievalScopeProvider scopeProvider,
            int maxResults) {
        this.searchPort = searchPort;
        this.scopeProvider = scopeProvider;
        this.maxResults = maxResults;
    }

    @Override
    public List<Document> retrieve(Query query) {
        if (query.text() == null || query.text().isBlank()) {
            return List.of();
        }

        RetrievalScope scope = scopeProvider.currentScope();
        List<CatalogChunk> chunks = searchPort.search(
            query.text(), scope, maxResults
        );

        return chunks.stream()
            .map(chunk -> new Document(
                chunk.id(),
                chunk.text(),
                Map.of(
                    "source_id", chunk.sourceId(),
                    "source_version", chunk.sourceVersion(),
                    "source_uri", chunk.sourceUri(),
                    "section_id", chunk.sectionId(),
                    "tenant_id", chunk.tenantId(),
                    "retrieval_source", "catalog-db"
                )
            ))
            .toList();
    }
}
```

The records and ports are application-defined contracts. The example assumes the metadata fields passed to `Map.of` are all non-`null`; if the source allows missing URIs or section IDs, build the metadata conditionally instead of passing `null`. `CatalogSearchPort` must enforce tenant and group filters within the data query or an equivalent security layer, rather than filtering only after returning sensitive data to the application.

`retrieve` returns `List.of()` on an empty query according to the example policy. For connection or query errors, the implementation should throw a meaningful exception so the orchestration layer can log and handle it. Do not catch all exceptions and return an empty list, because a database outage could be mistaken for "no matching documents."

## 7. Merging Multiple Sources in One Retriever

A custom retriever can combine different adapters, such as full-text search and vector search. Both sources must share the same permission scope, tenant, version, and data limits.

```mermaid
flowchart TD
    A[Query] --> B[Validate query and retrieval scope]
    B --> C[Keyword Search]
    B --> D[Vector Search]
    C --> E[Normalize Document]
    D --> E
    E --> F[Deduplicate]
    F --> G[Merge Rankings]
    G --> H[Limit Results]
    H --> I[List Document]
```

A skeleton can be implemented as follows:

```java
public final class HybridDocumentRetriever implements DocumentRetriever {

    private final KeywordSearchPort keywordSearch;
    private final SemanticSearchPort semanticSearch;
    private final RetrievalScopeProvider scopeProvider;
    private final int candidateLimit;
    private final int resultLimit;

    @Override
    public List<Document> retrieve(Query query) {
        if (query.text() == null || query.text().isBlank()) {
            return List.of();
        }

        RetrievalScope scope = scopeProvider.currentScope();
        List<Document> keywordResults = keywordSearch.search(
            query.text(), scope, candidateLimit
        );
        List<Document> semanticResults = semanticSearch.search(
            query.text(), scope, candidateLimit
        );

        return mergeRankedResults(
            keywordResults,
            semanticResults,
            resultLimit
        );
    }
}
```

`KeywordSearchPort`, `SemanticSearchPort`, and `mergeRankedResults` are components the application needs to implement. When merging, do not compare BM25 scores directly with cosine similarity if the two sources use different scoring scales. You can use Reciprocal Rank Fusion (RRF), calibrate scores on an evaluation dataset, or apply a shared reranker. RRF combines rank positions instead of assuming raw scores across sources are comparable.

Deduplicate using a stable key such as `source_id + source_version + chunk_id`. If two sources return the same chunk, choose the copy with richer metadata or keep the source appearing at a higher rank according to a defined policy. Do not merge two chunks solely because their content is similar if they belong to different versions or permission scopes.

## 8. Defining Ordering, Limits, and Relevance Scores

The `DocumentRetriever` contract only returns a list of documents; it does not specify how ranking works. A custom retriever should clearly document:

- **Result limits:** maximum number of documents, per-source candidate limits, and subsequent context limits.
- **Ordering:** descending by relevance, by merged rank, or by another deterministic rule.
- **Tie-break:** a deterministic rule when two documents have equivalent relevance, such as source ID then chunk ID.
- **Deduplication:** which key determines that two results represent the same chunk.
- **Score metadata:** field name and meaning of the score if the implementation stores it in metadata.
- **No results:** return an empty list and let the query augmenter layer handle the missing-context policy.

Vector store similarity scores can mean different things depending on the metric and provider. Full-text scores, vector scores, and reranker scores should not be mixed directly without normalization. If you need to preserve the raw score, store it alongside `retrieval_source` and the metric name so readers interpret it accurately.

Do not treat retrieval rank as proof that a document definitely answers the question. A chunk may be on-topic without containing the answer. Post-retrieval steps can filter, rerank, or compress documents before constructing context.

## 9. Security and Access Control in Custom Retrievers

The retriever is a security boundary because it determines what content enters the model's context. Access control must be enforced before returning `Document` instances.

1. Obtain tenant, user ID, and access groups from the server-side authenticated principal.
2. Translate that scope into query conditions for each data source.
3. Return only chunks that pass the permission filter; do not return sensitive metadata from denied records.
4. Preserve `tenant_id`, `access_groups`, and source version in result metadata so downstream steps can verify them.
5. Re-check permissions before generating citations or creating links to open source documents.
6. Do not log full queries or sensitive document contents unless permitted by policy.

`Query.context()` can carry dynamic filters, but client-supplied values must never be treated as access permissions. With `VectorStoreDocumentRetriever`, Spring AI supports per-request filtering via the `FILTER_EXPRESSION` context key; a custom retriever can define its own context key for validated business parameters. Either way, the server must validate values before applying them.

If a source does not support efficient permission filtering, consider separating collections or schemas by tenant, using views or repositories with row-level security, or adding an authorization check layer in the adapter. Filtering only after loading all sensitive data into the application risks leakage through logs, caches, and error handling.

## 10. Timeouts, Retries, and Per-Source Failures

A custom retriever may call multiple network services. Set timeouts for each adapter and for the overall retrieval operation. When calling sequentially, total latency can be the sum of source timeouts; when calling in parallel, bound concurrency and manage cancellation of timed-out tasks.

| Scenario | Behavior to Define |
|---|---|
| Empty query | Return an empty list or reject according to contract |
| No matching documents | Return an empty list; do not fabricate content |
| One source in hybrid times out | Return results from the remaining source if policy allows, while recording a partial failure |
| All sources fail | Raise a clear retrieval error so upper layers do not confuse it with no-result |
| Rate limit | Retry with bounds, backoff, and jitter if the operation is safe |
| Authentication or invalid filter error | Do not retry indefinitely; report configuration or permission error |
| Oversized result set | Cap candidates and return the contracted count |

The policy for returning partial results must be decided based on the criticality of each source. If a source required by security policy is unreachable, do not silently skip that source and return results from another source as if retrieval were complete. Use an error state or a partial status that the orchestration layer clearly understands.

## 11. Connecting a Custom Retriever to RetrievalAugmentationAdvisor

`RetrievalAugmentationAdvisor` accepts a `DocumentRetriever` through its builder. As a result, a custom retriever can replace `VectorStoreDocumentRetriever` within the same RAG flow:

```java
DocumentRetriever documentRetriever = new CatalogDocumentRetriever(
    catalogSearchPort,
    retrievalScopeProvider,
    8
);

Advisor ragAdvisor = RetrievalAugmentationAdvisor.builder()
    .documentRetriever(documentRetriever)
    .build();

String answer = chatClient.prompt()
    .advisors(ragAdvisor)
    .user("What is the approval process for configuration changes?")
    .call()
    .content();
```

The advisor orchestrates retrieval and context augmentation following the RAG pipeline. The custom retriever only provides the list of `Document` instances; it does not need to know how the final prompt is built or which chat model will generate the answer.

By default, `RetrievalAugmentationAdvisor` does not allow an empty context. When no documents are found, the default query augmenter instructs the model not to answer the question. If `allowEmptyContext(true)` is enabled, the application must have another policy to prevent the model from answering solely from prior knowledge when answers are strictly required to be grounded in documents. That decision belongs to generation policy, not the retriever's responsibility.

## 12. Testing Custom Retrievers

Retrievers should be tested across multiple layers. Unit tests use fake ports to verify rules; contract tests verify the adapter against the data source; integration tests confirm filtering and query behavior on real infrastructure.

| Test Category | Cases to Verify |
|---|---|
| Input | Empty queries, queries with history/context, Unicode characters, and long queries |
| Output | Returns `Document` with correct content, ID, and source metadata |
| Limits | Does not exceed `maxResults` or configured limits |
| Ordering | Results sorted by rules with deterministic tie-breaking |
| Deduplication | Same chunk from multiple sources appears only once under the chosen key |
| Permissions | Different tenants and permission groups do not receive cross-tenant data |
| Versions | Draft or retired versions are not returned in normal queries |
| Errors | Timeouts, rate limits, authentication errors, and partial failures are handled properly |
| Consistency | Metadata required for citations is not lost when converting to `Document` |

Example unit test with a fake search port:

```java
@Test
void retrieverUsesTrustedScopeAndMapsSourceMetadata() {
    RetrievalScope scope = new RetrievalScope(
        "tenant-a",
        Set.of("support"),
        "en"
    );
    when(scopeProvider.currentScope()).thenReturn(scope);
    when(searchPort.search("deployment process", scope, 5))
        .thenReturn(List.of(new CatalogChunk(
            "chunk-01",
            "Check readiness before receiving traffic.",
            "deployment-guide",
            "v4",
            "https://kb.example.test/deployment-guide",
            "readiness",
            "tenant-a"
        )));

    List<Document> documents = retriever.retrieve(
        new Query("deployment process")
    );

    assertThat(documents).hasSize(1);
    assertThat(documents.get(0).getMetadata())
        .containsEntry("source_id", "deployment-guide")
        .containsEntry("source_version", "v4")
        .containsEntry("tenant_id", "tenant-a");
    verify(searchPort).search("deployment process", scope, 5);
}
```

This test illustrates verifying mapping and usage of the scope obtained from the provider. In a real project, configure mocks and constructors according to the concrete classes. Add negative tests to confirm that a tenant B principal cannot retrieve tenant A chunks.

For a hybrid retriever, test scenarios where one source times out, both sources return the same chunk, scores are on different scales, and the final result still respects permissions. Do not just check the result count; verify IDs, sources, versions, permission metadata, and ordering.

## 13. Measuring and Observing the Retriever

The retriever should emit metrics that help answer which sources a query traversed and why results were chosen. Useful metrics include:

- Request counts, empty query counts, and zero-result counts.
- Candidate counts per source and document counts after merging/deduplication.
- Per-adapter latency and total retrieval latency.
- Timeout, retry, rate limit, and partial failure rates.
- Percentage of results dropped by permission or version filters.
- Distribution of `topK`, context length, and token counts passed to generation.
- Evidence Recall@k, Precision@k, or other metrics on a labeled question set.

Logs can record correlation ID, source name, result count, duration, and status. Avoid logging API keys, sensitive document contents, or full conversation histories. When debugging a specific query, use controlled sampling and mask data according to policy.

When multiple sources are involved, observe each source separately. One source may consistently time out while another still returns results, causing users to see only incomplete answers. Partial failure metrics help detect this situation before retrieval quality degrades over a prolonged period.

## 14. Criteria for Choosing Built-in vs. Custom Retriever

| Criterion | Use `VectorStoreDocumentRetriever` | Use Custom `DocumentRetriever` |
|---|---|---|
| Primary source is a vector store | Suitable | Only needed if significant extra logic is required |
| Need `topK`, threshold, and metadata filter | Built-in | Self-implemented or delegated to an adapter |
| Source is SQL, full-text, or knowledge graph | Needs another adapter | Suitable |
| Combining multiple sources | Can coordinate via a join module | Can write a hybrid retriever if a custom merge policy is needed |
| Specialized access permissions | Use dynamic filter if sufficient | Suitable when policies are complex or sources differ |
| Want to minimize custom code | Suitable | Increases maintenance and testing responsibility |

Prefer the built-in implementation when it satisfies the retrieval contract. When implementing your own, put only retrieval responsibilities into the retriever: selecting sources, applying filters, fetching candidates, normalizing `Document` instances, merging, and returning the list. Advanced ranking, context compression, and answer generation can live in the appropriate post-retrieval or generation modules.

## 15. Design and Rollout Process

1. Identify data sources and retrieval requirements: semantic, keyword, SQL, graph, or hybrid.
2. Define the metadata schema for source ID, version, location, tenant, and permissions.
3. Specify retriever behavior: empty results, topK, ordering, dedup, errors, and partial failures.
4. Create an adapter for each source and test the adapter contract.
5. Implement `DocumentRetriever.retrieve(Query)` to coordinate and return normalized `Document` instances.
6. Attach the retriever to `RetrievalAugmentationAdvisor` and inspect the context passed to generation.
7. Evaluate using a question set with evidence spans, monitoring latency, cost, and error rates.
8. Verify access permissions, citations, and behavior when sources are unavailable before deployment.

A good `DocumentRetriever` has an easy-to-understand contract: accept a `Query` and return relevant, properly scoped, and traceable `Document` instances. When a custom retriever adheres to that contract, Spring AI RAG can connect many types of knowledge sources while preserving how retrieval, context augmentation, and answer generation are organized.

## References

- [Spring AI 2.1.0 — Retrieval Augmented Generation](https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html)
- [Spring AI 2.1.0 — DocumentRetriever API](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/rag/retrieval/search/DocumentRetriever.html)
- [Spring AI 2.1.0 — Query API](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/rag/Query.html)
- [Spring AI — VectorStoreRetriever and VectorStore](https://docs.spring.io/spring-ai/reference/api/vectordbs.html)
