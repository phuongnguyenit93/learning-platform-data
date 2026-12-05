# Chunking Loses the Relationship Between Headings and Content

A common issue in Retrieval-Augmented Generation (RAG) is that the retriever finds the right passage, yet the answer still lacks that passage's context. A reader of the original document clearly sees that a paragraph belongs under the heading "Revoking Access When an Employee Leaves", whereas the chunk stored in the vector store only contains the sentence "Complete within 4 business hours". At retrieval time, the system may not know which action, subject, or exceptions this deadline applies to.

The root cause usually lies in how extraction and chunking work. The pipeline flattens the entire document into a plain string and then splits it by tokens or characters. The heading may end up in the previous chunk while its body lands in the next chunk. A splitter may preserve the original `Document` metadata, but that does not automatically guarantee the heading appears in every chunk's text or that metadata is included in the embedding input.

To fix this, you need to preserve document structure before chunking, attach the heading path to each chunk, inspect what content is actually embedded, and choose an appropriate retrieval strategy. This lesson guides you through diagnosing from reader to prompt, building section-aware chunking with Spring AI, and testing to catch lost heading–body relationships.

## 1. Symptoms of Lost Heading–Body Relationships

The issue typically manifests in the following ways:

- An answer pulls the right number or rule but attaches it to the wrong subject.
- The retriever finds a passage with the right keywords, yet the chunk does not state which section it belongs to.
- Two sections with similar content get mixed up, such as the account-lock deadline and the audit-log retention period.
- A chunk starts with a pronoun or linking phrase such as "in this case" or "the above content" whose referent sits in the previous chunk.
- Identical sentences in two chapters mean different things, yet their embeddings and metadata look nearly identical.
- The answer cites the right page or file but fails to identify the right section/heading.
- Changing `chunkSize` causes retrieval results to swing sharply because headings fall into different chunks.

Example source document:

```markdown
# Account Lifecycle Management

## Revoking Access When an Employee Leaves

Administrators must disable the account within 4 business hours from the time HR confirms the termination date.

## Audit Log Retention

Audit logs must be retained for at least 12 months after the account is disabled.
```

If the pipeline flattens and then splits, the result may look like:

```text
Chunk 1:
# Account Lifecycle Management
## Revoking Access When an Employee Leaves

Administrators must disable the account within

Chunk 2:
4 business hours from the time HR confirms the termination date.
## Audit Log Retention
Audit logs must be retained for at least 12 months...
```

Chunk 2 may contain content from both sections or lose the first section's heading. The query "What is the deadline?" may retrieve Chunk 2 without enough information to know that the 4-hour deadline belongs to access revocation.

## 2. Why Does Chunking Lose Structure?

### 2.1. Flattening the Document Too Early

Some readers extract continuous text from PDF, DOCX, or HTML. When headings, paragraphs, tables, and captions are concatenated into one string, structural boundaries can become blurred. Afterward, `TokenTextSplitter` sees only a sequence of tokens and delimiters; it does not know that a level-2 heading opens a new content scope.

### 2.2. The Heading Ends Up in the Previous Chunk

The splitter divides by token count. If a heading sits near the end of a chunk, its description may begin in the next chunk. Overlap may copy some trailing tokens, but it does not guarantee that the heading appears in every child chunk of a long section.

### 2.3. The Heading Is Stored Only in Metadata

A reader may extract headings into metadata. The splitter preserves the original metadata and copies it onto child chunks, but if the embedding step uses only text content, the heading in metadata is not necessarily included in the vector. At retrieval time, metadata can help filter or display, yet the embedding still reflects only the body.

### 2.4. Metadata Is Dropped in a Subsequent Transformer

A custom transformer that creates `new Document(text)` without copying metadata drops `sourceId`, heading path, page number, or section ID. Once chunks are written to the vector store, recovering the source structure becomes difficult.

### 2.5. Heading and Body Are Stored as Two Separate Documents

If a reader produces one `Document` containing only the heading and another `Document` containing only the body, retrieval may return only the body. The link between the two documents must be represented via `parentId`, `sectionId`, or `headingPath`, and then used during retrieval/context assembly.

## 3. Inspecting the Pipeline at Every Boundary

