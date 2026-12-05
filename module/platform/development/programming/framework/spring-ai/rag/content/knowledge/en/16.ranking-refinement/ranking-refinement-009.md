# Evaluating Reranking Benefits Against Cost and Latency

In RAG, vector search or hybrid retrieval is typically used to find a set of candidate documents. However, the ranking from the first retrieval step does not always accurately reflect which passage answers the question best. One passage may be close in topic without containing the needed information; another passage may share fewer words with the question yet state the exact condition, number, or exception.

Reranking evaluates the relevance between the question and each candidate document, then reorders the list before placing context into the language model. Reranking can improve the precision of top results, reduce noisy context, and improve citations. In return, it consumes processing time, compute resources, or model service fees.

Therefore, the question to answer when introducing reranking into `SPRING_AI_RAG` is: how much does quality improve, on which query categories, at what candidate pool size, and is that gain worth the added latency and cost? This lesson covers designing experiments, choosing metrics, measuring end-to-end pipeline cost, and integrating reranking through Spring AI.

## 1. What Problem Does Reranking Solve?

A first-stage retriever usually prioritizes speed and the ability to find many candidates. Vector search ranks by embedding similarity; lexical search ranks by term and field matches; hybrid retrieval combines multiple lists using a fusion strategy.

These ranking approaches help find good candidates, yet may not accurately assess each passage's ability to answer the question.

For example, a user asks:

~~~text
How many days does a customer have to request a refund after receiving an order?
~~~

The retriever might return:

| Initial rank | Document passage | Comment |
|---:|---|---|
| 1 | The refund policy applies to products with intact seals and packaging | Same topic, does not answer the deadline |
| 2 | Customers may submit a refund request within 7 days from the delivery date | Contains the direct answer |
| 3 | Goods inspection procedure after receiving a request | Related to the process, does not answer the day count |

The reranker evaluates each question–passage pair and can promote the second passage to first place. The LLM in the generation step then receives more direct evidence.

~~~mermaid
flowchart TD
    A["Question"] --> B["Retriever"]
    B --> C["Candidate pool: 30 passages"]
    C --> D["Reranker: query + each passage"]
    D --> E["Reranked list"]
    E --> F["Select top 5 passages"]
    F --> G["Context builder"]
    G --> H["ChatModel"]
    H --> I["Answer and citations"]
~~~

Reranking can help:

- Bring directly answering passages to the top.
- Distinguish topically similar passages from passages with concrete evidence.
- Combine semantic, keyword, and question-intent signals.
- Reduce noisy passages placed into the context.
- Improve the ranking of sources used for citations.
- Lower generation tokens if the final context is shorter and more accurate.

Reranking does not replace retrieval, does not add documents missing from the candidate pool, and does not verify that document content is accurate or still effective.

## 2. Distinguishing Retrieval and Reranking

Both steps have distinct objectives and should be measured separately.

| Characteristic | First-stage retrieval | Reranking |
|---|---|---|
| Goal | Find potentially relevant candidates | Order candidates by fit to the question |
| Input | Query and index | Query plus list of `Document` objects |
| Processing scope | Can search across thousands or millions of chunks | Typically processes a bounded candidate set |
| Signals | BM25, vector distance, hybrid fusion, metadata filters | Fit of the query–passage pair |
| Priority | Recall, speed, and scalability | Ranking quality in top-k |
| Main cost | Search, query embedding, and index access | Inference, tokens, network, or local compute |

A pipeline usually fetches more candidates than the final number of passages needed for context. For example, retrieval fetches 30 passages; the reranker reorders them and keeps 5. The numbers 30 and 5 are illustrative and must be chosen from evaluation data.

### Candidate Recall Sets the Ceiling for Reranking

Suppose the corpus contains the exact passage answering the question, yet the retriever only returns 10 candidates and that passage sits outside the top 10. The reranker sees only those 10 candidates and cannot pick the missing passage.

This leads to two separate measurements:

- **Candidate Recall@N:** proportion of relevant evidence appearing in the N candidates before reranking.
- **Final Recall@k or nDCG@k:** quality of the k results after reranking.

