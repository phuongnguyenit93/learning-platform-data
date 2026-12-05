# Testing Readers with Structured Documents and Encoding Errors

In a Retrieval-Augmented Generation (RAG) pipeline, readers convert source files into `Document` objects so subsequent steps can clean, chunk, embed, and index them. If a reader drops JSON fields, loses PDF page boundaries, misreads tables, or decodes Vietnamese text incorrectly, the error propagates throughout the entire pipeline. Embedding and retrieval cannot recover facts that were lost or corrupted during document reading.

Reader testing must verify both content and output structure: `Document` count, text, source metadata, locators, ordering, boundaries, and malformed-file handling. For multilingual text, you must test declared charsets, UTF-8, BOM, multi-byte characters, Unicode normalization, and invalid byte sequences. This lesson uses Spring AI readers and JUnit 5 to build a repeatable ingestion test suite.

## 1. Where Does the Reader Sit in RAG ETL?

The reader is the first step of ETL (Extract, Transform, Load):

1. **Extract:** read a file or resource and extract its content.
2. **Transform:** normalize, clean, enrich metadata, and split documents.
3. **Load:** generate embeddings and write `Document` objects into a vector store or search index.

```mermaid
flowchart TD
    A[Source file] --> B[Resource / MIME validation]
    B --> C[DocumentReader]
    C --> D[List Document]
    D --> E[Verify text and metadata]
    E --> F[Normalize / clean]
    F --> G[Chunking]
    G --> H[Embedding]
    H --> I[VectorStore / Search Index]
    J[JUnit fixtures] --> C
    J --> E
```

Reader tests focus on the output contract of the Extract step. You can add integration tests that verify the reader together with splitters, embeddings, and the vector store, but you should not rely on a single end-to-end test to replace unit tests for each reader. When a test fails, you need to know whether the fault lies in the parser, charset, metadata mapping, or data loading step.

## 2. Spring AI's DocumentReader Contract

Spring AI defines `DocumentReader` in the package:

```java
org.springframework.ai.document.DocumentReader
```

This interface extends `Supplier<List<Document>>`, providing `get()` and the default `read()` method. You can write ingestion code against the interface instead of depending on a concrete reader:

```java
DocumentReader reader = createReader(resource);
List<Document> documents = reader.read();
```

Commonly used readers:

| Reader | Source | Typical output unit |
|---|---|---|
| `TextReader` | TXT/plain text | One `Document` for the entire file |
| `JsonReader` | JSON | `Document` objects from content or selected elements |
| `PagePdfDocumentReader` | PDF | One `Document` per page or group of pages |
| `ParagraphPdfDocumentReader` | PDF | `Document` objects based on paragraph structure detected by the reader |
| `TikaDocumentReader` | DOC/DOCX, PPT/PPTX, PDF, HTML, and Tika-supported formats | Text extracted from the document |
| `MarkdownDocumentReader` | Markdown | Content sections based on reader configuration |
| `JsoupDocumentReader` | HTML | Content extracted from the DOM |

Do not assume every reader produces the same number of `Document` objects or preserves the same metadata. For example, `TextReader` typically produces a single `Document` for a text file; `PagePdfDocumentReader` can produce multiple `Document` objects tied to pages; `JsonReader` can create documents from selected keys. Tests must reflect the contract of the specific reader and configuration in use.

## 3. Define Test Criteria Before Writing Tests

A reader may not throw an exception yet still produce corrupted data. Therefore, checking that `documents` is non-empty is not enough.

| Test category | What to verify | Example bugs to catch |
|---|---|---|
| Count | Number of `Document` objects matches structure and configuration | JSON array unexpectedly collapsed into a single block |
| Content | Important fields, sentences, tables, or paragraphs are present | Reader drops the `description` field |
| Structure | Record, page, heading, or block boundaries are preserved | Two JSON records merge together |
| Metadata | Source ID, filename, page, section, and file type are accurate | Chunk loses its page locator |
| Ordering | Records or pages preserve the exact sequence | Page 3 appears before page 2 |
| Encoding | Characters are decoded accurately | Vietnamese turns into `Tiáº¿ng Viá»‡t` or replacement characters |
| Input errors | Malformed files are detected or quarantined per policy | JSON missing a closing bracket is silently ingested |
| Limits | Oversized or anomalously structured files are controlled | Document causes a sudden heap spike |