Do not start by immediately increasing `chunkSize` or `chunkOverlap`. Identify which step loses the relationship:

```mermaid
flowchart TD
    A[Original file] --> B[Reader output]
    B --> C{Are heading and body still in the same section?}
    C -->|No| D[Fix parser / reader]
    C -->|Yes| E[Splitter output]
    E --> F{Does each chunk have heading context?}
    F -->|No| G[Section-aware split / enrich metadata]
    F -->|Yes| H[Embedding input]
    H --> I{Is the heading embedded or filterable?}
    I -->|No| J[Add heading to text or content formatter]
    I -->|Yes| K[Vector index]
    K --> L[Retrieved Documents]
    L --> M{Does context prompt keep heading path?}
    M -->|No| N[Context assembly / parent lookup]
    M -->|Yes| O[Evaluate answer and citations]
```

Collect snapshots at four points:

1. Reader output: section structure, headings, and body after extraction.
2. Splitter output: text, metadata, source locator, and order of each chunk.
3. Embedding/index input: exactly which text is embedded and which metadata is stored.
4. Retrieved context: which chunks actually enter the prompt, along with which headings and locators.

If the reader output already lost the heading, fixing the splitter will not restore the original structure. If the reader preserved the heading but the splitter dropped it from chunks, fix chunking. If chunk metadata contains the heading yet the prompt does not surface it, fix context assembly.

## 4. The Splitting Unit Should Be Section First, Tokens Second

A safe strategy is to split the document into meaningful sections first, and only then split long sections into chunks by tokens:

1. Parse the heading hierarchy and determine the body scope of each heading.
2. Attach `sourceId`, `sourceVersion`, `sectionId`, `headingPath`, and locator to the section.
3. Keep heading context in the section's content or metadata.
4. Split only the body within that section's scope.
5. Copy section metadata onto every child chunk.
6. Verify that chunk text and embedding input have enough context to stand on their own.

For example, a section:

```text
headingPath = "Account Lifecycle Management > Revoking Access When an Employee Leaves"
body = "Administrators must disable the account within 4 business hours..."
```

When the section is split into three chunks, all three chunks carry the same `headingPath` and `sectionId`. If each chunk is embedded independently, include the heading path in the embedding text or use a metadata-aware content formatter so the embedding captures that context.

## 5. Choosing a Reader That Preserves Source Structure

Not all file types share the same structure:

| Source | Structure to Preserve | Suitable Reading Approach |
|---|---|---|
| Markdown | Heading hierarchy, paragraphs, lists, code blocks, tables | `MarkdownDocumentReader` or an AST-based Markdown parser |
| HTML | DOM headings, article sections, tables, anchors | `JsoupDocumentReader` with suitable selectors/grouping or a custom DOM parser |
| PDF with text layer | Pages, headings, paragraphs, tables, captions | PDF reader; add a layout/heading parser if needed |
| DOCX | Heading styles, paragraphs, tables, lists | Tika or a DOCX parser capable of preserving styles/outline |
| JSON | Record boundaries, nested objects, field paths | `JsonReader` with keys/JSON Pointer and a metadata generator |
| Code repository | Files, classes, methods, symbols, line ranges | Language-specific parser or AST/symbol index |

Spring AI ETL uses `DocumentReader`, `DocumentTransformer`, and `DocumentWriter`. `MarkdownDocumentReader` can create `Document` instances per paragraph and place headings in metadata; `JsoupDocumentReader` supports selector configuration and `groupByElement`; `TokenTextSplitter` is a transformer that splits text by tokens. Inspect the exact metadata produced by the reader in the version you use, then normalize it into an internal schema such as `headingPath` rather than relying on key names outside your application's control.

Example with Markdown:

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.reader.markdown.MarkdownDocumentReader;
import org.springframework.ai.reader.markdown.config.MarkdownDocumentReaderConfig;
import org.springframework.core.io.Resource;

MarkdownDocumentReaderConfig config = MarkdownDocumentReaderConfig.builder()
    .withHorizontalRuleCreateDocument(true)
    .withIncludeCodeBlock(true)
    .withIncludeBlockquote(true)
    .withAdditionalMetadata("sourceId", "account-lifecycle-handbook")
    .build();

