# Metadata Filtering with String Expressions or Filter.Expression

In a Retrieval-Augmented Generation (RAG) application, vector search finds content passages semantically close to the question. However, semantic closeness does not determine whether the user is permitted to read a document or whether the document is still in effect. A question may match another tenant's document, confidential data, or a superseded version. Therefore, retrieval must combine vector search with metadata filter conditions.

Spring AI supports expressing filter conditions via a string expression or via a structured `Filter.Expression`. Both represent the same idea: selecting `Document` entries that satisfy metadata conditions before returning retrieval results. Knowing how to choose and combine both forms helps applications write readable filters, keep data types accurate, and enforce access policies consistently.

## 1. What Problem Do Metadata Filters Solve?

A vector store typically stores vectors, content or content references, and metadata for each `Document`. Metadata consists of attributes describing a chunk or document, for example:

| Metadata | Example | Filtering Purpose |
|---|---|---|
| `tenantId` | `tenant-a` | Data isolation across organizations |
| `status` | `PUBLISHED` | Retrieve only published documents |
| `classification` | `INTERNAL` | Restrict by data classification level |
| `language` | `vi` | Restrict content language |
| `documentType` | `POLICY` | Select the appropriate document type |
| `sourceVersion` | `v5` | Retrieve only the active version |
| `effectiveAt` | timestamp | Filter documents by effective timeframe |
| `departmentId` | `dept-12` | Restrict department scope |

For instance, a vector repository holds HR policies, technical guides, and multi-tenant documents. A question like “What is the leave policy?” may be close to many passages. Filters can restrict search to the current tenant, fetch only published documents, and stay within the user's permitted reading scope.

Without metadata filtering, vector search may return a high-similarity passage with the wrong tenant, wrong status, or unauthorized scope. Filtering after results are returned to the application can also leak content via logs, caches, traces, or intermediate steps. For security conditions, filters must be enforced at the retrieval layer before content enters the prompt.

## 2. Where Filters Fit in Spring AI

In Spring AI, `SearchRequest` describes search parameters such as the question, result count, similarity threshold, and filter expression. `VectorStore` receives that request and performs retrieval according to the adapter's capabilities.

Basic flow:

```mermaid
flowchart TD
    A[User question] --> B[Authenticate identity]
    B --> C[Determine tenant and permission scope]
    C --> D[Create SearchRequest]
    D --> E[Vector search with metadata filter]
    F[(Vector store)] --> E
    E --> G[Filtered Documents]
    G --> H[Select context and attach citations]
    H --> I[LLM generates answer]
```

A filter constrains the dataset being searched. It is typically executed at the vector store or search backend connected through the adapter. Execution mechanics, supported data types, operators, and how filtering interacts with vector search depend on the specific vector store.

## 3. String Filter Expressions

A string filter expression describes conditions using a concise syntax. Example:

```java
SearchRequest request = SearchRequest.builder()
    .query(question)
    .topK(8)
    .filterExpression("tenantId == 'tenant-a' && status == 'PUBLISHED'")
    .build();

List<Document> matches = vectorStore.similaritySearch(request);
```

This expression requires results belonging to `tenant-a` with status `PUBLISHED`. Common operators in Spring AI's filter syntax include:

| Operator | Meaning | Example |
|---|---|---|
| `==` | Equal | `status == 'PUBLISHED'` |
| `!=` | Not equal | `status != 'ARCHIVED'` |
| `>` | Greater than | `priority > 2` |
| `>=` | Greater than or equal | `revision >= 3` |
| `<` | Less than | `score < 0.8` |
| `<=` | Less than or equal | `year <= 2026` |
| `&&` | AND, both conditions true | `status == 'PUBLISHED' && language == 'vi'` |
| `||` | OR, at least one condition true | `language == 'vi' || language == 'en'` |
| `!` | NOT, negates condition | `!(status == 'ARCHIVED')` |

Parentheses can group conditions. Example:

```text
tenantId == 'tenant-a' && status == 'PUBLISHED' &&
(language == 'vi' || language == 'en')
```

Read the expression in order: the document must belong to the current tenant, be published, and have Vietnamese or English language. Parentheses prevent misinterpretation when combining `&&` and `||`.

### When Are String Expressions Suitable?

Strings work well when conditions are static, short, and defined in configuration or source code. They are easy to read in examples, test configs, and simple queries. However, when values come from users or are dynamically assembled from multiple policies, direct string concatenation easily introduces syntax errors and risks filter injection.

Never concatenate untrusted input directly into an expression:

```java
// Avoid: userInput can alter the expression structure.
String filter = "tenantId == '" + userInput + "'";
```

If dynamic string construction is unavoidable, use supported literal escaping mechanisms and validate types/values against a schema. When filters depend on tenant, roles, or user permissions, prefer structured expressions built from server-verified values.

## 4. Using Filter.Expression

`Filter.Expression` represents conditions structurally rather than as raw text. Spring AI's `FilterExpressionBuilder` helps build expressions with strongly typed methods.

Example using tenant and document status obtained from an authenticated context:

```java
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.filter.Filter;
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;

Filter.Expression accessFilter = new FilterExpressionBuilder()
    .eq("tenantId", authenticatedUser.tenantId())
    .and()
    .eq("status", "PUBLISHED")
    .build();

SearchRequest request = SearchRequest.builder()
    .query(question)
    .topK(8)
    .filterExpression(accessFilter)
    .build();

List<Document> matches = vectorStore.similaritySearch(request);
```

In this example, `authenticatedUser.tenantId()` must be obtained from the verified identity or a trusted policy service. Never take an arbitrary tenant ID from the request and use it as an authorization condition. Filters are constructed from controlled fields and values before being sent to `VectorStore`.

### Combining Multiple Conditions

You can chain conditions to express clear retrieval rules. For instance, retrieving only published documents belonging to the current tenant and in a supported active state:

```java
Filter.Expression expression = new FilterExpressionBuilder()
    .eq("tenantId", userContext.tenantId())
    .and()
    .eq("status", "PUBLISHED")
    .and()
    .eq("isActive", true)
    .build();
```

This snippet illustrates the DSL commonly used in Spring AI 1.x. Verify builder signatures and adapter support in your project's version, as APIs and filter support levels can change across release trains. If an operator or value type is unsupported by the vector store, the adapter may reject the query or convert it with custom rules.

### Grouped OR Conditions

Suppose a user may read documents from their own department or documents shared publicly internally. The logical condition is:

```text
tenantId == 'tenant-a' &&
(departmentId == 'dept-12' || visibility == 'INTERNAL_SHARED')
```

With `Filter.Expression`, you can build AND/OR branches using your version's builder API. When illustrating logic before translating into DSL calls, the string expression above clearly shows grouping. Crucially, the tenant condition must stay outside the OR group. Placing `tenantId` inside an OR branch incorrectly could accidentally grant access to another tenant's documents. Write integration tests for the constructed expression rather than relying solely on successful parsing.

## 5. Comparing the Two Representations

| Criterion | String Expression | `Filter.Expression` |
|---|---|---|
| Authoring style | A grammar-based string | Expression tree built via API |
| Readability | Concise for short conditions | Clear structure for complex conditions |
| Dynamic values | Requires careful escaping and validation | Passes typed values directly |
| Syntax safety | Errors often caught at runtime parsing | Builder prevents several string-concatenation bugs |
| Reusability | Can use templates, but tempts string concatenation | Easy to write helpers and compose expressions |
| Best fit | Static, simple filters | Tenant, role, permission, and business-rule filters |

Neither representation alters execution principles. Both ultimately describe a filter condition for `VectorStore` to apply. `Filter.Expression` does not authenticate users on its own and does not replace an authorization service; it simply expresses the conditions decided by the application.

