# Preserving Headings, Tables, Lists, and Code Blocks When Chunking Documents

When ingesting Markdown or technical documents into a semantic search system, splitting text purely by token count can produce chunks that meet size limits yet lose their original structure. A chunk might contain the last few rows of a table without column headers, a list item detached from its lead-in sentence, or a method body separated from its class name and method signature. In those cases, embeddings are still generated successfully, but the content becomes hard to understand and retrieval accuracy suffers.

In the **SPRING_AI_EMBEDDINGS_VECTOR_STORE** module, chunking must preserve the structural context of a document. Headings tell you which topic a passage belongs to; tables must preserve the relationship between column names and values; lists must retain their lead-in sentence and parent-child hierarchy; and code blocks must keep their language, symbol names, and syntax boundaries. Spring AI provides `MarkdownDocumentReader` and `TokenTextSplitter` to support the pipeline, while specific rules for tables or source code must be designed around actual data structures.

## 1. Why Does Document Structure Matter?

A document is not a uniform string of characters. Different content blocks have different forms and semantics:

- **Headings:** define the topic, scope, and hierarchy of the content section.
- **Tables:** represent relationships between headers, rows, and columns; an isolated cell value rarely makes sense without its column name.
- **Lists:** express steps, options, or hierarchical relationships; the lead-in sentence often provides the condition governing all items.
- **Code blocks:** have syntax, block scope, language, class/function names, and line-to-line dependencies.
- **Paragraphs and blockquotes:** need intact sentences, sources, and surrounding explanatory context.

For example, if a chunk contains only the row `| 30 | 5 |`, a reader cannot tell whether those numbers represent timeouts, retry counts, or record counts. If a chunk contains only `return vectorStore.similaritySearch(request);`, a reader does not know which service the code belongs to or how `request` was constructed.

A useful chunk should answer at least three questions: what topic it covers, how the elements inside the chunk relate to one another, and which document or location it came from. This information can reside in the chunk text itself, in metadata, or in both. For details that should influence the embedding, include the key context in the embedded text rather than storing it only in metadata.

## 2. Principles for Chunking Structured Documents

Before choosing a chunk size, apply these principles:

1. **Identify blocks before token splitting:** detect headings, paragraphs, tables, lists, blockquotes, and fenced code blocks.
2. **Keep small blocks intact:** if a table, list item group, or code snippet is short enough, keep it inside a single chunk.
3. **Split along semantic boundaries:** when a block is too large, split by table row groups, list items, paragraphs, functions, or classes rather than at arbitrary token positions.
4. **Propagate parent context:** repeat the heading path, lead-in sentence, or necessary symbol names in each child chunk.
5. **Preserve provenance:** store source, page/line numbers, document ID, block type, and parser version in metadata.
6. **Re-measure quality:** inspect actual chunks and evaluate retrieval after changing any rule.

Not all structures require the same treatment. Tables usually need repeated headers when split; lists need lead-in sentences and sub-item groupings; code blocks need syntax and symbol names. A generic token splitter does not inherently understand these rules.

## 3. Preserving Headings and Heading Paths

Markdown headings represent hierarchical structure. For example:

```markdown
# Application Deployment

## Database Configuration

### Connecting to PostgreSQL

The application uses a datasource to connect to PostgreSQL.
```

The final paragraph carries far clearer meaning when paired with the path `Application Deployment > Database Configuration > Connecting to PostgreSQL`. Keeping only the body sentence may leave the embedding without topic context; storing headings solely in metadata depends on whether metadata is included in the embedded text string.

With `MarkdownDocumentReader`, Spring AI converts Markdown into `Document` instances; headings are placed into metadata while paragraphs become content. Your application should normalize the heading information returned by the reader into a field such as `heading_path`, and then use a formatter or preprocessing step to prepend that path to the text being embedded.

Example of adding heading context to a paragraph produced by the reader:

```java
import java.util.Map;
import org.springframework.ai.document.Document;

String headingPath = "Application Deployment > Database Configuration > Connecting to PostgreSQL";
String paragraph = "The application uses a datasource to connect to PostgreSQL.";

Document chunk = new Document(
    "Topic: " + headingPath + "\n\n" + paragraph,
    Map.of(
        "heading_path", headingPath,
        "block_type", "paragraph",
        "source", "deployment-guide.md"
    )
);
```

This example constructs a `Document` after heading analysis. In a real pipeline, extract headings from the metadata returned by the reader rather than hardcoding strings. When a section spans multiple chunks, each chunk should carry the appropriate heading path so it can be understood independently after retrieval.

Do not stuff the entire document heading tree into every chunk. Repeat only the breadcrumb from the highest meaningful heading down to the current section; this provides context without inflating token counts unnecessarily.

## 4. Preserving Tables and Header-to-Row Relationships

Markdown tables typically look like this:

```markdown
| Component | Role | Configuration |
|---|---|---|
| EmbeddingModel | Generate vectors | Model ID |
| VectorStore | Store and search | Backend, index |
| Document | Carry content and metadata | Text, ID, metadata |
```

If you split a table at an arbitrary point, a chunk may retain only data rows without headers. In that case, values like `EmbeddingModel`, `Generate vectors`, or `Model ID` become disconnected from their column labels.

To preserve tables:

- Keep the caption or introductory sentence right before the table if it explains the table's scope.
- Keep headers and rows together in a single chunk whenever the table is short enough.
- If a table is too long, split by groups of rows and repeat the header in each child chunk.
- Preserve row-column structure, including empty cells or multi-line cell contents.
- For tables with multi-level headers or merged cells, transform them into explicitly labeled text such as `Column: Value` before embedding.
- Store the caption, table number, source, and page number in metadata for traceability.

Example of converting a row into labeled text:

```text
Table: Spring AI Pipeline Components
Row 2
Component: VectorStore
Role: Store and search vectors
Configuration: Backend, index
```

This representation uses slightly more tokens, but ensures every value retains its column name. For a table with several hundred rows, you can emit one chunk per group of related rows along with repeated headers and captions. Never split simply by character count, as a single row could be sliced across two chunks.

`MarkdownDocumentReader` converts Markdown documents into `Document` objects, and its API documentation explicitly covers headings, paragraphs, code blocks, blockquotes, and horizontal rules; do not assume it provides a structured table model for every Markdown variant. For important tables, use a Markdown/AST parser or dedicated preprocessing step to detect table blocks and transform them according to your application's rules before applying a token splitter.

## 5. Preserving Lists and Parent-Child Relationships

Lists typically have a lead-in sentence and items that depend on it:

```markdown
To connect PGvector, prepare the following:

1. A running PostgreSQL instance.
2. The vector extension installed.
3. A datasource and authentication credentials.
4. A vector column with dimensions matching your EmbeddingModel.
```

If a chunk contains only `4. A vector column with dimensions matching...`, the sentence is somewhat understandable, yet it loses the context that this is a prerequisite for setting up PGvector. With nested lists, separating a sub-item from its parent item can even alter its meaning.

Rules for handling lists:

- Attach the lead-in sentence to the chunk containing the items it introduces.
- Preserve numbering or bullets if order carries meaning, such as in deployment procedures.
- Keep parent items with their child items; if splitting is unavoidable, repeat the parent item path in child chunks.
- Do not break a single item with multi-line explanations or examples into fragmented chunks when they belong to the same point.
- For overly long lists, split into complete groups of items and repeat a concise lead-in sentence.

Example of a normalized list chunk:

```text
Topic: Preparing a PGvector Connection
Requirement 4: The vector column must have dimensions matching your EmbeddingModel.
Reason: PostgreSQL cannot store vectors whose size differs from the vector column declaration.
```

