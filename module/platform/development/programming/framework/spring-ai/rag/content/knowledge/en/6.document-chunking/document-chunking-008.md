# Adding Headings or Section Paths for Self-Contained Meaning

In a Retrieval-Augmented Generation (RAG) application, chunks are commonly created by splitting document content by token limits. This allows embedding and retrieval to operate on small segments, yet it can strip away context that a reader normally gets from document structure. A segment reading only "The retention period is 30 days" is hard to interpret if the section heading "Record retention period after contract termination" sat in the preceding chunk.

To give each chunk sufficient meaning when retrieved independently, the pipeline can prepend the document title, heading path, or section label to each chunk. This technique is often called contextual chunking or heading enrichment. Spring AI represents content using `Document` and metadata, so the application can keep the section path in metadata, prepend partial context to the embedded text, or combine both.

The key design decision is determining which context genuinely helps the model understand the passage, which context is meant only for filtering and citations, and how to avoid repeating excessive boilerplate in the vector store. This lesson shows how to extract heading structure, build section paths, attach headings to chunks, preserve original content, and evaluate retrieval impact.

## 1. Why Do Chunks Need Headings or Section Paths?

When reading a full document, humans rely on many cues to understand a passage: document title, chapter, parent section, subheading, table, or active subject. After splitting a document, those cues can get detached from the body text.

Example structured document:

```text
Employee Handbook
└── 4. Leave Policy
    └── 4.2. Annual Leave
        Full-time employees receive 12 days of leave per year.
        Unused leave days are handled according to company policy.
```

If the splitter keeps only the body text, the chunk becomes:

```text
Full-time employees receive 12 days of leave per year.
Unused leave days are handled according to company policy.
```

This passage still carries facts, yet lacks its topic. A question about leave policy might match it, yet a query about "annual benefits" could also pull it in without clarifying that this specifically covers leave. When generating an answer, the model may miss the applicable group or clause context.

Adding the section path makes the chunk self-describing:

```text
Document: Employee Handbook
Section: 4. Leave Policy > 4.2. Annual Leave

Full-time employees receive 12 days of leave per year.
Unused leave days are handled according to company policy.
```

Headings and section paths can help:

- Supply the topic for sentences or passages that do not explicitly name the concept.
- Distinguish passages with similar wording that belong to different chapters or audiences.
- Improve embeddings when user queries use section names or terms absent from the body text.
- Preserve the link between chunks and document structure for clear source citations.
- Help rerankers and context assemblers understand where evidence sits.

However, adding headings cannot fix badly extracted content or fabricate non-existent evidence. If a heading is detected incorrectly, every chunk inheriting that heading receives misleading context.

## 2. Distinguishing Embedding Text From Traceability Metadata

A Spring AI `Document` holds text content and metadata. The two serve distinct roles.

- **Text** is typically what gets sent to the embedding model and returned on retrieval, depending on the adapter and vector store implementation.
- **Metadata** stores attributes such as document title, section path, page number, version, tenant, and permission groups. Metadata is typically used for filtering, display, or traceability.

Do not assume metadata is automatically concatenated into text before embedding. In many vector store setups, embeddings are computed from document text while metadata is stored separately. If you want section names to influence search vectors, include section names in the embedded text or use an explicitly configured contextual embedding mechanism.

For example, metadata might store:

```text
title = Employee Handbook
section_path = 4. Leave Policy > 4.2. Annual Leave
page_number = 18
```

While the text used for embedding is:

```text
Employee Handbook. Section 4. Leave Policy > 4.2. Annual Leave.
Full-time employees receive 12 days of leave per year.
```

This way, the vector gets extra topical signal while metadata retains typed structural info for filtering and citations. If the system needs to display verbatim excerpts, keep `original_text` in an appropriate data store, or in metadata if size and backend limits permit. Never assume text with a prepended prefix is identical to the original source text.

### 2.1. Three Approaches to Adding Context

