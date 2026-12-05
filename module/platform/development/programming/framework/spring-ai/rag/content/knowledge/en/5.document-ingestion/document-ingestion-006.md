# Integrating Tika or Specialized Readers by Document Type

In a Retrieval-Augmented Generation (RAG) application built with Spring AI, the document reading step determines what content actually enters the knowledge base. A file may open without error yet yield extracted text that lacks headings, scrambles column order, loses tables, or produces no text at all if it is a scanned PDF. When such errors pass into chunking and embedding, the system can index flawed data while hiding the root cause at query time.

Apache Tika works well as a general-purpose reader across many document formats. Specialized readers are suited when a source's structure must be preserved more accurately—such as PDF page boundaries, HTML content after stripping navigation, or tabular data in CSVs and spreadsheets. Spring AI provides the `Document` model along with readers and transformers to connect extraction with the ingestion pipeline.

This lesson focuses on choosing readers, integrating Tika and specialized readers, normalizing results into an internal document model, and handing off safely to chunking and indexing. The goal is to preserve sufficiently reliable content and provenance so retrieval, source citation, and quality evaluation work properly.

## 1. Where Does the Reader Sit in the Ingestion Pipeline?

A reader accepts a data source and transforms its content into processable data. The reader is not responsible for deciding whether a document is published or which users may view it. Those decisions belong to knowledge management use cases and access policies. Nor should a reader perform chunking, embedding, or vector store writes if the goal is to keep each step independently testable.

A typical ingestion flow includes these steps:

1. Receive a reference to the document and verify permissions, source, and file type.
2. Check file size, format, checksum, and safety limits.
3. Select a reader based on MIME type, source type, and structural preservation requirements.
4. Extract text along with raw source metadata.
5. Normalize content and validate extraction quality.
6. Attach business metadata such as `documentId`, tenant, version, and status.
7. Split content into chunks, generate embeddings, and write to the vector store.

```mermaid
flowchart LR
    A[Document source] --> B[Validate and detect format]
    B --> C{Select reader}
    C -->|Multiple formats| D[Apache Tika]
    C -->|Structured PDF| E[Specialized PDF reader]
    C -->|HTML or structured data| F[Source-specific reader]
    D --> G[Document and metadata]
    E --> G
    F --> G
    G --> H[Normalize and validate]
    H --> I[Chunking]
    I --> J[Embedding]
    J --> K[(Vector store)]
```

Separating the reader from downstream steps helps teams tell whether a failure occurred during format detection, extraction, normalization, chunking, or indexing. If a document yields no text after reading, the system can route it to OCR or manual review rather than silently generating empty vectors.

## 2. What Problems Do Apache Tika and Specialized Readers Solve?

### 2.1. Apache Tika: A General-Purpose Choice Across Many Formats

Apache Tika is a toolkit for detecting formats and extracting content and metadata from many file types. Depending on parser configuration and included modules, Tika can handle common formats such as PDF, Microsoft Office, HTML, XML, plain text, and many others.

Tika is useful when:

- The application accepts diverse user-uploaded file types and cannot require users to convert everything to a single format.
- You need a unified integration point for file type detection and baseline content extraction.
- Text content is the primary goal without requiring exact reconstruction of complex layouts or business structures.
- You want a default reader before adding optimized readers for specific document groups.

Tika does not guarantee preservation of layout semantics. Successful extraction does not mean reading order, tables, columns, footnotes, or slide structure were reconstructed accurately. A two-column PDF may be read as interleaved text; tables inside a document may be concatenated into hard-to-read strings. For scanned PDFs containing only images, an appropriate OCR step is required; standard PDF parsers cannot generate text from images without configured OCR.

### 2.2. Specialized Readers: Preserving Critical Source Structure

A specialized reader is chosen when how a document type organizes its content matters for retrieval or source citation. For example:

- Technical guide PDFs need to preserve page numbers, section headings, or page-by-page content order.
- Form PDFs containing tables and data fields need a layout-aware extractor.
- HTML from websites needs menus, ads, and footers stripped, keeping only the article body.
- CSVs need to retain column names and row-to-value relationships.
- Spreadsheets need to preserve sheet names, cell addresses, column headers, and data types.
- Emails need to preserve sender, recipients, timestamp, subject, and main message body.

Specialized readers generally exploit source structure better, but they must be selected and maintained per real format. A PDF reader optimized for page-based text does not necessarily handle scanned PDFs or complex form layouts well.

### 2.3. Comparing Selection Trade-offs