Prefer targeted assertions for critical business content rather than exact full-text comparisons. Parsers can change whitespace or line breaks between library versions. However, identifiers, numbers, negations, deadlines, and locators must be verified precisely.

## 4. Organize Fixtures for Reader Tests

Place sample files in `src/test/resources`, organized by reader and test goal:

```text
src/test/resources/reader-fixtures/
├── json/
│   ├── products-valid.json
│   ├── nested-records.json
│   ├── malformed.json
│   └── empty-array.json
├── text/
│   ├── vietnamese-utf8.txt
│   ├── vietnamese-windows-1258.txt
│   ├── utf8-bom.txt
│   └── malformed-utf8.bin
├── pdf/
│   ├── two-pages.pdf
│   ├── table-and-paragraphs.pdf
│   └── scanned-image-only.pdf
├── html/
│   ├── article-with-headings.html
│   └── malformed-fragment.html
└── markdown/
    └── handbook-sections.md
```

Fixtures should be small, properly licensed, and contain known facts. Do not use production documents containing personal or confidential data. For PDFs, create a fixture with distinct content on each page to verify page metadata. For JSON, include multiple records with different IDs and nested fields to catch mapping bugs.

Name fixtures after the test objective. Avoid using a single "sample.pdf" for all tests because readers cannot easily tell what it was built to verify, and editing that fixture can break multiple tests at once.

## 5. Testing TextReader with UTF-8

`TextReader` reads content from a Spring `Resource`. The default charset is UTF-8; you can explicitly set a charset using `setCharset(Charset)`. The reader also adds charset and source metadata and allows adding custom metadata via `getCustomMetadata()`.

Example testing a Vietnamese UTF-8 file:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.nio.charset.StandardCharsets;
import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.ai.document.Document;
import org.springframework.ai.reader.TextReader;
import org.springframework.core.io.ClassPathResource;

class TextReaderTest {

    @Test
    void readsVietnameseUtf8Text() {
        TextReader reader = new TextReader(
            new ClassPathResource("reader-fixtures/text/vietnamese-utf8.txt")
        );
        reader.setCharset(StandardCharsets.UTF_8);
        reader.getCustomMetadata().put("sourceId", "handbook-vi");

        List<Document> documents = reader.read();

        assertThat(documents).hasSize(1);
        Document document = documents.getFirst();
        assertThat(document.getText())
            .contains("Quy trình kiểm soát truy cập")
            .contains("phê duyệt")
            .contains("thời hạn 4 giờ làm việc");
        assertThat(document.getMetadata())
            .containsEntry("sourceId", "handbook-vi")
            .containsEntry("charset", "UTF-8");
    }
}
```

`getFirst()` requires Java 21 or later. If the project targets an older Java version, replace it with `documents.get(0)`. The strings in the assertions must actually exist in the fixture. This test confirms that the reader does not corrupt accented Vietnamese words and that the charset metadata is attached properly.

You should include tests for both the default charset and an explicitly configured charset. If production always receives UTF-8 files, setting the charset explicitly avoids depending on host machine configuration or the JVM default charset.

## 6. Testing Legacy Charsets and Encoding Mismatches

A file with valid bytes that is not encoded in the charset the reader expects can produce mojibake: readable-looking text with wrong characters. This is a dangerous bug because the pipeline can still embed and index the corrupted data without raising an error.

For example, a file created in Windows-1258 may be read as UTF-8. The application needs to obtain the charset from upload metadata, a manifest, or the source contract. Do not guess by trying multiple charsets and picking the one that "looks right" without a deterministic rule.

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.nio.charset.Charset;
import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.ai.document.Document;
import org.springframework.ai.reader.TextReader;
import org.springframework.core.io.ClassPathResource;

@Test
void readsLegacyTextWhenCharsetIsDeclared() {
    TextReader reader = new TextReader(
        new ClassPathResource("reader-fixtures/text/vietnamese-windows-1258.txt")
    );
    reader.setCharset(Charset.forName("windows-1258"));

    List<Document> documents = reader.read();

    assertThat(documents).hasSize(1);
    assertThat(documents.get(0).getText())
        .contains("Quy trình")
        .contains("phê duyệt");
}
```

