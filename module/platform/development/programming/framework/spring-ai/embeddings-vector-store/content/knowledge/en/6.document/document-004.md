# Metadata Data Types and Storage Limits Across Vector Stores

In Spring AI, a Document typically consists of text content, metadata, and an identifier. Metadata adds information for filtering, authorization, classification, and document traceability during semantic search. Although Spring AI's Document allows metadata as a Map<String, Object>, each VectorStore backend may support different sets of data types, filter operators, size limits, and indexing mechanisms.

Therefore, a metadata map that is valid in Java is not guaranteed to be stored or filtered identically across every vector store. When designing an application that might switch backends, define a shared set of data types, clear conversion rules, and limits to validate before writing. This prevents lost metadata, query errors, or inconsistent filtering behavior between development and production environments.

After this lesson, you will be able to:

- Explain the role of metadata in Spring AI's Document and VectorStore.
- Distinguish Java data types from data types stored and filter-supported by backends.
- Design a metadata schema portable across multiple VectorStores.
- Identify limits on payload size, value types, field counts, indexes, and filter operators.
- Map metadata to PostgreSQL/pgvector and other vector database families.
- Validate data before writing, ensuring filters and access controls behave consistently.

## 1. Metadata in Document and VectorStore

Spring AI's Document represents a unit of content that can be processed, embedded, and stored in a VectorStore. Metadata is the set of attributes describing that unit of content—such as source, document type, update timestamp, tenant, or access permissions.

A logical record may include:

| Component | Example | Role |
|---|---|---|
| ID | doc-2026-001-chunk-03 | Identifies a Document or chunk |
| Text | Content of the document segment | Content to be embedded and returned |
| Metadata | source, tenant_id, created_at | Filtering, authorization, and traceability |
| Embedding | Numeric vector | Semantic similarity search |

Metadata is not the embedding. The embedding represents content in vector space; metadata holds structured attributes for conditional queries. A real-world query typically combines both: finding vectors close to the question and considering only records that satisfy filters on tenant, document type, or status.

In Spring AI, Document metadata is represented as a Map<String, Object>. This representation is flexible at the Java layer, but that does not mean every Java type can be serialized, stored, and queried the same way across every backend.

Example metadata map:

~~~java
Map<String, Object> metadata = new HashMap<>();
metadata.put("source", "handbook/security/access-control.md");
metadata.put("tenant_id", "tenant-42");
metadata.put("document_type", "handbook");
metadata.put("page_number", 12);
metadata.put("is_active", true);
metadata.put("created_at", "2026-11-28T09:30:00Z");
~~~

The example uses simple values for portability across backends. Timestamps are represented as ISO-8601 strings with a timezone offset to avoid depending on how a particular driver serializes Java time objects.

## 2. Metadata Data Type Categories

When designing a schema, distinguish primitive types, structured types, and backend-specific types.

### 2.1. Strings

Strings are suitable for attributes such as:

- source or source_uri.
- tenant_id, owner_id, and document_id.
- document_type, category, language, and status.
- version, checksum, or content_hash.
- access_level when the value set is controlled.

Strings are the most portable type across systems, but they require conventions for length, encoding, normalization, and case sensitivity. For IDs used in filters, normalize formatting during ingestion so tenant-42 and Tenant-42 do not unintentionally become two distinct values.

Do not turn every data type into a string. For instance, page_number or is_active should keep numeric or boolean types when supported by the backend, making numeric comparisons and true/false logic cleaner.

### 2.2. Integers and Floating-Point Numbers

Numbers are commonly used for:

- page_number, chunk_index, revision_number.
- priority, rank, or business score.
- epoch timestamps when the unit is explicitly defined.
- document size or page count.

Agree on value ranges and precision. Java has multiple numeric types such as Integer, Long, Float, Double, and BigDecimal; backends may coerce them into one or a few native numeric types. Large integers can lose precision if converted into finite-precision floating-point numbers.

Do not write a field as a number in one record and a string in another—for example, page_number = 10 in one record and page_number = "10" in another. Inconsistent data types make filtering, sorting, and aggregation unpredictable.

### 2.3. Booleans

Booleans are well suited for flags like is_active, is_public, is_deleted, or requires_review. Store actual true/false values rather than the strings "true" and "false".

