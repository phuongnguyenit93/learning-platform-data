# Preserving Source Metadata When Splitting a Document Into Multiple Chunks

In a **SPRING_AI_RAG** application, a single source document can be split into dozens or thousands of chunks before generating embeddings and writing them to a vector store. After splitting, each chunk must retain its link to the original document: which file it came from, which version, which tenant, which page or section, which ingestion run processed it, and where the source can be reopened.

If you store only the chunk content and its vector, the system may find a passage that looks relevant without knowing which document or location it belongs to. When you need to cite sources, expire outdated documents, delete data on request, or investigate wrong answers, missing metadata prevents the application from tracing back accurately. Therefore, source metadata must travel alongside the content throughout reading, normalization, splitting, embedding, storage, and retrieval.

## 1. Source Metadata Is the Document's Trail

Source metadata describes a document before splitting. For example, a file `security-policy-v3.pdf` might carry these attributes:

| Source Metadata | Example | Purpose |
| --- | --- | --- |
| `source_document_id` | `SEC-POLICY-001` | Stable identifier of the logical document |
| `source_version` | `3.0` | Source content version |
| `source_ref` | `repo://policies/security/SEC-POLICY-001` | Reference for looking up the original document |
| `source_filename` | `security-policy-v3.pdf` | File name for display and investigation |
| `source_checksum` | `sha256:...` | Detects whether the source file changed |
| `tenant_id` | `tenant-42` | Server-determined data scope |
| `language` | `vi-VN` | Content language |
| `ingestion_run_id` | `ing-2026-11-28-001` | Pipeline run that processed the document |
| `ingested_at_epoch_ms` | `1795852800000` | Timestamp when ingested into the system |

After splitting, each chunk needs its own metadata such as `chunk_index`, `chunk_count`, `chunking_version`, and `chunk_id`. Some source metadata is copied onto every chunk so each chunk can be filtered independently. Other metadata, such as character offsets or page coordinates, may need to be recomputed per chunk.

```mermaid
flowchart TD
    A[Source document] --> B[Source Document + metadata]
    B --> C[DocumentTransformer / TokenTextSplitter]
    C --> D1[Chunk 0 + source metadata + chunk metadata]
    C --> D2[Chunk 1 + source metadata + chunk metadata]
    C --> D3[Chunk n + source metadata + chunk metadata]
    D1 --> E[Embedding]
    D2 --> E
    D3 --> E
    E --> F[Vector store]
    F --> G[Retrieve chunk]
    G --> H[Look up source and location metadata]
    H --> I[Answer and citations]
```

## 2. Distinguishing Source Metadata From Chunk Metadata

Do not lump all attributes into a single undifferentiated bucket. Two layers of metadata answer two different questions:

| Group | Question Answered | Common Fields |
| --- | --- | --- |
| Source | Which document and revision did the chunk come from? | `source_document_id`, `source_version`, `source_ref`, `source_checksum`, `tenant_id`, `language` |
| Source Location | Where inside the document does the chunk content sit? | `page_number`, `page_start`, `page_end`, `section_path`, `heading_path`, `char_start`, `char_end` |
| Chunk | Which part is this chunk within the chunk set? | `chunk_id`, `chunk_index`, `chunk_count`, `parent_document_id` |
| Pipeline | Which process produced this chunk? | `ingestion_run_id`, `chunking_strategy`, `chunking_version`, `embedding_model` |

For example, `source_document_id = SEC-POLICY-001` is identical across every chunk of the document. `chunk_index` changes per chunk. `chunking_version` stays constant within a given indexing pass, but changes when splitting rules are upgraded. `page_number` is accurate only if source content is split at the page level or the splitter can map each chunk to its page position.

Keeping these two layers distinct lets the system answer both "which document is this?" and "which part of the document is this?" Storing only `source_filename` is insufficient because two different documents can share a file name, files can be renamed, and one document can have multiple versions.

## 3. Spring AI Document and Metadata Copying

In Spring AI, a `Document` holds text or media content, a unique ID, and a metadata map. `DocumentReader` creates `Document`s from data sources; `DocumentTransformer` transforms lists of `Document`s; `VectorStore` persists processed `Document`s.

`TokenTextSplitter` is a `DocumentTransformer`. According to the Spring AI 2.1.0 documentation, metadata from the source `Document` is preserved and copied onto the chunks produced from that `Document`. Therefore, fields such as `source`, `source_ref`, `tenant_id`, `source_version`, or `language` present on the `Document` before splitting will appear on the output chunks. The splitter does not automatically infer business-specific metadata like `chunk_index`, `source_checksum`, `heading_path`, or `ingestion_run_id`; the application must add those fields if required by the workflow. <Link url="https://docs.spring.io/spring-ai/reference/api/etl-pipeline.html" title="Spring AI ETL Pipeline" />

