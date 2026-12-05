# Keeping Metadata Data Types Compatible with Backend Filters

In a Retrieval-Augmented Generation (RAG) application, metadata describes documents and restricts retrieval scope. For example, a chunk can carry information about tenant, document type, version, language, publication status, or effective time. When a user asks a question, the application combines semantic search with metadata filter conditions to retrieve the exact passages that are permitted and relevant to the request.

In **SPRING_AI_RAG**, Spring AI provides the `Document` model with text content and key-value metadata, along with the `VectorStore` abstraction to store and retrieve documents. However, Java data types in metadata must be compatible with how the vector store backend stores and evaluates filters. A value might be represented as a string in Java yet need to be compared as a number or boolean in the backend. If data types are inconsistent, filters may fail to match, range comparisons may produce wrong results, or queries may be rejected by the backend.

## 1. How Does Metadata Participate in the RAG Process?

Metadata is descriptive data accompanying content. Chunk content answers “what does this passage say?”, whereas metadata helps answer “which document, which version, and which scope does this passage belong to, and is it allowed to be retrieved in the current context?”.

For example, a policy document can be split into multiple chunks. Each chunk keeps its own text while carrying shared fields such as `tenant_id`, `document_type`, `version`, `published`, and `source_id`. Chunk-specific fields such as `chunk_index` or `page_number` trace back to the original location.

```mermaid
flowchart TD
    A[Source document] --> B[Read and normalize]
    B --> C[Split into chunks]
    C --> D[Attach typed metadata]
    D --> E[Embed and store in VectorStore]
    Q[Question] --> F[Embed question]
    F --> G[Vector search]
    E --> G
    P[User context and permissions] --> H[Build filter conditions]
    G --> H
    H --> I[Evaluate conditions at backend]
    I --> J[Matching chunks for prompt augmentation]
```

During retrieval, the backend can use metadata to filter by tenant, document type, or status, then rank remaining vectors by similarity. Some backends apply filtering before vector search (pre-filtering), some filter afterward, and others use a hybrid strategy. This detail affects performance and actual result counts, so confirm the behavior of the backend in use.

## 2. Why Must Data Types Be Preserved Properly?

Metadata in Spring AI's `Document` is represented as key-value pairs, typically manipulated through `Map<String, Object>`. Using `Object` allows the application to pass many value types, but that does not mean every vector store can store every Java type or support the same filter operations.

Consider a `version` field with values 10 and 2. If stored as a number, the condition `version >= 3` can be evaluated by the backend as numeric comparison. If stored as a string, the backend may compare lexicographically; the result is no longer equivalent to numeric comparison. Likewise, boolean `true` and string `"true"` are two distinct types, even though they look identical when printed.

| Field meaning | Recommended Java type | Filtering purpose | What to verify |
|---|---|---|---|
| Tenant, source, or document ID | `String` | Exact match | Normalize format and case sensitivity |
| Document type, language, status | `String` or enum normalized to `String` | Match or set membership filter | Enum values must match between write and query time |
| Version, page number, chunk index | `Integer` or `Long` | Equality, greater-than, less-than | Backend must preserve numeric type and support required operators |
| Published flag, public flag | `Boolean` | True/false matching | Do not convert into strings `"true"` or `"false"` |
| Effective timestamp | `Long` epoch or backend-supported datetime type | Filter before/after a timestamp | Choose one consistent representation and explicit timezone |
| Score or measurement metric | Appropriate numeric type | Range or threshold filtering | Check precision and numeric types supported by backend |
| Tag list | Collection or array | Filter elements in a list | Use only when backend supports array types and corresponding operators |

Nested types, arbitrary objects, `null`, collections, or specialized Java types such as `Instant`, `UUID`, and `BigDecimal` should not be placed in metadata without checking backend serialization and filtering rules. For `UUID`, storing as a string is usually most compatible. For timestamps, normalize to epoch milliseconds or UTC ISO-8601 strings if the backend supports filtering on that representation. For currency, if exact comparisons are needed, consider storing integers in the smallest unit (e.g. cents) or a decimal type explicitly supported by the backend; do not default to floating-point numbers for financial values.

## 3. Designing a Clear Metadata Contract

Before ingesting documents, define the list of metadata fields, data types, semantics, value sources, and required filter operations. This contract must be used consistently across ingestion, chunking, vector storage, and retrieval.

Example contract for a multi-tenant knowledge base:

