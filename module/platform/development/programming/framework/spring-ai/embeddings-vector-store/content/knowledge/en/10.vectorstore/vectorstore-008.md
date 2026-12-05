# Querying, Fetching by Identifier, and Updating Beyond the Common Contract

Spring AI provides `VectorStore` as an abstraction for applications to add `Document` instances, perform similarity search, and delete data via operations supported by the common contract. However, a production vector system often requires more capabilities: fetching a single record by ID, listing all chunks of a source, paginating results, running hybrid keyword and vector search, or updating a record atomically.

Not every backend exposes these capabilities through the same API. When operations outside the common contract are required, the application must clearly distinguish what goes through `VectorStore`, what requires a custom adapter or native backend queries, and how to prevent data drift between the two access paths. This article focuses on designing that boundary in the `SPRING_AI_EMBEDDINGS_VECTOR_STORE` module.

## 1. What Does the Common VectorStore Contract Solve?

`VectorStore` abstracts away fundamental differences across vector databases. Common operations include:

- `add(List<Document>)`: adds documents to the vector store; the adapter uses the configured embedding model to generate vectors when needed.
- `similaritySearch(SearchRequest)`: finds documents closest to a question according to top-K, similarity threshold, and metadata filter settings supported by the adapter.
- `delete(List<String>)`: deletes documents by ID.

Some Spring AI versions also provide variants for deleting by filter expression. Check the API of your version and the capabilities of the corresponding adapter before relying on this operation.

Semantic search query example:

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.stereotype.Service;

@Service
public class KnowledgeSearchService {

    private final VectorStore vectorStore;

    public KnowledgeSearchService(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    public List<Document> search(String query, String tenantId) {
        SearchRequest request = SearchRequest.builder()
            .query(query)
            .topK(5)
            .similarityThreshold(0.70)
            .filterExpression("tenantId == 'tenant-a'")
            .build();

        return vectorStore.similaritySearch(request);
    }
}
```

This is an illustrative example with a hardcoded tenant. In a real application, the backend must obtain the tenant from an authenticated context and construct safe server-side filters; never accept arbitrary filter expressions from the client. Filter syntax and interpretation of similarity thresholds can vary across adapters.

The common contract lets an application perform core operations without knowing storage internals. It does not mean every database query or every backend-specific feature is standardized.

## 2. Capabilities Often Outside the Common Contract

The following requirements commonly emerge as an application moves from a demo to a production system:

| Requirement | Directly Covered by Common Contract? | Typical Implementation |
|---|---|---|
| Add documents | Yes, via `add` | `VectorStore.add(...)` |
| Top-K semantic search | Yes, via `similaritySearch` | `SearchRequest` |
| Basic metadata filtering | Yes at the abstraction level; syntax/support varies by adapter | Adapter-supported `filterExpression` |
| Delete by ID | Yes in standard vector store APIs | `delete(List<String>)` |
| Fetch exact single document by ID | No universal `getById` method in the base contract | Custom repository or native client |
| List all chunks by `sourceId` | Not a semantic search query | Source catalog, native filter, or custom repository |
| Stable-order pagination | Not guaranteed uniformly across adapters | Native query with cursor/keyset or dedicated repository |
| Atomic update/upsert | No uniform semantics across all adapters | Native upsert or versioning workflow |
| Hybrid search, full-text, sparse vectors, reranking | Depends on backend and adapter | Native queries or dedicated retrieval service |
| Query by pre-computed vector | Not uniformly supported across abstractions | Native API or specialized extension |

Before writing code, identify whether the application needs to **find semantically similar content**, **fetch an exact record by key**, or **manage datasets by source/version**. Those three needs have distinct criteria and APIs.

## 3. Semantic Queries vs. Exact Queries by ID

`similaritySearch` returns documents whose vectors are closest to the query. Because this is a semantic ranking query, results can shift when the embedding model, data, index, or search configuration changes.

Fetching by ID is an exact lookup operation. It does not invoke `EmbeddingModel`, compute vector distances, or depend on similarity scores. For example, when a user clicks a citation carrying a `chunkId`, the application needs to open that exact chunk; running semantic search with the chunk's text does not guarantee returning the original record.

Distinguish three cases:

- Find segments related to a question: use `similaritySearch`.
- Fetch a known chunk by ID: use an exact lookup API on a repository/adapter.
- Fetch all chunks belonging to a document: use a source catalog or paginated query by metadata/source ID.

Never use a huge `topK` to emulate listing by ID or by source. Semantic search only returns nearest matches within the search scope; it is not a full-dataset scan API.

## 4. Adding ID Lookup via an Application Port

To avoid coupling the business layer directly to a native client, define a dedicated interface for exact reads. The PGvector adapter or current backend implements this interface.

```java
import java.util.List;
import java.util.Optional;

import org.springframework.ai.document.Document;

public interface VectorDocumentLookup {