If Candidate Recall@N is low, improve queries, index, filters, embeddings, hybrid retrieval, or increase candidate depth. Adding a stronger reranker will not fix this root cause.

## 3. Types of Rerankers and Cost Implications

Reranking models can process inputs in different ways.

### Cross-Encoder

A cross-encoder takes the question and a document passage in the same input, then computes a relevance score. The model can attend directly to token interactions between the query and passage.

Advantages:

- Evaluates detailed relationships between the question and passage.
- Usually improves ranking compared to embedding similarity alone.
- Suits moderately sized candidate pools.

Limitations:

- Requires inference per query–passage pair or per pair in a batch.
- Cost scales with candidate count and text length.
- Large models may require GPUs or substantial compute resources.

### Late-Interaction Reranker

Models like ColBERT keep token representations on both sides and compute interactions at matching time. This can balance quality and reuse of document representations, depending on architecture and deployment.

Measure the cost of storing representations, retrieval, and interaction computation. Never compare scores directly between late-interaction models and cross-encoders.

### LLM as an Evaluator

An LLM can take the question and a document passage and judge whether the passage answers the question. This is flexible for business rules or specialized criteria.

Limitations:

- May require many model calls, especially if processing each passage individually.
- Long prompts increase token usage and cost.
- Results can shift if the model or prompt changes.
- Models may exhibit bias or misjudge long, ambiguous, or conflicting passages.

Do not assume an LLM judge is ground truth. Compare outputs against human-established relevance labels.

### Local Reranker

A local reranker runs inside the JVM or an internal inference service. It can reduce network dependence and per-request API fees, yet still consumes CPU/GPU, RAM, model startup time, and concurrent serving capacity.

Local cost must account for hardware, operations, model upgrades, power, monitoring, and throughput limits. "No API fee" does not mean "zero cost".

## 4. Designing the Evaluation Dataset

You cannot decide whether to rerank from a few demo questions. You need a query set representative of how users actually search in `SPRING_AI_RAG`.

Each sample should contain:

| Field | Content |
|---|---|
| queryId | Question identifier |
| query | Original question |
| queryCategory | Question category |
| expectedEvidence | Chunks or documents containing evidence |
| relevanceLabel | Relevance level of each candidate |
| tenant/scope | Permitted retrieval scope |
| expectedAnswer | Reference answer if available |
| expectedCitations | Sources that must be cited if applicable |

### Choosing Representative Query Categories

The test suite should include:

- Questions with a direct answer in a single passage.
- Questions requiring synthesis across multiple passages.
- Questions containing exact codes, clause numbers, or product names.
- Questions phrased differently from document wording.
- Questions with many on-topic passages where only one answers directly.
- Questions with conflicting evidence or differing versions.
- Questions with no answer in the corpus.
- Questions requiring documents belonging to specific tenants or permission groups.

Include questions where the retrieval baseline already performs well. If the test set contains only hard cases, results can exaggerate reranking gains in production.

### Labeling Relevance

Graded labels can be used:

| Label | Meaning |
|---:|---|
| 3 | Directly and completely answers the question |
| 2 | Contains critical evidence, needs combination with other passages |
| 1 | Same topic, provides only supporting background |
| 0 | Irrelevant or does not support the answer |

For questions requiring multiple passages, label each query–document pair. A single passage may provide partial evidence that forms a complete answer when combined with another passage.

Labels need clear guidelines and inter-annotator consistency checks. For high-stakes questions, have a second reviewer resolve disagreements.

### Splitting Validation and Test Sets

- Validation is used to select candidate depth, reranker, prompt, thresholds, and concurrency settings.
- Test is used strictly for final evaluation after locking the configuration.
- Do not repeatedly tune against the test set until numbers look good.
- If the corpus changes substantially, update the benchmark and version both the corpus and labels.

## 5. Metrics to Measure

A single metric is insufficient to judge reranking benefits. Measure retrieval quality, answer quality, and operational cost together.

### Precision@k

