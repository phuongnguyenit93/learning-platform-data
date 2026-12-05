# The Role of DocumentReader and Spring Resource in the Extraction Step

In a Spring AI application, before generating embeddings and storing vectors, source data must be read and converted into a structure that the pipeline can process. A PDF, Markdown, JSON, or plain text file cannot be fed directly into a VectorStore as a vector. The application needs to access the data source, extract its content, and represent that content as **Document** objects.

Spring AI provides **DocumentReader** to perform the reading and extraction step. Spring Framework provides **Resource** to describe the location and access mechanism of data, such as a file on the classpath, a file on the filesystem, a URL, or in-memory data. These two abstractions work together to decouple how the data source is retrieved from how its format is parsed.

This article focuses on the role of DocumentReader and Spring Resource in the Extract step of the data loading pipeline, how to choose an appropriate Resource, how to choose a reader by format, metadata management, error handling, and preparing the output for chunking, embedding, and loading into a VectorStore.

## 1. Where Does the Extraction Step Sit in the Pipeline?

A document ingestion flow for RAG is typically organized into three ETL stages:

1. **Extract:** retrieve data from the source and convert it into Document objects.
2. **Transform:** clean, normalize, enrich with metadata, and split documents into appropriate chunks.
3. **Load:** generate embeddings and write Documents or chunks into a VectorStore.

This can be visualized as:

~~~text
Data source
(PDF, DOCX, HTML, JSON, TXT, ...)
          |
          v
  Spring Resource
  describes access location
          |
          v
  DocumentReader
  reads and extracts
          |
          v
  List<Document>
          |
          v
  DocumentTransformer
  normalize / enrich metadata / chunking
          |
          v
  EmbeddingModel
  generates vectors
          |
          v
  VectorStore
  stores content, vectors, metadata
~~~

**DocumentReader is responsible for turning a data source into Documents.** The reader handles the input format and determines how the content is split into initial Documents. This step is not yet synonymous with splitting into optimal chunks for embedding.

For example, a 20-page PDF can be converted by a reader into 20 Documents, one per page. A TextReader can read an entire text file into a single Document. Afterward, a DocumentTransformer splits those Documents into smaller chunks based on tokens or content structure.

Separating these stages makes it possible to swap the reader or data source without rewriting the embedding and storage logic.

## 2. What Is DocumentReader?

In Spring AI, DocumentReader is the abstraction representing a provider of a list of Documents. According to the ETL API, this interface extends `Supplier<List<Document>>` and provides the `read()` method as a clearer name for the data retrieval operation:

~~~java
public interface DocumentReader extends Supplier<List<Document>> {

    default List<Document> read() {
        return get();
    }
}
~~~

This means a reader can be used in two ways:

~~~java
List<Document> documents = reader.get();
~~~

or:

~~~java
List<Document> documents = reader.read();
~~~

Both calls perform the same read operation. In business code, `read()` usually expresses the intent more clearly.

A concrete DocumentReader typically accepts a Resource or source location, reads the data, parses the format, and produces one or more Documents. Different readers may produce different numbers of Documents and different metadata from the same type of document.

### 2.1. Document as the Extraction Output

Document is the central data structure of the Spring AI pipeline. A Document typically contains:

- **Text content:** the extracted content used by subsequent steps.
- **Metadata:** information describing the source or context, such as filename, page, title, document type, or source identifier.
- **Identifier:** the Document ID used for referencing or management within the pipeline.
- **Multimodal data where applicable:** some flows may carry additional media content such as images, audio, or video depending on the capabilities of the API and reader in use.

A Document can be visualized as:

~~~text
Document
+-- id: "doc-001"
+-- text: "Spring AI provides DocumentReader..."
+-- metadata:
    +-- source: "spring-ai-guide.pdf"
    +-- page: 4
    +-- category: "technical-guide"
    +-- language: "en"
~~~

Metadata helps trace content back to its origin and supports filtering during retrieval. If metadata needs to be used for authorization, the application must ensure that access control attributes are assigned from a trusted source and checked at the retrieval layer.

