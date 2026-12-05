# Ingesting Markdown and PDF Document Sets with Citations, Page Numbers, and Versioning

In the **SPRING_AI_EMBEDDINGS_VECTOR_STORE** module, Spring AI uses **EmbeddingModel** to convert content into vectors and **VectorStore** to store, filter, and search by semantic similarity. This hands-on practice builds an ingestion pipeline for two common document formats: Markdown and PDF. Each chunk is stored with its source information, position within the document, and version so retrieved results can trace accurately back to the original file.

In a RAG system, answering the content correctly is not enough. Readers need to know which document the answer came from, which version, and where in the document it appears. For PDFs, the position is typically the page number. For Markdown, documents have no stable page concept, so you need to store the heading path and line range or anchor. If this information is not preserved during extraction, the application can barely reconstruct it accurately once the content has been split and placed into the VectorStore.

## 1. Expected Outcomes

After completing this practice, the pipeline can:

1. Accept a directory of Markdown and PDF documents.
2. Generate a stable identifier for each source and an immutable version for each content change.
3. Extract PDFs page by page; extract Markdown by headings and line positions.
4. Split content into chunks while preserving the source segment's locator.
5. Attach metadata to each Document before calling VectorStore.
6. Generate embeddings and store vectors together with content, metadata, and chunk identifiers.
7. Retrieve relevant chunks and display citations containing document name, version, and page or heading/line numbers.
8. Ingest a new version without mixing old and new results or losing traceability.

An illustrative directory structure:

~~~text
knowledge/
  operations/
    deployment-guide.md
    incident-response.pdf
  product/
    vector-search.md
    architecture.pdf
~~~

Markdown and PDF files in this example are source documents. The application should not rely on filenames to determine access permissions or versions. Manage those attributes in a controlled source catalog or manifest.

## 2. Designing Metadata and Source Locator Rules

Metadata is the most critical piece for producing trustworthy citations. Define a metadata contract before building parsers and chunkers.

| Metadata Field | Meaning | Example |
| --- | --- | --- |
| source_id | Stable identifier of the document across versions | doc-ops-1042 |
| source_title | Display name of the document | Incident Response Guide |
| source_type | Source format | pdf or markdown |
| source_uri | Internal reference to the source | source://operations/incident-response |
| source_version | Immutable version of the content | v3 or revision ID |
| content_sha256 | Hash of the normalized source content | Hex-encoded SHA-256 |
| tenant_id | Data scope | tenant-a |
| page_number | Physical page number in the PDF, 1-based | 12 |
| printed_page_label | Printed page label in the document if identifiable | 10 |
| heading_path | Heading path in Markdown | Operations > Recovery |
| line_start / line_end | Line range in Markdown | 80 / 112 |
| chunk_index | Chunk position within the current locator | 2 |
| chunk_id | Stable identifier of the chunk | SHA-256 or deterministic UUID |
| parser_version | Extractor version | pdf-parser-2 |
| chunker_version | Chunking rules version | token-chunker-3 |
| embedding_model | Model that generated the vector | Model name and revision |
| embedding_dimensions | Vector dimensionality | 1536 |
| ingest_batch_id | Ingestion batch identifier | batch-2026-11-01-01 |

Not every field needs to be returned to users. Some fields like tenant ID, internal URI, storage path, and hashes are for operations only. When displaying citations, the application should fetch the source title and a safe link from the source catalog after checking access permissions.

### Locator Rules for PDF

PDFs are extracted page by page. Every text segment after extraction must retain the physical page number in the file, starting from 1. Do not use the printed footer page number as the sole locator key because documents may have cover pages, Roman-numeral front matter, or printed numbering that starts from a different offset.

Example metadata:

~~~yaml
source_type: pdf
source_id: doc-ops-1042
source_version: v3
page_number: 12
printed_page_label: "10"
~~~

If a single PDF page is split into multiple chunks, all chunks keep the same page_number and get their own chunk_index. For chunks that cross page boundaries, the citation must represent page_start and page_end; in this practice, we choose to split independently per page so the locator stays simple and exact.

Scanned PDFs may lack a text layer. In that case, run OCR before chunking. Record the parser/OCR version and OCR status in the manifest so you can explain why extracted content differs across ingestion runs. Never infer page numbers from the number of OCR segments.

### Locator Rules for Markdown

Markdown does not have stable page numbers. Citations should use the heading path and line range of the original content. If the document is managed in Git, you can include the commit or revision so readers open the exact version.

~~~yaml
source_type: markdown
source_id: doc-product-203
source_version: "git:8a4c21d"
heading_path: "Vector Search > Metadata Filter"
line_start: 80
line_end: 112
~~~