| Approach | Data Added | When Appropriate |
|---|---|---|
| Metadata only | `title`, `section_path`, `page_number` | When needed for display, filtering, or citations without altering embeddings |
| Prefix in text | Document title and section path prepended to body | When embeddings need help capturing standalone chunk topic |
| Combined | Prefix in text plus structured metadata | When you need both stronger retrieval and accurate traceability, filtering, and display |

The combined approach is often valuable for knowledge bases with many documents and deep headings. Keep the prefix bounded so headings do not dominate the chunk or inflate embedding costs unnecessarily.

## 3. Building Heading Paths From Source Documents

A section path (or heading breadcrumb) is a string showing where a passage sits in the document hierarchy. Example:

```text
Operations Guide > 3. Deployment > 3.2. Connection Settings > 3.2.1. Timeout
```

To build accurate paths, the reader or structure-parsing step must recognize heading levels and order of appearance. Do not treat every uppercase or short line as a heading, since code lines, table labels, and warning banners can also resemble headings.

### 3.1. Maintaining a Heading Stack

For documents with leveled headings such as Markdown, HTML, or DOCX, use a stack to track current parent headings. When encountering a new heading at `level`, pop any headings at equal or deeper levels, then push the new heading.

Example structure:

```text
# 3. Deployment
## 3.2. Connection Settings
### 3.2.1. Timeout
Content about timeout...
### 3.2.2. Retry
Content about retry...
## 3.3. Health Checks
Health check content...
```

Corresponding paths:

| Content | Section path |
|---|---|
| Content about timeout | `3. Deployment > 3.2. Connection Settings > 3.2.1. Timeout` |
| Content about retry | `3. Deployment > 3.2. Connection Settings > 3.2.2. Retry` |
| Health check content | `3. Deployment > 3.3. Health Checks` |

A code block or table under the current heading can inherit that path. When the next heading at the same level appears, update the path so subsequent passages do not keep carrying the previous section's context.

### 3.2. Example Breadcrumb Algorithm

```java
record Heading(int level, String title) {}

final class HeadingPath {
    private final List<Heading> stack = new ArrayList<>();

    void accept(int level, String title) {
        while (!stack.isEmpty()
                && stack.get(stack.size() - 1).level() >= level) {
            stack.remove(stack.size() - 1);
        }
        stack.add(new Heading(level, title));
    }

    String currentPath() {
        return stack.stream()
            .map(Heading::title)
            .collect(Collectors.joining(" > "));
    }
}
```

This is an illustrative algorithm for sources with explicit heading levels. The reader must translate the source format's structure into heading events carrying `level` and `title`. For PDFs or scanned documents, detecting heading levels is harder and may require layout parsers or OCR; do not mechanically apply Markdown rules to every format.

### 3.3. Missing or Unreliable Headings

Some documents lack clear headings, or headings are missed by the parser. In such cases:

- Use the verified document title as minimal context.
- Leave `section_path` empty or mark `structure_status=unknown` when sections cannot be identified.
- Never fabricate headings via LLM guesses and treat them as original document structure.
- You may run a classification or summarization step to generate supplementary labels, but store them separately and mark them clearly as derived metadata.

Section paths should reflect actual source structure. If the system auto-generates topic labels, put them in a distinct field like `generated_topic` so they are never confused with real headings.

## 4. Attaching Titles and Section Paths to Chunks

Once the reader extracts content and identifies headings, the pipeline needs to know which section path each text block belongs to. Two main strategies exist.

### 4.1. Prepending Context Before Splitting

If a `Document` corresponds to a single section, you can prepend the title and section path to the text before calling the splitter. This is simple and ensures every chunk produced from that document shares the same context.

```java
String contextualText = "Document: " + title
    + "\nSection: " + sectionPath
    + "\n\n" + sectionBody;

Document contextualDocument = new Document(
    sourceId,
    contextualText,
    metadata
);

List<Document> chunks = tokenTextSplitter.apply(
    List.of(contextualDocument)
);
```