| Field | Suggested storage type | Example | Role |
|---|---|---|---|
| `tenant_id` | String | `tenant-42` | Organization data scope |
| `source_id` | String | `policy-refund-v4` | Source document identifier |
| `document_type` | String | `policy` | Content classification |
| `version` | Integer | `4` | Document version selection |
| `published` | Boolean | `true` | Exclude unpublished documents |
| `effective_from_ms` | Integer | `1767225600000` | Effective start time in epoch milliseconds |
| `language` | String | `vi` | Language selection |
| `classification` | String | `internal` | Data classification |
| `chunk_index` | Integer | `3` | Chunk position within the document |

Field names should be stable, clear, and consistent. Avoid using `tenantId` when writing and `tenant_id` when filtering for the same concept. Pick one naming convention and apply it end to end. Enum values must also be normalized—for instance, always use `published`, `draft`, `archived` rather than mixing `Published`, `PUBLISHED`, and `public` for the same status.

Include in metadata only fields needed for filtering, routing, source display, or auditing. Do not copy entire user profiles or sensitive data into metadata if the application does not need them. Metadata is typically stored alongside vectors and may appear in logs or retrieval results; apply the principle of data minimization.

## 4. Attaching Typed Metadata in Spring AI

The following example creates a `Document` with string, integer, and boolean metadata values. Timestamps are converted to epoch milliseconds before adding them to metadata to avoid relying on how a backend serializes an `Instant` object.

```java
import java.time.Instant;
import java.util.List;
import java.util.Map;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.VectorStore;

Instant effectiveFrom = Instant.parse("2026-01-01T00:00:00Z");

Map<String, Object> metadata = Map.of(
    "tenant_id", "tenant-42",
    "source_id", "policy-refund-v4",
    "document_type", "policy",
    "version", 4,
    "published", true,
    "effective_from_ms", effectiveFrom.toEpochMilli(),
    "language", "vi",
    "classification", "internal",
    "chunk_index", 3
);

Document document = Document.builder()
    .id("policy-refund-v4#chunk-003")
    .text("Customers may request a refund under the conditions...")
    .metadata(metadata)
    .build();

vectorStore.add(List.of(document));
```

When searching, the filter expression must use the exact field names, types, and syntax supported by the Spring AI version and backend. The illustrative example below restricts search to published documents of a specific tenant and a minimum version:

```java
import org.springframework.ai.vectorstore.SearchRequest;

SearchRequest request = SearchRequest.builder()
    .query("What are the refund conditions for customers?")
    .topK(8)
    .filterExpression(
        "tenant_id == 'tenant-42' && published == true && version >= 3"
    )
    .build();

List<Document> matches = vectorStore.similaritySearch(request);
```

This illustrates passing a filter expression at the Spring AI layer. Expression syntax, supported operators, and per-type filtering capabilities still depend on the library version and specific vector store. Before deploying to production, check your backend adapter documentation and verify with real integration queries.

An important rule is that the same field must be written and filtered using the same type. If `version` is written as an integer, do not build filter conditions with string values. If `published` is written as a boolean, do not compare it against a string. If the backend imposes key naming rules or length limits, capture those rules in the metadata contract.

## 5. The Backend Determines Storage and Filtering Limits

`VectorStore` provides a unified abstraction for working with multiple backends, but an abstraction does not erase underlying engine differences. The adapter must translate metadata and filter expressions into structures the backend understands.

| Backend category | How metadata is typically stored | Differences to verify |
|---|---|---|
| Relational database with vector extension | JSON/JSONB columns or dedicated metadata columns alongside vectors and content | Type casting in comparisons, JSON operators, indexes on frequently filtered keys, missing-value handling |
| Dedicated vector database | Payload or metadata attributes attached to vectors | Accepted scalar types, key/value limits, operators, array and nested-field filtering |
| Managed vector service | Metadata governed by service schema or rules | Allowed types, size limits, filter syntax, and behavior when fields are absent |

Do not assume a backend supports a type just because `Map<String, Object>` accepts it. Some backends support only simple scalars; some support arrays or nested objects with specific filter syntax; some require explicit schema declaration or field indexing for efficient filtering. Null handling, string comparison, case sensitivity, and `IN` operators can also differ.

For every backend, check at least four questions:

1. Which data types are stored and read back without unintended conversion?
2. Which operators apply to each type: equality, inequality, greater-than, less-than, set membership, or compound conditions?
3. Are filters executed before or after vector search, and how does that affect `topK` and returned result counts?
4. Which fields require indexes or explicit configuration so queries do not become a performance bottleneck?

For example, if a backend stores `version` in JSON as a string, `version >= 3` may fail or perform string comparison. The fix is to correct ingestion to write the proper numeric type, then update existing vectors. Changing the type only in query code cannot fix existing stored data.

## 6. Metadata Must Be Preserved Across Chunking

A source document is usually split into multiple chunks to improve retrieval. Attributes used to restrict scope must be copied accurately to every derived chunk. If a document belongs to `tenant-42` but a chunk is missing `tenant_id`, tenant filters may miss the chunk or force the application into unsafe fallback behavior.

Distinguish two groups of fields:

- **Metadata inherited from the document:** `tenant_id`, `source_id`, `document_type`, `version`, `published`, `language`, `classification`, and effective timestamps.
- **Metadata generated at the chunk level:** `chunk_index`, `page_number`, `section_id`, start/end offsets, or chunk identifier.

When using Spring AI readers and splitters, check how those components propagate metadata from the parent `Document` to child `Document` instances. If a splitter or custom processing step does not guarantee required fields are retained, attach metadata explicitly before writing to `VectorStore`. Avoid reconstructing metadata from chunk text via model guessing.

Chunk identifiers should be stable and traceable back to the source document. For example, `policy-refund-v4#chunk-003` encodes source and chunk position. If content or chunking changes, implement a strategy to regenerate IDs and remove stale chunks so two conflicting versions of content are not retrieved together.

## 7. Using Filters Properly and Protecting Data Scope

Metadata filters support retrieval scoping, but security conditions must be built from the server-side authenticated context. For example, `tenant_id` must come from a verified identity or session, never directly from a user-submitted parameter trusted as valid.

A secure retrieval flow typically follows these steps:

1. Authenticate the user and resolve the tenant, groups, or document scope they are authorized to read.
2. Build filter conditions from verified permissions, combined with business conditions such as `published == true`.
3. Allow only metadata keys and operators on the application's allowlist.
4. Execute retrieval with backend filters, then validate results and pass only valid documents into the prompt.
5. Record required audit details without writing sensitive content unnecessarily to logs.

Never concatenate filter strings directly from arbitrary user input. If filter expressions are constructed dynamically, use a typed expression API if supported by your Spring AI version; if you must build strings, validate keys, operators, and escape values according to the backend's grammar. Simply stripping a few dangerous characters is not an adequate control.

For multi-tenant data, tenant conditions must be applied on every retrieval path, including standard queries, fallback queries, and hybrid search branches. If the backend cannot guarantee filters are enforced before data could be exposed, add an enforcement layer in the service and reconsider the backend choice. Never pass another tenant's results into the prompt and ask the LLM to ignore them.

## 8. Planning Metadata Schema Changes

Suppose an initial release stores `version` as a string, and a newer release switches to integers to support range comparisons. During transition, old and new data may coexist. A numeric filter may fail to match old records; a string filter cannot apply cleanly to new records.

Therefore, treat the metadata schema as a versioned data contract. You can add a `metadata_schema_version` field to track how metadata should be interpreted, while planning migrations as follows:

1. Identify changed fields, old types, new types, and affected filters.
2. Update the ingestion pipeline to write the new schema and validate incoming data.
3. Backfill or re-ingest documents so every chunk shares the new consistent type.
4. During transition, if both schemas must be supported, build time-bounded compatibility logic and test each branch separately.
5. Switch filters to the new schema, confirm no old records remain, and remove compatibility logic.

Never silently change a field's data type for new writes while old records remain in the vector store. If metadata cannot be updated reliably in place, deleting and re-ingesting affected documents is usually easier to control, provided the process is recoverable and does not lose original source data.

## 9. Testing Metadata from Write to Retrieval

Checking data types only in unit tests of the `Map` construction function is insufficient. Bugs often surface during serialization, inside adapters, or when the backend interprets filters. Write integration tests against the actual vector store type used in deployment.

A minimal test suite should cover:

| Scenario | Prepared data | Assertions to verify |
|---|---|---|
| String match | `tenant_id = "tenant-42"` | Returns only documents belonging to that tenant |
| Numeric comparison | `version = 4` and `version = 10` | `version >= 5` matches only records with numeric value 5 or higher |
| Boolean match | `published = true/false` | Boolean values are distinguished from similarly spelled strings |
| Time filtering | Two distinct epoch timestamps | Before/after timestamp conditions return the exact expected range |
| Missing field | A document without `language` | Backend behavior is deterministic and produces no unexpected results |
| Metadata after chunking | Multiple chunks from one document | Every chunk retains full scope fields and has its own position |
| Tenant isolation | Two tenants with near-identical content | Queries for one tenant never return chunks of the other tenant |
| Schema migration | Old and new data | Compatibility adapter or re-indexing workflow yields expected results |

An integration test can create a small set of documents, write them to a test vector store, and query using a filter expression:

```java
@Test
void filtersUseTheStoredMetadataTypes() {
    vectorStore.add(List.of(
        document("doc-v2", "tenant-42", 2, true),
        document("doc-v4", "tenant-42", 4, true),
        document("doc-v10", "tenant-42", 10, true),
        document("doc-other", "tenant-99", 10, true)
    ));

    SearchRequest request = SearchRequest.builder()
        .query("test content")
        .topK(10)
        .filterExpression(
            "tenant_id == 'tenant-42' && published == true && version >= 4"
        )
        .build();

    List<Document> results = vectorStore.similaritySearch(request);

    // Verify doc-v4 and doc-v10 are permitted to appear;
    // doc-v2 and doc-other must not appear.
}
```

The `document(...)` function in the example is a test helper creating a `Document` with string `tenant_id`, integer `version`, and boolean `published`. Depending on the backend, similarity results may depend on content and similarity thresholds; design test data so expected documents can be retrieved, and assert on the resulting ID set and filter conditions. For authorization tests, verify both empty-result cases and cases where similar data exists in another tenant.

Beyond correctness, measure query latency and result counts when combining filters with vector search. A correct filter without an index, or one that forces the backend to scan excessive metadata, can still slow down the pipeline. Track the rate of under-filled retrieval results after filtering to tune `topK`, search strategy, or index layout.

## 10. Common Mistakes

- **Storing all values as strings:** loses numeric and boolean semantics, causing comparison operators to misbehave.
- **Using the same key with multiple types:** e.g. `version` is sometimes `"4"` and sometimes `4`; backend and application lose a clear contract.
- **Passing unnormalized Java objects:** passing `Instant`, enums, UUIDs, or custom objects without knowing how the adapter serializes them.
- **Stuffing complex metadata into every chunk:** inflates storage, complicates indexing, and may exceed backend limits.
- **Forgetting to inherit metadata during chunking:** chunks missing tenant or publication status will not be filtered properly.
- **Building filters directly from user input:** opens the door to out-of-scope queries or syntax errors.
- **Changing schema without re-indexing:** old data keeps previous types, producing inconsistent results.
- **Treating filters as the entire authorization system:** permissions must be authenticated and enforced in services; filters are one part of retrieval-scope enforcement.

## 11. Adoption Workflow in a Spring AI Project

When adding a new metadata field, follow this workflow:

1. Identify the business question requiring filtering and why the field must exist.
2. Choose a data type matching its semantics: string for IDs/labels, number for ordered quantities, boolean for flags, and timestamps in a backend-supported format.
3. Check the active vector store's documentation on data types, operators, limits, and indexing.
4. Update a shared metadata contract used by both ingestion and queries; normalize values at system boundaries.
5. Ensure readers, splitters, and enrichment steps preserve required metadata on every chunk.
6. Test round-trips and filters against the real backend, including missing fields and multiple tenants.
7. If changing the type of an existing field, plan a migration and re-index old data.
8. Monitor accuracy, latency, result counts, and filter errors in the running pipeline.

Keeping metadata data types consistent enables Spring AI to translate filter requests into queries the backend interprets accurately. This improves retrieval precision, supports data isolation, and makes the RAG pipeline easier to observe, evaluate, and operate.

## 12. Self-Check

1. Why does `version = 10` stored as an integer behave differently from `version = "10"` when filtering `version >= 3`?
2. Which metadata fields must be inherited from the source document to every chunk to ensure tenant isolation?
3. Why should filters be tested against the actual vector store backend rather than checking only `Map<String, Object>` in Java?
4. When changing the data type of a metadata field already stored in the vector store, how should existing data be handled?
5. Why must `tenant_id` come from the server-side authenticated context instead of trusting a user-submitted filter?
