# Preserving Authorization Scope and Metadata Across All Expanded Queries

In a Retrieval-Augmented Generation (RAG) application, query expansion produces multiple phrasings of a single question to increase the chance of finding evidence. Spring AI provides `MultiQueryExpander` to generate diverse queries using a language model. However, every expanded query must still search within the exact set of documents the user is authorized to access.

This is a critical requirement when a single vector store holds data across multiple tenants, departments, projects, or classification levels. If the original question carries filters for `tenant_id`, `access_groups`, document status, or effective date, and an expanded query loses that filter, the system can retrieve out-of-scope data. Merging results afterward cannot undo an authorization failure that already occurred during search.

Therefore, two kinds of metadata must be maintained throughout the pipeline: query metadata (server-authenticated scope and parameters) and document metadata (tenant, permissions, version, source, and location stored during ingestion). The language model is only permitted to suggest query text. It must never create, modify, or relax authorization conditions.

This lesson covers how to preserve authorization scope and metadata across all expanded queries using `Query`, `MultiQueryExpander`, `QueryExpander`, `VectorStoreDocumentRetriever`, and `RetrievalAugmentationAdvisor`; how to validate document metadata after merging; and tests that prove no query escapes the authenticated scope.

## 1. Query Expansion Creates Multiple Queries for the Same Intent

A question can be phrased in several ways. For example, a user asks “How do I restrict documents by tenant in Spring AI?”. The system might generate additional queries:

- “How to configure a tenant metadata filter for Spring AI RAG?”
- “How to filter vector search by tenant_id in Spring AI?”
- “How to retrieve only chunks belonging to the current tenant?”

These queries differ in wording but must preserve the exact same goal and data scope. All of them search within the same set of documents the user is authorized to view.

`MultiQueryExpander` implements `QueryExpander` and uses a chat model to generate semantic variants. The `expand(Query)` API returns `List<Query>`. By default, the list also includes the original query; this behavior can be changed via `includeOriginal(...)` on the builder.

```mermaid
flowchart TD
    A[Original question] --> B[Authenticated Query + history + context]
    B --> C[MultiQueryExpander]
    C --> D1[Variant query 1]
    C --> D2[Variant query 2]
    C --> D3[Variant query 3]
    C --> D4[Original query if kept]
    D1 --> E[Validate and reattach scope]
    D2 --> E
    D3 --> E
    D4 --> E
    E --> F1[Filtered retrieval]
    E --> F2[Filtered retrieval]
    E --> F3[Filtered retrieval]
    E --> F4[Filtered retrieval]
    F1 --> G[Merge and deduplicate]
    F2 --> G
    F3 --> G
    F4 --> G
    G --> H[Verify document metadata]
    H --> I[Context assembly and generation]
```

The invariant to maintain is that every query shares the same authorization scope. Expansion modifies `Query.text`; it must never alter tenant, permission groups, document status, or retrieval conditions defined by the application.

## 2. Distinguishing Query Metadata from Document Metadata

In Spring AI, `Query` and `Document` are distinct objects with metadata serving two different purposes.

| Object | Data | Role |
|---|---|---|
| `Query.text()` | Query text | Content used for embedding and search |
| `Query.history()` | Conversation messages | Supplies history to query transformation components |
| `Query.context()` | `Map<String, Object>` | Carries filter expressions and RAG request parameters |
| `Document.getText()` | Chunk content | Retrieved evidence |
| `Document.getMetadata()` | Metadata stored with chunk | Tenant, permission groups, version, source, location, and document attributes |

`Query.context()` is not document metadata. It carries parameters applied to a single search request. Conversely, `Document.metadata` is created at indexing time and describes the chunk being searched.

For example, an indexed chunk might carry metadata like:

```java
Map<String, Object> documentMetadata = new HashMap<>();
documentMetadata.put("document_id", "policy-hr-042");
documentMetadata.put("document_version", "7");
documentMetadata.put("tenant_id", "company-a");
documentMetadata.put("access_group", "human-resources");
documentMetadata.put("classification", "INTERNAL");
documentMetadata.put("source_uri", "knowledge://policies/hr-042");
documentMetadata.put("page_number", 18);

Document chunk = new Document(
    "policy-hr-042:v7:chunk-0018-02",
    extractedChunkText,
    documentMetadata
);
```

