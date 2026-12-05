# Reading PDFs by Page or Paragraph with PDF DocumentReaders

In a Spring AI pipeline, PDFs are often an input knowledge source for semantic search and RAG. Before generating embeddings, the application must extract PDF content into `Document` objects so it can be cleaned, chunked, enriched with metadata, and loaded into a `VectorStore`.

Spring AI provides PDF readers with different content-splitting strategies. `PagePdfDocumentReader` fits when you need to preserve page boundaries; `ParagraphPdfDocumentReader` fits when you want to organize content by sections or paragraphs based on provided table-of-contents information. Reader selection directly impacts each `Document`'s context, source citation capability, and downstream retrieval quality.

## 1. Position of PDF DocumentReader in the Pipeline

A PDF reader converts a PDF resource into a list of `Document` objects. Each output document is a unit of content that subsequent steps can process independently.

```mermaid
flowchart LR
    A[Source PDF] --> B[PDF DocumentReader]
    B --> C[List of Documents]
    C --> D[Clean and enrich metadata]
    D --> E[Chunking if needed]
    E --> F[EmbeddingModel]
    F --> G[VectorStore]
    G --> H[Semantic Search]
    H --> I[RAG context and citations]
```

Component roles:

| Component | Role |
|---|---|
| `PagePdfDocumentReader` | Extracts PDF and groups content by page or configured page count |
| `ParagraphPdfDocumentReader` | Splits content into sections/paragraphs based on PDF table-of-contents info |
| `Document` | Carries text content and metadata for each extracted unit |
| `DocumentTransformer` | Normalizes, filters, or splits documents after reading |
| `EmbeddingModel` | Converts document content into vectors |
| `VectorStore` | Stores vectors, content, and metadata for search |

The PDF reader is responsible for extracting and structuring content. It does not automatically guarantee that extracted text is clean, table structure is intact, or content is ready for embedding.

## 2. Preparing Dependencies

PDF readers reside in a separate Spring AI integration module. When using the Spring AI BOM to manage versions, you can declare the dependency without specifying individual artifact versions:

```xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-pdf-document-reader</artifactId>
</dependency>
```

Gradle example:

```groovy
dependencies {
    implementation("org.springframework.ai:spring-ai-pdf-document-reader")
}
```

Ensure the dependency version aligns with your active Spring AI BOM. The PDF reader builds upon underlying PDF processing libraries; ordinarily you do not need to call PDFBox directly when using the reader abstraction. If your project declares separate PDFBox dependencies or versions, check for dependency conflicts before deploying.

## 3. Reading PDFs by Page with PagePdfDocumentReader

### 3.1. When Should You Use the Page Reader?

`PagePdfDocumentReader` reads PDF content and generates documents per page or page group. It is a good fit when:

- Accurate source page number citation is required.
- The document has a clear page-oriented layout such as manuals, reports, or technical docs.
- You want to keep pages as the initial processing unit before deciding on smaller chunks.
- You need to verify extraction quality by comparing each page against the original PDF.

If configured for one page per document, one PDF page typically corresponds to one `Document`. If configured for multiple pages per document, the reader combines the content of those pages into a larger unit. Page grouping affects content size and granular passage retrieval.

### 3.2. Example Reading a PDF Page by Page

The following example uses `ClassPathResource` to read a file on the classpath:

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.reader.pdf.PagePdfDocumentReader;
import org.springframework.ai.reader.pdf.config.PdfDocumentReaderConfig;
import org.springframework.core.io.ClassPathResource;
import org.springframework.core.io.Resource;

public class PdfPageReaderExample {