MarkdownDocumentReader reader = new MarkdownDocumentReader(resource, config);
List<Document> extracted = reader.read();
```

This snippet illustrates reader configuration; depending on the release, configuration classes live in the corresponding Markdown reader package. After reading, inspect actual metadata to map headings into `headingPath`. If the reader creates documents per paragraph, group consecutive paragraphs sharing the same heading into a single section before token splitting.

## 6. Standardizing Heading Metadata

Define a stable metadata schema for all chunks:

| Key | Meaning | Example |
|---|---|---|
| `sourceId` | Stable source identifier | `account-lifecycle-handbook` |
| `sourceVersion` | Source content version | `2026-10` |
| `documentTitle` | Document title | `Account Lifecycle Management` |
| `headingPath` | Full heading path | `Account Lifecycle Management > Revoking Access...` |
| `headingLevel` | Level of the leaf heading | `2` |
| `sectionId` | Stable section ID within version | `sec-offboarding-revoke` |
| `parentSectionId` | Parent section if any | `sec-account-lifecycle` |
| `chunkIndex` | Chunk order within section | `1` |
| `pageStart`, `pageEnd` | Page range in source | `12`, `13` |
| `lineStart`, `lineEnd` | Line range if text/code | `80`, `117` |

Do not use `headingPath` as a unique ID. Two documents can share the same title; a single document can rename headings across versions. Use `sourceId + sourceVersion + sectionId + chunkIndex` or a deterministic generated ID to identify chunks.

Example internal model:

```java
import java.util.List;

public record Section(
    String sourceId,
    String sourceVersion,
    String documentTitle,
    String sectionId,
    String parentSectionId,
    List<String> headingPath,
    int headingLevel,
    String body,
    Integer pageStart,
    Integer pageEnd
) {}
```

`Section` is an application model, not a Spring AI type. `headingPath` keeps the full hierarchy, e.g., `Policy > Accounts > Revoking Access`. Storing only the leaf heading may be insufficient if multiple chapters have identically named subsections such as "Exceptions" or "Responsibilities".

## 7. Building Documents per Section Before Token Splitting

Create a `Document` for each section with the heading path in metadata and optionally add a prefix to the text. The prefix helps embeddings capture the relationship; metadata helps filters, citations, and context assembly preserve locators.

```java
import java.util.HashMap;
import java.util.Map;

import org.springframework.ai.document.Document;

static Document toSectionDocument(Section section) {
    String headingPath = String.join(" > ", section.headingPath());
    String content = "Section: " + headingPath + "\n\n" + section.body();

    Map<String, Object> metadata = new HashMap<>();
    metadata.put("sourceId", section.sourceId());
    metadata.put("sourceVersion", section.sourceVersion());
    metadata.put("documentTitle", section.documentTitle());
    metadata.put("sectionId", section.sectionId());
    if (section.parentSectionId() != null) {
        metadata.put("parentSectionId", section.parentSectionId());
    }
    metadata.put("headingPath", headingPath);
    metadata.put("headingLevel", section.headingLevel());
    if (section.pageStart() != null) {
        metadata.put("pageStart", section.pageStart());
    }
    if (section.pageEnd() != null) {
        metadata.put("pageEnd", section.pageEnd());
    }

    return new Document(content, metadata);
}
```

Then apply `TokenTextSplitter` to the list of section documents:

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.transformer.splitter.TokenTextSplitter;

TokenTextSplitter splitter = TokenTextSplitter.builder()
    .withChunkSize(700)
    .withChunkOverlap(80)
    .withMinChunkSizeChars(180)
    .withMinChunkLengthToEmbed(20)
    .withMaxNumChunks(10_000)
    .withKeepSeparator(true)
    .build();

List<Document> sectionDocuments = sections.stream()
    .map(MyChunkingPipeline::toSectionDocument)
    .toList();

List<Document> chunks = splitter.apply(sectionDocuments);
```

Spring AI `TokenTextSplitter` preserves metadata from the source `Document` and copies it to the generated chunks. Thus, when the input is already a section, every child chunk retains `headingPath` and `sectionId`. `chunkOverlap` helps preserve sentences near boundaries, but does not replace section metadata.