### 2.2. DocumentReader Is Not VectorStore

These two components have distinct responsibilities:

| Component | Responsibility |
|---|---|
| Spring Resource | Describes and opens the data source |
| DocumentReader | Reads, parses formats, and creates Documents |
| DocumentTransformer | Transforms Documents, such as cleaning or chunking |
| EmbeddingModel | Converts content into numeric vectors |
| VectorStore | Stores and searches Documents/vectors |

A reader can return Documents without embeddings yet. VectorStore typically participates in the Load stage, where the prepared content is converted into vectors using a compatible embedding model.

## 3. What Is Spring Resource?

Resource belongs to the `org.springframework.core.io` package of Spring Framework. It is an abstraction describing a readable data source, allowing application code to work with many kinds of sources without depending directly on `File`, `URL`, or a specific path.

A Resource can represent:

- A file on the classpath.
- A file on the filesystem.
- A resource accessed via a URL.
- Content stored in a byte array.
- An already-opened `InputStream`.
- A resource in a web environment or another Spring-supported source.

A Resource is an object describing how to access the data. Creating a Resource usually does not read the entire content yet. The reader opens a stream or uses the appropriate access mechanism when extraction is needed.

### 3.1. Important Methods

Some commonly used methods:

| Method | Meaning |
|---|---|
| `exists()` | Checks whether the resource exists |
| `isReadable()` | Checks whether the resource can be read |
| `isOpen()` | Indicates whether the Resource represents an already-opened stream |
| `getInputStream()` | Opens a stream to read data |
| `getFilename()` | Gets the filename if available |
| `getDescription()` | Gets a description of the source for logging or error messages |
| `contentLength()` | Gets the content size if the source supports it |
| `getURL()` / `getURI()` | Gets the URL or URI address if the source supports it |

Not every Resource supports conversion to a `File`. For example, a file inside a JAR can be read via a stream, but does not exist as a standalone file on the filesystem. Therefore, general resource-handling code should prefer `getInputStream()` or pass the Resource to a reader, rather than calling `getFile()` by default.

When opening a stream manually, close it using try-with-resources:

~~~java
try (InputStream inputStream = resource.getInputStream()) {
    // Read data from inputStream.
}
~~~

When using DocumentReader, the reader is typically responsible for opening and managing the stream internally. Avoid opening a stream beforehand and passing another Resource unless you clearly understand its lifecycle.

### 3.2. Common Resource Types

| Resource Type | Data Source | Use Case |
|---|---|---|
| ClassPathResource | Application classpath | Sample files or documents packaged with the application |
| FileSystemResource | Filesystem | Documents stored on the server |
| PathResource | `java.nio.file.Path` | Working with NIO paths |
| UrlResource | URLs such as HTTPS or file URLs | Resources from controlled endpoints |
| ByteArrayResource | In-memory byte array | Uploaded content already read into bytes |
| InputStreamResource | Opened `InputStream` or stream source | Specialized stream sources, single-read only |
| ServletContextResource | Resource within a web application | Content belonging to a web application |

Choosing the right Resource type helps the application avoid wrong assumptions about where files live, how streams are opened, and whether reads are repeatable.

### 3.3. ClassPathResource

ClassPathResource represents a resource located on the classpath, typically files packaged in `src/main/resources`.

Example structure:

~~~text
src/
  main/
    resources/
      documents/
        spring-ai-guide.txt
~~~

A Resource can be created as:

~~~java
Resource resource =
    new ClassPathResource("documents/spring-ai-guide.txt");
~~~

Or injected with `@Value`:

~~~java
@Component
public class KnowledgeSource {

    private final Resource resource;

    public KnowledgeSource(
            @Value("classpath:/documents/spring-ai-guide.txt")
            Resource resource) {
        this.resource = resource;
    }
}
~~~

