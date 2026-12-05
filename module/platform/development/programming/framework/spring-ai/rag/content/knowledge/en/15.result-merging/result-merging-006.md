# Limiting Passages Per Source to Prevent One Source from Dominating

In a **SPRING_AI_RAG** application, a single question can retrieve multiple chunks from the same document, the same knowledge base, or the same source system. If you simply take the highest-scoring results, a source with many semantically close chunks or dense chunking can occupy most of the context. The model then sees repeated passages from a single source while missing complementary perspectives from other sources.

A per-source cap is a rule limiting how many chunks are retained from the same source in the final result set. This rule increases evidence diversity, reduces repetition, and leaves room for independent sources. However, a cap does not automatically make answers more accurate. If set too low, the system may discard passages containing additional conditions, exceptions, or critical details within an authoritative document.

To use a cap effectively, clearly define what a "source" is, at which stage to apply the limit, how to rank and backfill results, and how to evaluate post-merge quality. This lesson presents those decisions and how to organize result processing in a Spring AI pipeline.

## 1. Why Can One Source Dominate Results?

A vector store typically holds many chunks generated from the same document or data source. During retrieval, adjacent chunks can simultaneously score high similarity and appear consecutively in top-k.

For example, an 80-page guide is split into 200 chunks. A question about authentication configuration might return 7 chunks from that guide, while a security policy and a separate FAQ have only one chunk each. Although all three sources are useful, the initial result list is dominated by the long guide.

Common causes include:

- **Uneven chunk counts:** long documents or frequently ingested sources have more chances to appear in top-k.
- **Large chunk overlap:** consecutive chunks repeat large portions of text, producing many near-identical hits.
- **Repeated content across pages:** headers, footers, introductions, or boilerplate clauses repeat across multiple chunks.
- **One source covering many terms:** overview documents may contain many query-related keywords and claim multiple slots.
- **Different indexing density:** a source split into smaller chunks generates more candidate vectors than one with larger chunks.
- **Broad queries:** general questions can match many sections within a single large source.

If the entire top-k is sent into the prompt, the context can end up containing multiple passages stating the same point. This consumes tokens and leaves independent evidence with fewer chances to appear. The model may also mistake a single repeated point for confirmation by multiple independent sources.

## 2. Define "Source" Before Setting a Limit

A per-source cap is meaningful only when the grouping key (source key) is properly defined. In a RAG system, "source" can refer to several different levels.

| Source Level | Example | Question to Answer |
|---|---|---|
| Chunk | An embedded passage | Do duplicate chunks need removal? |
| Document | A PDF, wiki page, or guide record | At most how many chunks may one document contribute? |
| Document group | A policy suite, product guide set, or FAQ collection | Is one document group occupying most results? |
| Source system | SharePoint, internal wiki, business database | Is one source system crowding out others? |
| Publisher/owner | Issuing authority, product team, or content-owning unit | Do we need diversity across independent owners? |
| Retrieval channel | Vector search, keyword search, database lookup | Is one retriever contributing too many results to the merged list? |

Distinguish **content source** from **retrieval channel**. A chunk from a policy document may be retrieved by both vector search and keyword search. The content source remains that policy document, even though it surfaced through two channels. Conversely, a single vector store can contain documents originating from multiple distinct source systems.

Depending on the problem being solved, the cap can apply by:

- `document_id` to limit chunks from the same document.
- Normalized `source_id` or `source_uri` to limit by content source.
- `collection_id` to limit by group or repository.
- `retriever_id` to limit contributions from each retrieval channel.

A system can enforce multiple levels simultaneously, such as at most 2 chunks per document and at most 5 chunks per collection. Never use a generic metadata field like `source` without specifying which level it represents.

### 2.1. Designing a Stable Source Key

Each chunk's metadata should carry consistent source identifiers:

```text
document_id: policy-retention-v4
source_id: internal-policy-library
collection_id: compliance
source_uri: https://knowledge.example/policies/retention
retriever_id: vector-main
chunk_id: policy-retention-v4-section-3-02
```

If capping by document, use `document_id`. If capping by source system, use `source_id`. Do not use raw URLs if URLs may contain query parameters, anchors, or path variants pointing to the same document. Normalize URLs or assign stable source IDs from the ingestion pipeline.