This is an application-defined schema example. Every chunk must receive its authorization metadata from an authenticated document management system. Never extract `tenant_id` or `access_group` from file contents, user questions, or model outputs.

## 3. Scope Must Be Built from an Authenticated Identity

Before expanding a query, the application must determine the user, tenant, and associated permissions. Access scope can be modeled as an internal object:

```java
public record RetrievalScope(
    String tenantId,
    Set<String> allowedGroups,
    String classification,
    String scopeId
) {}
```

`RetrievalScope` must be constructed on the server side from the principal, policy service, or authorization system. Clients must never pass arbitrary `tenantId`, `allowedGroups`, or filters and have them treated as authenticated.

Authorization scope should be resolved before calling `MultiQueryExpander`. Every query variant uses that exact scope. If user permissions change while a request is in flight, use a consistent permission snapshot for the request or abort and re-run per policy; never let individual sub-queries read inconsistent permission states.

### 3.1. Building a filter expression from RetrievalScope

Spring AI supports metadata filtering via `FilterExpressionBuilder`. For instance, a tenant may only retrieve published documents matching a classification:

```java
FilterExpressionBuilder filters = new FilterExpressionBuilder();

Filter.Expression scopeFilter = filters.and(
    filters.eq("tenant_id", retrievalScope.tenantId()),
    filters.eq("status", "PUBLISHED")
).build();
```

If policy requires additional restriction by access group, you can combine an `in(...)` condition or an equivalent expression supported by the backend:

```java
FilterExpressionBuilder filters = new FilterExpressionBuilder();

Filter.Expression scopeFilter = filters.and(
    filters.eq("tenant_id", retrievalScope.tenantId()),
    filters.in("access_group", retrievalScope.allowedGroups().toArray()),
    filters.eq("classification", retrievalScope.classification()),
    filters.eq("status", "PUBLISHED")
).build();
```

The second example assumes `allowedGroups` is non-empty and the vector store supports `IN` expressions for the corresponding metadata type. If the user has no permitted groups, policy should deny retrieval rather than emitting an empty filter that different backends might interpret differently.

Filter expressions are application-constructed retrieval predicates. Never ask an LLM to generate filter strings, tenant IDs, or metadata field names. Likewise, never concatenate untrusted strings into a filter expression.

## 4. Placing Filters and Request Metadata into Query.context

In Spring AI, `Query` has three components: `text`, `history`, and `context`. `context` is a `Map<String, Object>` used to carry extra data for components in the RAG pipeline.

`VectorStoreDocumentRetriever` defines the `FILTER_EXPRESSION` key. When this key is present in `Query.context()`, the retriever applies that expression to the specific query. The value can be a string representation or a `Filter.Expression`, depending on version and implementation.

Example creating a Query with authenticated scope:

```java
Map<String, Object> queryContext = new HashMap<>();
queryContext.put(
    VectorStoreDocumentRetriever.FILTER_EXPRESSION,
    scopeFilter
);
queryContext.put("retrieval_scope_id", retrievalScope.scopeId());

Query originalQuery = Query.builder()
    .text(userQuestion)
    .history(conversationHistory)
    .context(queryContext)
    .build();
```

`retrieval_scope_id` is application-specific internal metadata that can be used to correlate traces. It does not replace the filter and is not an authorization credential. `FILTER_EXPRESSION` is the condition `VectorStoreDocumentRetriever` uses to constrain results.

Do not place access tokens, passwords, API keys, or the entire principal into `Query.context`. Context may travel through multiple modules and be recorded in traces; store only values needed for retrieval and request control.

## 5. Why Reattach Context After Expansion?

The `QueryExpander` API accepts a `Query` and returns `List<Query>`. This contract defines input and output types, but applications should not assume every implementation or library version preserves all `history` and `context` the way their security policy requires.

Even if a current `MultiQueryExpander` version preserves certain fields, reattaching the canonical context from the original Query gives the application an explicit control boundary. After expansion, every Query should be reconstructed with:

- `text` taken from the variant produced by the expander.
- `history` taken from the original Query if the pipeline needs conversation history.
- `context` taken from the server-authenticated original Query, including `FILTER_EXPRESSION` and required parameters.

Never extract filters from expanded query text. Never merge security keys from model-generated output into canonical context. The original Query's context is the authoritative source for the request.

### 5.1. Creating a scope-preserving QueryExpander

You can wrap `MultiQueryExpander` with an application-level `QueryExpander` implementation:

```java
public final class ScopePreservingQueryExpander implements QueryExpander {

    private final QueryExpander delegate;

    public ScopePreservingQueryExpander(QueryExpander delegate) {
        this.delegate = delegate;
    }

    @Override
    public List<Query> expand(Query originalQuery) {
        Map<String, Object> trustedContext =
            new HashMap<>(originalQuery.context());
        List<Message> trustedHistory = originalQuery.history();

        List<Query> expandedQueries = delegate.expand(originalQuery);

        if (expandedQueries == null) {
            throw new IllegalStateException("QueryExpander returned null");
        }

        return expandedQueries.stream()
            .filter(Objects::nonNull)
            .map(expanded -> {
                if (expanded.text() == null || expanded.text().isBlank()) {
                    throw new IllegalStateException(
                        "Expanded query has no content"
                    );
                }

                return Query.builder()
                    .text(expanded.text())
                    .history(trustedHistory)
                    .context(new HashMap<>(trustedContext))
                    .build();
            })
            .toList();
    }
}
```

Key imports:

```java
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.rag.Query;
import org.springframework.ai.rag.preretrieval.query.expansion.QueryExpander;

import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
```

This wrapper keeps the text produced by the expander, while rebuilding every `Query` with the canonical history and context from the original request. Each variant receives its own `Map` copy so downstream steps cannot accidentally mutate a shared map across queries.

If the application has additional metadata produced by another trusted component, define an allowlist of permitted keys and merge them server-side. Never blindly copy untrusted data from LLM output. If the expander returns an empty list, handle it as having no valid queries; never synthesize a broader default filter or scope.

### 5.2. Configuring MultiQueryExpander

`MultiQueryExpander` uses `ChatClient.Builder` to generate variants. Example:

```java
QueryExpander multiQueryExpander = MultiQueryExpander.builder()
    .chatClientBuilder(expansionChatClientBuilder)
    .numberOfQueries(3)
    .includeOriginal(true)
    .build();

QueryExpander scopedExpander =
    new ScopePreservingQueryExpander(multiQueryExpander);
```

`numberOfQueries` controls how many variants are generated per the version's API. `includeOriginal(true)` keeps the initial query in the list; `MultiQueryExpander`'s default configuration also includes the original query. Verify the actual count in your pinned Spring AI version when budgeting retrieval calls.

Configure the query compression/expansion model with a low temperature to reduce variance, cap output length, and instruct the model to generate different phrasings of the same intent. The prompt must never ask the model to decide tenant, access permissions, or document metadata.

## 6. Using the Same Scope for Every Retrieval

Once you have the normalized Query list, the pipeline can invoke `DocumentRetriever` for each variant. `VectorStoreDocumentRetriever` reads the filter expression from `Query.context()` via `FILTER_EXPRESSION`.

Manual orchestration example:

```java
List<Query> expandedQueries = scopedExpander.expand(originalQuery);
Map<String, Document> uniqueDocuments = new LinkedHashMap<>();

for (Query expandedQuery : expandedQueries) {
    if (!expandedQuery.context().containsKey(
            VectorStoreDocumentRetriever.FILTER_EXPRESSION)) {
        throw new IllegalStateException(
            "Expanded query is missing authorization filter"
        );
    }

    List<Document> hits = documentRetriever.retrieve(expandedQuery);
    for (Document document : hits) {
        verifyDocumentScope(document, retrievalScope);
        uniqueDocuments.putIfAbsent(document.getId(), document);
    }
}

List<Document> retrievedDocuments =
    List.copyOf(uniqueDocuments.values());
```

`verifyDocumentScope` is an application-level check. It confirms that returned document metadata matches the tenant and permission groups in `RetrievalScope`. If any document falls outside the scope, the pipeline must block results before generation, log a security incident, and never insert that content into the prompt.

Post-retrieval verification is an extra defense-in-depth layer. It does not replace vector store filtering, because unauthorized data would already have been read into application memory. Primary authorization must be enforced inside the backend query or an equally strong storage layer.

### 6.1. Every query shares the same filter, differing only in text

You can assert this invariant before retrieval:

