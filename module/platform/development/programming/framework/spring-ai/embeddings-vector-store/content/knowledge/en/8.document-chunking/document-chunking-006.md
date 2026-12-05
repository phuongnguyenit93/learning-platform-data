# Designing Context Overlap With a Custom Splitter When Needed

When splitting documents into chunks for embedding, a chunk boundary can cut across a sentence, a step in a procedure, or a condition explaining the next paragraph. If each chunk is retrieved independently, the separated start or end may lack the information needed to understand the intended meaning. **Context overlap** partially solves this problem by repeating a portion from the end of the previous chunk at the start of the next chunk.

Overlap is useful when content has continuous dependencies across boundaries, but it increases the number of tokens to embed, storage volume, and the chance that retrieval returns near-duplicate passages. Therefore, a Spring AI application should choose overlap based on document structure and evaluation results. When `TokenTextSplitter` or built-in splitters cannot preserve required domain boundaries, you can build a custom splitter and plug it into the `DocumentTransformer` pipeline.

## 1. Why Is Context Overlap Needed?

Suppose a guide has two consecutive sentences:

> Before restarting the service, check the health check status and verify that no rollout is currently running.
>
> If the health check still fails after restarting, halt the rollout and escalate the incident to the operations team.

If a chunk boundary falls between the two sentences, the second chunk starts with “If” while missing the context of which health check or preceding action is referenced. When a query retrieves only the second chunk, the model may not know which health check to inspect or which rollout to stop.

With overlap, a trailing portion of the previous chunk is repeated at the start of the next chunk:

```text
Chunk 1:
  ... check the health check status and verify that no rollout is currently running.

Chunk 2:
  [OVERLAP] ... verify that no rollout is currently running.
  If the health check still fails after restarting, halt the rollout ...
```

As a result, the subsequent chunk carries part of the context needed to interpret what follows. Overlap is especially helpful for:

- Text with long sentences or consecutive explanatory ideas.
- Operational guides with order-dependent steps.
- Technical documentation with conditions, exceptions, or definitions near boundaries.
- Content split by fixed token counts that do not align cleanly with paragraph breaks.
- PDF documents where paragraphs continue across pages.

Overlap cannot restore context that was already lost before document reading. If the chunker stripped out headings, tables, conditions, or introductions, repeating a few trailing tokens will not repair missing data. Extraction quality and document structure must be preserved from the start.

## 2. Key Concepts and Formulas

Suppose:

- `C`: target size of a chunk, measured in tokens.
- `O`: number of tokens repeated between two adjacent chunks.
- `S`: stride, meaning the amount of new content added when creating each subsequent chunk.

For chunks of roughly equal size:

\[
S = C - O
\]

For example, with a 500-token target chunk and 80-token overlap:

\[
C=500,\quad O=80,\quad S=420
\]

The next chunk starts 80 tokens back from the end of the previous chunk. Each subsequent chunk contains roughly 420 new tokens and 80 repeated tokens.

### 2.1. How Does Overlap Increase Data Volume?

For full chunks, the ratio of processed tokens to source text can be estimated as:

\[
\text{Duplication factor} \approx \frac{C}{C-O}
\]

The extra repeated tokens relative to new tokens is approximately:

\[
\text{Overhead} \approx \frac{O}{C-O}
\]

With `C=500` and `O=80`:

\[
\frac{500}{420}\approx1.19
\]

The pipeline processes approximately 1.19 times the original token volume, equivalent to roughly 19% extra repeated tokens in the ideal case. Actual overhead also depends on trailing chunks, sentence/paragraph boundaries, how the tokenizer counts separators, and empty-content filtering.

| Chunk size `C` | Overlap `O` | Stride `S` | Estimated overhead |
|---:|---:|---:|---:|
| 500 | 0 | 500 | 0% |
| 500 | 50 | 450 | 11.1% |
| 500 | 80 | 420 | 19.0% |
| 500 | 150 | 350 | 42.9% |
| 500 | 250 | 250 | 100% |