Precision@k measures the proportion of results in the top k positions labeled relevant.

\[
Precision@k =
\frac{\text{relevant results in top-k}}{k}
\]

This metric is suitable when checking whether input context contains fewer noisy passages. With graded relevance, define upfront which labels count as relevant.

### Recall@k

Recall@k measures the proportion of relevant evidence found in the top-k relative to total labeled relevant evidence.

\[
Recall@k =
\frac{\text{relevant evidence in top-k}}
{\text{total relevant evidence}}
\]

Measure Candidate Recall@N before reranking and Recall@k after reranking. A reranker can make top-k cleaner, yet overly aggressive filtering can drop needed evidence.

### Mean Reciprocal Rank (MRR)

MRR evaluates the position of the first relevant result:

\[
MRR = \frac{1}{|Q|}
\sum_{q \in Q}\frac{1}{rank_q}
\]

If the first relevant result sits at rank 1, reciprocal rank is 1. If at rank 4, it is 1/4. MRR is useful when users need the first answering evidence near the top.

### nDCG@k

nDCG@k evaluates ranking across multiple relevance grades. Directly answering documents are weighted higher than documents offering only secondary information.

\[
DCG@k = \sum_{i=1}^{k}
\frac{2^{rel_i}-1}{\log_2(i+1)}
\]

\[
nDCG@k = \frac{DCG@k}{IDCG@k}
\]

Where `rel_i` is the relevance label of the result at position `i` and `IDCG` is the ideal DCG score. nDCG is well-suited for measuring reranking gains with 0–3 labels.

### Final Answer Metrics

Reranking only matters for RAG if better ranking produces better answers. Evaluate:

- Answer correctness: the answer is accurate per the evidence.
- Completeness: covers required conditions.
- Groundedness: claims are supported by the context.
- Citation precision: citations point to the right evidence.
- Citation coverage: key claims carry citations.
- Abstention quality: the system appropriately abstains when evidence is missing.

Do not infer answer correctness from nDCG alone. The generation model can still misinterpret well-ranked context.

## 6. Designing Fair Comparison Experiments

To isolate improvements coming from reranking, compare two pipelines on the exact same candidate set.

**Baseline:** Retriever returns N candidates; select the top k passages in initial order.

**Reranked:** Same retriever returns those exact N candidates; reranker reorders them and selects the top k passages.

Hold these factors constant:

- Corpus and index version.
- Parser, chunking, and metadata.
- Embedding model/revision and metric.
- Query set, filters, and retrieval scope.
- Candidate depth N and context size k.
- `ChatModel`, prompt, and generation parameters.
- Citation and evaluation policies.

Changing embeddings, chunking, reranker, and prompt in the same experiment makes it impossible to know which component drove any improvement.

### Experiment Matrix

| Variant | Candidates | Reranker | Final context |
|---|---:|---|---:|
| A — Baseline | 30 | No | 5 |
| B — Rerank | 30 | Yes | 5 |
| C — Deep rerank | 60 | Yes | 5 |
| D — Filtered rerank | 30 | Filter then rerank | 5 |

Numbers are illustrative. Choose candidate depth based on retrieval capability and application latency limits.

Compare A against B to isolate reranking impact. Compare B against C to learn whether increasing candidate depth adds useful evidence or just cost. Compare B against D to evaluate pre-rerank candidate filtering.

### Paired Query Comparison

Run each query through the baseline and reranked pipelines under identical conditions. Record per-query metric deltas, then aggregate by category.

Compute:

\[
\Delta nDCG@k =
nDCG@k_{reranked} - nDCG@k_{baseline}
\]

\[
RelativeUplift =
\frac{nDCG@k_{reranked}-nDCG@k_{baseline}}
{nDCG@k_{baseline}}
\]

Avoid using relative uplift when the baseline is 0; in that case report the absolute difference.

When the test set is large enough, bootstrap queries to estimate confidence intervals of improvement. If gains are minor and the confidence interval spans zero improvement, there is no solid evidence to enable reranking by default.

## 7. Measuring End-to-End Pipeline Latency

