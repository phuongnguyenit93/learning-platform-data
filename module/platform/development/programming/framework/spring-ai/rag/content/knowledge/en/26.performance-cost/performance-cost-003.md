# Tuning topK, Chunk Size, and Context Tokens

In a **SPRING_AI_RAG** application, the performance and cost of a RAG request depend heavily on three closely coupled decisions: chunk size, number of retrieved results (`topK`), and the token budget reserved for context sent to the chat model. Chunks that are too small can lose surrounding context; chunks that are too large can carry irrelevant content. A low `topK` can miss necessary evidence, while a high `topK` can feed noisy passages into reranking and generation. A context token budget that is too tight leaves out evidence, whereas one that is too wide raises cost, latency, and the risk of unfocused answers.

There is no single optimal set of values for every question type and every corpus. You must tune all three parameters based on a labeled question set, document characteristics, model context window, vector store constraints, and quality goals. This lesson explains how to understand each parameter, how they interact, how to measure their effects, and a repeatable tuning workflow for Spring AI pipelines.

## 1. Viewing All Three Parameters Within One Pipeline

A RAG pipeline typically consists of these steps:

1. Ingest documents and normalize content.
2. Split documents into chunks.
3. Generate embeddings and store chunks with metadata in the vector store.
4. Receive a question and generate a query embedding.
5. Retrieve `topK` candidates.
6. Deduplicate, expand context, or rerank.
7. Select evidence within the token budget.
8. Send the prompt and evidence to the chat model.
9. Generate the answer and citations.

The three parameters sit at different points:

| Parameter | Decision | Primary impact |
|---|---|---|
| Chunk size | How much content each vector represents | Evidence granularity, local context, total vector count |
| topK | How many chunks are fetched from the retriever | Recall, noise, retrieval/reranking cost |
| Context token budget | How many evidence tokens enter the prompt | Completeness, model cost, latency, and focus |

Do not equate `topK` with the final number of passages placed into the prompt. The retriever might fetch 20 candidates, the reranker might select 6 passages, the context assembler might merge adjacent passages, and finally only those fitting within the token budget are kept. Each layer has its own objective.

## 2. Chunk Size Determines Evidence Granularity

Chunk size is the amount of content kept in one indexed unit. Depending on the splitter, size may be measured in tokens, characters, sentences, paragraphs, or document structure. When evaluating, always specify the unit and counting method.

### 2.1. Chunks Too Small

Small chunks offer some advantages:

- Content usually focuses on a single topic or statement.
- Embeddings are less diluted by unrelated ideas.
- The retriever can pinpoint a specific sentence or fact accurately.
- Each result may consume fewer tokens when added to context.

However, overly small chunks easily lose information needed to interpret the passage:

- A number gets separated from its subject or unit.
- A condition gets separated from the main rule.
- A table row gets separated from column headers.
- Pronouns like "this procedure" lose their clear referent.
- A code snippet gets split between declaration and usage.
- Answering requires many fragmented chunks, increasing result counts and merging overhead.

For example, a chunk containing only "45 days" is not enough to know which log type, tenant, or environment that period applies to.

### 2.2. Chunks Too Large

Large chunks retain rich local context, making them suited for prose that must be read continuously. However:

- One chunk may span multiple topics, making the embedding less focused.
- Relevant content accounts for only a small fraction of the chunk.
- When the retriever returns the chunk, the prompt must carry the unnecessary parts as well.
- Large chunks may overlap heavily in content.
- Vector count drops, but each vector represents a broader semantic region.
- Rerankers and chat models have to process more tokens.

Larger chunks do not necessarily reduce embedding cost proportionally to the drop in vector count. Total text tokens to embed remain nearly unchanged, aside from extra overhead from overlap, repeated content, or per-batch request limits.

### 2.3. Matching Chunking Units to Document Types

