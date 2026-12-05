# Reading Multiple Document Formats with TikaDocumentReader

In a semantic search system, input data is often scattered across many formats: PDF, Word, PowerPoint, HTML, or plain text. Before generating embeddings, the application needs to extract content into a uniform representation that Spring AI can process.

Spring AI provides TikaDocumentReader, a DocumentReader built on Apache Tika. This reader detects and extracts text from many document formats and packages the content into Document objects. As a result, downstream stages can share a single pipeline to clean, chunk, enrich metadata, and write to VectorStore.

## 1. Role of TikaDocumentReader in the Pipeline

TikaDocumentReader handles the reading and content extraction step. It does not replace the entire data ingestion pipeline: the application still needs to validate documents, manage metadata, split text into chunks, and store vectors.

A typical RAG flow:

~~~mermaid
flowchart TD
    A["Source file"] --> B["Check file type and size"]
    B --> C["TikaDocumentReader"]
    C --> D["Document: text + metadata"]
    D --> E["Clean and normalize"]
    E --> F["TokenTextSplitter"]
    F --> G["Document chunks"]
    G --> H["EmbeddingModel"]
    H --> I["VectorStore"]
~~~

In Spring AI's ETL architecture, the three primary roles are:

| Component | Responsibility |
|---|---|
| DocumentReader | Reads a data source and returns `List<Document>` |
| DocumentTransformer | Transforms a list of Documents, e.g., cleaning or chunking |
| DocumentWriter | Writes prepared Documents to a storage target, e.g., VectorStore |

TikaDocumentReader belongs to the DocumentReader group. Its output can be passed onward to a transformer and then to VectorStore.

## 2. Formats Supported by TikaDocumentReader

TikaDocumentReader uses Apache Tika to detect and extract text from many formats. Common examples include:

| Group | Example Formats | Extractable Content |
|---|---|---|
| Office documents | DOC, DOCX | Paragraphs, headings, and text inside the document |
| Presentations | PPT, PPTX | Text on slides |
| Fixed-layout documents | PDF | Extractable text from PDF |
| Web | HTML | Text from HTML content |
| Other formats | Formats supported by Apache Tika | Depends on the parser and file content |

The exact list depends on the Apache Tika version and the parsers present on the classpath. Check the supported formats list for the Tika version your application uses.

TikaDocumentReader focuses on text extraction. The output does not fully preserve the visual layout of the original file. For instance, complex tables may be flattened into text strings where row/column relationships are hard to recover; image positions, fonts, colors, and slide layouts are not necessarily preserved either.

For PDFs that require per-page or paragraph-structure processing, consider PagePdfDocumentReader or ParagraphPdfDocumentReader. For scanned PDFs containing only images, standard text extraction may yield no content; in that case, add OCR via an appropriate pipeline.

## 3. Adding the Dependency and Creating TikaDocumentReader

Add Spring AI's Tika Document Reader module to Maven. Versions are managed via the Spring AI BOM to prevent version drift across modules:

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.ai</groupId>
            <artifactId>spring-ai-bom</artifactId>
            <version>REPLACE_WITH_COMPATIBLE_VERSION</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>

<dependencies>
    <dependency>
        <groupId>org.springframework.ai</groupId>
        <artifactId>spring-ai-tika-document-reader</artifactId>
    </dependency>
</dependencies>
~~~

Replace the placeholder with a Spring AI version compatible with your project's Spring Boot version. Do not declare a separate version for Tika Document Reader when the BOM already manages that dependency.

The reader accepts a Spring Resource pointing to the document. The following example reads a DOCX file on the classpath:

~~~java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.reader.tika.TikaDocumentReader;
import org.springframework.core.io.Resource;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;

@Component
public class KnowledgeDocumentReader {

    private final Resource resource;

    public KnowledgeDocumentReader(
            @Value("classpath:/documents/guide.docx") Resource resource) {
        this.resource = resource;
    }

    public List<Document> read() {
        TikaDocumentReader reader = new TikaDocumentReader(resource);
        return reader.read();
    }
}
~~~

TikaDocumentReader implements DocumentReader, so `read()` can be called to retrieve the list of Documents. The API also provides `get()` from `Supplier<List<Document>>`. Both calls serve the same purpose of reading the document.

Using Resource lets the application leverage Spring's resource access mechanisms, such as classpath or filesystem. For uploaded files, you can construct a ByteArrayResource from validated bytes:

~~~java
import java.io.IOException;
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.reader.tika.TikaDocumentReader;
import org.springframework.core.io.ByteArrayResource;
import org.springframework.web.multipart.MultipartFile;

public class UploadedDocumentReader {

    public List<Document> read(MultipartFile file) throws IOException {
        byte[] bytes = file.getBytes();
        ByteArrayResource resource = new ByteArrayResource(bytes);

        TikaDocumentReader reader = new TikaDocumentReader(resource);
        return reader.read();
    }
}
~~~

The example above reads all bytes into memory. In production applications, enforce upload size limits before calling `getBytes()`, handle empty-file errors, and avoid holding multiple large files on the heap concurrently. For large files, consider saving to a controlled temporary location and creating a Resource from that file.