The parser should inspect Markdown structure to recognize headings and source spans. If the chunker splits a section further, compute separate line_start and line_end values for each chunk based on the paragraph's source span. Storing only the section's heading without the chunk's position makes citations too broad. If the parser cannot provide reliable line positions, use the heading path and a stable anchor, and state clearly that the citation omits line numbers.

## 3. Managing Document Identity and Versioning

Separate document identity from version:

- **source_id** stays the same when the same document is updated.
- **source_version** changes when the source content or its representation is released as a new version.
- **content_sha256** verifies the input content of the version.
- **chunk_id** identifies a chunk within a specific version and locator.

If the source comes from Git, the commit hash can serve as source_version. If it comes from a document management system, use the revision ID issued by that system. For files without a revision, you can use the SHA-256 of the raw bytes or content normalized according to a documented rule. Do not use the ingestion timestamp as the content version because the same file may be re-ingested multiple times without changes.

A chunk ID can be derived from the combination of tenant, source_id, source_version, locator, chunk_index, and a hash of the chunk text. This ensures retries of the same version produce the same ID while avoiding accidental overwrites of chunks from another version. The hash function must use a canonical input representation with explicit delimiters and unambiguous field ordering.

Manage version status in a manifest:

| Status | Meaning |
| --- | --- |
| STAGING | Version created and currently being extracted/chunked |
| INDEXING | Generating embeddings and writing to VectorStore |
| VALIDATED | Verified page counts, chunks, metadata, and searchability |
| ACTIVE | Version permitted for serving live queries |
| RETIRED | Older version no longer served but retained per policy |
| FAILED | Ingestion run failed and requires cleanup or recovery |

Do not mark a version ACTIVE as soon as vector writes begin. Only transition status after the entire document has been processed, chunk counts are reconciled, and all required checks pass. The source catalog is the source of truth for which version is active; metadata in VectorStore supports filtering and traceability, but should not be the sole authority for access control.

## 4. Preparing Parsers for Markdown and PDF

The pipeline should expose a unified interface returning text segments alongside their locators. Each format has its own parser:

- The Markdown parser reads headings, paragraphs, code blocks, and source spans; it preserves heading paths and line ranges.
- The PDF parser reads each page independently and retains the page number; if OCR is needed, it processes page by page and records OCR status.
- Both parsers normalize encoding, drop empty content, and keep source name and version in a shared metadata layer.

You can use appropriate readers in the Spring AI ecosystem or adapters built on Markdown/PDF libraries. The mandatory requirement is that the adapter must return the original locator. If a reader only returns flat text, add a parser that preserves source spans before feeding data into the chunking step.

A minimal data model:

~~~java
import java.util.Map;

public record ExtractedSegment(
        String text,
        Map<String, Object> locator) {
}

public record ChunkPart(
        String text,
        int index,
        int startOffset,
        int endOffset,
        Map<String, Object> locator) {
}

public record SourceDescriptor(
        String sourceId,
        String title,
        String type,
        String uri,
        String version,
        String contentSha256,
        String tenantId) {
}
~~~

Example of a PDF parser returning one ExtractedSegment per page:

~~~java
List<ExtractedSegment> extractPdfPages(Path pdfFile) {
    List<ExtractedSegment> pages = new ArrayList<>();
    // Use a PDF reader or PDFBox to extract each page.
    // pageNumber must be the 1-based physical index in the file.
    for (int pageNumber = 1; pageNumber <= pageCount(pdfFile); pageNumber++) {
        String text = extractPageText(pdfFile, pageNumber);
        if (text != null && !text.isBlank()) {
            Map<String, Object> locator = new HashMap<>();
            locator.put("page_number", pageNumber);
            pages.add(new ExtractedSegment(text, Map.copyOf(locator)));
        }
    }
    return pages;
}
~~~

The pageCount and extractPageText functions represent the adapter for the chosen PDF library. Even when using a PDF reader that returns per-page Documents directly, inspect the reader's page number metadata and normalize it to the application's 1-based convention. Never assume every library uses the same field name or page numbering scheme.

For Markdown, the parser should return one ExtractedSegment per section or paragraph with a source span. For instance, a section's locator can include heading_path, line_start, and line_end. If a section is too long, the chunker splits it further and computes specific locators for each part. Preserve heading order so parent heading context is not lost.

## 5. Chunking While Preserving Locators

Chunk after determining PDF page boundaries or Markdown source spans. For PDFs, do not merge text from page 12 and page 13 into the same chunk if the application requires exact single-page citations. For Markdown, you can split within a section, but each chunk must retain the line range or anchor of that text segment.