| Content type | Chunking approach to consider | Reason |
|---|---|---|
| Policies, regulations | By heading, section, and clause | Preserves conditions, exceptions, and clause numbers |
| How-to guides | By step or group of steps | Preserves sequence and preconditions |
| Code | By class, method, or logical block | Avoids separating declarations from behavior |
| FAQ | By question–answer pair | Keeps direct pairing intact |
| Tables | By row/row group with headers | Preserves columns, units, and notes |
| Long prose documents | By paragraph/heading, then token cap | Keeps context while controlling size |
| Logs or events | By structured record or event group | Preserves timestamps and fields |

Whenever possible, prioritize structural boundaries first and apply size caps afterward. Splitting on a fixed character count can slice sentences, tables, code, or clauses in half.

## 3. Overlap and the Cost of Repeated Content

Overlap is the portion of content repeated between two consecutive chunks. It helps preserve continuity when an important idea lies near a chunk boundary.

For example, if chunk A ends with a condition and chunk B starts with an exception, overlap can ensure at least one chunk captures enough context to preserve their relationship.

Too little overlap can break links between adjacent sections. Too much overlap causes:

- Many nearly identical vectors.
- Higher storage and indexing work.
- `topK` filling up with overlapping chunks from the same document.
- Lower source diversity.
- More context tokens without adding new information.

Do not pick overlap as a fixed percentage without measuring. Test a few levels suited to your document structure, then evaluate evidence coverage, duplicate rate, and cost.

A simple rule of thumb: if a chunk has length C and overlap O, new content per step is roughly C - O. As O approaches C, chunk count grows rapidly. This is only an approximation for sliding-window splitters; structure-aware splitters can produce variable sizes.

## 4. topK Determines Retrieval Candidate Count

`topK` is the maximum number of results requested from the retriever. This value is typically set in Spring AI's `SearchRequest` or the corresponding retriever configuration.

A low `topK` bounds candidate counts and lightens downstream work. Yet if a question requires multiple pieces of evidence, a low `topK` can miss necessary facets or sources.

A high `topK` can improve Recall@k, but often introduces:

- More marginally relevant chunks.
- More duplicate or near-duplicate passages.
- More outdated or out-of-scope documents if filters are insufficient.
- More candidates for the reranker to score.
- More deduplication and filtering work for the context assembler.
- Higher token cost if more passages are kept.

A high `topK` does not guarantee a better answer. If the selected evidence does not improve, extra chunks simply bloat the prompt and can distract the model's attention.

### 4.1. Separating Candidate topK from Final Context K

A pipeline can use three distinct counts:

- Retrieval `topK`: candidates fetched from the vector store.
- Rerank `topN`: candidates passed through the reranker or kept after reranking.
- Context selection: passages or token volume actually passed to the model.

Illustrative example:

| Stage | Count |
|---|---:|
| Vector retrieval | 30 chunks |
| After dedup and metadata validation | 22 chunks |
| After reranking | 8 chunks |
| After context budget selection | 5 chunks |

These numbers are illustrative only. Context selection does not have to depend solely on chunk count; one long passage can consume more tokens than several short ones.

### 4.2. topK Must Work Alongside Filters

If retrieval lacks tenant, ACL, version, or document status filters, raising `topK` increases the chance that an out-of-scope result appears. Security and scope filters must be applied directly at retrieval when the adapter supports it; never rely on a small `topK` to hide a missing or wrong filter.

## 5. Context Token Budget Limits Evidence and Prompts

A model's context window is the total token ceiling a model can handle in one request. This budget must leave room for system/developer instructions, the user question, conversation history, evidence, metadata/citations, tool outputs, and expected output tokens.

General formula:

```text
evidence_budget =
    model_context_limit
    - system_and_developer_tokens
    - conversation_history_tokens
    - current_question_tokens
    - tool_and_format_overhead
    - reserved_output_tokens
    - safety_margin
```

Do not spend the entire context window on retrieved documents. Reserve headroom for actual tokenization differences, template expansion, citations, metadata, and output.

### 5.1. Budget Allocation Example