If an attribute has multiple states such as draft, published, archived, use a string or an enum serialized as a string. Booleans fit only when an attribute has exactly two meaningful states.

### 2.4. Date and Time

Temporal metadata is commonly used to filter documents by creation date, effective date, or update date. There are two common approaches:

- ISO-8601 strings with timezone, e.g., 2026-11-28T09:30:00Z.
- Epoch integers in a defined unit, e.g., epoch milliseconds.

Pick one convention and apply it uniformly. If using epoch time, include the unit in the field name, such as created_at_epoch_ms. If using strings, always include a timezone or normalize to UTC. Never mix timezone-naive LocalDateTime values with timezone-aware Instant values in the same field.

Some backends support native datetime types or automatically convert temporal types during serialization; check the driver and filter API of the implementation. If the backend supports only strings and numbers, the application must perform conversions consistently.

### 2.5. Arrays and Lists

Lists can be used for tags, allowed_groups, or labels. However, array support varies substantially:

- Some backends support string lists and element-containment operators.
- Some backends store arrays as JSON values while supporting only certain filter operators.
- Some backends require explicit schema or index declarations per scalar field.
- Some backends disallow certain collection types in metadata filters.

If portability matters, prefer scalar fields for core filtering conditions. Use arrays only when the target backend explicitly supports them and the application needs element-level queries.

### 2.6. Nested Objects and JSON

Metadata may contain nested objects such as author details or source attributes. JSON is flexible, but not every backend supports deep queries, per-path indexing, or object comparisons.

Example:

~~~json
{
  "source": {
    "system": "wiki",
    "path": "security/access-control"
  }
}
~~~

If only needed for display or traceability, nested objects can work well. If you frequently filter by source.system, consider flattening it into a top-level source_system field for easier indexing and portability.

### 2.7. Nulls and Missing Fields

Null and an absent field do not always carry the same meaning. One backend may drop null fields while another stores null as a JSON value; null filtering can also differ.

For metadata used in filters, omit the field when no value exists or use an explicit state such as unknown if business logic must distinguish them. Avoid storing empty strings or "null" as stand-ins for null, because those create real values that may match filters unexpectedly.

## 3. A Portable Set of Data Types

When an application may move across multiple VectorStores, define a small, intentional set of portable types.

| Logical Type | Recommended Java Representation | Portable Storage Convention | Example |
|---|---|---|---|
| Text/ID | String | UTF-8 string | tenant_id |
| Integer | Integer or Long | Integer within an agreed range | page_number |
| Decimal | Validated Double or BigDecimal | Floating-point with acceptable precision | confidence |
| Boolean | Boolean | true/false | is_active |
| Date/time | Instant or ISO-8601 String | UTC ISO-8601 or epoch with explicit unit | created_at |
| String list | List<String> | Use only if backend filters support it | tags |
| Object | Map<String, Object> | JSON with explicit schema and bounds | source_details |

For fields used in filters, prioritize string, integer, decimal, and boolean. Follow one consistent convention for dates and times. Arrays and nested objects must be verified for serialization, indexing, and filtering on each backend.

A portable schema does not have to give up every backend-specific capability. You can maintain a core set of shared fields for business logic and an extension metadata area for backend-specific features, with clear naming and boundaries so you do not accidentally depend on that extension.

## 4. Storage Limits to Check

No single metadata limit applies to every vector database. Limits may originate from the model API, Spring AI integration, driver, transport protocol, backend schema, index, or account plan policies.

Common limit categories:

| Category | Question to Check | Consequence of Exceeding |
|---|---|---|
| Total payload | How many bytes of metadata and content are allowed per record? | Request rejected or record fails to write |
| Field count | Is there a limit on the number of metadata keys? | Record fails to save or fields are dropped |
| Key length | What is the maximum character/byte length for field names? | Schema error or validation failure |
| Value length | Do strings have length limits? | Rejection, truncation, or excessive payload growth |
| Data types | Which scalar, array, object, and null types does the backend accept? | Serialization error or unsupported filter |
| JSON depth | How deeply can objects be nested? | Parse error, payload limit hit, or unindexable fields |
| Vector dimensions | What dimensions does the column/index require? | Vector incompatible with schema |
| Index/filter | Which fields are indexed and which operators are supported? | Filter error or slow queries |
| Write throughput | Are there batch limits, request rate limits, or batch size limits? | Throttling, timeout, or partial failure |

