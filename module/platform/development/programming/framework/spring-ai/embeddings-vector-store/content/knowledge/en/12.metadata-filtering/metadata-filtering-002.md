# String Filter Syntax and Filter.Expression Representation

In a Spring AI application, metadata accompanying each Document describes its source, tenant, content type, status, and other business attributes. When searching, the application can use metadata filters to restrict the eligible document set based on those conditions.

Spring AI provides two ways to represent filter conditions: a SQL-like string syntax and a `Filter.Expression` structure. Both describe conditions on Document metadata and are then translated by the adapter into the appropriate query format for the vector store in use.

## 1. What Does Metadata Filtering Solve?

Vector search ranks documents by proximity to the query embedding. However, semantic similarity does not fully capture business rules. A document might be semantically close yet belong to another tenant, be expired, be in draft status, or fall outside the user's permission scope.

Metadata filters add conditions such as:

- Searching only documents belonging to the current tenant.
- Retrieving only documents with `published` status.
- Limiting by content type, language, or effective date.
- Selecting documents with a version from a specific milestone onward.
- Combining multiple conditions with AND, OR, and NOT.

For example, a Document can carry metadata:

~~~java
import java.util.Map;

import org.springframework.ai.document.Document;

Document document = new Document(
        "Guide to configuring the search service...",
        Map.of(
                "tenantId", "tenant-42",
                "category", "operations",
                "status", "published",
                "year", 2025,
                "isActive", true
        )
);
~~~

Metadata consists of key-value pairs. The data type of each value must stay consistent between write time and filter time. In the example, `year` is an integer and `isActive` is a boolean; you should not write `year` as the number `2025` in one place and as the string `"2025"` in another.

Metadata filters only inspect metadata. They do not search for keywords in the text body and do not replace vector distance calculation.

## 2. Two Ways to Represent Filter Conditions

Spring AI has two main forms:

| Form | How it is created | Best suited when |
|---|---|---|
| Filter string | Write the expression as a string | Fixed conditions, declarative configuration, or readable expressions |
| Filter.Expression | Build an expression tree with FilterExpressionBuilder or the Filter API | Conditions are built from input data and require data type control |

Both are passed into `SearchRequest.Builder.filterExpression(...)`. Spring AI uses `FilterExpressionTextParser` to parse strings into `Filter.Expression`. With `Filter.Expression`, the application builds the condition structure directly in Java.

Not every vector store supports every filter feature. Expression portability only applies within the scope of adapters that support metadata filtering and the corresponding operators.

## 3. String Filter Syntax

A filter string is a DSL similar to a SQL WHERE clause. For example:

~~~text
country == 'VN'
genre == 'drama' && year >= 2020
isActive == true && status == 'published'
genre in ['comedy', 'documentary', 'drama']
~~~

A few basic rules:

- Metadata key names appear on the left side of the operator.
- String values are enclosed in single quotes.
- Integers and decimals are written directly without quotes.
- Booleans use `true` or `false`.
- Value lists are enclosed in square brackets.
- Use parentheses to group complex conditions.

Example with internal document metadata:

~~~text
tenantId == 'tenant-42'
&& status == 'published'
&& year >= 2024
&& isActive == true
~~~

The expression above matches only Documents that simultaneously belong to `tenant-42`, are published, have `year` >= 2024, and are active.

### Comparison Operators

| Operator | Meaning | Example |
|---|---|---|
| == | Equal | status == 'published' |
| != | Not equal | status != 'draft' |
| > | Greater than | year > 2020 |
| >= | Greater than or equal | year >= 2020 |
| < | Less than | price < 100 |
| <= | Less than or equal | priority <= 3 |

Greater-than / less-than comparisons are suitable for numeric metadata or ordered types supported by the backend. Do not compare dates, numbers, or versions stored as strings unless ordering semantics are clearly defined.

### Combining AND and OR

Use AND when all conditions must be true:

~~~text
tenantId == 'tenant-42'
&& status == 'published'
&& language == 'vi'
~~~

Use OR when only one of the conditions needs to be true:

~~~text
category == 'security' || category == 'operations'
~~~

AND and OR can be combined. Use parentheses to clearly express condition groups:

~~~text
tenantId == 'tenant-42'
&& (category == 'security' || category == 'operations')
&& status == 'published'
~~~

Do not rely on operator precedence when an expression has multiple logic groups. Writing explicit parentheses helps readers, parsers, and adapters interpret the intent accurately.