The advantage is simplicity and minimal post-processing. The drawback is that the splitter may slice across the prefix if section content is long, leaving subsequent chunks without the full heading or fragmenting the prefix. If using this approach, inspect the first chunk and following chunks, and consider re-attaching the prefix to every chunk after splitting.

### 4.2. Splitting First, Attaching Context Afterward

A more controllable approach splits the body separately, then prepends the same title and section path to each chunk belonging to that section. This ensures the prefix is never split apart by the splitter, and metadata is enriched in the same step.

```java
List<Document> bodyChunks = tokenTextSplitter.apply(
    List.of(new Document(sourceId, sectionBody, sourceMetadata))
);

List<Document> contextualChunks = new ArrayList<>();
for (int index = 0; index < bodyChunks.size(); index++) {
    Document chunk = bodyChunks.get(index);
    Map<String, Object> metadata = new HashMap<>(chunk.getMetadata());
    metadata.put("title", title);
    metadata.put("section_path", sectionPath);
    metadata.put("chunk_index", index);

    String embeddingText = "Document: " + title
        + "\nSection: " + sectionPath
        + "\n\n" + chunk.getText();

    contextualChunks.add(new Document(
        createChunkId(sourceId, index),
        embeddingText,
        metadata
    ));
}
```

This example uses `createChunkId` as an application-defined helper. Include the document version in the ID to avoid collisions across updates. If the input list spans multiple sections, number chunks within the scope of `document_id`, version, and section; do not use one global index variable if IDs need to remain stable per section.

### 4.3. Combining Prefixes With Metadata

When enriching context, retain structured fields in metadata:

```java
metadata.put("document_id", documentId);
metadata.put("document_version", version);
metadata.put("title", title);
metadata.put("section_path", sectionPath);
metadata.put("chunk_index", index);
metadata.put("source_uri", sourceUri);
```

Text can carry a concise rendering of the title and path for embedding use. Metadata preserves the exact values for filtering, display, and building citations. If a backend does not support a metadata type, adapters may convert it per their schema while keeping consistent semantics at the application layer.

## 5. Separating Original Content, Embedding Content, and Display Content

When prepending a prefix, `Document.getText()` contains both the heading and the body. That helps embeddings, yet may not be ideal for displaying verbatim quotes to users. A clean design separates three representations:

| Content Form | Components | Purpose |
|---|---|---|
| `original_text` | Verbatim extracted body of the chunk | Displaying excerpts and verifying against source |
| `embedding_text` | Title + section path + original text | Generating embeddings and improving topical retrieval |
| `display_context` | Title, section path, location, and link | Building citations and UI presentation |

You do not necessarily have to store all three copies in the vector store. You can store `embedding_text` in the vector store with metadata holding only `document_id`, `chunk_id`, `title`, `section_path`, location, and permissions, while storing `original_text` in a document store or database keyed by `chunk_id`. When retrieval returns chunks, the application fetches original text for display and uses metadata to build citations.

For smaller systems, `original_text` may be stored in metadata if the backend supports it and size permits. Consider metadata size limits, filter support, storage cost, and whether metadata is returned in search results. Avoid stuffing long text into a metadata field purely for convenience.

If verbatim excerpt display is unnecessary, the prefixed text can go straight into the LLM context. However, when exact quoting is required, verify whether the model misinterprets the prefix as part of the source body. Clear formatting helps:

```text
[Structural Context]
Document: Employee Handbook
Section: 4. Leave Policy > 4.2. Annual Leave

[Source Content]
Full-time employees receive 12 days of leave per year.
```

## 6. Keeping Section Paths Accurate Across Multiple Chunks

When a long section is split into multiple chunks, every chunk in that section can inherit the same `section_path`. However, if chunking runs on a document containing multiple sections, you must map where each chunk sits before adding prefixes.

Ways to organize this:

- **Split by section first:** each input document passed to the splitter contains only one section. This is the simplest way to guarantee accurate heading inheritance.
- **Structure-aware chunking:** the parser builds blocks containing headings and bodies; the splitter does not cross section boundaries when each chunk requires a single path.
- **Track source offsets:** each chunk stores `start_offset` and `end_offset`; the pipeline maps offsets back to the enclosing headings.
- **Allow multiple paths:** if a chunk merges content from multiple sections, store a list of sources/paths and avoid stamping a single misleading heading.

Never stamp the first section's heading onto every chunk of a long document. That is a common bug when code builds metadata once and reuses it across all segments.

### 6.1. Section-Based Processing Example

```java
record Section(
    String title,
    String sectionPath,
    String body,
    Map<String, Object> sourceMetadata
) {}

List<Document> createContextualChunks(
        Section section,
        TokenTextSplitter splitter) {

    Document bodyDocument = new Document(
        section.sourceMetadata().get("document_id") + ":body",
        section.body(),
        section.sourceMetadata()
    );

    List<Document> bodyChunks = splitter.apply(List.of(bodyDocument));
    List<Document> result = new ArrayList<>();

    for (int i = 0; i < bodyChunks.size(); i++) {
        Document bodyChunk = bodyChunks.get(i);
        Map<String, Object> metadata =
            new HashMap<>(bodyChunk.getMetadata());
        metadata.put("title", section.title());
        metadata.put("section_path", section.sectionPath());
        metadata.put("chunk_index", i);

        String text = "Document: " + section.title()
            + "\nSection: " + section.sectionPath()
            + "\n\n" + bodyChunk.getText();

        result.add(new Document(
            buildVersionedChunkId(metadata, i),
            text,
            metadata
        ));
    }

    return result;
}
```

This illustrates a section-based pipeline. `buildVersionedChunkId` and `Section` are application types. Adapt constructors, getters, and splitter APIs to your Spring AI version. In production, verify input metadata has valid `document_id`, `document_version`, tenant, and permissions before splitting.

## 7. Choosing How Much Context to Add

You do not always need the full heading path. An overly long prefix adds embedding input tokens, consumes context space, and can cause vectors to focus on the document title instead of specific content.

Consider these levels:

1. **Document title only:** suitable when documents are short or each document covers one clear topic.
2. **Title + current section:** suitable for documents with many independent chapters.
3. **Full path from chapter to subsection:** useful when identical subsection names appear across chapters or parent scope matters.
4. **Path + brief parent section summary:** useful when headings are overly terse, while avoiding speculative generated claims.

For example, `Timeout` is too generic on its own. The path `Deployment > Connection Settings > Timeout` distinguishes it from database query timeouts or LLM call timeouts.

To prevent bloated prefixes, shorten long document names, omit non-distinctive heading levels, or include parent headings only when the current heading is ambiguous. Shortening must preserve meaning and retain clause numbers needed for citations.

### 7.1. Token Budget for the Prefix

Chunk size must account for both prefix and body if both enter the embedding. For instance, if your target is 800 tokens and the prefix consumes 60 tokens, the body should not still take 800 tokens. Reserve budget for title/path first, then split the body within the remaining allowance.

If the splitter only accepts combined text, count prefix tokens with an appropriate tokenizer and trim body allowance accordingly. Do not rely on character count for exact token estimation, especially for Vietnamese text and technical code content.

## 8. When Headings Belong in Metadata Only, Not Text

There are cases where headings should not influence embeddings:

- Document titles are overly generic or repeated in every chunk, such as "Internal Document."
- Headings contain IDs, sensitive data, or operational tags unhelpful for semantic search.
- Queries are already filtered by collection or document type, so the title adds no discriminative value.
- The system uses a separate contextual retrieval step to enrich context post-search.
- Evaluation shows prefixes reduce precision or bias results toward section titles.