The `windows-1258` charset is just an example of a legacy source. Select it only when the source system confirms that encoding. Legacy Vietnamese encodings such as TCVN3 or VNI cannot be solved simply by switching to Windows-1258; you may need a dedicated charset provider or transcoder.

### 6.1. Detecting Invalid UTF-8 Bytes with a Strict Decoder

`TextReader.setCharset(...)` lets you choose the charset, but it does not expose an API to configure `CodingErrorAction` on the decoder. If ingestion requirements mandate rejecting invalid bytes rather than silently replacing or ignoring them, validate the bytes with a strict decoder before passing the resource to the reader.

```java
import java.nio.ByteBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;

static String decodeUtf8Strict(byte[] bytes)
        throws CharacterCodingException {
    return StandardCharsets.UTF_8.newDecoder()
        .onMalformedInput(CodingErrorAction.REPORT)
        .onUnmappableCharacter(CodingErrorAction.REPORT)
        .decode(ByteBuffer.wrap(bytes))
        .toString();
}
```

Test with a UTF-8 byte sequence truncated in the middle of a multi-byte character:

```java
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import org.junit.jupiter.api.Test;

@Test
void rejectsMalformedUtf8Bytes() {
    byte[] malformed = {
        (byte) 0x54, (byte) 0x69, (byte) 0xE1,
        (byte) 0xBA
    };

    assertThatThrownBy(() -> decodeUtf8Strict(malformed))
        .isInstanceOf(CharacterCodingException.class);
}
```

`CodingErrorAction.REPORT` causes the decoder to throw an error on malformed or unmappable input. The other two behaviors to know are `REPLACE` (substituting a replacement character) and `IGNORE` (dropping invalid bytes). In business data ingestion, `IGNORE` can silently strip numbers or negation characters without a trace; if using `REPLACE`, you must detect and quarantine documents containing `U+FFFD` according to policy.

### 6.2. Do Not Confuse Encoding Errors with Charset Declaration Errors

Distinguish three cases:

| Case | Description | Handling |
|---|---|---|
| Malformed byte sequence | Bytes are invalid under the declared charset | Strict decoder reports an error; quarantine or reject |
| Charset mismatch | Bytes are valid under another charset but read with the wrong charset | Verify source charset and re-read with the correct charset |
| Different Unicode normalization | Two strings look identical visually but have different code points | Normalize per policy, keep original if needed for reconciliation |

Not every mojibake string raises an exception. A byte sequence can be structurally valid UTF-8 yet still not match the file's original encoding. Therefore, strict decoding only catches structurally invalid bytes, not every case where the wrong charset was selected.

## 7. Testing BOM and Unicode Normalization

Some UTF-8 files include a BOM at the start (`EF BB BF`). Depending on the reader or parser, the BOM may appear as a leading `U+FEFF` character in the content. Define your application's policy: keep it, strip it at the ingestion boundary, or let the parser handle it. Tests must explicitly assert that policy rather than assuming every reader strips the BOM.

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.nio.charset.StandardCharsets;

import org.junit.jupiter.api.Test;
import org.springframework.ai.reader.TextReader;
import org.springframework.core.io.ClassPathResource;

@Test
void appliesBomPolicyToTextContent() {
    TextReader reader = new TextReader(
        new ClassPathResource("reader-fixtures/text/utf8-bom.txt")
    );
    reader.setCharset(StandardCharsets.UTF_8);

    String text = reader.read().get(0).getText();

    // Example application policy: strip BOM if present at the start of content.
    String normalized = text.startsWith("\uFEFF")
        ? text.substring(1)
        : text;

    assertThat(normalized).startsWith("User guide document");
}
```

Unicode can represent the same visual character either as a precomposed code point or as a base character plus combining marks. For example, accented Vietnamese characters can appear in NFC or NFD form. If the pipeline needs string matching, deduplication, or exact term search, standardize on a single normalization form.

```java
import java.text.Normalizer;