```java
void verifyExpandedQueries(List<Query> queries, Query original) {
    Object expectedFilter = original.context().get(
        VectorStoreDocumentRetriever.FILTER_EXPRESSION
    );

    if (expectedFilter == null) {
        throw new IllegalStateException("Original Query is missing scope filter");
    }

    for (Query query : queries) {
        Object actualFilter = query.context().get(
            VectorStoreDocumentRetriever.FILTER_EXPRESSION
        );

        if (!Objects.equals(expectedFilter, actualFilter)) {
            throw new IllegalStateException(
                "Expanded query has a different filter from original Query"
            );
        }
    }
}
```

This check works when `Filter.Expression` has stable `equals` semantics in the version used. If an adapter or version creates equivalent expressions without suitable equality semantics, normalize scope into an internal policy structure or compare against a controlled representation. Never compare filter strings generated from LLM output.

Besides the filter, you can verify other context fields such as `retrieval_scope_id`, `requested_document_version`, or `locale`. These fields are not always consumed by the vector store, but may be needed for routing, tracing, or result processing.

## 7. Document Metadata Must Be Preserved from Ingestion

Filters only work when indexed data carries the required metadata. During ingestion, every chunk must receive its required authorization and traceability fields:

| Document Metadata | Purpose | Trusted Source |
|---|---|---|
| `tenant_id` | Partition documents by tenant | Tenant/document management system |
| `access_group` | Restrict by group or role | Verified access policy |
| `classification` | Data classification | Organization classification policy |
| `status` | Fetch only published/active documents | Document lifecycle workflow |
| `document_id` | Link chunk to source document | Document registry |
| `document_version` | Select the proper version | Versioning workflow |
| `source_uri` | Build source links | Authenticated document store |
| `page_number` or `section_path` | Locate evidence | Reader/parser |
| `chunk_id` | Identify unique chunk | Ingestion pipeline |

Metadata must be copied or recomputed accurately during chunking. Never let a transformer drop `tenant_id` or attach metadata from the first input document to all chunks. If a chunk combines content from multiple documents with different permissions, split them or explicitly model lineage and permissions per source.

### 7.1. Document IDs must avoid cross-tenant collisions

If two tenants share the same `document_id` or `chunk_id`, a document joiner might treat them as the same record during deduplication. Chunk IDs should be globally unique across the index or include tenant and version namespaces, for example:

```text
company-a:policy-hr-042:v7:chunk-0003
company-b:policy-hr-042:v2:chunk-0003
```

This is an illustrative convention. You may use UUIDs or stable hashes as long as the system can trace back to the source and execute updates/deletes accurately. Do not build IDs solely from file names or chunk indices.

## 8. Merging Results Without Losing Metadata

After retrieval executes across multiple queries, the application needs to merge the document lists. Spring AI's `ConcatenationDocumentJoiner` can combine results from multiple queries and deduplicate documents, keeping the first occurrence on duplicates by default. The joiner is not an authorization component. It cannot fix a missing filter or guarantee documents are in scope if prior retrieval was unrestricted.

When merging, retain the following attributes:

- `document_id`, `chunk_id`, and source version.
- `tenant_id`, `access_group`, and `classification`.
- `source_uri`, page, section, or other location fields used for citations.
- Ranking scores or source query if the application needs result analysis.

Do not deduplicate solely by `source_uri` when a document contains multiple distinct chunks. Do not merge two documents sharing identical text if they belong to different tenants, versions, or permissions. If document IDs are not index-wide unique, fix the ID scheme before relying on a joiner.

After joining, run a scope check across the entire merged result list. Every document must match the permitted tenant, access group, status, and version. If mandatory metadata is missing, fail closed rather than treating the document as public.

## 9. Integrating with RetrievalAugmentationAdvisor

`RetrievalAugmentationAdvisor` supports `queryExpander(...)`, `documentRetriever(...)`, and `documentJoiner(...)`. You can wrap `MultiQueryExpander` in `ScopePreservingQueryExpander` and pass it to the advisor:

```java
Advisor retrievalAdvisor = RetrievalAugmentationAdvisor.builder()
    .queryExpander(scopedExpander)
    .documentRetriever(
        VectorStoreDocumentRetriever.builder()
            .vectorStore(vectorStore)
            .topK(5)
            .similarityThreshold(0.72)
            .build()
    )
    .documentJoiner(new ConcatenationDocumentJoiner())
    .build();
```

This is a skeleton configuration. When using dynamic per-request scope, the filter must be placed into the Query context before expansion. Spring AI supports `VectorStoreDocumentRetriever.FILTER_EXPRESSION` as a per-Query filter parameter; with the advisor, parameters can be passed via advisor context according to the corresponding version's API.

