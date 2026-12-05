# Metadata for Titles, URLs, Page Numbers, and Section Locations

## How Does Metadata Make a Document Traceable?

In a Retrieval-Augmented Generation (RAG) application, the text content of a chunk helps the model understand and answer questions. However, text alone is usually not enough for the application to know which document the passage came from, which version it belongs to, which page it sits on, or whether the user has permission to view it.

Spring AI represents content entering the pipeline using **Document**. In addition to text, each Document can carry a set of key-value metadata. Metadata describes the origin and context of the content, supporting result filtering, version management, source citation display, and access control.

For the **SPRING_AI_RAG** module, metadata is part of the RAG data model that must be designed starting from document ingestion. The pipeline must not only find passages semantically close to the question; it also needs to retain information to identify where the passage came from, prove which sources support the answer, and deliver only data the user is permitted to access.

## A Document Consists of Content and Metadata

A Document has two main parts:

- **Text:** text content extracted or normalized from the source.
- **Metadata:** attributes describing the Document, such as title, source URI, page number, section location, version, and classification information.

For example, an excerpt from a guide document might have the content “The service must validate the token before processing requests” and metadata indicating that the passage belongs to the document “Integration Guide”, on page 12, in section “3.2 Authentication”.

In Spring AI, metadata is represented as a Map with string keys and object values. For example:

~~~java
import java.util.LinkedHashMap;
import java.util.Map;

import org.springframework.ai.document.Document;

Map<String, Object> metadata = new LinkedHashMap<>();
metadata.put("source_id", "integration-guide-v3");
metadata.put("title", "Service Integration Guide");
metadata.put("source_uri", "https://docs.example.org/integration-guide");
metadata.put("page_number", 12);
metadata.put("section_id", "3.2");
metadata.put("section_path", "3. Integration > 3.2 Authentication");

Document document = new Document(
        "The service must validate the token before processing requests.",
        metadata
);
~~~

The keys in the example are application-defined metadata conventions. Do not assume every DocumentReader, VectorStore, or provider automatically emits exact keys such as `title`, `page_number`, or `section_path`. Readers may use different key names, return different data types, or omit location information. The application should normalize metadata after reading documents so all data sources follow the same schema.

## Designing a Consistent Metadata Schema

A useful schema needs to answer: which document, which version, where the content sits, which scope it belongs to, and what information the UI needs to render citations.

The table below provides a suggested schema. Depending on the source type, some fields may not have values.

| Metadata key | Suggested value type | Purpose |
|---|---|---|
| `source_id` | String | Stable identifier of the document in the system |
| `title` | String | Human-readable name for display in results and citations |
| `source_uri` | String | Stable URI to open the document or original source |
| `document_version` | String | Version or revision of the document at ingestion time |
| `page_number` | Integer | Physical page number, 1-based convention, when the chunk falls on a single page |
| `page_start` | Integer | First physical page if the chunk spans multiple pages |
| `page_end` | Integer | Last physical page if the chunk spans multiple pages |
| `page_label` | String | Page label printed in the document, if different from the physical page number |
| `section_id` | String | Section code such as 3.2 or A.1.4 |
| `section_path` | String | Hierarchical heading path to locate the section in the document |
| `chunk_index` | Integer | Ordinal position of the chunk within a document and version |
| `tenant_id` | String | System-determined tenant scope for filtering data |
| `visibility` | String | Application-managed access classification, if business rules require it |

Standardize the naming, data types, and semantics of every key. For example, `page_number` should always be a 1-based integer; do not let one reader return 0-based page numbers while another returns 1-based numbers without normalizing. If you need to distinguish the physical PDF page number from the printed page number in the document, store `page_number` and `page_label` separately.

Not all vector stores fully support every metadata type or filter expression. Fields used for filtering should use simple, stable types such as strings, numbers, or booleans according to backend capabilities. Check length limits, data types, key names, and indexing support of the vector store in use. Nested object metadata or arbitrary structures may be stored inconsistently or be unfilterable.

## Attaching Titles and Source URIs

Titles help users recognize the source in result lists. URIs let the UI open the original document or corresponding document page. Both fields should be populated from trusted data sources during document ingestion.

For example:

~~~java
metadata.put("title", "System Operations Policy");
metadata.put("source_uri", "https://kb.example.org/policies/operations");
metadata.put("document_version", "2026-04");
~~~

Several principles when managing sources:

- Use a stable `source_id` to link chunks from the same document, even if the title changes.
- Store canonical URIs rather than temporary signed URLs, access tokens, or credentials in query strings.
- Keep the version or revision so you can identify which document was used when an answer was generated.
- If the document is an internal file, use an identifier or display-safe logical path; avoid exposing server absolute filesystem paths in citations.
- Normalize URLs and strip unnecessary tracking parameters, without removing parameters that actually identify the version or content.
- Validate allowed schemes and hosts before the UI renders clickable links.