String nfc = Normalizer.normalize(text, Normalizer.Form.NFC);
```

Do not strip diacritics or alter the original text solely to make retrieval easier. You can store the original text for display/citations and a separate normalized field for search. Tests should verify both the display content and the normalized form according to policy.

## 8. Testing JsonReader with Structured Documents

`JsonReader` reads JSON and converts it into a list of `Document` objects. You can specify which keys to use as text content via the constructor `JsonReader(Resource, String... jsonKeysToUse)`. The `get(String pointer)` API supports JSON Pointer to read a subtree of the JSON structure.

Fixture `products-valid.json`:

```json
[
  {
    "id": "P-100",
    "title": "Access Controller",
    "description": "Manages permission requests and approvals.",
    "content": "Administrators approve production permissions.",
    "internalNote": "Do not include this field in searchable content."
  },
  {
    "id": "P-200",
    "title": "Audit Log",
    "description": "Records access permission changes.",
    "content": "Stores actor, timestamp, and operation result.",
    "internalNote": "Internal use only."
  }
]
```

Test selecting only the business keys that should be indexed:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.ai.document.Document;
import org.springframework.ai.reader.JsonReader;
import org.springframework.core.io.ClassPathResource;

@Test
void extractsSelectedJsonFieldsIntoDocuments() {
    JsonReader reader = new JsonReader(
        new ClassPathResource("reader-fixtures/json/products-valid.json"),
        "title", "description", "content"
    );

    List<Document> documents = reader.read();

    assertThat(documents).hasSize(2);
    assertThat(documents.get(0).getText())
        .contains("Access Controller")
        .contains("Manages permission requests")
        .contains("Administrators approve");
    assertThat(documents.get(1).getText())
        .contains("Audit Log")
        .contains("actor, timestamp, and operation result");
    assertThat(documents.stream().map(Document::getText).toList())
        .noneMatch(text -> text.contains("Internal use only"));
}
```

The final assertion checks that sensitive internal content is not leaked into the document text. If you need to preserve the JSON `id` as `sourceId` or `recordId` metadata, configure an appropriate `JsonMetadataGenerator` or write a post-reader adapter. Do not assume `JsonReader` automatically maps every JSON field into metadata under your desired key names.

### 8.1. Testing JSON Pointer

For nested JSON, you can test reading a specific branch using JSON Pointer:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.ai.document.Document;
import org.springframework.ai.reader.JsonReader;
import org.springframework.core.io.ClassPathResource;

@Test
void readsOnlyTheRequestedJsonPointer() {
    JsonReader reader = new JsonReader(
        new ClassPathResource("reader-fixtures/json/nested-records.json"),
        "title", "body"
    );

    List<Document> documents = reader.get("/departments/security/0");

    assertThat(documents).isNotEmpty();
    assertThat(documents.get(0).getText())
        .contains("Security review");
}
```

JSON Pointer uses `/` syntax to locate elements per RFC 6901. If the pointer is invalid or does not find the expected structure, tests must verify the behavior of the `JsonReader` version in use; never silently fall back to reading the entire file, as that could index out-of-scope data.

### 8.2. Testing Malformed JSON

Failure fixtures should include trailing commas, missing brackets, wrong data types in required positions, or empty files. For example:

```java
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import org.junit.jupiter.api.Test;
import org.springframework.ai.reader.JsonReader;
import org.springframework.core.io.ClassPathResource;