For step-by-step lists, you can attach `list_id`, `list_type`, and `step_number` metadata; however, still keep the lead-in sentence and procedure name in the text if models need them to understand each step's purpose.

## 6. Preserving Code Blocks and Technical Context

Code blocks have explicit syntax boundaries. Splitting between a method signature and its body, between `if` and `else`, or between an annotation and the class it decorates can make a chunk hard to understand or lead to misinterpretation.

Example:

```java
@Service
public class KnowledgeSearchService {

    private final VectorStore vectorStore;

    public KnowledgeSearchService(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    public List<Document> search(String question) {
        SearchRequest request = SearchRequest.builder()
            .query(question)
            .topK(5)
            .build();

        return vectorStore.similaritySearch(request);
    }
}
```

When splitting code blocks:

- Keep the fence and language tag when storing Markdown content, or store `language` in metadata if code has been extracted to plain text.
- Retain necessary package/import statements or declarations needed to understand the snippet.
- Prefer boundaries at classes, methods, functions, or clearly marked regions.
- Repeat the class name, method name, and file path in the context header of each child chunk.
- Do not split in the middle of an expression, string literal, comment, or control structure if another syntax boundary is available.
- For short code blocks, keep the entire block in a single `Document`.

If a class is too long, chunk it by method, attaching the method signature, class name, and relevant imports or fields. When relationships across methods matter for retrieval, store additional metadata such as `symbol`, `class_name`, `file_path`, and `parent_symbol`. A code chunk containing only a few statements without symbol names is hard to match against functional natural-language queries.

## 7. Reading Markdown With MarkdownDocumentReader

Spring AI provides `MarkdownDocumentReader` in the `spring-ai-markdown-document-reader` dependency. This reader turns Markdown into a list of `Document` objects. Its configuration controls whether code blocks and blockquotes are merged into surrounding content or emitted as separate `Document` objects, and whether horizontal rules create document boundaries.

Example configuring the reader to emit code blocks as separate `Document` objects, keep blockquotes separate, and split on horizontal rules:

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.reader.markdown.MarkdownDocumentReader;
import org.springframework.ai.reader.markdown.config.MarkdownDocumentReaderConfig;
import org.springframework.core.io.Resource;

public class MarkdownIngestionService {

    private final Resource resource;

    public MarkdownIngestionService(Resource resource) {
        this.resource = resource;
    }

    public List<Document> read() {
        MarkdownDocumentReaderConfig config = MarkdownDocumentReaderConfig.builder()
            .withHorizontalRuleCreateDocument(true)
            .withIncludeCodeBlock(false)
            .withIncludeBlockquote(false)
            .withAdditionalMetadata("source", "developer-guide.md")
            .build();

        MarkdownDocumentReader reader = new MarkdownDocumentReader(resource, config);
        return reader.get();
    }
}
```

With this configuration, code blocks and blockquotes are produced as separate documents. The reader places headings into metadata, paragraphs into content, and preserves formatting such as inline code, lists, and text styling inside `Document` content. After reading, your application should inspect the actual heading metadata, normalize it into `heading_path`, and prepend context to the content if needed before embedding.

Note: emitting code blocks as separate documents does not mean the reader parses Java syntax into classes or methods. If a code block is too long, you still need a language-aware parser or chunker to split by symbol.

## 8. Applying TokenTextSplitter After Structure Detection

`TokenTextSplitter` is a `DocumentTransformer` that splits content by token count. It is suited for enforcing chunk size limits after your application has already formed sensible text blocks. It can locate break points at punctuation marks, preserve separators, and configure encodings and overlap. Source document metadata is copied onto the generated chunks.

Example configuration suited for Vietnamese and English text:

```java
import java.util.List;

import org.springframework.ai.transformer.splitter.TokenTextSplitter;
import org.springframework.ai.document.Document;