    public List<Document> readPages() {
        Resource pdf = new ClassPathResource("pdf/operations-manual.pdf");

        PagePdfDocumentReader reader = new PagePdfDocumentReader(
                pdf,
                PdfDocumentReaderConfig.builder()
                        .withPageTopMargin(0)
                        .withPageBottomMargin(0)
                        .withPagesPerDocument(1)
                        .build()
        );

        return reader.get();
    }
}
```

`DocumentReader` provides the document list via `get()`. With the configuration above, the reader does not trim top/bottom margins and produces one page per document. File names and packages may vary across version branches; use the API matching your project's Spring AI BOM.

### 3.3. Meaning of Configuration Options

| Option | Meaning | When to Adjust |
|---|---|---|
| `withPageTopMargin(...)` | Top page area to skip during extraction | Use when repeated headers introduce noise |
| `withPageBottomMargin(...)` | Bottom page area to skip during extraction | Use when repeated footers, page numbers, or copyright lines introduce noise |
| `withPagesPerDocument(...)` | Number of pages grouped into one document | Increase when content requires continuous multi-page context |

Margin values are layout parameters of the reader, not a percentage of content to delete. Inspect outputs before increasing margins: headers may contain chapter titles, document IDs, or critical version info. Excessive trimming can drop content at the top or bottom of pages.

### 3.4. One Page or Multiple Pages per Document?

Suppose a PDF has 90 pages:

| Configuration | Approximate Documents | Pros | Cons |
|---|---:|---|---|
| 1 page/document | 90 | Easy page citation and error inspection | Pages can be too short or lack context |
| 3 pages/document | 30 | Preserves context across adjacent pages | Retrieval results may include unrelated parts |
| 5 pages/document | 18 | Reduces number of documents to index | Harder to pinpoint exact passages and may exceed token limits |

The counts above illustrate uniform division only, excluding blank pages or pages skipped by the reader. No single configuration fits every PDF. Evaluate actual text length, information density, and how users phrase queries to select the right page count.

## 4. Reading PDFs by Section or Paragraph with ParagraphPdfDocumentReader

### 4.1. When Should You Use the Paragraph Reader?

Some documents are structured into chapters, sections, and subsections. Splitting purely by page can split a section across two pages, while a single page can hold multiple unrelated sections. `ParagraphPdfDocumentReader` supports organizing content into paragraphs or sections using table-of-contents (TOC) information supplied to the reader.

This reader style fits when:

- The PDF has a reliable table of contents or section structure.
- Users commonly query by chapter title, section, or topic.
- Content within a section must stay together so embeddings have full context.
- You want retrieval results to match meaningful content units rather than arbitrary physical pages.

The paragraph reader depends on TOC quality and how the TOC maps to PDF pages. If the TOC has wrong page numbers, missing sections, or mismatches the document version, output document boundaries can be inaccurate.

### 4.2. Preparing the Table of Contents

For structured PDFs, identify section headings and their corresponding starting pages. Depending on the implementation and reader version, the TOC can be supplied as a separate resource in a format supported by the reader.

Before using a TOC, verify:

1. Headings in the TOC match headings displayed in the PDF.
2. Starting page numbers follow the same convention as the reader (e.g., physical PDF pages vs. printed document page numbers).
3. Subsections are ordered properly.
4. Sections do not overlap or skip pages.
5. The TOC matches the exact PDF version being ingested.

Do not fabricate a TOC by guessing page numbers from chapter names. If a PDF lacks clear structure, start with the page reader and perform chunking based on extracted text.

### 4.3. Initializing ParagraphPdfDocumentReader

The paragraph reader uses the PDF along with TOC information per the contract of your Spring AI version. The initialization pattern typically looks like:

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.reader.pdf.ParagraphPdfDocumentReader;

// pdfLocation and tocLocation are application resource locations.
ParagraphPdfDocumentReader reader = new ParagraphPdfDocumentReader(
        pdfLocation,
        tocLocation
);

List<Document> sections = reader.get();
```

`pdfLocation` points to the PDF; `tocLocation` points to the table-of-contents resource in the format supported by the reader. This snippet illustrates the initialization boundary rather than a universal TOC JSON schema across all versions. Check the constructors and TOC schema of your declared Spring AI artifact.

If the reader creates one document per section, a document may span multiple pages. Therefore, start/end page metadata or section titles must be retained for citations. Inspect `getMetadata()` on actual outputs to see what metadata the reader supplies and add standardized application fields if needed.

## 5. Comparing PagePdfDocumentReader and ParagraphPdfDocumentReader

| Criterion | PagePdfDocumentReader | ParagraphPdfDocumentReader |
|---|---|---|
| Splitting unit | Page or page group | Section/paragraph per TOC |
| Additional input | Page and margin configuration | Suitable table-of-contents info |
| PDF structure dependency | Lower; mainly requires extractable text | Higher; TOC must match PDF |
| Citation capability | Convenient by page number | Convenient by section; must retain page range |
| Best-fit scenarios | Reports, short docs, PDFs without reliable TOC | Books, handbooks, procedures with clear chapters/sections |
| Primary risk | A page may cut across ideas or contain multiple topics | Inaccurate TOC can create wrong section boundaries |

You do not have to choose exclusively one splitting approach. A pipeline can read a PDF by page, then apply a heading-based segmentation step to build section chunks. This is helpful when a PDF lacks a formal TOC yet has cleanly extractable headings.

## 6. Inspecting Output Documents

