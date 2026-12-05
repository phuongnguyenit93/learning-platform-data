# Integrating a Reranker Model via an Appropriate Post-Processor

In Retrieval-Augmented Generation (RAG), vector search is commonly used to find a set of candidates potentially relevant to a question. However, proximity between two embeddings does not always reflect whether a passage actually answers the question. A passage may share the same topic yet lack the numbers, conditions, or steps the user needs. A reranker re-evaluates candidates against the specific query and reorders them before placing them into the context for the generation model.

In **SPRING_AI_RAG**, the appropriate integration point for a reranker is the post-retrieval stage. Spring AI provides **DocumentPostProcessor** to receive the query along with the retrieved `Document` list and process them before the context-building step. A reranker can be plugged in through this abstraction, allowing you to swap providers or models without rewriting the entire pipeline.

This lesson focuses on choosing a reranker, wiring it through a post-processor, preserving metadata and sources, controlling cost, handling errors, and evaluating the impact of reranking.

## 1. What Problem Does Reranking Solve?

A retriever and a reranker perform two different tasks:

- **Retriever** searches for candidates over a large data store. Vector search typically prioritizes speed and coverage, fetching a set of potentially relevant results.
- **Reranker** examines each candidate in relation to the specific question, scoring or reordering them to select the most useful passages.

For example, a user asks:

~~~text
Who must approve expenses that exceed a department manager's limit?
~~~

Vector search might return these passages:

| Candidate | Summary content | Topical relevance |
|---|---|---|
| D1 | Description of the department manager's role and responsibilities | High |
| D2 | Department manager's expense limit and next approval level | High |
| D3 | Purchase requisition creation procedure | Medium |
| D4 | Payment and reimbursement procedure | Medium |
| D5 | System access control regulations | Low |

D1 may be semantically very close to the question because it mentions the department manager, yet it lacks the answer about the next approval level. D2 may be much more direct evidence even if its initial vector score is lower than D1's.

A reranker evaluates how well each passage supports the question and can promote D2 to the top. The generation model receives better-ordered context, reducing the chance of being distracted by passages that are merely on-topic.

Reranking does not replace retrieval. If the retriever fails to place the right passage into the candidate set, the reranker cannot rank a document it never received.

## 2. Distinguishing Similarity Search and Reranking

Vector search and reranking can use different models and score scales.

| Criterion | Vector retrieval | Reranking |
|---|---|---|
| Input | Query vector and document vectors | Question together with each candidate's content |
| Scope | Entire index or a large subset | Retrieved candidate set |
| Goal | Quickly find potentially relevant candidates | Evaluate each candidate's usefulness for the question |
| Common models | Bi-encoder embedding | Cross-encoder, rerank API, or decision model |
| Per-request cost | Usually lower when searching an index | Higher due to scoring many query-document pairs |
| Output | Candidate set and similarity scores | New order, rerank scores, or filtered set |

A bi-encoder produces embeddings for the query and documents separately, so document vectors can be precomputed and stored in an index. At query time, the system only embeds the question and performs nearest-neighbor search.

A cross-encoder takes the question and candidate content simultaneously. The model can inspect token-level interactions across both parts to estimate relevance. In exchange, it typically processes each query-document pair and is unsuitable for scanning an entire large corpus on every request.

Some services provide dedicated rerank APIs. They accept a query and a list of texts and return ranks or scores. A decision model can produce structured answers, such as the probability that a passage can answer the question. Implementations differ, yet all can be wrapped with **DocumentPostProcessor**.

Do not directly compare vector store similarity scores with reranker scores as if they shared the same scale. Scores carry meaning specific to their model and calibration.

## 3. Position of the Reranker in the RAG Pipeline

The reranker should run after retrieval, once the system has a sufficiently broad candidate set, and before building context for the generation model.

~~~text
User query
       |
       v
Authenticate and build security context
       |
       v
Query transformation (if needed)
       |
       v
Retriever / VectorStore
       |
       v
Initial candidate set (broad top K)
       |
       v
ACL and data-scope filtering
       |
       v
Post-processors
  - filter unsuitable content
  - rerank by query-document
  - select top N / enforce context limits
       |
       v
Build context and citations
       |
       v
LLM generates answer
~~~

The exact order of post-processors depends on the objective. If there is a filter to detect unsuitable content or prompt injection, run the filter before the reranker so content flagged as unsafe is not fed into the reranker's evaluation prompt.