Suppose a model has a 16,000-token context window. An illustrative request allocation could look like:

| Component | Tokens |
|---|---:|
| System/developer instructions | 1,200 |
| Selected conversation history | 1,500 |
| Current question | 300 |
| Metadata, citations, and format overhead | 500 |
| Safety margin | 1,000 |
| Reserved output | 1,500 |
| **Remaining evidence budget** | **10,000** |
| **Total** | **16,000** |

This is not a universal default. If history grows longer or the answer requires more tokens, the evidence budget must shrink. If the question is standalone, uses no tools, and expects a brief reply, more budget can go to evidence.

### 5.2. Token Count Is Not Character Count

Do not convert characters to tokens using a fixed ratio. Ratios vary by tokenizer and model; diacritics in Vietnamese, source code, JSON, URLs, and identifier strings all have different token densities.

Use a tokenizer matching the target model/provider whenever available. If no tokenizer is available during context selection, use a conservative estimate and keep a safety margin. After calling the model, log actual usage to calibrate your estimator.

### 5.3. Reserved Output Tokens

If you budget only for inputs and forget outputs, requests can be truncated or the model can run out of space to finish answering. Set output caps according to task complexity—such as single-fact lookup, multi-source comparison, or multi-part reporting.

Do not let the model consume the entire remaining context window with overly verbose answers. Output tokens carry both cost and latency.

## 6. How Do the Three Parameters Interact?

Chunk size, `topK`, and context budget are not independent.

### 6.1. Smaller Chunks Often Require More Candidates

When chunks are small, a single answer may be spread across several passages. To gather enough evidence, retrieval may need a larger `topK`. However, increasing `topK` without deduplication can fill most of the list with adjacent chunks.

### 6.2. Larger Chunks Often Require Fewer Candidates but More Tokens

Large chunks can cover more information per hit. A lower `topK` may sometimes suffice, yet each chunk can eat up many context tokens and include irrelevant text.

### 6.3. Context Budget Sets a Practical Ceiling on topK

Even if `topK` is 30, if the evidence budget only fits 5 chunks, the context assembler must filter aggressively. Conversely, enlarging the evidence budget does not require raising `topK` if retrieval already captures the right sources.

### 6.4. Configuration Comparison Example

| Configuration | Chunk size | topK | Evidence budget | Characteristics |
|---|---:|---:|---:|---|
| A | 250 tokens | 20 | 4,000 | Small chunks, many hits, prone to fragmentation |
| B | 600 tokens | 10 | 4,000 | Medium chunks, fewer candidates |
| C | 1,000 tokens | 6 | 4,000 | Large chunks, fewer candidates but long passages |
| D | 600 tokens | 20 | 8,000 | More candidates, can retain more evidence |

These numbers are starting points for designing experiments, not universal recommendations. The best configuration depends on your corpus and query distribution.

## 7. Measure Retrieval Quality Before Optimizing Generation

If answers are wrong because the retriever missed the evidence, tweaking generation prompts or raising output tokens usually will not fix the root cause.

Use a question set with gold evidence to measure:

- Recall@k: does the gold evidence appear within `topK`?
- Precision@k: share of relevant results within `topK`.
- MRR: rank position of the first correct hit.
- nDCG: ranking quality when relevance is graded.
- Facet coverage: are all required parts of the question supported?
- Source/version correctness: are sources authoritative and the right version?
- Duplicate rate: proportion of identical or near-identical hits.
- Context evidence coverage: after filtering to the token budget, is enough gold evidence still retained?

Measure both the retrieval candidate set and the final context. A setup with high Recall@20 can still produce wrong answers if the context selector drops a crucial passage.

## 8. Measure Answer Quality and Cost Together

Optimizing RAG is not just maximizing Recall. Track output metrics as well:

| Group | Metrics |
|---|---|
| Quality | Correctness, groundedness, completeness, citation accuracy |
| Retrieval | Recall@k, MRR, nDCG, facet coverage |
| Tokens | Input tokens, evidence tokens, output tokens |
| Latency | p50, p95 for retrieval, reranking, and generation |
| Cost | Embedding, reranking, input tokens, output tokens |
| Reliability | Timeouts, retries, invalid output, empty retrieval |
| Data | Chunk count, storage, index size, duplicate rate |

Set constraint-based targets—for example, meet minimum groundedness and completeness thresholds first, then minimize p95 latency and average cost. Do not choose the cheapest configuration if it pushes quality below product thresholds.

## 9. Estimating Cost by Component

A RAG request can incur costs across multiple steps:

- Query embedding.
- Vector database reads/searches.
- Keyword search or hybrid retrieval.
- Reranking.
- Context compression or query rewriting.
- Chat model input tokens.
- Chat model output tokens.
- Logging, storage, and network if billed by usage.

A general formula:

```text
cost_per_request =
    query_embedding_cost
    + vector_search_cost
    + reranker_cost
    + prompt_input_token_cost
    + model_output_token_cost
    + other_service_cost
```

If the provider prices per token:

```text
model_cost =
    input_tokens * input_price_per_token
    + output_tokens * output_price_per_token
```

Pull unit prices from the active contract or current provider pricing at measurement time. Do not hardcode prices into benchmarks if they can change by model, region, or tier.

Separate one-time/periodic ingestion costs from online per-request costs. Document chunking and embedding drive ingestion, storage, and index costs; query `topK`, reranking, and context budgets drive per-request serving costs. For total cost of ownership, amortize both across request volume and corpus refresh cycles.

## 10. Choosing topK by Query Type

Not every question needs the same amount of evidence.

| Query type | Initial selection strategy |
|---|---|
| Single-fact lookup | Small `topK`, prefer direct passages |
| Multi-facet question | Larger `topK` or per-facet decomposition |
| Two-version comparison | Ensure retrieval covers both versions being compared |
| Multi-hop | Broader candidate pool, then rerank and verify step-by-step |
| Simple FAQ | Small `topK` if answers usually reside in one passage |
| Ambiguous question | Clarify before retrieval; avoid high `topK` guessing |
| Unanswerable | Use thresholds/abstention; do not raise `topK` indefinitely |

You can build adaptive `topK` policies based on query type, complexity, facet count, or result confidence. However, every adaptive policy must be evaluated on benchmarks to avoid starving harder query classes of candidates.

A simple strategy:

- Single query: small `topK`.
- Multi-facet query: larger `topK` or per-facet retrieval.
- Multi-hop: broad candidates, rerank, then check evidence coverage.
- Low scores or missing facets: optionally run one bounded supplemental retrieval pass.
- Ambiguous query: ask for clarification instead of blindly widening search.

## 11. Reranking, Deduplication, and Diversity Before Spending Tokens

When retrieval `topK` is large, do not send all candidates to the chat model. Use intermediate filtering stages.

### 11.1. Deduplication

Remove identical chunks or chunks with excessive overlap. Deduplication can rely on chunk ID, document ID, content hash, or content similarity.

Do not drop two passages solely because they come from the same document. One document may contain two distinct passages supporting separate facets.

### 11.2. Reranking

A reranker ranks candidates with deeper relevance scoring than embedding similarity alone. You can fetch a wider `topK` from the vector store and rerank down to a smaller `topN`.

Reranking adds cost and latency. Measure whether gains in MRR, nDCG, facet coverage, and answer quality justify that overhead.

### 11.3. Diversity

If `topK` consists entirely of chunks from one document, the answer may lack corroborating sources. You can apply diversity by document, source, or facet, but do not force diversity when a single authoritative source suffices.

One approach is capping the maximum chunks taken from the same document, then rechecking evidence completeness. Diversity is a secondary ranking goal; correctness and source authority still take priority.

### 11.4. Expanding Adjacent Context

If the retriever finds a highly relevant chunk, you can pull preceding/following chunks from the same document to keep conditions or definitions intact. Expansion must respect the same ACL, tenant, and token budget constraints. Never expand automatically into document sections with different permissions.