If a section is long enough that the second chunk no longer contains the heading prefix in its text, metadata still maintains the link. If the embedding model only reads `Document` text, consider a post-split enrichment step to prepend the heading prefix to each chunk's text, or configure a content formatter to include required metadata in the embedding input.

`TokenTextSplitter` does not automatically generate `chunkIndex` per application schema. You can number chunks after splitting, per section, using `Document.mutate()` to preserve IDs and remaining attributes:

```java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

import org.springframework.ai.document.Document;

Map<String, Integer> nextIndexBySection = new HashMap<>();
List<Document> indexedChunks = new ArrayList<>(chunks.size());

for (Document chunk : chunks) {
    Map<String, Object> sourceMetadata = chunk.getMetadata();
    String sourceId = (String) sourceMetadata.get("sourceId");
    String sourceVersion = (String) sourceMetadata.get("sourceVersion");
    String sectionId = (String) sourceMetadata.get("sectionId");
    if (sourceId == null || sourceVersion == null || sectionId == null) {
        throw new IllegalStateException("Chunk has incomplete source identity");
    }

    String sectionKey = sourceId + "|" + sourceVersion + "|" + sectionId;
    int chunkIndex = nextIndexBySection.merge(sectionKey, 1, Integer::sum) - 1;
    Map<String, Object> metadata = new HashMap<>(sourceMetadata);
    metadata.put("chunkIndex", chunkIndex);

    indexedChunks.add(chunk.mutate().metadata(metadata).build());
}
```

This snippet uses a composite key so numbering does not collide between sections with identical IDs across different sources or versions.

If headings must appear in the text of every embedded chunk, you can add the prefix after splitting. Reserve token budget for the prefix beforehand and re-check chunk limits with the same tokenizer:

```java
import java.util.function.ToIntFunction;

import org.springframework.ai.document.Document;

static Document ensureHeadingPrefix(
        Document chunk,
        int maxChunkTokens,
        ToIntFunction<String> tokenCounter) {

    String headingPath = (String) chunk.getMetadata().get("headingPath");
    if (headingPath == null || headingPath.isBlank()) {
        throw new IllegalStateException("Missing headingPath");
    }

    String prefix = "Section: " + headingPath + "\n\n";
    String text = chunk.getText();
    if (text == null) {
        throw new IllegalArgumentException("Chunk has no text content");
    }
    String enriched = text.startsWith(prefix) ? text : prefix + text;
    if (tokenCounter.applyAsInt(enriched) > maxChunkTokens) {
        throw new IllegalArgumentException("Heading prefix exceeds chunk token budget");
    }

    return chunk.mutate().text(enriched).build();
}
```

`ToIntFunction<String>` is a JDK interface; `tokenCounter` must use the same encoding/tokenizer chosen for `TokenTextSplitter`. You can omit the prefix in `toSectionDocument` if you always run post-split enrichment. Do not prepend the prefix in both steps without checking for duplication.

## 8. Distinguishing Retained Metadata from Actually Embedded Content

This is a point requiring close inspection. A `Document` has text and metadata. A splitter may copy metadata onto chunks, but the embedding model typically receives content formatted according to pipeline configuration. Never assume metadata is always automatically concatenated into embedding text.

For example, the following chunk has good metadata:

```json
{
  "text": "Administrators must disable the account within 4 business hours.",
  "metadata": {
    "headingPath": "Account Lifecycle Management > Revoking Access When an Employee Leaves",
    "sourceId": "account-lifecycle-handbook",
    "sectionId": "sec-offboarding-revoke"
  }
}
```

If embedding uses only `text`, the vector does not necessarily reflect the heading path. There are two options:

1. **Heading in text:** prepend the heading prefix to content before embedding. This lets the heading participate in the semantic representation and makes debugging easy.
2. **Heading in metadata:** retain metadata for filtering, display, and context assembly; if embeddings need metadata, configure a content formatter or build a dedicated embedding text.

In many systems, combining both works best: text carries a concise heading, while metadata carries the full hierarchy and locators. Avoid repeating the entire document or overly long multi-level headings in every chunk, as that increases tokens, embedding cost, and noise.

## 9. Never Split Across Section Boundaries

The token splitter should receive each section separately. Feeding an entire flattened document as one `Document` allows chunks to cross the boundary between two headings. Such a chunk can mix the contents of two policies.

