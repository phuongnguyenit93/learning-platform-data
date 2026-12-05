# The Role of Metadata Filters in Scoping the Searchable Document Set

Vector search finds `Document`s whose embeddings are close to the query embedding. However, semantic similarity does not indicate whether a document belongs to the right customer, language, content type, effective status, or access scope that the user needs. If you search across the entire index, results may be semantically similar yet fall outside the intended business scope.

Metadata filters solve this problem by adding conditions on structured attributes of `Document` to the query. In Spring AI, filters are passed through `SearchRequest` and translated by each `VectorStore` implementation into the filtering mechanism supported by its backend. As a result, the application can restrict the eligible document set participating in retrieval before using the results as context for RAG.

With `SPRING_AI_EMBEDDINGS_VECTOR_STORE`, metadata filters bridge metadata design at ingestion time and retrieval logic at query time. For filters to work, fields such as `tenant_id`, `language`, `document_type`, `status`, and `document_version` must be consistently attached to every chunk right at indexing time.

## 1. Why Does Similarity Search Need Metadata Filters?

Suppose a shared vector store holds documents from multiple customers. A user asks: "How is the refund process applied?". The index might contain:

- Tenant A's refund policy.
- Tenant B's refund policy.
- An old, expired policy version.
- Internal guidance documents meant only for employees.
- English and Vietnamese translations of the same policy.

Embedding search can rank these documents close together because their content discusses the same topic. However, a Tenant A user must only view Tenant A's documents, and may only need the currently active Vietnamese version. Similarity score does not express those conditions on its own.

A metadata filter restricts the result set by business attributes, for example:

```text
tenant_id == 'tenant-a'
AND language == 'vi'
AND status == 'published'
AND is_current == true
```

The vector query then searches for similar documents within the scope matching the metadata conditions. Filters help with:

1. **Logical data partitioning:** selecting documents for a specific tenant, project, or knowledge base inside a shared index.
2. **Status-based scoping:** excluding drafts, retracted documents, or expired versions.
3. **Context-based scoping:** selecting language, document type, department, product, or release time.
4. **Reducing retrieval noise:** filtering out documents that do not meet business criteria even when their content is close to the question.
5. **Lifecycle management:** using the same conditions to find or delete chunks belonging to a source or version.

A metadata filter does not change the document's embedding. It adds conditions on stored metadata to determine which documents are considered in the query.

## 2. Where Does Filtering Fit in Similarity Search?

A typical RAG query can be described as follows:

```mermaid
flowchart TD
    A[User question] --> B[Authenticate and retrieve access context]
    B --> C[Generate query embedding]
    C --> D[SearchRequest: query + metadata filter + topK + threshold]
    D --> E[VectorStore / backend]
    E --> F[Documents matching filter and vector similarity]
    F --> G[Verify permissions and source status]
    G --> H[Context for RAG or search results]
```

At the Spring AI API layer, the application sends the query, filter, `topK`, and `similarityThreshold` in a single `SearchRequest`. The backend translates the filter expression into the corresponding query for the specific vector store. For example, PGvector translates portable filters into PostgreSQL JSON path expressions; Qdrant translates them into Qdrant's native filter.

From a business perspective, the filter defines the scope of eligible documents; vector similarity ranks documents within that scope. How a backend executes the combination of filtering and nearest-neighbor search can vary. For systems with strict performance or recall requirements, check the documentation and query plans of the backend in use rather than assuming every vector database uses the same execution strategy.

## 3. Distinguishing Metadata Filter, topK, and Similarity Threshold

These three parameters often appear together but answer different questions:

| Component | Question it answers | Example |
|---|---|---|
| Metadata filter | Which documents are allowed within the search scope? | Only documents with `tenant_id == 'tenant-a'` and `status == 'published'` |
| `topK` | What is the maximum number of results to return? | Retrieve at most 8 documents |
| `similarityThreshold` | What is the minimum similarity level accepted? | Discard results below the configured threshold |

For example, a filter might select 2,000 documents belonging to tenant A with published status. Vector search ranks the documents within this scope, `topK(8)` caps the results at 8, and the threshold drops results that do not meet the required similarity level.