Do not lump all chunks missing metadata into a group keyed `unknown`. Doing so lets one unattributed chunk cause the cap to drop all remaining unattributed chunks. Nor should you silently treat every chunk missing a source key as its own separate source, because that defeats the cap. Define a clear policy for missing-source data: reject publishing the chunk, route it to a metadata-remediation queue, or handle it in a separate monitored group.

## 3. How Does a Per-Source Cap Work?

Suppose retrieval returns ranked candidates:

| Rank | Chunk | Source | Illustrative Score |
|---:|---|---|---:|
| 1 | A-01 | Document A | 0.94 |
| 2 | A-02 | Document A | 0.92 |
| 3 | A-03 | Document A | 0.90 |
| 4 | B-01 | Document B | 0.89 |
| 5 | C-01 | Document C | 0.88 |
| 6 | B-02 | Document B | 0.86 |
| 7 | D-01 | Document D | 0.84 |

With a limit of at most 2 chunks per document, the algorithm scans in rank order and keeps the highest-ranked chunks until a source reaches its cap. The output can include A-01, A-02, B-01, C-01, B-02, and D-01. A-03 is dropped because Document A has reached the limit.

Crucially, the cap operates on a ranked candidate list, and the relative order of retained results must remain meaningful. If multiple retrievers contribute scores on different scales, merge or normalize rankings before applying a global cap.

### 3.1. Hard Cap vs. Soft Cap

A **hard cap** sets an absolute maximum count. Once a source reaches the cap, every subsequent chunk from that source is excluded from the current result set.

For example: at most 2 chunks per document. This approach is simple, easy to test, and effective for bounding tokens or reducing repetition.

A **soft cap** sets a target or priority threshold. The system favors sources under quota, yet can still accept extra chunks from a source if other sources lack strong evidence or the additional chunk adds essential value.

For example: prefer at most 2 chunks per source; if a third result from a source contains a required exception and no other source covers it, allow it per policy.

A soft cap requires clear criteria so exceptions do not become a default bypass. Log reasons for exceeding the cap and monitor the cap-override rate in production.

### 3.2. Document-Level Cap vs. Source-Level Cap

These two approaches address different forms of concentration:

- A document-level cap prevents a single long file from occupying many slots.
- A source-system cap prevents a large document repository from dominating the context even across many distinct files.

For instance, a knowledge base has 30 documents on the same product. A cap of 2 chunks per document can still put 20 chunks from that knowledge base into the results. If the goal is diversity across source systems, add a cap at the collection or source-system level.

Conversely, if a question requires deep analysis of a single policy, an overly tight source-system cap can drop clauses needed for synthesis. Choose cap levels according to query goals and evidence structure.

## 4. At Which Stage Should the Cap Be Applied?

Limits can be enforced at multiple points. Each point impacts recall, diversity, and cost differently.

### 4.1. Before Merging Results

Each retriever can limit how many chunks it contributes before sending results to the merger. This keeps a high-volume retriever under control early on.

However, a per-retriever cap does not guarantee content-source diversity. A single retriever can still return multiple chunks from the same document. If the issue is Document A dominating, cap by `document_id` or `source_id` inside that branch.

### 4.2. After Merging and Ranking

This is generally the right place to apply a global cap:

1. Fetch candidates from retrievers.
2. Merge results into a unified ranking.
3. Deduplicate identical chunks or identical content.
4. Apply document/source caps.
5. Select up to the target number of chunks for the context.

This lets the cap consider all candidates rather than inspecting each branch in isolation. However, it requires a meaningful unified ranking. If similarity scores from two different vector stores are on different scales, do not sort directly by raw score.

### 4.3. When Building Context for the Chat Model

An application can retain the raw retrieval list for evaluation and then apply the cap when selecting the final context. This allows comparing multiple cap policies without re-querying the vector store.

However, if the retrieval list was already cut to a very small top-k, post-processing cannot recover sources that were never fetched. Over-fetch a sufficiently wide candidate pool before capping while keeping retrieval limits and cost under control.

## 5. Merging Rankings Across Retrievers Before Capping

A pipeline can combine vector search, keyword search, and business data sources. Retriever scores may not share the same scale. For example, a cosine similarity of 0.82 cannot by default be compared directly with a BM25 score of 12.4.

One option is rank-based merging instead of summing raw scores directly. Reciprocal Rank Fusion (RRF) is a common method:

```text
RRF(d) = Σ [ 1 / (k + rank_i(d)) ]
```