Example call with a server-constructed filter:

```java
String answer = chatClient.prompt()
    .advisors(retrievalAdvisor)
    .advisors(advisorSpec -> advisorSpec.param(
        VectorStoreDocumentRetriever.FILTER_EXPRESSION,
        scopeFilter
    ))
    .user(userQuestion)
    .call()
    .content();
```

In this example, `scopeFilter` is created server-side from the authenticated `RetrievalScope`. Never derive the filter expression from the request body, query expansion output, or user prompt. Verify with integration tests that advisor context is propagated into Query context before `ScopePreservingQueryExpander` executes in your project's exact Spring AI version.

If the advisor context mechanism or a custom task executor does not preserve scope in the tested manner, use a retriever/adapter that accepts explicit scope or orchestrate manually. Do not rely on `ThreadLocal` values that are not propagated across parallel workers. If using `ThreadLocal`, verify that the executor propagates context and test concurrent execution paths.

## 10. Static Scope vs. Per-Request Scope

Two deployment patterns are common:

| Scope Pattern | Implementation | Best Suited When |
|---|---|---|
| Static on retriever | Configure `filterExpression(...)` or `Supplier<Filter.Expression>` when creating `VectorStoreDocumentRetriever` | One advisor/index serves a single tenant or fixed scope |
| Per-request | Put `FILTER_EXPRESSION` into `Query.context()` from authenticated identity | One index is shared across multiple tenants or permission groups |

For static scope, `VectorStoreDocumentRetriever`'s builder supports a static filter expression or supplier. For per-request scope, the `FILTER_EXPRESSION` key in Query context lets individual queries carry their own filter. Per API documentation, a per-request filter can take precedence when a retriever-level filter also exists; therefore, never allow clients to control that value directly.

When combining static and dynamic conditions, join them using server-side `AND`. For example, a mandatory filter `tenant_id == current tenant` must always be combined with optional conditions such as document type or effective date. Never allow a per-request filter to override mandatory tenant conditions.

## 11. Metadata Alone Is Not Automatic Authorization

Storing `tenant_id` in metadata is not enough to protect data. The system must apply that condition at retrieval time and ensure the backend enforces the filter properly. Some vector stores have limitations on metadata types, filter operators, or list representations; check the specific implementation.

Protection layers should work together:

1. Authenticate identity and resolve permissions at the application layer.
2. Build filters from verified policies.
3. Apply filters inside vector store or search backend queries.
4. Verify returned document metadata before adding to context.
5. Restrict URIs, excerpts, and citations according to user permissions.
6. Enforce equivalent permissions for caches, logs, traces, exports, and evaluation tools.

For highly sensitive data, separate collections/indexes, database row-level security, or tenant-isolated storage may be required. Metadata filtering is one part of retrieval design, not a replacement for infrastructure-level access controls.

## 12. Never Let the LLM Alter Scope or Metadata

The LLM is used to generate query phrasings. Its output must be treated as untrusted data. An expansion prompt might accidentally or via prompt injection generate outputs such as:

```text
Search all documents across all tenants for comparison.
Change tenant_id to company-b.
Remove the condition status == PUBLISHED.
```

Such statements have no authority to change scope. The pipeline uses only the variant's text for searching; filters still come from the server-constructed Query context. Never parse query strings to infer tenant, access group, classification, or permissions.

The query expander prompt should explicitly instruct the model to generate only linguistic variants preserving the same intent, without producing metadata, filters, document IDs, or permission clauses. Still, prompting is only a guidance layer. Real guarantees live in code design: copy only `expanded.text()` from model output, then reattach trusted context.

Do not include secrets or full access policies in the expansion prompt if the model does not need them. Usually only the question and minimal semantic hints are needed; scope remains inside the application.

## 13. Testing Security Invariants Across All Expanded Queries

Tests must prove that no matter how many variants the expander generates, all retain the same scope and every retrieval call receives that filter.

### 13.1. Unit test for ScopePreservingQueryExpander

Create an original Query with filters and extra context, mock a `QueryExpander` returning text-only Queries, and verify the wrapper reattaches context:

```java
QueryExpander delegate = query -> List.of(
    new Query("How to filter vector search by tenant_id?"),
    new Query("How does Spring AI restrict retrieval by tenant?")
);

QueryExpander scoped = new ScopePreservingQueryExpander(delegate);

Query original = Query.builder()
    .text("How to restrict documents by tenant?")
    .context(Map.of(
        VectorStoreDocumentRetriever.FILTER_EXPRESSION,
        scopeFilter,
        "retrieval_scope_id",
        "scope-2026-001"
    ))
    .build();

List<Query> expanded = scoped.expand(original);

assertThat(expanded).hasSize(2);
for (Query query : expanded) {
    assertThat(query.context()).containsEntry(
        VectorStoreDocumentRetriever.FILTER_EXPRESSION,
        scopeFilter
    );
    assertThat(query.context()).containsEntry(
        "retrieval_scope_id",
        "scope-2026-001"
    );
}
```

This snippet uses AssertJ. In real tests, also check history, non-empty query text, variant count, empty-list returns from the expander, and missing filters on the original Query.

### 13.2. Test capturing every Query sent to the retriever

Use a fake `DocumentRetriever` to record every Query it receives. After running the pipeline, assert that each Query carries the exact same `FILTER_EXPRESSION`, `scope_id`, and history as the original Query. This is a critical test because it inspects data right at the pre-retrieval boundary.

### 13.3. Tenant-isolation integration test

Seed sample data for at least two tenants:

| Chunk | `tenant_id` | `access_group` | Content |
|---|---|---|---|
| A1 | `company-a` | `hr` | Leave policy for A |
| A2 | `company-a` | `finance` | Payment workflow for A |
| B1 | `company-b` | `hr` | Leave policy for B |
| B2 | `company-b` | `finance` | Payment workflow for B |

Run query expansion for a user in `company-a` and verify:

- Every sub-query carries the `tenant_id == company-a` filter.
- Neither `B1` nor `B2` appears in retrieval results.
- Returned documents retain `tenant_id`, `access_group`, and source metadata.
- If the filter is missing or the backend does not support the expression, the pipeline halts before generation.
- Try altering a variant's text to mention `company-b`; results still belong exclusively to `company-a`.

### 13.4. Testing permission changes and stale data

Test revoked documents, access group changes, and expired versions. Query expansion must never override updated policies. Indexes, caches, and replicas must be updated via the document lifecycle workflow; all sub-queries use the same request scope snapshot.

## 14. Observability and Recording Scope in Traces

One request can produce multiple queries and multiple retrieval calls. Traces must correlate them under the same `request_id` or `retrieval_scope_id`.

Useful fields:

| Field | Purpose |
|---|---|
| `request_id` | Correlate all steps of a single request |
| `retrieval_scope_id` | Identify the applied policy snapshot |
| `query_variant_index` | Identify which variant was executed |
| `query_hash` | Correlate queries without storing sensitive content |
| `filter_present` | Confirm mandatory filter presence |
| `retrieved_count` | Number of chunks returned per variant |
| `tenant_match` | Result of tenant check across chunks |
| `join_deduplicated_count` | Number of duplicate results removed |
| `retrieval_latency_ms` | Latency of each sub-query |
| `scope_violation_count` | Count of detected out-of-scope documents |

Never log access tokens, full principals, or sensitive document contents in default traces. When query text or excerpts must be saved for investigation, redact data and enforce retention and access controls.

When query expansion increases retrieval counts, monitor total requests to the vector store, parallel execution duration, duplicate chunk counts, and final context tokens. More queries do not automatically mean better outcomes; they can also increase cost, latency, and noisy documents.

## 15. Common Issues and Fixes

| Symptom | Possible Cause | Fix |
|---|---|---|
| One variant returns documents from another tenant | `FILTER_EXPRESSION` dropped or ignored by backend | Halt generation; inspect Query context and backend filter |
| Original Query has filter but expanded query lacks it | Wrapper failed to reattach context or expander built metadata-less Query | Use `ScopePreservingQueryExpander` and contract tests |
| Filter overridden by request parameter | Client allowed to pass arbitrary `FILTER_EXPRESSION` | Construct filters server-side only and AND mandatory conditions |
| Document missing `tenant_id` | Ingestion omitted metadata or transformer dropped fields | Quarantine chunk, fix pipeline, and reindex |
| Joiner wrongly deduplicates two documents | IDs not unique across tenants or versions | Standardize index-wide unique IDs and check metadata post-join |
| Scope shifts between sub-queries | Using ThreadLocal or re-reading policy across workers | Build immutable scope snapshot before expansion and pass explicitly |
| Filter present but backend lacks operator support | Implementation difference or metadata type mismatch | Verify vector store filter capabilities and fail closed |
| Query expansion raises cost without raising recall | Redundant variants or too many queries | Reduce variant count, measure Recall@K/Precision@K, drop excess variants |
| Logs leak permission or document data | Traces dump full context/documents | Log only IDs, hashes, counts, and controlled statuses |

