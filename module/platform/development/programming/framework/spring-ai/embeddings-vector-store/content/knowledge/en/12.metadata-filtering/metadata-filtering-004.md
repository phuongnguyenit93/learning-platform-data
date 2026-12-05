# Comparisons, Set Membership Checks, and Combining AND, OR, NOT Conditions

In semantic search, vectors find documents whose content is close to the query. However, many applications also need to restrict results by business rules: retrieving only published documents, the right tenant, the right document type, within a time range, or excluding disallowed statuses. These conditions are expressed using metadata filters.

Spring AI supports metadata filter expressions through `SearchRequest`'s `filterExpression` and the `Filter.Expression` type. An expression can compare values, check whether a field belongs to a set of values, and combine multiple conditions using AND, OR, and NOT. Understanding the operators and how to group conditions keeps queries clear, avoids returning wrong data, and keeps retrieval within the intended business scope.

## 1. What Problem Does Metadata Filtering Solve?

Suppose a `VectorStore` holds documents from multiple customers. A user asks: "What is the payment incident handling procedure?". Semantic search can find content-relevant documents, but the application must also ensure results belong to the right customer, status, and document type.

A document might carry metadata like this:

```java
Document document = new Document(
        "When payment-api is unresponsive, check the health check and database dependencies.",
        Map.of(
                "tenantId", "tenant-a",
                "documentType", "runbook",
                "status", "PUBLISHED",
                "priority", 2,
                "publishedYear", 2025));
```

Metadata filters allow searching within the subset of data matching structural conditions. Query and filter serve distinct roles:

| Component | Question it answers | Example |
|---|---|---|
| `query` | Which content is close to the search intent? | "How to troubleshoot payment incidents" |
| Metadata filter | Which documents are eligible to participate in search? | `tenantId == 'tenant-a' && status == 'PUBLISHED'` |

Filters do not generate embeddings and do not alter the meaning of the query. In semantic search, the vector store still uses `EmbeddingModel` to represent the query; the filter limits the set of documents the backend evaluates based on metadata.

## 2. Two Ways to Represent Filters in Spring AI

Spring AI supports two common ways to pass filter conditions into `SearchRequest`:

1. **Expression string:** pass a text-based DSL via `.filterExpression(String)`.
2. **Structured expression:** build a `Filter.Expression` with `FilterExpressionBuilder`, then pass it via `.filterExpression(Filter.Expression)`.

Example with a string:

```java
SearchRequest request = SearchRequest.builder()
        .query("Payment incident handling procedure")
        .topK(8)
        .filterExpression("tenantId == 'tenant-a' && status == 'PUBLISHED'")
        .build();
```

Example with the expression builder:

```java
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.filter.Filter;
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;

FilterExpressionBuilder b = new FilterExpressionBuilder();
Filter.Expression filter = b.and(
        b.eq("tenantId", "tenant-a"),
        b.eq("status", "PUBLISHED")
).build();

SearchRequest request = SearchRequest.builder()
        .query("Payment incident handling procedure")
        .topK(8)
        .filterExpression(filter)
        .build();
```

Expression strings are concise and readable for simple conditions. `Filter.Expression` is useful when building dynamic conditions from validated values, or when composing multiple logic branches without manual string concatenation. Confirm package and method names against the Spring AI release used in your project.

## 3. Comparison Operators

Comparison operators check a field's metadata value against a literal. Common operators include:

| Operator | Meaning | Example |
|---|---|---|
| `==` | Equal | `status == 'PUBLISHED'` |
| `!=` | Not equal | `status != 'ARCHIVED'` |
| `>` | Greater than | `priority > 2` |
| `>=` | Greater than or equal | `publishedYear >= 2024` |
| `<` | Less than | `priority < 5` |
| `<=` | Less than or equal | `publishedYear <= 2026` |

Example finding documents published from 2024 onward:

```java
SearchRequest request = SearchRequest.builder()
        .query("Customer data protection policy")
        .topK(10)
        .filterExpression("status == 'PUBLISHED' && publishedYear >= 2024")
        .build();
```

Literals must have data types matching the stored metadata:

- Strings are enclosed in single quotes, e.g. `'PUBLISHED'`.
- Numbers are written directly, e.g. `priority >= 2`.
- Booleans use `true` or `false`, e.g. `isPublic == true`.
- Field names must match the stored metadata keys exactly.

If `publishedYear` is stored as a string, comparisons may not behave numerically as intended. Store numbers using numeric types when numeric comparisons are needed. For dates, standardize the data type and format across both ingestion and filtering; date/time comparison support depends on the backend.

### Example Using FilterExpressionBuilder

```java
FilterExpressionBuilder b = new FilterExpressionBuilder();

Filter.Expression filter = b.and(
        b.eq("status", "PUBLISHED"),
        b.gte("publishedYear", 2024)
).build();
```

Common builder methods correspond to comparison operators such as `eq`, `ne`, `gt`, `gte`, `lt`, and `lte`. Verify exact method names and overloads against the Javadoc of the Spring AI version in use.

## 4. Checking Whether a Field Belongs to a Set of Values: IN

`IN` checks whether a metadata value falls within a given set of values. It is a concise way to write conditions when a field can take multiple valid values.

Example searching only documents of type `guide`, `runbook`, or `policy`:

```java
SearchRequest request = SearchRequest.builder()
        .query("How to handle production incidents")
        .topK(10)
        .filterExpression("documentType in ['guide', 'runbook', 'policy']")
        .build();
```

Without `IN`, you would need to write multiple conditions joined by OR:

```text
documentType == 'guide'
    OR documentType == 'runbook'
    OR documentType == 'policy'
```

`IN` keeps expressions short and easy to extend when the value set grows. With `FilterExpressionBuilder`, you can write:

```java
FilterExpressionBuilder b = new FilterExpressionBuilder();

Filter.Expression allowedTypes = b.in(
        "documentType",
        "guide",
        "runbook",
        "policy").build();
```

The value set should share the same data type as the metadata field. For instance, if `priority` is numeric, values in the set must be numeric; do not mix the string `'2'` with the number `2`.

## 5. Excluding a Set of Values: NIN

`NIN` (not in) checks that a metadata field does not belong to a specified set of values. It is useful when excluding certain statuses or document types from results.

Example excluding `DRAFT` and `ARCHIVED` documents:

```java
SearchRequest request = SearchRequest.builder()
        .query("Service operations procedure")
        .topK(10)
        .filterExpression("status nin ['DRAFT', 'ARCHIVED']")
        .build();
```

Equivalent in intent to negating an IN condition:

```text
NOT (status in ['DRAFT', 'ARCHIVED'])
```

The builder provides the `nin` method in supported versions:

```java
FilterExpressionBuilder b = new FilterExpressionBuilder();

Filter.Expression filter = b.nin(
        "status",
        "DRAFT",
        "ARCHIVED").build();
```

Do not assume `NIN` treats missing metadata the same as metadata holding a value different from the set elements. How missing or null fields are handled depends on the parser and backend. If data can omit fields, define an explicit policy and test that case.

## 6. Combining Conditions with AND

`AND` requires all child conditions to be true. It can be written using the keyword `AND`, lowercase `and`, or the `&&` operator in filter strings.

Example searching only documents that are published, belong to the current tenant, and have priority 2 or higher:

```java
SearchRequest request = SearchRequest.builder()
        .query("Guide to handling payment incidents")
        .topK(8)
        .filterExpression(
                "tenantId == 'tenant-a' && status == 'PUBLISHED' && priority >= 2")
        .build();
```

Results include only documents satisfying all three conditions. If any single condition is false, the document is excluded from the result set.

With the builder:

```java
FilterExpressionBuilder b = new FilterExpressionBuilder();

Filter.Expression filter = b.and(
        b.eq("tenantId", "tenant-a"),
        b.and(
                b.eq("status", "PUBLISHED"),
                b.gte("priority", 2))
).build();
```

AND is typically used to enforce mandatory constraints such as tenant, effective status, document type, or applicability period. In multi-tenant systems, the tenant condition must be added from the server-side authenticated context.

## 7. Combining Conditions with OR

`OR` requires at least one child condition to be true. You can use `OR`, `or`, or `||` in filter strings.

Example searching documents with status `PUBLISHED` or `APPROVED`:

```java
SearchRequest request = SearchRequest.builder()
        .query("Service deployment policy")
        .topK(10)
        .filterExpression("status == 'PUBLISHED' || status == 'APPROVED'")
        .build();
```

OR is useful when a workflow accepts multiple statuses or multiple document groups. However, an overly broad OR branch can expand the eligible document set more than expected.

Example combining AND and OR: search only within tenant `tenant-a`, but accept document types `guide` or `runbook`:

```text
tenantId == 'tenant-a' && (documentType == 'guide' || documentType == 'runbook')
```

Corresponding builder:

```java
FilterExpressionBuilder b = new FilterExpressionBuilder();

Filter.Expression filter = b.and(
        b.eq("tenantId", "tenant-a"),
        b.or(
                b.eq("documentType", "guide"),
                b.eq("documentType", "runbook"))
).build();
```

## 8. Negating Conditions with NOT

`NOT` inverts the logical outcome of a sub-expression. If the sub-expression is true, `NOT` returns false; if the sub-expression is false, `NOT` returns true.

Example excluding archived documents:

```text
NOT (status == 'ARCHIVED')
```

Or negating a numeric comparison:

```text
NOT (priority < 2)
```

With `FilterExpressionBuilder`, you can use `not(...)`:

```java
FilterExpressionBuilder b = new FilterExpressionBuilder();

Filter.Expression notArchived = b.not(
        b.eq("status", "ARCHIVED")).build();
```

NOT is especially helpful when excluding a compound condition, such as excluding all documents that are both temporary and expired. For long expressions, group conditions with parentheses or the builder so readers clearly see which part is being negated.

Note: negating an expression does not automatically define how null metadata or missing fields are treated. If data can omit fields, verify adapter behavior and use explicit null checks where supported.

## 9. Grouping Conditions and Logical Precedence

When combining multiple AND, OR, and NOT operations, expressions can become hard to read without clear grouping. Use parentheses to communicate intent, especially when an OR branch sits inside a broader AND condition.

Example requirements:

- Only retrieve documents belonging to `tenant-a`.
- The document must be `PUBLISHED`.
- Document type must be `guide` or `runbook`.
- The document must not have `ARCHIVED` status.

Filter string:

```text
tenantId == 'tenant-a'
    AND status == 'PUBLISHED'
    AND (documentType in ['guide', 'runbook'])
    AND NOT (status == 'ARCHIVED')
```

Builder expression:

```java
FilterExpressionBuilder b = new FilterExpressionBuilder();

Filter.Expression filter = b.and(
        b.eq("tenantId", "tenant-a"),
        b.and(
                b.in("documentType", "guide", "runbook"),
                b.not(b.eq("status", "ARCHIVED")))
).build();
```

The builder returns a structured expression; `.build()` converts that structure into a `Filter.Expression` to pass to `SearchRequest`.

Do not rely on AND/OR precedence without checking the parser grammar. Parentheses make expressions readable, reduce misunderstandings, and simplify testing. For complex dynamic expressions, `Filter.ExpressionBuilder` is generally easier to control than string concatenation.

## 10. Using Filter Expressions in SearchRequest

Filters are typically combined with query and `topK` in a `SearchRequest`:

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.ai.vectorstore.filter.Filter;
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;

public class PolicySearchService {

    private final VectorStore vectorStore;

