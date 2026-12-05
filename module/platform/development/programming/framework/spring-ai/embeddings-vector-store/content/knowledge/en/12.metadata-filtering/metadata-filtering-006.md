# Translating Portable Filters to Native Syntax and Identifying Integration Limitations

Spring AI provides a relatively vendor-independent way to describe metadata filters. Applications can build conditions with `Filter.Expression` or write string expressions and pass them into `SearchRequest`. When a query runs, the `VectorStore` implementation translates the portable expression into a form understood by the backend, such as PostgreSQL SQL/JSON path, Qdrant's filter object, or Pinecone's filter map.

This abstraction reduces business logic coupling to a single vector database. However, not every operator and data type is supported identically by every backend. An expression that parses successfully is not guaranteed to translate accurately or execute on every integration. When proprietary features are needed, applications can use a native client, while accepting backend coupling boundaries and enforcing query safety.

After this lesson, you will be able to:

- Describe the path from `Filter.Expression` to a `VectorStore`'s native filter.
- Write filters using `FilterExpressionBuilder` or Spring AI's text DSL.
- Map a portable condition to native syntax for PGvector, Qdrant, and Pinecone.
- Identify limitations regarding operators, data types, nulls, nested metadata, and indexes.
- Choose when to use portable filters and when a native client is needed.
- Design adapters, write compatibility tests, and protect tenant authorization filters.

## 1. Why Translate Portable Filters to Native Syntax?

A `Document`'s metadata can contain tenant, document type, status, update date, or permission groups. When searching, applications typically combine two criteria:

1. Find vectors close to the query vector according to the metric.
2. Only consider `Document`s whose metadata satisfies business conditions.

For example, a knowledge management application wants to find policies published from 2024 onward within the current tenant. The logical condition can be written as:

    tenant_id == 'tenant-42'
    AND document_type == 'policy'
    AND status == 'published'
    AND year >= 2024

Spring AI represents this condition using `Filter.Expression`. The `VectorStore` implementation receives the expression and translates it into a form suited for the backend:

~~~mermaid
flowchart TD
    A[Business condition] --> B[FilterExpressionBuilder or text DSL]
    B --> C[Filter.Expression]
    C --> D[VectorStore implementation]
    D --> E[Native filter translator]
    E --> F[PostgreSQL JSON path / SQL]
    E --> G[Qdrant filter object]
    E --> H[Pinecone filter map]
    F --> I[Similarity search with metadata filter]
    G --> I
    H --> I
~~~

The application maintains a single logical expression at the Spring AI layer. The translation depends on the specific integration. This is the primary benefit of portable filters: most business logic does not have to hand-craft SQL or JSON per backend.

## 2. Two Ways to Build Filters in Spring AI

Spring AI supports string expressions and a typed builder API. Both produce a `Filter.Expression` structure before `VectorStore` executes the query.

### 2.1. Text DSL

The text DSL has syntax close to SQL conditions:

~~~java
SearchRequest request = SearchRequest.builder()
    .query("Access approval procedure")
    .topK(10)
    .filterExpression(
        "tenant_id == 'tenant-42' && document_type == 'policy' && year >= 2024"
    )
    .build();

List<Document> results = vectorStore.similaritySearch(request);
~~~

When passing a string, `SearchRequest` uses `FilterExpressionTextParser` to parse the expression. This is Spring AI's own DSL, not full SQL and not a backend's JSON filter.

Common operator examples:

| Group | DSL operator | Example |
|---|---|---|
| Equality | ==, != | status == 'published' |
| Numeric comparison | >, >=, <, <= | year >= 2024 |
| Logical combinators | &&, AND, ||, OR | active == true && year > 2023 |
| Value sets | in, nin | category in ['security', 'platform'] |
| Negation | not | not (status == 'draft') |
| Null | is null, is not null | expires_at is null |

The set of executable operators still depends on the translator and backend. Spring AI documentation notes that `IS NULL` and `IS NOT NULL` are not yet implemented across all `VectorStore`s. Do not infer that an operator accepted by the parser is supported by every integration.