TokenTextSplitter splitter = TokenTextSplitter.builder()
    .withChunkSize(800)
    .withChunkOverlap(100)
    .withMinChunkSizeChars(350)
    .withMinChunkLengthToEmbed(5)
    .withMaxNumChunks(10000)
    .withKeepSeparator(true)
    .withPunctuationMarks(List.of('.', '?', '!', '\n', ';', ':', '。', '！', '？'))
    .build();

List<Document> chunks = splitter.apply(sectionDocuments);
```

The example above uses the Spring AI 2.x builder API. `chunkSize` is the target size in tokens; `chunkOverlap` is the number of trailing tokens from the previous chunk repeated at the start of the next. Overlap helps retain boundary context, though it increases the number of tokens to embed and storage usage. Overlap must be non-negative and smaller than chunk size.

`TokenTextSplitter` is not a structural parser. It does not understand table headers, list parent items, or Java syntax. Therefore, apply it only to safely segmented prose blocks, or run a general splitter only after a preprocessing step has already preserved structural units. For tables and code blocks that must remain intact, skip the token splitter when the block fits within limits; if it exceeds the limit, use a dedicated splitter by table rows or code symbols.

For Vietnamese text, consider configuring punctuation marks because `TokenTextSplitter`'s default set mainly includes `.`, `?`, `!`, and newline. You can add `;`, `:`, and punctuation appropriate to your documents. Punctuation only acts as a hint for finding break points; it does not replace semantic or structural analysis.

## 9. Organizing Metadata for Each Chunk

Metadata helps trace sources and understand chunk types after retrieval. A baseline schema might include:

| Metadata | Meaning |
|---|---|
| `source_id` | Source document identifier |
| `source_revision` | Source content version or hash |
| `chunk_id` | Stable identifier for the chunk |
| `heading_path` | Heading breadcrumb from top-level section down to the current section |
| `block_type` | `paragraph`, `table`, `list`, `code`, `blockquote`, etc. |
| `page_number` / `start_line` / `end_line` | Chunk position within the source document |
| `language` | Natural language or programming language |
| `symbol` / `class_name` | Symbol names for code chunks |
| `chunking_version` | Version of the chunking algorithm and rules |

Example creating a table chunk with metadata:

```java
Document tableChunk = new Document(
    "Table: Component Configuration\n" +
    "Component: VectorStore\n" +
    "Role: Store and search vectors\n" +
    "Configuration: Backend, index",
    Map.of(
        "source_id", "spring-ai-guide",
        "chunk_id", "spring-ai-guide-table-02-row-01",
        "heading_path", "Spring AI > VectorStore",
        "block_type", "table",
        "table_id", "table-02",
        "row_start", 1,
        "row_end", 1
    )
);
```

`chunk_id` should remain stable within a given source version and chunking algorithm. When the document or splitting rules change, create a new revision to avoid accidentally overwriting stale chunks. Do not inject sensitive data or authorization fields into embedded text unnecessarily; always enforce metadata filters at the query layer.

## 10. Recommended Processing Flow

A pipeline for Markdown and technical documents can be organized as follows:

```mermaid
flowchart TD
    A[Markdown or technical document] --> B[MarkdownDocumentReader / parser]
    B --> C[Detect headings and block types]
    C --> D[Normalize heading path and provenance]
    D --> E{Block type}
    E -->|Paragraph| F[TokenTextSplitter]
    E -->|List| G[Split into complete item groups]
    E -->|Table| H[Split by rows, repeat header]
    E -->|Code| I[Keep block or split by symbol]
    F --> J[Enrich chunk metadata]
    G --> J
    H --> J
    I --> J
    J --> K[Validate size and structure]
    K --> L[EmbeddingModel]
    L --> M[VectorStore]
