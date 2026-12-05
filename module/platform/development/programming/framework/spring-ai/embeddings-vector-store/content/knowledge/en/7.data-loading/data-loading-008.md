# Handling Scanned Documents Requiring OCR, Corrupted Files, and Unextractable Content

Not every document has an available text layer to read. PDFs created by scanners, photographs of paper documents, or damaged document pages may return no text, return minimal content, or produce garbled character sequences. Feeding empty or corrupted outputs directly into `VectorStore` causes the application to generate poor-quality embeddings and unusable search results.

In a Spring AI pipeline, reading and content quality checks must happen before chunking and embedding. For documents with a text layer, use an appropriate parser to extract text. For scanned pages or unextractable pages, route to OCR. For corrupted files, password-encrypted files, or unsupported formats, record the status and route them through an appropriate remediation workflow. `EmbeddingModel` and `VectorStore` process prepared text; a vector store itself does not recover text from images or repair corrupted files.

## 1. Distinguishing Text-Based Documents from Scanned Documents

A PDF showing text on screen does not necessarily contain a text layer. A PDF can contain selectable/copyable characters and fonts, or purely images of each page. Mixed PDFs also exist: some pages have text, while other pages are images.

| Input Type | Indicators | Common Handling |
|---|---|---|
| Text-based PDF | Sentences and characters can be selected and extracted | Use an appropriate PDF parser or reader |
| Scanned PDF | Pages are images; parser returns empty or nearly empty | Run OCR per page or produce a searchable PDF |
| Mixed PDF | Some pages have text; others do not | Extract native text first, OCR only pages missing content |
| PNG/JPEG/TIFF images | Content consists of pixels | Run OCR directly or via a document recognition service |
| Structured DOCX/HTML | Has text, though structure may include tables, headings, headers/footers | Use a structure-preserving parser, normalize before chunking |
| Corrupted or unsupported file | Parser fails, format unrecognized, or file cannot be opened | Classify error, quarantine, and request reprocessing |

Do not decide to run OCR based solely on a `.pdf` extension or the word `scan` in the filename. Inspect the actual extracted content page by page. Conversely, a parser returning a non-empty string does not prove the content is valid: broken font mappings, wrong encodings, or scrambled reading order can produce unsearchable output.

## 2. Overall Processing Flow

```mermaid
flowchart TD
    A[Receive file] --> B[Verify safety, format, and size]
    B --> C{Can file be opened?}
    C -- No --> X[Classify error and quarantine]
    C -- Yes --> D[Extract native text per page]
    D --> E{Is content quality sufficient?}
    E -- Yes --> H[Normalize and preserve structure]
    E -- No --> F[OCR missing or all scanned pages]
    F --> G{Usable OCR output?}
    G -- No --> X
    G -- Yes --> H
    H --> I[Create Document and source metadata]
    I --> J[Chunking]
    J --> K[VectorStore.add]
    K --> L[(Vector database)]
```

The critical order is **validate → native extraction → evaluate → OCR when needed → normalize → create Document → chunking → store vectors**. OCR is not a replacement for parsers across all file types. When a document already has a clean text layer, native extraction is typically faster and more accurate than OCR.

## 3. Validating Files Before Reading

Uploaded files must be verified before being passed to a parser or OCR engine. Baseline checks include:

- File is non-empty, size is within limits, and page count does not exceed processing thresholds.
- Actual format matches the declared content type. Do not trust only the file extension or client-sent `Content-Type`.
- File can be opened and structurally read; encrypted or password-protected PDFs must be explicitly identified.
- Bound image resolution, total pixel count, processing time, and memory usage to guard against oversized images or resource exhaustion.
- Compressed or container formats must be protected against zip bombs, dangerous extraction paths, and excessive nesting depth.
- User-supplied filenames and paths must never directly determine file write paths.

Store original files in temporary staging or object storage under server-generated IDs. Parsers and OCR workers should only read copies inside a sandbox with minimal privileges. Scan for malware and apply resource limits tailored to your deployment environment; never execute macros or embedded scripts from documents.

Statuses to distinguish right from this step:

| Status | Meaning | Action |
|---|---|---|
| `EMPTY_FILE` | File has zero bytes or no content | Reject or request re-upload |
| `UNSUPPORTED_FORMAT` | No compatible parser available | Report supported formats or convert the file |
| `PASSWORD_REQUIRED` | Document is encrypted and requires a valid password | Request password via a secure channel or handle per policy |
| `CORRUPT_FILE` | File structure is damaged or unreadable by parser | Quarantine, log error, and request another original copy |
| `LIMIT_EXCEEDED` | Exceeds permitted size, page count, pixels, or time | Reject or route to a specialized processing flow |
| `READY_FOR_EXTRACTION` | File passed initial validation | Proceed to extraction |