After calling `get()`, check the document count, content, and metadata before moving to embedding.

```java
List<Document> pages = reader.get();

for (int i = 0; i < pages.size(); i++) {
    Document page = pages.get(i);

    System.out.println("Document ID: " + page.getId());
    System.out.println("Metadata: " + page.getMetadata());
    System.out.println("Text length: "
            + (page.getText() == null ? 0 : page.getText().length()));
}
```

Do not assume page metadata keys share the same names across all readers or versions. Inspect the output metadata, then map source information to a unified application schema, for example:

| Standardized Field | Example | Purpose |
|---|---|---|
| `source` | `operations-manual.pdf` | Source name |
| `documentId` | `operations-manual-v4` | Original document identifier |
| `pageStart` | `12` | Starting page |
| `pageEnd` | `14` | Ending page |
| `section` | `4.2 Restart procedure` | Source section if identifiable |
| `version` | `4.0` | Document version |
| `ingestedAt` | ingestion timestamp | Processing run tracking |

If the reader only returns a starting page, do not infer `pageEnd` when a document might span multiple pages. Record the page range from configuration or a reliable TOC.

## 7. Handling Scanned PDFs and Complex Layouts

### 7.1. Text-Layer PDFs vs. Scanned PDFs

PDFs can contain selectable/copyable text, or purely images of each page.

- **Text-layer PDF:** PDF readers can extract characters directly.
- **Scanned PDF:** each page is primarily an image; standard text-extraction readers may return empty or minimal text.

For scanned PDFs, run OCR beforehand or use an appropriate OCR pipeline. After OCR, assemble text along with page and source metadata before feeding into chunking, embedding, and vector storage. OCR can misread characters, Vietnamese diacritics, numbers, or tables; critical content must be verified against the original page images.

### 7.2. Tables, Multi-Column Layouts, Headers, and Footers

PDFs are designed for visual presentation, not necessarily linear reading order. Common issues include:

- Two-column text concatenated in the wrong reading order.
- Tables losing relationships between column headers and cell values.
- Repeated headers/footers appearing inside every document.
- Footnotes injected mid-paragraph.
- Chapter headings sitting at the bottom of a page while body text starts on the next page.
- Special characters, end-of-line hyphens, or Vietnamese diacritics extracted incorrectly.

Sample representative pages: normal pages, table pages, figure pages, two-column pages, and chapter-opening pages. If the reader fails to preserve needed structure, consider specialized preprocessing for those page types instead of applying one uniform cleanup rule across the entire PDF.

### 7.3. Do Not Strip Content Merely Because It Looks Like Noise

Headers/footers can be noise if they merely repeat the publisher name, but they can also contain security classifications, document codes, or version numbers. Before cropping margins or removing repeated strings, determine their business significance.

For documents with tables, preserve units and column headers. For instance, `95` lacks full semantics without the label `p95 latency (ms)`. For security procedures, never strip negations, conditions, or exceptions because they can completely reverse policy meaning.

## 8. Cleaning and Chunking After Reading PDFs

A page document is not always an optimal chunk for embedding. A page may cover multiple topics or exceed the model's token limit. Conversely, a page with only a few lines may need merging with the next page for sufficient context.

A typical processing workflow includes:

1. Normalizing whitespace and line breaks introduced by PDF extraction.
2. Removing repeated headers/footers confirmed to be unnecessary.
3. Restoring headings, sections, tables, and lists into logical structures.
4. Splitting by heading, paragraph, or tokens depending on content type.
5. Retaining sufficient overlap when passages are split across content boundaries.
6. Adding parent ID, page numbers, and section titles to metadata.
7. Checking chunk sizes against embedding model limits.

Example metadata for a chunk derived from PDF pages:

```java
Document chunk = Document.builder()
        .id("operations-manual-v4:section-4-2:chunk-001")
        .text("Before restarting the service, verify the health check status...")
        .metadata("source", "operations-manual.pdf")
        .metadata("documentId", "operations-manual-v4")
        .metadata("section", "4.2 Restart procedure")
        .metadata("pageStart", 12)
        .metadata("pageEnd", 13)
        .build();
```

This represents a document after transformation, not necessarily the raw output of the PDF reader. Chunk IDs should be deterministic based on document, version, and logical position to support updates or re-indexing.

## 9. Loading PDF Documents into VectorStore

After reading, cleaning, and enriching metadata, the application can add documents to `VectorStore`. The vector store typically invokes the configured `EmbeddingModel` to generate vectors and persist them with text and metadata.

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.ai.reader.pdf.PagePdfDocumentReader;