You should not use `topK` as a substitute for a filter. If you simply fetch the global top 8 results and filter by tenant in the application layer, all 8 results might belong to another tenant; the application could return empty results even when the index still holds many valid documents for the current tenant. Post-filtering after `topK` also reduces the number of useful results and may pull out-of-scope data into the application process.

Threshold does not replace a filter either. A document belonging to another tenant can still have a very high similarity score. Conversely, a document from the right tenant with a lower score can still be dropped by the threshold. The two conditions control two independent dimensions: data scope and semantic relevance.

Similarity score is not the probability that a document is correct. Threshold values must be evaluated against the actual embedding model, metric, and backend.

## 4. Metadata Must Be Prepared at the Ingestion Step

Filters only work when metadata is already stored on the `Document`. When creating chunks, the application must attach the attributes used in queries to every chunk, not just store them on the parent document record.

Example of a refund policy chunk:

```java
import java.util.Map;

import org.springframework.ai.document.Document;

Document chunk = new Document(
    "Customers can request a refund within 30 days from the payment date...",
    Map.of(
        "tenant_id", "tenant-a",
        "source_id", "refund-policy-2026",
        "language", "vi",
        "document_type", "policy",
        "status", "published",
        "is_current", true,
        "published_year", 2026
    )
);

vectorStore.add(java.util.List.of(chunk));
```

Every chunk of a document must carry the fields used to scope queries, such as `tenant_id`, `status`, `language`, and `document_version`. If only the first chunk has `tenant_id`, the remaining chunks cannot be selected by the same filter.

### Choosing Consistent Data Types and Key Names

| Metadata key | Recommended data type | Purpose |
|---|---|---|
| `tenant_id` | String | Partition by customer |
| `knowledge_base_id` | String | Partition by knowledge base |
| `language` | String | Filter by language code such as `vi`, `en` |
| `document_type` | String | Filter by `policy`, `manual`, `faq`, etc. |
| `status` | String | Filter `published`, `draft`, `archived`, etc. |
| `is_current` | Boolean | Select the current active version |
| `published_year` | Integer | Filter by year |
| `source_id` | String | Select the source document |
| `document_version` | String | Select a specific version |

Keep the data type of the same key consistent across the entire index. Do not store `published_year` sometimes as the number `2026` and sometimes as the string `"2026"`; do not mix `true`, `"true"`, and `1` for the same flag. Comparisons and filter translations depend on the backend, so inconsistently typed data produces unpredictable results.

If a metadata key does not exist on some documents, a filter condition on that key may fail to match depending on how the backend handles missing fields. You should not rely on default null/missing behavior to represent critical business states; standardize the schema and explicitly record the states you need to filter on.

## 5. Building Filters with FilterExpressionBuilder

Spring AI provides `FilterExpressionBuilder` to construct `Filter.Expression` via a fluent API. This approach is well-suited when filters are built from values taken from the security context or application business logic.

Example of searching for published, currently active documents belonging to the current tenant in Vietnamese or English:

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;

public class PolicySearchService {

    private final VectorStore vectorStore;