Do not log document passwords or sensitive content. Only log file ID, error code, parser type, processing duration, and details needed for operations.

## 4. Native Extraction Before OCR

For PDFs with a text layer, parsers can extract content without image recognition. Libraries such as Apache Tika or PDFBox are commonly used at the document-reading layer; in Spring AI, applications can integrate an appropriate reader or write a custom adapter to produce `Document` objects.

After extraction, check quality page by page. Indicators that a page may require OCR include:

- Text is empty or whitespace-only after normalization.
- Too few alphanumeric characters relative to page area or expectations.
- High ratio of replacement characters `\uFFFD`, control characters, or garbled sequences.
- Unusual repeated content, fragmented characters, or illogical reading order.
- Parser reports an error specific to a page or fails to decode fonts.

Character-count thresholds are merely heuristics. Cover pages, image-only pages, signature pages, or diagram pages may legitimately have sparse text. Combine parser metadata, page numbers, document type, and business rules before concluding a page needs OCR.

For mixed PDFs, avoid re-running OCR on the entire document if only a few pages lack text. Running OCR solely on those pages saves time, cost, and the risk of degrading existing native text.

## 5. Using OCR for Scanned Documents

OCR (Optical Character Recognition) recognizes characters in images and converts them into text. OCR engines can run locally such as Tesseract or be provided by cloud document recognition services. The choice depends on languages, image quality, layout-preservation needs, sensitive data constraints, cost, and deployment requirements.

| Option | Best Fit When | Considerations |
|---|---|---|
| Tesseract | Running OCR locally, controlling data, and processing rendered images/PDFs | Requires installing the engine and language traineddata; quality depends on image and preprocessing |
| OCRmyPDF with Tesseract | Adding a searchable text layer to scanned PDFs | Requires installing related system tools; retain original for verification |
| Cloud OCR service | Needing multi-language recognition, tables, forms, or complex layouts | Incurs cost, API limits, and requires governance for sending data externally |

For Vietnamese documents, configure the appropriate language pack. If documents contain both Vietnamese and English, the OCR engine can use both traineddata sets. Language packs must be pre-installed in the worker environment; merely passing language codes in config does not install recognition data automatically.

Example running OCRmyPDF on a scanned PDF:

```bash
ocrmypdf --skip-text --rotate-pages --deskew -l vie+eng scan.pdf searchable.pdf
```

In this example, `--skip-text` preserves pages that already have text and focuses OCR on image pages; `--rotate-pages` attempts to fix page orientation; `--deskew` corrects skew. The resulting `searchable.pdf` gains a text layer that parsers can read. Exact flags and capabilities depend on the installed OCRmyPDF version and supporting tools. Verify output by re-extracting text and comparing sample pages against original images.

Image preprocessing can improve OCR: auto-orientation, deskewing, denoising, contrast enhancement, and rendering at an appropriate resolution. Increasing DPI is not always better; overly large images increase memory and processing time without necessarily improving recognition. Test on a representative document set.

## 6. Preserving Pages, Layout, and OCR Quality

OCR returning plain text can lose relationships between columns, headings, captions, tables, and body text. For business documents, those relationships can dictate meaning. For example, when running OCR on a price table, if a value in the “unit price” column gets paired with a product name on another row, embeddings can yield wrong answers.

When OCR provides layout information, preserve the following as needed:

- Page numbers and reading order.
- Regions or bounding boxes of paragraphs, lines, or table cells.
- Block types: heading, paragraph, table, caption, header/footer.
- Row/column structure and table headers.
- Confidence scores per block or per page, along with engine name and version.

Not all OCR engines report confidence on the same scale. Do not compare raw confidence scores across providers without calibration. Establish thresholds based on a human-reviewed evaluation set.

When normalizing text, you can apply Unicode normalization, strip unnecessary control characters, collapse extra spaces, and repair layout-induced line breaks. Be careful with Vietnamese diacritics, product codes, account numbers, dates, and punctuation. Do not strip accents or merge words mechanically, as that can change meaning.

For tables, convert them into intelligible structures such as Markdown tables or column-labeled key-value pairs. For forms, keep field-to-value associations. For multi-column documents, preserve reading order by region rather than concatenating lines purely by raw coordinates.

## 7. Creating Documents After Extraction or OCR

Standardize outputs into a common internal model before passing into Spring AI. For example, each page carries content, extraction method, and quality information:

```java
public record ExtractedPage(
    int pageNumber,
    String text,
    String extractionMethod,
    Double confidence
) {}
```