### IN, NOT IN, and NOT

Use IN to check whether a value belongs to an allowed list:

~~~text
status in ['published', 'approved']
~~~

Use NOT IN to exclude a list:

~~~text
category not in ['archived', 'temporary']
~~~

NOT can be used to negate an expression:

~~~text
not (isActive == false)
~~~

Exact syntax should be verified against the parser and adapter of the version in use. In particular, do not assume every operator in the DSL is supported identically by every backend.

### Checking for Null Values

The Filter DSL can express conditions such as:

~~~text
source is null
source is not null
~~~

However, IS NULL and IS NOT NULL are not yet implemented across all vector stores. Additionally, an explicit null value and a missing metadata key may be handled differently by a backend. If business logic depends on this case, test directly against the real backend or design metadata with explicit status values.

## 4. Using FilterExpressionBuilder to Create Filter.Expression

`FilterExpressionBuilder` provides a fluent API to construct Java expressions. Example of a simple condition:

~~~java
import org.springframework.ai.vectorstore.filter.Filter;
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;

FilterExpressionBuilder b = new FilterExpressionBuilder();

Filter.Expression expression =
        b.eq("country", "VN").build();
~~~

Example combining multiple conditions:

~~~java
FilterExpressionBuilder b = new FilterExpressionBuilder();

Filter.Expression expression = b.and(
        b.eq("tenantId", "tenant-42"),
        b.and(
                b.eq("status", "published"),
                b.gte("year", 2024)
        )
).build();
~~~

In the builder, `and(...)` and `or(...)` take two expressions. When combining three or more conditions, you can nest expressions as shown above or use `group(...)` to control grouping.

Commonly used methods:

| Method | Meaning |
|---|---|
| eq(key, value) | Equal |
| ne(key, value) | Not equal |
| gt(key, value) | Greater than |
| gte(key, value) | Greater than or equal |
| lt(key, value) | Less than |
| lte(key, value) | Less than or equal |
| and(left, right) | Both expressions are true |
| or(left, right) | Either expression is true |
| in(key, values...) | Value is in list |
| nin(key, values...) | Value is not in list |
| not(expression) | Negate expression |
| isNull(key) | Metadata key has null value per backend semantics |
| isNotNull(key) | Metadata key is not null per backend semantics |
| group(expression) | Group expression |

`FilterExpressionBuilder.Op` is the intermediate representation. Call `build()` to obtain a `Filter.Expression` that can be passed into `SearchRequest`.

## 5. Passing Filters into SearchRequest

`SearchRequest` bundles the parameters of a single retrieval call: `query`, `topK`, `similarityThreshold`, and `filterExpression`.

Example using a string:

~~~java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;

public class KnowledgeSearchService {

    private final VectorStore vectorStore;