    Optional<Document> findById(String documentId);

    List<Document> findBySourceId(
        String sourceId,
        String sourceVersion,
        int limit,
        String cursor
    );
}
```

This interface belongs to the application, not the standard Spring AI API. It expresses a business need that `VectorStore` does not uniformly guarantee. `cursor` is an adapter-defined pagination key; if the backend uses keyset pagination, the cursor can encode the last ID or sort-key pair.

A service can combine both abstractions:

```java
import java.util.Optional;

import org.springframework.ai.document.Document;
import org.springframework.stereotype.Service;

@Service
public class CitationService {

    private final VectorDocumentLookup lookup;

    public CitationService(VectorDocumentLookup lookup) {
        this.lookup = lookup;
    }

    public Optional<Document> findChunk(String chunkId) {
        return lookup.findById(chunkId);
    }
}
```

Here, `VectorDocumentLookup` handles exact lookups while `VectorStore` continues handling writes and semantic search. Separating the interface lets adapters change while the business layer keeps its own application contract.

## 5. Native Lookup Example with PGvector

Because PGvector stores vectors in PostgreSQL, the application can use JDBC for exact relational queries alongside `VectorStore`. In the common default schema of the PGvector adapter, the vector table holds identifier, content, metadata, and embedding columns. Actual table names, column names, metadata types, and layout can vary across versions or configurations; verify the adapter-initialized schema before writing queries.

Illustrative SQL for ID lookup:

```sql
SELECT id, content, metadata
FROM vector_store
WHERE id = :document_id;
```

This query selects only the content and metadata needed for citations; there is no need to read the embedding column. When using `JdbcTemplate` or `JdbcClient`, bind the ID as a parameter rather than concatenating user input into SQL:

```java
import java.util.Optional;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;

@Repository
public class PgVectorDocumentLookup implements VectorDocumentLookup {

    private final JdbcTemplate jdbcTemplate;

    public PgVectorDocumentLookup(JdbcTemplate jdbcTemplate) {
        this.jdbcTemplate = jdbcTemplate;
    }

    @Override
    public Optional<Document> findById(String documentId) {
        List<Document> rows = jdbcTemplate.query(
            "SELECT id, content, metadata FROM vector_store WHERE id = ?",
            (rs, rowNum) -> {
                String id = rs.getString("id");
                String content = rs.getString("content");
                Map<String, Object> metadata = readMetadata(rs, "metadata");
                return new Document(id, content, metadata);
            },
            documentId
        );

        return rows.stream().findFirst();
    }

    // Converting JSON/JSONB to a Map depends on the JDBC driver and configuration.
    private Map<String, Object> readMetadata(ResultSet rs, String column)
            throws SQLException {
        // Implement using the JSON mapper configured in the application.
        throw new UnsupportedOperationException("Implement metadata mapping");
    }

