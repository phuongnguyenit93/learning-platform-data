# topK and Limiting the Number of Returned Chunks

In a Retrieval-Augmented Generation (RAG) application, vector retrieval typically returns multiple document chunks that are similar to the user's question. The `topK` parameter caps the number of results that the search step requests. Choosing `topK` directly impacts the ability to gather sufficient evidence, the amount of context sent to the language model, latency, and cost.

If `topK` is too low, key chunks may fall outside the result list. If `topK` is too high, the system may feed many noisy or repetitive segments into the prompt, inflating token usage and making it harder for the model to focus. Therefore, `topK` should be selected based on retrieval quality and the context budget, while coordinating with the similarity threshold, metadata filters, reranking, and the final chunk selection step.

This lesson belongs to the **Vector Retrieval** chapter of the **SPRING_AI_RAG** module. The module guides you through building Retrieval-Augmented Generation applications with Spring AI, combining document loading and splitting, embeddings, vector stores, retrieval, and context augmentation for language models. It emphasizes answer quality evaluation, citations, data protection, pipeline observability, and cost optimization.

After this lesson, learners will be able to:

- Explain how `topK` limits retrieval results in Spring AI.
- Distinguish between the number of candidates retrieved and the number of chunks actually placed into the prompt.
- Evaluate the impact of `topK` on recall, precision, latency, and cost.
- Combine `topK` with similarity thresholds and metadata filters.
- Design reranking, deduplication, and token-budgeted context selection steps.
- Tune `topK` using an evaluation question set rather than guessing a fixed value.

## 1. What Is `topK`?

`topK` is the maximum number of results a search query requests from the vector store. Given an input question, the system generates a query embedding, compares it against stored vectors, ranks them by similarity, and returns up to K best-matching documents or chunks according to the vector store's strategy.

For example, if `topK=5`, the query requests at most five results. The vector store may return fewer than five results if there are few matching records, if the similarity threshold filters out weak matches, or if a metadata filter narrows the dataset.

`topK` does not mean:

- The number of original documents in the repository.
- The number of chunks created during ingestion.
- The number of answers or required citations.
- The number of chunks guaranteed to be sent to the LLM.
- A similarity score threshold.

It is the result count limit for a single retrieval step. An application can fetch a larger set of candidates, then select a smaller subset to put into the prompt.

## 2. The Retrieval Flow and Where `topK` Fits

A typical RAG flow consists of these steps:

1. Receive the question and determine the identity, tenant, and permitted data scope.
2. Normalize or rewrite the question if needed.
3. Generate an embedding for the question.
4. Search the vector store with `topK` and appropriate filters.
5. Exclude results below threshold or no longer effective.
6. Optionally rerank, deduplicate, or diversify the results.
7. Select chunks that fit within the context budget.
8. Assemble the chunks with source information into the prompt for the LLM to answer.

```mermaid
flowchart TD
    Q[Question] --> E[Generate query embedding]
    E --> R[Vector search: topK candidates]
    F[Metadata filter and access control] --> R
    R --> T[Similarity threshold]
    T --> X[Rerank / deduplicate / diversify]
    X --> B[Select chunks by token budget]
    B --> P[Assemble context and citations]
    P --> L[LLM]
    L --> A[Answer with sources]
```

Here, `topK` controls the candidate count at the vector search step. Subsequent steps may filter out more items, so the final chunk count is usually less than or equal to the initial candidate count.

## 3. Configuring `topK` in Spring AI

Spring AI provides `SearchRequest` to describe a search query and `VectorStore` to perform similarity search. Example:

```java
SearchRequest request = SearchRequest.builder()
    .query(question)
    .topK(8)
    .build();

List<Document> candidates = vectorStore.similaritySearch(request);
```

In this example, the application requests up to eight `Document` items matching `question`. The value `8` is purely illustrative; it must be tuned to your data, vector store, model, and application context budget.

You can also set a similarity threshold if your implementation and Spring AI version support it:

```java
SearchRequest request = SearchRequest.builder()
    .query(question)
    .topK(10)
    .similarityThreshold(0.70)
    .build();

List<Document> candidates = vectorStore.similaritySearch(request);
```

