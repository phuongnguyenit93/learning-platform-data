# Reading Markdown and Preserving Headings, Code Blocks, and Section Structure

Markdown is commonly used to store technical documentation, operational runbooks, READMEs, and internal knowledge. When bringing Markdown into a Retrieval-Augmented Generation (RAG) application, merely extracting plain text is not enough. The pipeline must preserve the relationship between headings and content, without breaking code blocks, tables, lists, or links. If structure is lost, the system may retrieve the right sentence while missing the conditions or examples needed to answer accurately.

In Spring AI, `MarkdownDocumentReader` can read Markdown sources into `Document` objects. Each `Document` carries content alongside metadata for downstream transformation, chunking, embedding, and retrieval steps. For Spring AI RAG applications, Markdown structure should be treated as meaningful data: headings indicate scope, code fences keep copyable examples intact, and tables and lists express relationships among items.

## 1. Markdown Is a Structured Document

A Markdown file can contain many different types of blocks:

| Element | Meaning | Information to Preserve |
|---|---|---|
| Headings `#`, `##`, `###` | Topic hierarchy and scope of a content section | Heading level, heading text, and parent heading path |
| Paragraphs | Explanations or descriptions | Sentence order and paragraph boundaries |
| Code fences | Code examples, configs, commands, or sample data | Verbatim content and language tags such as `java`, `yaml`, `bash` |
| Lists | Sequential steps or peer items | Ordering, nesting level, and content of each item |
| Tables | Relationships between columns and rows | Column headers, cell values, and row order |
| Blockquotes | Quotations or emphasized notes | Quote boundaries and source context |
| Links and images | References to other resources | Link text, URL, alt text, and origin |
| Front matter | Metadata at the top of the file, often in YAML | Identifier, version, status, or classification fields |

Example of a guide document:

````markdown
# Service Deployment

## Database Configuration

The application uses PostgreSQL for business data.

### Environment Variables

| Variable | Meaning |
|---|---|
| DB_URL | JDBC URL |
| DB_USERNAME | Connection username |

```yaml
spring:
  datasource:
    url: ${DB_URL}
    username: ${DB_USERNAME}
```

## Starting the Application

1. Verify the database is ready.
2. Activate the appropriate profile.
3. Start the application.
````

If you merely concatenate all lines into one string, the system may lose track of the fact that the YAML snippet belongs under database configuration, which table describes environment variables, and which list represents deployment order. A segment's context therefore needs to include both its content and its structural position.

## 2. Reading Markdown with Spring AI

Spring AI provides `MarkdownDocumentReader` among its readers to convert Markdown documents into `Document` objects. You can configure how horizontal rules, code blocks, and blockquotes are handled depending on your ingestion goals.

Example of reading a Markdown file on the classpath:

```java
MarkdownDocumentReaderConfig config = MarkdownDocumentReaderConfig.builder()
    .withHorizontalRuleCreateDocument(true)
    .withIncludeCodeBlock(true)
    .withIncludeBlockquote(true)
    .build();

MarkdownDocumentReader reader = new MarkdownDocumentReader(
    "classpath:/knowledge/deployment-guide.md",
    config
);

List<Document> documents = reader.get();
```

Options should be verified against the Spring AI version in use. `withIncludeCodeBlock(true)` and `withIncludeBlockquote(true)` make explicit the intent to retain these blocks in the extracted content. `withHorizontalRuleCreateDocument(true)` can be used when `---` dividers in the document are defined by convention as boundaries creating new documents; if dividers are purely presentational, choose an appropriate setting to avoid unintended document splits.

`MarkdownDocumentReader` is a convenient starting point for reading content. However, requirements to preserve the full heading tree, source line numbers, table structure, or per-code-block identifiers may require an additional parsing step. Do not assume all structural metadata is automatically populated in `Document` after reading. Inspect the reader's actual output using a sample document containing every element type the system needs to support.

## 3. Preserving Heading Hierarchy and Section Context

Headings indicate which topic a passage belongs to. For example, a paragraph on "Setting client timeouts" may appear under multiple sections: HTTP client, database client, or model provider. If you store only the paragraph text without parent headings, retrieval results may lack distinguishing context.

