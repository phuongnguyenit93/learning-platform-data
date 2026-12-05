# Building Filters with FilterExpressionBuilder

When multiple types of documents reside in a single vector index, similarity queries can return passages that are close in meaning yet fall outside the scope the user needs. For example, a question about HR policies might match an expired document, another tenant's document, or an internal draft. Metadata filters restrict the document set based on attributes stored at ingestion time before the application consumes the results.

Spring AI provides `FilterExpressionBuilder` to construct filter expressions via a Java DSL. Instead of manually concatenating expression strings, the application can combine comparison, set, and logical conditions into a `Filter.Expression`, then pass it into `SearchRequest` or `VectorStore` delete operations. Within **SPRING_AI_EMBEDDINGS_VECTOR_STORE**, this builder is the standard way to express structured filter conditions; actual execution of individual operators still depends on the underlying vector store backend.

## 1. What Problem Does Metadata Filtering Solve?

Each `Document` can carry metadata such as `tenantId`, `department`, `status`, `documentType`, `sourceId`, `publishedAt`, or `visibility`. When writing documents into `VectorStore`, these fields are stored alongside the content and vector according to backend capabilities.

For example, a shared index might contain:

| ID | Content | Metadata |
|---|---|---|
| `hr-001` | Leave request procedure | `department=hr`, `status=PUBLISHED`, `tenantId=acme` |
| `hr-002` | Draft leave policy | `department=hr`, `status=DRAFT`, `tenantId=acme` |
| `it-001` | Server configuration guide | `department=it`, `status=PUBLISHED`, `tenantId=acme` |
| `hr-003` | Another organization's leave procedure | `department=hr`, `status=PUBLISHED`, `tenantId=globex` |

If you search purely by vector, all four documents may be close to the question "How do I request leave?". If the application only wants published HR department documents belonging to the current tenant, similarity search must be combined with the corresponding filter.

Metadata filters do not generate new embeddings and do not alter document content. They add selection criteria based on stored metadata. Therefore, any field you want to filter on must be included in metadata from the ingestion step with consistent naming and data types.

## 2. What Is FilterExpressionBuilder?

`FilterExpressionBuilder` belongs to the `org.springframework.ai.vectorstore.filter` package. It is a DSL builder for creating `Filter.Expression`, which represents a metadata condition or structured combination of conditions.

Simplest example:

```java
import org.springframework.ai.vectorstore.filter.Filter;
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;

FilterExpressionBuilder b = new FilterExpressionBuilder();

Filter.Expression expression = b.eq("country", "VN").build();
```

The expression above is equivalent to `country == 'VN'`. `eq` creates an equality condition; `build()` turns the DSL node into a `Filter.Expression` to pass into APIs that accept a filter.

The builder does not query the database directly and does not validate whether the metadata exists in the index. It builds a common representation so that the `VectorStore` integration can translate it into syntax the backend understands. Key names remain strings, so the application must manage its metadata schema and avoid field name typos.

## 3. Comparison Operators

The builder provides common comparison operators:

| Method | Meaning | Example |
|---|---|---|
| `eq(key, value)` | Equal | `b.eq("status", "PUBLISHED")` |
| `ne(key, value)` | Not equal | `b.ne("status", "DELETED")` |
| `gt(key, value)` | Greater than | `b.gt("priority", 3)` |
| `gte(key, value)` | Greater than or equal | `b.gte("publishedYear", 2024)` |
| `lt(key, value)` | Less than | `b.lt("expiresAtEpoch", 1893456000L)` |
| `lte(key, value)` | Less than or equal | `b.lte("priority", 5)` |

Example filtering for documents published from 2024 onward:

```java
FilterExpressionBuilder b = new FilterExpressionBuilder();

Filter.Expression expression = b.and(
    b.eq("status", "PUBLISHED"),
    b.gte("publishedYear", 2024)
).build();
```

The type of the passed value must be compatible with the stored metadata type. If `publishedYear` is stored as an integer, compare it against a numeric value; do not convert it to a string just for readability. If storing timestamps as epoch values, use the same unit and numeric type in both ingestion and filtering.

## 4. Combining AND and OR Conditions

`and(left, right)` requires both branches to be true. `or(left, right)` requires at least one branch to be true. Multiple conditions can be nested to express business rules.

Example: find documents belonging to the current tenant, published, and belonging to either the HR or legal department:

```java
FilterExpressionBuilder b = new FilterExpressionBuilder();

Filter.Expression expression = b.and(
    b.eq("tenantId", tenantId),
    b.and(
        b.eq("status", "PUBLISHED"),
        b.or(
            b.eq("department", "hr"),
            b.eq("department", "legal")
        )
    )
).build();
```

Logically, the condition is equivalent to:

```text
tenantId == current tenantId
AND status == 'PUBLISHED'
AND (department == 'hr' OR department == 'legal')
```

Group conditions by business meaning and use `group(...)` when you want to make explicit that a logical branch must be evaluated together. Do not rely on operator precedence without reviewing the resulting expression structure.