`extractionMethod` can be `NATIVE_TEXT` or `OCR`. `confidence` can be `null` if a native parser or OCR engine does not supply a corresponding metric. Do not assume OCR confidence is always available.

Example converting verified pages into `Document` objects:

```java
import java.util.List;
import java.util.Map;

import org.springframework.ai.document.Document;

public class PageDocumentMapper {

    public List<Document> toDocuments(
            String sourceId,
            String sourceVersion,
            String fileName,
            List<ExtractedPage> pages) {

        return pages.stream()
            .filter(page -> page.text() != null && !page.text().isBlank())
            .map(page -> {
                Map<String, Object> metadata = Map.of(
                    "sourceId", sourceId,
                    "sourceVersion", sourceVersion,
                    "fileName", fileName,
                    "pageNumber", page.pageNumber(),
                    "extractionMethod", page.extractionMethod()
                );
                return new Document(page.text(), metadata);
            })
            .toList();
    }
}
```

This example includes only baseline metadata on the `Document`. In production applications, you can add MIME type, checksum, OCR engine/version, language, confidence, section, and tenant ID. If you need to store a nullable confidence score, build the metadata map using `HashMap` instead of `Map.of`, as `Map.of` rejects null values.

After constructing `Document` objects, perform structure-aware chunking and ensure source metadata is copied to every chunk. Only then call `vectorStore.add(chunks)`. Do not generate embeddings for empty pages or pages containing only garbage characters; flag those pages for review or reprocessing.

## 8. Handling Corrupted Files and Unextractable Content

Not every failure can be solved by OCR. OCR only recognizes readable image content; it cannot repair damaged containers, decrypt encrypted files, or recover missing bytes.

| Scenario | Symptoms | Handling |
|---|---|---|
| Corrupted file | Parser reports structural error, missing trailer, or unreadable pages | Quarantine original, log parser error, and request re-upload or refetch from source |
| Password-protected file | Parser prompts for password or fails decryption | Request password via an approved secure flow; never brute-force passwords |
| Unsupported format | No compatible parser available | Convert to a supported format in a secure sandbox or request another file |
| Image-only PDF | Native extraction is empty yet pages render cleanly | Run OCR per page |
| Text layer with broken fonts | Characters exist but text is unreadable | Try an alternate parser or render pages and run OCR to build fresh text |
| Blurry or low-resolution images | OCR yields sparse text, low confidence, or many errors | Request a better scan or preprocess images; route to manual review if needed |
| Blank or image-only decorative page | No meaningful text content | Mark page as textless; do not create empty chunks |
| Partially readable document | Some pages succeed, others fail | Save `PARTIAL` status, record failed page numbers, and allow targeted reprocessing |

When a parser fails, distinguish transient errors from deterministic errors. OCR service timeouts or network errors can be retried with backoff. Corrupted files, unsupported formats, or wrong passwords will not resolve on retry; they require intervention or fresh input data.

Never swallow exceptions and mark a document as successfully ingested. Record explicit statuses, log diagnostic error details, and keep corrupted content out of the vector store.

## 9. Designing Ingestion States and Re-runnability

For each source, persist processing state and transition timestamps. A reference lifecycle:

```mermaid
stateDiagram-v2
    [*] --> RECEIVED
    RECEIVED --> VALIDATING
    VALIDATING --> EXTRACTING: Valid file
    VALIDATING --> REJECTED: Unsafe file or limit exceeded
    EXTRACTING --> OCR_PENDING: OCR required
    EXTRACTING --> NORMALIZING: Text meets quality bar
    OCR_PENDING --> NORMALIZING: OCR produced output
    OCR_PENDING --> MANUAL_REVIEW: OCR inadequate
    EXTRACTING --> QUARANTINED: Corrupted or undecryptable file
    NORMALIZING --> CHUNKING
    CHUNKING --> INDEXING
    INDEXING --> COMPLETED
    INDEXING --> RETRY_PENDING: Transient error
    RETRY_PENDING --> INDEXING
    MANUAL_REVIEW --> EXTRACTING: Corrected copy or retry decision
```

State names can be customized to your system. What matters is distinguishing received files, in-flight files, extracted files, files awaiting OCR, partially processed files, quarantined files, and indexed files.

To support safe reruns:

1. Generate `sourceId` and a checksum from the original file to identify identical input content.
2. Record the parser/OCR version and configuration used.
3. Persist outputs per page so only failed pages need reprocessing when possible.
4. Use stable chunk IDs and an upsert/delete-old-version workflow to prevent duplicate records.
5. Mark `COMPLETED` only after verifying chunk counts and successful storage writes.

If a file is partially processed, record the lists of succeeded and failed pages. Do not declare an entire document ready while critical pages remain unreadable.

## 10. Loading Processed Content into VectorStore