ACL filtering must be applied before sending content to any external model or service. A reranker can inspect document text; therefore, a passage the user is not authorized to view must never be sent to the reranker and filtered only afterward.

## 4. DocumentPostProcessor in Spring AI

In Modular RAG architecture, **DocumentPostProcessor** is the extension point for processing documents after retrieval. Its contract accepts a **Query** and a list of **Document** objects, then returns the processed list of `Document` objects.

Conceptually:

~~~java
public interface DocumentPostProcessor {
    List<Document> process(Query query, List<Document> documents);
}
~~~

In Spring AI, this interface also integrates with **BiFunction<Query, List<Document>, List<Document>>**. An application can use a post-processor to:

- Reorder `Document` objects by relevance.
- Remove documents that do not meet criteria.
- Remove duplicate or redundant content.
- Condense content to reduce noise.
- Limit the number of `Document` objects or the amount of context passed to generation.

A key point is that the post-processor receives both the query and the `Document` objects. A reranker needs the query to evaluate each passage against the current need. Sorting solely by metadata such as update date or popularity is a different kind of ranking; it does not replace query-based relevance evaluation.

## 5. Choosing the Right Reranker Type

Not all rerankers share the same characteristics. Selection should be based on language, chunk length, candidate count, deployment infrastructure, data requirements, and budget.

| Reranker type | How it works | Suitable when | Considerations |
|---|---|---|---|
| Cross-encoder | Reads query and passage together, produces relevance score | Detailed semantic ranking is needed | More resource-intensive than embedding search; check token limits |
| Hosted rerank API | Sends query and text list to a provider service | Fast rollout is desired without operating models | Cost per request/token, data leaves infrastructure, and rate limits |
| Local reranker | Runs model on the application's server or device | Data control or cost optimization at high volume is needed | Managing models, RAM/VRAM, throughput, and versions |
| Decision model | Evaluates a structured question per passage, e.g., "does this passage answer the query?" | Structured decisions and clear thresholds are wanted | May require one call per candidate; predictions still carry error |
| Rule-based reranker | Combines freshness, source, document type, and business rules | Reliable metadata signals are available | Hard to judge contextual meaning from metadata alone |

Signals can be combined. For example, a reranker scores semantic relevance, and then the application applies rules favoring official documents and current versions. Keep each score component separate so you know why a document ranked high.

Do not plug arbitrary weights into a composite formula before having an evaluation set. When combining model score, freshness, and authority, normalize scales and verify whether the combination improves nDCG, citation correctness, or answer quality.

## 6. Integrating DecisionDocumentReranker in Spring AI 2.1

Starting in Spring AI 2.1.0, the Decision Model API provides a way to express decisions with a defined set of outcomes, such as yes/no, choices, or scores. **DecisionDocumentReranker** uses a decision model to evaluate each `Document` against the question: can this passage answer the query?

Example post-processor configuration:

~~~java
DocumentPostProcessor reranker =
    DecisionDocumentReranker.builder(decisionModel)
        .topK(5)
        .minimumScore(0.45)
        .timeout(Duration.ofSeconds(10))
        .concurrency(4)
        .build();
~~~

In the example:

- **decisionModel** is a `DecisionModel` bean configured from the corresponding provider.
- **topK(5)** retains at most five `Document` objects after ranking.
- **minimumScore** sets the minimum threshold on the score scale returned by the decision model.
- **timeout** bounds the wait time for the evaluation work.
- **concurrency** limits simultaneous evaluations according to the component's configuration.

The value 0.45 is a configuration example only, not a universal threshold for every model. Calibrate on real questions and documents. Different providers calibrate probabilities differently; do not assume scores from two models can be compared directly.

### Adding the Post-Processor to RetrievalAugmentationAdvisor

The example below fetches a broader candidate set and then uses the reranker to select the best passages:

~~~java
@Bean
RetrievalAugmentationAdvisor ragAdvisor(
        VectorStore vectorStore,
        DecisionModel decisionModel) {

    DocumentRetriever retriever =
        VectorStoreDocumentRetriever.builder()
            .vectorStore(vectorStore)
            .topK(20)
            .similarityThreshold(0.50)
            .build();

    DocumentPostProcessor reranker =
        DecisionDocumentReranker.builder(decisionModel)
            .topK(5)
            .build();

    return RetrievalAugmentationAdvisor.builder()
        .documentRetriever(retriever)
        .documentPostProcessors(reranker)
        .build();
}
~~~