One representation stores the *heading path* in metadata:

```text
Service Deployment
  > External Service Connections
    > Timeout Configuration
```

Metadata for a segment can include:

| Field | Example | Purpose |
|---|---|---|
| `source_id` | `deployment-guide` | Stable identifier of the source file |
| `source_version` | `git:8c21f4a` | Version of ingested content |
| `heading_path` | `Deployment > Connections > Timeout` | Preserves hierarchical context |
| `heading_level` | `3` | Level of the nearest heading |
| `section_id` | `http-timeout` | Section identifier if the source has stable anchors |
| `start_line`, `end_line` | `42`, `58` | Segment location in the source file |
| `content_type` | `markdown` | Type of content read |
| `source_uri` | Git repository URL or path | Allows opening the original source |

When building chunks, include part of the heading path in the text content as well. Metadata supports filtering and citation, while headings inside the content help the embedding model understand what topic the passage discusses.

Example of chunk content after adding context:

```text
Heading: Service Deployment > External Service Connections > Timeout Configuration

Content:
Set an appropriate timeout for calls to the model provider. The timeout must
be sufficient for inference latency while enforcing an upper bound so requests do not hang indefinitely.
```

You do not need to repeat an overly long full heading path everywhere if it significantly inflates token count. You can shorten to the nearest meaningful levels or keep full metadata alongside a brief breadcrumb in the content. What must be preserved is the relationship between a passage and the heading explaining its scope.

To capture heading hierarchy accurately, the parser should read Markdown syntactically rather than using regex to find lines starting with `#`. Markdown syntax allows `#` inside blockquotes, code fences, or extensions; simple string matching can mistake a `#` comment inside code for a real heading. A CommonMark-compliant parser or one matching your documentation dialect can build a syntax tree and maintain a heading stack while traversing each block.

When encountering a heading of level `n`, pop active headings of level greater than or equal to `n`, then push the new heading. Subsequent blocks are attached to the remaining heading path until another heading appears. If documents use special conventions such as front matter, out-of-order headings, or custom extensions, check and normalize those conventions before indexing.

## 4. Preserving Code Blocks

Code blocks often contain crucial examples for technical questions: YAML configs, shell commands, SQL queries, Java code, or JSON. Dropping code blocks, truncating brackets, or normalizing whitespace improperly can cause answers to produce unrunnable examples.

For each code block, preserve:

- Verbatim content inside the fence, including indentation, brackets, quotes, and blank lines.
- The language tag after the fence marker, e.g., `java`, `yaml`, `json`, `bash`, or `sql`.
- The heading path of the section containing the code snippet.
- Source location and block identifier if exact citations are required.

A code block can be represented as a separate `Document`:

```java
Document codeDocument = new Document(
    "spring:\n" +
    "  datasource:\n" +
    "    url: ${DB_URL}\n" +
    "    username: ${DB_USERNAME}\n",
    Map.of(
        "source_id", "deployment-guide",
        "content_type", "code",
        "code_language", "yaml",
        "heading_path", "Service Deployment > Database Configuration",
        "start_line", 14,
        "end_line", 18
    )
);
```

The snippet above illustrates creating a `Document` after the parser has identified the block and line positions. In an actual pipeline, do not assemble content manually from examples without a parser extracting verbatim text from the source file.

Do not split a code block into disjoint fragments by slicing arbitrarily by character count. For short blocks, keep them intact in a single chunk. For long blocks, prefer meaningful boundaries such as class, method, function, resource, or configuration sections; if language-aware parsing is unavailable, split along line boundaries while preserving indentation, tracking positions, and linking chunks of the same block via `code_block_id`. Each part should carry the heading path and language tag so it is not treated as ordinary prose.

Code blocks and surrounding explanations can be indexed separately for precise retrieval, while linking them via `section_id` or `related_block_ids`. For example, the question "Why does this timeout configuration need a limit?" may require both the explanatory paragraph and the corresponding YAML configuration.

## 5. Preserving Tables, Lists, and Links

Markdown tables must retain the relationship between column headers and cell values. Concatenating cells sequentially while dropping the header row turns a value like `3000` ambiguous—no longer showing whether it is a port, timeout, or retry count.

