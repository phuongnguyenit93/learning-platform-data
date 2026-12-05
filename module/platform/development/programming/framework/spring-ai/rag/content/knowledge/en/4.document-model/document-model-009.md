# Standardizing the Document Format Across Reader, Transformer, and Retriever

In a Retrieval-Augmented Generation (RAG) application built with Spring AI, data typically flows through multiple components: a reader reads the source, transformers normalize and split content, a vector store indexes it, and a retriever returns relevant passages for a question. If each component invents its own data structure and metadata field names, the application loses links to the source document, struggles to produce citations, and becomes brittle whenever you swap a reader or vector database.

Spring AI uses `Document` as the shared data unit across many stages in this pipeline. A `Document` represents text content along with an identifier and metadata. However, sharing a single class is not enough to guarantee compatibility. The development team must align on the semantics of `id`, `text` content, metadata field names and data types, chunking rules, and how retrieval results map back to their origin.

This lesson explains how to design a stable `Document` contract across reader, transformer, and retriever; how to preserve metadata during transformations; and how to use that contract to support authorization, source citation, document updates, and RAG quality testing.

## 1. Document Is the Interchange Unit in the Pipeline

### 1.1. Three Data Parts That Must Be Standardized

In Spring AI, `Document` is the data type representing a piece of text content and associated metadata. Depending on the framework version, constructors or certain methods may change, yet the conceptual model typically has three parts:

- **ID:** identifier of the document or chunk within the pipeline and vector store.
- **Text:** text content extracted by the reader or produced by a transformer.
- **Metadata:** attributes describing provenance, location, version, permissions, and processing details.

A PDF document can be converted by a reader into a single `Document` for the whole file or multiple `Document` instances per page. Transformers further split each part into chunks. The vector store persists chunks along with embeddings and metadata. At retrieval time, the vector store returns the `Document` instances corresponding to the selected chunks.

```mermaid
flowchart LR
    A[Reader] -->|Source Document| B[Transformer]
    B -->|Chunk Document| C[VectorStore]
    C -->|Retrieved Document| D[Retriever]
    D --> E[Context and citations]
```

The crucial point is that every component must agree on the exact semantics of the data. For example, if a reader writes `sourceId` while a transformer preserves only `fileName`, the retriever cannot reliably determine which document a chunk belongs to. If a transformer generates new IDs without retaining `parentDocumentId`, the application may lose the link between chunks and the source document.

### 1.2. Content Contract

`text` should contain the content genuinely useful for search and answer generation. Content should be normalized just enough to eliminate meaningless variations such as inconsistent whitespace or line breaks. However, normalization must never strip meaningful structure: headings, clause numbers, error codes, units, column labels, or field delimiters.

Do not mix operational artifacts such as API keys, temporary file paths, or parser objects into text. Such details do not aid retrieval and can leak internal implementation details when context is sent to the model.

For tabular data, `text` must preserve the relationship between values and field names. For instance, `"Q3, 125000, 8.4%"` is hard to interpret once separated from headers. It can be normalized to `"Quarter: Q3; Revenue: 125000 VND; Completion rate: 8.4%"`. For HTML, keep relevant titles and headings; for PDF, retain page numbers or section headings in metadata or inline text depending on your chunking strategy.

### 1.3. Identifier Contract

Every `Document` stored in the vector store needs a unique ID within its collection or index scope. The source document ID and chunk ID are two distinct concepts:

- `documentId` identifies the source document in the knowledge management system.
- `chunkId` identifies a specific indexed content segment.
- `parentDocumentId` or `sourceId` links the chunk back to the source document.

Chunk IDs should remain deterministic within the same ingestion version so update or delete operations can target exact records. One way to build IDs is by combining `documentId`, version, chunk ordinal, and a content fingerprint. Do not use a standalone ordinal index, because multiple documents share the same chunk indexes.

Illustrative representation:

```text
documentId = policy-hr-042
documentVersion = 7
chunkIndex = 3
chunkId = policy-hr-042:v7:chunk-0003
```

The example above illustrates a naming convention; real IDs can be hashed to avoid exposing internal details or to satisfy length limits. When content changes, the new version needs a distinct identifier so it does not accidentally overwrite records of an active version.

## 2. Designing a Unified Metadata Schema

Metadata bridges chunks, source documents, access permissions, and citations. Align on field names, data types, and meanings from the beginning, then enforce that schema across every reader and transformer.

A reference schema:

| Field | Suggested type | Scope | Purpose |
|---|---|---|---|
| `schema_version` | String | All documents | Metadata contract version |
| `document_id` | String | Source and chunk | Source document ID |
| `document_version` | String | Source and chunk | Content version |
| `chunk_id` | String | Chunk | Unique chunk ID |
| `chunk_index` | Integer | Chunk | Chunk ordinal within the document |
| `source_uri` | String | Source and chunk | Reference to the source document |
| `source_type` | String | Source and chunk | Source format such as `pdf`, `html`, `docx` |
| `page_number` | Integer | When paginated | Source page location |
| `section_path` | String | When structured | Heading or section path |
| `tenant_id` | String | Source and chunk | Organizational scope |
| `access_groups` | List or compatible filter format | Source and chunk | Groups authorized to access |
| `content_hash` | String | Source or chunk | Detect duplicate and changed content |
| `ingestion_id` | String | Source and chunk | Link to a specific ingestion run |
| `parser_version` | String | Source and chunk | Track reader/parser version |

The field names in the table are application conventions, not a mandatory list imposed by Spring AI. Choose metadata types according to the filtering and storage capabilities of your vector database. If the backend supports filtering only on scalars, you may need to normalize permission groups into separate fields or a clearly formatted string encoding. Never assume all backends handle lists, dates, or numeric types identically.

### 2.1. Distinguishing Source Metadata from Chunk Metadata

Source metadata describes the original document: ID, version, URI, MIME type, tenant, permission groups, and update date. Chunk metadata describes the derived segment: chunk ID, index, start/end offsets, and specific page or section.

When a transformer produces chunks, it inherits required source metadata and adds chunk metadata. Avoid blindly copying every metadata field. A field like `page_number` is accurate only if the chunk belongs to a single page; if a chunk spans multiple pages, store `page_start` and `page_end` or an appropriate location list. A `section_path` field must reflect the section that actually contains the chunk.

### 2.2. Data Types and Value Normalization

Metadata used in filters must have consistent types and formats. For example, never store `page_number` as an integer sometimes and as the string `"8"` other times; never store timestamps as ISO-8601 in one place and arbitrary date strings in another. Tenant and permission fields must originate from a trusted server-side source.

Avoid placing unstable values in metadata—such as temporary file paths, worker hostnames, or arbitrary runtime timestamps—if they do not serve queries. Operational observability fields can live in a separate logging system rather than bloating the vector store.

## 3. Reader: Producing Consistent Source Documents

A reader converts external formats into text and metadata. Whether using Tika, a PDF reader, an HTML reader, or a spreadsheet reader, outputs must map to the same contract.

An example internal model before converting to Spring AI:

```java
public record SourceDocument(
    String documentId,
    String version,
    String text,
    String sourceUri,
    String sourceType,
    Map<String, Object> metadata
) {}
```

The reader adapter is responsible for:

1. Accepting a verified source and checking its format.
2. Extracting text according to the reader's capabilities.
3. Normalizing encoding, line breaks, and whitespace while preserving important structure.
4. Attaching `documentId`, version, source URI, and location if available.
5. Reporting status if content is empty, truncated, or partially extracted.
6. Returning results conforming to the internal schema.

When converting `SourceDocument` into a Spring AI `Document`, the adapter constructs the ID and metadata map per the agreed convention. Check exact constructor/builder APIs against your project's Spring AI version; the snippet below illustrates the mapping idea:

```java
Map<String, Object> metadata = new HashMap<>(source.metadata());
metadata.put("schema_version", "1");
metadata.put("document_id", source.documentId());
metadata.put("document_version", source.version());
metadata.put("source_uri", source.sourceUri());
metadata.put("source_type", source.sourceType());

Document document = new Document(
    source.documentId() + ":source",
    source.text(),
    metadata
);
```

This snippet expresses the ID, text, and metadata contract. `Document` constructors or builders can vary across versions; use the API matching your actual dependency. Always copy metadata before adding entries to avoid mutating a shared map owned by the reader.

Readers do not decide access permissions. `tenant_id` and `access_groups` must come from the document management system or an authenticated use case. If a reader reads document text containing the line “tenant: finance”, never treat that text line as authorization metadata.

## 4. Transformer: Transforming Content Without Losing Lineage

A transformer accepts a list of `Document` instances and returns transformed documents. In Spring AI, `DocumentTransformer` and transformers such as `TokenTextSplitter` support this ETL pattern. Depending on the version, invocation may be via `apply`, `transform`, or an equivalent API; verify the contract for your project's version.

A conceptual pipeline:

```java
List<Document> sourceDocuments = reader.get();
List<Document> normalizedDocuments = normalizer.apply(sourceDocuments);
List<Document> chunks = textSplitter.apply(normalizedDocuments);
vectorStore.add(chunks);
```

