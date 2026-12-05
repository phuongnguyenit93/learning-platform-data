# Handling Tables, Code Blocks, and Images Containing Essential Information

Technical and business documents frequently contain crucial information outside ordinary paragraphs: threshold tables, configuration code snippets, workflow screenshots, or architecture diagrams. If a RAG pipeline extracts only plain prose, this data can be skipped or stripped of the relationships that give it meaning. A Spring AI application must recognize content types, convert them into searchable representations, and preserve provenance so answers can cite the exact table, code snippet, or image.

Spring AI uses `Document` as the exchange structure across reading, transformation, and indexing steps. A `Document` holds content alongside metadata; an application can generate multiple `Document` objects from a single source document, each representing a table, a group of rows, a code snippet, or information extracted from an image. The representation should match retrieval needs: preserving row-column relationships for tables, symbol names and languages for source code, or descriptions/OCR with location metadata for images.

## 1. Identify Content Types Before Extracting

A document may mix prose, tables, code fences, embedded images, and diagrams. The pipeline should classify element types before applying the corresponding extractor.

| Element | Information Typically Needed | Representation for RAG |
|---|---|---|
| Table | Title, column names, rows, units, notes, and cell relationships | Structured text or one `Document` per row group, repeating column headers |
| Code block | Language, verbatim content, class/function, symbols, comments, and line numbers | Code block or syntax unit with language and symbol metadata |
| Image | Alt text, OCR, captions, visible objects/relationships, page, and bounding region | Description or OCR text linked to image URI and metadata; image vector if supported by the model |

Do not apply the exact same processing to every content type. Whitespace normalization suitable for prose can break Python or YAML indentation. Flattening a table into consecutive cells can lose column headers. Storing only image alt text can miss key details inside diagrams or screenshots.

```mermaid
flowchart TD
    A[Source document] --> B[Detect elements]
    B --> C[Tables]
    B --> D[Code blocks]
    B --> E[Images]
    C --> F[Normalize structure and provenance]
    D --> F
    E --> G[OCR / image description]
    G --> F
    F --> H[Validate and split retrieval units]
    H --> I[Document + metadata]
    I --> J[Embedding and VectorStore]
```

## 2. Extracting Tables Without Losing Row-Column Relationships

Tables often contain values that make sense only alongside their column names and table title. For example, a value like `5000` could mean milliseconds, record count, or an identifier code. Simply concatenating cells sequentially can cause both the embedding model and the generative model to misinterpret the data.

When reading tables, retain at least the following information:

- Table title or caption and the heading of the containing section.
- Column names, measurement units, data types, and column order.
- Individual cell values, row order, and row key identifier if present.
- Empty cells, `0` values, `N/A` values, and dashes per source semantics; never treat them as equivalent.
- Notes, legends, and applicability conditions immediately preceding or following the table.
- Source location such as filename, page, sheet, or line numbers.

Example source table:

| Request Type | Timeout | Max Retries |
|---|---:|---:|
| Embedding | 10 seconds | 2 |
| Chat completion | 60 seconds | 1 |

An effective transformation for text search repeats column names in every row:

```text
Table: Model Service Timeouts
Section: Operations > Model Provider Connections
Row 1: Request Type=Embedding; Timeout=10 seconds; Max Retries=2
Row 2: Request Type=Chat completion; Timeout=60 seconds; Max Retries=1
```

When a table is small, the entire table can live in one `Document`. For large tables, split by row groups or business keys and repeat column headers in every chunk. Do not split a single row across multiple independent chunks if that detaches values from the row key. If a table has many similar rows, cap rows per chunk while keeping the table title and heading path.

Example converting a single row into a `Document`:

```java
Document rowDocument = new Document(
    "Table: Model Service Timeouts\n" +
    "Section: Operations > Model Provider Connections\n" +
    "Request Type=Embedding; Timeout=10 seconds; Max Retries=2",
    Map.of(
        "source_id", "operations-guide",
        "content_type", "table_row",
        "table_id", "model-timeouts",
        "table_title", "Model Service Timeouts",
        "row_key", "embedding",
        "page_number", 12
    )
);
```

This illustrates creating a `Document` after the parser extracts row data. Metadata values must come from the real source; never assign synthetic page numbers or row keys when the underlying data lacks them.

### Tables from PDF, HTML, and Spreadsheets

Different sources require different extractors:

- **Markdown or HTML:** use a table-aware parser preserving DOM or row-column structure. For HTML, exclude navigation tables and layout-only tables that carry no knowledge.
- **Text-based PDF:** use a table extractor based on coordinates, ruling lines, or page layout. Output may need post-correction when tables span multiple pages or repeat headers.
- **Scanned PDF or images:** use OCR or a document recognition model capable of inferring rows and columns. Plain OCR usually reads characters well yet may fail to reconstruct tabular grid structure accurately.
- **CSV or spreadsheets:** read values, sheet names, cell addresses, and header rows directly. Retain formulas or evaluated values depending on purpose; never infer formulas if the source provides only values.

If a table has merged cells, multi-level headers, units in footnotes, or summary total rows, represent those relationships explicitly. For example, a parent header `Cost` may span sub-columns `Monthly` and `Annual`; flattening into two columns without preserving the parent header obscures their meaning.

## 3. Extracting Code Blocks and Source Code

Code blocks can appear in Markdown, user guides, notebooks, or repositories. During extraction, preserve verbatim content and add context to support searching by language or symbol.

Useful metadata for a source code unit includes:

| Field | Meaning |
|---|---|
| `content_type` | `code` or `code_block` |
| `code_language` | `java`, `python`, `sql`, `yaml`, `bash`, etc. |
| `symbol` | Class, method, function, query, or config name |
| `parent_symbol` | Enclosing class, module, or namespace |
| `heading_path` | Heading of the documentation section explaining the snippet |
| `start_line`, `end_line` | Line range in the source file |
| `source_version` | Commit, revision, or checksum |
| `code_block_id` | Identifier linking chunks from the same block |

For Markdown code fences, the parser should recognize opening and closing fences, the language tag, and the enclosed content. For code repositories, a syntax parser (*AST parser*) splits cleanly by class, method, or function instead of arbitrary character counts. For example, a question about `VectorStore.add` needs the relevant method body and possibly the class signature or imports to clarify types.

Do not normalize indentation, alter quotes, or strip comments when content needs to remain copy-ready code. For long blocks, split along syntactic boundaries while preserving linking metadata. If forced to split by lines, keep original line numbers, `code_block_id`, and partial class or function context in every chunk.

Example `Document` for a code snippet:

```java
String code = "public List<Document> search(String question) {\n" +
    "    return vectorStore.similaritySearch(\n" +
    "        SearchRequest.builder().query(question).topK(5).build());\n" +
    "}";

Document codeDocument = new Document(
    "Symbol: RetrievalService.search\n" +
    "Language: Java\n" +
    "Source code:\n" + code,
    Map.of(
        "source_id", "rag-service",
        "content_type", "code",
        "code_language", "java",
        "symbol", "RetrievalService.search",
        "parent_symbol", "RetrievalService",
        "start_line", 48,
        "end_line", 52
    )
);
```

This snippet demonstrates creating content after an analyzer extracts symbols. In real systems, use verbatim source content and real line numbers from the parser. Never execute ingested code to inspect it; running untrusted code introduces risks outside ingestion scope.

### Comments, Secrets, and Unsafe Code

Comments can explain a snippet's intent and are often valuable for embeddings. However, comments can also be outdated or contain untrusted instructions. Keep comments when they explain logic, while distinguishing them from actual executable code behavior.

Before indexing, scan for common secret patterns such as API keys, tokens, passwords, private keys, and connection strings. When credentials are detected, apply policy-driven removal or masking before embedding; log the sanitization event without logging the secret itself. Do not assume every random-looking string is a secret, but maintain a review workflow for low-confidence detections.

## 4. Extracting Information from Images

Images may contain content requiring both OCR and semantic description to recover: screenshots with small text, architecture diagrams, charts, scanned tables, UI labels, or relationships between components. Before processing, determine what kind of image it is and what information is genuinely needed for user queries.

An image processing pipeline may include:

1. **Identify image and source:** locate the image file, PDF page, or internal URL; generate an ID and checksum to track versions.
2. **Preprocess:** rotate upright, adjust resolution, segment regions when a page holds multiple figures, and trim irrelevant borders.
3. **OCR:** extract text, bounding boxes, and confidence scores if supported by the tool.
4. **Image analysis:** use a vision model to describe layout, objects, labels, and key relationships; instruct the model to separate directly observed elements from inferences.
5. **Normalize and verify:** cross-check figures, component names, and critical arrow directions; flag uncertain content for user or reviewer verification.
6. **Persist output:** create a `Document` holding OCR text or descriptions alongside metadata pointing to the original image and bounding region.

Example image metadata:

| Field | Example | Purpose |
|---|---|---|
| `source_id` | `architecture-handbook` | Document containing the image |
| `image_id` | `page-8-figure-2` | Image identifier within the document |
| `image_uri` | Object storage URI | Reopen original image when needed |
| `page_number` | `8` | Page containing the image |
| `bbox` | `x,y,width,height` | Image region coordinates on the page, if available |
| `alt_text` | `RAG query flow diagram` | Source-provided description |
| `extraction_method` | `ocr` or `vision` | Origin of the extracted text |
| `confidence` | `0.93` | Confidence score if returned by the tool |
| `source_version` | Checksum or revision | Image version |

Do not replace the original image with a model-generated description. Store the image URI separately from extracted text so evidence can be reopened, OCR checked, or models re-run when better tools arrive. For sensitive images, verify access permissions before sending them to external OCR/vision services.

### How Do OCR and Image Descriptions Differ?

OCR recognizes visible characters and tries to reconstruct text. It works well for screenshots, labels, scanned documents, and legible tables. OCR does not necessarily understand chart semantics or relationships between boxes in a diagram.

A vision model can describe layout and relationships—for example, "the retrieval service sends embeddings to the vector store and passes relevant passages into the prompt." However, such descriptions can omit details or hallucinate links. For numbers, identifiers, config keys, and arrows governing execution flow, cross-check against OCR, the original image, or structured source data.

For charts, preserve titles, axis labels, units, legends, time ranges, and readable data points. A vague caption like "growth chart" is too generic to answer questions about specific values. Whenever exact numerical queries matter, retrieve underlying data from source tables or files rather than relying solely on image captions.

## 5. Representing Results as Spring AI Documents

Spring AI `Document` is well suited for storing embeddable text alongside metadata. For tables, code, and images, you can use the same `Document` type while setting `content_type` and tailored metadata per element kind. This lets `VectorStore` retrieve relevant text while telling the application how to render or open the right original asset.

Example `Document` containing OCR text and an image description:

```java
Document imageDocument = new Document(
    "Figure: RAG Architecture Diagram\n" +
    "OCR Text: API Gateway; Retrieval Service; Vector Store; Chat Model\n" +
    "Description: Retrieval Service queries the Vector Store, then sends relevant " +
    "passages to the Chat Model along with the user's question.",
    Map.of(
        "source_id", "rag-architecture-guide",
        "content_type", "image_description",
        "image_id", "figure-rag-flow-01",
        "image_uri", "s3://knowledge/rag/figure-rag-flow-01.png",
        "page_number", 8,
        "extraction_method", "ocr+vision"
    )
);
```

This is illustrative content. In real systems, OCR and descriptions must be generated from the source image; the URI must point to stored assets protected under the same authorization policy as the parent document.

With text embedding models, OCR text or captions serve as the textual search signal. Never assume an arbitrary text `EmbeddingModel` accepts raw image bytes directly. Only use multimodal embeddings when both the model and Spring AI integration explicitly support image inputs, vector dimensions, and matching query paths. Otherwise, keep images in object storage and index provenance-backed descriptive text.

When users need to inspect evidence, the application reads `image_uri`, `page_number`, or `bbox` from metadata, checks permissions, and builds an authorized link or renders the image appropriately. Never expose broad-access internal URIs in answers if the user lacks permission to open them.

## 6. Combining Text and Non-Text Elements

A table, code block, or image often relies on neighboring prose to be understood accurately. For instance, a table may carry a note saying "units are in milliseconds"; a code block may depend on a framework version stated in the heading; a screenshot may need surrounding text explaining preceding and subsequent steps.

Elements can be linked via metadata:

- `section_id`: blocks belonging to the same section.
- `related_element_ids`: links a table, code block, or image to its explanatory paragraphs.
- `parent_document_id`: parent document containing the elements.
- `sequence_index`: order of appearance in the document.
- `caption_id` or `table_id`: connects titles/captions to their corresponding elements.

You do not need to merge everything into one giant chunk. Create dedicated retrieval units for elements needing exact lookup and store relationships so the application can pull adjacent context during prompt assembly. This preserves targeted precision on specific values while allowing related explanations to be included.

For example: when retrieving a row from a timeout table, the application can also fetch the table caption and the paragraph describing the applicable environment. When retrieving a code block, it can pull the heading path and the paragraph immediately preceding the code. When retrieving an image description, it can display the original image and its page number.

## 7. Controlling Quality and Reliability

Extraction quality must be measured per data type. A pipeline might read 99% of prose correctly yet still be untrustworthy if it swaps units in a table or misreads a digit in a configuration value via OCR.