### 2.2. FilterExpressionBuilder

The builder constructs expressions in Java, reducing manual string concatenation and quote handling:

~~~java
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.filter.Filter;
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;

FilterExpressionBuilder b = new FilterExpressionBuilder();

Filter.Expression filter = b.and(
    b.eq("tenant_id", tenantId),
    b.eq("document_type", "policy"),
    b.eq("status", "published"),
    b.gte("year", 2024)
).build();

SearchRequest request = SearchRequest.builder()
    .query(question)
    .topK(10)
    .filterExpression(filter)
    .build();

List<Document> results = vectorStore.similaritySearch(request);
~~~

Common methods include `eq`, `ne`, `gt`, `gte`, `lt`, `lte`, `in`, `nin`, `and`, `or`, `not`, `isNull`, and `isNotNull`. Verify exact method names against the Javadoc of the Spring AI version in your project.

The builder is especially helpful when values come from application variables. Even so, field names must still be controlled via an allowlist; do not let users pick arbitrary metadata keys.

### 2.3. Comparing the Two Approaches

| Criterion | Text DSL | FilterExpressionBuilder |
|---|---|---|
| Readability in config | Good | Requires Java code |
| Dynamic values | Requires careful quoting | Passes values via builder methods |
| Structural validation | Checked by parser at runtime | Structure built from method calls |
| Reusability | Can store configured expressions | Can encapsulate into functions/factories |
| Backend dependency | VectorStore translator | VectorStore translator |

Neither approach eliminates backend limitations. The builder makes constructing expressions cleaner, yet it does not add operators that an integration does not support.

## 3. From Filter.Expression to Native Filters

`Filter.Expression` is a logical expression tree, not a SQL string or database JSON object. The `VectorStore` implementation traverses the expression tree and translates each component into its own syntax.

Example condition:

    tenant_id == 'tenant-42' AND year >= 2024

This can be interpreted across backends as:

| Layer | Representation |
|---|---|
| Business | Documents belonging to tenant-42 from year 2024 onward |
| Spring AI DSL | tenant_id == 'tenant-42' && year >= 2024 |
| PostgreSQL | Conditions on JSON/JSONB metadata or JSON path |
| Qdrant | Filter with `must` containing `match` and `range` conditions |
| Pinecone | Filter map with `$and`, `$eq`, and `$gte` |

The translator handles value type conversion, AND/OR combinations, and field names. If an expression cannot be represented via the native API, an integration may reject it, partially apply it, or exhibit documented custom behavior. Never assume every translator handles errors the same way.

## 4. Translation Example with PostgreSQL and PGvector

PGvector stores embeddings in a vector column; metadata typically resides in a JSON or JSONB column. Spring AI `PgVectorStore` converts portable filter expressions into PostgreSQL JSON path expressions to filter metadata.

Example using Spring AI:

~~~java
FilterExpressionBuilder b = new FilterExpressionBuilder();

Filter.Expression filter = b.and(
    b.eq("tenant_id", "tenant-42"),
    b.eq("document_type", "policy"),
    b.gte("year", 2024)
).build();

SearchRequest request = SearchRequest.builder()
    .query("Access permission management policy")
    .topK(8)
    .filterExpression(filter)
    .build();

List<Document> results = pgVectorStore.similaritySearch(request);
~~~

At the PostgreSQL layer, the semantically equivalent condition can be written with JSON operators:

~~~sql
SELECT id, content, metadata
FROM vector_store
WHERE metadata ->> 'tenant_id' = :tenant_id
  AND metadata ->> 'document_type' = :document_type
  AND (metadata ->> 'year')::integer >= :minimum_year;
~~~

This is illustrative SQL showing how metadata is accessed, not the exact SQL Spring AI always generates. Named parameter syntax depends on the JDBC access tool in use. When writing custom SQL, bind values via `PreparedStatement` or `NamedParameterJdbcTemplate`; never concatenate user input directly into SQL strings.

### Limitations to Watch For