This illustrates the order reader → normalization → chunking → storage. In a real application, check exact return types and APIs of each transformer in your Spring AI version.

### 4.1. Metadata Preservation Rules

Every transformer must clearly specify which fields are preserved, which are updated, and which are dropped. A safe baseline rule is:

- Preserve `document_id`, `document_version`, `tenant_id`, `access_groups`, `source_uri`, and `source_type`.
- Generate a fresh `chunk_id` for each chunk.
- Record `chunk_index` sequentially within the document.
- Preserve or recompute source location such as page, section, offset, or line range.
- Record `parent_document_id` or the input document ID to trace lineage.
- Recompute `content_hash` over the chunk text if that field is used for change detection.

Do not retain single-source location metadata if a transformer merges content from multiple sources and exact localization is lost. In that situation, store a list of sources or avoid merging across boundaries so inaccurate citations are never produced.

### 4.2. Metadata Must Travel with Its Corresponding Content

A common bug is creating chunks from text while copying metadata from the first document onto all chunks. When a reader emits multiple pages or multiple documents, this bug mislabels every chunk with the wrong `page_number`, `document_id`, or tenant.

The transformer must track the origin of each piece of content. If a chunk comes from one input document, it inherits that source's metadata. If a chunk spans multiple documents, either represent multi-source lineage explicitly or prevent merging across source boundaries.

### 4.3. Never Alter Security-Critical Metadata

Fields like `tenant_id`, `access_groups`, and `classification` are security data. Transformers may only preserve or transform them under explicitly defined rules. Never allow a transformer to infer permissions from text, prompts, or untrusted metadata. If permission data is missing or malformed, halt indexing or route the item to a quarantine state.

### 4.4. Example Transformer Attaching Chunk Metadata

The following example illustrates populating chunk metadata after a splitter has produced text segments. Token splitting is assumed to be handled by a dedicated transformer:

```java
List<Document> addChunkMetadata(
        Document source,
        List<String> chunkTexts) {

    List<Document> chunks = new ArrayList<>();
    Map<String, Object> sourceMetadata = source.getMetadata();
    String documentId = (String) sourceMetadata.get("document_id");
    String version = (String) sourceMetadata.get("document_version");

    for (int index = 0; index < chunkTexts.size(); index++) {
        Map<String, Object> metadata = new HashMap<>(sourceMetadata);
        String chunkId = documentId + ":" + version + ":" + index;

        metadata.put("parent_document_id", documentId);
        metadata.put("chunk_id", chunkId);
        metadata.put("chunk_index", index);

        chunks.add(new Document(chunkId, chunkTexts.get(index), metadata));
    }

    return chunks;
}
```

This is illustrative code, not a replacement for a token-aware splitter in all situations. In production, compute the chunk's location in the original content, ensure deterministic IDs, and verify source metadata matches the text slice. If your Spring AI version's `Document` API differs from the constructor above, adjust only the mapping in the adapter.

## 5. Vector Store: Storing and Returning the Same Contract

The vector store receives chunk documents, computes or receives embeddings, and stores content together with metadata according to backend capabilities. In Spring AI, `VectorStore` provides the common abstraction for adding and searching documents.

Example of storing chunks:

```java
vectorStore.add(chunks);
```

When writing data, ensure that:

- Chunk IDs are unique within the collection/index.
- Sufficient metadata is stored for permission filtering and citation construction.
- Metadata schema matches the filter types supported by the vector database.
- Embeddings are generated by a model compatible with the active collection.
- Updates and deletions can target the exact chunks by `document_id` and `document_version`.

Never rely solely on text matching to identify documents for deletion. Two documents can contain identical paragraphs yet belong to different tenants, versions, or permission scopes. Identifiers and source metadata disambiguate them.

### 5.1. Schema Versioning and Migration

When the metadata schema changes—for example, renaming `source` to `source_uri` or adding `tenant_id`—existing documents in the vector store may lack the new fields. Have a migration strategy:

1. Track the active schema version via `schema_version`.
2. Identify fields to add, rename, or change in type.
3. Update existing records or re-ingest from source documents.
4. Validate filters, retrieval, and citations on migrated data.
5. Switch the pipeline to the new schema only once required queries work properly.

When changing the embedding model or vector dimensions, migration usually requires a new index or collection and full re-embedding. Never mix vectors from incompatible models inside the same search space.

## 6. Retriever: Returning Traceable Results

When a user asks a question, the retriever constructs a query and searches for relevant chunks in the vector store. Results are typically `Document` instances containing stored text and metadata. The pipeline should convert those results into a clean structure for context assembly and citations.