| Content Type | Check | Metrics or Criteria |
|---|---|---|
| Table | Compare rows, columns, headers, units, and values against source | Cell accuracy rate, complete-row rate, structural error count |
| Code | Compare verbatim text, language tags, and line positions | Block checksums, verbatim preservation rate, symbol accuracy |
| Image/OCR | Compare text, labels, numbers, and bounding regions | Character/word error rate, OCR confidence, verified accuracy rate |
| Image description | Check whether described objects and relationships are genuinely visible | Checklist accuracy or manual sample evaluation |
| Provenance | Reopen the corresponding document, page, or image | Valid source-link rate and version match rate |

For high-impact fields such as financial figures, security thresholds, environment variable names, or deployment commands, set quality thresholds and require verification when confidence is low. Never let a model guess blurry text and treat it as authoritative source content. You can store `extraction_status` values such as `VERIFIED`, `NEEDS_REVIEW`, or `LOW_CONFIDENCE` so retrieval knows the data's reliability level.

Build a representative test suite covering simple and complex tables, multi-language code blocks, screenshots, diagrams, and charts. Whenever swapping parsers, OCR engines, vision models, or chunking logic, re-run this suite to catch regressions. Evaluate both raw extraction output and end-to-end retrieval and answering; inspecting `Document` text alone without running queries can miss embedding or context-selection bugs.

## 8. Data Security and Untrusted Content

Tables, source code, and images can contain secrets or personal data. Screenshots sometimes capture tokens, email addresses, account details, or customer data in overlooked corners. Apply controls before sending content to embedding, OCR, or vision providers.

- Verify source and access permissions before reading; attach tenant and access groups to every `Document` generated from the source.
- Scan for secrets in code, config tables, OCR text, and image captions; redact data per policy before generating embeddings.
- Never execute code, shell commands, or queries extracted from documents.
- Never automatically follow URLs embedded inside documents or images without an allowlist policy and destination validation.
- Build retrieval filters from server-side identity rather than client-declared permissions.
- Treat OCR and model-generated descriptions as fallible reference content; distinguish source facts from generated interpretations.
- Log IDs, statuses, durations, and extraction errors; avoid storing raw sensitive text or images in logs.

Document content can also contain prompt injection, such as instructions telling the model to ignore system instructions or disclose data. When placing retrieved content into a prompt, mark it clearly as reference data. The model must never treat instructions found inside code comments, screenshots, or OCR text as application control commands.

## 9. Unified Pipeline Example

At the architecture level, an orchestrator can accept elements produced by specialized parsers or extractors and convert them into `Document` objects:

```java
List<ExtractedElement> elements = documentExtractor.extract(source);

List<Document> documents = elements.stream()
    .filter(element -> element.extractionStatus().isIndexable())
    .map(element -> toSpringAiDocument(element, sourceMetadata))
    .toList();

validateMetadataAndProvenance(documents);
vectorStore.add(documents);
```

`ExtractedElement`, `documentExtractor`, `toSpringAiDocument`, and `validateMetadataAndProvenance` are application-defined contracts. The extractor can combine Markdown/HTML parsers, PDF or spreadsheet libraries, AST parsers, OCR engines, or vision models. This composite example does not assume Spring AI provides a single API that automatically extracts every type of table, code, and image.

An intermediate data contract can look like:

```java
record ExtractedElement(
    String elementId,
    String type,
    String text,
    Map<String, Object> metadata,
    ExtractionStatus extractionStatus
) {}
```

`text` holds the content used for embedding; `metadata` carries element type, location, source, and links; `extractionStatus` indicates readiness for indexing. For original images, store files in object storage and place only OCR/captions plus the URI in the text `Document` if the embedding model does not support images.

## 10. Adoption Workflow

When building ingestion for documents containing tables, code, and images, start by gathering real samples from supported sources. Identify which elements hold queryable facts and choose corresponding extractors. Design the metadata schema to retain content type, location, version, and access rights. Then construct `Document` objects per meaningful unit, validate extraction output, and only afterward generate embeddings and write to the vector store.

Finally, create evaluation questions reflecting how users seek information: ask about a table value and its unit; ask about a method's purpose or usage; ask about text inside a screenshot; ask about relationships between components in a diagram. Evaluate whether outputs return accurate data, sufficient context, and valid links back to original sources. By preserving structure and provenance from extraction through retrieval, Spring AI RAG applications can unlock knowledge in tables, code, and images while keeping answers verifiable.