- Metadata fields must exist with appropriate data types. If `year` is sometimes a numeric string, sometimes an object, or null, casting can fail.
- JSON path queries and JSON operators depend on column type, PostgreSQL version, and indexes.
- Spring AI's portable filters do not mean every PostgreSQL operator is available.
- If complex JSON path queries, full-text search, or relational table joins are needed, custom SQL via `JdbcTemplate` may be required.
- Custom SQL filters must preserve the same authorization conditions and rules as the `VectorStore` path.

Frequently filtered fields should be evaluated for dedicated indexing. GIN indexes or expression indexes can suit specific JSON query patterns, though they should be benchmarked against real data and query plans.

## 5. Translation Example with Qdrant

Qdrant stores metadata as a payload attached to each point. Qdrant's native filter uses condition clauses such as `must`, `should`, and `must_not`; scalar conditions can use `match` or `range`.

Spring AI condition:

~~~java
FilterExpressionBuilder b = new FilterExpressionBuilder();

Filter.Expression filter = b.and(
    b.eq("tenant_id", "tenant-42"),
    b.gte("year", 2024),
    b.in("status", "published", "approved")
).build();

SearchRequest request = SearchRequest.builder()
    .query(question)
    .topK(10)
    .filterExpression(filter)
    .build();

List<Document> results = qdrantVectorStore.similaritySearch(request);
~~~

An equivalent native Qdrant filter can express the same meaning:

~~~json
{
  "must": [
    {
      "key": "tenant_id",
      "match": {
        "value": "tenant-42"
      }
    },
    {
      "key": "year",
      "range": {
        "gte": 2024
      }
    },
    {
      "key": "status",
      "match": {
        "any": ["published", "approved"]
      }
    }
  ]
}
~~~

This is an illustrative native Qdrant structure; do not pass this JSON into `SearchRequest.filterExpression(String)`. Spring AI portable filters are translated by `QdrantVectorStore` into Qdrant's native filter.

### Limitations to Watch For

- Qdrant has its own payload types and conditions; a portable expression may map only a subset of native capabilities.
- For frequently filtered fields, consider payload indexes to reduce filtering overhead.
- Nested payloads, arrays, nulls, and specialized conditions must be checked against your Qdrant version and Spring AI translator.
- If you need Qdrant capabilities not exposed through `VectorStore`, you can obtain `QdrantClient` from the implementation's native client.

## 6. Translation Example with Pinecone

Pinecone metadata filters use a JSON-like object with operators such as `$eq`, `$ne`, `$gt`, `$gte`, `$lt`, `$lte`, `$in`, `$nin`, `$and`, and `$or`, subject to current API rules.

Spring AI condition:

~~~java
FilterExpressionBuilder b = new FilterExpressionBuilder();

Filter.Expression filter = b.and(
    b.in("author", "john", "jill"),
    b.eq("article_type", "blog"),
    b.gte("year", 2022)
).build();

SearchRequest request = SearchRequest.builder()
    .query(question)
    .topK(10)
    .filterExpression(filter)
    .build();

List<Document> results = pineconeVectorStore.similaritySearch(request);
~~~

The equivalent native Pinecone filter looks like:

~~~json
{
  "$and": [
    {
      "author": {
        "$in": ["john", "jill"]
      }
    },
    {
      "article_type": {
        "$eq": "blog"
      }
    },
    {
      "year": {
        "$gte": 2022
      }
    }
  ]
}
~~~

Spring AI `PineconeVectorStore` converts portable filter expressions into the corresponding Pinecone filter. If using Pinecone's native client directly, the application must construct the proper structure per the SDK/API and target index/namespace.

### Limitations to Watch For

- Metadata must comply with the data types and limits published by Pinecone for your current index/plan.
- Native filters support specific operators and types; do not assume arbitrary nested objects can be queried.
- Namespaces and metadata filters are two distinct partitioning mechanisms. Choose namespaces when separating storage scope; use filters for record attributes within an index/namespace.
- Filtering on fields with special cardinality or distributions can affect performance and result counts; benchmark with realistic data.

## 7. Comparing Translation Across Backends