This approach fits static documents packaged with the application. When running from a JAR, the resource may reside inside the archive. Read via a stream or use a reader that accepts a Resource instead of requiring a physical file path.

### 3.4. FileSystemResource and PathResource

When documents are stored in a directory managed by the application, you can use:

~~~java
Resource resource =
    new FileSystemResource("/data/knowledge/spring-ai-guide.pdf");
~~~

Or with NIO:

~~~java
Path path = Paths.get("/data/knowledge/spring-ai-guide.pdf");
Resource resource = new PathResource(path);
~~~

Paths should come from trusted application configuration. If users can select files, verify access permissions, allowed root directories, file size, and file type before reading.

Do not concatenate user-supplied path strings directly into a FileSystemResource without validation. You must prevent path traversal such as `../` that could allow the application to read files outside the intended data directory.

### 3.5. ByteArrayResource and InputStreamResource

For uploaded content already stored as a byte array, ByteArrayResource is an appropriate choice:

~~~java
Resource resource = new ByteArrayResource(uploadedBytes);
~~~

This Resource can create a new `InputStream` from the byte array each time it is read.

InputStreamResource typically represents an already-opened stream. It may only be readable once; avoid using it if the reader or pipeline might need to reopen the same resource. When possible, prefer ByteArrayResource or a file/path-based Resource when repeatable reads are needed.

This is especially important when an ingestion flow has retries. If the stream was consumed on the first attempt, a retry may read empty data or encounter an error.

## 4. ResourceLoader and Resource Resolution

ResourceLoader is the abstraction for obtaining a Resource from a location string. Spring `ApplicationContext` also implements ResourceLoader, so beans can receive ResourceLoader via dependency injection.

Some common prefixes:

| Prefix | Example | Interpretation |
|---|---|---|
| `classpath:` | `classpath:/documents/guide.txt` | Resolves a resource on the classpath |
| `file:` | `file:///data/guide.txt` | Accesses a resource on the filesystem |
| `https:` | `https://example.org/guide.txt` | Accesses an HTTPS URL |
| No prefix | `documents/guide.txt` | Interpretation depends on the ResourceLoader/ApplicationContext |

Example:

~~~java
@Component
public class ConfiguredDocumentSource {

    private final ResourceLoader resourceLoader;

    public ConfiguredDocumentSource(ResourceLoader resourceLoader) {
        this.resourceLoader = resourceLoader;
    }

    public Resource getConfiguredResource() {
        Resource resource = resourceLoader.getResource(
            "classpath:/documents/spring-ai-guide.txt"
        );

        if (!resource.exists() || !resource.isReadable()) {
            throw new IllegalStateException(
                "Document source is missing or unreadable: "
                    + resource.getDescription()
            );
        }

        return resource;
    }
}
~~~

ResourceLoader decouples the source location from how content is read. You can switch from `classpath:` to `file:` via environment configuration without rewriting DocumentReader logic.

### 4.1. Reading Multiple Resources with ResourcePatternResolver

If you need to locate multiple documents using a pattern, Spring provides ResourcePatternResolver, which extends ResourceLoader. The `classpath*:` prefix can find all matching resources on the classpath, even across multiple JARs:

~~~java
Resource[] resources =
    resourcePatternResolver.getResources(
        "classpath*:/knowledge/**/*.md"
    );
~~~

Note that `classpath:` and `classpath*:` have different meanings:

- `classpath:` identifies a single resource on the classpath.
- `classpath*:` finds all matching resources across the classpath.

When ingesting multiple resources, process each Resource independently so you can record the failing source, continue with valid files, and prevent one corrupted file from halting the entire batch if application policy permits.

## 5. Choosing a DocumentReader by Format

DocumentReader needs to understand the structure of the input data. There is no single reader optimal for every format.

Some common readers in Spring AI:

| Reader | Format or Source | Extraction Characteristics |
|---|---|---|
| TextReader | Plain text | Reads file content into Documents |
| JsonReader | JSON | Selects JSON fields as content and builds metadata |
| MarkdownDocumentReader | Markdown | Recognizes headings, paragraphs, code blocks, and blockquotes |
| JsoupDocumentReader | HTML | Uses CSS selectors to extract required content |
| PagePdfDocumentReader | PDF | Extracts by page or group of pages |
| ParagraphPdfDocumentReader | PDF with suitable table of contents structure | Can segment by paragraph structure |
| TikaDocumentReader | Multiple formats such as PDF, DOCX, PPTX, HTML | Uses Apache Tika to extract text |

Specialized readers may reside in separate artifacts. When adding dependencies, check artifact names and APIs against the Spring AI version used in your project.

### 5.1. TextReader

TextReader is suitable for plain text files. The reader typically puts the entire file content into one Document. Custom metadata can be added:

~~~java
Resource resource =
    new ClassPathResource("documents/operations-guide.txt");

TextReader reader = new TextReader(resource);
reader.getCustomMetadata().put("category", "operations");
reader.getCustomMetadata().put("language", "en");

List<Document> documents = reader.read();
~~~

With this reading approach, a long file can produce a very large Document. That does not mean you should send the entire content in a single embedding request. The transform step must split the content into suitable chunks before generating embeddings.

### 5.2. JsonReader

JSON often contains both content fields and structured data fields. Not every field needs to be included in embeddings.

Example data:

~~~json
[
  {
    "id": "kb-001",
    "title": "PGvector Configuration",
    "description": "Guide to creating a vector store with PostgreSQL",
    "category": "database",
    "language": "en"
  },
  {
    "id": "kb-002",
    "title": "EmbeddingModel",
    "description": "How to generate embeddings from text",
    "category": "spring-ai",
    "language": "en"
  }
]
~~~

You can select semantically meaningful fields as Document content while keeping IDs or categories in metadata. For instance, configuring JsonReader with the `title` and `description` fields makes content more searchable than embedding the entire JSON including unnecessary technical fields.

When JSON data is nested, clearly determine which fields are content and which are metadata. Do not include tokens, secrets, personal information, or unnecessary internal fields in embeddings.

### 5.3. MarkdownDocumentReader

Markdown is commonly used for technical documentation because it has headings, lists, tables, and code blocks. MarkdownDocumentReader can recognize Markdown structure and create Documents according to content sections.

Some configuration options can control:

- Using horizontal rules to create Document boundaries.
- Keeping code blocks with surrounding content or splitting them into separate Documents.
- Keeping blockquotes with content or separating them.
- Adding shared metadata across Documents.

Example configuration using the reader's API:

~~~java
MarkdownDocumentReaderConfig config =
    MarkdownDocumentReaderConfig.builder()
        .withHorizontalRuleCreateDocument(true)
        .withIncludeCodeBlock(true)
        .withIncludeBlockquote(true)
        .withAdditionalMetadata("source", "spring-ai-guide.md")
        .build();

MarkdownDocumentReader reader =
    new MarkdownDocumentReader(resource, config);

List<Document> documents = reader.read();
~~~

Technical documentation often contains important code blocks. If splitting code into separate Documents, retain metadata linking to the heading or section containing the code snippet so retrieval results do not lose context.

### 5.4. JsoupDocumentReader

For HTML, taking the entire page content can pull menus, footers, ads, and navigation into the corpus. JsoupDocumentReader uses CSS selectors to extract only the needed content.

For example, you can select paragraphs inside an `article` tag, and extract titles and metadata from `meta` tags. Configuration can also control whether link URLs are included in metadata or whether multiple elements are grouped into a single Document.

You should inspect actual HTML because web page structures can change. A selector that is too broad may capture navigation; a selector that is too narrow may miss main content.

### 5.5. PagePdfDocumentReader and ParagraphPdfDocumentReader

PDFs can contain text organized by pages, tables, headers, footers, or table-of-contents structures. The two PDF readers segment content differently:

- PagePdfDocumentReader typically creates Documents by page or a configured number of pages.
- ParagraphPdfDocumentReader can rely on the PDF catalog or table of contents to determine paragraph/section boundaries; not all PDFs have this structure.

Scanned PDFs containing only images may lack a text layer for direct extraction. In that case, OCR or a suitable image-processing solution is needed before generating text embeddings.

When extracting PDFs, verify reading order, tables, Vietnamese characters, headers/footers, and page numbers. Page metadata helps users trace back to the exact location in the source document.

### 5.6. TikaDocumentReader

Apache Tika supports detecting and extracting text from many formats, such as PDF, DOC/DOCX, PPT/PPTX, and HTML. TikaDocumentReader is useful when an application needs to handle many different file formats.

However, a general-purpose reader does not guarantee optimal content extraction for every file. For PDFs with special layouts, well-structured HTML, or Markdown with many code blocks, a specialized reader may yield better results.

Extracted content is usually held in memory. The reader version may set a maximum character limit to prevent a document from exhausting the heap. Check the limits and configuration in the documentation for your exact version; do not disable limits for untrusted sources without input size controls.

## 6. Example Combining Spring Resource and DocumentReader

A component can receive a Resource from configuration, verify readability, and hand it off to a reader:

~~~java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.reader.TextReader;
import org.springframework.core.io.Resource;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;

@Component
public class KnowledgeTextExtractor {

    private final Resource source;

    public KnowledgeTextExtractor(
            @Value("classpath:/documents/knowledge.txt")
            Resource source) {
        this.source = source;
    }

    public List<Document> extract() {
        if (!source.exists() || !source.isReadable()) {
            throw new IllegalStateException(
                "Cannot read source: " + source.getDescription()
            );
        }

        TextReader reader = new TextReader(source);
        reader.getCustomMetadata().put("source", source.getDescription());
        reader.getCustomMetadata().put("format", "text");

        return reader.read();
    }
}
~~~

In this example:

1. Spring injects a Resource pointing to the document on the classpath.
2. The component checks that the source exists and is readable.
3. TextReader reads the content and creates a list of Documents.
4. `source` and `format` metadata are attached to the Documents.
5. The result is returned for the next transform step.

This snippet uses TextReader to illustrate the basic flow. If the source is PDF, JSON, HTML, or Markdown, replace it with the corresponding reader and declare the required dependency module.

## 7. Metadata Must Be Preserved Starting from the Extraction Step

Metadata attached during the reading stage helps downstream steps preserve provenance and context. Commonly useful fields:

| Metadata | Purpose |
|---|---|
| `source` | Filename, internal URL, or source key |
| `documentId` | Original document identifier |
| `page` | PDF page |
| `section` | Heading or section name |
| `language` | Content language |
| `category` | Document group |
| `version` | Document version |
| `tenantId` | Customer or organization scope in multi-tenant applications |
| `accessLevel` | System-determined access control label |

Metadata must be designed intentionally. If an attribute will be used for retrieval filtering, verify its data type, normalization strategy, and the VectorStore's filter support.

Do not trust user-declared metadata if it affects authorization. For example, `accessLevel=public` cannot be accepted simply because the uploader set that value. Permissions must come from an authoritative authentication system and access policy.

### 7.1. Preserving the Relationship Between Documents and Their Source

When a document is split into multiple Documents or chunks, source metadata must be copied or transformed appropriately so that each chunk can still be traced back to the original document.

Example:

~~~text
Original document: spring-ai-guide.pdf
       |
       +-- Page 1 -> Document A
       +-- Page 2 -> Document B
       +-- Page 3 -> Document C
                    |
                    v
              Chunking
                    |
          +---------+---------+
          |         |         |
        Chunk 1   Chunk 2   Chunk 3
          |         |         |
          +---------+---------+
                    |
            Each chunk keeps:
            documentId, source,
            page, section
~~~

If source metadata is lost during transformation, the application might find a relevant snippet without knowing which document or page contains it. This reduces citation capability and the verifiability of RAG results.

## 8. Boundary Between Extraction and Chunking

