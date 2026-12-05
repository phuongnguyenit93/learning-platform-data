# Preserving Sentence, Paragraph, Heading, Table, and Code Block Boundaries

In a RAG system, documents are typically split into smaller segments (chunks) before generating embeddings and storing them in a vector store. How you split directly determines whether the system can find the right evidence. If a sentence is cut mid-thought, a heading is detached from its body, a table row loses its column names, or a code block is split inside an expression, the retrieved passage can lose its meaning even though vector search works normally.

A good chunking strategy must recognize the structure of the document type being processed. For ordinary prose, sentence and paragraph boundaries are usually suitable split points. For documents with headings, preserve the relationship between headings and subsections. For tables, keep column headers and units of measurement alongside row data. For source code, respect syntactic boundaries such as classes, methods, and code blocks.

In a Spring AI RAG application, `Document`s produced by reading and normalizing steps can be split into smaller `Document`s before writing to a `VectorStore`. Token-based splitters help control size, but preserving semantics requires a structure-recognition step before applying token limits.

## Learning Objectives

After this lesson, you will be able to:

- Explain why structural boundaries affect retrieval quality.
- Split text by sentences and paragraphs without losing meaning.
- Preserve headings and hierarchical paths in generated chunks.
- Split tables while keeping column headers, rows, and units of measurement intact.
- Split code blocks along syntactic boundaries rather than cutting arbitrarily by character count.
- Combine structure-aware strategies with token limits in a Spring AI pipeline.
- Validate chunk quality before generating embeddings and indexing.

## Why Must Structural Boundaries Be Preserved?

Embeddings represent a segment's content as a vector. If the input segment lacks context, the resulting vector also reflects incomplete semantics. When a user asks a question, the system may find a segment with words close to the query that nevertheless lacks the conditions needed to answer.

For example, suppose a document contains the sentence:

> Refund requests over 5,000,000 VND require department head approval before being forwarded to the finance department.

If the chunker cuts it into two parts:

- "Refund requests over 5,000,000 VND require department head"
- "approval before being forwarded to the finance department."

The second segment no longer has the subject or value threshold. The first segment does not clearly state the required action. A query about who approves refunds might hit one of the two segments without providing sufficient evidence.

Other structures suffer from similar problems:

- A heading such as "Exceptions" gets separated from the paragraph describing the exception cases.
- A table row contains the value "30" but loses the column "Processing Days" and the unit "days."
- A line of code calling a validate method gets separated from its method declaration or preceding guard condition.
- A list item starting with "Except in the following case" gets separated from the lead-in sentence explaining the general rule.

Structural boundaries ensure every chunk carries enough information to be searched and understood relatively independently. The goal is not to keep the entire document inside every chunk, but to preserve the relationships required for accurate interpretation.

## Structure-Aware Chunking Workflow

Instead of immediately slicing text into fixed-length segments, break the process into steps:

1. **Read and detect structure:** identify headings, paragraphs, sentences, lists, tables, code blocks, captions/notes, and document positions.
2. **Form content units:** group tightly coupled parts into meaningful units, such as sentences within a paragraph, a heading with its opening text, or data rows with their table header.
3. **Add context:** attach heading paths, table captions, file names, or other details needed for the unit to be understood independently.
4. **Pack into chunks:** combine adjacent same-topic units until reaching the target size.
5. **Handle oversized units:** if a unit exceeds the token limit, split it further according to rules specific to that content type.
6. **Attach metadata and validate:** record source, position, structure type, and relationship to the original document; verify no critical content was dropped.

~~~mermaid
flowchart TD
    A["Source document"] --> B["Read and analyze structure"]
    B --> C["Detect sentences, paragraphs, headings, tables, code"]
    C --> D["Form meaningful content units"]
    D --> E["Add context and metadata"]
    E --> F{"Within token limit?"}
    F -->|Yes| G["Pack into Document chunk"]
    F -->|No| H["Split further by content-type rules"]
    H --> E
    G --> I["Validate boundaries and content"]
    I --> J["Embedding and VectorStore"]
