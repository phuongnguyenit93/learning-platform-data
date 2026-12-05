# similarityThreshold and Calibration on Real Data

In a Retrieval-Augmented Generation (RAG) system, finding the chunks closest to a question does not automatically mean those chunks are relevant enough to place into the model's context. A vector store typically returns candidates based on similarity or distance between the question embedding and document embeddings. `topK` caps the number of candidates, whereas `similarityThreshold` sets a threshold to filter out results below an acceptable relevance level.

Choosing too low a threshold can inject irrelevant content into the prompt, causing noisy or speculative answers. Choosing too high a threshold can filter out useful documents, causing the system to answer with missing information even when the knowledge base holds the answer. Therefore, there is no single `similarityThreshold` value optimal for every embedding model, vector store, language, and question type. The threshold must be calibrated using labeled real query data, jointly evaluating precision, recall, empty-result rate, and final answer quality.

In **SPRING_AI_RAG**, Spring AI provides `VectorStore` and `SearchRequest` so applications can configure retrieval. This lesson explains what thresholds mean, how to interpret scores per backend, the workflow for building an evaluation dataset, choosing a threshold based on business goals, and monitoring when data or embedding models change.

## 1. Distinguishing topK and similarityThreshold

The two parameters are often used together but solve two distinct problems:

- **`topK`** limits the maximum number of results returned after ranking candidates.
- **`similarityThreshold`** excludes results that fail to meet a minimum relevance level according to how the vector store or adapter interprets scores.

For example, suppose a system sets `topK = 8` and an illustrative threshold of `0.72`. The vector store can find candidates, apply the threshold condition under the semantics supported by the adapter, and return at most eight qualifying results. If only two results exceed the threshold, the system may receive two results rather than forcing all eight slots to be filled.

| Setting | Effect | Risk If Chosen Poorly |
|---|---|---|
| Low `topK` | Limits context and cost | Missing useful chunks ranked lower |
| High `topK` | Increases chance of finding relevant sources | Introduces noisy or duplicate chunks into context |
| Low threshold | Retains more candidates | Increases false positives, reduces context accuracy |
| High threshold | Keeps only results with strict scores | Increases false negatives, drops helpful sources |

A threshold does not replace `topK`, nor does `topK` guarantee every result is relevant. A retrieval setup typically needs both, optionally followed by reranking, deduplication, or per-source chunk caps.

## 2. Similarity Scores Differ Across Backends

Before choosing a threshold, you need to understand what the score returned by the backend means. Vector systems may use cosine similarity, dot product, cosine distance, Euclidean distance, or a score transformed by the adapter. You cannot assume a higher score always means more relevant.

| Measure | Common Interpretation | Better Direction |
|---|---|---|
| Cosine similarity | Angular similarity between two vectors; mathematically typically between -1 and 1 | Higher generally means more similar |
| Cosine distance | Distance derived from cosine; exact convention depends on backend | Lower generally means closer |
| Euclidean distance (L2) | Geometric distance between two vectors | Lower generally means closer |
| Dot product | Inner product; depends on vector magnitude unless normalized | No universal threshold; depends on model and backend usage |
| Normalized score | Value transformed by an adapter or system for easier comparison | Must read documentation and verify normalization behavior |

For example, a backend might return cosine distance while an application API exposes a converted similarity value. If you take a cosine similarity threshold and apply it directly to cosine distance, the behavior can invert: discarding the closest chunks and keeping the farthest ones.

Beyond the metric, results are also affected by vector normalization. With cosine similarity, vector magnitude is not a deciding factor as it is with dot product; with dot product or L2, normalization can alter both ordering and score distribution. Verify that the embedding model, vector generation, index configuration, and backend measurement are consistent between ingestion and query time.

**Never choose a threshold based solely on a field named `score` or `similarity`.** Inspect the documentation of the vector store adapter in use, check sample scores on known data, and verify with integration queries. Also remember that scores from two different embedding models or two different backends usually cannot be compared directly.

## 3. similarityThreshold in Spring AI

Spring AI allows configuring the threshold inside `SearchRequest` to constrain `VectorStore` results. The example below illustrates setting `topK` and a threshold:

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;

class KnowledgeRetriever {

    private final VectorStore vectorStore;