```

Information must be preserved throughout every step:

1. **Read document:** preserve source format, filename, revision, and locations if provided by the reader.
2. **Analyze structure:** identify headings, paragraphs, lists, tables, code, and blockquotes.
3. **Normalize context:** build `heading_path`, captions/lead-ins, and symbol metadata.
4. **Split by block type:** use a token splitter for prose; apply dedicated rules for tables, lists, and code.
5. **Validate chunks:** confirm no missing headers, lead-ins, symbol names, or closing syntax markers.
6. **Attach metadata:** add source, chunk ID, block type, and source location.
7. **Embed and store:** invoke `EmbeddingModel` or `VectorStore` with compatible settings.

## 11. Testing Structure Preservation

Do not check only chunk counts or whether the embedding API returns vectors. Build a sample document suite covering edge cases:

- Multi-level headings and sections with similar names.
- Long tables, tables with empty cells, multi-line tables, and multi-tier headers.
- Numbered lists, bulleted lists, and nested lists.
- Short code blocks, long classes, long methods, and code with multi-line comments.
- Bilingual documents or text with Vietnamese punctuation.
- Text blocks falling right on chunk boundaries and passages with overlap.

Verification criteria can include:

1. Every chunk has an accurate source and `heading_path`.
2. Table chunks include the headers corresponding to their data rows.
3. List chunks retain their lead-in sentence or parent item path.
4. Code chunks include language, filename, and enough symbol context to understand functionality.
5. No empty chunks, separator-only chunks, or meaningless metadata-only chunks.
6. Token sizes stay within configured limits, except for intentional, explicitly handled exceptions.
7. No lost, duplicated, or reordered content when splitting and reassembling.
8. Test queries retrieve the exact table, list step, or method being asked about.

Maintain a set of sample queries such as “Which fields does VectorStore store?”, “Which step installs the vector extension?”, or “Which method performs similarity search?”. After modifying the chunker, compare Recall@k, Precision@k, MRR/nDCG, latency, and embedding cost. If chunk count spikes sharply due to repeated headers or overlap, revisit how context is structured.

## 12. Common Pitfalls and How to Fix Them

| Pitfall | Consequence | Fix |
|---|---|---|
| Splitting tables without repeating headers | Values lose column names | Split by row groups and repeat headers/captions |
| Separating a list from its lead-in | Sub-items lack conditions or purpose | Attach the lead-in sentence and parent item path to the chunk |
| Splitting code at arbitrary tokens | Breaks syntax or separates declarations from method bodies | Split by class/method/symbol; retain required context |
| Storing headings only in metadata | Headings do not contribute to embeddings if the formatter excludes metadata | Include heading path in embedded content or configure the formatter explicitly |
| Excessive overlap | Higher cost and duplicate search results | Measure quality and tune overlap per document type |
| Using a punctuation splitter on all block types | Punctuation appears inside syntax, tables, or code | Classify blocks before applying a general-purpose splitter |
| Omitting source location | Hard to cite or update individual chunks | Store source ID, page/line numbers, and chunk ID |

## 13. Conclusion

Preserving structure during document chunking ensures every embedding retains enough context for accurate retrieval. Preserve heading paths, split tables by rows with repeated headers, keep lead-in sentences with list item groups, and split code along syntax boundaries such as classes or methods. `MarkdownDocumentReader` helps convert Markdown structure into `Document` objects; `TokenTextSplitter` enforces token limits after semantic boundaries have been handled. Combining an appropriate parser, provenance metadata, and a retrieval test suite enables a Spring AI pipeline to generate chunks that are intelligible, traceable, and effective for semantic search.

## Official References

- [Spring AI ETL Pipeline](https://docs.spring.io/spring-ai/reference/api/etl-pipeline.html)
- [Spring AI Document Transformers — TokenTextSplitter](https://docs.spring.io/spring-ai/reference/rag/etl/transformers.html)
- [Spring AI Markdown Document Reader](https://docs.spring.io/spring-ai/reference/integrations/document-readers/markdown.html)
- [Spring AI MarkdownDocumentReader API](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/reader/markdown/MarkdownDocumentReader.html)