Where `rank_i(d)` is the rank of the document or chunk in retriever `i`, and `k` is a constant dampening positional differences. Standardize whether the merge unit is chunk, document, or source.

After merging:

- Use stable IDs to recognize the same chunk returned by multiple retrievers.
- Do not merge two chunks with different content simply because they share a URL or document.
- Record which retrievers found each result for analysis.
- Apply caps by content source and, if needed, separate caps by retrieval channel.

A chunk appearing across multiple retrievers can serve as a ranking reinforcement signal, but it does not count as multiple independent pieces of evidence. When measuring how many sources corroborate a claim, count independent content sources rather than how many retrievers returned the same chunk.

## 6. Handling Duplicates Before and After Capping

Duplicates can take several forms:

- The same chunk returned by both vector search and keyword search.
- Two heavily overlapping chunks from the same document.
- The same passage copied into two documents.
- An FAQ page repeating content from the primary policy.
- Different versions containing nearly identical text.

Run deduplication before capping at the chunk-identifier level so the same chunk does not consume quota multiple times. Afterward, check for semantic duplicates within the same source or across sources.

Do not delete every similar passage. Two passages may share wording while one adds an extra condition or exception. Wrongly removing it can strip critical details from the answer.

For versioned documents, deduplication must inspect version and effective status. Never merge a current chunk with an outdated chunk and inadvertently retain expired content.

## 7. Choosing Quotas Based on Evidence Quantity and Quality

No single fixed cap fits every question. Caps should depend on context size, available sources, question complexity, and evidence requirements.

Several principles:

- Simple factual questions may need only 1–2 chunks from one trusted source.
- Comparison questions should reserve space for each subject or relevant source.
- Questions synthesizing multiple clauses may need several chunks from the same document.
- Questions requiring independent verification must prioritize independent sources rather than multiple chunks from one source.
- Questions lacking enough independent sources should not fabricate artificial diversity by lowering result quality.

Quotas can be tuned by question type or context budget. For example:

| Request Type | Cap Policy to Try |
|---|---|
| Asking about a specific rule | Low document-level cap; retain passages with direct evidence |
| Comparing multiple products | Allocate quotas per product or source group |
| Synthesizing multiple clauses | Allow multiple chunks from the same document when needed to preserve conditions |
| Cross-verification | Cap chunks per source and require multiple independent content sources |
| Error code / API lookup | Prioritize exact matches; use cap only to remove repetition |

These are design directions to experiment with, not default constants. Measure on real question sets and record the request type when selecting quotas.

### 7.1. Weighted Quota Allocation

Some sources carry higher authority or better domain fit. Different quotas can be assigned by policy:

- Approved policy documents: up to 3 chunks.
- Guideline documents: up to 2 chunks.
- Reference articles: up to 1 chunk.

However, a higher quota does not mean that source always overrides all other evidence. Ranking must still account for relevance, scope, and effective dates. Never use source trustworthiness to ignore conditions or contradictions.

If an authoritative source is required to answer legal or business questions, clearly define the canonical source and how to handle gaps when that source lacks coverage. Do not force equal counts between canonical and reference sources when the two play different roles.

## 8. Java Example of a Per-Source Cap Algorithm

Spring AI represents retrieval results as `Document` objects, whose metadata can hold `document_id`, `source_id`, and citation fields. Capping can be implemented in a post-processing layer once you have a ranked candidate list.

The following example assumes the input list is already sorted best-first. Scores and ranks are wrapped in an application-defined data type:

```java
public record RankedChunk(
        Document document,
        double score,
        int rank) {
}

public List<RankedChunk> limitPerSource(
        List<RankedChunk> rankedChunks,
        int maxPerSource,
        int maxResults) {

    if (maxPerSource < 1 || maxResults < 1) {
        throw new IllegalArgumentException("Limits must be positive");
    }

    Map<String, Integer> sourceCounts = new HashMap<>();
    List<RankedChunk> selected = new ArrayList<>();

    for (RankedChunk candidate : rankedChunks) {
        Object rawSourceId =
                candidate.document().getMetadata().get("source_id");

        if (rawSourceId == null || rawSourceId.toString().isBlank()) {
            throw new IllegalStateException(
                    "Missing source_id for document "
                    + candidate.document().getId());
        }

        String sourceId = rawSourceId.toString();
        int count = sourceCounts.getOrDefault(sourceId, 0);

        if (count >= maxPerSource) {
            continue;
        }

        selected.add(candidate);
        sourceCounts.put(sourceId, count + 1);

        if (selected.size() >= maxResults) {
            break;
        }
    }

    return List.copyOf(selected);
}
```