    KnowledgeRetriever(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    List<Document> retrieve(String question) {
        SearchRequest request = SearchRequest.builder()
            .query(question)
            .topK(8)
            .similarityThreshold(0.72)
            .build();

        return vectorStore.similaritySearch(request);
    }
}
```

The value `0.72` is purely a syntax example, not a recommended threshold. The API, defaults, valid range, and how the adapter enforces the threshold may vary across Spring AI versions and vector store implementations. Some backends filter directly inside the query; some adapters apply the condition after receiving results or converting scores. Cross-check your exact library version and backend before relying on specific behavior.

If the adapter returns `Document` objects with scores, verify which direction the score runs and whether it is preserved after filtering. Do not reuse one global threshold across multiple vector stores simply because they are accessed through the `VectorStore` abstraction.

## 4. How Threshold Affects Precision and Recall

To calibrate a threshold, you must define what counts as a relevant result. For each evaluation question, identify the gold documents or chunks that can support the answer. Results can then be classified as:

- **True positive (TP):** a chunk that was retrieved and is genuinely relevant.
- **False positive (FP):** a chunk that was retrieved but does not support the question.
- **False negative (FN):** a relevant chunk present in the store that was not retrieved.
- **True negative (TN):** an irrelevant chunk that was not retrieved; in large-scale retrieval, TN is usually impractical to count exhaustively because the set of irrelevant documents is huge.

Two foundational metrics:

\[
Precision = \frac{TP}{TP + FP}
\]

\[
Recall = \frac{TP}{TP + FN}
\]

Raising the threshold usually shrinks the result set. In many systems, precision tends to rise as weak results are dropped, while recall tends to fall as some helpful chunks fail to clear the bar. This is a common trend, not a guaranteed law for every backend or dataset.

For example, a policy Q&A assistant may prioritize high precision to avoid injecting unrelated clauses into answers. An internal search tool that lets users browse multiple documents might accept higher recall and display results for users to judge. For questions about safety procedures or legal conditions, missing a critical exception must be avoided; an overly high threshold can create risk even if the remaining results look highly accurate.

## 5. Why You Cannot Pick a Threshold by Intuition

Scores depend on many factors:

- Embedding model, model version, and tokenizer.
- Query language and document language; Vietnamese, English, or bilingual corpora can have different score distributions.
- Chunking strategy, chunk length, overlap, and parser quality.
- Backend metric and vector index configuration.
- Vector normalization and adapter score transformation.
- Question type, specificity, synonyms, and context supplied by the user.
- Metadata filters, tenant, document version, and searchable candidate pool.

A threshold that works well on English questions may drop helpful Vietnamese chunks. A threshold tuned for short FAQs may not fit long technical specifications. Changing the embedding model or chunking strategy can shift the score distribution even when source content stays unchanged.

Therefore, do not copy a number from an example, blog post, or another environment and treat it as a production standard. Use your own application's data to determine the threshold.

## 6. Building a Labeled Calibration Dataset

A good evaluation set should reflect how users actually ask questions and how the system is permitted to answer. For each question, store at least:

| Field | Meaning |
|---|---|
| `query_id` | Stable identifier of the question |
| `question` | Question with sensitive data masked or scrubbed |
| `language` | Language or language group |
| `query_type` | Definition lookup, procedure, comparison, specific question, or out-of-scope |
| `relevant_source_ids` | List of source documents capable of supporting the answer |
| `relevant_chunk_ids` | Gold chunks if chunk-level labels exist |
| `answerable` | Whether sufficient evidence exists in the corpus |
| `expected_behavior` | Answer, ask for clarification, or decline to conclude due to missing sources |

Include the following question categories:

1. Questions with a clear answer in a single chunk.
2. Questions requiring synthesis across multiple chunks or multiple documents.
3. Questions phrased differently from the wording in the documentation.
4. Short, ambiguous questions or ones missing required entities.
5. Questions with no answer in the knowledge base.
6. Questions across multiple languages and containing domain-specific terminology.
7. Questions involving metadata filters such as tenant, version, or document type.
8. Questions about exceptions, negations, conditions, and time bounds.

Relevance labels should be verified by domain-knowledgeable reviewers. Annotators can assist with labeling, but ambiguous cases and disagreements should be reviewed. Do not label solely on keyword overlap between a chunk and the question; the chunk must genuinely support the information needed to answer.

Split the data into a calibration set and an independent test set. The calibration set is used to select the threshold; the test set evaluates generalization. If the same document or near-duplicate questions appear in both sets, results can appear artificially optimistic.

## 7. Empirical Threshold-Finding Workflow

Run calibration using a repeatable process:

1. Fix the embedding model, vector store, metric, normalization, chunking, and metadata filters.
2. Run all questions in the calibration set with a very low threshold or full-candidate retrieval mode to observe the score distribution.
3. Record score, rank, chunk ID, source ID, and relevance label for each result.
4. Sweep a range of thresholds appropriate to the backend's score semantics.
5. For each threshold, compute precision, recall, average result count, empty-result rate, and source diversity.
6. Also evaluate final answers: correctness, faithfulness to sources, citations, and behavior when evidence is insufficient.
7. Select the threshold meeting business goals and validate it on the independent test set.
8. Record the model, backend, metric, data version, and calibration date alongside the chosen threshold.

Do not blindly pick the threshold that maximizes F1 if the costs of false positives and false negatives differ. F1 is the harmonic mean of precision and recall, useful when balancing the two, but it cannot substitute for business requirements. For systems that must avoid false conclusions, you can set a minimum precision floor and maximize recall within that constraint. For knowledge discovery systems, you can set a minimum recall target and control noisy results.

## 8. Example of Reading Calibration Results

Suppose an evaluation set has been run through the same embedding model and backend. The table below contains illustrative numbers solely to explain how to interpret results, not a benchmark or recommended threshold:

| Threshold | Precision@5 | Recall@5 | Queries with at Least One Result | Average Result Count |
|---:|---:|---:|---:|---:|
| 0.50 | 0.68 | 0.94 | 98% | 4.7 |
| 0.60 | 0.76 | 0.89 | 94% | 4.1 |
| 0.70 | 0.84 | 0.80 | 86% | 3.2 |
| 0.80 | 0.91 | 0.62 | 69% | 2.0 |

As the threshold rises, the illustrative table shows average results dropping, precision increasing, and recall decreasing. If an application must not miss policy sources, 0.80 may be too strict despite high precision. If an application prioritizes putting only highly confident sources into the prompt, that threshold might be worth considering, provided the rate of empty-result queries is inspected.

The query hit rate (queries returning results) is a key metric. If a high threshold leaves many queries with zero results, the application needs fallback behavior: asking for clarification, notifying the user that no evidence was found, or switching to another controlled search strategy. Do not automatically lower the threshold without documenting the reason and scope.

## 9. Evaluating by Query Type and Language

A single global threshold is easy to deploy but can hide poorly performing query groups. Analyze scores and quality across dimensions:

- Question language and document language.
- Query type: definition, procedure, comparison, version lookup, or unanswerable questions.
- Question length and specificity.
- Document type: FAQ, guides, policies, technical specifications, or source code.
- Tenant, data scope, and metadata filters.
- Whether the query requires multiple sources or adjacent chunks.

If score distributions differ noticeably across groups, consider group-specific thresholds or a shared reranking step. However, choosing per-language or per-tenant thresholds requires sufficiently large datasets and independent evaluation; avoid creating many thresholds just to overfit a small sample.

In particular, thresholds must never substitute for authorization. Tenant filters, document permissions, and publication status must be enforced from the authenticated identity before or during retrieval. A high-scoring chunk must still be excluded if the user lacks access permission.

## 10. Combining Thresholds with Reranking and Post-Processing

Vector similarity is typically a fast candidate-gathering step. A reranker can re-score query-document pairs using a different model for more accurate ordering. When a reranker is present, thresholds can be applied in two places:

1. A preliminary threshold at vector search to trim weak candidates.
2. A threshold or selection policy after reranking to decide which chunks enter the context.

Vector search scores and reranker scores can have completely different scales. Never apply the same threshold to both. Calibrate each separately on the corresponding evaluation set.

Post-processing can also include:

- Deduplicating chunks with near-identical content.
- Capping the number of chunks from the same document.
- Merging adjacent chunks when they share the same source and continuous content region.
- Preserving source metadata, location, version, and relevance score for citations.
- Checking total context tokens before calling the chat model.

A threshold decides only one score-based relevance criterion. It does not confirm that a chunk is complete, up to date, non-contradictory, or sufficient evidence to answer. Other validation steps remain essential.

## 11. Handling Cases Where No Results Exceed the Threshold

A question may have no answer in the document corpus, or the answer may exist but score below the threshold. These two situations are not identical. The application should distinguish among:

- No matching candidates in the repository.
- Candidates exist, but all fall below the threshold.
- Candidates exist, but metadata filters exclude them as out of scope.
- Results exist, but contents conflict or versions have expired.
- Results are relevant enough, yet insufficient to conclude a complex question.

A fallback policy can work as follows:

1. If no results pass the threshold, return a message stating no sufficiently relevant sources were found.
2. When appropriate for the domain, ask the user to clarify entities, timeframes, or scope.
3. Optionally run a controlled supplementary search strategy, such as hybrid search or an exact metadata query.
4. If using a lower backup threshold, explicitly mark it as a fallback branch and evaluate its quality separately.
5. Never ask the LLM to guess an answer when the context lacks evidence.

Do not drop the threshold altogether on empty results and dump every candidate into the prompt. Fallbacks must be bounded and observable.

## 12. Monitoring and Recalibrating When the System Changes

A threshold is not a set-and-forget configuration. Score distributions can shift when:

- Changing the embedding model or model version.
- Changing the tokenizer, text normalization, or chunking strategy.
- Changing overlap, metadata schema, or filters.
- Ingesting new document types, languages, or data sources.
- Changing the vector database, metric, index, or normalization configuration.
- User questions evolve over time.

Operational metrics to track:

| Group | Metrics |
|---|---|
| Retrieval | Score p50/p90, count of results passing threshold, empty-result rate |
| Quality | Precision@k, Recall@k, MRR, or nDCG on periodic evaluation sets |
| Context | Chunk count, source count, duplicate ratio, and total context tokens |
| Generation | Answer faithfulness, citation coverage, insufficient-evidence response rate |
| Operations | Retrieval latency, reranking latency, backend errors, and cost per query |
| Data fairness | Metrics segmented by language, document type, and query group |

Do not put sensitive question text or document content into metric labels. Use pseudonymized query IDs or controlled traces, and limit retention for evaluation data. When drift is detected, re-run calibration on updated datasets before changing production thresholds.

Version the threshold alongside the embedding model, vector store, metric, chunking version, and evaluation set. If rolling back a model or index, restore the matching threshold; never carry a threshold calibrated on a new embedding space back to an old index.

## 13. Practical Workflow in a Spring AI RAG Application

When introducing `similarityThreshold` into an application, follow this sequence:

1. Identify the vector store backend, metric, score direction, and how the adapter represents results.
2. Confirm that the embedding model used at ingestion matches the model used to embed queries, or has a verified compatibility strategy.
3. Prepare a realistic question set labeled with relevant sources, out-of-scope questions, and multilingual questions.
4. Run retrieval with a low threshold to collect score distributions, rankings, and raw results.
5. Test multiple thresholds, computing precision, recall, coverage, result count, and source diversity.
6. Evaluate final answers and citations at each setting, not just retrieval scores.
7. Choose a threshold aligned with the cost of false positives/false negatives and validate it on the independent test set.
8. Store `topK`, threshold, fallback behavior, and context limits as versioned configuration.
9. Monitor score distributions, empty-result rates, per-language quality, and drift.
10. Recalibrate whenever models, data, chunking, or backends change.

A good threshold is one proven to fit your application's data, models, and goals. In Spring AI, `similarityThreshold` expresses filtering policy at the retrieval layer; actual quality also depends on backend score semantics, labeled evaluation sets, metadata filters, reranking, and how the application handles insufficient evidence.

## 14. Self-Check

1. What two distinct problems do `topK` and `similarityThreshold` solve?
2. Why can you not apply a cosine similarity threshold directly to cosine distance?
3. How does raising the threshold typically affect precision, recall, and the query hit rate?
4. What kinds of questions should be included in a threshold calibration dataset?
5. Why should you separate the calibration set from an independent test set?
6. When changing the embedding model or chunking strategy, why must the threshold be re-evaluated?
7. If no chunks pass the threshold, how should the application respond to avoid model speculation?