    public PolicySearchService(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    public List<Document> search(String question, UserContext user) {
        FilterExpressionBuilder b = new FilterExpressionBuilder();

        var tenant = b.eq("tenant_id", user.tenantId());
        var published = b.eq("status", "published");
        var current = b.eq("is_current", true);
        var language = b.in("language", "vi", "en");

        var filter = b.and(
            tenant,
            b.and(published, b.and(current, language))
        ).build();

        SearchRequest request = SearchRequest.builder()
            .query(question)
            .topK(8)
            .similarityThreshold(0.70)
            .filterExpression(filter)
            .build();

        return vectorStore.similaritySearch(request);
    }
}
```

`UserContext` is an illustrative application type. `tenantId()` must come from the server-authenticated identity, such as a principal or security context. Do not take a tenant ID from a client-supplied query parameter or body and use it as an authorization boundary.

`FilterExpressionBuilder` provides comparison operations and expression combinators. The `and` calls are nested to express that all tenant, status, version, and language conditions must hold simultaneously.

## 6. Writing Filters with String Expressions

Spring AI also allows passing filters as strings using a SQL-like syntax:

```java
SearchRequest request = SearchRequest.builder()
    .query("What are the refund conditions?")
    .topK(8)
    .filterExpression(
        "tenant_id == 'tenant-a' && status == 'published' " +
        "&& is_current == true && language in ['vi', 'en'] " +
        "&& published_year >= 2024"
    )
    .build();

List<Document> results = vectorStore.similaritySearch(request);
```

Common syntax elements:

| Group | Operators | Example |
|---|---|---|
| Equality / inequality | `==`, `!=` | `status == 'published'` |
| Numeric comparison | `>`, `>=`, `<`, `<=` | `published_year >= 2024` |
| List membership | `in`, `nin` or `not in` | `language in ['vi', 'en']` |
| Combining conditions | `&&`, `and`, `||`, `or` | `status == 'published' && language == 'vi'` |
| Negation | `not` | `not (status == 'archived')` |
| Expression grouping | `(...)` | `(language == 'vi' || language == 'en') && is_current == true` |
| Null check | `is null`, `is not null` | `author is not null` |

Comparison operators, `IN`/`NIN`, `AND`/`OR`, and `NOT` are standard across the filter abstraction. `IS NULL` and `IS NOT NULL` are not implemented by every vector store; check your specific backend before using them. Syntax accepted by the parser does not guarantee that every adapter supports the same full set of operators.

When a filter has multiple `AND` and `OR` branches, use parentheses to make logical precedence explicit. For example:

```text
tenant_id == 'tenant-a'
&& status == 'published'
&& (language == 'vi' || language == 'en')
&& (document_type == 'policy' || document_type == 'manual')
```

### When to Choose DSL vs. String?

- `FilterExpressionBuilder` fits when filters are constructed from runtime variables, multiple conditions, or authorization logic. The expression structure is clearer and reduces manual string concatenation.
- String expressions fit fixed filters, simple configurations, or when you want to directly express a controlled expression.
- Do not accept raw filter DSL from end users. Clients should only send allowed business selections; the server validates and translates them into expressions.

## 7. Filtering by Tenant and Partitioning a Shared Index

A vector store can hold data for multiple customers, projects, or knowledge bases. Metadata filters allow sharing a single index while searching only within the corresponding document group.

The workflow must be applied consistently on both writes and reads:

1. During ingestion, obtain the tenant or group ID from a trusted data source.
2. Attach that metadata to every chunk before calling `vectorStore.add(...)`.
3. During query, obtain the tenant/group from the authenticated identity.
4. Build the filter server-side and pass it into `SearchRequest`.
5. When deleting documents by group, use the same tenant/group scope along with the source/version condition to delete.

Example of deleting a specific document version:

```java
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;

public class DocumentVersionService {

    private final VectorStore vectorStore;