@Test
void rejectsMalformedJson() {
    JsonReader reader = new JsonReader(
        new ClassPathResource("reader-fixtures/json/malformed.json"),
        "title", "content"
    );

    assertThatThrownBy(reader::read)
        .isInstanceOf(RuntimeException.class);
}
```

Do not couple tests to a specific exception subclass if the reader API does not guarantee a stable exception type. You can inspect the root cause inside tests for your application adapter while verifying that the malformed file is logged and excluded from the vector store.

## 9. Testing PDF Readers and Page Metadata

`PagePdfDocumentReader` uses PDFBox to read PDFs and create `Document` objects per page or group of pages. `PdfDocumentReaderConfig` lets you configure `pagesPerDocument`, top/bottom margins, and the extracted text formatter.

Example configuring one `Document` per page:

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.reader.pdf.PagePdfDocumentReader;
import org.springframework.ai.reader.pdf.config.PdfDocumentReaderConfig;
import org.springframework.core.io.ClassPathResource;

PagePdfDocumentReader reader = new PagePdfDocumentReader(
    new ClassPathResource("reader-fixtures/pdf/two-pages.pdf"),
    PdfDocumentReaderConfig.builder()
        .withPagesPerDocument(1)
        .build()
);

List<Document> documents = reader.read();
```

Tests should verify:

- The number of `Document` objects matches the number of content pages according to the fixture and configuration.
- Page 1 text is not mixed with markers specific to page 2.
- Start/end page metadata accurately reflects the source pages.
- `Document` ordering follows page order.
- Vietnamese characters, symbols, and numbers in the PDF are extracted accurately.

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.ai.document.Document;
import org.springframework.ai.reader.pdf.PagePdfDocumentReader;
import org.springframework.ai.reader.pdf.config.PdfDocumentReaderConfig;
import org.springframework.core.io.ClassPathResource;

@Test
void preservesPdfPageBoundariesAndMetadata() {
    PagePdfDocumentReader reader = new PagePdfDocumentReader(
        new ClassPathResource("reader-fixtures/pdf/two-pages.pdf"),
        PdfDocumentReaderConfig.builder()
            .withPagesPerDocument(1)
            .build()
    );

    List<Document> documents = reader.read();

    assertThat(documents).hasSize(2);
    assertThat(documents.get(0).getText()).contains("PAGE_ONE_MARKER");
    assertThat(documents.get(0).getText()).doesNotContain("PAGE_TWO_MARKER");
    assertThat(documents.get(1).getText()).contains("PAGE_TWO_MARKER");
    assertThat(documents.get(0).getMetadata())
        .containsEntry(PagePdfDocumentReader.METADATA_START_PAGE_NUMBER, 1)
        .containsEntry(PagePdfDocumentReader.METADATA_END_PAGE_NUMBER, 1);
}
```

Numeric types in metadata must be verified according to the adapter and library version. If a backend or reader returns different `Integer`/`Long` types, tests can assert `Number.intValue()` rather than depending on a specific boxed type. When `pagesPerDocument > 1`, verify both start page and end page.

A PDF may contain a text layer, tables, images, or only scanned images. `PagePdfDocumentReader` does not automatically provide OCR for scanned PDFs. If a scanned fixture without a text layer produces empty output, that may be expected behavior; the pipeline needs to detect it and route it to an appropriate OCR reader/service. Never treat a non-empty `Document` list as proof that the entire PDF was read completely.

## 10. Testing TikaDocumentReader and Size Limits

`TikaDocumentReader` uses Apache Tika to extract text from multiple formats such as PDF, DOC/DOCX, PPT/PPTX, and HTML. This reader returns extracted text in a `Document`; if you need page-level or paragraph-level splitting for PDFs, use a specialized PDF reader.

For Tika, tests should focus on required content and source metadata rather than byte-for-byte full-text comparisons. The parser may vary whitespace, the ordering of certain elements, or table representations across formats and versions.

Cases to include:

- DOCX with headings, paragraphs, tables, and hyperlinks.
- PPTX with multiple slides, titles, and bullets.
- HTML with navigation, footer, and main body content.
- Files whose content exceeds the extracted character limit.
- Corrupted files or MIME types that do not match the file extension.

Current Spring AI documentation sets a default extracted character limit for Tika to prevent a single file from allocating excessive text on the heap; check the constants and constructors in the release train you use before customizing it. An extracted text limit does not replace an upload byte size limit. For untrusted files, enforce limits on input bytes, processing time, and parser resources.

## 11. Testing Structured HTML and Markdown

Readers for HTML and Markdown should be tested against content structure, not just character counts.

For HTML:

- Verify that the title and main content are preserved.
- Confirm that navigation, cookie banners, and footers are excluded from context if selectors filter them out.
- Check headings, links, and anchors needed for citations.
- Check HTML entities, Unicode characters, and script/style content handling.

For Markdown:

- Verify heading hierarchy and section boundaries.
- Verify code blocks, blockquotes, lists, and tables.
- Confirm reader configuration regarding keeping or stripping code blocks or blockquotes.
- Ensure code is not concatenated into paragraphs in a way that corrupts meaning.

If the application uses `JsoupDocumentReader` or `MarkdownDocumentReader`, create structured fixtures and test the exact constructor/builder configuration for your Spring AI version. Do not assume the reader automatically preserves every anchor or original formatting.

## 12. Post-Reader Text Normalization

Readers should be responsible for extraction. Normalization steps should be separated into dedicated transformers so they are easier to test and avoid unintended modifications to raw data.

A normalization pipeline may include:

1. Normalizing `CRLF`/`CR` line endings to `LF` if needed.
2. Stripping a leading BOM according to policy.
3. Applying Unicode NFC normalization to search fields if required by policy.
4. Removing invalid control characters while keeping meaningful tabs/newlines.
5. Collapsing consecutive whitespace without erasing heading or paragraph boundaries.
6. Checking for `U+FFFD` replacement character sequences.
7. Retaining the original text or a content hash for reconciliation in case of disputes.

Do not strip all punctuation or line breaks. In technical documentation, `.` in versions, `:` in error codes, `-` in identifiers, and newlines in code carry meaning. For tables, column and row order must be preserved with explicit structure or delimiters.

## 13. Testing Readers Through an Ingestion Service

In applications, the reader is typically selected based on file type. Wrap reader selection in a service so you can test MIME, charset, and error policies before running the parser.

```java
public interface ReaderFactory {
    DocumentReader create(Resource resource, IngestionDescriptor descriptor);
}