~~~

This is a general organizational approach. Some documents may use specialized parsers to extract structure; simpler documents can use sentence and paragraph splitters. Regardless of tooling, preserve the link between each chunk and its original location to support citations, updates, and deletions.

## Preserving Sentence and Paragraph Boundaries

### Prefer Sentence Endings

For prose, sentence boundaries are usually sensible split points. Never cut mid-sentence solely because you hit a target character count. If multiple sentences explain one idea together, keep them in the same chunk to preserve cause, condition, and outcome relationships.

Source example:

~~~text
Customers may request a refund within 30 days of the transaction date.
The request must include the order ID and refund reason.
If the requested amount exceeds the prescribed threshold, the department head must approve it.
~~~

The three sentences above describe the same workflow. Keep them in one chunk if size permits. If you must split, split at sentence boundaries and repeat a portion of needed context, such as the workflow name or section heading.

### Detect Sentence Endings Accurately

Not every period ends a sentence. Periods can appear in:

- Abbreviations such as "TP.HCM", "Dr.", or "etc."
- Decimal numbers such as "3.5" or version strings like "1.2.0".
- Web addresses, domain names, file paths, or identifiers.
- Source code, string literals, and expressions.

Therefore, sentence splitters should match the language and document type. For Vietnamese, test abbreviations, date formats, currency amounts, and technical terms. Use a language-aware sentence tokenizer or an NLP library tested on real data. Simple regexes should only be used when input formatting is strictly uniform.

### Keep Closely Related Sentences Together

A sentence may depend on the previous sentence for its subject or condition. Words such as "however," "except," "in this case," "that," and "next step" often signal inter-sentence dependencies.

When splitting, consider:

- Keeping conditional sentences together with outcome sentences when they form one rule.
- Keeping negations and exceptions together with the rule they modify.
- Keeping term definitions close to the first sentence using that term.
- Keeping list lead-in sentences with their list items when omitting the lead-in alters meaning.
- Avoiding merging adjacent paragraphs if they transition to a different topic.

### Paragraphs Are Useful Semantic Units

Paragraphs generally group sentences that develop a single idea. If a paragraph fits within the token limit, keeping the paragraph whole is usually better than splitting individual sentences. If a paragraph is too long, split by sentence groups or subtopics while checking pronouns and cross-sentence references.

For example, one paragraph describes a condition followed by an exception and consequence. Separating the exception from the condition can cause retrieval results to mislead readers into thinking the rule applies unconditionally. When forced to split, prepend a heading or brief context sentence to each chunk to clarify scope.

### Lists and Procedural Steps

Lists usually have a lead-in sentence and sub-items. The lead-in may specify the audience or scope applying to all items. Do not store each bullet point as an independent chunk if the item only makes sense alongside the lead-in.

For numbered lists describing a workflow, keep a group of consecutive steps in the same chunk. If a workflow is long, split by step groups while retaining the workflow title, entry conditions, and links between prior and subsequent steps. For multi-level lists, retain parent levels so sub-items do not lose scope.

## Preserving Headings and Hierarchical Structure

Headings indicate the topic and scope of the content beneath them. In long documents, a passage often makes sense only within its heading hierarchy from chapter down to subsection.

Example:

~~~text
3. Refund Workflow
  3.1 Applicability Conditions
    3.1.1 Valid Transactions
    3.1.2 Exception Cases
  3.2 Approval Flow
~~~

A chunk containing "Does not apply to previously refunded transactions" needs to know it sits under "Exception Cases" within "Applicability Conditions." Storing only that sentence leaves the vector lacking context and makes it hard for readers to tell which rule the exception modifies.

### Prepend Heading Paths to Every Chunk

A common technique is maintaining the active heading path while traversing the document. When creating a chunk, prepend this path to the start of the embedded text:

~~~text
Document: Refund Workflow
Path: 3. Refund Workflow > 3.1 Applicability Conditions > 3.1.2 Exception Cases

Does not apply to previously refunded transactions.
~~~

The path provides context when the passage is retrieved on its own. You can store the same information in metadata to generate citations or display breadcrumbs to users.

### Do Not Create Heading-Only Chunks

A standalone heading like "3.2 Approval Flow" rarely carries enough information for embedding and retrieval. Merge the heading with its opening content or use it as context for child chunks. If a section is very long, repeat the heading path inside each chunk rather than isolating the heading into a separate record.

### Preserve Parent Heading Scope

If a level-2 heading sets a shared scope for several level-3 headings, each child chunk should carry the full path or enough of it to convey scope. However, avoid repeating an overly verbose parent heading verbatim across every chunk. Add only concise, search-useful labels.

Suggested metadata for structured content:

| Field | Meaning |
| --- | --- |
| source | Source file or URI |
| page | Page or position in source |
| sectionPath | Hierarchical heading path |
| blockType | Content type: paragraph, list, table, or code |
| chunkIndex | Chunk index within the document |
| parentId | Identifier of parent section or content unit |
| documentVersion | Document version |

Metadata enables filtering, locating, and reconstructing relationships among chunks. If `sectionPath` needs to contribute to semantic search, explicitly include that path in the embedded text; do not assume metadata is automatically vectorized.

## Preserving Table Structure

Tables express relationships between column headers and cell values across each row. When flattening a table to plain text or slicing by character count, a chunk may end up holding values without knowing which columns they belong to.

Example source table:

| Request Amount | Processing Time | Approver |
| --- | --- | --- |
| Under 1,000,000 VND | 2 business days | Team Lead |
| From 1,000,000 to 5,000,000 VND | 3 business days | Department Head |
| Over 5,000,000 VND | 5 business days | Unit Director |

If you simply extract cells into a string like "Over 5,000,000 VND, 5 business days, Unit Director," the system may not know which value represents processing time and which represents the approver.

### Keep Column Headers in Every Table Chunk

When a long table must be split into multiple chunks, each chunk should repeat column headers and necessary notes. Example:

~~~text
Table: Refund Request Processing Times
Columns: Request Amount | Processing Time | Approver
Time unit: business days

Over 5,000,000 VND | 5 business days | Unit Director
~~~

This way, each chunk preserves the meaning of the row. You can store `tableId`, `rowStart`, `rowEnd`, `page`, and `sectionPath` in metadata.

### Never Split a Single Row in Half

A row can contain multiple interdependent cells. If a row is too long, first try expressing the row as field-name/value pairs. For tables with merged cells, multi-level headers, or footnotes, transform the structure so the scope of each value remains unambiguous.

If a single row still exceeds the token limit:

- Split by field groups while repeating the row's identifying key and table title.
- Preserve relationships between fields with clear labels.
- Record row index and original location for verification.
- Never drop notes, conditions, or units applying to the row.

### Wide Tables and Multi-Level Tables

For tables with many columns, do not slice columns arbitrarily. You can serialize each row as key-value records, or split by column groups while keeping the row identifier and group headers. For multi-level headers, each chunk must retain the full relevant column-header path.

Example:

~~~text
Table: Access Permission Matrix
Row: Role = Reviewer
Column group: Documents
Read = Yes
Edit = No
Approve = Conditional
Condition: Applies only to records belonging to assigned teams.
~~~

### Keep Captions and Units

Units such as VND, percent, business days, GB, or quantity can dictate how values are interpreted. A note like "effective from 01/01" or "excluding public holidays" can also alter the meaning of an entire table. Attach notes to the chunks containing the data they govern.

## Preserving Code Block Structure

Source code has explicit syntactic structure. Splitting code by character count can detach a declaration from its method body, cut mid-expression, drop imports, or separate a comment from the code it explains.

Example:

~~~java
public boolean canRefund(Order order) {
    if (order == null || order.isAlreadyRefunded()) {
        return false;
    }

    return order.getTotal().compareTo(refundLimit) <= 0;
}
~~~