When overlap equals half the chunk size, the number of tokens to process nearly doubles. Therefore, increasing overlap must be justified by retrieval quality rather than guesswork.

### 2.2. Choosing the Right Measurement Unit

Embedding model inputs are usually bounded by tokens. Counting characters or words is not equivalent to counting tokens:

- A long identifier may be split into multiple tokens by the tokenizer.
- Vietnamese diacritics, compound words, punctuation, and abbreviations can produce varying token counts.
- Code, JSON, URLs, and tables have different token distributions than prose.
- Two strings of identical character length can have very different token counts.

In production, use a tokenizer or counter compatible with your embedding model. If you use characters only as a rough approximation, apply a safety margin and re-verify with the real tokenizer before sending requests.

### 2.3. Token-Based or Structure-Based Overlap?

Token-based overlap is easy to quantify but can cut mid-word, mid-sentence, or mid-code line. Sentence- or paragraph-based overlap preserves semantic boundaries better, though the number of repeated tokens is variable.

A hybrid approach is:

1. Prioritize splitting by heading, paragraph, sentence, or structural block.
2. Pack those units until approaching the target size.
3. When starting a new chunk, repeat several trailing units within the overlap token budget.
4. If an individual unit exceeds the chunk limit, split that unit using a tokenizer-aware fallback.

This approach works well for custom splitters: preserve meaningful boundaries first, then use token limits to control size.

## 3. Choosing Overlap by Data Type

There is no single optimal overlap ratio for every document. The right level depends on content structure, sentence length, query patterns, and tolerance for noise in search results.

| Data Type | Recommended Strategy | Notes |
|---|---|---|
| Prose, articles | Overlap by sentence or short paragraph | Keep subjects and related explanations connected |
| Step-by-step guides | Repeat the previous step or step group heading | Avoid merging two independent procedures |
| API documentation | Keep endpoint name, heading, and request/response blocks | Do not separate code blocks from descriptions |
| Code | Split by class, method, or logical block | Line-based overlap can break code structure or duplicate declarations |
| Tables | Repeat column headers with each split row group | Every chunk must preserve column names and units |
| Paginated PDFs | Carry over heading or trailing paragraph from previous page when needed | Preserve page number metadata for all source segments |
| Logs and events | Split by time window or event group | Never let overlap double-count events |

For tables, if rows are split across two chunks, the second chunk must repeat the column headers:

```text
Chunk 1:
| Service | p95 latency | Error rate |
|---------|-------------|------------|
| api-a   | 120 ms      | 0.2%       |
| api-b   | 240 ms      | 0.8%       |

Chunk 2:
[OVERLAP: header]
| Service | p95 latency | Error rate |
|---------|-------------|------------|
| api-b   | 240 ms      | 0.8%       |
| api-c   | 510 ms      | 2.1%       |
```

In this example, the `api-b` row is repeated to illustrate row-level overlap. In practice, avoid letting the application count `api-b` twice in aggregations. For structured tabular data, it is better to store canonical records in a structured datastore and use text chunks for semantic search.

## 4. When to Use Built-In Splitters vs. Custom Splitters

Spring AI provides `TokenTextSplitter` to split documents by text/token size limits with parameters controlling chunk size, minimum thresholds, minimum embedding length, and separator handling. It is a sensible starting point when documents are mostly prose and standard splitting rules meet requirements.

Consider a custom splitter when:

- You need overlap aligned to sentences, headings, or domain structures rather than pure length cuts.
- Tables must repeat headers, code must preserve intact blocks, or logs must split by time windows.
- Metadata must record exact offsets, pages, sections, parent IDs, or revisions.
- Special rules are needed for Vietnamese text, identifiers, or internal document formats.
- Evaluation shows the default splitter frequently severs conditions or relationships between passages.

Do not write a custom splitter just to change an overlap number if a built-in splitter already works. A custom splitter adds code to maintain, requires boundary tests, and must be re-evaluated whenever switching tokenizers or embedding models.