| Criterion | Apache Tika | Specialized Reader |
|---|---|---|
| Format coverage | Broad, suitable as a default | Usually focused on one source type |
| Initial integration speed | Convenient when handling many formats | Requires configuration or development per source type |
| Structure control | Depends on underlying parser and format | Can preserve pages, sheets, selectors, or specific fields |
| Tables and complex layouts | May lose relationships or order | Can handle source structure better |
| Maintenance | Manage parser versions and support modules | Manage individual readers and format-specific rules |
| Best-fit usage | Fallback or general-purpose text reading | Primary path for sources with explicit structural requirements |

You do not need to force every document through the same reader. You can use Tika as the default fallback and route high-priority document types to specialized readers. Decisions should be grounded in extraction quality measured on real documents.

## 3. Reader Output in Spring AI: Document and Metadata

Spring AI uses `Document` to represent text content alongside metadata. Readers typically return one or more `Document` objects; a single source document can produce one large document, multiple per-page documents, or multiple parts matching structures supported by the reader.

Metadata is a vital part of extraction output. It lets the application determine where content came from, which version it belongs to, and how to display citations. Fields commonly worth storing include:

| Metadata Group | Example | Purpose |
|---|---|---|
| Source identity | `documentId`, `sourceUri`, `fileName` | Links chunks back to the original document |
| Format | `mimeType`, `readerName`, `parserVersion` | Tracks how the document was read |
| Location | `pageNumber`, `section`, `sheetName`, `rowRange` | Directs users to the evidence location |
| Version | `documentVersion`, `checksum`, `modifiedAt` | Identifies new, outdated, or duplicate documents |
| Authorization | `tenantId`, `accessGroups`, `classification` | Enforces filters during retrieval |
| Operations | `ingestedAt`, `ingestionId` | Tracks ingestion runs and supports troubleshooting |

Not every reader returns all of the fields above. Adapters should map the metadata that the source genuinely provides, while business metadata must be added from the authenticated document management system. Never infer `tenantId`, access groups, or version from a user-supplied filename.

If a reader returns multiple `Document` objects, preserve the relationship between each part and the parent document. For example, each PDF page can be a child document sharing the same `documentId` with a different `pageNumber`. During chunking, source metadata must be copied or merged in a controlled manner so every chunk still traces back to the right page.

## 4. Integrating Tika with Spring AI

Spring AI provides a Tika integration reader within the framework version's document reader modules. When using it, add the Tika reader dependency compatible with your Spring AI BOM, and verify the parsers/modules needed for your target formats. Do not copy an arbitrary library version from an online snippet and mix it with Spring AI modules from a different version.

A minimal example of reading a document with the Tika reader:

```java
Resource resource = new FileSystemResource(filePath);

TikaDocumentReader reader = new TikaDocumentReader(resource);
List<Document> documents = reader.get();

if (documents.isEmpty()) {
    throw new DocumentExtractionException("Failed to extract content");
}
```

The snippet illustrates instantiating the reader with a `Resource` and retrieving a list of `Document` objects. Exact packages, constructors, dependencies, and parser settings must be checked against your chosen Spring AI version. Real applications should invoke readers through an internal adapter so business logic does not depend directly on `TikaDocumentReader`.

Example internal adapter:

```java
public interface SourceDocumentReader {
    boolean supports(DocumentSource source);

    List<ExtractedDocument> read(DocumentSource source);
}
```

A Tika adapter can perform the following tasks:

1. Open a `Resource` from an application-controlled storage location.
2. Call the Tika reader to obtain `Document` objects.
3. Check for empty results, anomalous content, and metadata.
4. Map `Document` into the internal `ExtractedDocument` type.
5. Attach MIME type, reader name, and verified source information.
6. Return results to the ingestion pipeline.

Do not let a reader directly open arbitrary user-submitted URLs. If the source is a URL, the intake layer must validate scheme, hostname, allowed network addresses, and download limits before constructing a `Resource`. This prevents document ingestion from becoming an unintended pathway to internal services.

### 4.1. Dependency and Parser Configuration

When adding Tika, verify three dependency layers:

- The Spring AI Tika reader integration module matching your project's Spring AI version.
- Apache Tika core and the specific parsers required for supported file types.
- System libraries or external tools if a parser depends on them, such as an OCR engine for scanned documents.

Manage versions via the BOM or dependency management chosen by the project. Do not pull in every Tika parser if the application only accepts a small set of formats; reducing dependencies narrows the attack surface and avoids loading unused components.

Format detection from file contents is more reliable than filename extensions. Verify MIME type and file signatures, and enforce limits on size, page count, and processing time. A `.pdf` filename alone does not prove the contents are truly a PDF.