Metadata size affects both storage cost and query latency. A huge JSON object or hundreds of unnecessary fields inflate payloads, indexes, and serialization overhead. Store only information that serves filtering, traceability, or result display.

Do not hard-code a single universal limit constant into the domain layer. Store limits per deployed backend and version in operational configuration, then verify them against official documentation and controlled tests.

## 5. Differences Across VectorStore Families

Vector backends use different metadata models. The table below outlines design guidance; exact limits, data types, and filter support must be verified against your actual server version, SDK, and integration.

| Backend | Typical Metadata Model | Key Design Considerations |
|---|---|---|
| PostgreSQL + pgvector | JSONB column or relational columns alongside the vector column | JSON types are stored flexibly; filters can use JSONB expressions or Spring AI's filter abstraction; indexes require dedicated design |
| Pinecone | Metadata object with scalars and certain supported list forms | Per-record metadata size limits and specific type/array rules apply; check supported filter operators and indexed fields |
| Qdrant | JSON payload attached to a point | Flexible payload supporting filtering by key and type; create payload indexes for frequently filtered fields |
| Milvus | Scalar fields, collection schema, and optional JSON/dynamic fields depending on configuration | Field schemas, scalar types, dynamic fields, and JSON paths have specific behavior; design schema/indexes per version |
| Chroma | Per-record metadata with specific scalar types and filter conditions | Verify supported value types and where operators; do not assume arrays/nested objects behave like JSONB |
| Redis vector search | Hash or JSON document alongside a vector field | Filter types and paths depend on HASH vs. JSON; declare schema/indexes for queried fields |
| Elasticsearch/OpenSearch vector | JSON document with dense vector and field mappings | Mappings govern types, analyzers, and filterability; dynamic fields can cause mapping explosion |

### 5.1. PostgreSQL and pgvector

In a common integration pattern, vectors reside in a vector column while metadata is stored in JSONB. Illustrative SQL structure:

~~~sql
CREATE TABLE knowledge_chunks (
    id BIGSERIAL PRIMARY KEY,
    content TEXT NOT NULL,
    embedding VECTOR(1536) NOT NULL,
    metadata JSONB NOT NULL DEFAULT '{}'::jsonb
);
~~~

Here vector(1536) defines the embedding dimensions, while JSONB holds the metadata. The two columns have distinct schemas and purposes: vector dimensions must match the model profile; metadata must follow the application's data type conventions.

Example writing metadata:

~~~sql
INSERT INTO knowledge_chunks (content, embedding, metadata)
VALUES (
    'Access provisioning procedure',
    '[0.12, 0.34, 0.56]'::vector,
    '{
      "tenant_id": "tenant-42",
      "document_type": "policy",
      "page_number": 12,
      "is_active": true
    }'::jsonb
);
~~~

The vector in the example has only three components to illustrate syntax; it cannot be inserted into the vector(1536) column above. In deployment, the vector must match the declared dimensionality.

JSONB supports many JSON types, but that does not mean every path is automatically indexed. You can create GIN indexes for certain JSONB query patterns or expression indexes for frequently filtered fields. Spring AI's filter translation also depends on the VectorStore implementation and version; inspect how expressions are translated into SQL.

### 5.2. Pinecone, Qdrant, and Payload-Based Backends

Some backends store metadata as an object attached to each vector record. Although the object can be flexible, limits still apply to total size, value types, string lengths, and filter operators.

In Qdrant, creating payload indexes on heavily filtered fields optimizes query execution. In Pinecone, adhere to the supported metadata types and per-record size limits published for your index type/plan. Never assume a JSON object valid in PostgreSQL is automatically valid as-is on these backends.

### 5.3. Milvus, Chroma, and Schema-Defined Backends

Some backends require declaring fields in a collection schema or support efficient filtering only on scalar fields. Dynamic fields or JSON fields can add flexibility but still follow specific indexing and filter expression rules.

When switching backends, check:

- Must fields be declared in advance?
- Can values be string, integer, float, boolean, array, or JSON object?
- Do filters support nested paths or membership checks?
- Must separate indexes be created per field?
- How does the backend handle absent fields, nulls, and type mismatches?