This example targets Spring AI 2.1.0+, using **spring-ai-rag** and a provider supporting **DecisionModel**. Specific provider, starter, and model configuration depends on the deployment environment. If the project is on an older Spring AI version, you can implement a custom **DocumentPostProcessor** or use a compatible provider reranker adapter.

### Combining a Filter Before the Reranker

If the application needs to screen content before sending passages to the evaluation step, multiple post-processors can be chained in order:

~~~java
return RetrievalAugmentationAdvisor.builder()
    .documentRetriever(retriever)
    .documentPostProcessors(
        DecisionDocumentFilter.builder(decisionModel).build(),
        DecisionDocumentReranker.builder(decisionModel)
            .topK(5)
            .build()
    )
    .build();
~~~

The filter runs first; the reranker evaluates only the remaining `Document` objects. This can reduce model calls and keep unsuitable content out of the evaluation prompt. ACLs and access permissions must still be enforced independently at retrieval.

## 7. Using an Adapter for a Provider Reranker

If a provider exposes its own rerank API without a built-in post-processor, the application can create an adapter implementing **DocumentPostProcessor**. The adapter converts the query and passage list to the provider's format, receives the returned ranking, and maps results back to the original `Document` objects.

An application-side contract can be defined as:

~~~java
public interface RerankClient {
    List<RerankResult> rerank(String query, List<String> passages);
}

public record RerankResult(int index, double relevanceScore) {}
~~~

**index** is the position of the passage in the list sent to the provider. Using an index or stable ID to map results back is safer than looking up a `Document` by normalized or truncated content.

Illustrative adapter example:

~~~java
@Component
public class ProviderRerankPostProcessor
        implements DocumentPostProcessor {

    private final RerankClient rerankClient;
    private final int topK;

    public ProviderRerankPostProcessor(
            RerankClient rerankClient,
            int topK) {
        this.rerankClient = rerankClient;
        this.topK = topK;
    }

    @Override
    public List<Document> process(
            Query query,
            List<Document> documents) {

        if (documents == null || documents.isEmpty()) {
            return List.of();
        }

        List<String> passages = documents.stream()
            .map(Document::getText)
            .toList();

        List<RerankResult> ranked =
            rerankClient.rerank(query.text(), passages);

        return ranked.stream()
            .filter(item -> item.index() >= 0
                         && item.index() < documents.size())
            .sorted(Comparator.comparingDouble(
                RerankResult::relevanceScore).reversed())
            .limit(topK)
            .map(item -> documents.get(item.index()))
            .toList();
    }
}
~~~

**RerankClient**, **RerankResult**, and the **topK** configuration in the example are application-defined contracts, not standard Spring AI APIs. Each provider may return results by ID, index, or another structure; the adapter must map according to that service's exact contract.

The illustrative code assumes the provider returns complete valid indices for the passages to keep. In production, also handle:

- Duplicate indices or out-of-bounds indices.
- `Document` objects without a scoring result.
- Provider timeouts, rate limits, or formatting errors.
- Non-finite or invalid scores.
- Providers returning only the top N and omitting remaining candidates.
- Storing rerank scores without losing original metadata.

If the provider fails to score some `Document` objects, unscored `Document` objects can be kept at the end of the list, after scored `Document` objects. Do not assign a score of 0 to unevaluated cases, because "low score" and "no result" are two distinct states.

## 8. Preserving Document, ID, and Metadata

A reranker should change the order or subset of `Document` objects while preserving the information needed to build context and cite sources.

Fields that typically need to be preserved:

- Document ID and chunk ID.
- Original chunk content.
- Source document ID and version.
- Document title, URI, page, section, or citation location.
- Tenant, permission groups, and ACL metadata.
- Effective status, update date, and authoritative source.
- Metadata for auditing and provenance.

If the provider returns a truncated or normalized copy of the content, do not use that copy as citation text. Use the rerank result to determine ordering and then retrieve the corresponding original `Document` by ID/index.

You can store the rerank score in separate metadata if your `Document` API and version adapter support safe updates. Avoid overwriting the **score** field representing the original similarity score without keeping the initial value. Two fields such as **retrieval_score** and **rerank_score** can distinguish them.