Parameters to manage:

- chunk size measured in tokens matching the model's tokenizer;
- overlap large enough to preserve context without inflating cost unnecessarily;
- chunker version to reproduce results when rules change;
- minimum size threshold to avoid embedding overly short or noisy snippets;
- maximum chunk count per document to detect anomalous files.

Document creation code illustrating how to merge source metadata, locators, and chunks:

~~~java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.VectorStore;

public final class SourceIngestionService {

    private final VectorStore vectorStore;
    private final Chunker chunker;

    public SourceIngestionService(VectorStore vectorStore, Chunker chunker) {
        this.vectorStore = vectorStore;
        this.chunker = chunker;
    }

    public void index(
            SourceDescriptor source,
            List<ExtractedSegment> segments,
            String parserVersion,
            String chunkerVersion,
            String embeddingModel,
            int embeddingDimensions,
            String ingestBatchId) {

        List<Document> documents = new ArrayList<>();

        for (ExtractedSegment segment : segments) {
            if (segment.text() == null || segment.text().isBlank()) {
                continue;
            }

            List<ChunkPart> parts = chunker.split(segment);
            for (ChunkPart part : parts) {
                if (part.text() == null || part.text().isBlank()) {
                    continue;
                }

                Map<String, Object> metadata = new HashMap<>(part.locator());
                metadata.put("source_id", source.sourceId());
                metadata.put("source_title", source.title());
                metadata.put("source_type", source.type());
                metadata.put("source_uri", source.uri());
                metadata.put("source_version", source.version());
                metadata.put("content_sha256", source.contentSha256());
                metadata.put("tenant_id", source.tenantId());
                metadata.put("parser_version", parserVersion);
                metadata.put("chunker_version", chunkerVersion);
                metadata.put("embedding_model", embeddingModel);
                metadata.put("embedding_dimensions", embeddingDimensions);
                metadata.put("ingest_batch_id", ingestBatchId);
                metadata.put("chunk_index", part.index());
                metadata.put("chunk_id", stableChunkId(source, part));

                String documentId = (String) metadata.get("chunk_id");
                documents.add(new Document(documentId, part.text(), metadata));
            }
        }

        if (!documents.isEmpty()) {
            // VectorStore calls EmbeddingModel to generate vectors and then stores the Documents.
            vectorStore.add(documents);
        }
    }

    private String stableChunkId(SourceDescriptor source, ChunkPart part) {
        // Compute SHA-256 from tenant, source, version, locator, index, and content hash.
        // canonicalize/hash functions are implemented according to the application's rules.
        return sha256Hex(canonicalize(source, part));
    }

    private String canonicalize(SourceDescriptor source, ChunkPart part) {
        StringBuilder value = new StringBuilder();
        appendField(value, source.tenantId());
        appendField(value, source.sourceId());
        appendField(value, source.version());
        appendField(value, Integer.toString(part.index()));
        new TreeMap<>(part.locator()).forEach((key, item) -> {
            appendField(value, key);
            appendField(value, String.valueOf(item));
        });
        appendField(value, sha256Hex(part.text()));
        return value.toString();
    }

    private void appendField(StringBuilder target, String value) {
        target.append(value.length()).append(':').append(value);
    }

    private String sha256Hex(String value) {
        try {
            byte[] digest = MessageDigest.getInstance("SHA-256")
                    .digest(value.getBytes(StandardCharsets.UTF_8));
            return HexFormat.of().formatHex(digest);
        }
        catch (NoSuchAlgorithmException ex) {
            throw new IllegalStateException("SHA-256 is unavailable", ex);
        }
    }

    public interface Chunker {
        List<ChunkPart> split(ExtractedSegment segment);
    }
}
~~~

This is an integration skeleton: the application must implement Chunker, the parsers, and the SHA-256 function according to the chosen tokenizer, libraries, and locator rules. In real deployments, validate locator metadata before writing; fields such as tenant_id, source_id, and source_version must be issued by the server/source catalog, never accepted arbitrarily from file contents or user requests.

When using the Document constructor with an explicit ID, check the API of the Spring AI version you are using. If a VectorStore backend generates IDs itself or does not support application-supplied IDs, store chunk_id in metadata and maintain a manifest table mapping chunk_id to the actual VectorStore ID. Never assume all backends share the same upsert semantics.

## 6. Batch Writing to VectorStore and Controlling Integrity

A large document can produce hundreds or thousands of chunks. Do not hold all contents and vectors in memory for large corpora. Process in bounded batches—for example, a few dozen to a few hundred Documents depending on request limits, token limits, and provider capacity. Tune batch size by measuring throughput, error rate, memory usage, and model limits.