### 4.1. Evaluate Before Replacing the Splitter

Before writing new code, inspect a representative document set and check:

- Do current chunk boundaries cut across sentences, headings, tables, or code?
- Do real queries require context sitting in an adjacent chunk?
- How many retrieval results are near-duplicates?
- How much do embedded tokens and vector count increase when adding overlap?
- Can the issue be fixed by prepending headings or metadata without duplicating body text?

If failures stem mainly from missing headings, prepending headings to each chunk may be more effective than repeating the entire prior paragraph. If failures stem from conditions in the preceding sentence, sentence-based overlap may be more appropriate.

## 5. Designing a Custom Splitter

A well-designed custom splitter separates responsibilities so each part can be controlled and tested:

| Component | Responsibility |
|---|---|
| Boundary detector | Identifies heading, paragraph, sentence, table, or code block boundaries |
| Token counter | Counts tokens using a model-compatible tokenizer |
| Oversize handler | Further splits an oversized unit without exceeding limits |
| Chunk packer | Packs units into chunks within size limits |
| Overlap selector | Selects trailing content from the previous chunk to repeat in the next |
| Metadata mapper | Preserves source, parent ID, revision, sequence index, and source location |
| Validator | Verifies sizes, ordering, non-empty content, and continuity |

Recommended processing flow:

```mermaid
flowchart TD
    A[Source Document] --> B[Analyze structure]
    B --> C[Heading / paragraph / sentence units]
    C --> D[Token counter]
    D --> E{Unit exceeds maxTokens?}
    E -- Yes --> F[Split via tokenizer-aware fallback]
    F --> D
    E -- No --> G[Chunk packer]
    G --> H[Chunk limit reached]
    H --> I[Select trailing overlap]
    I --> J[Create next chunk]
    J --> K[Attach ID and metadata]
    K --> L[Validate]
    L --> M[DocumentTransformer / VectorStore]
```

### 5.1. Identifying Meaningful Boundaries

A typical priority order is:

1. Heading and section boundaries.
2. Paragraph boundaries.
3. Sentence boundaries.
4. Structural delimiters such as table rows, methods, or log events.
5. Token boundaries when a single unit is too long to remain intact.

Not every document contains all of these boundaries. A custom splitter can select different strategies based on document type or `contentType` metadata.

### 5.2. Defining Contracts for Tokenizer and Segmenter

To keep the algorithm independent of any specific provider, define two application-layer abstractions:

```java
public interface TokenCounter {
    int count(String text);
}

public interface SafeSegmenter {
    // Returns units in source order.
    // Each unit must not exceed maxTokens according to TokenCounter.
    List<String> splitIntoSafeUnits(String text, int maxTokens);
}
```

`TokenCounter` must use a tokenizer compatible with the embedding model performing indexing. `SafeSegmenter` prioritizes headings, paragraphs, and sentences; if a single sentence or code block still exceeds the limit, it must fall back to token-based splitting. These are application-defined contracts, not built-in Spring AI APIs.

Do not implement `TokenCounter` by dividing character count by a constant and treating it as an exact token count. If only an estimate is available, label it clearly as an estimated count, reserve a safety margin, and verify with the tokenizer/provider before sending embedding requests.

### 5.3. Safe-Unit Overlap Algorithm

The following code illustrates how to pack units guaranteed by the segmenter not to exceed `maxTokens`, then carry trailing units from the previous chunk into the next:

```java
import java.util.ArrayList;
import java.util.List;

public final class OverlapChunker {

    private final TokenCounter tokenCounter;
    private final SafeSegmenter segmenter;

    public OverlapChunker(TokenCounter tokenCounter, SafeSegmenter segmenter) {
        this.tokenCounter = tokenCounter;
        this.segmenter = segmenter;
    }

    public List<String> split(String text, int maxTokens, int overlapTokens) {
        if (maxTokens <= 0 || overlapTokens < 0 || overlapTokens >= maxTokens) {
            throw new IllegalArgumentException("Invalid chunk/overlap size");
        }
        if (text == null || text.isBlank()) {
            return List.of();
        }

        List<String> units = segmenter.splitIntoSafeUnits(text, maxTokens);
        if (units == null || units.isEmpty()) {
            throw new IllegalStateException("SafeSegmenter returned no units for non-empty text");
        }
        List<String> chunks = new ArrayList<>();
        List<String> current = new ArrayList<>();

        for (String rawUnit : units) {
            if (rawUnit == null) {
                throw new IllegalStateException("SafeSegmenter returned a null unit");
            }
            String unit = rawUnit.strip();
            if (unit.isEmpty()) {
                continue;
            }

            if (tokenCounter.count(unit) > maxTokens) {
                throw new IllegalStateException(
                        "SafeSegmenter returned a unit larger than maxTokens");
            }

            if (!current.isEmpty() && countWith(current, unit) > maxTokens) {
                chunks.add(join(current));
                current = tailWithinBudget(current, overlapTokens);

                while (!current.isEmpty() && countWith(current, unit) > maxTokens) {
                    current.remove(0);
                }
            }

            current.add(unit);
        }

        if (!current.isEmpty()) {
            chunks.add(join(current));
        }

        return chunks;
    }

    private List<String> tailWithinBudget(List<String> source, int budget) {
        List<String> tail = new ArrayList<>();

        for (int i = source.size() - 1; i >= 0; i--) {
            List<String> candidate = new ArrayList<>();
            candidate.add(source.get(i));
            candidate.addAll(tail);

            if (tokenCounter.count(String.join("\n\n", candidate)) > budget) {
                break;
            }
            tail.add(0, source.get(i));
        }

        return tail;
    }

    private int countWith(List<String> current, String next) {
        List<String> candidate = new ArrayList<>(current);
        candidate.add(next);
        return tokenCounter.count(join(candidate));
    }

    private String join(List<String> units) {
        return String.join("\n\n", units);
    }
}
```

This algorithm preserves unit ordering and repeats only complete units from the end of the previous chunk. If a single unit exceeds the limit, the algorithm fails fast so `SafeSegmenter` handles it properly with a tokenizer-aware fallback. If overlap leaves insufficient room for the incoming unit, the chunker drops the oldest overlapped units until the new chunk fits within the limit.

This is a structural skeleton. `TokenCounter` and `SafeSegmenter` must be supplied by the application to match the actual model, language, and data format. Be sure to test cases where separators add tokens, strings lack punctuation, tables or code blocks are long, and text contains Unicode characters.

## 6. Integrating a Custom Splitter With Spring AI

Spring AI organizes its ETL pipeline around abstractions such as `DocumentReader`, `DocumentTransformer`, and `DocumentWriter`. `DocumentTransformer` accepts a list of `Document` instances and produces a transformed list. You can wrap `OverlapChunker` in a transformer to keep the ingestion pipeline uniform.

### 6.1. Splitting One Document Into Multiple Chunk Documents

```java
import java.util.ArrayList;
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.transformer.DocumentTransformer;

public final class OverlapDocumentTransformer implements DocumentTransformer {

    private final OverlapChunker chunker;
    private final int maxTokens;
    private final int overlapTokens;

    public OverlapDocumentTransformer(
            OverlapChunker chunker,
            int maxTokens,
            int overlapTokens) {
        this.chunker = chunker;
        this.maxTokens = maxTokens;
        this.overlapTokens = overlapTokens;
    }

    @Override
    public List<Document> apply(List<Document> documents) {
        List<Document> output = new ArrayList<>();

        for (Document source : documents) {
            String text = source.getText();
            if (text == null || text.isBlank()) {
                continue;
            }

            List<String> chunks = chunker.split(text, maxTokens, overlapTokens);
            for (int i = 0; i < chunks.size(); i++) {
                var builder = Document.builder()
                        .id(source.getId() + ":chunk:" + i)
                        .text(chunks.get(i));

                source.getMetadata().forEach(builder::metadata);
                builder.metadata("parentId", source.getId())
                        .metadata("chunkIndex", i)
                        .metadata("chunkCount", chunks.size())
                        .metadata("chunkSizeTokens", maxTokens)
                        .metadata("overlapTokens", overlapTokens);

                output.add(builder.build());
            }
        }

        return output;
    }
}
```