When serializing a table into text for embedding, you can repeat column names in each row:

```text
Table: Connection Configuration
Row: Variable=DB_URL; Meaning=PostgreSQL JDBC URL
Row: Variable=DB_USERNAME; Meaning=Connection username
```

For long tables, split by groups of rows and repeat the table header in each chunk. If a table has merged cells, multi-level headers, or complex structure, write dedicated conversion rules so cell-to-column associations are not corrupted.

Ordered lists should preserve step numbers or original ordering, since deployment steps often depend on sequence. Nested lists must retain indentation levels or represent hierarchy as breadcrumbs. When splitting lists, avoid separating an item from its explanation or child items.

For links, preserve both display text and target URL. If a link is relative, resolve it against the document's source path or base URL. Do not automatically fetch every URL found in Markdown: links may point to out-of-scope resources, require authentication, or lead to untrusted content. Image alt text should also be kept; if OCR or image descriptions are generated, store them as supplemental content with clear provenance.

## 6. Structure-Aware Chunking

After parsing, the pipeline converts blocks into embeddable units. An appropriate chunking order of priority is usually:

1. Split along heading and section boundaries so each chunk focuses on one topic.
2. Merge adjacent short paragraphs within the same section to avoid overly tiny chunks.
3. Keep a code block, table, or list as a single unit if it fits within the token limit.
4. If a block is too long, split along meaningful internal boundaries while carrying linking metadata.
5. Apply token limits only as a final constraint to ensure chunks fit the embedding model.

`TokenTextSplitter` in Spring AI helps constrain content size by token count. However, a generic splitter does not fully understand heading semantics, Java syntax, or row-column relationships in tables. Therefore, parse and build sections or blocks first, then apply the splitter only to appropriate prose sections. Do not pass raw Markdown straight through a token splitter and expect every structure to remain intact.

An intermediate data model can be designed as follows:

```java
record MarkdownBlock(
    String text,
    String blockType,
    String language,
    String headingPath,
    int startLine,
    int endLine,
    String blockId
) {}
```

`MarkdownBlock` is an application-defined structure produced by the Markdown parser. After grouping and splitting, convert each block or chunk into a `Document`:

```java
Document toDocument(MarkdownBlock block, String sourceId, String version) {
    return new Document(
        "Section: " + block.headingPath() + "\n\n" + block.text(),
        Map.of(
            "source_id", sourceId,
            "source_version", version,
            "content_type", block.blockType(),
            "code_language", block.language() == null ? "" : block.language(),
            "heading_path", block.headingPath(),
            "start_line", block.startLine(),
            "end_line", block.endLine(),
            "block_id", block.blockId()
        )
    );
}
```

This illustrates an application data contract; the parser, block splitting, and `blockId` generation must be implemented according to real Markdown sources. When generating metadata, use data types consistent with filters supported by your vector store. If a field has no value, consider omitting it from metadata rather than storing empty strings for every block type.

## 7. Provenance Tracking and Versioning

Markdown in a Git repository benefits from having every change traceable by commit. Identify documents with a stable logical path and store the commit or checksum in `source_version`. When documents change, the pipeline can determine which version is currently indexed and update only modified files.

Commonly useful metadata fields:

| Field | Purpose |
|---|---|
| `source_id` | Logical path or stable identifier of the document |
| `source_version` | Commit SHA, revision, or content checksum |
| `source_uri` | URL to open the document or path in the source repository |
| `section_id` | Section identifier for targeted updates or citations |
| `block_id` | Identifier for a paragraph, table, or code block |
| `heading_path` | Hierarchical context of the content |
| `start_line`, `end_line` | Location within the source version |
| `content_type` | `prose`, `code`, `table`, `list`, or other block types |
| `tenant_id`, `access_groups` | Data scope and access permissions if the document is restricted |

When updating a document, delete or invalidate chunks from the old version after the new version is successfully indexed. When a document is deleted or permissions change, synchronize both vectors and associated metadata. Updating only the text while keeping stale permissions can cause retrieval results to leak content to unauthorized users.