Apply these rules:

- Do not merge bodies of two different sections just to fill `chunkSize`.
- A short section can form a small chunk; do not merge it with another section if doing so alters meaning.
- If a section is too long, split it into child chunks while keeping the same `sectionId` and `headingPath`.
- If a table belongs to a section, attach the section's heading path to the table's metadata and content.
- If a code block or table exceeds the limit, split by logical rows/blocks and keep the associated caption/heading.
- If a heading has no body, retain it structurally or skip it per policy; do not create empty chunks for embedding.

Example of grouping sections before splitting:

```text
Section A: Access Grant Policy
  - paragraph 1
  - paragraph 2
  - table 1

Section B: Access Revocation Policy
  - paragraph 1
  - paragraph 2

Section C: Audit Log Retention
  - paragraph 1
```

Each section is split independently. This preserves logical boundaries and turns `sectionId` into a link key from child chunks back to the parent section.

## 10. Using Parent-Child Chunking When Broad Context Is Needed

For deeply structured documents or long sections, you can store two levels:

- **Parent:** the entire section or a paragraph group with sufficient context.
- **Child:** smaller chunks embedded and retrieved accurately.

When a query retrieves a child, the application fetches the parent or a neighboring window to add context before calling the LLM.

```mermaid
flowchart TD
    A[Source document] --> B[Parse heading hierarchy]
    B --> C[Parent sections]
    C --> D[Child chunks]
    D --> E[Embedding and vector index]
    F[User query] --> E
    E --> G[Top child chunks]
    G --> H[Resolve parentSectionId]
    H --> I[Load parent / sibling context]
    I --> J[Deduplicate and enforce token limit]
    J --> K[LLM context]
```

Example child metadata:

```json
{
  "chunkId": "sec-offboarding-revoke-c02",
  "parentSectionId": "sec-offboarding-revoke",
  "headingPath": "Account Lifecycle Management > Revoking Access When an Employee Leaves",
  "chunkIndex": 2,
  "sourceId": "account-lifecycle-handbook",
  "sourceVersion": "2026-10"
}
```

Parent-child retrieval allows precise lookup via children and context expansion via parents. You should not always put the entire parent into the prompt if a section spans dozens of pages. You can fetch a parent summary, neighboring child chunks, or a paragraph window around the matched chunk, capped by the token budget.

## 11. Overlap Does Not Fix Every Heading Issue

Overlap copies a number of tokens from the end of one chunk to the start of the next. It helps when a sentence or idea is cut across a boundary. However:

- If the heading is far from the body in a long section, overlap may not carry the heading into later chunks.
- Overlap cannot distinguish level-1, level-2, or level-3 headings.
- Overlap can copy an unrelated heading if chunks already crossed a section boundary.
- Overlap increases the number of tokens stored and embedded repeatedly.

Use overlap as a boundary-smoothing technique, while preserving heading paths via structure and metadata. Increasing overlap heavily to compensate for lost headings usually increases cost without guaranteeing correct semantics.

## 12. Metadata and Content Formatters During Embedding

If you want metadata to participate in embedding text, explicitly configure the `Document` content formatter. Spring AI supports metadata/content formatting to select which metadata is included in content by mode. Do not include all metadata in embeddings by default: `sourceId`, ACLs, tenant IDs, timestamps, or technical locators rarely help semantic similarity and can add noise.

An embedding template might look like:

```text
Document: {documentTitle}
Section: {headingPath}
Content:
{body}
```

Where:

- `documentTitle` and `headingPath` can be included in the embedding.
- `body` is the section/chunk content.
- `tenantId`, `ownerId`, and `aclGroupId` must be used for authorization/filtering, not necessarily included in embeddings.
- `sourceId`, `sourceVersion`, `pageStart`, and `sectionId` mainly serve locators, deduplication, and citations.

Keep semantic content separate from security metadata. Do not let metadata inclusion in embeddings leak tenant identifiers or unnecessary internal details.

## 13. Preserving Relationships with Tables, Figures, and Code Blocks

Headings often scope multiple block types, not just paragraphs. Common issues:

### Tables Separated from Captions or Headings