public record IngestionDescriptor(
    String filename,
    String mediaType,
    Charset charset,
    long contentLength
) {}
```

Service tests can mock `ReaderFactory` to verify orchestration while using real readers in integration tests:

```java
@Test
void doesNotIndexWhenReaderFails() {
    DocumentReader reader = () -> {
        throw new IllegalStateException("Malformed source document");
    };

    when(readerFactory.create(resource, descriptor)).thenReturn(reader);

    assertThatThrownBy(() -> ingestionService.ingest(resource, descriptor))
        .isInstanceOf(DocumentIngestionException.class);

    verifyNoInteractions(vectorStore);
}
```

This test uses Mockito to verify that when the reader fails, the vector store receives no documents. `DocumentIngestionException`, `IngestionService`, and `ReaderFactory` are application abstractions, not Spring AI APIs. In practice, record the ingestion state as failed or quarantined so retry jobs do not create partial records.

## 14. Security Testing for Resource Selection and Parsers

Spring AI readers typically accept a Spring `Resource`. Never construct a reader directly from a user-supplied URL without validation. Doing so can expose internal paths, metadata endpoints, or unintended resources.

Security tests should cover:

- Accepting only allowlisted schemes and storage locations.
- Preventing clients from passing `file://`, `http://localhost`, or internal URLs for the reader to fetch.
- Normalizing and validating file paths against path traversal.
- Enforcing limits on upload size, page count, slide count, record count, and extracted characters.
- Enforcing parser timeouts and concurrency limits.
- Quarantining files with MIME mismatches, anomalous structures, or excessive decompression ratios.
- Avoiding logging sensitive document contents when the parser fails.
- Preventing failed or partially read files from entering the vector store as if ingestion succeeded.

Reader tests can use a mock `Resource` to verify that the service only opens validated resources. Integration tests should run against real files to confirm the parser handles the content properly.

## 15. Test Matrix by Reader Type