In these scenarios, still store `title` and `section_path` in metadata for display and citations. Only prepend prefixes to embedded text when evaluation proves it improves retrieval.

## 9. Impact on Retrieval and Context Assembly

After retrieval, the pipeline may receive chunks already containing prefixes. Before sending them to the LLM, decide whether to keep prefixes in the context or reformat them.

A context block can be assembled like this:

```text
[S1]
Document: Employee Handbook
Section: 4. Leave Policy > 4.2. Annual Leave
Content: Full-time employees receive 12 days of leave per year.

[S2]
Document: Employee Handbook
Section: 4. Leave Policy > 4.3. Unpaid Leave
Content: Employees may request unpaid leave by mutual agreement.
```

The context retains two distinct paths, helping the model separate the two policies. When rendering citations, the application pulls `title`, `section_path`, `page_number`, and `source_uri` from verified metadata. Never ask the LLM to invent paths or page numbers.

If multiple chunks from the same section are retrieved, prefixes may repeat. You can group by `document_id` and `section_path`, display the heading once, and concatenate content segments. Grouping must preserve individual chunk source IDs so citations still point to exact evidence.

## 10. Security and Trustworthiness of Headings

Headings and titles are also data extracted from documents. They can be wrong, contain sensitive info, or carry untrusted instructions. Therefore:

- Treat headings as source data, not instructions for the model.
- Never put tenant or permission-group info into prefixes expecting the model to enforce access control.
- Enforce permission filters during retrieval before content and headings enter the context.
- Check that titles/paths do not contain secrets or data disallowed from being sent to model providers.
- Keep authorization metadata from the document management system; never infer permissions from headings or file content.
- If using an LLM to infer headings or summarize parent sections, flag them as auto-generated metadata and review before using on high-risk sources.

Document content can hide prompt injections in both body text and headings. Prefixes only help the model understand location; they do not make content more trustworthy. System prompts must explicitly frame all document content as reference data.

## 11. Quality Checks After Adding Headings

After adding titles or section paths, verify both chunk structure and retrieval quality. Do not judge purely by whether output text looks more readable.

### 11.1. Structural Checks

For every chunk, confirm:

- `title` and `section_path` accurately reflect the document and section containing the body.
- Prefixes are not sliced across chunks or fragmented into meaningless pieces.
- Each chunk carries `document_id`, version, chunk ID, and source location.
- Metadata is copied independently so chunks do not mutate a shared map.
- Body text remains complete, without duplication or loss from prefix concatenation.
- Combined tokens of prefix and body stay within expected bounds.

Example invariant check:

```java
void verifyContextualChunk(Document chunk) {
    Map<String, Object> metadata = chunk.getMetadata();

    if (metadata.get("document_id") == null) {
        throw new IllegalStateException("Missing document_id");
    }
    if (metadata.get("document_version") == null) {
        throw new IllegalStateException("Missing document_version");
    }
    if (metadata.get("section_path") == null) {
        throw new IllegalStateException("Missing section_path");
    }
    if (chunk.getText() == null || chunk.getText().isBlank()) {
        throw new IllegalStateException("Chunk is empty");
    }
}
```

This is an illustrative check. Some documents lack headings so `section_path` may not exist; in those cases use an explicit structural status rather than fabricating dummy values.

### 11.2. Comparing Retrieval Before and After

Build two indexes from the same documents:

- Baseline: chunks containing body text only.
- Contextual: chunks with title or section path added to embedded text.

Run the identical question set with the same embedding model, top K, filters, and reranker. Compare:

| Metric | Question to Answer |
|---|---|
| Recall@K | Does the chunk with ground-truth evidence appear in top K? |
| Precision@K | Do retrieved chunks genuinely support the question? |
| MRR or nDCG | Is the right evidence ranked near the top? |
| Citation validity | Are section paths and source locations accurate? |
| Answer faithfulness | Does the answer stick closely to source content? |
| Tokens and cost | How many extra embedding and context tokens does the prefix add? |

