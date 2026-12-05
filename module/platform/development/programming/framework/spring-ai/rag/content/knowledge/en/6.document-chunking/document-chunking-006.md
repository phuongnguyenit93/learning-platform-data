# Designing Chunk Overlap and Context Duplication Trade-offs

When splitting documents into chunks for a Retrieval-Augmented Generation (RAG) system, boundaries between two chunks can sever relationships between sentences. For instance, one chunk may end with the condition "except in the following cases," while the exception list starts at the top of the next chunk. If retrieval fetches only the first chunk, the model may misunderstand the rule as unconditional. **Overlap** partially addresses this by repeating a portion of the end of the preceding chunk at the beginning of the next chunk.

Overlap helps preserve context around boundaries, but it also introduces duplicate data. Increasing overlap forces the application to embed and store more tokens; at retrieval time, multiple near-identical chunks can occupy `topK` slots together, reducing context diversity. Therefore, the goal is not to maximize overlap, but to pick just enough repetition to preserve boundary semantics at an acceptable cost and duplication rate.

In **SPRING_AI_RAG**, documents are ingested, chunked, embedded, and stored in a `VectorStore`; retrieved chunks become context for `ChatClient` or the corresponding answer-generation component. Designing overlap requires considering the embedding model's tokenizer, the chat model's context budget, document structure, source metadata, and grounded answer quality. This lesson covers choosing overlap, calculating costs, avoiding duplicate retrieval hits, and evaluating with real data.

## 1. What Is Overlap?

Suppose a text passage is split into chunks with a maximum size of 500 tokens. If the next chunk starts 80 tokens before the end of the previous chunk, then the last 80 tokens of the previous chunk are repeated at the start of the next chunk. That is an 80-token overlap.

```text
Original text: [------------------------------------------------------------]

Chunk 1:       [--------------------]
Chunk 2:                    [--------------------]
                             <--- overlap --->
Chunk 3:                                       [--------------------]
```

With uniform splitting, we can define:

- (C): maximum chunk size, measured in tokens.
- (O): number of overlapping tokens between two adjacent chunks.
- (S): step size advancing the start of the next chunk (stride).

Fundamental relationship:

\[
S = C - O
\]

For example, with a max chunk size of 500 tokens and an 80-token overlap, each subsequent chunk starts 420 tokens after the start of the previous one. The chunks can be represented as:

| Chunk | Token Range in Source Document | Content Repeated From Previous Chunk |
|---|---:|---:|
| 1 | 0–499 | None |
| 2 | 420–919 | 420–499 (80 tokens) |
| 3 | 840–1,339 | 840–919 (80 tokens) |

This is an illustrative fixed-size token model. Real splitters may adjust boundaries to respect sentences, paragraphs, headings, or separators; in those cases, actual per-chunk token counts and overlaps may not match the configured numbers exactly.

## 2. Why Is Overlap Needed?

An independently retrieved chunk needs enough context for a reader to understand its content. If a boundary cuts across a relationship between two sentences, two paragraphs, or a rule and its exception, a single chunk can become ambiguous.

### Preserve Relationships Between Adjacent Sentences

For example, suppose a document reads:

```text
Users must enable multi-factor authentication before accessing the dashboard.
This requirement does not apply to service accounts issued dedicated certificates
and managed by the centralized identity platform.
```

If the first chunk ends after the first sentence and the next chunk contains only the second sentence, retrieving either chunk alone may be insufficient to interpret the rule. Overlap lets the second chunk retain the preceding sentence, while the first chunk can carry the opening portion of the next sentence if chunk size and splitting rules allow.

### Preserve Conditions, Exceptions, and Cross-References

Policy documents often rely on phrasing like "conditions," "except where," "unless," "per section X," or "the following steps." If the explanation and the exception are separated, answers may omit critical limitations. Overlap lowers the risk of severing these links right at a boundary.

### Improve Retrieval When Questions Target Boundary Regions

A user might ask about a sentence near the end of one section that relies on the opening sentence of the next section to make sense. When that boundary text appears in both chunks, the odds that a single retrieved hit contains sufficient context increase.