## 6. Designing Metadata for Spring AI

Because Document uses Map<String, Object>, the application should construct metadata through a factory or mapper rather than letting every class insert arbitrary keys. This keeps field names, data types, and conversion rules under control.

Example of a simple factory:

~~~java
import java.time.Instant;
import java.util.HashMap;
import java.util.Map;

public final class DocumentMetadataFactory {

    private DocumentMetadataFactory() {
    }

    public static Map<String, Object> create(
            String tenantId,
            String source,
            String documentType,
            long pageNumber,
            boolean active,
            Instant createdAt) {

        Map<String, Object> metadata = new HashMap<>();
        metadata.put("tenant_id", requireText(tenantId, "tenantId"));
        metadata.put("source", requireText(source, "source"));
        metadata.put("document_type", requireText(documentType, "documentType"));
        metadata.put("page_number", pageNumber);
        metadata.put("is_active", active);
        metadata.put("created_at", createdAt.toString());
        return metadata;
    }

    private static String requireText(String value, String field) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException(field + " must not be blank");
        }
        return value;
    }
}
~~~

A factory ensures every Document shares the same field names and types. In production code, you can add length validation, allowed value sets, Unicode normalization, and timestamp conversion rules.

When creating a Document, pass the normalized metadata using the API of your Spring AI version. Some versions provide constructors accepting text and metadata; others provide builders or factory methods. Use the API matching your project.

### Naming Conventions

- Use stable, readable field names such as tenant_id, document_type, created_at.
- Avoid changing the type of the same field across records.
- Avoid names that collide with internal or reserved backend fields.
- Use a namespace or prefix for application-specific metadata if needed.
- Explicitly define required fields vs. optional fields.
- Document which fields are used for filtering vs. only for display/traceability.

## 7. Metadata Filters and Indexes

Metadata is only useful for conditional search when the VectorStore and backend support filtering on that field. For example, suppose an application wants documents belonging to tenant-42 that are active and of type policy:

~~~text
tenant_id = "tenant-42"
AND is_active = true
AND document_type = "policy"
~~~

This is an illustrative logical expression. Exact Spring AI filter expression syntax and supported operators depend on the VectorStore implementation.

Data types directly affect filtering:

| Type | Common Conditions | Notes |
|---|---|---|
| String | equals, not equals, prefix, or membership depending on backend | Normalize casing and encoding |
| Number | equals, greater than, less than, range | Avoid mixing integers and strings |
| Boolean | true/false | Use native booleans |
| Date/time | before, after, time range | Choose consistent ISO-8601 or epoch |
| Array | contains element or set intersection if supported | Syntax and indexing differ |
| Object | path filtering if supported | May require JSON path or flattened fields |

Frequently filtered fields should have appropriate indexes when supported by the backend. Do not index every metadata field: indexes increase write cost, storage footprint, and update overhead. Choose fields to index based on actual query patterns.

### Filters Do Not Replace Access Control

If the application uses tenant_id or access_group for authorization, filters must be constructed from server-side authenticated identity. Never take tenant_id or access permissions straight from a user-submitted query and assume that filter suffices.

Design must guarantee:

- The backend returns only records within the user's authorized scope.
- Access-control filters are enforced on every query path, including internal queries.
- Users cannot modify authorization metadata through document-writing APIs.
- Tests verify that tenant A cannot retrieve tenant B's data.
- Secrets or unnecessary personal data are never written into metadata.

## 8. Validating Metadata Before Storage

A validation layer should run before sending Documents to the VectorStore. Basic checks include:

1. Keys are non-empty and follow naming conventions.
2. Values belong to the allowed set of data types.
3. Strings do not exceed application-defined limits.
4. Numbers fall within accepted ranges and precision.
5. Arrays have valid element counts and element types.
6. Nested objects have bounded depth and total size.
7. Required fields such as tenant_id and document_type are always present.
8. No unnecessary sensitive data is included.

Set internal limits below the backend's hard limits to leave headroom for serialization, encoding, and system-added metadata. If a backend adjusts limits or an SDK adds system fields, the application continues operating within a safe margin.

### Example Validating a Portable Type Set

~~~java
import java.util.Map;
import java.util.Set;