## 5. Grouping Expressions and Negation

`group(expression)` creates a logical group; `not(expression)` negates a sub-expression. These two methods are useful when expressions contain multiple branches.

Example: documents belonging to the current tenant that are either public or owned by the user themselves, while excluding revoked documents:

```java
FilterExpressionBuilder b = new FilterExpressionBuilder();

Filter.Expression visibility = b.or(
    b.eq("visibility", "PUBLIC"),
    b.eq("ownerId", userId)
);

Filter.Expression expression = b.and(
    b.eq("tenantId", tenantId),
    b.and(
        b.group(visibility),
        b.not(b.eq("status", "REVOKED"))
    )
).build();
```

The expression clearly communicates tenant scope, visibility rules, and excluded statuses. However, a filter is only one retrieval condition layer. For sensitive documents, the application must still authenticate the principal and check permissions server-side before placing content into a prompt or returning it to the client.

## 6. List Filtering with IN and NIN

When a field can accept multiple valid values, `in` and `nin` avoid building multiple OR or AND branches.

Example retrieving only documents belonging to one of three departments:

```java
FilterExpressionBuilder b = new FilterExpressionBuilder();

Filter.Expression expression = b.in(
    "department",
    "hr",
    "legal",
    "finance"
).build();
```

`in(key, values...)` selects documents whose metadata value is in the given set. `nin(key, values...)` selects documents whose value is not in that set.

Example excluding disallowed statuses from display:

```java
Filter.Expression expression = b.nin(
    "status",
    "DRAFT",
    "REVOKED",
    "DELETED"
).build();
```

If the value list is empty, define its business meaning explicitly before creating a filter. Do not assume an empty list means "unrestricted", as that can accidentally widen the query scope. Validate inputs and reject or handle empty cases explicitly.

## 7. Checking for Null Values

The builder has `isNull(key)` and `isNotNull(key)` to construct conditions checking whether a field is null or non-null:

```java
FilterExpressionBuilder b = new FilterExpressionBuilder();

Filter.Expression missingExpiry = b.isNull("expiresAt").build();
Filter.Expression hasOwner = b.isNotNull("ownerId").build();
```

Not every vector store supports `IS NULL` and `IS NOT NULL`. Spring AI documentation also notes that these two operators are not yet implemented across all backends. Before using them, confirm that your specific integration supports them; otherwise, design metadata with explicit status values such as `hasExpiry=true/false` or normalize data in a way the backend can filter.

Additionally, distinguish between a non-existent field and a field with a `null` value. Backends may handle these two cases differently. If the application requires exact filtering, define a clear metadata schema and record default values during ingestion.

## 8. Passing Filter.Expression into SearchRequest

After creating an expression, pass it into `SearchRequest.builder().filterExpression(...)`. Example service searching published documents in the current tenant:

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.ai.vectorstore.filter.Filter;
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;
import org.springframework.stereotype.Service;

@Service
public class KnowledgeSearchService {

    private final VectorStore vectorStore;