Overlap is especially helpful when source data is long prose, parsers cannot preserve section structure cleanly, or questions frequently span adjacent sentences. When documents have clear headings and paragraph boundaries, structure-aware splitting can reduce the need for large overlaps.

## 3. Trade-Off: Overlap Increases Storage and Cost

Every repeated token must still go through the embedding step and be stored in the vector store as part of another chunk. Thus, overlap increases total tokens processed and total vectors managed.

For a document of length (L) tokens, chunk size (C), and overlap (O), the stride is (C-O). Ignoring trailing partial-chunk effects and boundary adjustments, the approximate number of chunks is:

\[
N \approx \left\lceil \frac{L}{C-O} \right\rceil
\]

Total tokens packed into chunks are roughly (N \times C). For a sufficiently long document, the data expansion factor compared to zero-overlap splitting can be estimated as:

\[
F \approx \frac{C}{C-O}
\]

The approximate relative overhead is:

\[
Overhead \approx \frac{O}{C-O}
\]

For example, with 500-token chunks and a 100-token overlap:

- Stride is 400 tokens.
- Token processing factor is roughly (500/400 = 1.25).
- Overhead is roughly 25% compared to zero-overlap splitting on long documents.

| Max Chunk (C) | Overlap (O) | Stride (S) | Approx. Token Factor | Approx. Overhead |
|---:|---:|---:|---:|---:|
| 500 | 0 | 500 | 1.00× | 0% |
| 500 | 50 | 450 | 1.11× | 11.1% |
| 500 | 100 | 400 | 1.25× | 25% |
| 500 | 150 | 350 | 1.43× | 42.9% |
| 500 | 250 | 250 | 2.00× | 100% |

These are estimates for uniform splitting. Real costs also depend on how the splitter respects boundaries, document lengths, trailing chunks, embedding pricing, metadata, and backend storage. If documents are re-ingested repeatedly or versioned heavily, overlap overhead can compound noticeably.

## 4. How Does Overlap Affect Retrieval and Top-K?

Overlap can raise the likelihood that a single chunk holds enough context, but it also makes adjacent chunks look similar. When a user asks a question, vector search may return multiple near-duplicate chunks from the same document.

For example, `topK=5` might return:

| Rank | Chunk | Content |
|---:|---|---|
| 1 | `policy#chunk-08` | Refund conditions and opening of exceptions |
| 2 | `policy#chunk-09` | Repeated tail of chunk 08 plus continuation |
| 3 | `policy#chunk-07` | Content closely preceding chunk 08 |
| 4 | `faq#chunk-03` | Related answer from FAQ |
| 5 | `guide#chunk-12` | Supplementary guide |

Three of the top five slots may go to essentially the same passage. The model receives repeated tokens rather than three independent pieces of evidence. This reduces source diversity, raises prompt cost, and can crowd another document with critical details out of top-k.

Warning signs to watch:

- Multiple consecutive hits share the same `source_id` and adjacent chunk indices.
- High textual overlap across returned results.
- Increasing overlap yields no corresponding improvement in relevant source recall.
- Prompts contain repeated passages while other sources are left out.
- Context token usage grows faster than answer quality improves.

You can mitigate this by tuning overlap, making chunks more structural, deduplicating results, or capping max chunks per document. However, do not blindly discard all chunks from the same source: a question may legitimately require multiple distinct sections of one document. Deduplicate based on content and position ranges, not solely on `source_id`.

## 5. Choosing Overlap by Document Type

Decide overlap based on the risk of losing boundary context and how users query the corpus. Avoid applying a single value across every content type.