The ingestion workflow should keep a manifest recording:

- source_id, source_version, and content_sha256;
- parser_version, chunker_version, embedding_model, and dimensions;
- number of pages or sections extracted;
- expected chunk count, written chunk count, and failed chunk count;
- ingest_batch_id, start/end timestamps, and status.

Each batch should be marked successful only after the VectorStore confirms the operation. If a timeout leaves the write outcome ambiguous, reconcile the written chunk_ids or IDs before retrying. Deterministic IDs help retries recognize the same chunk; however, whether repeated writes create duplicates or overwrite depends on the backend. Verify the specific VectorStore's semantics and never treat add as guaranteed upsert.

Do not promote a version to ACTIVE when only part of the batches succeeded. If ingestion fails midway, keep the status as FAILED or INDEXING so you can resume from the manifest, or delete chunks belonging to ingest_batch_id and re-run using an idempotent flow. Never delete the active version's data before the new version has been validated.

## 7. Retrieving and Building Citations

When queried, VectorStore returns matching Documents along with their metadata. The application needs to convert that metadata into a structured citation object before generating an answer.

Display rules:

- PDF: document title, version, and physical page number; optionally also show the printed page label.
- Markdown: document title, version or commit, heading path, and line range if available.
- Without a reliable locator: display only document-level attribution and mark that no specific position is available.
- Without source metadata: route the result to an inspection queue or exclude it from citation-backed answer generation.

Example citation output:

~~~text
[C1] Incident Response Guide.pdf, version v3, PDF page 12
[C2] vector-search.md, revision git:8a4c21d,
     section "Vector Search > Metadata Filter", lines 80-112
~~~

A straightforward processing flow:

~~~java
List<Document> matches = vectorStore.similaritySearch(userQuery);

List<RetrievedEvidence> evidence = new ArrayList<>();
for (int i = 0; i < matches.size(); i++) {
    Document document = matches.get(i);
    Map<String, Object> metadata = document.getMetadata();

    // Verify tenant, access permissions, and ACTIVE version before use.
    authorizationService.assertReadable(metadata, authenticatedPrincipal);

    String citationId = "C" + (i + 1);
    Citation citation = citationFactory.fromMetadata(citationId, metadata);
    evidence.add(new RetrievedEvidence(citation, document.getText()));
}

String context = evidence.stream()
        .map(item -> "[" + item.citation().id() + "] "
                + item.citation().locator() + "\n" + item.text())
        .collect(Collectors.joining("\n\n"));
~~~

Types such as RetrievedEvidence, Citation, citationFactory, and authorizationService are application components. The example illustrates the processing order: retrieve, check permissions and version, generate citation IDs, and only then build the context sent to the chat model. If you need to filter by tenant or source_version during the query itself, construct the filter server-side from the principal and source catalog; never treat client-supplied filters as authorization proof.

The chat model can be instructed to return citation IDs such as C1 or C2. After receiving the response, the backend must verify that every cited ID belongs to the evidence set that was provided. The backend builds the final source list itself from verified metadata. Never let the model invent URLs, filenames, page numbers, or versions, as those values may be hallucinated.

For sensitive documents, citations should not expose filesystem paths or storage URLs containing tokens. Use application-controlled reference endpoints that re-verify permissions when the user opens the source.

## 8. Ingesting a New Version Without Losing Traceability

Suppose incident-response.pdf is updated from v3 to v4. Do not overwrite the version metadata of old chunks, because when auditing past answers, the application must know what content was actually used.

Version replacement workflow:

1. Create a new manifest with the same source_id, the new source_version, and the new content_sha256; status STAGING.
2. Extract the PDF by page or Markdown by heading/line; record parser_version.
3. Chunk the content, generate chunk_ids under the new version, and record the expected chunk count.
4. Write vectors in batches; update success and failure counts in the manifest.
5. Validate page/section counts, locators, required metadata, chunk count, and searchability.
6. Transition the new version to ACTIVE and update the source catalog in a controlled operation.
7. Transition the old version to RETIRED; retain it per the retention policy and delete it only when traceability is no longer required.

If the backend does not support transactions spanning both the manifest and VectorStore, use transitional states and recovery mechanisms. For example, point the source catalog to the new version only after all batches confirm. Queries during cutover read only the published ACTIVE version. Define how in-flight requests are handled when the active version changes.

When the parser or chunker changes while source content stays the same, consider creating a new pipeline revision. The parser_version and chunker_version metadata help explain why chunk counts, boundaries, and citations differ. If the embedding model or dimensions change, create a separate generation so vectors from incompatible embedding spaces are never mixed.