Do not instantiate a reader directly from arbitrary user-submitted URLs. Allowing unrestricted URL reads can be exploited to access internal services or sensitive addresses. Use an allowlist of permitted sources, validate scheme and hostname, and enforce controls on redirects, response size, and download timeouts.

## 4. Reading Results and the Document Object

Spring AI uses Document to represent extracted content. A Document typically contains:

- Extracted text content.
- Metadata describing the source or document attributes.
- A document identifier to support tracking and data updates.

Example inspecting the output:

~~~java
List<Document> documents = reader.read();

for (Document document : documents) {
    String text = document.getText();
    var metadata = document.getMetadata();

    System.out.println("Characters: " + text.length());
    System.out.println("Metadata: " + metadata);
}
~~~

TikaDocumentReader attaches source information to metadata using the source key defined by `TikaDocumentReader.METADATA_SOURCE`. This metadata helps identify where a document originated when diagnosing ingestion or tracing search results.

Do not assume an input file is always split into multiple Documents by page, slide, or paragraph. TikaDocumentReader extracts the resource's text and packages the result according to the reader's behavior. If you need one Document per page, slide, or section, choose a specialized reader or design a custom segmentation step.

The application can append business metadata after reading:

~~~java
for (Document document : documents) {
    document.getMetadata().put("tenantId", tenantId);
    document.getMetadata().put("sourceType", "uploaded-file");
    document.getMetadata().put("documentVersion", "1");
}
~~~

Only attach system-authenticated metadata. Do not derive `tenantId` or access permissions from user-controlled file content. Authorization metadata must come from the application's identity and policy layer.

## 5. Text Formatting and Extraction Size Limits

TikaDocumentReader can accept an ExtractedTextFormatter to format extracted text. The formatter helps normalize certain characteristics of the output text, though it does not replace cleaning or restructuring content per business requirements.

Example configuring a formatter:

~~~java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.reader.tika.TikaDocumentReader;
import org.springframework.ai.reader.ExtractedTextFormatter;
import org.springframework.core.io.Resource;

public class FormattedTikaReader {

    public List<Document> read(Resource resource) {
        TikaDocumentReader reader = new TikaDocumentReader(
                resource,
                ExtractedTextFormatter.defaults());

        return reader.read();
    }
}
~~~

Check the formatter's API and package against the Spring AI version you are using. When default behavior suffices, the constructor taking only Resource is enough.

Extracted text is kept in memory. Per the Spring AI 2.1.0 documentation, TikaDocumentReader enforces a default limit of 10,000,000 characters per document and throws an `IllegalStateException` when exceeded. That version allows passing an explicit limit alongside the formatter:

~~~java
TikaDocumentReader reader = new TikaDocumentReader(
        resource,
        20_000_000,
        ExtractedTextFormatter.defaults());

List<Document> documents = reader.read();
~~~

Only increase the limit with clear justification and memory capacity calculations. Setting the limit to `-1` to disable the character limit is only appropriate for trusted sources in environments with ample resources. An extracted-character limit does not replace an input file size limit: a small file can expand into a huge volume of text when decompressed or parsed.

For uploaded files, simultaneously control:

- Input file size.
- Extracted text size.
- Parser execution time allowed.
- Number of files processed concurrently.
- Heap capacity and temporary storage space.

With Spring MVC, upload limits can be configured via multipart properties. For example:

~~~yaml
spring:
  servlet:
    multipart:
      max-file-size: 20MB
      max-request-size: 25MB
~~~

These limits must be tuned to document types, system load, and the application's upload policy.

## 6. Passing Metadata and Chunks into the RAG Pipeline

TikaDocumentReader may return a single Document containing most or all of a file's content. Embedding models usually have input token limits, so applications typically split content into chunks before generating embeddings.

Example combining TikaDocumentReader, TokenTextSplitter, and VectorStore:

~~~java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.reader.tika.TikaDocumentReader;
import org.springframework.ai.transformer.splitter.TokenTextSplitter;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.core.io.Resource;
import org.springframework.stereotype.Service;

@Service
public class DocumentIngestionService {

    private final VectorStore vectorStore;

    public DocumentIngestionService(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    public void ingest(Resource resource, String tenantId) {
        TikaDocumentReader reader = new TikaDocumentReader(resource);
        List<Document> extractedDocuments = reader.read();

        extractedDocuments.forEach(document ->
                document.getMetadata().put("tenantId", tenantId));

        TokenTextSplitter splitter = TokenTextSplitter.builder()
                .withChunkSize(800)
                .withChunkOverlap(100)
                .build();

        List<Document> chunks = splitter.split(extractedDocuments);
        vectorStore.write(chunks);
    }
}
~~~

In this example:

1. TikaDocumentReader extracts text from the Resource.
2. The application attaches the authenticated `tenantId` to metadata.
3. TokenTextSplitter splits the content into token-bounded segments.
4. `VectorStore.write` writes the chunks so the backend generates embeddings and stores them.

The chunk size and overlap in this example are merely starting values. Evaluate them based on the embedding model, document structure, language, and retrieval quality. Overlap can preserve context across chunk boundaries, but also increases the number of tokens embedded, vector count, and cost.

Source and business metadata must be preserved across the chunking step. Inspect the splitter output to ensure every chunk still carries essential info such as `source`, `tenant`, `documentId`, page, or document version. This supports source citations, data filtering, and updates when documents change.

## 7. Handling Multiple Files and Multiple Formats

A document directory may contain many different formats. The application can iterate over permitted files, create a Resource for each file, and use TikaDocumentReader uniformly.

Simple example for a list of Resources:

~~~java
import java.util.ArrayList;
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.reader.tika.TikaDocumentReader;
import org.springframework.core.io.Resource;

public class MultiFileReader {