In the example, `topK` caps the candidate count; the threshold instructs filtering out results with similarity below the threshold per the API semantics. Do not treat `0.70` as a universally valid threshold for every model or vector store. Score representation, direction (higher-is-better vs. lower-is-better), and threshold enforcement can differ across implementations; check the documentation of the vector store you are using.

If `topK` is not configured, Spring AI or the implementation may use a default value. Do not rely on defaults when retrieval behavior is critical to application quality. Configure it explicitly and record the value used in traces or operational configuration.

## 4. How `topK` Affects Recall and Precision

As K increases, the system generally has a better chance of retrieving more relevant evidence, but it may also introduce less relevant results into the list.

- **Recall@K** measures whether the required relevant evidence appears in the top K results.
- **Precision@K** measures the proportion of the top K results that are genuinely relevant.

For example, suppose a question has three chunks judged as necessary evidence. The vector store ranks the results as follows:

| Rank | Chunk | Assessment |
|---:|---|---|
| 1 | A | Relevant |
| 2 | B | Relevant |
| 3 | C | Not relevant |
| 4 | D | Relevant |
| 5 | E | Not relevant |
| 6 | F | Not relevant |

In this example:

| K | Relevant Evidence Found | Recall@K | Precision@K |
|---:|---:|---:|---:|
| 2 | 2/3 | 66.7% | 100% |
| 3 | 2/3 | 66.7% | 66.7% |
| 4 | 3/3 | 100% | 75% |
| 6 | 3/3 | 100% | 50% |

These ratios simply illustrate the calculation with three labeled pieces of relevant evidence. They show that a larger K can improve recall while lowering precision when additional results are less relevant. The right value of K depends on application goals and how candidates are processed after retrieval.

Do not optimize recall or precision in isolation. If an application needs a complete answer spanning multiple clauses, missing evidence can be severe. If an application needs a concise answer grounded in one specific rule, noisy segments can cause the model to infer incorrectly.

## 5. Choosing `topK` Too Low or Too High

| Choice | Benefits | Risks |
|---|---|---|
| Low K | Less data to process; shorter prompt; generally lower latency and cost | Missing evidence, insufficient context, or failing to gather all parts of the answer |
| High K | More candidates; higher chance of finding evidence ranked deeper | Extra noise and duplicates; higher reranking, token, latency, and cost |

High K does not automatically make answers better. If extra chunks repeat the same point or conflict across document versions, the model can become distracted. Conversely, too low a K can make the system pull only a definition chunk while missing a chunk specifying exceptions.

For example, the question “What conditions must an employee meet, and what are the exceptions?” may require multiple chunks: one describing general eligibility, one describing exceptions, and one outlining the application procedure. A small K that only fetches the first chunk may produce an incomplete answer. A larger K helps capture all parts, though version filtering and irrelevant-chunk removal are still required.

## 6. Separating Candidate Count from Prompt Chunk Count

A practical design should separate at least two parameters:

- `candidateK`: initial number of results fetched from the vector store.
- `contextK`: maximum number of chunks retained after reranking, deduplication, and context budget checks.

Typically `candidateK` is larger than `contextK`. For example, retrieve 20 candidates, rerank them, and select at most 5 chunks for the prompt. These numbers are illustrative only; evaluate them against real data.

```text
Vector store: fetch up to 20 candidates
    -> filter by permission and validity
    -> rerank
    -> remove duplicate or near-duplicate chunks
    -> keep up to 5 chunks fitting the token budget
    -> insert into prompt
```

The benefit of this separation is increasing the chance of finding evidence early without forcing the LLM to read all candidates. However, too high a candidateK increases retrieval or reranking cost; balance it against latency.

Do not fix `contextK` while ignoring chunk length. Five short chunks may fit easily inside the context window, whereas five long chunks may exceed the budget. Final selection must consider both chunk count and token count.

## 7. Combining `topK` with Similarity Threshold

`topK` and similarity threshold solve two different problems:

- `topK` caps the number of results.
- Similarity threshold enforces a minimum similarity level as calculated by the implementation.