The algorithm iterates from highest-ranked to lowest-ranked. Once a source hits its limit, further chunks from that source are skipped; chunks from other sources can still be retained within the result budget.

This is application-defined post-processing code, not a built-in Spring AI cap API. If the input is not yet ranked, sort by scores on a common convention or apply rank fusion first. Never sort directly using raw scores from disparate retrievers.

### 8.1. Multi-Level Capping

If you need simultaneous limits by document and collection, track two counters:

```java
Map<String, Integer> documentCounts = new HashMap<>();
Map<String, Integer> collectionCounts = new HashMap<>();

// Each candidate is accepted when:
// documentCounts[documentId] < maxPerDocument
// and collectionCounts[collectionId] < maxPerCollection.
```

In implementation, validate required metadata before incrementing counters. Define explicit behavior when `document_id` or `collection_id` is missing; do not infer a fallback key that could accidentally lump distinct sources together.

### 8.2. Preserving Source Information for Citations

Capping only changes which chunks are selected. Each remaining chunk must retain its source metadata, location, version, and ID for citation generation. Never keep only plain text after capping and discard source mappings.

When the chat model generates an answer, the application should build citation IDs from the selected list and verify that every citation points to the right chunk and source. Chunks dropped by the cap must never appear in the answer's citations.

## 9. Combining Caps with QuestionAnswerAdvisor and Retrieval Augmentation

Spring AI advisors help wire retrieval to the chat model, though a per-source cap policy may require a dedicated post-processing step.

Three common patterns exist:

1. **Post-processing before advisor/context:** the application calls the retriever or vector store itself, applies the cap, and passes selected documents into context.
2. **Custom retriever:** retrieval, merging, deduplication, and capping happen inside the retriever component so the advisor receives controlled results.
3. **Retrieval Augmentation pipeline:** organize retrievers and post-processing steps as separate components, then feed the final document set into the augmentation step.

Do not assume `QuestionAnswerAdvisor` natively supports per-source capping if your version's API lacks that option. If a default advisor retrieves and injects all results into the prompt before the application can intervene, downstream capping cannot shrink the context. Place the cap at the exact boundary before documents are sent to the chat model.

General flow:

```mermaid
flowchart TD
    A["Question"] --> B["Retrievers"]
    B --> C["Per-channel candidate sets"]
    C --> D["Rank fusion"]
    D --> E["Deduplicate"]
    E --> F["Cap by document/source"]
    F --> G["Scope and evidence check"]
    G --> H["Select context and preserve citations"]
    H --> I["Chat model"]
    I --> J["Verified answer"]
```

When using a custom retriever, ensure security and tenant filters run before content enters the merging step. A per-source cap is a quality and diversity rule; it does not replace authorization filters.

## 10. Never Let Caps Drop Essential Evidence

An overly low cap can cause errors such as:

- Keeping an overview passage while dropping the passage with exceptions.
- Dropping condition explanations in an adjacent chunk.
- Having too few chunks to compare two versions or two products.
- Keeping only one source even when the question demands independent verification.
- Keeping multiple different sources that are merely copies of the same content.

Therefore, do not apply a single rigid cap across every question type. Conditional policies work better:

- For questions needing a single fact, a low cap reduces repetition.
- For questions synthesizing multiple items from one document, allow raising the per-document cap.
- For comparison questions, allocate quotas per item being compared.
- For verification questions, require independent content sources and verify they are genuinely independent.
- When evidence is still lacking, perform targeted follow-up retrieval or state the limitation instead of silently loosening caps uncontrollably.

A helpful practice is storing both the raw retrieval list and the post-cap context list. When an answer is wrong, you can see whether the needed chunk was never retrieved or was dropped by the cap.

## 11. Evaluating Per-Source Cap Effectiveness

You cannot conclude a cap is good merely because the number of sources in context increased. Evaluate diversity, evidence coverage, and answer quality together.

### 11.1. Metrics to Monitor