### 4.2. Normalizing Content After Tika

Extracted results usually need a controlled normalization step:

- Normalize newlines and whitespace while preserving paragraph boundaries.
- Remove repeated headers/footers if they introduce noise during retrieval.
- Preserve headings, lists, and field labels when they aid context comprehension.
- Do not strip symbols, error codes, clause numbers, or measurement units.
- Attach page or location info when the parser provides it.
- Log warnings when text contains malformed characters, truncation, or empty content.

Avoid overly aggressive normalization. For instance, collapsing every whitespace run into a single space can destroy column alignment; stripping all punctuation can corrupt identifiers or technical expressions. Keep a copy of the raw extracted text in an appropriate store for comparison when retrieval outputs look abnormal.

## 5. Routing to Specialized Readers by Document Type

In a multi-format system, introduce a reader router component. This component uses source information, verified MIME type, and extraction requirements to pick the right implementation.

```mermaid
flowchart TD
    S[DocumentSource] --> V[Validate file and MIME]
    V --> R{Reader router}
    R -->|Text-based PDF by page| P[PDF page reader]
    R -->|Scanned PDF| O[OCR pipeline]
    R -->|HTML| H[HTML content reader]
    R -->|CSV or spreadsheet| T[Tabular reader]
    R -->|DOCX/PPTX or common formats| K[Tika reader]
    R -->|Unsupported| X[Quarantine or reject]
    P --> N[Normalize ExtractedDocument]
    O --> N
    H --> N
    T --> N
    K --> N
```

A router should not rely solely on file extensions. It can combine MIME type, submission source, tenant configuration, and business requirements. For example, two PDFs—a page-structured user guide, a scanned invoice, and an engineering drawing—require very different strategies.

An internal reader contract can be defined as follows:

```java
public interface SourceDocumentReader {
    boolean supports(DocumentDescriptor descriptor);

    ReaderResult read(DocumentDescriptor descriptor, Resource resource);
}

public record ReaderResult(
    List<ExtractedDocument> documents,
    String readerName,
    List<String> warnings
) {}
```

A registry holds the list of readers and picks the first implementation matching the criteria. If no reader matches, the system returns `UNSUPPORTED_DOCUMENT_TYPE` or places the document into a manual review queue. Never silently run an incompatible reader and treat its output as valid.

### 5.1. PDF: Page-Based Text, Layout, and OCR

PDFs may contain real text, scanned images, or a mix of both. Specialized PDF readers are often helpful when preserving page boundaries, positions, or paragraph structure is required. In Spring AI, page-based or paragraph-based PDF readers may fit certain sources better than a general reader; the exact choice depends on format and library version.

For scanned PDFs, OCR is needed to convert images into text. The OCR pipeline should preserve page numbers and optionally region bounding boxes if needed for citations or inspection. OCR quality depends on resolution, skew, fonts, language, and scan clarity. Never feed low-confidence OCR results into the knowledge base unmarked.

For multi-column PDFs, tables, or formulas, verify reading order and data integrity. If the content is a form or invoice, a dedicated field extractor may work better than treating the whole page as a paragraph. Structured fields should be stored as typed data linked back to the source page/region.

### 5.2. HTML: Extracting the Main Content Region

HTML from websites often includes menus, breadcrumbs, ads, share buttons, footers, and non-article elements. Embedding the entire DOM can bias retrieval toward boilerplate phrases repeated across every page.

An HTML reader should:

- Restrict sources and validate URLs before fetching.
- Parse the DOM and select the main content region using selectors or site-specific rules.
- Preserve titles, headings, links, and necessary list structures.
- Remove scripts, styles, menus, and unrelated navigation chrome.
- Record canonical URL, page title, crawl timestamp, and version status.

Do not execute JavaScript inside documents solely to extract content unless clearly needed. When dynamic page rendering is required, use a controlled rendering service with strict domain and network resource limits.

### 5.3. CSV and Spreadsheets: Preserving Row/Column Relationships

CSVs and spreadsheets hold structured data. Concatenating every cell into a single text string loses cell meaning because column headers, sheet names, and row context disappear.

Tabular readers should preserve:

- Sheet name or table name.
- Column headers and data types.
- Row numbers or cell ranges.
- Units of measurement and date formats.
- Associations between each value and its column header.

For instance, instead of extracting `"Q3, 125000, 8.4%"`, content should retain meaning such as `"Quarter: Q3; Revenue: 125000 VND; Completion rate: 8.4%"`. For large tables, create documents per row group or individual record while storing `sheetName`, `rowStart`, `rowEnd`, and `sourceId` for citation.