Example source `Document` with metadata:

```java
Map<String, Object> sourceMetadata = Map.of(
        "source_document_id", "SEC-POLICY-001",
        "source_version", "3.0",
        "source_ref", "repo://policies/security/SEC-POLICY-001",
        "source_filename", "security-policy-v3.pdf",
        "source_checksum", "sha256:ab12cd34",
        "tenant_id", "tenant-42",
        "language", "vi-VN"
);

Document sourceDocument = new Document(
        "reader-doc-001",
        extractedText,
        sourceMetadata
);
```

When `sourceDocument` is passed into `TokenTextSplitter`, source metadata is copied into each chunk `Document`. This is a helpful mechanism for preserving provenance without manually re-attaching every field after each splitting step.

However, distinguish between **copied metadata** and **preserved ID**. A `Document`'s ID is the identifier of that specific object. Do not reuse the source `Document` ID as the shared ID for every chunk. Store the source ID in a dedicated field, then generate a unique, deterministic ID for each chunk before writing to the vector store. Spring AI `Document` supports constructing a `Document` with an explicit ID and metadata. <Link url="https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/document/Document.html" title="Spring AI Document API" />

## 4. Preparing Metadata Before Splitting

Source metadata should be attached before invoking the splitter. Waiting until after splitting to guess the source from text makes mapping chunks back to the right document error-prone, especially when a batch contains multiple documents with similar content.

A preparation step can perform:

1. Fetch `source_document_id`, `tenant_id`, version, and status from a trusted catalog or business system.
2. Obtain `source_ref`, file name, and positional info from the `DocumentReader` or extractor.
3. Compute a checksum of the file or normalized content to identify the revision.
4. Normalize language, document type, and ingestion timestamp.
5. Construct the source `Document` with complete metadata before splitting.

For example, when a reader returns a `Document` without business metadata, you can create a new `Document` carrying the enriched metadata:

```java
if (!readerDocument.isText() || readerDocument.getText() == null) {
    throw new IllegalArgumentException("A text Document is required for this splitter");
}

Map<String, Object> metadata = new HashMap<>(readerDocument.getMetadata());
metadata.put("source_document_id", sourceDocumentId);
metadata.put("source_version", sourceVersion);
metadata.put("source_checksum", sourceChecksum);
metadata.put("tenant_id", authenticatedTenantId);
metadata.put("language", languageTag);
metadata.put("ingestion_run_id", ingestionRunId);

Document sourceWithMetadata = new Document(
        readerDocument.getId(),
        readerDocument.getText(),
        Map.copyOf(metadata)
);
```

Variables such as `sourceDocumentId`, `sourceVersion`, `authenticatedTenantId`, and `sourceChecksum` must come from trusted data sources. If the reader returns a media `Document` instead of text, handle that media type appropriately before creating a text `Document`; do not call `getText()` on a media `Document`.

`Document` metadata in Spring AI uses `Map<String, Object>`, but values should be simple scalar types such as `String`, `Integer`, `Float`, or `Boolean` for vector database compatibility. Do not put `null` into the metadata map. If an optional field is absent, omit the field rather than storing `null` or an empty string that blurs the distinction from real values.

## 5. Splitting Documents and Adding Per-Chunk Metadata

After splitting, you need to know which source each chunk belongs to and its position within the chunk set. For a given source `Document`, take the chunk list, iterate by index, copy the metadata preserved by the splitter, and add chunk-specific fields.

The example below uses `TokenTextSplitter` from Spring AI 2.1.x. `sourceDocumentId`, `sourceVersion`, `tenantId`, and `sourceChecksum` are supplied by a trusted catalog or authenticated ingestion context:

```java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

import org.springframework.ai.document.Document;
import org.springframework.ai.transformer.splitter.TokenTextSplitter;

public class SourceAwareChunker {

    private static final String CHUNKING_VERSION = "token-700-overlap-70-v1";

    private final TokenTextSplitter splitter = TokenTextSplitter.builder()
            .withChunkSize(700)
            .withChunkOverlap(70)
            .withMinChunkSizeChars(250)
            .withMinChunkLengthToEmbed(5)
            .build();

    public List<Document> split(
            Document sourceDocument,
            String sourceDocumentId,
            String sourceVersion,
            String tenantId,
            String sourceChecksum) {

        if (sourceDocument == null || !sourceDocument.isText()
                || sourceDocument.getText() == null) {
            throw new IllegalArgumentException("A text source Document is required");
        }
        if (sourceDocumentId == null || sourceDocumentId.isBlank()
                || sourceVersion == null || sourceVersion.isBlank()
                || tenantId == null || tenantId.isBlank()
                || sourceChecksum == null || sourceChecksum.isBlank()) {
            throw new IllegalArgumentException("Source lineage fields are required");
        }

        List<Document> rawChunks = this.splitter.apply(List.of(sourceDocument));
        int chunkCount = rawChunks.size();
        List<Document> result = new ArrayList<>(chunkCount);

        for (int index = 0; index < chunkCount; index++) {
            Document rawChunk = rawChunks.get(index);
            Map<String, Object> metadata = new HashMap<>(rawChunk.getMetadata());

            // Trusted source fields are reassigned to preserve accurate lineage and tenant.
            metadata.put("source_document_id", sourceDocumentId);
            metadata.put("source_version", sourceVersion);
            metadata.put("source_checksum", sourceChecksum);
            metadata.put("tenant_id", tenantId);

            // These fields specifically describe the current chunk.
            metadata.put("parent_document_id", sourceDocumentId);
            metadata.put("chunk_index", index);
            metadata.put("chunk_count", chunkCount);
            metadata.put("chunking_version", CHUNKING_VERSION);

            String chunkId = sourceDocumentId + ":" + sourceVersion
                    + ":" + CHUNKING_VERSION + ":" + index;

            result.add(new Document(chunkId, rawChunk.getText(), Map.copyOf(metadata)));
        }

        return List.copyOf(result);
    }
}
```

This code builds IDs from the source document, version, chunking rule version, and chunk index. Consequently, two revisions of the same document or two splits under different rules will not accidentally collide on the same ID. In production systems, sanitize ID components or encode them before joining if they might contain delimiter characters. If running multiple indexes or embedding models in parallel, include `index_name` or `embedding_model_version` in the chunk key.

The example assumes a single source `Document` is split individually. If splitting a multi-document batch, keep each source associated with its corresponding chunk list; do not number chunks across the entire batch and lose `source_document_id`. Process each `Document` as shown, or use the copied source metadata to group chunks after the splitter returns.

## 6. Positional Metadata: Page, Section, and Offsets

Source metadata tells you which document a chunk came from, while citations often require knowing where inside the document the chunk resides. Common positional fields include:

| Field | Meaning |
| --- | --- |
| `page_number` | Page containing the content when the source `Document` represents one page |
| `page_start`, `page_end` | Page range containing the chunk |
| `section_path` | Section path, e.g., `Security > Access Control > API` |
| `heading_path` | Parent Markdown headings and the current heading |
| `char_start`, `char_end` | Character offsets within the normalized text of the source document |
| `token_start`, `token_end` | Token span in the content per the specified tokenizer |
| `element_id` | ID of the source table, figure, code snippet, or element |

If the reader creates one `Document` per PDF page, the `Document`'s page metadata can be copied to every chunk split from that page. For instance, if a long PDF page produces three chunks, all three carry `page_number = 12`; that is accurate page-level metadata.

If a source `Document` contains text spanning multiple pages, copying `page_start = 1` and `page_end = 20` onto every chunk only shows the range of the entire source, not which page a specific chunk sits on. `TokenTextSplitter` splits text by tokens and does not automatically map tokens back to pages. When exact citations are needed, split by page first before splitting each page, or use a custom splitter that tracks offsets and maps them to page boundaries.

Similarly, if a reader emits one `Document` for an entire Markdown file, every chunk could inherit the same document-level `heading_path`, which does not mean every chunk sits under the same heading. Split by heading first, attach `heading_path` to each section, and then split section content further.

Do not rely on `String.indexOf(chunkText)` to infer offsets after splitting if text contains repeated passages or overlap. The same sentence may appear multiple times in a document or across chunks; `indexOf` can return the wrong first match. If exact offsets are needed, the splitter must return both the text and start/end positions in the normalized text.

## 7. Preserving Metadata Across Multiple Transformers

An ETL pipeline may include multiple steps: content normalization, header/footer stripping, splitting, keyword or summary enrichment, and writing to the vector store. Each transformer needs a clear contract for preserving source metadata and adding new metadata.

```mermaid
flowchart LR
    A[DocumentReader] --> B[Normalize Transformer]
    B --> C[Structure Splitter]
    C --> D[TokenTextSplitter]
    D --> E[Metadata Enricher]
    E --> F[VectorStore]
    B -. preserves source_ref/version .-> C
    C -. preserves heading/page .-> D
    D -. adds chunk_index/id .-> E
```

Principles when chaining transformers:

- Each transformer should modify only the content it is responsible for and retain unrelated source metadata.
- When producing multiple new `Document`s, copy metadata from the parent `Document` to each child `Document`.
- High-trust source metadata such as `tenant_id`, `source_document_id`, `source_version`, and `source_checksum` must be controlled by the pipeline or catalog; never allow file contents to overwrite these values.
- Chunk-level metadata such as `chunk_index`, `char_start`, `char_end`, and `chunking_version` is added or recomputed at the splitting step.
- When a transformer merges multiple `Document`s into one, record the source list or appropriate lineage relationship; never pick one `source_document_id` arbitrarily as the sole source.

Spring AI's `TokenTextSplitter` preserves source metadata per the documentation. For custom transformers, explicitly construct a new metadata map from the parent `Document`'s metadata and add new fields. Never instantiate `new Document(text)` without metadata if downstream steps require provenance.

## 8. Preserving Metadata When Merging or Splitting Multiple Sources

Some pipelines build one chunk from multiple sources, such as merging adjacent segments for context or aggregating multiple records into a single `Document`. In this scenario, there is no longer a single parent source.

You can use one of the following approaches:

| Scenario | How to Represent Lineage |
| --- | --- |
| One chunk from one document | `source_document_id` and `source_version` |
| One chunk from one page or section | Add `page_number` or `section_path` |
| One chunk merged from multiple documents | Store `source_group_id` and a chunk–source relation table in the catalog |
| A summary derived from multiple chunks | Store `derived_from_ids` in a dedicated lineage store or a reference ID pointing to the source list |

Spring AI `Document` metadata should remain simple and vector-store friendly. If a chunk has hundreds of parent sources, do not stuff a huge object array into metadata and expect every adapter to filter on it. Persist many-to-many relationships in a catalog or dedicated lineage table, and store only a `lineage_ref` or `source_group_id` in vector store metadata for lookup.

## 9. Source Metadata and Data Protection

Metadata may contain internal file paths, customer IDs, usernames, permission groups, or sensitive data. Classify fields before writing to the vector store:

- **For filtering**: `tenant_id`, `access_group`, `status`, `language`, `document_version`, and effective timestamps. Permission values must be server-assigned.
- **For citations**: `source_document_id`, `source_version`, `page_number`, `section_path`, and `source_ref` mapped through an authorization-aware API.
- **For operations**: `ingestion_run_id`, `chunking_version`, `source_checksum`, ingestion timestamp, and pipeline status.
- **Omit from prompts unless needed**: internal file paths, credentials, tokens, personal data, or metadata irrelevant to the question.

Never trust metadata supplied by an uploader to determine tenant or access permissions. For instance, a file containing `tenant_id: tenant-admin` does not mean the uploader is authorized to write documents into that tenant. The backend must resolve the tenant from the security context and overwrite the trusted value before splitting.

Metadata also does not enforce authorization by itself. Before putting chunks into a prompt, the application must filter by tenant and ACL. When a user clicks a citation to open a document, the source endpoint must verify permissions again. A valid citation does not automatically mean the user is authorized to read the entire original document.

## 10. Validating Metadata After Splitting

Do not check chunk counts alone. Verify that every chunk retains the right source and required fields before calling embeddings or the vector store.

Example basic lineage validation:

```java
public void validateChunks(
        List<Document> chunks,
        String expectedSourceId,
        String expectedTenantId) {

    for (Document chunk : chunks) {
        Map<String, Object> metadata = chunk.getMetadata();

        if (!expectedSourceId.equals(metadata.get("source_document_id"))) {
            throw new IllegalStateException("Chunk lost its source document ID");
        }
        if (!expectedTenantId.equals(metadata.get("tenant_id"))) {
            throw new IllegalStateException("Chunk tenant metadata is invalid");
        }
        if (!metadata.containsKey("source_version")
                || !metadata.containsKey("source_checksum")
                || !metadata.containsKey("chunk_index")
                || !metadata.containsKey("chunk_count")) {
            throw new IllegalStateException("Required chunk metadata is missing");
        }
        if (chunk.getText() == null || chunk.getText().isBlank()) {
            throw new IllegalStateException("Empty chunk cannot be indexed");
        }
    }
}
```

In production, also verify:

- `chunk_id` is unique within the batch and target index.
- `chunk_index` falls in the range `0` to `chunk_count - 1`.
- `chunk_count` is consistent across chunks of the same source and revision.
- `source_checksum` and `source_version` match across all chunks of the same revision.
- `tenant_id`, ACL, and publication status match the catalog.
- Positional fields such as `page_number`, `section_path`, or offsets do not exceed source bounds.
- No metadata value is `null`, mistyped, or exceeds limits supported by the vector store.

