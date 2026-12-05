# Reading Markdown and Preserving Headings, Lists, and Code Blocks

Markdown is commonly used for technical documentation, setup guides, READMEs, runbooks, and API notes. These documents do not merely consist of consecutive prose sentences. Headings establish topic hierarchy; lists express steps or grouped ideas; tables bind values to attributes; code blocks preserve programming syntax and language semantics. If an ingestion pipeline strips all Markdown markers or collapses every line into a single paragraph, the system can lose vital relationships before generating embeddings.

In Spring AI, a **Document** holds text content and metadata. **EmbeddingModel** generates vectors from the input text, while **VectorStore** stores vectors alongside documents for retrieval. Therefore, the pipeline must read Markdown with the right encoding, recognize structural blocks, preserve each block's context when chunking, and retain sufficient metadata for traceability. The goal is for each chunk to still show which heading it belongs to, whether it is a list or code snippet, and what programming language a code snippet uses.

## 1. Markdown Is Structured Text

Markdown is a plain-text format with conventional syntax to represent structure. These markers carry organizational information, not mere decoration.

| Element | Common Syntax | Meaning to Preserve |
|---|---|---|
| Heading | `#`, `##`, `###` markers | Topic hierarchy and scope |
| Paragraph | Consecutive lines of text | Explanatory content |
| Unordered list | `-`, `*`, or `+` markers | Peer items or sub-items |
| Ordered list | `1.`, `2.` | Execution order or priority |
| Fenced code block | Triple backticks or tildes | Code boundaries and declared language |
| Inline code | Single backticks | Class names, functions, variables, or commands in a sentence |
| Table | Header row and delimiter line | Relationship between columns and each row |
| Blockquote | `>` marker | Quoted or emphasized content |
| Link | Link label and target address | Display text and destination target |

Example of a short document:

~~~~markdown
# Application Configuration

## 1. Declare Dependencies

Add starters to the project:

- Spring AI model starter
- PostgreSQL JDBC driver

## 2. Connection Configuration

~~~yaml
spring:
  datasource:
    url: jdbc:postgresql://localhost:5432/knowledge
~~~

Run the verification command:

~~~bash
./mvnw spring-boot:run
~~~
~~~~

In this example, the level-1 heading defines the broad topic, level-2 headings divide it into two parts, the list shows dependencies, and the YAML and Bash blocks retain the syntax of their respective languages. Simply extracting words and joining them into one string makes the relationship between headings, procedural steps, and configuration examples hard to recognize.

## 2. Read Raw Markdown Before Transforming

The first step should read Markdown content as UTF-8 while keeping structural markers intact. Avoid immediately converting to HTML and stripping all tags, as that can erase boundaries between headings, lists, tables, and code blocks.

Example using Spring Resource to read a Markdown file:

~~~java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.util.Map;

import org.springframework.ai.document.Document;
import org.springframework.core.io.Resource;
import org.springframework.util.StreamUtils;

public class MarkdownLoader {

    public Document load(Resource resource) throws IOException {
        String markdown = StreamUtils.copyToString(
            resource.getInputStream(),
            StandardCharsets.UTF_8
        );

        return new Document(
            markdown,
            Map.of(
                "source", resource.getFilename(),
                "format", "markdown"
            )
        );
    }
}
~~~

This snippet creates a **Document** containing the verbatim Markdown and source-identifying metadata. This is the initial load step; for long documents, do not default to generating a single embedding for the entire file. Parse its structure and split it into appropriate chunks before calling **VectorStore.add**.

When reading files from the filesystem or classpath, handle I/O errors, empty files, missing source names, and invalid content. If documents might contain non-UTF-8 data, determine the encoding at ingestion time rather than guessing from rendered output.

## 3. Recognizing Structure with a Markdown Parser

Markdown has many syntax rules that a few simple regular expressions cannot fully handle. For example, a line starting with `#` inside a fenced code block is code, not a heading. Lists can be nested multiple levels deep; code blocks can use backticks or tildes; headings can also use Setext syntax.

For pipelines handling diverse documents, use a CommonMark-compliant Markdown parser or a parser supporting the syntax subset used by your document corpus. The parser builds an abstract syntax tree (AST) where each node represents a block or inline element:

- Heading: heading and its level.
- Paragraph: paragraph block.
- BulletList and OrderedList: unordered and ordered lists.
- ListItem: individual items within a list.
- FencedCodeBlock and IndentedCodeBlock: code blocks.
- Table: tables, if the parser has the corresponding extension.
- BlockQuote: quotation blocks.
- Link and Image: links and images.

Example initializing a parser with the CommonMark Java library:

~~~java
import org.commonmark.node.Node;
import org.commonmark.parser.Parser;

Parser parser = Parser.builder().build();
Node markdownAst = parser.parse(markdown);
~~~

This is the starting point for traversing the AST and constructing content blocks. If documents use GitHub Flavored Markdown tables, enable the corresponding table extension in the parser. Select the parser and extensions to match the actual syntax of your documentation repository.

When preserving exact source text, leverage source spans or line positions provided by the parser to extract the original snippet corresponding to each node. If re-serializing Markdown, ensure code content, item ordering, links, and tables are not unintentionally altered. Do not treat rendered HTML as the default embedding content; HTML can introduce many tags unhelpful for search.

## 4. Preserving Heading Hierarchy and Topic Paths

Headings tell us what a paragraph is discussing. When splitting a document into chunks, parent headings are often absent from a child chunk's body text. If only the child paragraph is embedded, a sentence like “Set this value to true” can lose the subject it refers to.

Example:

~~~markdown
# PostgreSQL Connection

## Datasource Configuration

Set the connection URL in the spring.datasource.url property.

### Application Account

Create a dedicated account with the minimum required privileges.
~~~

During processing, maintain the heading path:

~~~text
PostgreSQL Connection > Datasource Configuration
PostgreSQL Connection > Datasource Configuration > Application Account
~~~

Each chunk can be constructed with its parent headings as a preamble:

~~~text
Topic: PostgreSQL Connection > Datasource Configuration

Set the connection URL in the spring.datasource.url property.
~~~

You can simultaneously store metadata such as **headingPath**, **headingLevel**, and **sectionId**. Metadata supports filtering and display; the heading prefix merged into the content helps the embedding understand the chunk's topic. Only prepend genuinely necessary headings, avoiding repeating an entire table of contents or overly long headings into every segment.

When encountering a heading of the same or higher level, the section splitter closes the current section and starts a new one. When encountering a lower-level heading, the new section becomes a child in the topic tree. Preserve the sequential order of sections so the document's reading flow can be reconstructed.

## 5. Preserving Lists and Item Relationships

Ordered lists usually represent procedures, steps, or priority levels. Unordered lists usually represent options, attributes, or collections of facts. Nested lists express parent-child relationships.

Example:

~~~markdown
## Deploying the Application

1. Prepare the database.
2. Configure the application.
   - Set the connection URL.
   - Set credentials via environment variables.
3. Start and verify.
~~~

Do not split list lines into isolated **Document** objects without preserving headings and parent-child relationships. If each sub-item is embedded independently, “Set the connection URL.” may lose the context that it belongs to the application configuration step.

You can keep an entire list in one chunk if the total token count remains within budget. If the list is long, split by item groups or by parent item; when splitting sub-items, repeat the heading and necessary parent item text. Retain sequence numbers if ordering carries business meaning.

One way to format a chunk:

~~~text
Topic: Deploying the Application

Step 2. Configure the application:
- Set the connection URL.
- Set credentials via environment variables.
~~~

For ordered lists, do not automatically renumber items if original numbers represent positions in a larger procedure. Metadata can store **listType**, **listDepth**, **itemIndex**, or **parentItemIndex** if the application needs structure-aware querying.

## 6. Preserving Code Blocks and Programming Languages

Code blocks must be handled as dedicated units. Brackets, dots, commas, underscores, casing, and indentation can dictate the code's meaning. Cleaning text with prose-oriented rules can break code examples.

Example:

~~~~markdown
### Bean Configuration

~~~java
@Bean
EmbeddingModel embeddingModel(OpenAiApi api) {
    return new OpenAiEmbeddingModel(api);
}
~~~
~~~~

When constructing chunks, preserve:

- Intact code content, including indentation and line order.
- The language tag after the opening fence, such as **java**, **yaml**, **sql**, or **bash**.
- Headings and explanatory text immediately before or after the code if they help clarify its purpose.
- Opening and closing code fence boundaries in chunk text if needed to clearly indicate code.

You can construct the text for embedding as follows:

~~~text
Topic: Bean Configuration
Block type: Code
Language: Java

@Bean
EmbeddingModel embeddingModel(OpenAiApi api) {
    return new OpenAiEmbeddingModel(api);
}
~~~

Store **blockType=code** and **codeLanguage=java** in metadata. Do not strip punctuation or rename variables to “clean” code. If code contains secrets such as tokens, passwords, or private keys, remove them or replace them with placeholders before storing and embedding.

Long code blocks may exceed token limits. Prefer splitting along meaningful boundaries such as classes, methods, functions, SQL statements, or configuration blocks. When forced to split, keep the class or method name and language label in each part; do not cut arbitrarily mid-expression or mid-string. For code search, consider combining vector search with keyword search to support exact symbol names and literals.

## 7. Handling Tables, Blockquotes, and Links

### 7.1. Tables

Tables represent relationships between column headers and row values. Simply concatenating cells into one string can make it impossible to know which column a metric or value belongs to.

Example:

~~~markdown
| Component | Role |
|---|---|
| EmbeddingModel | Generates vectors |
| VectorStore | Stores and searches vectors |
~~~

Small Markdown tables can be kept intact in a single chunk. For large tables, convert each row into labeled key-value statements:

~~~text
Component: EmbeddingModel.
Role: Generates vectors.

Component: VectorStore.
Role: Stores and searches vectors.
~~~

Always repeat table headers or required data group names when splitting a table across multiple chunks. If the parser lacks table support, use an appropriate extension or a verified table converter; do not allow rows to misalign across columns.

### 7.2. Blockquotes

Blockquotes can contain definitions, warnings, or content from external sources. Keep indicators that it is a quote and preserve attribution if present. Do not turn quoted statements into claims of the current document by stripping context.

### 7.3. Links and Images

For links, retain the display text and consider storing the URL in metadata. Full URLs can be useful for traceability or opening sources, though unnecessary tracking parameters should be stripped per policy. For images, Markdown typically contains only alt text and a path; if image content matters, a separate OCR or image-processing step is needed. Do not assume that embedding alt text alone captures the full image.

## 8. Splitting Markdown into Documents in Spring AI

After parsing structure, create a **Document** for each appropriate content unit. A well-formed chunk typically includes:

1. Enough heading path to understand scope.
2. One block or a tightly related group of blocks.
3. Lists retaining item relationships.
4. Code blocks keeping intact content and language tags.
5. Metadata tracing back to the source file and location.
6. Token count within the embedding model's limit.

Example creating a Document for a section:

~~~java
String chunkText = """
    Topic: PostgreSQL Connection > Datasource Configuration

    Set the connection URL in the spring.datasource.url property.
    """;

Map<String, Object> metadata = Map.of(
    "source", "database-setup.md",
    "format", "markdown",
    "headingPath", "PostgreSQL Connection > Datasource Configuration",
    "headingLevel", 2,
    "blockType", "paragraph",
    "chunkIndex", 4
);

Document chunk = new Document(chunkText, metadata);
vectorStore.add(List.of(chunk));
~~~

This example illustrates a chunk produced by a parser and structure-aware splitter. In a production pipeline, verify token counts before calling **vectorStore.add**; also maintain stable chunk identifiers so chunks can be updated or deleted when the Markdown file changes.

Suggested metadata:

| Field | Purpose |
|---|---|
| **source** | Identifies the Markdown file |
| **format** | Identifies source type |
| **headingPath** | Topic path of the chunk |
| **headingLevel** | Current heading level |
| **blockType** | paragraph, list, code, table, or quote |
| **codeLanguage** | Language of the code block if applicable |
| **chunkIndex** | Chunk index within the source |
| **startLine**, **endLine** | Position in the file if provided by parser |
| **contentHash** | Detects content changes |
| **documentVersion** | Source document version |

Metadata is not automatically included in embeddings. If **headingPath** needs to influence vector semantics, prepend it to **chunkText** as in the example. If it is only needed for filtering or traceability, keeping it in metadata suffices.

## 9. Structure-Aware Chunking Workflow

A Markdown splitter should process in the following priority order:

1. Parse the file into a syntax tree using a parser.
2. Build the heading path from parent headings down to the current heading.
3. Group content blocks by section.
4. Keep lists together as a group; split only when exceeding token limits while retaining parent items.
5. Keep code blocks intact when possible; if too long, split along syntactic boundaries.
6. Keep tables grouped by rows with column headers.
7. Prepend the heading path and necessary context to each chunk.
8. Count tokens using a tokenizer compatible with the model.
9. If over the limit, continue splitting at structural boundaries; never cut mid-block purely by character count.
10. Record source, block type, location, and chunk index metadata.

Flow diagram:

~~~mermaid
flowchart TD
    A["UTF-8 Markdown file"] --> B["Read verbatim"]
    B --> C["Markdown parser and AST"]
    C --> D["Determine heading path"]
    D --> E["Group paragraph, list, table, code"]
    E --> F["Build contextualized chunk"]
    F --> G["Count tokens"]
    G --> H{"Within limit?"}
    H -->|No| I["Split at structural boundaries"]
    I --> F
    H -->|Yes| J["Attach metadata and ID"]
    J --> K["EmbeddingModel"]
    K --> L["VectorStore"]
~~~

If an individual code block or table is too long, the splitter needs a specialized strategy. Code can be split by class or method, and tables by row groups; each piece must repeat the topic name and column headers or language tag. Record that the block was split so the system can reconstruct the source when needed.

## 10. Practices That Destroy Structure

| Incorrect Approach | Consequence | Appropriate Approach |
|---|---|---|
| Stripping all heading markers, bullets, table pipes, and backticks | Loses headings, lists, tables, and code boundaries | Parse syntax before normalization |
| Joining the entire file into one paragraph | Loses hierarchy and creates hard-to-retrieve chunks | Split by headings and blocks |
| Splitting every line into a Document | Loses context, lists, and inter-line relationships | Group by paragraph, list item group, table, or code block |
| Cutting code by character count | Can break syntax and drop function or class names | Split at code structural boundaries |
| Dropping parent headings when splitting sections | Child chunks lack topic context | Prepend heading path to content |
| Converting Markdown to HTML then stripping tags indiscriminately | Can lose list order, tables, or code content | Use AST and verified transformation rules |
| Not saving source location | Hard to cite and update documents | Store source, line range, chunk index, and version |

Another common mistake is embedding navigation menus, tables of contents, or repeated footers in every chunk. That content can pull vectors toward repeated keywords instead of primary information. Strip them only after confirming they carry no searchable value; retain section headings useful for context.

## 11. Post-Ingestion Quality Checks

After chunking, inspect both structure and content:

- Do all necessary headings appear in the heading path of child chunks?
- Do lists preserve ordering and nesting relationships?
- Do code blocks retain full content, language tags, and boundaries?
- Do tables preserve accurate column-row mappings?
- Do any chunks exceed token limits?
- Does each chunk have a source ID and source location for traceability?
- Are there empty, duplicated, or missing segments across chunks?

Select representative Markdown files with diverse structures: short guides, long READMEs, code-heavy files, table-heavy files, and nested lists. Visually inspect chunk output before evaluating search.

Next, craft test queries. For example, on a setup guide, test queries like “where is the database URL configured?”, “what command runs the application?”, or “which parameter defines vector dimensions?”. Results should return the exact relevant section or code block with a traceable source.

Measure the proportion of relevant chunks in top-k, ranking, exact symbol lookup capability, and latency. If queries about class names fail via vector search, consider combining keyword search. If the content is present in chunks yet fails retrieval, review heading context, chunk size, model, and filters.

## 12. Guiding Principles

When reading Markdown for Spring AI applications, adhere to these principles:

1. Read verbatim using the specified encoding, typically UTF-8.
2. Use a Markdown parser to recognize headings, paragraphs, lists, code blocks, tables, and blockquotes.
3. Maintain heading paths so every chunk understands its topic scope.
4. Preserve lists along with ordering and parent-child relationships.
5. Keep code content, language labels, punctuation, and indentation intact.
6. Split sections and blocks at semantic boundaries, then verify token counts.
7. Merge necessary context into text; store source, block type, and location in metadata.
8. Inspect chunk content before adding to **VectorStore**.
9. Evaluate retrieval using realistic queries, including questions about headings, lists, and code.

Markdown carries the structure of knowledge. When the pipeline preserves headings, inter-item relationships, and intact code snippets, embeddings gain richer context to represent content accurately. Combining **Document**, **EmbeddingModel**, and **VectorStore** in this way makes technical documentation search more accurate while preserving traceability back to source files.