| Reader | Positive fixtures | Negative fixtures | Key assertions |
|---|---|---|---|
| `TextReader` | Vietnamese UTF-8, declared legacy charset | Malformed bytes, wrong charset, BOM | Text, charset metadata, source, replacement characters |
| `JsonReader` | Arrays, nested objects, selected keys, JSON Pointer | Malformed JSON, invalid pointer, empty file | Document count, field text, no unselected fields leaked |
| `PagePdfDocumentReader` | Multi-page PDF with tables and paragraphs | Corrupted PDF, scanned PDF without text layer | Page count, start/end page, text markers, ordering |
| `TikaDocumentReader` | DOCX/PPTX/HTML/PDF | MIME mismatch, corrupted file, oversized text | Required content, source metadata, resource limits |
| `JsoupDocumentReader` | HTML with main content, headings, links | Empty HTML, non-matching selector | Main content, nav/footer exclusion, required anchors |
| `MarkdownDocumentReader` | Headings, lists, code, blockquotes | Empty Markdown or unclosed structure | Sections, code blocks, ordering, and reader configuration |

Each test should have a name describing its expected behavior. Avoid writing one giant test that invokes every reader and only asserts the total `Document` count, because such a test makes it hard to pinpoint which reader failed.

## 16. Stability and Regression Testing

A parser or dependency upgrade can change extraction behavior. A small regression suite helps detect unexpected shifts before deploying to production.

For each critical fixture, store an expected manifest:

```json
{
  "fixture": "two-pages.pdf",
  "reader": "PagePdfDocumentReader",
  "expectedDocuments": 2,
  "requiredTextMarkers": ["PAGE_ONE_MARKER", "PAGE_TWO_MARKER"],
  "expectedPageRanges": [[1, 1], [2, 2]],
  "requiredMetadata": ["source", "startPage", "endPage"]
}
```

The manifest above only illustrates an application test schema; real metadata names should use the reader's constants/APIs. Avoid snapshotting the entire text of long documents if minor whitespace changes would fail tests without affecting meaning. Instead, verify markers, critical fields, structure, metadata, and selected normalized passages.

When upgrading Spring AI, Tika, PDFBox, or Jackson:

1. Re-run the standard fixture suite against the old and new versions.
2. Compare `Document` counts, marker content, metadata, and locators.
3. Review whitespace/formatting differences separately from factual differences.
4. Check encoding and parser exception behavior.
5. Update the baseline only after confirming the differences are acceptable.

## 17. Measuring Reader Quality

Beyond unit test pass/fail results, the ingestion pipeline can track:

| Metric | Meaning |
|---|---|
| `reader_success_rate` | Proportion of files read successfully |
| `reader_empty_output_rate` | Proportion of valid files producing no text output |
| `reader_document_count` | Number of `Document` objects produced per file |
| `reader_extracted_chars` | Number of characters extracted |
| `reader_replacement_char_count` | Number of `U+FFFD` characters in the output |
| `reader_parse_latency` | Parse duration by file type and size |
| `reader_failure_by_reason` | Failures broken down by encoding, malformed structure, timeout, unsupported type |
| `reader_metadata_coverage` | Proportion of `Document` objects having required source/page/section metadata |
| `reader_content_marker_coverage` | Proportion of fixtures or documents retaining key markers after parsing |

Do not log full document text in telemetry. You can log the hash, source ID, MIME type, byte size, parser version, declared charset, character count, and error code. For sensitive documents, enforce log access controls and retention limits.

## 18. Common Issues and Fixes