Once valid `Document` objects exist, the vector storage flow matches a standard pipeline:

```java
List<Document> pageDocuments = pageDocumentMapper.toDocuments(
    sourceId,
    sourceVersion,
    fileName,
    extractedPages
);

List<Document> chunks = tokenTextSplitter.apply(pageDocuments);
vectorStore.add(chunks);
```

In this example, `tokenTextSplitter` is a configured splitter and `extractedPages` contains only pages that passed validation. For documents with tables or complex layouts, use a structure-aware splitter or split by section rather than cutting strings arbitrarily. Verify that each chunk's metadata retains `sourceId`, `sourceVersion`, `pageNumber`, and `extractionMethod`.

OCR and embedding have independent costs. OCR generates text from images; embedding generates vectors from that text. You can cache OCR outputs by file checksum and engine version to avoid re-running OCR when only retrieval settings change. When upgrading the OCR engine or preprocessing, re-evaluate extracted text and consider regenerating embeddings since the input text may have changed.

## 11. Evaluating OCR Quality Before Indexing

Do not check only whether OCR returned a string. Evaluate quality per document and per page, especially with accented Vietnamese text, tables, numeric figures, and identifiers.

Automated checks can include:

- Ratio of pages containing text after extraction.
- Alphanumeric character count and ratio of unexpected characters.
- Ratio of pages requiring OCR relative to total pages.
- Engine confidence scores if available and calibrated.
- Detection of anomalous blank pages, repeated content, or out-of-order pages.
- Reconciliation of processed page count against the original file's page count.

For critical document sets, create a human-transcribed/verified ground-truth sample to measure Character Error Rate (CER) or Word Error Rate (WER). Add targeted checks for business fields such as contract numbers, product codes, monetary amounts, and dates, since a minor OCR error in these fields can drastically alter meaning.

Route documents with low confidence, missing text pages, or invalid critical fields to `MANUAL_REVIEW`. When a human corrects text, store the corrected text alongside reviewer and processing version details for auditability. Never silently replace OCR output with guesses from a language model.

## 12. Security and Privacy When Using OCR

Scanned documents can contain personal data, contracts, financial records, or internal secrets. Before sending images or PDFs to a cloud OCR service, determine whether the data is permitted to leave your perimeter, storage region, retention period, processing terms, and provider access controls.

For local OCR, restrict worker read/write permissions, keep engines and traineddata updated, run parsers in a sandbox, and purge temporary files per policy. For cloud services, authenticate using a secret manager, encrypt in transit, restrict processing regions, and avoid logging document contents. Apply the same tenant/ACL metadata when storing vectors so extracted content cannot be queried by unauthorized users.

## 13. Common Errors and Remediation

| Symptom | Possible Cause | Remediation |
|---|---|---|
| PDF displays text yet parser returns empty | PDF actually consists of scanned images | Render pages and run OCR; preserve page numbers in metadata |
| OCR returns wrong Vietnamese diacritics | Missing traineddata or poor image quality | Install proper language pack, deskew/denoise, and evaluate on Vietnamese samples |
| Duplicated content | OCR ran on pages that already had text or parser merged layers | Use a native-first with per-page OCR fallback strategy; check for duplicates |
| Table columns scrambled | OCR returned linear text without layout | Use layout/table extraction and preserve column/row labels |
| Some pages have no output | Blank pages, blurry images, broken pages, or OCR timeout | Track status per page, retry transient errors, and route quality issues to manual review |
| Corrupted file retried endlessly | No distinction between deterministic and transient errors | Classify error codes; quarantine broken files and retry only recoverable errors |
| Vector store contains empty or garbage chunks | No quality gate before chunking | Filter invalid content, inspect pages, and index only compliant data |
| Updated document still returns old version results | Old chunks were not replaced or deleted | Manage source versions and purge all chunks of older versions |

## 14. Key Takeaways

- Extract native text first; run OCR only for scanned pages or pages failing extraction quality checks.
- Evaluate page by page to handle mixed PDFs and avoid re-running OCR on cleanly extracted content.
- Preserve page numbers, sections, table structure, extraction method, and confidence when available.
- Distinguish corrupted files, encrypted files, unsupported formats, and transient OCR errors; each requires distinct handling.
- Never generate embeddings from empty pages or garbage text; quarantine and request reprocessing when unrecoverable.
- Persist ingestion state, checksums, engine versions, and stable IDs to support retries, audits, and updates.
- Call `VectorStore.add(...)` only after content is normalized, quality-checked, and enriched with source metadata.

When OCR and error handling sit at the right place in the pipeline, a Spring AI application can ingest both digital and scanned documents while safeguarding data quality and traceability before generating embeddings and running semantic search.