A chunk containing only the final `return` statement lacks the preceding guard checks and method name. When a user asks "When does canRefund return false?", the full code snippet or the method body with its signature serves as far better evidence.

### Prioritize Syntactic Boundaries

For source code, a typical splitting priority order is:

1. File or coarse code unit such as class/module.
2. Class, interface, enum, or component.
3. Method, function, or group of related declarations.
4. Logical block inside a method if the method is too long.
5. Individual lines only when no cleaner structural split exists.

You do not always need to keep the entire file whole. The goal is creating chunks small enough for precise retrieval while preserving the context needed to understand expressions.

### Keep Signatures and Essential Context

When a method must be split across multiple chunks, each sub-chunk may need to repeat:

- File name, package path, or module.
- Class and method names.
- Function signature, return type, and parameters.
- Constants or configuration fields referenced in that segment.
- Comments explaining conditions or behavior.

Avoid repeating all imports and the full class into every chunk if they are verbose. Choose concise context sufficient to identify the code's location and meaning.

### Do Not Cut Inside Sensitive Constructs

Avoid cutting inside:

- String literals, multi-line expressions, or comments.
- `if`, `else`, `switch` conditions and their corresponding blocks.
- Loops and their bodies when the interplay is required to understand behavior.
- Annotations and the elements they annotate.
- Nested SQL, JSON, YAML, or configuration blocks.

For very large files, a language-specific parser or AST (Abstract Syntax Tree) can identify classes, methods, and blocks. Without a parser, line and brace boundaries can serve as a fallback, though you must test carefully since syntax varies across languages.

### Tag Language and Code Location

Metadata example:

~~~text
source       = "src/main/java/com/example/RefundService.java"
language     = "java"
symbol       = "RefundService#canRefund"
blockType    = "code"
lineStart    = 42
lineEnd      = 55
sectionPath  = "RefundService > canRefund"
~~~

When embedding, you can prepend a brief description clarifying the code's role:

~~~text
Java file: RefundService.java
Class: RefundService
Method: canRefund(Order order)

public boolean canRefund(Order order) {
    ...
}
~~~

The descriptive prefix helps natural-language queries match the relevant code. Line and symbol metadata support displaying citations or jumping to the exact location in the repository.

## Combining Structural Boundaries With Token Limits

Structural boundaries preserve semantics; token limits keep chunks compatible with the embedding model and system budget. Both requirements must work together.

A practical strategy is **structure-first, token-bounded**:

- Detect structure before splitting.
- Create minimal meaningful units such as paragraphs, sentence groups, table rows, or methods.
- Pack adjacent same-topic units until approaching the target size.
- When a single unit exceeds the limit, apply splitting rules tailored to that content type.
- Measure actual tokens using the tokenizer matching the embedding model.
- Maintain a safety margin rather than pushing chunks right up against the hard limit.

Avoid enforcing one fixed size across all content types. Prose can be packed by paragraph groups; tables must keep headers and rows; code must keep signatures and blocks. Target sizes must be validated against real query sets.

### Apply Overlap Selectively

Overlap is content repeated between two consecutive chunks. In prose, overlapping one sentence or part of a paragraph can preserve continuity at boundaries. However, excessive overlap creates near-duplicate records, raises embedding costs, and can cause retrieval to return redundant evidence.

By structural type:

- **Prose:** repeat one sentence or a short segment if the following sentence depends on the preceding one.
- **Headings:** repeat the heading path in each chunk; usually more effective than repeating body text.
- **Tables:** repeat table titles, column headers, and applicable notes; avoid repeating data rows unnecessarily.
- **Source code:** repeat signatures, class names, or required declarations; avoid duplicating long code blocks.

Overlap is no substitute for proper structural splitting. If a chunk already lost an important condition, adding a few neighboring characters may not restore its meaning.

## Applying This in Spring AI