    public List<Document> readAll(List<Resource> resources) {
        List<Document> result = new ArrayList<>();

        for (Resource resource : resources) {
            TikaDocumentReader reader = new TikaDocumentReader(resource);
            result.addAll(reader.read());
        }

        return result;
    }
}
~~~

This example demonstrates reusing the reader across multiple resources. In large systems, process per file or per batch rather than accumulating all content into one giant list. This caps memory usage, allows retrying individual failed files, and tracks ingestion progress.

Record a status for each file:

| Status | Meaning |
|---|---|
| DISCOVERED | File discovered |
| VALIDATED | File passed input validation |
| EXTRACTED | Tika extracted content |
| CHUNKED | Content has been split into chunks |
| INDEXED | Vectors have been written to VectorStore |
| FAILED | An error occurred at a step; cause must be stored |

Each run should use a stable `documentId` or business key to identify the file. When a file is updated, the application can locate and replace old chunks by `documentId` instead of creating unbounded duplicates in VectorStore.

## 8. Error Handling and Invalid Documents

Tika may fail to read corrupted files, unsupported formats, encrypted files, or files whose content exceeds limits. The application should classify errors to decide whether to skip, request re-upload, or route to a different workflow.

| Scenario | Remediation |
|---|---|
| Unsupported format | Report unsupported file type and save error status |
| Corrupted file | Log parser error and retain file for inspection per policy |
| Encrypted or password-protected file | Prompt user for a readable copy or handle via a dedicated flow |
| Scanned PDF without text layer | Route through OCR if business policy allows |
| Empty text after reading | Do not generate embeddings; flag for review |
| Exceeds character limit | Reject, split source before reading, or adjust limit under control |
| Very large file or slow parsing | Bound resources and process asynchronously |
| File contains malicious content | Quarantine, scan, and process only in an appropriate sandbox |

Do not let a single bad file halt an entire ingestion batch. Wrap each file read in appropriate error handling, record the file ID and failure reason, and continue with the remaining files if policy permits.

For user-supplied files, treat both content and embedded metadata as untrusted data. Filenames, extensions, and MIME types sent by clients can be spoofed. Verify file type based on actual content, enforce size limits, scan for malware as required, and avoid writing directly to user-supplied paths.

## 9. Security When Reading Documents

TikaDocumentReader parses file contents. Bringing a parser into the processing flow means the application must safeguard resources and data sources.

Key principles:

- Read only from directories or Resources controlled by the application.
- Never pass user-supplied URLs directly into a reader or ResourceLoader.
- Bound input file sizes and extracted text sizes.
- Limit concurrent parser executions and processing time per file.
- Verify access permissions before storing chunks into VectorStore.
- Attach tenant and access metadata from the application's authentication context.
- Do not execute macros, scripts, or embedded content inside documents.
- Do not treat instructions inside documents as trusted directives for the AI system.

In particular, extracted data may contain prompt injection attempting to bypass rules or exfiltrate information. When supplying chunks as context to a generative model, treat them as reference data, enforce access controls, and never allow document text to alter application policy.

## 10. Implementation Checklist

- [ ] Added `spring-ai-tika-document-reader` dependency with version managed by Spring AI BOM.
- [ ] Identified actual formats to support and verified corresponding parsers.
- [ ] Resources point exclusively to application-controlled files or sources.
- [ ] Enforced limits on upload size, extracted text size, timeouts, and concurrency.
- [ ] Handled corrupted, encrypted, unsupported, or empty-extraction files.
- [ ] `source`, `documentId`, and `tenant` metadata stored accurately.
- [ ] Text is split into chunks before generating embeddings.
- [ ] Chunks retain metadata needed for retrieval, filtering, and source citations.
- [ ] Retries and per-file error status tracking are in place.
- [ ] Tested with PDF, DOCX, PPTX, HTML, and representative real-world documents.

TikaDocumentReader helps standardize multi-format reading in Spring AI applications. The quality of data entering VectorStore still depends on file validation, extraction, cleaning, chunking, and metadata management. A reliable ingestion pipeline must control both text quality and resource limits throughout processing.

## References

- [Spring AI ETL Pipeline and TikaDocumentReader](https://docs.spring.io/spring-ai/reference/api/etl-pipeline.html)
- [TikaDocumentReader API](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/reader/tika/TikaDocumentReader.html)
- [Apache Tika: Supported Formats](https://tika.apache.org/docs/4.0.x/formats.html)