If a table has columns "Role", "Permission", and "Approval" while its caption sits in the previous chunk, results may not reveal whether the table describes production or staging permissions. Attach the heading path and caption to the metadata/text of each table chunk. If splitting a table, repeat the header row in each child chunk.

### Figures Separated from Captions

Keep `figureId`, caption, section ID, and page locator. If the image caption carries the primary meaning, include the caption in the embedded text chunk. If using multimodal embeddings, retain the reference to the image asset and its corresponding access policy.

### Code Blocks Separated from Descriptions

A code snippet can lose its meaning without the title "Redis Timeout Configuration". Attach heading path, caption, and programming language to metadata; you can add a prefix like `Section: ... | Language: Java` to the embedding text. Do not split mid-token/mid-line in a way that breaks syntax if you can split by method, class, or logical block.

## 14. Validating Chunks Before Writing to the Vector Store

Add validation after splitting, before embedding/indexing. A validator can check:

- Every chunk has `sourceId`, `sourceVersion`, `sectionId`, and `headingPath` when the source has headings.
- `headingPath` is non-empty and not a placeholder value like `null` or `unknown`.
- `chunkIndex` is unique within a section version.
- `pageStart/pageEnd` or `lineStart/lineEnd` are valid if the source supports locators.
- The chunk does not contain content from the next section outside policy.
- Chunk text has a heading prefix or the formatter will add the heading before embedding.
- Security metadata is copied to every child chunk.
- No chunks are empty or too short after trimming.

Example simple validator:

```java
import java.util.Map;

import org.springframework.ai.document.Document;

static void validateSectionChunk(Document chunk) {
    Map<String, Object> metadata = chunk.getMetadata();

    requireText(metadata, "sourceId");
    requireText(metadata, "sourceVersion");
    requireText(metadata, "sectionId");
    requireText(metadata, "headingPath");

    Object index = metadata.get("chunkIndex");
    if (!(index instanceof Number number) || number.intValue() < 0) {
        throw new IllegalArgumentException("Invalid chunkIndex");
    }

    if (chunk.getText() == null || chunk.getText().isBlank()) {
        throw new IllegalArgumentException("Chunk text is empty");
    }
}

private static void requireText(Map<String, Object> metadata, String key) {
    Object value = metadata.get(key);
    if (!(value instanceof String text) || text.isBlank()) {
        throw new IllegalArgumentException("Missing metadata: " + key);
    }
}
```

This is an illustrative application validator. For documents without headings such as emails or logs, use a different schema or mark `structureType=FLAT_TEXT`; do not invent fake headings just to pass the validator.

## 15. Testing Heading Context with Fixtures

Create a small fixture with distinct headings and bodies containing unique markers:

```markdown
# Account Lifecycle Management

## Revoking Access When an Employee Leaves

OFFBOARDING_MARKER: Disable the account within 4 hours.

## Audit Log Retention

AUDIT_MARKER: Retain logs for at least 12 months.

## Account Recovery

RESTORE_MARKER: Restore only after manager approval.
```

After parsing and splitting, verify that every chunk with a corresponding marker retains the right `headingPath`:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.ai.document.Document;

@Test
void everyChunkRetainsItsSectionHeading() {
    List<Document> chunks = chunkingPipeline.ingestFixture("heading-boundaries.md");

    Document offboarding = chunks.stream()
        .filter(doc -> doc.getText().contains("OFFBOARDING_MARKER"))
        .findFirst()
        .orElseThrow();

    assertThat(offboarding.getMetadata().get("headingPath"))
        .isEqualTo("Account Lifecycle Management > Revoking Access When an Employee Leaves");
    assertThat(offboarding.getText()).contains("4 hours");

    Document audit = chunks.stream()
        .filter(doc -> doc.getText().contains("AUDIT_MARKER"))
        .findFirst()
        .orElseThrow();

    assertThat(audit.getMetadata().get("headingPath"))
        .isEqualTo("Account Lifecycle Management > Audit Log Retention");
}
```

Extend tests to long sections that produce multiple chunks. Do not inspect only the first chunk; confirm the second and third chunks still retain the same `sectionId` and `headingPath`, even when the heading prefix no longer appears in the text after token splitting.

## 16. Testing Actual Embedding Input

A subtle bug is having valid metadata while the embedding input omits the heading. You can wrap `EmbeddingModel` in tests with a spy/fake to capture the text actually sent:

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;

@Test
void embeddingInputContainsHeadingContext() {
    RecordingEmbeddingModel recordingModel = new RecordingEmbeddingModel();
    embeddingPipeline.embed(chunks, recordingModel);

    assertThat(recordingModel.inputs())
        .anySatisfy(text -> {
            assertThat(text).contains("Revoking Access When an Employee Leaves");
            assertThat(text).contains("OFFBOARDING_MARKER");
        });
}
```