Do not take `title` or `source_uri` from end-user-entered content and treat it as a verified source. For crawled or externally imported data, the application must determine the origin URL from the loader and apply a trusted-domain policy.

## Storing Page Numbers and Section Locations

Page numbers and section paths are crucial for readers to verify evidence. When extracting PDFs, the physical page number often differs from the page number printed in the footer because documents may include cover pages, tables of contents, or Roman numerals. Choose a clear convention and keep it consistent across the entire pipeline.

For example:

~~~java
metadata.put("page_number", 12);       // Physical page, 1-based
metadata.put("page_label", "9");       // Printed label on the document, if present
metadata.put("section_id", "3.2.1");
metadata.put("section_path", "3. Integration > 3.2 Authentication > 3.2.1 Token");
~~~

For HTML or Markdown documents, location can be described using headings and anchors instead of page numbers. For Word documents, you can use headings, section numbers, or bookmarks if provided by the extractor. Do not fabricate page numbers for sources that have no concept of pages.

A chunk may contain content from multiple pages. In that case, storing a single `page_number` produces inaccurate or misleading citations. You can store `page_start` and `page_end`, or split chunks at page boundaries if doing so still preserves sufficient context. Likewise, prefer splitting along heading boundaries so each chunk belongs clearly to one section. If a chunk must span multiple sections, store a range or list of locations following a convention supported by both backend and UI.

## Preserving Metadata When Splitting Documents

Documents are typically split into multiple chunks before generating embeddings and storing them in a vector store. Every chunk must retain source metadata so that when search returns it, the application still knows which document and location the content came from.

You can use Spring AI's TextSplitter to split a Document. The example below demonstrates adding the chunk index after splitting; it combines the parent metadata with chunk-provided metadata, then creates a new Document to preserve source context.

~~~java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

import org.springframework.ai.document.Document;
import org.springframework.ai.transformer.splitter.TokenTextSplitter;

TokenTextSplitter splitter = new TokenTextSplitter();
List<Document> splitDocuments = splitter.split(document);

List<Document> enrichedChunks = new ArrayList<>();

for (int i = 0; i < splitDocuments.size(); i++) {
    Document splitDocument = splitDocuments.get(i);

    Map<String, Object> chunkMetadata =
            new HashMap<>(document.getMetadata());
    chunkMetadata.putAll(splitDocument.getMetadata());
    chunkMetadata.put("chunk_index", i);

    enrichedChunks.add(new Document(
            splitDocument.getText(),
            chunkMetadata
    ));
}
~~~

This snippet illustrates preserving source metadata and assigning chunk indexes; verify the TextSplitter constructor and API usage against your project's Spring AI version. The `chunk_index` in the example is 0-based and meaningful within a single document and version. If you need stable identifiers across ingestions, also compute a `chunk_id` from source ID, version, and segmentation rules; do not rely solely on an ordinal index when content may change.

Some splitters may copy metadata from the parent Document to chunks; always verify the actual behavior of the splitter and reader in use. If page or section metadata is lost during splitting, citations will no longer be accurate. If a chunk is merged from multiple input segments, metadata must accurately reflect the full source span rather than arbitrarily taking the first segment's location.

When splitting documents, prefer meaningful boundaries such as headings, paragraphs, tables, or pages. An overly large chunk increases token usage and may span multiple topics; an overly small chunk lacks context and makes citations hard to understand. Metadata helps locate a chunk, but it cannot compensate for a poor chunking strategy.

## How Does Metadata Participate in Retrieval?

Vector search compares the question's embedding against content embeddings. Metadata plays a complementary role: filtering document scope, categorizing results, identifying sources, and supporting post-processing. Metadata does not automatically alter embeddings or semantic similarity scores.

For example, a multi-tenant application can restrict retrieval to documents belonging to the authenticated tenant. A document management application can limit results by active version or document type. Spring AI provides a filter expression mechanism for some VectorStores; supported syntax and metadata types depend on the backend.

~~~java
import org.springframework.ai.vectorstore.SearchRequest;

SearchRequest request = SearchRequest.builder()
        .query(question)
        .topK(5)
        .similarityThreshold(0.70)
        .filterExpression("tenant_id == 'tenant-a'")
        .build();

List<Document> matches = vectorStore.similaritySearch(request);
~~~

The expression above merely illustrates metadata filtering; verify the exact syntax with the specific VectorStore. In a real system, `tenant-a` must come from the authenticated security context, never directly from a user-supplied parameter. If the backend does not support the required filter, design an equivalent access control mechanism at the retrieval layer or data store before content enters the prompt.