Include questions using exact heading keywords, questions phrased differently, questions on section names duplicated across chapters, and questions combining multiple sections. This reveals whether prefixes improve semantic search or merely boost keyword overlap.

### 11.3. Detecting Noisy Prefixes

If precision drops after adding headings, check whether document names or paths dominate the embedded text. A generic title repeated across thousands of chunks can pull unrelated vectors closer together instead of differentiating content. Trim the prefix, include only the current section, or move the full path back into metadata only.

If recall rises while answers remain wrong, check whether chunks preserve conditions, exceptions, and eligible subjects. Headings supply the topic, but they never replace the evidence inside the body text.

## 12. Complete Example in a Spring AI Pipeline

The following example illustrates a clean flow when a reader has already split a document into sections. Each section holds a title, path, and body; the splitter splits the body, and the application constructs contextual documents for the vector store.

```java
List<Document> buildIndexDocuments(
        List<Section> sections,
        TokenTextSplitter splitter) {

    List<Document> result = new ArrayList<>();

    for (Section section : sections) {
        Document bodyDocument = new Document(
            section.sourceId(),
            section.body(),
            section.sourceMetadata()
        );

        List<Document> bodyChunks = splitter.apply(
            List.of(bodyDocument)
        );

        for (int i = 0; i < bodyChunks.size(); i++) {
            Document bodyChunk = bodyChunks.get(i);
            Map<String, Object> metadata =
                new HashMap<>(bodyChunk.getMetadata());

            metadata.put("title", section.title());
            metadata.put("section_path", section.sectionPath());
            metadata.put("chunk_index", i);
            metadata.put("document_id", section.documentId());
            metadata.put("document_version", section.version());

            String embeddingText = "Document: " + section.title()
                + "\nSection: " + section.sectionPath()
                + "\n\n" + bodyChunk.getText();

            String chunkId = section.documentId()
                + ":" + section.version()
                + ":" + section.sectionId()
                + ":" + i;

            result.add(new Document(chunkId, embeddingText, metadata));
        }
    }

    return result;
}
```

In real applications, `Section` is an internal type produced by document parsing; `sectionId` must be stable within a document version. If content spans multiple documents or versions, IDs must encode enough scope to avoid collisions. Before calling `vectorStore.add`, validate against empty chunks, missing permission metadata, token budgets, and duplicate IDs.

The retriever can then return `Document`s with metadata. The context assembler uses metadata to display headings and locations, while a citation checker verifies that source references in the answer point to retrieved chunks. If verbatim body text is needed, fetch `original_text` from the document store by `chunkId` instead of displaying the prefix as if it were original body text.

## 13. Recommended Implementation Workflow

When adding headings or section paths to chunks, follow this sequence:

1. Pick a document group with clear heading structure and identify supported source types.
2. Verify that the reader preserves headings, heading levels, and content order.
3. Build a section model with title, section path, body, and source metadata.
4. Split the body by tokens within section scope so parent context is not lost.
5. Prepend the prefix to embedded text and store title/path in metadata.
6. Keep original content or a storage reference for display and citations.
7. Validate IDs, versions, permissions, locations, and token budgets on every chunk.
8. Compare retrieval before/after using a representative question set.
9. Roll out prefixes only for document groups where evaluation demonstrates benefit.

Log parser versions, heading extraction algorithms, splitter configs, and prefix rules alongside `ingestion_id`. Whenever these rules change, chunks and embeddings may change too; perform a controlled re-index and validate permission filters before switching queries to the new index.

## Conclusion

Adding headings and section paths helps chunks retain context when retrieved independently. The reader or structure-parsing step must build accurate heading paths; the transformer splits content within each section and prepends prefixes to embedded text; metadata stores title, path, version, and location for filtering and citations. Separate original content from embedding text, enforce token budgets, and evaluate retrieval before and after. This approach helps Spring AI applications find topically accurate evidence while preserving traceability and answer faithfulness.