    public KnowledgeSearchService(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    public List<Document> searchPublished(
            String question,
            String authenticatedTenantId) {

        FilterExpressionBuilder b = new FilterExpressionBuilder();
        Filter.Expression filter = b.and(
            b.eq("tenantId", authenticatedTenantId),
            b.eq("status", "PUBLISHED")
        ).build();

        SearchRequest request = SearchRequest.builder()
            .query(question)
            .topK(5)
            .filterExpression(filter)
            .build();

        return vectorStore.similaritySearch(request);
    }
}
```

Here, `authenticatedTenantId` must come from the principal or a server-authenticated context. Do not take a tenant ID directly from a query parameter and use it as an authorization condition. `FilterExpressionBuilder` helps express filters cleanly; it does not authenticate users or automatically attach tenant metadata to documents.

## 9. Using the Same Expression for Delete Operations

`VectorStore` also supports deleting documents by `Filter.Expression` if the backend implementation provides that capability. Example deleting documents belonging to a source within a specific tenant:

```java
FilterExpressionBuilder b = new FilterExpressionBuilder();

Filter.Expression deleteFilter = b.and(
    b.eq("tenantId", tenantId),
    b.eq("sourceId", sourceId)
).build();

vectorStore.delete(deleteFilter);
```

This is a data-modifying operation. Construct conditions from verified source and tenant IDs, constrain scope with mandatory fields, and test on staging data before running against a live index. Never use a client-submitted filter directly for delete operations.

Filter-based deletion capabilities vary across backends. Some backends execute filter-delete server-side; others may have to list records and filter client-side. On large indexes, cost and execution time can differ substantially. Check the implementation documentation before using it in large-scale cleanup jobs.

## 10. FilterExpressionBuilder vs. Filter Strings

Spring AI also allows passing filter expressions as SQL-like strings, for example:

```java
SearchRequest request = SearchRequest.builder()
    .query("Leave request procedure")
    .topK(5)
    .filterExpression("tenantId == 'acme' && status == 'PUBLISHED'")
    .build();
```

Both representations share the same goal but differ in how they are constructed:

| Approach | Characteristics | When appropriate |
|---|---|---|
| `FilterExpressionBuilder` | Builds an expression tree via Java methods and typed values | Conditions are built from application logic or individual branches need reuse |
| Filter string | Writes a SQL-like expression as text for the parser to convert into an expression | Short, fixed filters that are readable in examples or configuration |

The builder avoids manual string concatenation and reduces quoting errors when values contain special characters. Still, keys remain strings and the backend can still reject unsupported operators or data types. Do not treat the builder as an access control mechanism or a complete input validation layer.

## 11. Portability and Backend Differences

`Filter.Expression` is a common expression model so Spring AI can translate it into each vector store's native filter syntax. Actual support still depends on the integration:

| Feature group | Examples | What to verify |
|---|---|---|
| Comparison | `eq`, `ne`, `gt`, `gte`, `lt`, `lte` | Metadata types being compared and casting rules |
| Logic | `and`, `or`, `not`, `group` | Expression grouping and precedence rules |
| Sets | `in`, `nin` | Array/list support and element count limits |
| Null | `isNull`, `isNotNull` | Whether the backend implements them |
| Filter-based deletion | `vectorStore.delete(expression)` | Server-side vs. client-side; cost on large indexes |
| Data types | String, number, boolean, date-like value | Which types are stored and supported by native filters |

For example, Spring AI documentation for Pinecone shows portable expressions being converted to Pinecone native filters. S3 Vector Store documentation also illustrates converting expressions to AWS SDK filter structures; notably, filter-delete on S3 Vectors may list vectors and evaluate the filter client-side because the service lacks a server-side filter-delete API. This shows that the same DSL does not guarantee identical cost or performance across every backend.

Therefore, stick to the common set of operators supported by your target backend, write integration tests for critical conditions, and document which filters are mandatory in the application.

## 12. Security Rules When Building Dynamic Filters

Filters often contain tenant IDs, user IDs, departments, or document statuses. These values can directly affect the scope of returned data. Rules to apply:

1. **Source permissions from the server:** tenant, roles, and user ID must come from the authenticated principal or a trusted authorization system.
2. **Allowlist key names:** do not let clients supply arbitrary metadata key names to query internal fields.
3. **Validate value types:** numbers must be numbers, booleans must be booleans, and lists must stay within reasonable bounds.
4. **Never concatenate arbitrary strings:** use the builder to express conditions instead of interpolating input directly into filter text.
5. **Preserve mandatory conditions:** tenant/ACL filters must always be combined with user-selected search conditions; never let clients override or drop them.
6. **Check permissions before the LLM:** do not feed unauthorized chunks into a prompt and merely hide them in the UI.

For example, a user may choose a `department` from an allowed list of departments; the server maps that choice to a fixed key and combines it with the tenant ID from the principal. If the user lacks permission to choose a department, the server ignores the client parameter and uses the scope granted in the authorization context.

## 13. Testing Filter Expressions

Test both expression construction and how the backend executes it. A basic test suite can include:

1. Create documents with differing metadata for tenant, status, department, and publication year.
2. Write them into a test vector store.
3. Build a filter using `eq` and verify only documents matching the key/value are returned.
4. Test `and` and `or` with combinations that clearly distinguish the results.
5. Test `gt/gte/lt/lte` on numeric fields, not numeric strings.
6. Test `in/nin` with multi-value lists and empty lists.
7. Test `isNull/isNotNull` only when the chosen backend explicitly documents support.
8. Test tenant isolation: querying with a tenant A principal must not return tenant B documents.
9. If using filter-delete, verify only the target records are deleted and measure the actual cost.

When testing `or` nested inside `and`, choose test data such that missing parentheses would produce a different result. This catches grouping or backend expression translation bugs.

## 14. Conclusion

`FilterExpressionBuilder` is Spring AI's DSL for constructing `Filter.Expression` from structured metadata conditions. The builder supports comparisons, logical combinations, grouping, negation, set membership, and null checks; expressions can be passed into `SearchRequest` or `VectorStore` delete operations when supported by the backend. Keep metadata types consistent, obtain tenant and permissions from the server, verify which operators the backend actually implements, and evaluate both correctness and filter cost. That way, metadata filtering narrows similarity search results to the proper scope while maintaining portability at the Spring AI API level.

## Official References

- [Spring AI Vector Databases — Metadata Filters](https://docs.spring.io/spring-ai/reference/api/vectordbs.html)
- [Spring AI FilterExpressionBuilder API](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/vectorstore/filter/FilterExpressionBuilder.html)
- [Spring AI Filter API](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/vectorstore/filter/Filter.html)
- [Spring AI Pinecone — Metadata Filtering](https://docs.spring.io/spring-ai/reference/api/vectordbs/pinecone.html)
- [Spring AI S3 Vector Store — Metadata Filtering and Filter-based Deletion](https://docs.spring.io/spring-ai/reference/api/vectordbs/s3-vector-store.html)