This example implements `DocumentTransformer` following Spring AI's `Function<List<Document>, List<Document>>` contract. Verify the package and API of your project's Spring AI release before adopting it. If source metadata already contains keys like `parentId`, `chunkIndex`, or `chunkCount`, explicitly define which keys the transformer overwrites to avoid collisions.

In this example, IDs are derived from the parent ID and chunk index. For versioned ingestion, include the revision or version in the ID, such as `manual-v4:chunk:003`. If exact links back to a PDF or source text are needed, add `sourceStart`, `sourceEnd`, `pageStart`, `pageEnd`, or `section` whenever the segmenter can provide those positions.

### 6.2. Wiring the Transformer Into the Ingestion Pipeline

After reading documents, apply the transformer and write the chunks to the vector store:

```java
List<Document> sourceDocuments = documentReader.get();
List<Document> chunks = overlapDocumentTransformer.apply(sourceDocuments);

vectorStore.add(chunks);
```

`vectorStore.add()` generates embeddings and persists documents using the configured adapter. Do not both invoke an embedding model separately on the same chunk list and call `vectorStore.add()` without a clear reason, as that can generate embeddings twice and double costs.

For larger pipelines, chain abstractions sequentially:

```text
DocumentReader
    -> DocumentTransformer (normalize)
    -> DocumentTransformer (custom overlap chunker)
    -> DocumentWriter / VectorStore
```

Each step should have a clear responsibility. Avoid unintentionally chunking twice—for example, when a PDF reader already produces section documents, another transformer chunks by token, and an overlap transformer splits them again.

## 7. Preserving Metadata, Provenance, and IDs With Overlap

Overlap creates duplicated text, so metadata must help the application distinguish original content from repeated overlap segments.

Useful fields include:

| Metadata | Purpose |
|---|---|
| `parentId` | Links the chunk to the source document |
| `chunkIndex` | Sequence order of the chunk within a revision |
| `chunkCount` | Total chunks produced from the document after splitting |
| `revision` or `version` | Distinguishes content updates |
| `sourceStart`, `sourceEnd` | Position in source text when determinable |
| `pageStart`, `pageEnd` | PDF page range |
| `section` | Section name or heading |
| `overlapTokens` | Overlap setting used when creating the chunk |
| `contentHash` | Detects when chunk content changes |

Do not use chunk content as the sole unique ID if documents may contain intentionally repeated passages. A composite key combining `parentId`, revision, and logical chunk position is usually easier to manage. During re-indexing, delete or invalidate chunks from older revisions according to your application's retention policy.

If the splitter normalizes whitespace or alters line breaks, chunk character offsets may no longer match positions in the original file. When exact citations are required, keep an offset mapping across normalization, or store page/section numbers instead of unreliable character offsets.

## 8. How Does Overlap Affect Retrieval?

Overlap can help a query match a passage whose explanation straddles a boundary. However, because two adjacent chunks share part of their text, their vectors may sit close together and both appear in the top K results.

For instance, a query about “rollout halt condition” might return both chunk A and chunk B, where the end of A and start of B repeat the same sentence. Injecting both directly into the prompt duplicates context and wastes tokens.

Ways to handle this include:

- Deduplicate using `parentId`, `chunkIndex`, and overlapping regions.
- When two adjacent chunks are both retrieved, merge them in order to reconstruct a continuous passage.
- Keep only the higher-scoring chunk if two results are nearly identical and both are unnecessary.
- Use a reranker to select passages that provide complementary information.
- Cap the number of chunks from the same document if top K becomes crowded with adjacent chunks.