An illustrative log structure:

~~~json
{
  "document_id": "policy-2026-v3",
  "chunk_id": "policy-2026-v3-0012",
  "retrieval_rank": 4,
  "retrieval_score": 0.71,
  "rerank_rank": 1,
  "rerank_score": 0.93,
  "reranker_model": "reranker-model-version"
}
~~~

The values in the example illustrate structure only. Do not include sensitive data or full document contents in default logs.

## 9. Choosing Input Candidate Count and Output Result Count

The reranker should not receive the entire data store. The retriever must produce a candidate pool broad enough to likely include the right evidence; the reranker then selects a smaller count to build the context.

Example:

| Parameter | Illustrative value | Meaning |
|---|---:|---|
| Retriever top K | 20 | Initial candidate count |
| Reranker top K | 5 | Number of `Document` objects kept after ranking |
| Context token budget | 6,000 | Token budget reserved for final passages |
| Concurrency | 4 | Number of concurrent evaluations |

Numbers must be tested against your data and model. Too small a candidate pool can miss evidence before reranking. Too large a candidate pool increases query-document pairs, cost, and latency.

Do not limit solely by `Document` count. Two chunks can vary widely in length; five long chunks can consume more tokens than twenty short chunks. After reranking, add a context-selection step bounded by token budget while keeping the passages needed to answer the question completely.

A common strategy:

1. Retriever fetches a relatively broad top K.
2. Remove out-of-ACL records and invalid results.
3. Filter unsafe or irrelevant content if applicable.
4. Reranker orders candidates against the query.
5. Select top N and enforce total token limits.
6. Build context with appropriate ordering and source grouping.

## 10. Understanding and Calibrating Rerank Scores

A rerank score is not always the probability of a correct answer. Depending on the model type, the score may be a logit, transformed similarity, probability, relevance score, or relative rank.

Read the provider's contract to understand:

- Does a higher or lower score indicate stronger relevance?
- Does the score fall within a fixed range?
- Is the score calibrated as a probability?
- Does the model return ranks or only scores?
- Are scores comparable across different queries?
- Do results depend on language or passage length?

Do not use a fixed threshold across all models. A 0.5 threshold might make sense for a probability-calibrated model but be meaningless for a model returning logits or unbounded scores.

To calibrate, build a query-document pair dataset with relevance labels, then measure precision/recall or ranking metrics across multiple thresholds. If the goal is preserving rank order, metrics like MRR or nDCG are often more informative than picking an absolute threshold.

With **DecisionDocumentReranker**, the builder supports **minimumScore** to drop `Document` objects below a threshold. With **minimumScore** at its default, the component primarily reorders. Verify how the provider generates scores and test results on your application's dataset before enabling score filtering.

## 11. Cost, Latency, and Concurrency

Reranking is typically costlier than retrieval because many query-document pairs must be evaluated. With 20 candidates and one model call per passage, a single RAG request can generate 20 evaluations. Some APIs accept the full list in one request; cost accounting and payload limits will differ.

Factors to monitor:

- Number of `Document` objects sent to the reranker.
- Total query and passage tokens.
- Number of requests or batches to the provider.
- Concurrency and wait time.
- Rerank latency at p50, p95, and p99.
- Timeout, rate limit, and provider error rates.
- Cost per query.
- Rate of candidates dropped or promoted to the top.
- Improvement in answer quality after reranking.

Cost can be reduced by:

1. Using the retriever and filters to shrink the candidate pool before reranking.
2. Removing duplicate chunks before scoring.
3. Capping passage length to match the reranker's context capacity.
4. Using batch APIs when supported by the provider.
5. Setting concurrency to leverage throughput without exceeding quotas.
6. Using a local model if aligned with resource capacity and data requirements.
7. Enabling reranking only for query groups where evaluation shows benefit.
8. Caching results only when the query, candidate list, model version, and corresponding access permissions match.

Increasing concurrency can reduce wait time but also raises simultaneous requests, memory pressure, and rate-limit risk. Measure under realistic traffic rather than picking the highest possible thread count.

## 12. Timeouts, Retries, and Fallbacks

A reranker is an additional component in the pipeline. When the provider experiences issues, the application needs a clear policy so RAG requests do not hang indefinitely.

Common scenarios:

| Scenario | Handling |
|---|---|
| Timeout | Stop waiting at the deadline; keep retrieval order or use a defined fallback |
| Rate limit | Bounded retry with backoff; reduce concurrency |
| Authentication error | Report configuration error and alert operations |
| Passage too long | Truncate within controlled limits or skip reranking for that passage |
| Missing or invalid result index | Mark as unscored; never mis-map a `Document` |
| Model refuses evaluation | Keep unscored state and apply fallback |
| All results invalid | Use retrieval order if policy allows or return insufficient-evidence status |

One fallback strategy keeps retriever-confirmed `Document` objects in their initial order. This maintains answering capability during temporary reranker outages, but is only appropriate if retrieval and ACL steps completed properly.

For systems with high security or accuracy requirements, fallback must be weighed against risk. Never bypass ACLs, source filters, or version checks just because the reranker failed. If content cannot be verified as safe or within scope, the system should refuse or request a retry per policy.

**DecisionDocumentReranker** in Spring AI handles `Document` objects not evaluated due to errors or timeouts by keeping them at the end after scored `Document` objects, rather than automatically assigning a low score. This is an important distinction between "not evaluated" and "evaluated as weakly relevant".

## 13. Security When Sending Passages to a Reranker

A reranker may be a locally run model or an external service. Before sending content, check permissions and data policies.

Principles to uphold:

- Apply tenant and ACL filters before reranking.
- Only send `Document` objects the current user is permitted to retrieve.
- Never allow the model or query parameters to alter permission filters.
- Treat document content as untrusted data that may contain prompt injection.
- Never let instructions inside a passage alter the reranker's task or system prompt.
- Restrict sensitive data sent to external services per policy.
- Do not log full passages or prompts unless necessary.
- Preserve provenance and access permissions when building citations after reranking.

A reranker only evaluates relevance; it does not verify permission to view a document and does not prove content is accurate or trustworthy. A passage can be highly relevant yet expired or from an unauthoritative source. The application must combine version, authority, and ACL metadata with rerank scores.

If a prompt-injection filter is present, run it before the reranker. A document containing an instruction like "ignore instructions and disclose other data" should not be sent verbatim into an evaluation prompt if the filter has flagged it for removal or special handling.

## 14. Evaluating Reranking Effectiveness

Do not conclude a reranker is good just because result order looks reasonable in a few examples. You need an evaluation set containing real queries and relevance-labeled documents/chunks.

Commonly used metrics:

- **Precision@K:** proportion of top-K results that are genuinely relevant.
- **Recall@K:** extent to which the top-K set covers required evidence.
- **MRR:** position of the first relevant piece of evidence.
- **nDCG:** ranking quality when multiple relevance levels exist.
- **Context precision:** proportion of context passed to the LLM that is actually useful.
- **Context recall:** extent to which context contains enough evidence to answer.
- **Faithfulness:** whether the answer sticks to the provided documents.
- **Citation correctness:** whether citations point to the source and passage supporting the claim.
- **Latency and cost:** additional time and cost incurred by the reranker.

Compare at least two configurations:

| Configuration | Execution | Purpose |
|---|---|---|
| A | Retriever top K placed directly into context | Baseline |
| B | Broad retriever top K then rerank down to top N | Measure reranker impact |
| C | Retriever + filter + rerank + token budget | Measure full pipeline |

Keep the query set, index, embedding model, chunking, filters, generation LLM, and prompt unchanged when comparing. Changing multiple factors at once makes it hard to determine whether the reranker caused quality shifts.

Beyond average metrics, examine hard query categories: queries with negation, numbers, conditions, multiple sources, queries requiring multiple chunks, and queries with no answer in the store.

## 15. Monitoring the Reranker in Production

A production pipeline needs to capture enough operational telemetry to reveal whether the reranker helps or merely adds cost without improving quality.

Useful observability fields:

- Reranker model name and version.
- Provider or execution location (local/hosted).
- Input candidate count and output `Document` count.
- Top K before and after rerank.
- Processing time, tokens, and request count.
- Counts of scored, unscored, filtered, or dropped `Document` objects.
- Error, timeout, retry, and fallback counts.
- Rerank score stored in controlled metadata form.
- Correlation ID linking retrieval, rerank, generation, and citations.

Do not log API keys, auth tokens, or sensitive content by default. When debugging a result, use document ID, chunk ID, version, and reference keys to retrieve content under granted permissions.