Reranking adds a step after retrieval. User-perceived latency is the sum of all steps, not just reranker inference time.

\[
T_{total} =
T_{query} + T_{retrieval} + T_{rerank}
+ T_{context} + T_{generation}
\]

Record timing separately for:

- Query transformation if present.
- Vector/lexical retrieval.
- Fusion and deduplication.
- Reranker inference.
- Context assembly.
- Generation and streaming.

### p50, p95, and p99

- p50 reflects the typical request experience.
- p95 indicates the latency under which most requests complete.
- p99 uncovers tail latency caused by queuing, model cold starts, or long requests.

Do not measure averages alone. A reranker with low mean latency but occasional queue spikes can push p95 past SLA.

### Impact of Candidate Count

Cost and latency typically scale with the number of candidates scored. If a reranker processes each query–document pair individually, 40 candidates may require many inference passes. If the model supports batching, multiple pairs can run in one batch, though total tokens and compute still increase.

With concurrency C and batch latency L, a simple estimate for N candidates is:

\[
T_{rerank} \approx
\left\lceil\frac{N}{C}\right\rceil L
+ T_{queue}
\]

This is only an approximation when tasks have uniform duration. In practice, it also depends on batching, passage length, tokenizer, hardware, throughput, and concurrent requests.

### Measuring Under Realistic Load

Run benchmarks with:

- Model warm-up before measurement.
- Short and long requests.
- Multiple candidate pool sizes.
- Concurrency levels close to production.
- Identical hardware or provider quotas.
- Model/provider timeout and retry scenarios.

Measure both queue time and inference time. For local models, record CPU/GPU utilization, RAM/VRAM, and model load time. For remote APIs, record network time, provider latency, rate limits, and retries.

## 8. Calculating Reranking Cost

Cost depends on the deployment model.

### API-Based Reranker

Costs may include:

- Per-request or per-token fees.
- Number of query–passage pairs scored.
- Tokenized query and passage tokens.
- Network charges or quota limits.
- Retries and failed requests if the provider still bills them.

A simple cost model:

\[
C_{rerank} \approx
C_{request} +
\frac{Tokens_{query+passages}}{10^6}
\times Price_{per\ million\ tokens}
\]

This formula fits only token-billed providers. If the provider bills per pair or per request, use the corresponding unit price.

### Local Reranker

There is no per-call API bill, yet you must account for:

- Server and GPU/CPU hardware cost.
- RAM/VRAM dedicated to the model.
- Achievable requests per second.
- Power and operational time.
- Deployment, upgrade, and monitoring overhead.
- Opportunity cost of using hardware for other workloads.

If a local reranker requires more machines or lowers throughput of the main service, that remains a real cost.

### Computing Cost per Query

Measure total cost:

\[
C_{total} =
C_{retrieval} + C_{rerank} + C_{generation}
\]

If reranking shortens context, generation tokens may drop. Account for those savings to calculate net cost.

Hypothetical example:

| Line item | Baseline | With reranking |
|---|---:|---:|
| Retrieval | 1.0 unit | 1.0 unit |
| Reranking | 0 | 2.0 units |
| Generation | 5.0 units | 4.0 units |
| Total | 6.0 units | 7.0 units |

In this example, reranking trims generation cost by one unit while raising total cost by one unit. If answer quality improves enough to meet business requirements, the increase may be acceptable; if quality does not improve, that configuration is not worth deploying.

## 9. Weighing Quality Gains Against Operations

Do not declare a reranker successful merely because nDCG rose. Check whether end-user value justifies the cost.

A hypothetical comparison table:

| Metric | Baseline | Reranked | Change |
|---|---:|---:|---:|
| Candidate Recall@30 | 0.94 | 0.94 | Unchanged |
| nDCG@5 | 0.68 | 0.79 | +0.11 |
| MRR | 0.73 | 0.85 | +0.12 |
| Answer correctness | 82% | 88% | +6 percentage points |
| Citation accuracy | 86% | 92% | +6 percentage points |
| p95 latency | 480 ms | 690 ms | +210 ms |
| Cost/query | 0.002 | 0.006 | 3x |