## 6. Combining Filters with Access Policies

In multi-tenant RAG, security filters must be created server-side. A request may carry user-requested search preferences, such as language or document type. Those choices must be combined with mandatory system constraints.

For example, the user chooses to search Vietnamese documents of type `POLICY`. The server must still enforce tenant, publication status, and permission scope:

```java
Filter.Expression combinedFilter = new FilterExpressionBuilder()
    .eq("tenantId", userContext.tenantId())
    .and()
    .eq("status", "PUBLISHED")
    .and()
    .eq("accessScope", "EMPLOYEE")
    .and()
    .eq("language", validatedLanguage)
    .and()
    .eq("documentType", validatedDocumentType)
    .build();

SearchRequest request = SearchRequest.builder()
    .query(question)
    .topK(10)
    .filterExpression(combinedFilter)
    .build();
```

This illustrates merging mandatory constraints with validated user preferences. In systems with per-role or per-document ACLs, `accessScope == 'EMPLOYEE'` may not suffice; actual permissions must be translated into filter conditions compatible with the schema and backend capabilities. If permissions are too complex to express in metadata filters, use a controlled retrieval layer and verify permissions before content enters the prompt.

### Fail-Closed Rule

If tenant, role, or permission scope cannot be determined, the query must be rejected or return an empty set per policy. Never drop the filter and run a broad search to “try answering anyway.” Likewise, if a document is missing required permission metadata, never assume by default that access is granted.

Do not allow clients to submit a full filter expression and forward it verbatim to the vector store. Users could try removing the tenant clause, using `OR` to widen scope, or probing internal metadata fields. Accept business-level options, validate them, and let the server assemble the final expression.

## 7. Data Types and Metadata Conventions

Filters are reliable only when metadata types are stored consistently. For example:

- `tenantId`, `status`, and `language` are typically strings.
- `isActive` should be a boolean; do not mix `true`, `"true"`, and `1`.
- `priority`, `revision`, and `pageNumber` should be numeric if range comparisons are needed.
- Effective timestamps should follow one consistent convention, such as numeric epoch milliseconds or normalized ISO-8601 if the backend supports desired string ordering.
- Multi-valued attributes such as allowed group lists must be stored in a format supported for filtering by the adapter.

Never compare dates formatted as arbitrary strings like `dd/MM/yyyy`, since lexicographical order does not match chronological order. If using numeric timestamps, keep units consistent between ingestion and query time.

Metadata field names are part of the data contract. `tenantId` and `tenant_id` are two distinct keys; letter casing can also matter. Define a shared metadata schema across ingestion and retrieval, validate required fields before writing vectors, and plan backfills whenever renaming or retyping fields.

## 8. Filtering by Time and Document Version

A document may have been superseded while old vectors still exist. Filtering only by `sourceId` can return multiple versions simultaneously. Store status and effective timestamps so only the active version is retrieved.

If time-based filtering is needed, store `effectiveAt` and `expiresAt` as epoch milliseconds and use numeric comparisons such as `effectiveAt <= now` and `expiresAt > now`, provided the adapter supports those types and operators. When records have optional expiration values, check how the backend handles null fields. In many systems, a simpler pattern is updating `status` or `isCurrent` during publishing and filtering on that status. Never assume every vector store evaluates null comparisons identically.

When a new version is published, invalidate or delete old version vectors per policy. Version filtering is an extra safeguard, not a replacement for source data lifecycle updates and deletions.

## 9. Vector Store Adapter Support

Spring AI provides a unified abstraction, yet does not guarantee every vector store supports every expression with identical semantics. Adapters can differ in:

- Supported operator sets.
- Filterable metadata types.
- Handling of arrays, nulls, timestamps, and nested values.
- String escaping rules and case sensitivity.
- How metadata filters integrate with approximate nearest neighbor search.
- Secondary metadata indexing support and performance under low-selectivity filters.