public final class MetadataValidator {

    private static final Set<String> ALLOWED_KEYS = Set.of(
        "tenant_id",
        "source",
        "document_type",
        "page_number",
        "is_active",
        "created_at"
    );

    private MetadataValidator() {
    }

    public static void validate(Map<String, Object> metadata) {
        if (metadata == null) {
            throw new IllegalArgumentException("Metadata must not be null");
        }

        for (Map.Entry<String, Object> entry : metadata.entrySet()) {
            String key = entry.getKey();
            Object value = entry.getValue();

            if (key == null || !ALLOWED_KEYS.contains(key)) {
                throw new IllegalArgumentException("Unsupported metadata key: " + key);
            }

            boolean supported =
                value instanceof String
                || value instanceof Integer
                || value instanceof Long
                || value instanceof Double
                || value instanceof Boolean;

            if (!supported) {
                throw new IllegalArgumentException(
                    "Unsupported metadata type for key: " + key
                );
            }
        }
    }
}
~~~

This is a small allowlist example for a portable schema. In production code, validate types per key, enforce string length limits, check floating-point values for finiteness, and verify required fields. Checking only a shared list of types is insufficient because page_number must be an integer while tenant_id must be a string.

## 9. Migrating Metadata Across VectorStores

Moving from one backend to another requires a mapping step—never serialize Map<String, Object> and send it verbatim without verification.

A migration workflow:

1. Export the current metadata schema: keys, types, lengths, nullability, and usage frequency.
2. List all filter expressions currently used by the application.
3. Cross-check data types and operators against the target backend.
4. Convert dates/times, numbers, arrays, and objects according to the portable schema.
5. Create the new collection/table/index respecting the target backend's limits and filter capabilities.
6. Load a representative test dataset, including boundary values and absent fields.
7. Re-run filter queries and authorization tests.
8. Compare record counts, read-back metadata, and retrieval quality.
9. Cut over traffic after verifying results; keep rollback capability to the old backend during monitoring.

For example, one backend might store created_at as a timestamp while another accepts only strings. The mapper must convert both historical data and query filters to the same convention; converting only the data without converting filters can cause time-based queries to return no results.

One backend may support array membership while another does not. In that case, decide whether to split the array into multiple scalar fields, use dedicated flat fields, or perform partial filtering in the application. Evaluate cost and correctness before choosing an alternative.

## 10. Common Mistakes

| Mistake | Consequence | Mitigation |
|---|---|---|
| Storing all metadata as strings | Numeric and boolean comparisons lose type semantics | Preserve appropriate scalar types |
| Same key with different types across Documents | Filter or serialization errors, inconsistent results | Use a schema and metadata factory |
| Putting large objects in metadata | Payload and index bloat, hard-to-optimize filters | Store only necessary fields; keep large payloads in content storage |
| Using arrays without checking backend support | Fails to store or fails to filter | Verify array support and operators |
| Mixing null, empty strings, and absent fields | Unpredictable filter conditions | Define nullability clearly |
| Indexing every field | Increases storage footprint and write cost | Index fields based on query patterns |
| Using metadata filters as the sole authorization check | Users may query across tenants if filters are bypassed | Build filters server-side and test data isolation |
| Migrating data without migrating filters | Search results diverge after migration | Version and test both schema and queries |
| Leaving key/value sizes unbounded | Payload too large or rejected by backend | Validate against portable schema and internal bounds |

## Key Takeaways

- Spring AI's Document has content, an ID, and metadata; metadata is represented as Map<String, Object>.
- Valid Java types are not guaranteed to be stored or filtered identically by every VectorStore.
- String, integer, decimal, and boolean usually form a solid foundation for a portable metadata schema.
- Dates and times need UTC ISO-8601 or epoch integers with an explicit unit.
- Arrays, nested objects, nulls, and filter operators must be verified per backend.
- Storage limits can affect payload size, field counts, key/value lengths, data types, indexes, and quotas.
- PostgreSQL/pgvector commonly pairs a vector column with JSONB; other backends use their own schemas and payload models.
- Index only fields with real query needs; validate metadata before writing.
- Metadata filters should be constructed server-side and paired with access controls.
- When switching VectorStores, map data and migrate filters, indexes, and authorization tests together.