    public KnowledgeSearchService(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    public List<Document> search(String query) {
        SearchRequest request = SearchRequest.builder()
                .query(query)
                .topK(5)
                .similarityThreshold(0.70)
                .filterExpression(
                        "status == 'published' && language == 'vi'")
                .build();

        return vectorStore.similaritySearch(request);
    }
}
~~~

Example using `Filter.Expression`:

~~~java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.ai.vectorstore.filter.Filter;
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;

public List<Document> searchForTenant(
        VectorStore vectorStore,
        String query,
        String authenticatedTenantId) {

    FilterExpressionBuilder b = new FilterExpressionBuilder();

    Filter.Expression filter = b.and(
            b.eq("tenantId", authenticatedTenantId),
            b.eq("status", "published")
    ).build();

    SearchRequest request = SearchRequest.builder()
            .query(query)
            .topK(10)
            .filterExpression(filter)
            .build();

    return vectorStore.similaritySearch(request);
}
~~~

In the second example, `authenticatedTenantId` must come from the security context or a server-side authentication service. Do not take an arbitrary `tenantId` from the request body and use it to define the data scope.

In Spring AI 2.1.0, `SearchRequest.Builder` has `filterExpression(String)` and `filterExpression(Filter.Expression)` overloads. If using an older version, verify the API against the exact Spring AI version in your project.

## 6. Combining Metadata Filters with topK and similarityThreshold

These three components have distinct roles:

| Component | Role |
|---|---|
| filterExpression | Restricts documents based on metadata conditions |
| topK | Limits the maximum number of requested results |
| similarityThreshold | Drops results with similarity scores below the threshold |

Example:

~~~java
SearchRequest request = SearchRequest.builder()
        .query("How to protect API keys in a production environment")
        .topK(8)
        .similarityThreshold(0.72)
        .filterExpression(
                "tenantId == 'tenant-42' && status == 'published'")
        .build();
~~~

A filter does not increase a document's similarity score. It determines the group of documents allowed to participate in retrieval based on metadata. `topK` caps the number of results, and `similarityThreshold` filters by similarity score.

How the backend applies metadata filters — before vector search, inside a native query, or in a post-processing step — depends on the adapter. This can affect performance and the final result count. Check the backend documentation and measure on real data.

## 7. Choosing Between String and Filter.Expression

Use a filter string when conditions are static, readable, and do not require concatenating dynamic values:

~~~java
SearchRequest request = SearchRequest.builder()
        .query(query)
        .filterExpression("status == 'published' && language == 'vi'")
        .build();
~~~

Use `FilterExpressionBuilder` when conditions depend on runtime data:

~~~java
FilterExpressionBuilder b = new FilterExpressionBuilder();
List<String> allowedCategories = List.of("security", "operations");

Filter.Expression filter = b.and(
        b.eq("tenantId", authenticatedTenantId),
        b.in("category", allowedCategories.toArray())
).build();
~~~

In the example, `toArray()` supplies the elements as `Object[]` for the builder's varargs overload. `FilterExpressionBuilder` avoids manual string concatenation and keeps values as Java objects. This is the right choice when values come from users or the security context.

Do not write:

~~~java
String filter = "tenantId == '" + tenantIdFromRequest + "'";
~~~

Concatenating strings from untrusted data can alter the syntax or scope of the condition. If you need to accept selections from users, validate permissions and allowed values, then pass them into the builder.

## 8. FilterExpressionTextParser

Spring AI provides `FilterExpressionTextParser` to convert a string expression into a `Filter.Expression`. Example:

~~~java
import org.springframework.ai.vectorstore.filter.Filter;
import org.springframework.ai.vectorstore.filter.FilterExpressionTextParser;

FilterExpressionTextParser parser = new FilterExpressionTextParser();

Filter.Expression expression = parser.parse(
        "country == 'VN' && isActive == true && year >= 2020");
~~~

In `SearchRequest.Builder`, the `filterExpression(String)` overload performs this parsing step internally. Use the parser directly when the application needs to parse an expression before passing it to another component, validate syntax, or normalize a configuration flow.

If the expression is invalid, the parser can throw a parsing error. Validate configured expressions at startup or return clear input errors instead of letting failures occur mid-retrieval request.

## 9. Differences Across Vector Stores

`Filter.Expression` is Spring AI's common representation. Each adapter translates it into the backend's own filter language or query structure.

| Aspect | What to check |
|---|---|
| Operators | To what extent the backend supports EQ, NE, numeric comparisons, IN, NOT IN, AND, OR |
| Metadata types | How string, number, decimal, boolean, and list are mapped |
| Null | Whether IS NULL and IS NOT NULL are supported |
| Nested metadata | Whether the backend can filter nested fields or only top-level fields |
| Execution | Whether the filter is pushed down to the server or processed at the adapter/client layer |
| Performance | Whether indexes exist for frequently filtered metadata fields |
| Limits | Expression length, number of conditions, IN list size |

An expression that parses successfully does not guarantee the backend can execute every operator in that expression. When migrating from pgvector to Redis, Qdrant, or another vector store, re-check capabilities and test the same set of conditions.

If a filter is mandatory for security but the backend does not support it, the application must reject the query or use another verified partitioning/access-control mechanism. Never silently drop the filter condition.

## 10. Security and Data Partitioning with Metadata

In an index shared across multiple tenants, every Document must carry tenant-identifying metadata right at write time. Queries must apply a tenant condition taken from the authenticated identity.

Example metadata on ingestion:

~~~java
Document document = new Document(
        content,
        Map.of(
                "tenantId", authenticatedTenantId,
                "documentId", documentId,
                "status", "published"
        )
);
~~~

Example filter on search:

~~~java
FilterExpressionBuilder b = new FilterExpressionBuilder();

Filter.Expression tenantScope = b.and(
        b.eq("tenantId", authenticatedTenantId),
        b.eq("status", "published")
).build();
~~~

Key principles:

- Attach `tenantId` from the backend, not from text or metadata self-declared by the file uploader.
- Apply the tenant filter on every retrieval path that can read the shared index.
- Do not allow clients to send arbitrary filter expressions without an authorization check.
- Do not use metadata filters as a replacement for application-layer authentication and authorization.
- Test the case where two tenants have the same `documentId` or document name.
- If the backend does not support the required filtering, separate collections/indexes per tenant or use another isolation mechanism.

Filters narrow the searchable dataset, but the application remains responsible for determining which documents a user is permitted to access.

## 11. Testing Filter Expressions

Test metadata filters against a small dataset with diverse values:

| Document | tenantId | status | year | isActive |
|---|---|---|---:|---|
| A | tenant-42 | published | 2025 | true |
| B | tenant-42 | draft | 2025 | true |
| C | tenant-99 | published | 2025 | true |
| D | tenant-42 | published | 2021 | false |

With the filter:

~~~text
tenantId == 'tenant-42'
&& status == 'published'
&& year >= 2024
&& isActive == true
~~~

Only Document A satisfies all conditions.

The test suite should cover:

1. Testing equality, inequality, and numeric comparison operators individually.
2. Testing AND, OR, NOT, and parenthesized grouping.
3. Testing IN and NOT IN with single-element and multi-element lists.
4. Testing string, number, decimal, and boolean types.
5. Testing non-existent keys and null values according to backend behavior.
6. Testing the same filter through `SearchRequest` with both string and `Filter.Expression`.
7. Testing tenant isolation and missing metadata cases.
8. Measuring filter latency on a dataset sized close to production scale.

For critical filters, verify results using native queries or the backend's admin API in the test environment. Do not rely solely on a single `similaritySearch` call because `topK` and `similarityThreshold` also affect the observed result count.

## 12. Common Mistakes

**Wrong data type.** Metadata `year` is stored as a string while the filter compares it against a number. Standardize the metadata schema and use a consistent type.

**Forgetting quotes around strings.** Text values in a filter string must be enclosed in single quotes. For runtime values, use `FilterExpressionBuilder` to avoid expression formatting bugs.

**Using OR and unintentionally widening scope.** The tenant condition must be combined with business condition groups using AND. Use parentheses to express OR groups accurately.

**Assuming every backend supports all operators.** Null checks or certain operators may not be supported by an adapter. Check capabilities and run integration tests against the real backend.

**Concatenating user input directly into filter strings.** This can cause syntax errors or alter filter conditions. Verify permissions and use the builder with validated values.

**Forgetting the filter on a retrieval path.** One service may apply a tenant filter while another searches `VectorStore` directly without conditions. Centralize `SearchRequest` construction in a shared component and test all call paths.

**Confusing metadata filters with keyword search.** Filters only inspect key-value metadata. Searching for words inside document content requires full-text search or an appropriate hybrid search mechanism.

**Ignoring performance evaluation.** Filtering on unindexed metadata fields or evaluating filters client-side can slow down queries as data grows. Monitor query plans, latency, and backend indexing capabilities.

## 13. Pre-Deployment Checklist

- [ ] Metadata schema is defined with consistent data types.
- [ ] Fields used for filtering are distinguished from fields used solely for display.
- [ ] String expressions have clear syntax and are validated before use.
- [ ] `Filter.Expression` is constructed with `FilterExpressionBuilder` when runtime values are involved.
- [ ] AND/OR conditions are grouped with parentheses or nested expressions.
- [ ] Operators used are verified to be supported by the backend.
- [ ] Semantics of null and missing keys have been tested.
- [ ] Tenant scope is obtained from the authenticated identity.
- [ ] All retrieval paths apply mandatory filters.
- [ ] Integration tests exist for metadata filters and tenant isolation.
- [ ] Performance has been measured on near-production data.

String filter syntax suits readable declarative conditions; `Filter.Expression` suits building dynamic conditions in Java. Either way, the application must maintain a consistent metadata schema, verify backend capabilities, and test retrieval scope. This is the foundation for Spring AI to combine vector search with application data rules.

## References

- [Spring AI 2.1.0 — Vector Databases and Metadata Filters](https://docs.spring.io/spring-ai/reference/api/vectordbs.html)
- [FilterExpressionBuilder API](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/vectorstore/filter/FilterExpressionBuilder.html)
- [SearchRequest.Builder API](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/vectorstore/SearchRequest.Builder.html)