## 12. Selecting Context Within the Token Budget

The context assembler decides which passages enter the prompt. A sound strategy can:

1. Keep passages that directly support required facets.
2. Keep necessary conditions, exceptions, and definitions.
3. Remove duplicates and merely topically related filler.
4. Prioritize authoritative and current-version sources.
5. Add corroborating sources if budget remains.
6. Stop once the evidence budget is reached.
7. Log why passages were dropped and which facets remain uncovered.

Do not simply sort by similarity and truncate the tail. If a facet is only supported by a lower-ranked passage, truncating strictly by top rank can drop a critical part of the answer.

You can allocate budget by facet:

- Ensure each required facet has at least one sufficient piece of evidence.
- Allocate extra tokens for complex facets or those needing multiple sources.
- Reserve space for exceptions and conflicts.
- Cap tokens taken from a single document if repetition risk is high.

If the budget cannot hold all required evidence, the application should trim history or ask for a narrower query; never silently drop key evidence and ask the model to answer completely.

## 13. Retrieval Configuration Example in Spring AI

Spring AI provides the `VectorStore` and `SearchRequest` abstractions. You can configure `topK` for a search call:

```java
SearchRequest request = SearchRequest.builder()
        .query(retrievalQuery)
        .topK(12)
        .build();

List<Document> candidates =
        vectorStore.similaritySearch(request);
```

This is an illustrative example. Builder APIs and filter expressions should be verified against your Spring AI version and vector store adapter. `topK` sets the retrieval candidate count; it does not directly dictate how many passages end up in the prompt.

A context selection service can accept candidates, token budget, and facet requirements:

```java
public record ContextSelectionRequest(
        List<Document> candidates,
        Set<String> requiredFacets,
        int evidenceTokenBudget) {
}

public record SelectedContext(
        List<Document> documents,
        int estimatedTokens,
        Set<String> coveredFacets,
        Set<String> missingFacets) {
}
```

These are application-defined data types. The selection service can handle deduplication, metadata checks, reranking, facet prioritization, and token estimation. In production, token counting should use a tokenizer matching the target model; do not treat character count as exact token count.

### 13.1. Decoupling Retrieval Config from Context Assembly

Do not collapse `topK` and evidence token budget into a single setting. They serve two distinct purposes:

- The retriever fetches candidates to maximize the chance of finding evidence.
- The context assembler selects high-value evidence within the model's budget.

Keeping them separate lets you tune retrieval without altering prompt assembly, and vice versa.

## 14. Designing a Tuning Experiment Example

Suppose the team has a 300-question benchmark covering single-facet, multi-facet, version-comparison, and multi-hop questions. Each question has gold evidence, expected sources, and facet labels.

### 14.1. Establishing the Baseline

Record the current configuration:

- Chunk size and unit.
- Overlap.
- `topK`.
- Reranker `topN`.
- Evidence token budget.
- Model and context window.
- Prompt version.
- Vector store filters.
- Corpus snapshot.

Measure retrieval metrics, answer metrics, p50/p95 latency, token usage, and cost.

### 14.2. Testing Controlled Parameter Groups

Do not change everything at once upfront. You can run:

| Experiment | Chunk size | topK | Token budget | Goal |
|---|---:|---:|---:|---|
| Baseline | 600 | 10 | 4,000 | Comparison anchor |
| E1 | 350 | 10 | 4,000 | Measure impact of smaller chunks |
| E2 | 900 | 10 | 4,000 | Measure impact of larger chunks |
| E3 | 600 | 20 | 4,000 | Measure recall and noise when raising topK |
| E4 | 600 | 10 | 6,000 | Measure impact of evidence budget |
| E5 | 600 | 20 | 6,000 | Measure interaction of topK and budget |

These numbers are examples only. Keep corpus snapshot, query set, model, prompt, and filters fixed when comparing a factor. Whenever chunk size changes, rebuild the index because chunking changes the stored units.