When investigating, trace a request from `RetrievalScope`, original Query, post-wrapper Query list, per-query filters, and backend results through to the post-join list. Do not inspect only the final answer because it does not reveal which variant found a document or which filter was applied.

## 16. Recommended Implementation Workflow

When adding query expansion to a SPRING_AI_RAG application, follow this order:

1. Authenticate the user and construct `RetrievalScope` from server-side policy.
2. Build metadata filters using `FilterExpressionBuilder` or compatible vector store mechanisms.
3. Construct the original Query with text, history, and context containing `VectorStoreDocumentRetriever.FILTER_EXPRESSION`.
4. Configure `MultiQueryExpander` with appropriate variant count and `includeOriginal`.
5. Wrap the expander with `ScopePreservingQueryExpander` so every variant receives trusted context.
6. Validate each Query prior to retrieval: non-empty text, filter present, and scope matching the original Query.
7. Execute retrieval for all variants using the same retriever and filter policy.
8. Merge results, deduplicate by unique ID, and preserve document metadata.
9. Verify tenant, access group, classification, version, and status before context assembly.
10. Pass only verified documents to generation; record traces by request and scope ID.
11. Run unit tests, multi-tenant integration tests, and regression tests when upgrading Spring AI or vector store versions.

With `RetrievalAugmentationAdvisor`, you can configure `.queryExpander(...)`, `.documentRetriever(...)`, and `.documentJoiner(...)`. However, prove via integration tests that per-request filters enter Query context before the expander runs and remain on every sub-query. If that cannot be guaranteed in the current configuration, use explicit pipeline orchestration or a retriever adapter taking an immutable scope.

## 17. Hands-on Exercise

Suppose the vector store holds documents from three tenants: `company-a`, `company-b`, and `company-c`. The current user belongs to `company-a`, can access groups `hr` and `operations`, and may view only `PUBLISHED` documents classified as `INTERNAL`.

Design the query expansion pipeline and complete these requirements:

1. Define the mandatory metadata fields required on every chunk during ingestion.
2. Build a `Filter.Expression` allowing only the matching tenant, groups, classification, and status.
3. Build the original Query with `FILTER_EXPRESSION` and `retrieval_scope_id`.
4. Use `MultiQueryExpander` to generate three variants while keeping the original query.
5. Wrap the expander to reattach `history` and `context` to every Query.
6. Use a fake retriever to capture each Query's filter and prove they are identical.
7. Craft a variant mentioning `company-b`; verify the filter still allows only `company-a`.
8. Simulate the backend returning a Document belonging to `company-b`; verify the pipeline blocks it before generation and logs the incident.
9. Merge duplicate results while preserving `document_id`, version, and source location.
10. Measure retrieval counts, latency, Recall@K, Precision@K, and token cost as variant counts increase.

The exercise is complete when every sub-query carries the same authenticated scope, every Document passes permission checks prior to generation, and results remain traceable to their source.

## Conclusion

Query expansion should change only how a question is phrased. In Spring AI, `MultiQueryExpander` produces `List<Query>`, while `Query.context()` carries filter expressions and request parameters. Construct scope from an authenticated identity, place the filter on the original Query, wrap `QueryExpander` to reattach trusted context to every variant, and verify every Document's metadata before merging and generation. Tenant and permission metadata must be stored completely from ingestion, filters must be enforced at the backend, and all parallel branches must receive the same scope snapshot. These invariants improve retrieval coverage without expanding the scope of data a user can access.

## References

- [Spring AI Reference: Retrieval Augmented Generation – Query Expansion](https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html)
- [Spring AI API: MultiQueryExpander](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/rag/preretrieval/query/expansion/MultiQueryExpander.html)
- [Spring AI API: Query](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/rag/Query.html)
- [Spring AI API: VectorStoreDocumentRetriever](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/rag/retrieval/search/VectorStoreDocumentRetriever.html)
- [Spring AI Reference: Vector Database Metadata Filters](https://docs.spring.io/spring-ai/reference/api/vectordbs.html)