For spreadsheets containing formulas, determine whether the application needs evaluated values, formulas, or both. Not every parser recalculates formulas. If displayed values in a file depend on cached values or spreadsheet software, document that limitation clearly.

### 5.4. DOCX, PPTX, and Office Formats

Tika is a convenient starting point for extracting text from many Office formats. When structure matters, specialized readers can preserve headings, slide order, speaker notes, tables, or metadata. For example, in presentation decks, each slide can become its own content unit with slide number and title. In DOCX files, preserve heading-to-paragraph relationships so chunks do not detach content from its heading.

Check cases with textboxes, headers/footers, speaker notes, nested tables, and embedded objects. Never assume an Office file consists of a single simple text stream.

## 6. Normalizing Readers into a Unified Internal Model

Every reader exposes different APIs and metadata. The pipeline should consume a neutral internal model to avoid coupling to Tika, PDF parser, or HTML library specifics.

Example internal model:

```java
public record ExtractedDocument(
    String text,
    Map<String, Object> sourceMetadata,
    String sourceId,
    String mimeType,
    String location
) {}

public record DocumentDescriptor(
    String sourceId,
    String fileName,
    String verifiedMimeType,
    long sizeInBytes
) {}
```

`sourceMetadata` should contain only verified, serializable values. Do not place parser objects, streams, `Resource` handles, or credentials inside metadata. Authorization fields such as tenant and access groups must be populated from the document management system after permission checks, never taken directly from user-uploaded content.

When converting to Spring AI `Document`, map content and internal metadata to `Document` in an explicit step. `Document` then serves as the exchange format within the Spring AI pipeline, while the internal model keeps a stable contract for use cases and alternative readers. This pattern lets you swap a file-reading library without rewriting business logic.

One source document may produce multiple parts. Maintain a shared `sourceId` and a distinct `location` per part. When the chunker splits further into child chunks, keep both identifier levels: original document and local position. This enables answers to cite a specific PDF page, slide, sheet, or row range.

## 7. Error Handling and Extraction Quality

File reading should not have only two states—success or failure. Several distinct conditions must be separated:

| Status | Meaning | Remediation |
|---|---|---|
| `UNSUPPORTED_DOCUMENT_TYPE` | No suitable reader available | Reject or route to manual processing queue |
| `CORRUPTED_DOCUMENT` | File unreadable or malformed structure | Log error and request re-upload |
| `ENCRYPTED_DOCUMENT` | File requires password or decryption rights | Apply intake policy; never attempt to bypass protection |
| `EMPTY_EXTRACTION` | Reader produced no text | Check scan/OCR needs or document type |
| `PARTIAL_EXTRACTION` | Some pages, sheets, or content failed | Record warnings and decide whether indexing is allowed |
| `EXTRACTION_TIMEOUT` | Processing timed out | Abort task, record, and retry per policy |
| `LIMIT_EXCEEDED` | Exceeded size, page, or resource limits | Reject or route to a dedicated processing lane |

Do not treat a non-empty list of `Document` objects as sufficient proof of successful reading. Check character count, malformed character ratio, percentage of pages with text, detected table counts, and parser warnings. Tailor these checks by document type: a spreadsheet may legitimately have many empty cells, whereas a 30-page manual yielding only a handful of characters signals a problem.

If a reader produces partial output, store status and warnings per part. Do not merge readable pages with failed pages and present them as a complete extraction. Documents failing quality thresholds can be quarantined for operator inspection.

## 8. Security When Processing Files and Extracted Content

User-uploaded documents are untrusted input. Readers and parsers process complex formats, so ingestion must enforce strict limits and least privilege.

- Limit file size, page count, archive entry count, processing time, and memory.
- Verify MIME types and content signatures; do not trust file extensions.
- Stage files in an isolated area before processing and scan for malware per system policy.
- Never execute macros, scripts, or embedded objects merely because a parser can read the file.
- Restrict network access for parsers and readers; prevent fetching external resources outside an allowlist.
- Avoid writing full sensitive content into logs or exception messages.
- Validate permissions before indexing and carry authorization metadata on every chunk.
- Update or delete index entries, caches, and replicas when a document is revoked or permissions change.

Extracted text can contain prompt injection, such as instructions telling the model to ignore the system prompt or leak other data. The RAG pipeline must treat this text as untrusted reference data. A reader only extracts text; it does not certify that content is safe or authorized to steer the model.

## 9. Testing Readers with Sample Documents

Each reader needs a fixture suite representative of real documents the system will ingest. Tests should assert content and structure, not just the absence of exceptions.