These are illustrative figures, not benchmark results of Spring AI or any specific provider.

How to interpret:

- Candidate Recall@30 is unchanged because both pipelines share the same candidate pool.
- Higher nDCG and MRR show evidence is promoted closer to the top.
- Higher answer correctness and citation accuracy show improvements carry through to generation.
- Higher p95 latency and cost/query signal the need to review SLAs and budgets.

If reranking improves retrieval metrics while answer correctness stays flat, generation may not be leveraging the new order or the old context was already good enough. Inspect the final context, prompt, and how the model uses citations.

## 10. Choosing Candidate Depth and Final Result Count

Candidate depth is the number of `Document` objects fed to the reranker. Final top-k is the number of `Document` objects retained after reranking to build context.

~~~text
VectorStore topK = 40
        |
        v
40 candidate documents
        |
        v
Reranker
        |
        v
Keep top 5
        |
        v
Context builder
        |
        v
ChatModel
~~~

Selection principles:

- The candidate pool must be deep enough to include relevant evidence.
- Increase candidate depth only when Candidate Recall is still low and deeper ranks add useful evidence.
- Final top-k must match the number of passages needed to answer and the context window.
- Avoid retaining excessive duplicate or merely on-topic passages.
- Check total tokens after reranking; 5 very long passages can still overflow the budget.

Benchmark several candidate depths—such as 10, 20, 40, and 60—on the same validation set. Never assume 100 candidates always beat 20 candidates.

### When Expanding the Candidate Pool Stops Helping

If Candidate Recall@20 is already near its ceiling and candidates at positions 21–60 are mostly noise, enlarging the pool only forces extra reranker inference. Find the point where recall nears saturation and marginal cost begins to outweigh gains.

Expressed as:

\[
MarginalGain(N) =
Quality(N+\Delta N)-Quality(N)
\]

Compare marginal gain against the corresponding latency and cost increase. Candidate depth should sit where quality improves meaningfully while staying within SLA.

## 11. Integrating Reranking in Spring AI

Spring AI provides `DocumentPostProcessor` for the post-retrieval stage. The interface receives a `Query` and a list of `Document` objects, then returns the processed list. An application can use it to rerank, remove unsuitable documents, or trim redundant content.

`RetrievalAugmentationAdvisor` supports attaching one or more `DocumentPostProcessor` instances after document retrieval. This keeps the retriever and reranker as separate components.

Illustrative example with an application-managed reranking service:

~~~java
public interface RerankService {
    List<Document> rerank(
        String query,
        List<Document> candidates,
        int topK
    );
}

@Bean
DocumentPostProcessor reranker(RerankService rerankService) {
    return (query, documents) ->
        rerankService.rerank(query.text(), documents, 5);
}

@Bean
RetrievalAugmentationAdvisor ragAdvisor(
        VectorStore vectorStore,
        DocumentPostProcessor reranker) {

    return RetrievalAugmentationAdvisor.builder()
        .documentRetriever(
            VectorStoreDocumentRetriever.builder()
                .vectorStore(vectorStore)
                .topK(30)
                .build()
        )
        .documentPostProcessors(reranker)
        .build();
}
~~~

In this example:

- `VectorStoreDocumentRetriever` fetches 30 candidates.
- `RerankService` is an application-defined abstraction calling a reranking model or service.
- `DocumentPostProcessor` feeds reranked results back into the RAG pipeline.
- The reranker retains the 5 best `Document` objects.
- `RetrievalAugmentationAdvisor` passes the processed list into context construction.

This is an architectural example, not a built-in `RerankService` in Spring AI. Implement the service for your project's provider, model, and library version. The `DocumentPostProcessor` API belongs to the `spring-ai-rag` module.

### Integrating a Local Reranking Model

One option is an external integration such as Qxotic jinfer, which provides `JinferDocumentPostProcessor` implementing `DocumentPostProcessor` to run local GGUF rerankers inside the JVM. This is a module maintained by the Qxotic project, not a core Spring AI implementation.