Metadata can also support result post-processing: prioritizing newer document versions, excluding drafts, grouping chunks from the same source, or capping the number of passages from a single document. These rules must be designed explicitly; never assume the highest similarity score always corresponds to the most authoritative document.

## Using Metadata to Generate Citations

After retrieval, the application can use metadata to build a source list displayed alongside the answer. A useful citation typically includes the document title, a link to open the source, and the page or section location.

Example output data structure that the application layer might produce:

~~~json
{
  "title": "Service Integration Guide",
  "sourceUri": "https://docs.example.org/integration-guide",
  "documentVersion": "v3",
  "page": 12,
  "section": "3.2 Authentication",
  "chunkId": "integration-guide-v3-0007"
}
~~~

This is an illustrative structure for the application's response, not a mandatory Spring AI citation format. Citations must be constructed from the metadata of Documents that were actually retrieved. If the model invents a URL, page number, or document title not present in the results, the application must not trust those values.

A reliable implementation preserves the relationship between the answer and the set of Documents passed into the prompt. The application layer builds a source list from that set's metadata, then verifies that citations referenced by the model belong to the valid source set. For multi-claim answers, you can instruct the model to return structured source identifiers, then validate every identifier server-side.

If the document-opening URL needs a page anchor, the UI can combine the canonical URI with a validated page number. Never assemble URLs from arbitrary strings generated by the model. For internal documents, the source-opening endpoint must still check the user's permissions at access time; the fact that a chunk was retrieved does not automatically grant permission to view the entire document.

## Metadata and Data Protection

Metadata can leak sensitive information even when chunk content is redacted. Document names, internal URLs, customer codes, tenant IDs, server paths, or classification labels can reveal organizational structure and operations.

Apply the following principles:

- Store only metadata fields actually needed for retrieval, access control, operations, or citations.
- Never put API keys, passwords, access tokens, or signed URLs into metadata.
- Populate tenant, owner, classification, and access scope fields from the authentication system or a trusted governance source.
- Never allow users to modify access-control metadata via document ingestion APIs.
- Apply permission filters at the retrieval layer before sending Documents into the prompt.
- Limit metadata written to logs; do not dump the entire Map when it may contain internal data.
- When deleting or updating documents, update both vectors and associated metadata so stale results are not retrieved.

Metadata is descriptive data managed by the pipeline, not independent proof of authorization. For instance, a Document with `visibility=public` does not prove the document is genuinely permitted to be public if that value came from an untrusted source.

## Validating Metadata Quality

Metadata quality should be validated immediately upon document ingestion. You can define validation rules by source type:

| Check | Example condition |
|---|---|
| Identifier | `source_id` is non-empty and stable |
| Title | `title` has a readable value or a fallback rule |
| URI | Valid scheme and host, containing no credentials or tokens |
| Version | `document_version` is attached if the source is versioned |
| Page | Page number is a positive integer under the 1-based convention |
| Section | `section_path` and `section_id` match extracted structure |
| Chunk | `chunk_index` is unique within a document and version |
| Permissions | Tenant and classification originate from an authenticated source |

Beyond per-field validation, check cross-chunk consistency: chunks with the same source ID share the same title and version; start page is not greater than end page; chunk indexes are not duplicated; and source URI does not vary outside normalization rules.

A RAG evaluation process should also measure the rate of results with complete source metadata, the rate of citations opening the correct document and location, and the rate of untraceable chunks. Even if an answer is correct, if users cannot verify the source, the system still falls short of citation requirements.

## Common Mistakes

**Storing content without storing source metadata.** Retrieval results may help the model, yet the application cannot point to the original document. Attach source ID, title, and URI right at ingestion time.

**Assigning a single page number to a chunk spanning multiple pages.** Citations may direct readers to the wrong place. Store a page range or split chunks along appropriate page boundaries.

**Using metadata from untrusted sources to make authorization decisions.** Attackers can alter tenant or visibility labels in uploaded documents. Access-control fields must be determined and protected by the application.

**Assuming every vector store filters metadata the same way.** Backends can differ in data types, filter syntax, indexing support, and null handling. Test the actual adapter.

**Losing metadata after chunking.** Child segments then lack information to build citations. Verify metadata is copied or reattached after each transformation step.

**Using temporary URLs as long-lived sources.** Signed links can expire or contain tokens. Store canonical URIs and generate access links through authentication checks when the user opens them.

**Updating documents while keeping old version metadata.** Citations may point to a version that no longer matches the used content. Update or remove vectors and metadata together under the same versioning workflow.

## Key Takeaways

A Document in Spring AI carries text content along with key-value metadata. Fields such as title, source URI, page number, section path, document version, and chunk index help the application filter data, preserve location after splitting, and build verifiable citations. Standardize the schema starting at ingestion, verify the behavior of readers, splitters, and vector stores, and treat access-control metadata as sensitive, system-controlled data.