public class PdfIngestionService {

    private final VectorStore vectorStore;

    public PdfIngestionService(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    public void indexPdf(PagePdfDocumentReader reader) {
        List<Document> pages = reader.get();

        List<Document> prepared = pages.stream()
                .filter(document -> document.getText() != null)
                .filter(document -> !document.getText().isBlank())
                .toList();

        vectorStore.add(prepared);
    }
}
```

This example illustrates transferring extracted documents into the vector store. In production applications, add normalization, source metadata, chunking, quality checks, and version handling before calling `add`. If the reader is instantiated inside the service, inject a `Resource` or factory to manage PDF paths cleanly.

Avoid calling `vectorStore.add()` directly on raw outputs if the PDF contains empty text, duplicate content, or missing source metadata. When a document changes, delete or update old chunks by ID and version so retrieval never mixes two versions.

## 10. Retrieval and Citing PDF Pages

When retrieval returns a chunk, source metadata enables the application to display the relevant document and page. For example, an answer can cite “Operations Manual, pages 12–13, section 4.2”.

For reliable citations:

- Retain the filename or source URL.
- Store physical page numbers or explicit page ranges.
- When using the paragraph reader, retain the section title and corresponding page range.
- Retain the PDF version or effective date.
- Do not infer page numbers from document index if the reader grouped or skipped pages.
- When a chunk spans multiple pages, store the full required source range.

Citation metadata must be verified against the original content. A chunk may contain text extracted across multiple page regions; for auditability, retain the document identifier and ability to reopen the original PDF.

## 11. Common Errors When Reading PDFs

| Error | Common Cause | Remediation |
|---|---|---|
| Document has empty text | Scanned PDF or non-standard font encoding | Run OCR or use a suitable extractor; inspect original pages |
| Repeated headers/footers in every chunk | Margins unconfigured or uncleaned | Inspect repeated content and trim selectively |
| Missing top/bottom lines on pages | Margins cropped too aggressively | Reduce margins and inspect sample pages |
| Columns scrambled in tables | PDF lacks explicit table structure | Use a table extractor or specialized preprocessing |
| Paragraphs split across two pages | Page reader creates documents by page | Merge pages or re-chunk by heading/paragraph |
| TOC points to wrong content | TOC mismatches version or page-numbering convention | Sync TOC and PDF, verify page mappings |
| Retrieval results lack source attribution | Source/page metadata not preserved | Enrich metadata before indexing |
| Mixing old and new version content | Old chunks not updated/deleted | Use stable IDs, versions, and a re-indexing workflow |
| Chunks too long | Too many pages or sections grouped together | Split smaller by heading/token before embedding |
| Chunks too short | Sparse pages or overly granular TOC | Merge related passages and keep range metadata |

## 12. Implementation Checklist

Before ingesting PDFs into a Spring AI system, verify:

- [ ] PDF reader dependency declared matching the Spring AI BOM.
- [ ] Confirmed whether the PDF has a text layer or requires OCR.
- [ ] Selected page reader or paragraph reader according to document structure.
- [ ] If using paragraph reader, TOC accurately matches the PDF and page numbers.
- [ ] Inspected pages containing tables, multi-column text, figures, headers/footers, and Vietnamese diacritics.
- [ ] Margin settings and pages per document do not strip vital content.
- [ ] Output Documents contain valid text and source metadata.
- [ ] Chunks preserve headings, conditions, units, and required context.
- [ ] Chunk IDs are stable per document and version.
- [ ] Metadata includes start/end pages or section titles for citations.
- [ ] Chunk sizes checked against embedding model limits.
- [ ] Strategy defined for updating and deleting chunks when PDFs change.

## 13. Key Takeaways

- PDF readers convert PDF content into a list of `Document` objects for the Spring AI pipeline.
- `PagePdfDocumentReader` fits when preserving content by page or page groups.
- `ParagraphPdfDocumentReader` fits when PDFs have a reliable TOC and need section/paragraph splitting.
- The page reader is simpler when PDFs lack a table-of-contents structure; re-chunking can happen after reading.
- Scanned PDFs require OCR before generating text embeddings; OCR and table extraction must be verified.
- Metadata for source, page, section, and version is essential for traceability and citations.
- Embedding quality depends on text extraction quality, chunking, and metadata right from the data-reading step.

By choosing the right PDF reading strategy and preserving source provenance for each passage, a Spring AI application can generate embeddings from better-structured content, retrieve more accurately, and cite exact pages or sections in the original document.