    public PolicySearchService(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    public List<Document> search(String question, String trustedTenantId) {
        FilterExpressionBuilder b = new FilterExpressionBuilder();

        Filter.Expression allowedDocuments = b.and(
                b.eq("tenantId", trustedTenantId),
                b.and(
                        b.eq("status", "PUBLISHED"),
                        b.in("documentType", "policy", "runbook"))
        ).build();

        SearchRequest request = SearchRequest.builder()
                .query(question)
                .topK(8)
                .similarityThreshold(0.70)
                .filterExpression(allowedDocuments)
                .build();

        return vectorStore.similaritySearch(request);
    }
}
```

The example assumes `trustedTenantId` was retrieved from an authenticated security context. In complete production code, import `Filter` and `FilterExpressionBuilder` from Spring AI's filter package, validate that the query is non-empty, and confirm the adapter supports the operators used.

When `similaritySearch(request)` is invoked, the vector store embeds the query and translates the filter for the backend according to adapter capabilities. The filter is not embedded as part of the question.

## 11. Comparing Filter Strings and Filter.ExpressionBuilder

| Criterion | Filter string | `Filter.ExpressionBuilder` |
|---|---|---|
| Conciseness | Short and readable for simple conditions | More verbose due to building each expression node |
| Static conditions | Very convenient | Also suitable |
| Dynamic conditions | Error-prone with manual string concatenation | Easy to compose from validated expressions and values |
| Complex logic grouping | Requires parentheses and grammar awareness | Expresses AND/OR/NOT structure via methods |
| Type checking | Parser parses the string at runtime | Builder constructs a typed structured expression |
| Compatibility | Parser and adapter must support the syntax | Adapter must support the corresponding expression type |

Neither approach replaces verifying backend capabilities. Both forms ultimately have to be translated by the adapter into a native filter supported by the vector database.

## 12. How Should Metadata Be Prepared?

Filters can only operate on metadata stored alongside documents. Thus, the metadata schema must be designed starting at ingestion.

Example document:

```java
Document document = new Document(
        "Runbook for recovering the payment service.",
        Map.of(
                "tenantId", "tenant-a",
                "documentType", "runbook",
                "status", "PUBLISHED",
                "priority", 2,
                "publishedYear", 2025,
                "isConfidential", true));
```

Rules to maintain consistently:

- Consistent field names across all documents of the same type.
- Stable data types: numbers stay numbers, booleans stay booleans, strings stay strings.
- Enum values use a standardized vocabulary, e.g. `PUBLISHED`, `DRAFT`, `ARCHIVED`.
- Filterable fields must be stored in metadata, not merely present in the text body.
- Every chunk inherits authorization and source metadata from its parent document.
- When updating a document, update old metadata if its status or access scope changes.

A missing metadata field is not the same as a field holding `false`, `0`, or an empty string. Explicitly decide whether documents missing a field should be excluded, retained, or handled separately.

## 13. Null and Missing Fields

Some filter DSLs support `IS NULL` and `IS NOT NULL` checks, but not every vector store implements these checks. If you use them, confirm adapter/backend support before deployment.

String form on supported backends/parsers:

```text
publishedAt IS NULL
```

Or:

```text
publishedAt IS NOT NULL
```

With `FilterExpressionBuilder`, some releases provide `isNull(field)` and `isNotNull(field)`. Check the exact Javadoc and test against the real backend. Do not assume `field != 'x'` automatically includes documents lacking that field; null and missing-field handling depends on the implementation.

## 14. Safety When Constructing Dynamic Filters

Filters can affect the scope of accessible data. If an application concatenates raw client-sent strings into a filter expression, users can alter conditions unexpectedly or produce invalid expressions.

Safety principles:

1. Obtain `tenantId`, roles, and permission scopes from the server-side security context.
2. Only allow metadata fields from an application-defined allowlist.
3. Only allow operators and values appropriate for the business workflow.
4. Use `Filter.ExpressionBuilder` to construct expressions from validated values when building dynamic filters.
5. Never accept arbitrary free-form filter DSL from clients without proper parser/allowlist validation and authorization controls.
6. Always enforce authorization at the business layer; filters are an assisting query constraint, not the sole security boundary.

Example of what not to do:

```java
// Do not pass a raw client-submitted filter string directly to the vector store.
SearchRequest request = SearchRequest.builder()
        .query(question)
        .filterExpression(requestBody.filter())
        .build();
```

Instead, the service should build conditions from authenticated attributes:

```java
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.filter.Filter;
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;

FilterExpressionBuilder b = new FilterExpressionBuilder();
Filter.Expression tenantScope = b.eq("tenantId", authenticatedTenantId).build();

SearchRequest request = SearchRequest.builder()
        .query(question)
        .filterExpression(tenantScope)
        .build();
```

Here `authenticatedTenantId` must come from the principal or security context, not an arbitrary tenant value from the request body.

## 15. Support Capabilities Depend on the Vector Store

Spring AI provides a filter representation at the abstraction layer, yet not every backend supports every operation or metadata type. The adapter must translate the expression into the vector database's native syntax.

| Operator group | Example | What to check |
|---|---|---|
| String comparison | `status == 'PUBLISHED'` | String field support and matching comparison operator |
| Numeric comparison | `priority >= 2` | Metadata type must be numeric and backend must support range queries |
| Value sets | `documentType in ['guide', 'runbook']` | IN/NIN support and value types inside the set |
| Logic | `a && b`, `a || b`, `not (a)` | Support for AND/OR/NOT and expression grouping |
| Null | `publishedAt IS NULL` | Many backends do not yet fully support it |

If a backend does not support an operator, change the metadata representation or design an equivalent query supported by the backend. Never drop critical tenant or access-scope filters just to make a request succeed.

## 16. Testing Filter Expressions

Test both simple expressions and logical combinations. Create sample datasets with varied metadata to confirm which documents are kept or excluded.

A test matrix can include:

| Case | Sample data | Expected result |
|---|---|---|
| Equality | `status=PUBLISHED` | Only documents with matching status are kept |
| Inequality | `status!=ARCHIVED` | Excludes documents with ARCHIVED status per backend semantics |
| Range | `priority>=3` | Only documents with priority 3 or higher |
| IN | `type in [guide, runbook]` | Keeps the two types in the set |
| NIN | `type nin [draft, temp]` | Excludes types in the set |
| AND | `tenant=a AND status=PUBLISHED` | Both conditions must hold |
| OR | `status=PUBLISHED OR status=APPROVED` | At least one condition holds |
| NOT | `NOT status=ARCHIVED` | Negates the grouped condition |
| AND + OR | `tenant=a AND (type=guide OR type=runbook)` | Keeps only those two types within the selected tenant |
| Null/missing | Field present, null, or absent | Behavior matches adapter support |

Do not just test that the parser accepts an expression. Integration tests must verify actual results from the vector store, since backends may differ in support. Test both cases where filters return empty results and cases where multiple documents satisfy the conditions.

## 17. Common Mistakes

- **Accidentally using `=` instead of `==`:** filter grammar typically requires valid comparison operator syntax.
- **Forgetting quotes around strings:** string literals are not parsed as intended without quotes.
- **Comparing mismatched types:** storing year as a string while filtering as a number.
- **Using IN with wrong value types:** numeric field paired with a list containing strings.
- **Combining AND/OR without parentheses:** expression gets interpreted differently from business intent.
- **Using NOT on fields that may be missing:** confusion between negation and null/missing-field semantics.
- **Assuming every backend supports all operators:** adapters may not implement IN, NIN, NOT, or null checks identically.
- **Concatenating filters from untrusted input:** can alter query scope.
- **Failing to store metadata at ingestion:** filters reference non-existent or inconsistent fields.
- **Treating filters as the sole authorization layer:** skipping permission checks in the application layer.

## 18. Workflow for Building Filters in an Application

1. Identify the metadata fields needed for filtering and each field's data type.
2. Standardize metadata right in the ingestion pipeline.
3. Identify mandatory conditions such as tenant, status, and access scope.
4. Choose comparisons, IN/NIN, and AND/OR/NOT logic matching business requirements.
5. Use filter strings for simple static expressions; use `Filter.ExpressionBuilder` for dynamic or complex expressions.
6. Group conditions explicitly and do not rely on implicit precedence.
7. Verify operators supported by the adapter/backend.
8. Test with complete metadata, missing fields, and boundary values.
9. Construct security filters from the security context and verify permissions in the business layer.

Metadata filters combine semantic search with exact business conditions. In Spring AI, you can use comparison operators, `IN`, `NIN`, and combine conditions with AND, OR, NOT through string expressions or `Filter.ExpressionBuilder`. With consistent metadata design, clear expression grouping, and testing per vector store implementation, applications can narrow results to the right scope, reduce noise, and protect data by tenant and access rights.

## References

- [Spring AI 1.0 – Vector Databases and Metadata Filters](https://docs.spring.io/spring-ai/reference/1.0/api/vectordbs.html)
- [Spring AI – Vector Databases](https://docs.spring.io/spring-ai/reference/api/vectordbs.html)
- [Spring AI Filter API](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/vectorstore/filter/Filter.html)