### 14.3. Evaluating by Question Group

A configuration may excel on FAQs while underperforming on multi-hop questions. Reports should slice results by query type, document length, facet count, and difficulty.

For instance, increasing chunk size can raise completeness on clause-context questions while reducing precision on single-number lookups. A high `topK` can help multi-hop queries while adding unnecessary latency to simple FAQs.

### 14.4. Choosing a Configuration Under Constraints

You do not have to pick the configuration with the highest overall score. You can pick a Pareto-optimal configuration: no other option simultaneously improves quality and lowers cost/latency.

A selection policy:

1. Reject configurations with critical failures or security violations.
2. Reject configurations below correctness, groundedness, or completeness thresholds.
3. Among remaining candidates, compare p95 latency and cost/request.
4. Pick the option meeting SLOs at the lowest cost.
5. Maintain a regression suite to verify after every change.

## 15. Interpreting Signals During Tuning

| Signal | Possible cause | Investigation direction |
|---|---|---|
| Low Recall@k across all `topK` values | Mismatched chunking, embedding, or query | Check passage mapping, chunk boundaries, and queries |
| Recall improves but answer quality drops | Noisy candidates or poor context selection | Reranking, dedup, filters, and facet coverage |
| Context tokens rise without completeness gains | Repeated passages or low marginal information | Dedup and measure evidence contribution |
| Small chunks force steep `topK` increases | Fragmented evidence | Adjust chunk boundaries/overlap |
| Large chunks hurt precision | Multiple topics in one embedding | Split by structure and cap tokens |
| p95 increases as `topK` increases | Heavier search/reranker/context work | Tune candidate pool and rerank `topN` |
| High token usage yet incomplete answers | Needed evidence dropped or truncated | Check facet selection and token counting |
| Generation cost spikes unexpectedly | Growing context budget or history | Track input tokens by component |
| Results fluctuate between runs | Unpinned corpus, index, or model | Pin snapshots and log configurations |

## 16. Optimizing by Cost per Passing Answer

A practical metric is the average cost per answer that passes quality criteria. A cheap configuration that fails often can end up costing more overall due to retries, escalations, or manual handling.

You can track:

```text
cost_per_passing_answer =
    total_evaluation_and_serving_cost
    / number_of_answers_that_pass
```

Also track the pass rate so this ratio does not hide high failure volumes. Reports should include cost/request, pass rate, and cost/passing answer together.

If the system retries retrieval or invokes the model a second time when evidence is missing, attribute all retry costs to the original request. Do not record only the final call's cost.

## 17. Adaptive Retrieval and Budgets by Complexity

Once you have a stable baseline, you can apply adaptive policies:

- Simple questions: low `topK` and small budget.
- Multi-facet questions: per-facet retrieval or higher `topK`.
- Multi-hop questions: wider candidate pool, reranking, and coverage checks.
- Missing evidence: one bounded supplemental retrieval round with controlled query expansion.
- Ambiguous questions: request clarification before spending more resources.
- Multi-source synthesis questions: bounded budget increase prioritizing diverse, authoritative sources.

Adaptive policies must enforce hard upper limits so anomalous questions cannot consume excessive tokens or time. Log why the system selected a given `topK` and budget for each request to enable analysis.

## 18. Observing Performance and Cost in Production

Log stage-level metadata:

- Chunking configuration version, chunk size, overlap, and splitter.
- Corpus snapshot and index generation.
- Requested `topK` and actual candidates returned.
- Candidate counts after filtering, deduplication, and reranking.
- Evidence token budget and actual selected tokens.
- Covered and missing facet counts.
- Model input/output token usage.
- Retrieval, reranking, context assembly, and generation latencies.
- Retry counts, timeouts, and empty retrievals.
- Estimated cost by model/provider and service.

Do not put full document text or sensitive prompts into metric labels. Use controlled IDs and metadata to prevent cardinality explosions in metrics systems.