Conceptually: the vector store ranks results, takes up to K items, and keeps only those meeting the score condition. Exact execution order may depend on the implementation.

If you only use `topK`, the system may still return all K results even when all of them are poorly relevant, depending on vector store behavior. If you only use a threshold, a query could return many results if numerous records exceed it. Combining both bounds controls both quantity and relevance.

### 7.1. Choosing a Threshold Using Evaluation Data

There is no universal similarity threshold across all embedding models. Scores can depend on metrics such as cosine similarity, dot product, or distance; some APIs normalize scores in specific ways. Do not directly compare scores across different models or vector stores without verifying identical semantics.

To select a threshold:

1. Build a representative question set and label relevant chunks.
2. Collect scores of true matches and false matches on the deployed model and vector store.
3. Test multiple thresholds and measure recall, precision, and the empty-result rate.
4. Inspect challenging subsets separately: short, ambiguous, or domain-jargon queries.
5. Choose a threshold balancing the risk of missing evidence against the risk of injecting noisy chunks into the prompt.

If the threshold is too high, queries may return empty lists even when useful evidence exists at lower scores. If too low, the list may include many weak segments. The application must define clear behavior when no sufficiently confident results exist, such as asking for clarification, notifying the user of missing data, or falling back to another controlled lookup source.

## 8. Combining Metadata Filters and Access Control

Metadata filters narrow the searchable document set by attributes such as tenant, document type, effective status, or language. Filters should be applied directly inside the query when supported by the vector store so candidates never contain out-of-scope data.

Illustrative example of a filtered query:

```java
SearchRequest request = SearchRequest.builder()
    .query(question)
    .topK(10)
    .filterExpression("tenantId == 'company-a' && isCurrent == true")
    .build();

List<Document> candidates = vectorStore.similaritySearch(request);
```

Filter expression syntax and supported metadata types depend on the Spring AI version and vector store. The snippet above illustrates the concept only; verify actual syntax before use.

Tenant, ACL, and effective status values must come from the backend after authenticating the user. Never concatenate filter strings directly from untrusted input, as that can cause syntax errors or widen data scope. If a vector store lacks full filter support, the application needs another access-control layer before content enters the context; do not rely on the LLM to strip unauthorized data.

Filters alter the candidate pool from which `topK` selects. If a filter is overly strict or metadata is out of sync, returned counts may drop below K or reach zero. Monitor empty-result rates by tenant and question category to catch metadata issues.

## 9. Reranking After Candidate Retrieval

Vector search quickly gathers candidates using embeddings, but the initial ordering is not always optimal for a specific question. A reranker re-evaluates question-passage pairs to sort candidates by finer-grained relevance.

A common strategy:

1. Use the vector store to retrieve a relatively broad `candidateK`.
2. Pass question-candidate pairs through a reranker.
3. Re-sort by rerank score.
4. Select the best `contextK` chunks within the token budget.

Reranking can improve result ordering, but it also adds latency and compute cost. Do not inflate candidateK excessively if the reranker must score the entire list. Measure the incremental gain of reranking against its actual cost.

Vector store similarity scores and rerank scores are not necessarily on the same scale. Do not add or directly compare the two score types without calibration. You can log `vectorScore`, `rerankScore`, and rank separately for analysis.

## 10. Deduplication and Increasing Result Diversity

A long document can produce many adjacent chunks. A query might return five nearly identical chunks, causing most of the context to repeat a single idea. If a question needs information from multiple sections, results concentrated in one area of a document reduce coverage.

Some ways to handle this:

- Deduplicate chunks with the same ID or content hash.
- Cap the maximum number of chunks per document or per section.
- Merge adjacent chunks when needed to preserve context, while retaining source metadata.
- Use reranking to prioritize passages supporting different aspects of the question.
- Use Maximum Marginal Relevance (MMR) or an equivalent diversification strategy if supported by the vector store or application layer.

MMR balances relevance against novelty among already-selected results. The goal is choosing chunks that are both relevant to the question and not overly repetitive. Increasing diversity does not mean pulling off-topic passages; relevance must remain a primary criterion.