`RecordingEmbeddingModel` is a test fake. This test must observe the exact formatter/embedding path used in production. If metadata is turned into a prefix in a separate step, test the post-formatter output rather than checking only `Document.getMetadata()`.

## 17. Evaluating Retrieval by Heading and Section

After fixing chunking, rerun a query set containing heading-dependent questions:

| Query | Expected Section | Error to Catch |
|---|---|---|
| "What is the deadline to disable an account after leaving?" | Revoking Access When an Employee Leaves | Pulling the audit log retention period instead |
| "How long must logs be retained?" | Audit Log Retention | Pulling the offboarding processing deadline instead |
| "Who is allowed to recover an account?" | Account Recovery | Pulling the revocation passage due to the keyword "account" |
| "Where are exceptions for production access?" | Exceptions section under production access | Pulling an "Exceptions" section from a different system |

Measure these metrics:

- Heading/section metadata coverage: proportion of chunks with a valid heading path.
- Heading-context coverage in embedding input: proportion of embedded chunks containing heading context per policy.
- Cross-section contamination rate: proportion of chunks containing content from multiple unrelated sections.
- Section retrieval accuracy: proportion of queries retrieving the right section in top K.
- Parent resolution success: proportion of child chunks resolving to a valid parent.
- Citation locator accuracy: citations pointing to the exact section/page/passage.

Compare P@K/Recall@K before and after chunking changes on the same query set and qrels. If chunk IDs change due to re-chunking, map qrels to stable section/document identifiers or re-label the new chunks; do not compare old IDs directly against new IDs.

## 18. When to Use Heading Paths, Parent Summaries, or Sibling Context

| Enrichment Option | When Appropriate | Cost/Trade-off |
|---|---|---|
| Heading path in text | Short sections or when semantic embeddings need topic awareness | Adds a small number of tokens per chunk |
| Heading path in metadata | Needed for filtering, display, grouping, and citations | Not automatically embedded unless formatter uses it |
| Parent summary | Long sections where context spans multiple chunks | Requires generating/updating summaries; may lose detail |
| Parent section retrieval | Questions requiring multiple paragraphs in the same section | Can significantly increase context tokens |
| Sibling chunk expansion | Answers needing preceding/following sentences or split tables | Requires dedup, window limits, and avoiding irrelevant content |

You can combine them: retrieve precise child chunks, take the heading path and one or two sibling chunks, and add a parent summary. Choose quantities based on token budget and query type. Do not put the entire parent document into the prompt by default.

## 19. Document Updates and Synchronizing Chunk Hierarchies

When a document changes, heading paths, section IDs, and chunk boundaries may change. Manage versions carefully:

1. Each source has a `sourceVersion` or content hash.
2. Chunk IDs are tied to source version and section identity.
3. When a section's content changes, regenerate child chunks and embeddings for that section.
4. When a heading changes while the body stays the same, update heading metadata and the embedding prefix if headings are embedded.
5. Delete or mark inactive chunks/parents of the old version according to the index update workflow.
6. Never let a child chunk of the new version point to a parent from the old version.
7. Maintain source locator mappings so citations do not point to the wrong heading after document edits.

If you have stable section IDs from a parser/authoring system, you can preserve identity across minor edits. Otherwise, derive IDs from content/heading fingerprints and accept creating new sections when structure changes substantially. Never use heading text alone as an ID because headings can collide.

## 20. Common Issues and How to Handle Them