Spring AI provides `Document`, `DocumentReader`, document transformers, and `VectorStore` abstractions for building ingestion pipelines. `TokenTextSplitter` is a token-based splitting option for controlling size. However, a token splitter does not inherently understand headings, table layouts, or programming-language syntax.

For richly structured documents, the application should parse and form appropriate content units first, then use a token splitter as a size-capping step or fallback. Structural handlers—such as heading detection, table serialization, AST parsing, and chunk packing—are typically custom application logic or dedicated parser libraries.

### Example Pipeline Organization

The following snippet illustrates separating structural processing from token limiting. `StructureAwarePreprocessor` is an application-built or integrated component, not a built-in Spring AI API.

~~~java
List<Document> sourceDocuments = documentReader.read();

// Detect headings, paragraphs, tables, and code blocks;
// produce intermediate Documents with position and block-type metadata.
List<Document> structuralDocuments =
    structureAwarePreprocessor.toDocuments(sourceDocuments);

// Split or cap token size after structure has been preserved.
List<Document> chunks = tokenTextSplitter.split(structuralDocuments);

vectorStore.add(chunks);
~~~

In real implementations, do not let a token splitter arbitrarily chop pre-structured table or code units. Use a dedicated packer to combine small units, and invoke the fallback splitter only when a single unit exceeds the threshold. For tables or code blocks, fallback rules must preserve headers, row identifiers, signatures, or syntactic context.

### Creating Documents and Retaining Metadata

A chunk can be represented as a `Document` carrying source and structural metadata:

~~~java
Document chunk = new Document(
    "Refund workflow > Applicability conditions: " +
    "Requests over 5,000,000 VND require department head approval.",
    Map.of(
        "source", "refund-policy.pdf",
        "sectionPath", "Refund workflow > Applicability conditions",
        "blockType", "paragraph",
        "chunkIndex", 12,
        "page", 4,
        "documentVersion", "2026-01"
    )
);

vectorStore.add(List.of(chunk));
~~~

When generating chunks from tables or source code, update `blockType` and add relevant metadata such as `tableId`, `rowStart`, `rowEnd`, `language`, `symbol`, `lineStart`, and `lineEnd`. Keep only fields useful for filtering, citation, evaluation, or data lifecycle management.

### Role of TokenTextSplitter

The example below illustrates configuring a token-based splitter in Spring AI versions offering the corresponding builder:

~~~java
TokenTextSplitter tokenTextSplitter = TokenTextSplitter.builder()
    .withChunkSize(800)
    .withMinChunkSizeChars(350)
    .withMinChunkLengthToEmbed(5)
    .withMaxNumChunks(10_000)
    .withKeepSeparator(true)
    .build();

List<Document> tokenChunks = tokenTextSplitter.split(documents);
~~~

Verify builder options and packages against your active Spring AI version. The key architectural point is that a token splitter controls text length; it does not replace a structural parser. If applied directly to documents already flattened into plain strings, table boundaries, headings, or code blocks may already be lost before the splitter runs.

## Comprehensive Example: Splitting a Technical Guide

Suppose an operations manual contains:

- The heading "Service Recovery."
- A paragraph describing prerequisites before taking action.
- A table listing error codes and remediation actions.
- A shell command block to check status.
- A warning note not to run the command while the database is syncing.

If you slice the entire document every 1,000 characters, one chunk might end right after "Do not run this command when...", leaving the rest of the warning in the next chunk. The table may be split mid-row, and the shell command may lose its explanatory comments.

A structure-aware approach:

1. Record the heading path `Service Recovery`.
2. Keep the prerequisites paragraph together with the section heading.
3. Convert the error-code table into rows with column names repeated in each chunk.
4. Keep the shell command block intact if it fits; if too long, split by functional command groups while retaining related comments.
5. Attach the warning to the step or command it governs. If the warning applies to the entire workflow, repeat a concise warning label in relevant chunks.
6. Attach source, page, heading, block type, and command location to metadata.