Capping chunks per document should account for question type. For questions analyzing a single specific document, multiple chunks from the same document may be essential. For cross-source synthesis questions, source diversity may matter more.

## 11. Limiting Chunks by Context Budget

Even when candidateK and contextK are chosen, the application must still control total prompt tokens. The context window also has to fit system instructions, the question, conversation history, source metadata, and space reserved for the answer.

You can model the budget as:

\[
T_{available} = T_{window} - T_{instructions} - T_{history} - T_{question} - T_{output} - T_{margin}
\]

Where `Tavailable` is the maximum token budget reserved for retrieved chunks. Each chunk should be counted with a tokenizer matching the chat model rather than substituting character counts.

Example of budget-aware chunk selection:

```java
List<Document> selected = new ArrayList<>();
int usedTokens = 0;

for (Document document : rerankedDocuments) {
    int tokens = tokenCounter.count(document.getText());

    if (usedTokens + tokens > contextTokenBudget) {
        continue;
    }

    selected.add(document);
    usedTokens += tokens;
}
```

This is a simple example selecting in reranked order. Production applications may need extra tokens for source headers, delimiters, citations, and prompt formatting. If a chunk is skipped because it is too long, log the reason and consider splitting it or taking a structured excerpt rather than truncating arbitrarily.

If even the first chunk exceeds the budget, the resulting list may be empty. Define a handling strategy such as taking a controlled excerpt, re-chunking during ingestion, or reporting insufficient context. Never silently drop the end of an important passage.

## 12. Choosing `topK` Dynamically by Question Type

A single K value may not fit every query. Short definitional questions may need few chunks; questions comparing multiple clauses or synthesizing across documents may require more candidates.

A dynamic K policy can be built based on:

- Task type: single-fact lookup, explanation, comparison, synthesis, or procedure lookup.
- Complexity and number of facets in the question.
- Length and structure of chunks in the corpus.
- How scattered the evidence is across documents.
- Token budget and latency limits.
- Measured retrieval quality per question group.

Initial policy example:

| Query Type | Adjustment Direction |
|---|---|
| Definition or single-attribute lookup | Lower candidateK, small contextK |
| Multiple conditions or exceptions | Higher candidateK to capture all evidence pieces |
| Comparing two or more documents | Broad enough candidateK with per-source chunk caps |
| Cross-source topic synthesis | Prioritize source diversity, reranking, and clear context budget |
| Ambiguous or entity-missing questions | Clarify or rewrite the query before increasing K |

Do not increase K to compensate for an overly vague question or mismatched embeddings. When the query fails to pinpoint the topic, fetching more results often just adds noise. Query rewriting, hybrid search, or asking the user for clarification may be needed instead.

## 13. Evaluating and Tuning `topK`

Choosing K should rely on a labeled evaluation dataset comprising real questions and chunks marked as valid evidence. For each value of K, run the same question set and record both retrieval quality and answer quality.

Metrics to examine:

| Metric | Question to Answer |
|---|---|
| Recall@K | Are the necessary chunks found within the K candidates? |
| Precision@K | How many candidates are actually relevant? |
| MRR | How early does the first relevant result appear? |
| nDCG@K | Are results of varying relevance ranked well? |
| Context utilization | How many context tokens genuinely contribute useful evidence? |
| Citation accuracy | Do citations point to the right supporting source and passage? |
| Answer correctness / faithfulness | Is the answer accurate and faithful to the evidence? |
| Latency and cost | How much do time and cost grow as K increases? |

An experimental workflow:

1. Pick several K values within infrastructure limits.
2. Run queries over the same question set and the same indexed dataset.
3. Measure recall, precision, rank positions, duplicate counts, and empty-result counts.
4. Run reranking/context selection and measure actual prompt tokens.
5. Evaluate answers, citation accuracy, latency, and cost.
6. Select K that achieves a good balance for each query group; re-evaluate after changing chunking, embedding model, or vector store.