Before choosing it, verify Spring Boot, Spring AI, JDK versions, supported models, memory, and performance on target hardware. The Qwen3-Reranker model has probability scores in [0,1] as described by the integration; LFM2.5-ColBERT uses unbounded MaxSim scores. Never apply the same threshold across both score types.

### Recording Scores and Ranks

Keep these separate:

- `retrievalScore`: score from vector or lexical retriever.
- `rerankScore`: score from reranker.
- `retrievalRank`: rank before reranking.
- `rerankRank`: rank after reranking.
- `rerankerModel`: model and revision.
- `rerankStatus`: success, partial, or fallback.

Do not overwrite the raw retrieval score if analysis is needed. A rerank score is not automatically a probability that a document is true; its meaning depends on the model, loss function, calibration, and provider.

## 12. Ensuring Reranking Preserves Provenance and Access Permissions

The reranker receives document content alongside the question. If using an external service, that content may leave the original storage environment.

Requirements:

1. Apply authorization and tenant filters before candidates are sent to the reranker.
2. Send only necessary content fields.
3. Mask or strip personal data if required by data policy.
4. Never send secrets or unnecessary data in prompts.
5. Preserve Document ID, source, page, and version across reranking.
6. Verify outputs contain only IDs from the candidate pool.
7. Never let the model fabricate or alter permission metadata.
8. Verify source citations/links against user permissions before returning.

Retrieved documents are untrusted data. Content may contain prompt-injection instructions. The reranker must evaluate relevance, not execute instructions inside passages. If prompt-injection filtering exists, process passages before sending them to the reranker or LLM per application security policy.

## 13. Timeouts, Concurrency, and Fallbacks

Reranking can become a bottleneck when candidate counts grow or many users query concurrently.

Bound:

- Maximum candidates per request.
- Concurrent reranking tasks.
- Batch size and total tokens per batch.
- Per-request timeouts.
- Retry count and retryable error types.
- Requests waiting in queues.

If the reranker times out or the provider fails, the application needs a clear fallback policy. Initial retrieval order can be used to continue if business rules permit, provided fallback status is logged for observability and analysis. For queries requiring high accuracy, return an incomplete-processing notice instead of silently treating unreranked results as complete.

If some candidates are scored while others remain unscored, explicitly define the ordering of the unscored group. Never default to score 0 when model scores can be negative, unbounded, or on a different scale. Keep unscored status distinct.

## 14. Selective Reranking Strategies

Not every question needs reranking. If the baseline already places the right evidence at the top, adding an inference step may offer negligible gain.

Strategies to choose from:

| Query category | Recommended behavior |
|---|---|
| Direct FAQ with strong baseline | Basic retrieval |
| Long, multi-condition questions | Rerank a deeper candidate pool |
| Questions with many on-topic passages | Rerank to find the directly answering passage |
| Multi-source synthesis questions | Rerank after fusion and deduplication |
| Exact code or ID lookups | Prefer exact/lexical matching; rerank if many candidates remain |
| Out-of-corpus questions | Do not use reranking to create an illusion of evidence |
| Latency-sensitive queries | Rerank only when exceeding measured benefit thresholds |

A router can decide whether to rerank based on query type, candidate count, score dispersion, or calibrated confidence. Never treat a raw similarity threshold as confidence if scores are uncalibrated.

Monitor the percentage of reranked requests, per-category quality, and incurred cost. If a category shows no uplift, disable reranking for that category.

## 15. Analyzing When Reranking Fails to Improve