```java
SearchRequest request = SearchRequest.builder()
    .query(question)
    .topK(5)
    .build();

List<Document> retrievedDocuments = vectorStore.similaritySearch(request);
```

This is a basic query example. In an authorized application, add tenant and access-group filters to `SearchRequest` using the syntax supported by your Spring AI version and vector store. Filters must be enforced during the query before content enters the context.

### 6.1. Normalizing Retrieval Results

The retriever should return results carrying enough details for downstream steps to understand the passage and its origin. You can map results to an internal type:

```java
public record RetrievedPassage(
    String chunkId,
    String documentId,
    String documentVersion,
    String text,
    String sourceUri,
    String location,
    Map<String, Object> metadata
) {}
```

During mapping, validate mandatory metadata. If a chunk lacks `document_id` or `source_uri`, the application might still use it for certain internal tasks, but must not fabricate citations. If version or permission metadata is invalid, discard the result or handle it per security policy.

Similarity scores or relevance scores may be provided differently across backends and retrieval APIs. Never assume every `Document` exposes an identical score field. If the pipeline needs scores for reranking or debugging, the adapter should return the score in an optional field of the internal result type and document the score source clearly.

### 6.2. Building Citations from Metadata

Citations must be generated from stored, verified metadata—never let the model invent URLs or page numbers. For example:

```text
Chunk: policy-hr-042:v7:chunk-0003
Document: HR Policy
Version: 7
Location: Page 8, section 3.2
Source: https://knowledge.example/policies/hr-042
```

The model can receive source tags such as `[S1]` and cite those tags in its answer. Upon receiving the response, the application maps `[S1]` to the corresponding `RetrievedPassage` and constructs links from metadata. If the model emits a non-existent tag, a citation checker must catch it and flag the response for review.

### 6.3. Prevent Metadata from Leaking into Answers

Metadata can contain internal details such as tenant IDs, access groups, repository names, or file paths. Pass into the prompt only fields necessary for the model to understand provenance, such as source tag, title, and passage content. Keep authorization attributes and internal identifiers on the application side for filtering and citation building.

## 7. Schema Conventions Across Stages

The table below shows how several fields evolve or are preserved across the document lifecycle:

| Field | Reader | Transformer | Vector store / Retriever |
|---|---|---|---|
| `document_id` | Generated or received from document management system | Preserved unchanged | Stored and returned |
| `document_version` | Received from trusted source | Preserved unchanged | Stored and used in version filtering |
| `chunk_id` | May not exist yet | Generated per chunk | Used as record ID and returned |
| `chunk_index` | Not yet assigned | Generated by chunk order | Stored and returned |
| `source_uri` | Attached from verified source | Preserved unchanged | Stored for citation building |
| `page_number` or `location` | Extracted if present | Preserved or computed per chunk content | Stored and returned |
| `tenant_id` | Added from management system | Preserved | Used for permission filtering |
| `access_groups` | Added from management system | Preserved | Used for permission filtering |
| `content_hash` | Computed for source if needed | Recomputed per chunk when needed | Supports duplicate or change detection |
| `schema_version` | Attached per active contract | Preserved | Used for compatibility checks |

This convention makes it easy to spot early when a field is dropped or changes type. Whenever you add a new transformer, update the contract and tests to prove required metadata survives the transformation step.

## 8. Common Mistakes When Standardizing Document

| Symptom | Possible cause | How to inspect |
|---|---|---|
| Citations cannot locate the document | Chunks missing `document_id` or `source_uri` | Inspect metadata after each transformer and after retrieval |
| All chunks point to the same page | Transformer copied `page_number` from the first input document | Inspect how the reader splits pages and how chunks are created |
| Overwriting chunks of another document | Chunk IDs rely solely on `chunk_index` | Verify uniqueness scoped by document and version |
| Stale documents appear in answers | Old versions not excluded or version filter is wrong | Inspect version metadata and re-indexing workflow |
| Retrieval returns wrong tenant | Permission metadata missing, wrong type, or filter not applied | Inspect stored metadata and actual executed filter query |
| Retrieval struggles on tabular content | Reader lost headers and column/row relationships | Inspect text before and after normalization |
| Vector store rejects metadata | Data type unsupported by backend | Inspect filter schema and adapter mapping |
| Unable to compare ingestion runs | Missing `ingestion_id`, parser version, or content hash | Inspect traces and operational metadata |

When investigating, capture a sample document at each boundary: reader output, after each transformer, actual payload written to the vector store, and retriever output. Compare `id`, `text`, and metadata to pinpoint the first stage that broke the contract. Redact sensitive content before saving samples or sharing logs.

## 9. Contract Testing the Document Model