Inspect failure slices individually: questions with no matching evidence, multi-source questions, long documents with repetitive chunks, newly updated documents, and queries narrowed by metadata filters. Overall averages can mask query groups where the current K is too low or too high.

## 14. Observing Retrieval in Production

Each retrieval operation should record sufficient operational telemetry for analysis:

- Requested `topK` and actual number of candidates returned.
- Similarity threshold, metric type, or implementation-specific score details.
- Applied metadata filters, in a safe form that avoids leaking sensitive data.
- Counts of results dropped by threshold, permissions, validity status, or deduplication.
- CandidateK, contextK, and final chunk count placed into the prompt.
- Context tokens, vector search duration, reranking duration, and total latency.
- Empty-result query rate and answers-missing-citations rate.

Do not log full chunk contents or sensitive questions in default logs. Log IDs, scores, source versions, token counts, and trace IDs; protect content according to data policy. When debugging is required, use authorized environments and datasets.

If K increases while contextK stays fixed, vector search and the reranker may spend extra time without increasing the context given to the LLM. Measure each step's cost separately to see whether additional candidates actually yield better evidence.

## 15. Retrieval Design Example in a Policy Assistant

Suppose an internal assistant answers leave policy questions. A simple question like “How many annual leave days are granted?” may require one or two evidence chunks. A question like “How do eligibility conditions, exceptions, and approval workflows differ between full-time and probationary employees?” requires retrieving multiple chunks across different sections or documents.

An experimental configuration might:

1. Fetch up to 12 candidates from the vector store after applying tenant and effective-status filters.
2. Drop candidates below the threshold evaluated for the current embedding model.
3. Rerank the remaining candidates against the question.
4. Cap chunks per section to avoid repetition, while allowing multiple chunks from the same document when comparison is needed.
5. Select up to 5 chunks within the chat model's token budget.
6. Pass those chunks with source ID, version, and location into the prompt to generate a cited answer.

These numbers are only an illustrative starting configuration. Validate them against a labeled question set. If synthesis questions frequently miss a section, consider raising candidateK or improving query rewriting. If prompts routinely contain unused chunks, revisit the threshold, reranking, chunking, or contextK.

## 16. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| `topK=5` means the LLM receives exactly five chunks | It is the maximum candidate count for the search step; later steps may drop items or select fewer |
| Higher K always produces better answers | Higher K can improve recall, but also increases noise, latency, and cost |
| `topK` is a similarity threshold | `topK` limits quantity; threshold limits score per implementation semantics |
| All vector stores share the same similarity scale | Scores and metrics depend on the implementation; calibrate separately |
| A threshold can be chosen from a single example | You need a representative question set evaluating precision, recall, and empty rate |
| Five chunks always fit in the context window | Always count actual tokens, since chunk lengths vary |
| Increasing K fixes ambiguous queries | Query rewriting or asking for clarification may be needed more than fetching extra results |
| Filtering permissions after sending context to the LLM is still safe | Permissions must be enforced before content enters the context |

## 17. `topK` Configuration Checklist

- [ ] Defined `topK` as the candidate limit for vector search.
- [ ] Separated candidateK from contextK.
- [ ] Checked default behavior and limits of the vector store in use.
- [ ] Evaluated `topK` on a labeled representative question set.
- [ ] Measured recall, precision, rank positions, and empty-result rate.
- [ ] Calibrated similarity threshold for the actual model and metric.
- [ ] Enforced metadata filters and access permissions before building context.
- [ ] Added reranking, deduplication, or diversity steps where appropriate.
- [ ] Ensured final chunk count respects the chat model's token budget.
- [ ] Preserved source ID, version, and location for each chunk's citations.
- [ ] Measured latency, tokens, cost, and answer quality across K changes.
- [ ] Added logs/traces sufficient for debugging without exposing sensitive content.

`topK` is a key control knob in vector retrieval: it defines how wide the candidate pool is before the application selects evidence for the prompt. In Spring AI, configure `SearchRequest` explicitly, pair it with appropriate thresholds and metadata filters, and then use reranking alongside a token budget to choose the final context. A good K value should be backed by recall, precision, answer quality, citations, latency, and cost on representative data.