    // Implement findBySourceId according to the chosen schema, index, and cursor.
}
```

`readMetadata` is left as an integration hook because JDBC drivers may return JSON/JSONB as driver-specific objects or strings; use the application's configured JSON mapper to deserialize into `Map<String, Object>`. The example also assumes table `vector_store` and column `content`; substitute the actual names from your active schema. This is an illustrative native adapter, not a copy-paste implementation for every PGvector setup.

Do not alter a schema managed by the Spring AI adapter without understanding how the adapter writes and reads metadata and vectors. If deep schema customization is required, consider managing the repository and migrations yourself, or using a compatibility-tested adapter extension.

## 6. Fetching Chunks by Source ID

A document may be split into many chunks. When displaying full content, reconstructing order, or deleting a document, the application needs to fetch chunks by `sourceId` and `sourceVersion`.

With PGvector, a conceptual query might look like:

```sql
SELECT id, content, metadata
FROM vector_store
WHERE metadata ->> 'sourceId' = :source_id
  AND metadata ->> 'sourceVersion' = :source_version
ORDER BY (metadata ->> 'chunkIndex')::integer, id
LIMIT :page_size;
```

For stable pagination, use keyset pagination instead of large `OFFSET` clauses. For instance, store the last `(chunkIndex, id)` pair and query records strictly greater than that pair. Appropriate indexes are required for metadata filters; on large datasets, casting JSONB per query can be expensive. Consider expression indexes or promoting frequently queried fields to dedicated columns in an application-managed schema.

If `chunkIndex` restarts per page or section, full-document ordering must include `pageNumber` or section in the sort key. Do not assume `chunkIndex` is globally ordered if the pipeline indexes within a single parent `Document` only.

For other backends, metadata filtering, pagination, and ordering differ. Keep query logic encapsulated inside the `VectorDocumentLookup` implementation; never leak SQL or native filter syntax into controllers.

## 7. Updating Documents: add Does Not Imply Upsert

A common misconception is that calling `vectorStore.add(document)` with an existing ID always updates the record. The `add` contract does not guarantee all adapters handle duplicate IDs identically. A backend may reject, overwrite, insert another record, or apply configuration-dependent behavior.

Before implementing updates, verify adapter semantics:

- Does a duplicate ID insert or upsert?
- Are old metadata and content replaced together with the vector?
- Is atomicity guaranteed across content, metadata, and embedding updates?
- If a request times out after the database commits, will a retry create duplicate records?
- Does deleting by ID remove a single chunk or potentially affect multiple records?

If the adapter does not guarantee upsert, a simple pattern is deleting the old ID and adding the new document:

```java
public void replaceDocument(Document updatedDocument) {
    vectorStore.delete(List.of(updatedDocument.getId()));
    vectorStore.add(List.of(updatedDocument));
}
```

This is a simplified example only. The two calls do not implicitly run in a single transaction; between delete and add there is a window where the record does not exist. If `add` fails after deletion, the old data is lost. Never use this pattern for updates requiring atomicity or high availability without a recovery mechanism.

## 8. Safe Updates via Versioning or Native Upsert

For critical documents, use a versioning workflow:

1. Keep the currently published version intact.
2. Build chunks and embeddings for the new `sourceVersion`.
3. Load the new chunks into the vector store under new IDs.
4. Verify chunk counts, metadata, and sample queries.
5. Atomically switch the source catalog pointer to the new version.
6. Delete the old version once queries no longer reference it or after the retention window.

During the transition, every query must filter on the published version. Statuses such as `STAGING`, `ACTIVE`, and `RETIRED` can live in the source catalog; status filters should be enforced server-side.

If the backend supports native upsert, the adapter can update by ID in a single statement or transaction. In PostgreSQL, this typically uses `INSERT ... ON CONFLICT ... DO UPDATE`, though the exact statement must match the active schema, vector type, metadata layout, and indexes. When updating content, regenerate the vector from the new text; updating only the `content` column while keeping the old embedding will corrupt semantic search results.

Native upsert reduces the gap between delete and add, yet error handling across the embedding provider and database remains essential. Embedding generation is a remote call outside the PostgreSQL transaction; do not assume embedding generation and vector persistence together provide distributed atomicity.

## 9. Advanced Search Beyond similaritySearch

Depending on the backend, an application may need additional query patterns:

| Query Type | Purpose | Implementation |
|---|---|---|
| Exact ID lookup | Retrieve one exact chunk | Repository/native query |
| Metadata listing | List chunks by source, version, tenant | Source catalog or native filter/query |
| Pagination | Traverse large result sets stably | Cursor/keyset pagination in adapter |
| Hybrid search | Combine semantic vectors and full-text/keyword | Native query or hybrid-capable backend |
| Reranking | Re-score candidates with a reranker model | Retrieval service after candidate fetch |
| Query by vector | Search with a pre-computed vector instead of query text | Native vector API or specialized extension |
| Aggregation | Count chunks, group by source/type/version | Database query or source catalog |

`similaritySearch` fits basic semantic queries. When hybrid search or reranking is needed, build a `RetrievalService` coordinating multiple adapters: fetch candidates from vector search, fetch candidates from full-text search, merge by ID, then rerank. Avoid exposing native syntax at the API layer and enforce authorization filters across every retrieval branch.

## 10. Architectural Layering to Avoid Backend Lock-In

A clean architectural layout:

```mermaid
flowchart TD
    C[Controller / Application Service] --> R[RetrievalService]
    C --> M[DocumentManagementService]
    R --> V[VectorStore]
    R --> L[VectorDocumentLookup]
    M --> V
    M --> U[VectorDocumentWriter]
    L --> P[PGvector native adapter]
    U --> P
    V --> P
    P --> DB[(PostgreSQL + PGvector)]
```

In this structure:

- `VectorStore` handles standard operations provided by Spring AI.
- `VectorDocumentLookup` handles get-by-ID, list-by-source, and pagination.
- `VectorDocumentWriter` can add explicit upsert or native writes if update semantics require strict guarantees.
- `RetrievalService` orchestrates semantic search, exact lookup, filtering, and reranking.
- Controllers accept business requests and return DTOs; they never call SQL or native clients directly.

You do not need to create every interface upfront. Add custom ports only when requirements exceed the common contract or demand specific semantics. If semantic search and delete-by-ID suffice, `VectorStore` alone may be enough.

## 11. Keeping Data Consistent Between VectorStore and Native Repositories

When two access paths touch the same vector table, align on:

- **Schema:** table name, ID, content, metadata, embedding columns, data types, and migrations.
- **IDs:** identical ID generation rules across `VectorStore` and the native repository.
- **Metadata:** identical key names and data types; avoid writing numbers from one side and reading strings from the other.
- **Embeddings:** every content update must regenerate the corresponding vector with the exact model and dimensions.
- **Transactions:** distinguish which steps are database-atomic versus remote provider calls.
- **Deletions:** delete exact chunk IDs or source/version scopes without risking cross-tenant deletions.
- **Indexes:** native queries need indexes matching the filters, sorts, and search operators used.

Do not let multiple modules write directly to the vector table without a single owner governing schema and sync rules. A native write that bypasses metadata normalization or embedding rules can leave records readable by `VectorStore` yet broken in retrieval.

## 12. Security When Using Native Queries

Native queries unlock capabilities while introducing security responsibilities:

- Use bind parameters for input values; never concatenate user-supplied IDs, tenants, or filters into SQL.
- Table/column names and dynamic clauses must come from controlled config or allowlists, as SQL identifiers cannot be bound like scalar values.
- Enforce tenant and ACL predicates server-side for both semantic search and exact lookup.
- Avoid returning raw vectors, internal metadata, or sensitive source URIs unless required by the client.
- Apply least-privilege database roles; if an account only performs lookups, deny update/delete permissions.
- Audit updates and deletions, capturing actor, source ID, version, and affected chunk count.

For ID-based lookups, unpredictable IDs do not replace authentication and authorization. A user who knows a `chunkId` must still pass source read authorization before receiving content.

## 13. Testing the Contract and Adapter-Specific Behavior

Because native behavior varies by backend, maintain two test suites:

**Contract tests for common operations:**

| Test | Expected Result |
|---|---|
| Add a Document | Document is persisted and searchable |
| Similarity search | Relevant content is returned in top K |
| Metadata filter | Only data matching the predicate is returned |
| Delete by ID | Document no longer appears in subsequent queries |
| ID and metadata | Identifiers and required metadata are preserved |

**Adapter-specific tests for operations beyond the contract:**

- Lookup by ID returns the exact single record or `Optional.empty()`.
- Listing by source/version paginates deterministically without duplicates or gaps.
- Upsert updates content, metadata, and embedding in sync.
- Retries after timeouts do not create unintended duplicate records.
- Deleting by source/version does not affect other tenants or sources.
- Hybrid queries enforce identical ACL filters across all branches.
- Native schema and indexes remain compatible after migrations or adapter upgrades.

Run contract tests against every vector store your application supports. Do not rely solely on mocking the interface, as mocks cannot expose differences in filter syntax, upsert semantics, pagination, or adapter metadata mapping.

## 14. Common Pitfalls

| Symptom | Possible Cause | Resolution |
|---|---|---|
| No `getById` method on `VectorStore` | Common contract lacks universal exact lookup | Add a dedicated repository/adapter |
| Semantic search misses a known ID | Using top-K instead of exact lookup | Query by primary key through a repository |
| `add` fails to update existing records | Adapter does not guarantee upsert on duplicate IDs | Verify semantics and use native upsert or versioning |
| New content uploaded but results reflect old text | Updated content without regenerating embedding | Update content and vector in one coordinated workflow |
| Listing by source drops or duplicates pages | Pagination lacks deterministic sort order | Use keyset/cursor pagination with a unique tie-breaker |
| Native query reads wrong metadata types | Inconsistent JSON/JSONB mapping | Standardize JSON mapper and metadata data types |
| Native SQL breaks adapter after upgrade | Internal schema changed | Manage schema/versions and run contract tests on upgrades |
| ID lookup leaks another tenant's data | Missing ACL check in repository | Resolve tenant from principal and enforce server-side filter |

## 15. Key Takeaways

- `VectorStore` fits adding documents, semantic search, and common operations supported by adapters.
- Exact ID lookup, listing by source, pagination, upsert, and hybrid search may require dedicated APIs.
- Never use semantic top-K to emulate exact lookups or full dataset scans.
- `add` does not implicitly mean upsert; always verify adapter behavior.
- When updating content, regenerate matching embeddings and keep metadata synchronized.
- Encapsulate native access inside repositories/adapters; keep SQL and native clients out of controllers.
- Test both the shared contract and backend-specific behavior against real stores, especially filters, pagination, updates, and deletions.

By cleanly separating the common contract from backend-specific capabilities, a Spring AI application preserves `VectorStore` flexibility while meeting production requirements for data management, exact lookups, and reliable updates.