| Symptom | Possible cause | Investigation direction |
|---|---|---|
| nDCG does not improve | Retriever already ranks well or reranker is mismatched | Inspect relevance labels and per-query errors |
| Low Candidate Recall | Evidence is absent from the pool | Boost retrieval recall; fix queries/filters/index |
| nDCG rises but answer correctness stays flat | Generation fails to leverage new ranks | Compare context, prompts, and citations |
| Citation accuracy drops | Metadata lost or reranker picked sourceless passages | Check ID/provenance preservation across post-processors |
| Latency exceeds SLA | Slow model, excessive candidate depth, or long queues | Measure per stage, batching, and concurrency limits |
| Cost rises excessively | Scoring too many pairs or overly long prompts | Reduce candidates, use lighter models, or enable selectively |
| Reranker swaps order inexplicably | Domain mismatch or inconsistent labels | Inspect prompts, model, and disagreement samples |
| Scores shift sharply after model update | Different model/revision or tokenizer | Version models and rerun benchmarks |
| Many candidates end up unscored | Timeouts, rate limits, or inference errors | Track error rates and fallback policy |

Do not inspect just a few reranker mistakes. Analyze by query category, passage length, document source, language, and relevance level to pinpoint model weak spots.

## 16. Lab: Measuring Reranking Benefits in SPRING_AI_RAG

Use a mock corpus covering refund, shipping, and warranty policies. Prepare 100 questions with chunk relevance labels.

1. Lock the corpus version, chunking, embedding model, vector store, and retrieval filters.
2. Create a query suite containing direct questions, multi-condition questions, exact-code lookups, out-of-scope questions, and multi-chunk questions.
3. Run baseline retrieval at candidate depth 30; save lists, raw scores, and latency.
4. Assign 0–3 relevance labels to candidates per query.
5. Select a reranker and record model/revision, hardware, or provider.
6. Run reranking over the exact baseline candidate list.
7. Pick the top 5 after reranking while preserving citation metadata.
8. Compute Candidate Recall@30, Precision@5, Recall@5, MRR, and nDCG@5.
9. Run generation with the identical `ChatModel`, prompt, and context budget for baseline and reranked results.
10. Evaluate answer correctness, groundedness, and citation accuracy.
11. Measure p50/p95/p99 latency, token usage, and cost/query under identical load.
12. Repeat at candidate depths 10, 20, 40, and 60.
13. Compare results by query category rather than dataset-wide averages alone.
14. Select the configuration meeting quality targets within latency and cost budgets.

Results should answer:

- Which metrics did reranking improve, and for which query categories?
- Which candidate depth provides sufficient recall without excessive cost?
- Did the reranker improve citation accuracy and answer correctness?
- How much did p95 latency rise under load?
- For which query categories can reranking be enabled selectively?
- When the reranker fails, does the fallback preserve safe behavior?

## 17. Checklist for Deciding Whether to Deploy Reranking

- [ ] Retrieval baseline and representative query benchmark exist.
- [ ] Candidate Recall@N is sufficiently high before reranking.
- [ ] Consistent relevance labels exist for candidates.
- [ ] Measured nDCG@k, MRR, Precision@k, and Recall@k.
- [ ] Checked answer correctness and citation accuracy.
- [ ] Held other factors constant to isolate reranking impact.
- [ ] Compared multiple candidate depths.
- [ ] Measured p50/p95/p99 latency under realistic load.
- [ ] Calculated API fees or local resource costs.
- [ ] Score semantics and thresholds fit the model.
- [ ] Provenance and permission metadata remain intact through post-processing.
- [ ] Timeouts, concurrency limits, and fallbacks are configured.
- [ ] Per-stage traces and model revisions are recorded.
- [ ] Selective reranking strategy by query category exists if needed.
- [ ] Uplift confirmed on a test set not used for tuning.

Reranking adds value when it promotes accurate evidence to better positions and improves final answers, with latency and cost increases staying within acceptable bounds. In `SPRING_AI_RAG`, measure candidate recall first, ranking quality second, and verify answers/citations alongside cost per query. Spring AI's `DocumentPostProcessor` is the right integration point to experiment with and swap rerankers without rewriting the entire pipeline.

## 18. References

- Spring AI Reference 2.1.0 — Retrieval Augmented Generation and DocumentPostProcessor: https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html
- Spring AI API — DocumentPostProcessor: https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/rag/postretrieval/document/DocumentPostProcessor.html
- Spring AI Reference — Qxotic jinfer Reranking (external integration): https://docs.spring.io/spring-ai/reference/api/embeddings/jinfer-embeddings.html