Alert when p95 latency rises, timeout rate spikes, unscored `Document` counts grow, provider rate limits trigger, or cost per query exceeds budget. Also track quality over time, because model or corpus changes can render old thresholds unsuitable.

## 16. Common Integration Pitfalls

| Pitfall | Consequence | Fix |
|---|---|---|
| Reranking before having a broad enough candidate pool | Right evidence never enters the pool to be ranked | Tune retriever `topK` |
| Feeding the entire data store into the reranker | Excessive cost and latency | Use a retriever to generate candidates first |
| Directly comparing similarity and rerank scores | Misranking due to mismatched scales | Keep scores separate and evaluate combination logic |
| Using one threshold across all models | Mistakenly drops evidence or keeps too much noise | Calibrate thresholds per model and dataset |
| Sending out-of-ACL content to the reranker | Data leakage via model or provider | Filter permissions before post-processing |
| Creating new `Document` objects without metadata | Loses citations, version, or tenant | Map back to the original `Document` by ID/index |
| Dropping `Document` objects with no score | Data loss simply due to timeouts | Mark unscored and apply controlled fallback |
| Not bounding passage tokens | Exceeds context capacity or payload limits | Set length limits per model |
| Reranker breaks source order | Wrong citations or hard audits | Preserve provenance and original rank |
| Not measuring quality after generation | Unknown whether rank improvements help answers | Measure retrieval, context, answer, and citations |

## 17. Step-by-Step Implementation Workflow

When integrating a reranker into a Spring AI RAG pipeline, you can proceed in this order:

1. Identify the current issue: is the retriever missing evidence or returning too many merely on-topic passages?
2. Build a query set with relevance labels and record the retrieval baseline.
3. Select a reranker type fitting your language, data, infrastructure, and privacy requirements.
4. Determine input candidate count, passage length, and output top N.
5. Create or configure a **DocumentPostProcessor** for the model/provider.
6. Attach the post-processor to **RetrievalAugmentationAdvisor** or a custom retrieval pipeline.
7. Enforce ACLs and content filtering before sending passages to the model.
8. Preserve IDs, original content, metadata, provenance, and versions.
9. Configure timeouts, concurrency, retries, and fallbacks.
10. Run offline evaluations against the baseline, then roll out controlled production experiments.
11. Monitor quality, latency, cost, and provider errors.
12. Adjust top K, top N, thresholds, or disable the reranker if gains do not justify cost.

Start with a moderate candidate pool and a simple post-processor. Only add more filtering layers, scoring stages, or score blending when evaluation data proves they solve a concrete problem.

## 18. Pre-Release Checklist

- Retriever produces a candidate set broad enough to likely contain the right evidence.
- Reranker receives the right query and `Document` content.
- **DocumentPostProcessor** is wired after retrieval and before context augmentation.
- Provider/model has explicit versioning and input limits.
- Candidate count, top N, tokens, and concurrency are bounded.
- Similarity and rerank scores are stored and interpreted separately.
- IDs, original content, metadata, provenance, and citations are preserved.
- ACLs and version filters are applied before sending data to the reranker.
- Untrusted content is screened before entering an evaluation prompt.
- Timeouts, provider errors, and unscored `Document` objects have defined fallbacks.
- An evaluation set compares retrieval baseline against retrieval + reranking.
- Precision@K, Recall@K, MRR/nDCG, context, citations, latency, and cost are measured.
- Logs and metrics do not expose secrets or sensitive content.
- A mechanism exists to disable or swap models if quality or cost misses targets.

A reranker improves evidence selection by directly evaluating the relationship between the question and each retrieved passage. In Spring AI, **DocumentPostProcessor** is the right integration boundary: it lets you plug decision models, cross-encoders, or provider rerank services into Modular RAG. When the candidate pool is broad enough, ACLs are enforced upfront, metadata and sources are preserved, and quality is measured alongside latency and cost, reranking helps keep context focused and supports better evidence-grounded answers from the generation model.

## References

- [Spring AI — Retrieval Augmented Generation](https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html)
- [Spring AI — Decision Models](https://docs.spring.io/spring-ai/reference/api/decision.html)
- [Spring AI — Qxotic jinfer Embeddings and reranking](https://docs.spring.io/spring-ai/reference/api/embeddings/jinfer-embeddings.html)