Build a shared test suite covering reader, transformer, and retriever. The suite verifies schema invariants rather than testing each implementation solely in isolation.

Baseline checks:

- `id` is non-empty and unique across the indexed dataset.
- `text` is non-null; documents intended for embedding have eligible content.
- `schema_version` matches the active contract version.
- `document_id`, `document_version`, and `source_uri` are present when the source type requires citations.
- `tenant_id` and permission metadata have the right types and originate from trusted sources.
- Every chunk has `chunk_id`, `chunk_index`, and a link back to the source document.
- Page, section, sheet, or line locations accurately reflect the text segment.
- Mandatory metadata survives transformers and vector store write/read round-trips.

Example invariant check over a list of chunks:

```java
void assertChunkContract(List<Document> chunks) {
    Set<String> ids = new HashSet<>();

    for (Document chunk : chunks) {
        if (chunk.getId() == null || chunk.getId().isBlank()) {
            throw new IllegalStateException("Missing Document ID");
        }
        if (!ids.add(chunk.getId())) {
            throw new IllegalStateException("Duplicate Document ID");
        }
        if (chunk.getText() == null || chunk.getText().isBlank()) {
            throw new IllegalStateException("Chunk has no content");
        }
        if (!chunk.getMetadata().containsKey("document_id")) {
            throw new IllegalStateException("Chunk is missing document_id");
        }
    }
}
```

This snippet illustrates the validation pattern; getter method names may vary across Spring AI versions. In real tests, use your testing framework's assertions and additionally check metadata types, lineage, locations, and access permissions.

### 9.1. Contract Tests for Transformers

Given a source document with fixed metadata, run the transformer and verify:

1. Output contents are valid segments of the input content.
2. Every chunk retains the exact `document_id`, version, and tenant.
3. Each chunk has a distinct ID and accurate index.
4. Source location is not misassigned.
5. The transformer does not invent permissions or untrusted metadata.

### 9.2. Integration Tests for the Vector Store

Write a sample batch of chunks to a test vector store, query with a known question, and verify results retain the expected IDs and required metadata. Also test tenant filtering: a query for tenant A must never return chunks belonging to tenant B. This verifies both the metadata schema and how the adapter translates filters to the backend.

## 10. Operations and Safe Schema Evolution

The `Document` contract is part of persisted data, so schema changes must be managed like data migrations. Each ingestion should record `ingestion_id`, reader/parser version, transformer version, and `schema_version`. These fields identify which chunks were produced under which configuration.

When changing field names, metadata types, or ID generation rules:

1. Identify which readers, transformers, vector stores, and retrievers depend on the field.
2. Design a backward-compatible read path for the transition window or plan a re-index.
3. Run contract tests on sample data and integration tests against the vector store.
4. Verify permission filters, citations, and version-scoped deletions.
5. Monitor retrieval errors after cutting over to the new schema.

Never alter permission metadata in a way that leaves old chunks temporarily unprotected by filters. If re-indexing is needed, keep the old collection running with proper access policies until the new collection is verified and ready for cutover.

Metrics to monitor include rate of documents missing required metadata, duplicate chunk ID count, vector store write error rate, rate of retrievals failing to map back to sources, invalid citation count, and chunks rejected for permission or version mismatches. Log only IDs and necessary operational metadata; avoid logging full document text.

## 11. Hands-On Exercise

Suppose the system ingests a 12-page PDF policy document. The reader produces one document per page; a transformer splits each page into multiple chunks; the vector store persists chunks for the retriever to search.

Design the schema and verify the following requirements:

1. Select the fields needed to identify the source document, version, page, and chunk.
2. Define a chunk ID generation rule so two different documents can never overwrite each other.
3. Determine which metadata must be preserved during chunking and which metadata must be recomputed.
4. Describe how tenant and access groups flow from the document management system into retrieval filters.
5. Design a `RetrievedPassage` result carrying enough information to cite page and version.
6. Write a contract test that catches cases where a transformer drops `document_id` or misassigns `page_number`.

Next, replace the PDF reader with an HTML reader. Which fields remain unchanged? Which fields change meaning? A well-designed contract allows readers for different formats to produce outputs with consistent semantics while location metadata continues to reflect format-specific characteristics.

## Conclusion

Standardizing `Document` across reader, transformer, and retriever requires aligning on identifiers, content, and metadata schema. Readers create source documents with provenance; transformers create new chunks while preserving lineage, version, and permissions; vector stores persist the same contract; and retrievers return results carrying enough information to build context and citations. When schemas are versioned, strongly typed, and verified with contract tests, a Spring AI application can swap readers, transformers, or vector databases while preserving traceability and data protection.