| Document Type | Preferred Splitting Approach | Overlap Considerations |
|---|---|---|
| Policies and procedures | Keep sections, conditions, exceptions, and lists intact | A small overlap between adjacent paragraphs can help if sentence links must hold |
| Technical documentation | Split by headings, procedural steps, and examples | Retain lead-in explanations or pre/post-conditions around steps |
| FAQ | Keep question and answer together as one unit | Usually no large overlap needed between independent FAQ pairs |
| Source code | Split by class, method, or logical block | Retain signatures, class names, or required comments; avoid cutting inside syntax |
| Tables | Keep headers, units, and related rows | Repeating headers for subsequent row groups is more useful than pure token overlap |
| OCR text | Split by paragraphs after cleaning recognition errors | Small overlap can soften the impact of broken paragraph boundaries |
| Multilingual documents | Preserve sentence and section boundaries per language | Measure tokens with the actual tokenizer; never derive overlap from character count |

For tables, repeating column headers in each chunk is far more useful than repeating the last few tokens of the prior chunk. For source code, keeping an entire method or syntactic block intact beats mechanical slicing. For FAQs, a complete Q&A pair is the natural retrieval unit; overlapping across unrelated FAQs only adds noise.

## 6. Choosing Chunk Size and Overlap Together

Overlap cannot be chosen independently of chunk size. If chunks are tiny, a 100-token overlap can consume most of the useful content. If chunks are huge, a 100-token overlap may be too small to bridge needed context. Consider the overlap-to-chunk ratio:

\[
r = \frac{O}{C}
\]

This ratio helps compare configurations with different chunk sizes, though it is not the sole quality criterion. Two configurations with the same ratio can perform differently because document structure and semantic boundaries differ.

A practical selection workflow:

1. Pick an initial chunk size based on the embedding model's limit and document structure.
2. Establish a baseline with zero or minimal overlap.
3. Test several increasing overlap levels—such as 5%, 10%, and 20% of chunk size—where appropriate for the data type.
4. Measure chunk count, ingestion tokens, storage footprint, and chunk duplication rate.
5. Run a benchmark question set to measure recall, top-k precision, source diversity, and answer quality.
6. Weigh generation latency and cost against quality gains.
7. Select the configuration that meets business requirements at acceptable cost and duplication levels.

The percentages in this experiment flow are starting points for comparison, not universal rules. For well-structured corpora, a zero-overlap baseline may already suffice. For long prose with heavy cross-references and imperfect parser boundaries, higher overlap can be worth testing.

## 7. Combining Overlap With Semantic Boundaries

Fixed-token splitting makes size easy to control, but can cut mid-sentence or mid-section. Structure-based splitting preserves meaning, yet a long section can exceed model limits. A consistently effective strategy combines both:

1. Split documents along major structural units such as headings, sections, paragraphs, table rows, or methods.
2. Merge adjacent small units until approaching the target chunk size.
3. If a unit exceeds the limit, split further by sentences or smaller paragraphs.
4. Apply overlap at boundaries where semantic continuity is still at risk.
5. Re-verify token counts with a tokenizer matching the embedding model.

```mermaid
flowchart TD
    A[Normalized document] --> B[Split by headings and structure]
    B --> C{Unit within token limit?}
    C -->|Yes| D[Merge related units]
    C -->|No| E[Split by sentences or paragraphs]
    D --> F[Assess semantic boundaries]
    E --> F
    F --> G[Add selective overlap]
    G --> H[Count tokens and verify metadata]
    H --> I[Embed and save to VectorStore]
```

Selective overlap means repeating content only when a boundary risks breaking a necessary relationship. For example, carry a definition sentence into the start of the next chunk, repeat table headers, or include the section heading with opening text. This reduces redundant tokens compared to applying fixed overlap across every boundary indiscriminately.

## 8. Implementing in Spring AI

Spring AI provides components for reading documents, splitting them, and persisting `Document`s into a `VectorStore`. `TokenTextSplitter` can split by token size, though exact APIs and overlap configuration support must be verified against your Spring AI version. Never assume every version of `TokenTextSplitter` exposes an overlap setting or uses your provider's exact tokenizer.

If the built-in splitter does not satisfy your overlap policy, build a custom chunker or transformer step. The example below expresses an application-level policy; `TokenCounter` and `TokenSlicer` are application-defined abstractions, not built-in Spring AI APIs:

```java
record ChunkingPolicy(int maxTokens, int overlapTokens) {
    ChunkingPolicy {
        if (maxTokens <= 0) {
            throw new IllegalArgumentException("maxTokens must be positive");
        }
        if (overlapTokens < 0 || overlapTokens >= maxTokens) {
            throw new IllegalArgumentException(
                "overlapTokens must be >= 0 and < maxTokens"
            );
        }
    }

    int stride() {
        return maxTokens - overlapTokens;
    }
}

interface TokenCounter {
    int count(String text);
}

interface TokenSlicer {
    String slice(String text, int startToken, int endToken);
}
```

A sliding token-window algorithm can be described as follows:

```text
tokens = tokenize(documentText)
start = 0

while start < tokens.length:
    end = min(start + maxTokens, tokens.length)
    chunk = tokens[start:end]
    emit(chunk)

    if end == tokens.length:
        break

    start = end - overlapTokens
```

In production code, also handle sentence/paragraph boundaries, empty text, overly short trailing chunks, metadata, and the tokenizer's ability to decode tokens cleanly back into text. Do not slice Java strings by character indices and call it token overlap. If using a byte-pair or custom-vocabulary tokenizer, operate on token IDs or through the matching tokenizer library.

When creating a `Document` for each chunk, retain source and positional metadata for traceability:

```java
Map<String, Object> metadata = Map.of(
    "source_id", sourceId,
    "chunk_index", chunkIndex,
    "start_token", startToken,
    "end_token", endToken,
    "overlap_tokens", overlapTokens,
    "section", sectionTitle
);

Document chunk = Document.builder()
    .id(sourceId + "#chunk-" + chunkIndex)
    .text(chunkText)
    .metadata(metadata)
    .build();
```

`start_token` and `end_token` are meaningful relative to the tokenizer used during splitting. If the tokenizer changes, old offsets may no longer align. Store the tokenizer name/version or a `chunking_version` in metadata or ingestion manifests to ensure reproducibility.

For multi-tenant data, metadata such as `tenant_id`, `classification`, `source_id`, and document version must be inherited accurately on every chunk. Overlap must never alter access-control scope; repeated chunks still belong to the same document and must obey the same retrieval filters.

## 9. Reducing Duplication After Retrieval

Even when overlap is needed during ingestion, you do not have to send every similar chunk into the prompt. Add a post-processing step after vector search to improve context diversity.

Common strategies:

- **Content-based deduplication:** normalize text and discard identical or near-identical results.
- **Position-based deduplication:** if two chunks share the same `source_id` and overlap heavily in token range, keep only one or merge the overlapping content.
- **Per-document cap:** set a max chunk count per `source_id`, while allowing higher limits when a query spans multiple sections of the same document.
- **Merge adjacent chunks:** when consecutive chunks from the same source overlap, merge them into one structured passage before adding to the prompt, then re-check the token budget.
- **Reranking and diversity:** rerank by relevance while encouraging diverse content or sources.

Simple logic example:

```text
results = vectorSearch(query, candidateK)
ranked = rerank(query, results)
selected = []

for candidate in ranked:
    if overlapsTooMuchWithSelected(candidate):
        continue
    if sourceLimitReached(candidate.sourceId):
        continue
    selected.add(candidate)
    if selected.size == finalK:
        break
```

This is pseudocode describing a post-processing policy, not a specific Spring AI API. Define duplication thresholds by content type. For FAQs or short passages, two chunks might look textually similar while carrying different answers; overly aggressive deduplication can discard valid evidence. For adjacent overlapping chunks from the same document, comparing original offsets is generally more reliable than comparing embedding similarity alone.

## 10. Evaluating Overlap Configurations

You cannot conclude one overlap setting is better merely from chunk counts or reading a handful of samples. Build a question set with ground-truth answers and sources, then compare configurations on the same dataset.

Metrics to track:

| Metric | Meaning | What to Watch |
|---|---|---|
| Recall@k | Share of questions whose ground-truth source appears in top-k | Does overlap help locate supporting passages? |
| Precision@k | Share of top-k results genuinely relevant | Does it introduce noisy or repeated chunks? |
| Context diversity | Content or source variety inside the context | Are top-k slots dominated by adjacent chunks? |
| Duplicate ratio | Share of repeated content across selected chunks | Does overlap produce near-duplicate hits? |
| Answer faithfulness | Extent to which the answer is backed by sources | Are boundary conditions or exceptions missed? |
| Citation coverage | Share of key claims backed by citations | Are cited sources complete and accurate? |
| Tokens per request | Average and p95 context tokens | How much does prompt cost increase? |
| Latency | Retrieval and generation latency | Does post-processing/dedup add noticeable delay? |

Keep the embedding model, vector store, prompt, `topK`, and question set constant across runs; vary only chunk size or overlap per experiment. Changing multiple factors at once makes it hard to tell which change caused an improvement.

Example experiment matrix:

| Configuration | Chunk Size | Overlap | Objective |
|---|---:|---:|---|
| A | 500 tokens | 0 | Baseline |
| B | 500 tokens | 50 | Small overlap |
| C | 500 tokens | 100 | Moderate overlap |
| D | 500 tokens | 150 | Measure benefit vs. cost of heavier repetition |

These values are only an experiment-design example, not default recommended settings. Choose sizes suited to your actual embedding model and document types. When comparing runs, report answer quality, ingestion tokens, vector counts, context tokens, cost, and latency together.

## 11. Common Mistakes

- **Setting overlap too large:** tiny strides cause chunk counts and tokens to balloon; retrieval results become near-duplicates.
- **Specifying overlap in characters instead of tokens:** fails to reflect embedding model and tokenizer limits.
- **Applying the same overlap to all document types:** FAQs, tables, source code, and prose have different semantic boundaries.
- **Dropping positional metadata:** makes it hard to tell whether two chunks genuinely overlap on the source text.
- **Letting one document dominate top-k:** context loses diversity and may crowd out independent sources.
- **Over-aggressive deduplication:** can strip out distinct content that happens to come from the same source.
- **Omitting overlap from ingestion cost estimates:** underestimates embedding bills and vector store capacity.
- **Skipping answer-level evaluation:** better Recall@k does not automatically improve answer accuracy or citation quality.
- **Changing chunking strategy while keeping old vectors:** vector store data no longer reflects the new configuration; perform a controlled re-index.

## 12. Workflow for Spring AI RAG Projects

When designing overlap for a knowledge repository, proceed step by step:

1. Identify your embedding model, tokenizer, input limit, and target chunk size.
2. Classify documents by structure and user query patterns.
3. Establish a structure-based baseline with zero or minimal overlap.
4. Choose experimental token overlap levels, ensuring (0 \le O < C).
5. Persist `source_id`, `chunk_index`, offsets, chunking version, and access-control metadata on every chunk.
6. Measure chunk count, ingestion tokens, storage size, and duplication rate.
7. Run retrieval evaluation with ground-truth questions, including queries spanning chunk boundaries.
8. Check whether top-k is dominated by adjacent chunks; test deduplication or merging if needed.
9. Evaluate answer quality, citations, context tokens, latency, and cost.
10. Lock configurations per document type, version them, and re-index safely whenever rules change.

Overlap is a tool for reducing lost context at chunk boundaries. Chosen with evidence, it keeps necessary conditions and explanations intact in retrieved passages. Used excessively, it inflates tokens, storage, vector counts, and redundant hits. A strong design combines semantic boundaries, modest overlap, positional metadata, and post-retrieval diversity controls.

## 13. Self-Check

1. If chunk size is 500 tokens and overlap is 100 tokens, what is the stride in fixed-window splitting?
2. Why can overlap help preserve context while simultaneously reducing top-k diversity?
3. For data tables, why is repeating headers often more helpful than repeating the trailing tokens of the prior chunk?
4. Which metadata fields help determine whether two chunks overlap on the same source document?
5. Besides Recall@k, what metrics should you track to evaluate quality-versus-cost trade-offs?
6. Why should you not assume every version of `TokenTextSplitter` supports configuring overlap?