DocumentReader produces Documents structured to match the source format. Chunking is the subsequent transform step, aimed at creating content units suited to embedding model limits and retrieval goals.

Do not assume every Document returned by a reader is already a chunk.

For example:

- TextReader may create one Document containing the entire file.
- PagePdfDocumentReader may create one Document per page.
- MarkdownDocumentReader may create Documents by section or block.
- JsonReader may create Documents per object or selected content portion.

Afterward, TokenTextSplitter or another DocumentTransformer can split content into chunks by tokens, size, overlap, and appropriate boundaries.

The Spring AI flow can be expressed as:

~~~java
List<Document> extractedDocuments = documentReader.read();

List<Document> chunks =
    tokenTextSplitter.split(extractedDocuments);

vectorStore.write(chunks);
~~~

Here, VectorStore is configured with a compatible EmbeddingModel to generate vectors and persist data. The exact call syntax may vary depending on the Spring AI version and VectorStore type.

When designing chunk boundaries, consider document structure. A code snippet should retain its explanatory heading; a table should retain its column headers; a PDF passage should retain its page number. Splitting purely by token count can sever context.

## 9. Error Handling in the Extraction Step

Errors during data reading can stem from the source, permissions, format, or parser.

### 9.1. Resource Does Not Exist or Is Unreadable

Common causes:

- Incorrect `classpath:` prefix.
- File not packaged into the JAR.
- Incorrect path or moved file.
- Application runtime account lacks read permissions.
- Unreachable URL.

Check `exists()`, `isReadable()`, and log `getDescription()` to identify the failing source.

### 9.2. Unable to Convert Resource to File

A Resource may reside inside a JAR or be served via a URL. If code calls `getFile()` when the source is not a physical file, the operation may fail.

Use `getInputStream()` or pass the Resource directly to a reader that supports Resource.

### 9.3. Invalid Format or Corrupted File

A file extension does not guarantee that the actual content matches that format. A file may be corrupted, incorrectly encoded, or have a structure unsupported by the parser.

Validate content type, size, and format signatures where appropriate, and handle exceptions per file. Do not rely solely on a user-provided filename.

### 9.4. Wrong Charset or Encoding Issues with Vietnamese Text

Text can suffer from garbled diacritics if read with an inappropriate charset. For readers that allow charset configuration, use the encoding matching the source. UTF-8 is a common default, but not all legacy files use UTF-8.

Verify extracted content using samples containing Vietnamese diacritics, special characters, and code identifiers.

### 9.5. Oversized Documents

Readers may load content into memory before constructing Documents. A very large file or a compressed file with an abnormal compression ratio can put pressure on the heap.

Apply limits on:

- Input file size.
- Number of pages or records.
- Number of extracted characters.
- Processing time.
- Number of concurrently processed files.
- Batch and queue sizes.

For large datasets, process in batches or via streaming if the reader and format support it. Avoid loading the entire corpus into memory at once.

### 9.6. URLs and SSRF Risks

Do not construct a DocumentReader directly from arbitrary user-supplied URLs. If the application allows reading documents via URLs, enforce controls:

- Allow only necessary schemes, typically HTTPS.
- Allowlist trusted hostnames or domains.
- Block access to loopback, link-local, and internal IP addresses outside the allowed scope.
- Control redirects to prevent redirection to forbidden addresses.
- Limit response size and download timeout.
- Verify content type and authenticate the source.
- Log carefully without exposing URLs containing credentials or tokens.

In particular, ResourceLoader can interpret the `file:` prefix or URLs via its corresponding mechanism. Therefore, do not treat a location string as a harmless path if it comes directly from a user request.

## 10. Designing an Operable Extract Step

A well-designed extraction step needs observability, per-document error handling, and source traceability.

### 10.1. Recording Status per Document

For each file, you can record:

- ID or source key.
- Format type.
- Input size.
- Selected reader.
- Number of Documents produced.
- Extraction duration.
- Estimated character or token count.
- Success/failure status.
- Normalized error code.