| Metric | Meaning |
|---|---|
| Max source share | Largest fraction of chunks coming from a single source |
| Distinct source count | Number of distinct content sources in the result set |
| Source concentration (HHI) | Concentration of chunk distribution across sources |
| Effective source count | Effective number of sources derived from concentration |
| Duplicate rate | Percentage of duplicate or near-duplicate chunks |
| Evidence coverage | Percentage of required aspects supported |
| Recall@k / nDCG | Ability to find and rank evidence |
| Citation diversity | Diversity of sources cited in the answer |
| Answer correctness | Accuracy of the final answer |
| Context token count | Number of tokens placed into the prompt |
| Latency and cost | Latency and cost of retrieval/post-processing/generation |

Source `i`'s share can be computed as:

```text
share_i = number of chunks from source i / total selected chunks
```

Herfindahl–Hirschman Index (HHI) over the chunk distribution:

```text
HHI = Σ share_i²
Effective source count = 1 / HHI
```

High HHI indicates results are concentrated in few sources. Effective source count is a way to interpret effective diversity, not the count of verified independent sources. Two documents copying the same policy may still represent only a single content evidence source.

### 11.2. Comparing Cap Configurations

Benchmark using the same question set across configurations:

- No cap.
- Cap of 1 chunk per document.
- Cap of 2 chunks per document.
- Cap of 3 chunks per document.
- Document cap combined with collection cap.
- Soft cap with exceptions for complementary evidence.

Hold the corpus, embeddings, retrievers, candidate top-k, reranker, and prompt constant. Evaluate per question slice, especially questions requiring multiple passages from the same document.

Do not compare source counts alone. If a cap increases diversity while hurting evidence coverage or answer correctness, that configuration is unsuitable. The goal is cutting unnecessary repetition while retaining sufficient evidence.

### 11.3. Auditing Failure Cases

For every incorrect answer, check:

1. Did the required chunk appear in the raw retrieval list?
2. Was that chunk mistakenly deduplicated?
3. Was the chunk dropped because its source hit the cap?
4. Which source level was the cap applied to?
5. Did any alternative source contain the same evidence?
6. Did the post-cap context still retain sufficient conditions, exceptions, and scope?
7. Did the chat model properly use the remaining chunks?

If a required chunk was dropped by the cap, raise the cap for that question type, change the source-grouping level, or add a targeted follow-up retrieval step. Never raise the global cap blindly before identifying the cause.

## 12. Observability and Operations

In every request, record enough metadata to reproduce selection decisions:

- Candidate counts before and after merging.
- Number of duplicate chunks removed.
- Number of chunks dropped at each cap level.
- Source key and retained chunk count per source.
- Ranks/scores before and after merging.
- Final chunk count and context token count.
- Override reason when using a soft cap.
- Citation IDs and sources passed to generation.

Avoid logging full document contents or sensitive data unnecessarily. Use document IDs, chunk IDs, protected source keys, and aggregate counts; restrict log access and retention per application policy.

Watch for trends:

- One source consistently holds a large share across many question types.
- The cap drops many high-relevance chunks.
- Final result counts fall below the context budget due to lack of other sources.
- Rate of answers missing conditions rises after enabling the cap.
- One retriever contributes too many results in a multi-source pipeline.
- Cost decreases, yet citation accuracy or evidence coverage drops as well.

Whenever chunk size, overlap, data sources, top-k, or the reranker changes, source distributions can shift. Re-evaluate caps rather than keeping a limit tuned on an old corpus.

## 13. Implementation Workflow

Implementation can follow this sequence:

1. Identify the source level to limit: document, collection, source system, or retriever.
2. Add stable source keys to every chunk's metadata.
3. Measure source distribution in current retrieval outputs to diagnose concentration.
4. Pick a sufficiently wide candidate top-k and define rank-merging rules.
5. Deduplicate by ID and content before applying the cap.
6. Apply the cap after unified ranking or per branch depending on the goal.
7. Preserve citation metadata and log chunk drop reasons.
8. Measure evidence coverage, recall, source concentration, and answer correctness.
9. Tune caps by question type and context budget.
10. Monitor cap-override rates, missing-evidence errors, and cost after deployment.

In a Spring AI pipeline, `Document` metadata is the natural place to store document and source identifiers; chunk capping is typically implemented as a post-processing step or inside a custom retriever. Place this step after a comparable ranking is established and before documents are assembled into the prompt. Caps make context more diverse, but they only add value when sources are accurately identified, evidence remains complete, and impact is verified with data.