| Symptom | Possible Cause | Remediation |
|---|---|---|
| Chunk body lacks heading | Flattened before token splitting | Parse heading hierarchy before splitting |
| Metadata has heading, search still confuses sections | Heading absent from embedding input | Add heading prefix or selective formatter |
| Second chunk onward loses heading in text | Prefix only at section start; overlap insufficient | Keep `headingPath` metadata on all chunks and prepend prefix post-split if needed |
| Metadata disappears after transformer | New `Document` created without copying metadata | Copy metadata or use `mutate()`/proper adapter API |
| Chunk mixes two sections | Split whole document instead of per section | Never split across section boundaries |
| Table loses meaning | Caption/header row split from table | Attach caption/heading and repeat header row when splitting tables |
| Retrieval matches keywords but wrong section | Two sections share similar wording | Heading-aware embeddings, section filters, and reranker |
| Citation points to wrong heading | Kept only source file, lost section locator | Store `sectionId`, `headingPath`, and page/line locators |
| Parent-child lookup fetches wrong version | Parent ID lacks `sourceVersion` | Version parents and children together |
| Chunk exceeds limit after adding heading | Prefix appended post-split without token check | Budget tokens for heading + body and revalidate chunk size |
| Large overlap bloats index | Used overlap to compensate for missing structure | Preserve structure; pick small boundary overlap and measure cost |

## 21. Troubleshooting Workflow

1. Pick a confusing query and locate the right section in the source file.
2. Inspect the reader output; verify headings, paragraphs, tables, and locators are intact.
3. Check section grouping prior to token splitting.
4. Print the text and metadata of all chunks in the relevant section, in order.
5. Check which chunks carry the heading path and which contain only body text.
6. Capture the exact text sent into `EmbeddingModel` or its formatter.
7. Verify the vector store persists `headingPath`, `sectionId`, `sourceVersion`, and ACL metadata.
8. Run the query directly against the retriever, inspect top K, and group results by section.
9. Inspect the final context sent to the LLM; confirm heading/parent/sibling context is intact.
10. Fix the exact step that dropped structure, then re-index affected sections.
11. Run regression tests and retrieval evaluations on the same query set.
12. Monitor heading coverage, section accuracy, locator accuracy, and token cost post-deployment.

## 22. Prevention Checklist

- [ ] Reader preserves heading hierarchy or a parser step builds explicit sections.
- [ ] Structure is never flattened before establishing section boundaries.
- [ ] Each section has a stable `sectionId` and `headingPath` within its source version.
- [ ] Token splitting runs independently within each section.
- [ ] All child chunks retain `sourceId`, `sourceVersion`, `sectionId`, and heading metadata.
- [ ] Heading path is included in embedding text or formatter when semantic search relies on it.
- [ ] Security metadata and source locators are copied through every transformer.
- [ ] Tables, figures, captions, and code blocks retain their association with headings.
- [ ] Parent-child mappings share the same source version and have lookup tests.
- [ ] Chunk validation catches missing heading/section metadata.
- [ ] Tests confirm embedding inputs actually include heading context.
- [ ] Query set includes confusing questions across similar sections.
- [ ] Qrels are updated whenever chunk IDs change.
- [ ] Re-indexing and invalidation handle both parents and children of old versions.

Chunking that loses the relationship between headings and content usually stems from flattening document structure before the splitter runs. `TokenTextSplitter` optimizes chunk sizes by tokens and can preserve input `Document` metadata, yet it does not replace a parser that understands heading hierarchy. Build sections first, attach `headingPath`/`sectionId` to each section, split tokens within section boundaries, and verify that headings appear in either embedding inputs or metadata used during context assembly. When broader context is needed, parent-child retrieval and sibling expansion can supply surrounding information while respecting token limits. Testing reader, splitter, embedding input, retrieval, and citations against the same fixture catches errors at the exact step where the relationship is lost.

## References

- [Spring AI 2.1.0 — ETL Pipeline and Document Transformers](https://docs.spring.io/spring-ai/reference/api/etl-pipeline.html)
- [Spring AI 2.1.0 — Markdown Document Reader](https://docs.spring.io/spring-ai/reference/api/etl-pipeline.html#_markdown)
- [Spring AI 2.1.0 — TokenTextSplitter](https://docs.spring.io/spring-ai/reference/api/etl-pipeline.html#_tokentextsplitter)
- [Spring AI API — Document](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/document/Document.html)