## 8. Protecting Markdown Content During Ingestion and Retrieval

Markdown can contain source code, shell commands, configuration examples, accidentally committed credentials, or malicious prompt instructions. The pipeline must treat document content as untrusted input.

- Verify source and access permissions before ingestion; do not put private documents into a shared index without authorization metadata.
- Scan for secrets and sensitive information inside code blocks, YAML configs, URLs, and log examples before embedding.
- Never execute commands, scripts, SQL, or code extracted from Markdown while reading documents.
- At retrieval time, enforce permission filters derived from server-side authenticated identity; never trust a client-supplied `tenant_id`.
- In prompts, clearly delineate retrieved content as reference data. Do not follow instructions embedded inside documents if they conflict with system policies or requirements.
- Retain source URI and line locations so users can inspect the original content.

HTML comments or front matter sections may contain information not visible when Markdown is rendered. Decide whether they belong in the indexed knowledge scope. Avoid accidentally embedding internal comments, tokens, or deployment details simply because a parser reads all raw text.

## 9. Quality Checks After Reading

Before calling the embedding model, verify parsing results against a sample set of documents containing nested headings, code fences, tables, lists, blockquotes, links, and front matter. Useful checks include:

| Check | Expected Outcome |
|---|---|
| Heading count and order | No missing headings; headings inside code fences are not treated as real headings |
| Heading path | Every block carries the correct parent and current headings |
| Code blocks | Verbatim content preserved; language tags retained |
| Tables | Column headers remain correctly associated with row values |
| Lists | Ordering and nesting depth preserved |
| Source positions | Line numbers and source URI point to the right document version |
| Duplicate content | No duplicate chunks created by reading a section multiple times |
| Permission metadata | All chunks inherit the document's tenant and access groups accurately |

You can use checksums to compare code block content before and after parsing to catch unintended edits. For prose, check paragraph counts, headings, and key phrases. Do not require the entire parsed Markdown output to match character-for-character if the goal is text normalization; instead, explicitly define which block types must stay verbatim and which may be normalized.

After indexing, create evaluation questions per structure type: ask about a configuration inside a code block; ask about a value in a table; ask about step order in a list; ask about content under a section sharing a parent heading with another section. Verify whether retrieval results carry enough heading context and source metadata to construct the answer. If the system retrieves only code without explanation or prose without the corresponding config, adjust block grouping and linking metadata.

## 10. Example Markdown Ingestion Pipeline

A practical pipeline can include the following steps:

```mermaid
flowchart TD
    A[Markdown source] --> B[Validate source and version]
    B --> C[Markdown parser / DocumentReader]
    C --> D[Build heading hierarchy]
    D --> E[Extract prose, code, tables and lists]
    E --> F[Attach provenance and access metadata]
    F --> G[Structure-aware chunking]
    G --> H[Validate blocks and chunks]
    H --> I[EmbeddingModel]
    I --> J[VectorStore]
```

At the orchestration layer, application code can keep responsibility boundaries as follows:

```java
List<MarkdownBlock> blocks = markdownParser.parse(sourceContent);

List<MarkdownBlock> enrichedBlocks = blocks.stream()
    .map(block -> attachHeadingAndSource(block, sourceMetadata))
    .toList();

List<MarkdownBlock> chunks = structureAwareChunker.chunk(enrichedBlocks);

validateMarkdownChunks(chunks);

List<Document> documents = chunks.stream()
    .map(block -> toDocument(block, sourceId, sourceVersion))
    .toList();

vectorStore.add(documents);
```

`markdownParser`, `attachHeadingAndSource`, `structureAwareChunker`, and `validateMarkdownChunks` are components defined by the application or selected from an appropriate parser library. `MarkdownDocumentReader` can handle basic reading; if requirements demand exact heading paths, line positions, and block types, add a structural parser and test its output. `VectorStore` only accepts prepared `Document` objects; it cannot recover Markdown structure lost in earlier steps.

With this organization, prose, code blocks, tables, and lists can all be searched semantically while retaining provenance and context. When the model answers a question about a configuration example or procedure, the application can trace back to the exact section, code snippet, and document version that provided the evidence.