| Need | PGvector | Qdrant | Pinecone |
|---|---|---|---|
| Scalar equality | SQL/JSON path on metadata | match condition | $eq |
| Numeric comparison | JSON path or SQL expression | range | $gt/$gte/$lt/$lte |
| AND | SQL AND or JSON path | must | $and |
| OR | SQL OR or JSON path | should with matching semantics | $or |
| Value list | IN or JSON path | match any/has id depending on type | $in |
| Null/missing field | JSON null/missing and SQL semantics | is_null/is_empty or custom condition | depends on operator and metadata schema |
| Native extension | SQL, JSONB, joins, and PostgreSQL indexes | payload filter, nested condition, and QdrantClient | native filter map and Pinecone client |

This table is a conceptual guide. For example, OR in Qdrant may involve `minimum_should` or a `must`/`should` combination; do not mechanically map every OR to `should` without verifying API semantics. Likewise, null and non-existent fields may be handled differently across backends.

## 8. Limitations of Portable Filters

Portable filters help keep logic shared, yet they must stay within the intersection of supported integrations.

### 8.1. Non-Uniform Operators

Basic comparison operators and AND/OR enjoy broader support. Operators such as `IS NULL`, `IS NOT NULL`, `NIN`, `NOT`, or complex negated expressions may not be supported on every store.

Before using an operator:

1. Check the parser for your Spring AI version.
2. Check the translator of the `VectorStore` in use.
3. Verify the backend's native API can express that condition.
4. Write an integration test against the exact server/SDK version.

If the parser accepts an expression that the backend does not support, errors may only surface at query execution time.

### 8.2. Data Types and Comparisons

A field might be stored as a string in one backend and a number in another. The condition `year >= 2024` has numeric semantics when `year` is numeric. If `year` is stored as a string, lexicographical order can differ from numeric order.

For example, comparing strings `"100"` and `"20"` does not match comparing numbers `100` and `20`. Therefore:

- Use one consistent data type per metadata key.
- Do not mix null, empty strings, and absent fields.
- Standardize timestamps to one convention, such as UTC ISO-8601 or epoch.
- Check whether the backend performs implicit casting; do not rely on unguaranteed coercion.

### 8.3. Null and Non-Existent Fields

Null, missing, and empty are not the same state. One backend may omit null fields; another may retain null inside JSON. A native filter may distinguish `is_empty` from `is_null`, whereas the portable DSL cannot fully express that distinction.

If business logic needs to distinguish them, use an explicit status field such as `has_expiration` or `expiration_state` rather than relying on differing null semantics across backends.

### 8.4. Nested Objects and Arrays

Portable filters do not necessarily support nested path access such as `source.owner.department` or complex conditions over individual array elements. A backend may support JSON paths or nested payloads, while the generic integration provides no corresponding representation.

If a field needs frequent filtering, consider flattening metadata into scalar fields like `owner_department`. That approach is generally easier to migrate and index.

### 8.5. Indexes and Performance

A syntactically valid filter is not guaranteed to perform well. Filtering on unindexed fields may scan many metadata records or increase ANN search latency. How backends combine metadata filtering with nearest-neighbor search also differs:

- Pre-filtering restricts the record set before or during nearest-neighbor search.
- Post-filtering retrieves vector candidates first, then discards records failing the condition.
- Some backends use iterative scans or candidate-set expansion strategies.

Pre-filtering and post-filtering can yield different result counts and recall when filters are highly selective. Inspect query plans, metadata indexes, and actual candidate counts.

## 9. When Should You Use Native Filters?

Prefer portable filters when conditions fall within the common operator set, when the application may switch backends, or when keeping business logic database-agnostic.

Use native filters when specific requirements cannot yet be expressed by the generic abstraction, such as:

- Complex nested payloads or JSON paths.
- Backend-specific full-text or hybrid conditions.
- Geo filters, array operators, or specialized predicates.
- Query tuning via index hints or native parameters.
- Leveraging new backend features before Spring AI integration adds support.

Spring AI `VectorStore` exposes `getNativeClient()` depending on the implementation. This method can return the underlying client to execute custom operations. Not every store exposes the same native client or the same capabilities.