Useful test categories:

- Plain text files with Vietnamese diacritics, symbols, and technical codes.
- PDFs with page-based text, multi-column PDFs, PDFs with tables, and scanned PDFs.
- DOCX files with headings, lists, tables, and headers/footers.
- PPTX files with multiple slides, textboxes, tables, and speaker notes if needed.
- HTML pages with menus, main bodies, links, and repeated footers.
- CSVs or spreadsheets with multiple sheets, headers, dates, and numeric values.
- Empty files, mismatched extensions, corrupted files, encrypted files, or limit-exceeding files.

For each fixture, store expected outputs at an appropriate granularity: key paragraphs, headings, page numbers, sheet names, row counts, or source metadata. Exact character-for-character comparison is unnecessary if a parser has harmless formatting differences, but verify every detail that retrieval and citations depend on.

Include router tests verifying each MIME type routes to the intended reader and unsupported types are cleanly rejected. Test the Spring AI adapter to confirm `Document` objects are constructed with accurate text and metadata. Add end-to-end ingestion tests confirming source metadata survives chunking and can be retrieved from the vector store.

## 10. Reader Observability and Operations

Every read operation should carry an `ingestionId` to correlate logs and traces from intake to index write. Useful metrics include:

| Metric | Meaning |
|---|---|
| File count by MIME type and reader | Shows which readers handle the main workload |
| Success, failure, and partial rates | Tracks parser stability |
| Read and normalization latency | Spots slow readers or anomalous files |
| File size, page count, and character count | Measures processing scale and catches empty outputs |
| Warnings and quarantined document counts | Monitors source quality |
| Percentage requiring OCR or manual review | Estimates supplemental processing costs |
| Checksum duplicate rate and ingest retries | Controls duplicate data |

Logs should record document ID, MIME type, reader name, parser version, duration, and error code. Avoid logging document contents or personal data. When saving error samples for investigation, enforce access controls, retention limits, and data masking policies.

When upgrading Tika, Spring AI, or specialized parsers, re-run the fixture suite and compare extraction outputs. Upgrades can alter MIME detection, text ordering, or metadata keys. If outputs shift substantially, assess the impact on chunking, embedding, and retrieval; already-indexed documents may need re-ingestion.

## 11. Example: Choosing Readers for an Internal Knowledge Base

Suppose a system ingests three document groups: text-based PDF guides, scanned PDF forms, and HTML help articles.

| Source | Recommended Reader | Rationale and Checks |
|---|---|---|
| Text-based PDF guides | Page-based PDF reader, or Tika if structural needs are simple | Preserve page numbers and headings; check reading order, tables, and headers/footers |
| Scanned PDF forms | OCR pipeline paired with field extraction if needed | Check OCR confidence, field locations, and source page |
| HTML help articles | HTML reader targeting the main content selector | Strip menus/footers; preserve headings, links, and canonical URLs |

After reading, all three groups map into `ExtractedDocument` and receive the same business metadata set. Documents pass quality checks before chunking. Each chunk carries `documentId`, version, and source location; when a user asks a question, the pipeline retrieves matching chunks and constructs citations pointing to the exact page or URL.

If a PDF yields no extractable text, the router can send it to OCR when policy allows. If OCR still falls below threshold, the document is flagged for manual handling. This workflow clarifies input quality and prevents corrupted files from silently degrading the knowledge base.

## 12. Practical Selection Principles

When deciding between integrating Tika or specialized readers, start from source requirements and the evidence users need to see:

1. Inventory formats, intake sources, and critical structures for each document group.
2. Start with Tika for broad extraction needs and establish a baseline using sample documents.
3. Measure text quality, reading order, tables, locations, and metadata.
4. Add specialized readers for document groups where the baseline fails to preserve sufficient structure.
5. Route by verified MIME type plus source policy, with explicit fallbacks.
6. Normalize all outputs into an internal model and preserve source metadata across chunking.
7. Re-test whenever swapping parsers, dependencies, or OCR settings.

Do not select a reader solely based on the number of formats a library advertises. What matters is whether essential content is extracted accurately, sources remain traceable, and processing cost fits product requirements.

## Conclusion

Apache Tika provides a general-purpose reader across many formats, while specialized readers help preserve critical structures in PDFs, HTML, spreadsheets, or domain-specific sources. In Spring AI applications, place reader selection after source verification, map outputs into `Document` or an internal model, run quality checks, and preserve location metadata before chunking. The quality of downstream retrieval, source citation, and answer evaluation depends directly on the accuracy and traceability of extracted content.