When an operator asks "Which status check command is safe before recovery?", the system can locate both the relevant table and command block. The prompt must receive the command, its purpose description, and the applicable warning. Retrieving the command without the warning can produce dangerous guidance even though search returned a relevant passage.

## Evaluating Chunk Quality

Do not check only chunk counts or average sizes. Verify both structural integrity and retrieval quality.

| Check Group | Question | Failure Signs |
| --- | --- | --- |
| Sentences and paragraphs | Do chunks end at natural boundaries? | Truncated sentences, missing subjects, detached conditions |
| Headings | Do chunks preserve the right section path? | Standalone headings, passages with unclear scope |
| Lists | Do lead-in sentences and sub-items remain linked? | Sub-items missing shared conditions or order |
| Tables | Are headers, rows, units, and notes complete? | Values with unknown columns, missing units |
| Source code | Do chunks retain signatures and necessary logic blocks? | Unreadable code, missing declarations or conditions |
| Metadata | Can chunks trace back to source and original location? | Unable to cite sources or sync updates |
| Retrieval | Do representative queries locate chunks containing evidence? | Low Recall@k, topically similar hits with wrong scope |

Build dedicated test questions for each structure type:

- Questions requiring combining two adjacent sentences.
- Questions about an exception under a subheading.
- Questions requiring matching a cell value in a table row to its column name.
- Questions about a method, parameter, or condition in code.
- Questions whose answers sit on the boundary between two sections.
- Questions with no answer in the document.

For each question, record expected evidence and verify whether that chunk appears in top-k. Use Recall@k, MRR, or nDCG to track retrieval, while manually reviewing select cases to catch structural errors that aggregate metrics cannot explain.

## Common Mistakes and Fixes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Cutting by fixed character count | Cuts mid-sentence or mid-expression | Split by structure first, tokens second |
| Detaching headings from content | Chunks lose topic and scope | Repeat heading path inside chunks |
| Splitting lists line by line | Loses lead-in sentence and shared conditions | Group lead-in sentence with related items |
| Flattening tables into plain text | Loses column and row relationships | Keep headers, units, notes, and row identifiers |
| Slicing code blocks at arbitrary lines | Missing signatures, declarations, or conditions | Use parsers or syntactic boundaries |
| Excessive overlap | Increases duplication and cost | Apply overlap selectively by content type |
| Dropping original location | Unable to cite exact sources | Store page, line, `sectionPath`, and `chunkIndex` |
| Using one rule for all document types | Breaks certain structures | Choose strategy by `blockType` |

## Pre-Indexing Checklist

- [ ] Sentences, paragraphs, headings, lists, tables, and code blocks have been identified.
- [ ] No sentence is cut mid-way or detached from conditions, exceptions, or negations.
- [ ] Every chunk retains sufficient heading path to understand scope.
- [ ] Tables include column headers, rows, units, and required notes.
- [ ] Code blocks preserve signatures, symbol names, and key logical structure.
- [ ] Chunks stay within the embedding model's token limit.
- [ ] Overlap is applied selectively without creating heavy duplicate records.
- [ ] Metadata includes source, version, and original location.
- [ ] Boundary chunks and representative retrieval queries have been verified.
- [ ] Access permissions and sensitive data have been handled before indexing.

## Key Takeaways

Chunking must preserve the structure that gives a document meaning. For prose, prioritize sentence and paragraph boundaries; for hierarchical docs, preserve heading paths; for tables, preserve column headers, rows, units, and captions/notes; for source code, split by classes, methods, and syntactic blocks. When a content unit is too large, split it further using rules tailored to that content type.

In Spring AI, `Document` is the unit carrying text and metadata through the pipeline. Combine a structure-aware preprocessing step with `TokenTextSplitter` to enforce size limits before adding to `VectorStore`. The token splitter controls length, while your parser and application rules preserve semantic boundaries. Evaluate both chunk integrity and retrieval of exact evidence so answers always have sufficient context.