## 9. Inspecting Data in PGvector

If using a PGvector schema with a JSON/JSONB metadata column, you can inspect chunk distribution by source and version. Adjust table/column names to match your actual configuration:

~~~sql
SELECT
    metadata ->> 'source_id' AS source_id,
    metadata ->> 'source_version' AS source_version,
    metadata ->> 'source_type' AS source_type,
    COUNT(*) AS chunk_count
FROM vector_store
GROUP BY
    metadata ->> 'source_id',
    metadata ->> 'source_version',
    metadata ->> 'source_type'
ORDER BY source_id, source_version;
~~~

Find PDF chunks missing a page number:

~~~sql
SELECT COUNT(*) AS missing_pdf_page
FROM vector_store
WHERE metadata ->> 'source_type' = 'pdf'
  AND metadata ->> 'page_number' IS NULL;
~~~

Find Markdown chunks missing a locator:

~~~sql
SELECT COUNT(*) AS missing_markdown_locator
FROM vector_store
WHERE metadata ->> 'source_type' = 'markdown'
  AND metadata ->> 'heading_path' IS NULL
  AND metadata ->> 'line_start' IS NULL;
~~~

These queries check metadata structure, not content accuracy. A present page_number can still be wrong if the parser uses 0-based indexing or printed page numbers. Spot-check several chunks against the actual source files. For large tables, consider indexing frequently filtered metadata fields and inspect the query plan before running full-table aggregation queries during peak hours.

## 10. Practical Testing

Prepare at least one Markdown file with multiple headings and one PDF with at least three pages. Create distinct synthetic canary strings in each source, such as MARKDOWN-CANARY-82A1 and PDF-CANARY-91B4. Never use real customer data or live secrets as test data.

| Scenario | Action | Expected Result |
| --- | --- | --- |
| Multi-section Markdown | Ingest a file with level-1, level-2 headings and multiple paragraphs | Each chunk keeps its corresponding heading path and line range |
| Multi-page PDF | Ingest a PDF with distinct content on pages 1, 2, and 3 | Chunks keep 1-based physical page_number |
| Scanned PDF page | Ingest a PDF without a text layer | OCR runs or the document is flagged as unextractable; no empty chunks created |
| Chunk overlap | Split a long section/page with overlap | Adjacent chunks share overlapping context while locators remain within the right section/page |
| Citation | Ask about content present on only one PDF page or Markdown heading | Citation points to the exact document, version, and locator |
| Same content, two tenants | Ingest two copies under different tenants | Each tenant's queries receive only authorized documents |
| Re-ingesting same version | Re-run the same ingest batch | No unintended duplicates; manifest reflects the same chunk set |
| Updating a document | Modify content, bump source_version, and re-ingest | New version is validated before becoming active; old version remains traceable |
| Parser change | Re-run the same source with a new parser_version | Manifest records the new pipeline revision and chunk count |
| Missing metadata | Intentionally omit page_number or heading_path in a fixture | Validation rejects publishing the version or routes chunks to a repair queue |

After ingestion, inspect a few chunks directly from each PDF page and each Markdown section. Open the exact version of the source and verify that the chunk text actually resides at the recorded locator. Then run queries, check citation IDs, and confirm the backend builds citations solely from metadata of authorized Documents.

## 11. Practice Completion Criteria

- [ ] At least one Markdown file and one PDF file are ingested.
- [ ] Every source has source_id, source_version, and content_sha256.
- [ ] PDFs are extracted by page and page_number is normalized to 1-based.
- [ ] Markdown retains heading path and line range or a stable anchor.
- [ ] Chunks never lose the locator of their origin.
- [ ] Every Document stores source metadata, parser/chunker version, and embedding model.
- [ ] chunk_id is stable within a version and distinguishes across versions.
- [ ] VectorStore accepts Documents and generates embeddings successfully.
- [ ] Queries return citations with valid source name, version, and locator.
- [ ] Backend verifies permissions and version before adding content to prompts or returning citations.
- [ ] Ingesting a new version preserves traceability of older versions.
- [ ] A manifest exists to reconcile page counts, chunk counts, successful batches, and errors.

## Conclusion

To produce reliable citations, source identity and locators must be preserved from extraction time—they cannot be accurately reconstructed after only chunk text remains. PDFs require physical page numbers; Markdown requires heading paths with line ranges or anchors. source_id and source_version manage the document lifecycle, while chunk_id and the manifest make ingestion reconcilable and recoverable. When this metadata travels alongside each Document into Spring AI VectorStore, the application can perform semantic retrieval and generate answers with verifiable citations.