Therefore, review the adapter documentation and run integration tests against the actual deployed vector store. An expression may be valid in the abstraction yet unsupported by the backend or translated with caveats.

In particular, benchmark performance across filters of varying selectivity. A tenant filter may eliminate most records and speed up search; a filter like `status == 'PUBLISHED'` may match almost every record and yield less speedup. Metadata indexes, partitions, or per-tenant collections may be needed at scale depending on the backend.

## 10. Testing Filters

Test both expression logic and real adapter behavior. A sample dataset might include:

| Document | tenantId | status | language | classification |
|---|---|---|---|---|
| D1 | `tenant-a` | `PUBLISHED` | `vi` | `INTERNAL` |
| D2 | `tenant-a` | `DRAFT` | `vi` | `INTERNAL` |
| D3 | `tenant-b` | `PUBLISHED` | `vi` | `INTERNAL` |
| D4 | `tenant-a` | `PUBLISHED` | `en` | `PUBLIC` |

For a query by a user in `tenant-a`, tenant and published-status filters must never return D2 or D3. If a language condition `vi` is added, D4 must not appear either.

Test cases to cover:

1. Parenthesized AND and OR produce the exact expected subset.
2. Strings with quotes or special characters cannot alter filter structure.
3. Numeric values compare numerically rather than lexicographically.
4. Missing or null metadata follows defined policy.
5. Users lacking a valid tenant or role are rejected.
6. Filters prevent cross-tenant access even if users alter query parameters.
7. The adapter handles all operators and metadata types used by the application.
8. Filters combined with `topK` and similarity threshold yield expected results and latency.
9. Updating document status or version prevents stale results from being retrieved.

Do not merely assert that the query throws no exception. Verify the returned `Document.id` list and metadata match the exact expected set, especially for security tests.

## 11. Common Issues and How to Fix Them

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Zero results even though unfiltered vector search returns matches | Wrong metadata key, mismatched type, or overly strict conditions | Inspect stored metadata and relax business conditions carefully |
| Filter string parsing fails | Wrong operator, quotes, or parentheses | Verify grammar and use `Filter.Expression` for dynamic conditions |
| Results contain another tenant's documents | Missing permission filter or misgrouped OR clause | Build mandatory access filters server-side and test isolation |
| Numeric comparison gives wrong results | Metadata stored numbers as strings | Standardize types at ingestion and backfill old records |
| Adapter rejects an operator | Backend lacks support for that operator/type | Check adapter capabilities and switch representation |
| Slow filters at large data scale | Unindexed metadata or low-selectivity conditions | Measure query plans/backend metrics; optimize indexes or partitions |
| Old data still appears | Old chunks undeleted or status metadata stale | Fix index lifecycle and update/delete vectors by version |
| Users widen search scope themselves | Client allowed to submit arbitrary filters | Accept business options and construct the final expression server-side |

## 12. Adoption Workflow in a Spring AI Application

1. Define the metadata schema at ingestion: keys, data types, valid values, and required fields.
2. Classify which fields serve search, access control, and citations.
3. Obtain tenant, roles, and permissions from the authenticated identity or policy service.
4. Convert user search options into validated values.
5. Build mandatory server-side access filters, then combine them with business conditions.
6. Use string expressions for simple static conditions; use `Filter.Expression` for dynamic, typed, and logically grouped expressions.
7. Pass the filter into `SearchRequest` and call `VectorStore.similaritySearch`.
8. Inspect results, preserve source metadata for citations, and keep out-of-scope documents out of the prompt.
9. Run integration tests against the real vector store, including cross-tenant isolation and data-type tests.
10. Monitor latency, post-filter result counts, parse errors, and rejected queries.

String expressions make fixed conditions quick to write. `Filter.Expression` builds dynamic filters from typed data and expresses logical groupings more cleanly. Whichever form you use, the application must still construct authorization rules from trusted sources, verify vector store adapter capabilities, and confirm that only authorized `Document` entries enter the RAG context.