| Symptom | Possible cause | Fix |
|---|---|---|
| Vietnamese turns into mojibake | Read using the wrong charset | Obtain charset from source, set `TextReader.setCharset`, test encoding fixtures |
| `�` appears in content | Decoder replaced invalid bytes with replacement character | Strict decode before ingestion or quarantine output containing `U+FFFD` |
| Empty text from PDF | Scanned PDF has no text layer or parser failed to extract | Detect empty output and route to appropriate OCR |
| JSON yields fewer Documents than expected | Incorrect JSON structure or key selection | Inspect fixture, `jsonKeysToUse`, and JSON Pointer |
| Sensitive fields appear in Document | Reader selects too many keys or mapping does not filter | Specify keys explicitly and filter fields before indexing |
| Page numbers lost after PDF reader | Metadata dropped when creating new Documents or adapter fails to copy metadata | Verify metadata immediately after reader and through each transform step |
| Output changes after parser upgrade | Parser/analyzer version behavior changed | Run regression fixtures and classify differences |
| Large file causes OOM | Missing input byte or extracted character limits | Enforce limits on upload size, parser output, timeouts, and concurrency |
| External URL accessed by reader | Directly using client-supplied URL | Resolve resources from validated internal storage |
| Malformed file enters vector store | Exception swallowed or ingestion lacks transactional state | Fail the pipeline, quarantine, and commit only when all read steps succeed |

## 19. Workflow for Building a Reader Test Suite

1. List all source types and readers used in ingestion.
2. Define expected output units, metadata, and locators for each reader.
3. Create small structured fixtures containing known facts.
4. Write positive tests for content, `Document` count, ordering, and metadata.
5. Write negative tests for corrupted files, malformed structure, wrong charsets, and malformed bytes.
6. Use a strict decoder if policy requires rejecting malformed input; do not rely on default replacement behavior.
7. Test Unicode BOM, NFC/NFD, and multi-byte Vietnamese characters.
8. Verify PDF page boundaries, JSON records, HTML/Markdown headings, and indexable fields.
9. Test orchestration: if the reader fails, no partial data is written to the vector store.
10. Enforce limits on size, parse duration, and resource location for untrusted files.
11. Save a regression baseline and re-run it when upgrading Spring AI or parser dependencies.
12. Monitor parse success, empty output, replacement characters, metadata coverage, and latency.

## 20. Pre-Production Checklist for Readers

- [ ] Representative fixtures exist for every supported file type.
- [ ] Tests cover Vietnamese UTF-8 content and legacy charsets if real sources use them.
- [ ] Tests cover malformed bytes and enforce a clear reject/replace/quarantine policy.
- [ ] Tests cover BOM and Unicode normalization.
- [ ] Tests cover nested JSON, selected keys, and malformed JSON.
- [ ] Tests cover multi-page PDFs, page metadata, and scanned PDFs.
- [ ] Tests cover DOCX/PPTX/HTML/Markdown if the system accepts those formats.
- [ ] Tests verify source, page, section, and locator metadata after the reader.
- [ ] Tests confirm reader failure writes no partial data to the vector store.
- [ ] Limits are enforced for input bytes, text output, timeouts, and concurrency.
- [ ] Arbitrary user-supplied resource URLs are disallowed.
- [ ] Regression tests run when upgrading Spring AI and parser dependencies.
- [ ] Telemetry avoids leaking sensitive document content.

Reader testing safeguards the input data quality of a RAG system. With Spring AI, `DocumentReader` provides a common integration point, while `TextReader`, `JsonReader`, PDF readers, and `TikaDocumentReader` each have distinct ways of constructing `Document` objects and metadata. A structured fixture suite, strict encoding tests, locator checks, and negative tests for malformed files catch lost or corrupted data before embedding and indexing. When readers feed only verified data into the pipeline, downstream retrieval and citations rest on a reliable foundation.

## References

- [Spring AI 2.1.0 — Document Readers](https://docs.spring.io/spring-ai/reference/api/etl-pipeline.html)
- [Spring AI 2.1.0 — JSON and Text Document Readers](https://docs.spring.io/spring-ai/reference/integrations/document-readers/json-text.html)
- [Spring AI 2.1.0 — PDF Document Readers](https://docs.spring.io/spring-ai/reference/integrations/document-readers/pdf.html)
- [Spring AI API — DocumentReader](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/document/DocumentReader.html)
- [Spring AI API — JsonReader](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/reader/JsonReader.html)
- [Spring AI API — TextReader](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/reader/TextReader.html)
- [Java API — CharsetDecoder](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/charset/CharsetDecoder.html)