    public DocumentVersionService(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    public void deleteVersion(String tenantId, String sourceId, String version) {
        FilterExpressionBuilder b = new FilterExpressionBuilder();
        var filter = b.and(
            b.eq("tenant_id", tenantId),
            b.and(
                b.eq("source_id", sourceId),
                b.eq("document_version", version)
            )
        ).build();

        vectorStore.delete(filter);
    }
}
```

This is a destructive operation. `tenantId`, `sourceId`, and `version` must be verified against an authorized business context; never allow clients to submit an arbitrary delete expression. For large deletions, record audit logs, count the target scope beforehand, and execute through a trackable workflow.

## 8. Metadata Filters Do Not Replace Authorization

A filter is a query condition on metadata. It does not authenticate users and does not independently determine which documents a user is allowed to access. If an application reads `tenant_id` from the request body without validation, a user can alter the value to attempt accessing another tenant's data.

A secure design requires:

- Obtaining tenant, user ID, roles, and permissions from the authenticated principal/security context.
- Building filters on the server, never accepting complete filter strings from the client.
- Attaching tenant/access scope metadata from a trusted source during ingestion.
- Ensuring every chunk has the required metadata; a chunk missing `tenant_id` must never silently become shared data.
- Applying filters consistently to both search and delete.
- Verifying current permissions against the source of truth before returning sensitive content or sending chunks to an LLM, especially when permissions can change after indexing.
- Having tenant isolation tests and auditing for filter-based deletions.

Filtering at the vector store narrows queries at the data layer and avoids topK post-filtering in the application. However, if ACLs are complex or change frequently, metadata filtering is only one layer in the authorization design; a dedicated policy service or re-checking permissions against the source of truth may be needed.

## 9. Metadata Filtering with PGvector

`PgVectorStore` supports Spring AI's portable metadata filters. Metadata is stored in the metadata column of the vector store table; the filter abstraction is translated into PostgreSQL JSON path expressions to filter on metadata.

Example:

```java
FilterExpressionBuilder b = new FilterExpressionBuilder();
var filter = b.and(
    b.in("author", "john", "jill"),
    b.eq("article_type", "blog")
).build();

SearchRequest request = SearchRequest.builder()
    .query("The World")
    .topK(5)
    .similarityThreshold(0.72)
    .filterExpression(filter)
    .build();

List<Document> results = vectorStore.similaritySearch(request);
```

Portable filters allow services to use the same expression at the Spring AI level while the adapter translates it into a backend expression. For PGvector, the Spring AI documentation describes translating it into a PostgreSQL JSON path predicate. For Qdrant, the expression is translated into Qdrant's native filter.

That does not mean every filter has the same performance across every backend. For PostgreSQL, evaluate query plans and metadata indexes on real data. For other backends, check the adapter's support for scalar, list, nested field, and null filtering. If a highly selective filter still runs slowly, examine the execution plan, cardinality, and indexes instead of merely increasing `topK`.

## 10. Understanding Filter Limitations and Impact on Results

### Overly Restrictive Filters

If too many conditions are combined, the eligible document set can become very small or empty. For example, the filter `language == 'vi' && status == 'published' && is_current == true` will return no results if metadata is missing, status has not been updated, or the document only exists in English.

When no results are returned, distinguish between:

- No documents match the filter.
- Documents match the filter, but their similarity scores are below the threshold.
- Documents have not been ingested yet or the index has not updated.
- Metadata was written with the wrong type or wrong key name.
- The backend does not support a specific operator or metadata path.

Do not automatically drop tenant or access scope filters when results are empty. You may try relaxing secondary business conditions such as language or document type if policy allows, but never relax security boundary conditions.

### Overly Broad Filters

If you only filter `status == 'published'` in a multi-tenant index, data from multiple tenants can still enter the search set. Filters must fully reflect mandatory data boundaries such as tenant and knowledge base.

### Filter and topK

`topK` limits the maximum number of results. If a filter narrows the dataset to fewer than `topK`, fewer results than requested will be returned. If the filter is not applied at the vector store layer and is only post-filtered in the application, post-filtered results can be much fewer because the globally top-scoring candidates already filled `topK`.

### Filter and Similarity Threshold

A filter can select the right scope but does not guarantee relevant content. A threshold can exclude a valid result if set too high. Evaluate both together against realistic queries and monitor the empty-result rate.

## 11. Common Mistakes When Implementing Metadata Filters

| Mistake | Consequence | Fix |
|---|---|---|
| Not attaching metadata to every chunk | Part of the document cannot be filtered or leaks through | Inherit source metadata and check completeness after chunking |
| Using different key names between ingestion and query | Filter fails to match data | Standardize the metadata schema and key constants |
| Mixing String, Number, and Boolean in the same key | Inconsistent comparisons across backends | Enforce data types and validate before writing |
| Taking tenant ID from the client | Users can attempt to access another tenant's data | Obtain tenant from the server-side security context |
| Concatenating user input directly into filter strings | Syntax errors or filter injection | Use `FilterExpressionBuilder` and allowlist values |
| Post-filtering only after fetching topK | Missing results and out-of-scope candidates already loaded | Pass the filter in `SearchRequest` for the backend to execute |
| Using null filters without checking backend support | Adapter may not support null operators | Check vector store compatibility or normalize metadata |
| Filtering only on search, not on delete | Risk of accidentally deleting another group's data | Use consistent tenant/source/version scope when deleting |
| Relaxing filters when results are empty | Risk of expanding data beyond authorized scope | Relax only allowed business conditions, keep security boundaries intact |
| Assuming portable filters perform identically | Queries may slow down when switching backends | Benchmark and inspect query plans on the actual backend |

## 12. Testing Metadata Filters

Create a test dataset with multiple tenants, languages, statuses, and versions to verify both matching and non-matching cases.

| Test case | Sample data | Expected result |
|---|---|---|
| Correct tenant | Chunk A belongs to tenant A, chunk B belongs to tenant B | Query for tenant A does not return chunk B |
| Different language | One policy has `vi` and `en` versions | Filter `language == 'vi'` returns only the Vietnamese version |
| Old version | Same source has version 1 and version 2, differing `is_current` | Filter `is_current == true` returns only the current version |
| Multiple document types | `policy`, `faq`, `manual` | Filter `document_type in [...]` returns only the selected types |
| Combining AND/OR | Multiple statuses and languages | Results match the defined parenthesized grouping |
| Missing metadata | A chunk lacks `tenant_id` | A chunk missing a tenant must not be treated as public data |
| Empty filter result | No document matches the condition | Service returns a no-results state without dropping security filters |
| Filter-based deletion | Two tenants share the same source ID | Deletes only the target tenant/source/version |
| Null operator | Documents with and without a metadata field | Behaves properly for the chosen backend or fails explicitly if unsupported |

In addition to unit tests for filter-building logic, add integration tests with a real vector store. Testing against a real backend uncovers differences in operators, data types, nested metadata, null handling, and how converters execute filters.

Metrics to monitor include the empty-query rate, candidate count after filtering if exposed by the backend, search latency, result count after threshold, and the rate of results dropped during the final permission check. When a query returns empty, log the filter in a structured form or normalized condition code for investigation without logging sensitive information.

## 13. Production Readiness Checklist for Metadata Filtering

- [ ] Metadata schema has consistent key names and data types.
- [ ] Every chunk carries tenant/group and required filter attributes.
- [ ] Tenant and access scope are obtained from a trusted server-side source.
- [ ] Query filters are built using the DSL or controlled static strings.
- [ ] Filters are passed in `SearchRequest`, not merely post-filtered after topK.
- [ ] Roles of filter, `topK`, and `similarityThreshold` are clearly distinguished.
- [ ] Operators used in expressions are supported by the backend.
- [ ] Complex AND/OR expressions have explicit grouping.
- [ ] Search and delete use the same data partitioning rules.
- [ ] Tenant isolation, version isolation, and missing metadata fields are tested.
- [ ] Query plan/latency is checked with production-scale data.
- [ ] Empty-result investigation mechanisms exist without dropping security conditions.
- [ ] Current permissions are verified before returning sensitive data or sending context to an LLM.

Metadata filters help Spring AI scope documents by business attributes before the application consumes similarity search results. When metadata is designed and recorded consistently, filters can partition a shared index, select the right language/version/status, and reduce retrieval noise. Real-world effectiveness depends on the metadata schema, backend-supported operators, how conditions are constructed, and testing with production-like data.

## 14. References

- [Spring AI — Vector Databases: Metadata Filters and SearchRequest](https://docs.spring.io/spring-ai/reference/api/vectordbs.html): filter syntax, `Filter.Expression`, `FilterExpressionBuilder`, `topK`, and `similarityThreshold`.
- [Spring AI — PGvector Metadata Filtering](https://docs.spring.io/spring-ai/reference/api/vectordbs/pgvector.html): portable filters and translation to PostgreSQL JSON path.
- [Spring AI — Qdrant Metadata Filtering](https://docs.spring.io/spring-ai/reference/api/vectordbs/qdrant.html): translating portable filters to Qdrant native expressions.
- [Spring AI — FilterExpressionBuilder API](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/vectorstore/filter/FilterExpressionBuilder.html): DSL for building metadata filter expressions.
- [Spring AI — Filter API 2.1.x](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/vectorstore/filter/Filter.html): expression types, operators, and grouping structures.