Do not log full document content if it may contain internal data or personal information.

### 10.2. Per-File Error Handling

In batch ingestion, one corrupted document does not have to fail all remaining documents. Failures can be categorized into:

- Transient errors: timeouts, network errors, or storage service temporarily unavailable.
- Permanent errors: unsupported format, corrupted file, or access denied.
- Configuration errors: wrong Resource location, missing dependency, or missing reader configuration.

Retry only recoverable errors. For data errors, route the file to a reprocessing list once the source is fixed. Retries must have limits and backoff to avoid generating heavy load.

### 10.3. Repeatability and Document Updates

If a document is ingested multiple times, the application needs to detect updated versions. You can store the source ID, checksum, version, or modification timestamp in metadata or an ingestion management system.

When the source is unchanged, the application can skip re-extraction and re-embedding. When the source changes, identify the related old Documents/chunks to update or delete from the VectorStore according to the synchronization policy.

### 10.4. Separating Readers by Source Type

In an application with multiple document types, use an orchestrating component to choose the reader based on the validated file type. For example:

~~~text
              Resource
                 |
                 v
           Verify source
                 |
                 v
           Detect format
                 |
       +---------+---------+
       |         |         |
       v         v         v
   TextReader  PDFReader  TikaReader
       |         |         |
       +---------+---------+
                 |
                 v
           List<Document>
~~~

Reader selection should rely on the actual format and controlled configuration. Do not allow users to pass class names or reader implementations for the application to instantiate arbitrarily.

## 11. Checklist for DocumentReader and Spring Resource

Before putting the extraction step into production, verify:

- [ ] Resource points to the right source and is readable.
- [ ] Appropriate Resource type chosen: classpath, filesystem, URL, byte array, or stream.
- [ ] No assumption that every Resource can be converted to a `File`.
- [ ] DocumentReader chosen matches the format and content structure.
- [ ] Reader dependency module declared if the reader lives in a separate artifact.
- [ ] Charset is properly configured and Vietnamese text displays accurately.
- [ ] Source metadata, document ID, page/section, and necessary context are preserved.
- [ ] Sensitive content is not placed into metadata or logs outside policy.
- [ ] Limits exist for size, duration, and number of processed documents.
- [ ] Arbitrary user-supplied URLs are not used as reading sources.
- [ ] Proper error handling and retries exist per file.
- [ ] Extracted content has been inspected before passing to chunking.
- [ ] Strategy defined for updating or removing old Documents when the source changes.

## 12. Key Takeaways

- DocumentReader is Spring AI's abstraction for reading data sources and producing `List<Document>`. The ETL API supports `get()` and the domain-friendly method `read()`.
- Spring Framework's Resource describes where and how to access data, enabling readers to work with classpath, filesystem, URL, and in-memory sources.
- ResourceLoader creates a Resource from a location; ResourcePatternResolver supports finding multiple Resources by pattern.
- Choose a reader by format and structure: TextReader, JsonReader, MarkdownDocumentReader, JsoupDocumentReader, PDF readers, or TikaDocumentReader.
- DocumentReader performs extraction. Chunking belongs to the subsequent transform step; a Document from a reader is not necessarily an optimal chunk.
- Metadata must preserve origin and context to support traceability, citation, and retrieval filtering.
- Do not assume a Resource is a `File`; prefer streams or readers that accept Resource.
- Control size, charset, access permissions, and input URLs so the extraction step remains safe and stable.
- After inspecting content and metadata, pass Documents to normalization, chunking, embedding, and storage in VectorStore.

## References

- [Spring AI Reference – ETL Pipeline](https://docs.spring.io/spring-ai/reference/api/etl-pipeline.html)
- [Spring Framework Reference – Resources](https://docs.spring.io/spring-framework/reference/core/resources.html)

APIs, artifact names, and reader configurations may vary across Spring AI versions. When implementing, consult the documentation for the exact version managed in your project.