### Trade-offs of Native Filters

| Benefit | Cost |
|---|---|
| Full access to backend capabilities | Code coupled to backend and SDK |
| Precise tuning for the query engine | Must maintain across server/client upgrades |
| Expressing complex predicates | Harder to migrate to another backend |
| Accessing APIs absent from VectorStore | May require custom result mapping, error handling, and observability |

Do not scatter native syntax across multiple services. Place it behind a clearly named interface or adapter, such as `TenantDocumentFilterRepository` or `NativeMetadataQueryAdapter`.

## 10. Designing Adapters for Portable and Native Filters

An application can define a Spring AI–independent business condition model, with adapters translating it into `Filter.Expression` or native requests depending on the backend.

Example factory creating portable filters:

~~~java
import org.springframework.ai.vectorstore.filter.Filter;
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;

public final class PolicyFilterFactory {

    private PolicyFilterFactory() {
    }

    public static Filter.Expression publishedPolicies(
            String tenantId,
            int minimumYear) {

        if (tenantId == null || tenantId.isBlank()) {
            throw new IllegalArgumentException("tenantId is required");
        }

        FilterExpressionBuilder b = new FilterExpressionBuilder();
        return b.and(
            b.eq("tenant_id", tenantId),
            b.eq("document_type", "policy"),
            b.eq("status", "published"),
            b.gte("year", minimumYear)
        ).build();
    }
}
~~~

Search service using the filter:

~~~java
SearchRequest request = SearchRequest.builder()
    .query(question)
    .topK(10)
    .filterExpression(
        PolicyFilterFactory.publishedPolicies(authenticatedTenantId, 2024)
    )
    .build();

List<Document> documents = vectorStore.similaritySearch(request);
~~~

`authenticatedTenantId` must come from the authenticated security context, never from an arbitrary client parameter. The factory centralizes filter rules so every query path applies identical conditions.

If a use case needs native filters, create a dedicated implementation of the application interface. Do not silently fall back to native queries when a portable filter is unsupported, as behavior may diverge across environments. Fail explicitly or route to a tested adapter.

## 11. Security When Building Filters

Metadata filters can determine which documents a user is allowed to see. In multi-tenant systems, filter bugs can leak data across customers.

Principles to maintain:

- Obtain tenant ID and access permissions from the server-side authenticated principal.
- Every `Document` must receive tenant/access metadata at ingestion.
- All similarity search and delete paths must enforce appropriate scope.
- Never concatenate filter strings from untrusted user input.
- For native SQL, use bind parameters; for native JSON filters, build objects via the SDK instead of manual JSON concatenation.
- Dynamic metadata keys must belong to an allowlist.
- When a filter cannot be translated or the backend errors, fail closed.

Do not rely on metadata filters as the sole protection layer if other endpoints access `VectorStore` or the native client directly. Test tenant isolation using data from at least two tenants and verify both search and delete operations.

## 12. Testing Compatibility Between Portable and Native Filters

A solid test suite should run against the exact backend and Spring AI integration versions your application deploys. Do not only verify that the parser builds an expression.

### Test Dataset

Create `Document`s with metadata:

| ID | tenant_id | year | status | document_type |
|---|---|---:|---|---|
| doc-1 | tenant-a | 2024 | published | policy |
| doc-2 | tenant-a | 2022 | published | policy |
| doc-3 | tenant-a | 2025 | draft | policy |
| doc-4 | tenant-b | 2025 | published | policy |
| doc-5 | tenant-a | 2025 | published | guide |

With the filter for `tenant-a`, `policy`, `published`, and `year` >= 2024, the expected result contains only `doc-1`. Run the same dataset on every backend you need to support and compare the returned IDs.

### Test Matrix

- EQ and NE with strings, numbers, and booleans.
- GT/GTE/LT/LTE with numbers and timestamps.
- AND, OR, NOT, and IN/NIN.
- Null, missing, and empty values.
- Non-existent fields or mismatched types.
- Values with quotes, Unicode characters, and long strings.
- Nested objects and arrays if used by the application.
- Tenant filters across search and delete.
- Highly selective filters combined with ANN.