Do not deduplicate solely by comparing full IDs or full-text hashes. Two distinct chunks can share the same overlap snippet while each still contributes unique information. Identify the shared overlap region versus the unique content before discarding a result.

### 8.1. Fetching Neighboring Chunks

Another strategy is to store chunks with `parentId` and `chunkIndex`. When retrieval selects chunk 5, the application can also fetch chunk 4 or 6 if extra context is needed. This reduces the overlap duplicated inside every vector, though it requires extra data lookups and access-control checks on neighboring chunks.

Both approaches can be combined:

| Approach | Advantage | Cost / Risk |
|---|---|---|
| In-chunk overlap | Every result already carries boundary context | Increases embedding tokens and retrieval duplication |
| Neighbor retrieval | Keeps chunks compact and expands on demand | Requires extra reads, merging logic, and permission checks |
| Parent retrieval | Fetches the parent section or document when needed | Can inject too much content into context |

The choice depends on document size, latency budgets, and the ChatModel's context window limits.

## 9. Evaluating Size and Overlap With Data

Do not select an overlap value simply because one sample query worked well. Build an evaluation set containing both typical questions and questions deliberately targeting chunk boundaries.

### 9.1. Building a Test Query Set

Include:

- Queries needing information located near the end of a chunk.
- Queries requiring a condition from a previous chunk combined with a conclusion in the next chunk.
- Queries about a specific step inside a multi-step procedure.
- Queries about tables, headings, definitions, or exceptions.
- Queries involving negation or constraining conditions.
- Queries where two adjacent chunks look very similar.
- Queries requiring exact page or source section citations.

For each query, label the relevant chunks or documents and note whether answering requires a single chunk or multiple consecutive chunks.

### 9.2. Retrieval and Cost Metrics

Commonly used metrics:

- **Recall@K:** proportion of relevant documents appearing in the top K results.
- **Precision@K:** proportion of top K results that are genuinely relevant.
- **MRR:** reciprocal rank of the first relevant result.
- **nDCG@K:** ranking quality when multiple relevance grades exist.

Also measure:

- Rate of queries needing neighbor context where only a partial passage was retrieved.
- Rate of duplicate results caused by overlap.
- Average tokens embedded per document.
- Additional vector count and index storage footprint.
- Average context tokens passed to the ChatModel.
- Ingestion latency, retrieval latency, and total cost per query.

Compare multiple configurations on the same dataset, for example:

| Test Config | Chunk Size | Overlap | Observation Goal |
|---|---:|---:|---|
| A | 400 tokens | 0 | Baseline with no overlap |
| B | 400 tokens | 40 | Low overlap |
| C | 400 tokens | 80 | Moderate overlap |
| D | 600 tokens | 80 | Larger chunks, same overlap |
| E | 400 tokens | Sentence/paragraph | Preserving semantic boundaries |

These numbers are illustrative test configurations, not universal recommendations. Choose a configuration based on the trade-off between recall, precision, context completeness, and cost.

### 9.3. Evaluating Answer Quality

Good retrieval does not automatically guarantee correct answers. For RAG, also evaluate:

- Is the answer grounded in the right chunks and sources?
- Were any boundary conditions or exceptions omitted?
- Are page/section citations accurate?
- Does overlap cause the model to repeat content or treat one repeated sentence as two independent pieces of evidence?
- When no relevant document exists, does the system properly report missing evidence?

Evaluating both retrieval and final answers determines whether overlap is genuinely improving context or merely inflating duplicated data.

## 10. Common Pitfalls When Designing Overlap