Percentiles like p50, p95, and p99 are more informative than averages when complex requests are present. Track latency separately by query type and stage so you know whether `topK`, the reranker, or the model is creating the bottleneck.

## 19. Common Mistakes

| Mistake | Consequence | Remedy |
|---|---|---|
| Only increasing `topK` when answers are wrong | Adds noise without fixing chunking or queries | Inspect gold evidence and retrieval misses |
| Using one fixed chunk size for all document types | Breaks structure or produces oversized chunks | Split by structure and cap tokens |
| Setting overlap too high | Duplicate chunks, bloated index, redundant context | Measure duplicate rate and evidence coverage |
| Using `topK` as the exact number of prompt passages | Bloated prompts | Separate candidate `topK` from final context selection |
| Truncating context strictly by rank | Drops important facets | Select by evidence coverage and token budget |
| Substituting character count for token count | Context overflows or inaccurate cost estimates | Use a tokenizer or conservative estimator |
| Forgetting reserved output tokens | Model lacks room to complete answers | Subtract output budget before selecting evidence |
| Comparing configs across different corpora | Unfair conclusions | Lock corpus snapshots and index manifests |
| Measuring only aggregate scores | Hides regressions in specific query cohorts | Break down by query type and facet |
| Ignoring ingestion costs | Underestimates total operating cost | Separate batch ingestion and online serving costs |
| Optimizing only cost/request | Cheap setup with high failure rate | Track cost/passing answer and pass rate |

## 20. Step-by-Step Tuning Workflow

1. Freeze the corpus snapshot, benchmark, model, and prompt version.
2. Record baseline chunk size, overlap, `topK`, reranker `topN`, and evidence token budget.
3. Measure Recall@k, MRR, nDCG, facet coverage, and duplicate rate.
4. Inspect chunk boundaries on both passing and failing query samples.
5. Test controlled chunk size/overlap variants and build corresponding indexes.
6. Choose `topK` by query type and measure candidate quality.
7. Evaluate reranking, deduplication, and diversity.
8. Measure actual prompt tokens and allocate the evidence budget.
9. Run answer evaluation using the same rubric/evaluator version.
10. Record p50/p95 latency, token usage, cost/request, and cost/passing answer.
11. Select the configuration satisfying quality thresholds and SLOs.
12. Save manifests for reproducibility and monitor for regressions post-deployment.

## 21. Pre-Production Configuration Checklist

- [ ] Chunk size has a clear unit and fits document structure.
- [ ] Chunks do not split conditions, exceptions, table headers, or code logic.
- [ ] Overlap is measured to balance continuity and duplicate rate.
- [ ] Every chunk retains source, version, and access-control metadata.
- [ ] `topK` acts as candidate count, separate from final context selection.
- [ ] Tenant/ACL and document status filters are enforced at retrieval.
- [ ] Deduplication and reranking are applied where needed.
- [ ] The context assembler prioritizes required facets and authoritative sources.
- [ ] Evidence budget is computed after subtracting instructions, history, question, overhead, and output.
- [ ] Token usage is measured with an appropriate tokenizer or estimated with a safety margin.
- [ ] Benchmarks cover single-fact, multi-facet, multi-hop, and unanswerable queries.
- [ ] Retrieval metrics and answer quality are measured on the same corpus snapshot.
- [ ] p50/p95 latency, input/output tokens, and cost/request are tracked.
- [ ] Minimum quality thresholds are defined before optimizing cost.
- [ ] Configuration, index generation, and evaluation manifests are saved for reproducibility.

Tuning `topK`, chunk size, and context tokens is a balancing act between finding sufficient evidence, keeping content focused, and controlling processing resources. Chunk size sets evidence granularity; `topK` expands the candidate pool; the context token budget chooses how much evidence the model actually consumes. By measuring each stage separately and then evaluating them together on the same benchmark, development teams can select a configuration that satisfies quality and SLO targets at a sustainable cost for Spring AI RAG applications.