If an operator is unsupported by a backend, tests must demonstrate that the integration explicitly rejects it or the application disallows using it. Never accept a situation where a filter is silently ignored and queries return results as if filtering had occurred.

### Performance Testing

Measure latency with and without metadata filters, compare indexed versus unindexed fields, and inspect pre-filter/post-filter behavior if the backend offers options. Track candidate counts and final result counts to understand how filtering affects recall.

## 13. Backend Migration Workflow

When migrating from PGvector to Qdrant or Pinecone:

1. Inventory all filter expressions currently in use.
2. Categorize expressions by operator, metadata type, and field nesting depth.
3. Identify which parts belong to the portable subset and which use native APIs.
4. Cross-check semantics for nulls, arrays, nested objects, and numeric types on the target backend.
5. Create schemas and indexes for frequently filtered fields.
6. Write native adapters for non-portable conditions.
7. Run the same test dataset on both old and new backends.
8. Compare returned IDs, tenant permissions, latency, and cost.
9. Shift traffic in a controlled manner while preserving rollback capability.

Do not merely translate syntax. Two backends can interpret the same condition differently, especially when fields are missing, values are null, or arrays have multiple elements. Verify actual results against business requirements.

## 14. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Assuming the text DSL is SQL | Using SQL syntax rejected by the parser | Use the proper Filter DSL grammar |
| Assuming every backend supports all operators | Runtime errors or restricted filters | Check the translator and write integration tests |
| Passing native JSON into `filterExpression` | Spring AI parser rejects or misinterprets it | Pass only DSL/`Filter.Expression`; use native client for native JSON |
| Mixing strings and numbers under the same metadata key | Divergent comparisons across backends | Standardize schema and data types |
| Using IS NULL without checking | Some stores cannot execute it | Verify support or model states explicitly |
| Using non-portable nested paths | Backend migration fails | Flatten fields or use a native adapter |
| Filtering on unindexed fields | Queries slow down at scale | Design metadata indexes around query patterns |
| Concatenating tenant into filter strings | Injection risk or scope bypass | Use the builder and security context |
| Scattering native filters across services | Hard to maintain and switch backends | Encapsulate in a native adapter |
| Failing to compare results across backends | Filter drift or data leaks after migration | Run contract tests and tenant isolation tests |

## Takeaways

- Spring AI provides `Filter.Expression` and a text DSL to describe metadata conditions relatively independently of the backend.
- `SearchRequest.filterExpression(String)` parses the DSL into an expression; it does not accept SQL or native JSON.
- `VectorStore` implementations translate `Filter.Expression` into the backend's native syntax.
- PGvector uses PostgreSQL JSON path mechanisms; Qdrant uses payload filters; Pinecone uses metadata filter objects.
- Not every integration supports the same operators; `IS NULL` and `IS NOT NULL` are not available across all `VectorStore`s.
- Data types, null/missing, nested objects, arrays, and indexes impact compatibility and performance.
- Use native clients when proprietary features are required, but isolate them behind adapters to contain coupling.
- Tenant filters must come from the server-side security context; never concatenate untrusted input into SQL, JSON, or DSL.
- Test the same dataset across backends to verify results, semantics, and access controls.

## References

- [Spring AI – Vector Databases and Metadata Filters](https://docs.spring.io/spring-ai/reference/api/vectordbs.html): `SearchRequest`, `Filter.Expression`, text DSL, operators, and support limits.
- [Spring AI – PGvector](https://docs.spring.io/spring-ai/reference/api/vectordbs/pgvector.html): translating portable filters to PostgreSQL JSON path expressions.
- [Spring AI – Qdrant](https://docs.spring.io/spring-ai/reference/api/vectordbs/qdrant.html): translating portable filters to native Qdrant filters and accessing `QdrantClient`.
- [Spring AI – Pinecone](https://docs.spring.io/spring-ai/reference/api/vectordbs/pinecone.html): translating portable filters to Pinecone filters.