| Pitfall | Consequence | Fix |
|---|---|---|
| Excessive overlap | Higher cost, many near-duplicate results | Reduce overlap and re-measure retrieval |
| Insufficient overlap | Next chunk lacks condition or subject | Repeat necessary context sentences/paragraphs |
| Cutting mid-word or mid-code block | Invalid or hard-to-understand content | Split on structural boundaries first, tokens second |
| Counting characters instead of tokens | Exceeds model input limits | Use a compatible tokenizer or add a safety margin |
| Individual unit exceeds maxTokens | Chunk still violates limits | Provide a tokenizer-aware fallback for oversized passages |
| Dropping source metadata | Loses citation and update capabilities | Preserve parent ID, revision, page/section, and offsets |
| Unstable chunk IDs | Re-indexing produces duplicate records | Derive IDs from parent, revision, and logical position |
| Ignoring duplicate chunks at retrieval | Bloated context and repeated evidence | Merge adjacent chunks or deduplicate cleanly |
| Applying overlap uniformly to all data types | Tables, code, or logs get duplicated improperly | Select strategy per content type |
| Chunking twice | Unexpectedly fragmented content | Clearly assign chunking ownership to a single transformer |

## 11. Recommended Implementation Workflow

1. **Read and classify sources:** distinguish prose, PDFs, tables, code, logs, or structured records.
2. **Preserve source metadata:** attach document ID, revision, page, section, or content type.
3. **Start with a baseline splitter:** test `TokenTextSplitter` or built-in strategies if they satisfy required boundaries.
4. **Build a custom splitter when justified:** prioritize headings, paragraphs, sentences, or domain-specific structures.
5. **Count tokens accurately:** use a tokenizer matching the embedding model and validate provider limits.
6. **Choose the smallest sufficient overlap:** retain necessary boundary context without excessive duplication.
7. **Assign chunk IDs and metadata:** ensure provenance traceability and safe re-indexing.
8. **Validate chunks:** ensure non-empty text, compliance with `maxTokens`, and preserved order and content.
9. **Index into VectorStore:** monitor vector count, token usage, and ingestion errors.
10. **Evaluate retrieval and RAG:** measure quality, duplication, latency, and cost; adjust based on real data.

Whenever changing the embedding model or tokenizer, re-evaluate chunk sizes and overlap. The same string can be tokenized differently across models; keeping character counts unchanged does not guarantee token counts remain the same.

## 12. Production Checklist for Custom Splitters

- [ ] Identified the concrete problem overlap is intended to solve.
- [ ] Compared against Spring AI's built-in splitters.
- [ ] Heading, paragraph, sentence, or structural boundaries are preserved accurately.
- [ ] `TokenCounter` matches the embedding model in use.
- [ ] `SafeSegmenter` can further split oversized units.
- [ ] `overlapTokens` is smaller than `maxTokens` and validated on input.
- [ ] Every chunk is non-empty and within token limits.
- [ ] Content ordering and overlap segments are preserved intact.
- [ ] Source metadata and IDs are retained on every chunk.
- [ ] Re-indexing does not leave stale or unintended duplicate records.
- [ ] Retrieval handles overlapping adjacent chunks cleanly.
- [ ] Measured Recall@K, Precision@K, MRR/nDCG, token usage, and latency.
- [ ] Maintained a test query suite targeting chunk boundary cases.

## 13. Key Takeaways

- Overlap repeats trailing content from the previous chunk at the start of the next to preserve context across boundaries.
- With chunk size `C` and overlap `O`, stride is `C - O`; larger overlaps raise embedding cost and retrieval duplication.
- Prioritize heading, paragraph, sentence, table, or code boundaries before falling back to token boundaries.
- Use a tokenizer matching the embedding model; character count is not token count.
- Use built-in splitters when they meet requirements. Write a custom splitter when specialized structural, metadata, or overlap rules are required.
- In Spring AI, integrate custom logic via `DocumentTransformer` matching your release's API.
- Preserve parent ID, revision, chunk index, and source details for citations, updates, and deduplication.
- Evaluate overlap using retrieval quality, context completeness, token usage, index footprint, and RAG cost.

Good overlap design preserves just enough context for each chunk to stand on its own when retrieved, while keeping duplicated content under control. A custom splitter should reflect the real structure of your documents and be validated on a representative query set before broad adoption in a Spring AI application.