If a chunk fails validation, quarantine the document or failing chunks according to your ingestion policy. Do not write a partial batch to the index and mark the document as successfully ingested if doing so leaves an incomplete chunk set.

## 11. Testing Metadata Preservation

Write unit tests for lineage enrichment functions and integration tests against the exact splitter/vector store adapter in use. A test suite can include:

| Case | Condition | Expected Result |
| --- | --- | --- |
| One source produces multiple chunks | `Document` has `source_document_id` and `source_version` metadata | All chunks retain both source fields accurately |
| Multiple sources in the same batch | Each source has distinct ID and checksum | No chunk carries another source's metadata |
| Chunk ID | Same source/version/chunking version/index | Generates identical ID idempotently |
| New version | `source_version` changes | Chunk IDs do not overwrite the old revision |
| New chunking rule | `chunking_version` changes | Can distinguish and rebuild a new index |
| Page metadata | One source `Document` maps to one page | Each chunk retains the correct `page_number` |
| Multi-page source | One source `Document` spans multiple pages | Does not assume a single page number pinpoints each chunk |
| Missing metadata | Missing `source_document_id` or checksum | Validation blocks writing to the vector store |
| Untrusted metadata | Input file declares a different tenant | Backend overrides with authenticated tenant or rejects ingestion |
| Custom transformer | Transformer creates new `Document`s | Source metadata is copied explicitly |
| Citation | Chunk is retrieved and mapped to `source_ref` | Opens the authorized document, version, and location |

A helpful test for `TokenTextSplitter` creates a source `Document` with `source_document_id`, `source_version`, `tenant_id`, and `source_ref`, splits it into multiple chunks, and verifies all chunks preserve identical values for those fields. Next, verify chunk-level fields carry distinct indices and non-colliding chunk IDs.

## 12. Common Mistakes When Preserving Metadata

| Symptom | Cause | Remediation |
| --- | --- | --- |
| Retrieval returns content without knowing its source | Reader or transformer omitted source metadata | Add metadata before splitting and validate after splitting |
| Chunks from two files share the same source ID | Metadata assigned at batch level instead of per `Document` | Process per source or rely on metadata copied from parent `Document` |
| All chunks share the same `Document` ID | Reusing source ID as chunk ID | Generate unique chunk IDs from source ID, version, chunking version, and index |
| Citation opens the right file on the wrong page | Document-wide page metadata copied to all chunks | Split by page first or use a splitter tracking page offsets |
| Metadata disappears after custom transformer | Instantiating new `Document` without copying metadata map | Copy parent metadata and add new fields |
| Tenant changes during ingestion | Trusting metadata from file or user payload | Assign tenant from security context and validate before indexing |
| Unable to delete all chunks of a revision | Missing source ID/version or unstable chunk IDs | Standardize lineage and track chunk relations in catalog |
| Metadata filter fails on a vector store | Adapter does not support the data type or filter operation | Use scalar types, verify adapter support, and write integration tests |

## 13. Implementation Workflow in a Spring AI RAG Project

1. Resolve the logical document ID, revision, and checksum from the catalog.
2. Read the document using `DocumentReader`, preserving reader-provided source metadata.
3. Add `source_document_id`, `source_version`, `tenant_id`, `language`, `source_ref`, and `ingestion_run_id` before splitting.
4. Choose a structure-aware or token-based splitting strategy suited to the content.
5. Run `DocumentTransformer` and verify source metadata is retained on every chunk.
6. Add chunk-level metadata such as ID, index, total chunk count, splitter version, and location.
7. Validate lineage, data types, access permissions, and positions before embedding.
8. Write validated chunks to the vector store.
9. At retrieval time, use metadata to filter by tenant, revision, status, and language.
10. When generating citations, map chunks back to source and location, then verify permission to open the document.

Every chunk must preserve its path from the source document through to vectors and retrieval results. When source metadata is copied accurately, chunk-specific metadata is added systematically, and transformers preserve lineage, a RAG application can cite sources accurately, reproduce ingestion runs, handle document updates or deletions, and investigate answer quality.

## References

- [Spring AI Reference — ETL Pipeline](https://docs.spring.io/spring-ai/reference/api/etl-pipeline.html): role of `DocumentReader`, `DocumentTransformer`, `TokenTextSplitter`, and how source metadata is copied to chunks.
- [Spring AI API — Document](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/document/Document.html): ID, text, metadata, constructors, and supported metadata types.
- [Spring AI API — TokenTextSplitter](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/transformer/splitter/TokenTextSplitter.html): API for token-based `Document` splitting.
