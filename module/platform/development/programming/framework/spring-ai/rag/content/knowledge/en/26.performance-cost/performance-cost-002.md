# Counting Model Invocations Caused by Rewrite and Multi-Query

In Retrieval-Augmented Generation (RAG), query rewriting and multi-query expansion can improve document retrieval when a question is ambiguous, lacks context, or uses different wording from the corpus. In return, these steps may invoke additional chat models, generate additional embeddings, and trigger multiple queries against the vector store. If the development team only looks at the number of user questions or the final model call that generates the answer, they will underestimate the true cost of the pipeline.

To estimate accurately, you must distinguish **ChatModel invocations**, **EmbeddingModel invocations**, **data store retrieval requests**, and **generated query variants**. These are different units. A single LLM call can produce multiple query variants; each variant can lead to a separate vector query; a vector store may call the embedding provider once per query or batch multiple queries depending on adapter capabilities. You cannot treat the number of variants as the number of chat model calls.

In **SPRING_AI_RAG**, Spring AI provides abstractions such as **QueryTransformer**, **RewriteQueryTransformer**, **CompressionQueryTransformer**, **MultiQueryExpander**, **DocumentRetriever**, **VectorStore**, and **ChatClient** to build pipelines. The application must decide which steps run, how many variants to generate, whether to retain the original query, how to handle batching, retries, caching, and conditional enable/disable rules by question type. This lesson presents how to count each type of call, formulate cost models, calculate latency impact, and measure actual usage in Spring AI.

## 1. Distinguishing Four Commonly Confused Numbers

When a question passes through rewrite and multi-query, record at least four quantities:

| Quantity | Meaning | Example |
|---|---|---|
| ChatModel invocation | A single application request asking a chat model to process a prompt | One rewrite or one expansion |
| Query variant | An independent query string created for searching | Original query, rewritten query, three variants |
| Embedding request/item | Request sent to the embedding provider and number of texts embedded | One batch request containing four queries |
| Retrieval request | An actual query sent to a vector store or search backend | Four queries × two sources = up to eight queries |

A single ChatModel call can return a list of four query variants. In that case, the number of query variants is four, while the number of ChatModel invocations to produce them is still one. Conversely, if the application calls a model separately for each sub-question, invocations scale with the number of sub-questions.

Similarly, one VectorStore call is not necessarily one EmbeddingModel call. The adapter may embed the query internally, reuse an existing vector, or use a batch API. Therefore, cost calculations must measure at each provider and backend boundary rather than inferring one number from another.

## 2. How Many Calls Does Query Rewrite Typically Generate?

Query rewrite uses a chat model to turn the current question into a query better suited for retrieval. For example:

~~~text
History:
The user is asking about the battery warranty policy for model X.

Original query:
What about the case where the battery has already been replaced once?

Rewritten query:
Under the battery warranty policy for model X, is a device whose battery has been replaced once
still eligible for warranty?
~~~

For a typical single rewrite:

- One input query is sent to a transformer.
- The transformer calls ChatModel once to generate a new query.
- The result is usually a single rewritten query.
- The retriever uses the new query to search.

Thus, a single rewrite typically adds **one ChatModel invocation** for every request eligible for rewriting. If the transformer only runs when the question is detected as history-dependent, standalone questions may not incur this call.

Some pipelines include multiple model-backed steps such as history compression, rewrite, translation, or intent classification. If each step makes its own ChatModel call, total invocations equal the sum of steps actually executed. Do not lump them into a single call just because they all prepare the query.

## 3. How Many Calls Does Multi-Query Expansion Typically Generate?

Multi-query expansion uses an LLM to generate multiple phrasings or sub-queries from a single question. The goal is to raise recall when a single phrasing fails to match the wording in documents.

For example, the question "How do I recover a locked account?" can be expanded into:

1. Procedure for unlocking a user account.
2. Identity verification requirements when an account is locked.
3. Reasons why the system locks an account.
4. How to submit a support request to restore access.

If **MultiQueryExpander** is configured to generate four variants in one prompt and one response, there is normally only **one ChatModel invocation** to create all four queries. Four is the number of variants, not four LLM calls.

Next, each query variant may be sent to the retriever. With four queries and one vector store, the pipeline may execute four retrieval requests. If querying two independent sources per variant, there can be up to eight retrieval requests. These are search backend calls, not ChatModel calls.

The actual variant count depends on the expander configuration, prompt, question decomposition behavior, and whether the original query is kept. Do not assume a fixed default across Spring AI versions.

## 4. Calculating Total ChatModel Invocations per Request

Let:

- \(R\): number of rewrites executed.
- \(M\): number of multi-query expansions executed.
- \(D\): number of query decompositions or sub-question generations executed.
- \(C\): number of compressions/translations/classifications using ChatModel.
- \(K\): number of rerankings or document decisions using ChatModel.
- \(G\): number of ChatModel calls to generate the answer.
- \(A\): number of ChatModel calls for advisors or other auxiliary steps.

Total logical ChatModel invocations at the application level:

\[
N_{chat} = R + M + D + C + K + G + A
\]

This is the logical call count before retries. If a step is conditionally skipped, its variable is 0. If a step is called twice to repair output or handle multiple sub-questions, count both.

For a pipeline with only rewrite, multi-query, and answer generation:

\[
N_{chat} = R + M + G
\]

If both rewrite and expansion run exactly once, followed by one answer generation:

\[
N_{chat} = 1 + 1 + 1 = 3
\]

That is three ChatModel calls for one request, not six or seven simply because expansion produced multiple query variants.

## 5. Comparison Table of Common Configurations

Assume each request has one question, answer generation runs once, and retries, rerankers, or model-based filters are excluded:

| Configuration | Rewrite calls | Expansion calls | Answer calls | Total ChatModel calls |
|---|---:|---:|---:|---:|
| No rewrite, no multi-query | 0 | 0 | 1 | 1 |
| Single rewrite | 1 | 0 | 1 | 2 |
| Single multi-query generating 4 variants | 0 | 1 | 1 | 2 |
| Rewrite then single multi-query | 1 | 1 | 1 | 3 |
| Two sub-questions, each rewritten and expanded separately | 2 | 2 | 1 | 5 |

This table assumes each transformer calls ChatModel once per execution. If the application builds one combined prompt for two sub-questions, invocation counts may differ; measure the actual implementation.

## 6. Query Variants and Retrieval Requests

Let:

- \(V\): number of query variants sent to retrieval after all transformation steps.
- \(S\): number of retrieval sources queried per variant.
- \(F\): number of retrieval requests.

If every variant is sent to every source:

\[
F = V \times S
\]

Examples:

| Query variants | Number of sources | Retrieval requests |
|---:|---:|---:|
| 1 | 1 | 1 |
| 4 | 1 | 4 |
| 4 | 2 | 8 |
| 6 | 3 | 18 |

If a router sends each variant to only a subset of sources, count actual query-source pairs instead of multiplying all combinations. If a retriever supports batch search, network requests may be fewer than queries processed; still record both query count and item count to understand load.

When combining rewrite and expansion, clearly define which query expansion receives:

- Rewrite produces one normalized query, and expansion generates \(V\) variants from it.
- Expansion may retain the original query in the output list if configured.
- Some pipelines retain both the original query and rewritten variants.

Do not double-count the original query. Count the final list of queries actually sent to the retriever.

## 7. Multi-Query Does Not Necessarily Create One Embedding Request per Variant

If the vector store takes query text and generates embeddings internally, each variant can trigger an embedding operation. However, the number of provider requests depends on the adapter and batching support.

Let:

- \(V\): number of query texts requiring embedding.
- \(B\): maximum number of texts sent in one embedding batch supported by the adapter/provider.
- \(E\): number of embedding requests if the application batches maximally.

Estimate:

\[
E = \left\lceil \frac{V}{B} \right\rceil
\]

If the adapter embeds queries one by one, \(B=1\), so \(E=V\). If the adapter can embed a list in one request, request count can be lower than \(V\). Practical batch limits also depend on provider constraints, token limits, payload size, and vector store adapter implementation.

Besides request count, record the number of embedding input items and total text tokens embedded. A batch of eight queries still processes eight texts, so embedding cost generally scales with the total tokens across all eight queries even when sent as a single HTTP request.

## 8. Complete Counting Example for Rewrite Combined with Multi-Query

Suppose a request has this configuration:

- Query rewrite runs once.
- Multi-query expansion generates three variants, including the original query in the final list, making three queries total.
- One vector store.
- Embedding provider accepts only one query per request.
- Answer generation runs once.
- No reranker, retries, or compression.

Result:

| Component | Count |
|---|---:|
| ChatModel rewrite | 1 |
| ChatModel multi-query expansion | 1 |
| ChatModel answer generation | 1 |
| Total ChatModel invocations | 3 |
| Query variants | 3 |
| Embedding requests | 3 |
| Vector retrieval requests | 3 |

With the same configuration, if the embedding adapter supports batching three queries in one request, embedding requests can drop to one, while three queries are still embedded. Total ChatModel invocations remain three.

If an additional keyword search backend is queried for each variant, there are three more retrieval requests to the keyword engine. These do not increase ChatModel calls unless the keyword search invokes a model.

## 9. Calculating Cost by Model Call Type

Not all ChatModel invocations cost the same. Rewrite and expansion typically have shorter outputs than answer generation, though their prompts may include long history or many examples. Therefore, calculate cost using input/output tokens per stage.

Let:

- \(P_i\): price per million input tokens for the model at stage \(i\).
- \(Q_i\): price per million output tokens for the model at stage \(i\).
- \(T^{in}_i\): input tokens at stage \(i\).
- \(T^{out}_i\): output tokens at stage \(i\).

ChatModel cost:

\[
Cost_{chat} =
\sum_i \left(
\frac{T^{in}_i P_i}{10^6} +
\frac{T^{out}_i Q_i}{10^6}
\right)
\]

Embedding cost:

\[
Cost_{embedding} =
\frac{T_{embedding} \times P_{embedding}}{10^6}
\]

Total retrieval and serving cost can also include:

\[
Cost_{request} =
Cost_{chat} + Cost_{embedding} +
Cost_{vectorDB} + Cost_{keyword} + Cost_{rerank} + Cost_{infra}
\]

Pricing depends on provider, model, region, tier, and time. Use actual deployment rate cards for calculation; do not apply one generic price across all models. If a reranker or compression step uses a separate model, allocate it to the corresponding cost category.

## 10. Token-Based Cost Estimation Example

Suppose a request has:

| Stage | Input tokens | Output tokens |
|---|---:|---:|
| Rewrite | 900 | 90 |
| Multi-query expansion | 500 | 220 |
| Answer generation | 5,000 | 500 |

Totals:

- Input: 6,400 tokens.
- Output: 810 tokens.
- Total ChatModel tokens: 7,210 tokens.
- ChatModel invocations: 3.

If rewrite and multi-query are skipped, leaving only answer generation:

- Input: 5,000 tokens.
- Output: 500 tokens.
- ChatModel invocations: 1.

The extra cost is not merely two extra requests. Rewrite and expansion have their own input/output tokens; expansion can increase embeddings and vector searches; retrieving more results can also enlarge context size if the joiner does not deduplicate. Measure the entire path instead of only checking token prices of the two auxiliary prompts.

## 11. Latency Impact: Sequential vs. Parallel

Rewrite and multi-query are typically dependent steps when expansion consumes the rewritten query:

~~~text
User query
   |
Rewrite model call
   |
Multi-query model call
   |
Generate V query variants
   |
Embedding / retrieval fan-out
   |
Merge / rerank / context build
   |
Answer model call
~~~

If rewrite and expansion must run sequentially, preprocessing time is roughly the sum of both model call latencies plus retrieval and merge time:

\[
T_{pre} \approx T_{rewrite} + T_{expand} +
T_{embedding/retrieval} + T_{merge}
\]

Per-variant retrieval queries can run in parallel. Then the retrieval group wait time is close to the slowest query plus overhead rather than the sum of all queries. However, parallel fan-out increases concurrent load on the vector store and embedding provider.

If rewrite and expansion are independent, you could consider running them in parallel on the original query, though the results will differ from a rewrite-then-expand pipeline. Only do this after evaluating quality; do not change execution order just to shave latency.

## 12. Counting Retries and Fallbacks Properly

One logical call can trigger multiple attempts:

- Timeout before the provider returns a result.
- HTTP 429 or transient error.
- Unparseable output requiring the application to request a fix.
- Fallback to another model.
- Retries configured by SDK, framework, or gateway policies.

Distinguish:

- **Logical invocation:** one business operation, e.g. rewriting one query.
- **Provider attempt:** each request sent to a model provider.
- **Successful response:** the attempt that returns an accepted result.

If rewrite has one logical invocation but two provider attempts due to a retry, actual cost may include both calls if the provider bills for them. Do not assume retries are always free or always billed once.

A general formula:

\[
N_{attempts} = \sum_{j=1}^{N_{logical}} attempts_j
\]

When reporting, record both logical invocations and provider attempts. Counting only successful responses causes dashboards to underreport costs during retries or errors.

## 13. How Caching Changes Call Counts

Caching can avoid repeating certain steps:

| Cache | Can reduce | Cache key requirements |
|---|---|---|
| Rewrite result | ChatModel rewrite calls | Query, relevant history, prompt version, model, language |
| Multi-query result | ChatModel expansion calls | Canonical query, expander prompt/model/version, config |
| Query embedding | Embedding requests | Exact query text, embedding model/version, preprocessing |
| Retrieval result | Vector/keyword search | Query/embedding, tenant, ACL, filter, index/corpus version |
| Final answer | Answer generation calls | Query, context/evidence version, prompt/model, user scope and policy |

A cache hit can reduce the corresponding stage's invocation count to 0 for that request. However, a cache key missing history or model version can return a stale or out-of-context rewritten query. Retrieval caches must never be shared across tenants when access permissions differ.

Do not cache query rewrites using only the latest question if the rewrite depends on conversation history. Do not cache multi-query outputs across prompt or variant-count changes without invalidation. Track hit rate, miss rate, and calls actually avoided.

## 14. When Should Rewrite and Multi-Query Run?

Do not enable both for every request. Each step needs a clear purpose:

| Question characteristic | Rewrite | Multi-query |
|---|---|---|
| Standalone, clear question | Usually unnecessary | Usually unnecessary |
| Contains pronouns or references to history | May be needed to resolve entities | Only if more phrasings are needed after clarification |
| Uses terminology different from documents | Can normalize terms | Useful for generating synonym variants |
| Multi-faceted question | Can rewrite into a clearer form | Useful to expand coverage across facets |
| Very short, ambiguous query | Rewrite or ask user to clarify | Should not expand an unclear intent into guesses |
| Exact keywords like error codes/IDs | Careful, avoid altering tokens | May add noise if generating unnecessary variants |

For queries containing IDs, contract codes, versions, monetary amounts, negations, or conditions, verify that transformers preserve those constraints. When intent is uncertain, ask the user for clarification instead of generating multiple speculative variants.

## 15. Choosing Variant Count by Marginal Benefit

Increasing variant count generally improves recall up to a point, while also increasing embedding, retrieval, merging, and context noise. Do not pick a high variant count just because the model can produce them.

Evaluate across levels of \(V\):

| Variant count | What to measure |
|---:|---|
| 1 | Baseline with original or rewritten query |
| 2 | Is the incremental recall gain meaningful? |
| 3 | Does it uncover new evidence or mostly duplicates? |
| 4–5 | Does the quality gain still justify cost and latency? |
| Higher | Does it raise duplicates/noise or exceed context budget? |

A simple criterion:

\[
MarginalBenefit(V) =
Quality(V) - Quality(V-1)
\]

Compare marginal benefit against marginal cost and latency. If going from three to five variants yields minimal recall improvement while nearly doubling retrieval requests, three variants may be the better fit. Acceptable thresholds depend on your dataset and product goals.

## 16. Multi-Query and Query Decomposition Are Not the Same

Both techniques can generate multiple queries, but they serve different purposes:

- **Multi-query expansion:** generates multiple phrasings of the same intent to improve document matching.
- **Query decomposition:** splits a compound question into sub-questions that each require separate evidence.

For example, the question "Compare the warranty period and battery replacement process of model A and model B" can be decomposed into sub-questions for model A warranty, model B warranty, model A battery replacement, and model B battery replacement. Each sub-question can then be expanded into multiple variants.

If there are \(D\) sub-questions and each generates \(V\) variants, total retrieval queries can reach:

\[
Q_{retrieval} = D \times V
\]

However, ChatModel calls do not have to be \(D \times V\). If a single decomposition call produces all sub-questions and one expansion call processes the list, there may be only one or a few invocations per stage. If the application calls the model separately per sub-question, invocations rise accordingly. Measure based on the actual implementation.

## 17. Conditional Pipeline Example in Spring AI

A service can choose transformers by question type before calling the retriever. The `Query`, `QueryTransformer`, and `QueryExpander` interfaces belong to Spring AI's RAG model; policy-based strategy selection is application logic.

Illustrative orchestration flow:

~~~java
Query prepared = new Query(userQuestion);

if (policy.requiresHistoryRewrite(userQuestion, history)) {
    prepared = rewriteQueryTransformer.transform(prepared);
}

List<Query> queries;
if (policy.requiresMultiQuery(prepared)) {
    queries = multiQueryExpander.expand(prepared);
}
else {
    queries = List.of(prepared);
}

List<Document> candidates = documentRetriever.retrieve(queries);
List<Document> context = documentPostProcessor.process(candidates);
String answer = answerGenerator.generate(userQuestion, context);
~~~

This is pseudocode illustrating execution order and counting points, not a complete method signature applicable across all Spring AI versions. Check the exact parameter types and APIs of `QueryExpander` and `DocumentRetriever` in your active dependencies. `policy`, `answerGenerator`, and the transformer selection logic are application components.

Points to measure:

- Increment the rewrite counter when the transformer is actually invoked.
- Increment the multi-query counter when the expander is actually invoked.
- Record query variant count after expansion.
- Record embedding items and provider requests.
- Record retrieval requests by source.
- Record document counts before and after merging and post-processing.
- Record ChatModel calls for answer generation separately.

## 18. Measuring Actual Calls with Micrometer

Create per-stage metrics instead of counting only total requests:

~~~java
import io.micrometer.core.instrument.MeterRegistry;

class RagCallMetrics {

    private final MeterRegistry registry;

    RagCallMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    void recordRewrite() {
        registry.counter("rag.model.invocations", "stage", "rewrite")
            .increment();
    }

    void recordMultiQuery() {
        registry.counter("rag.model.invocations", "stage", "multi_query")
            .increment();
    }

    void recordAnswer() {
        registry.counter("rag.model.invocations", "stage", "answer")
            .increment();
    }

    void recordQueryVariants(int count) {
        registry.summary("rag.query.variants").record(count);
    }

    void recordRetrievalRequest(String source) {
        registry.counter("rag.retrieval.requests", "source", source)
            .increment();
    }
}
~~~

This is application-defined instrumentation. Place counters at the actual boundary where the model or retriever is called; placing them before a cache lookup may count calls that never sent a request. To count provider attempts, instrument at the HTTP client/provider boundary or pull usage/telemetry reported by the provider.

Do not use raw queries, conversation IDs, document IDs, tenant IDs, or user IDs as metric tags because cardinality can grow unboundedly and expose sensitive data. Use low-cardinality tags such as stage, model family, source type, and result. Detailed traces and logs must follow access and retention policies.

## 19. Estimating Average Cost by Request Volume

Suppose there are \(U\) user requests over a period. Let \(p_r\) be the fraction running rewrite and \(p_m\) be the fraction running multi-query, with each stage running at most once:

\[
N_{rewrite} = U \times p_r
\]

\[
N_{multi} = U \times p_m
\]

\[
N_{answer} = U
\]

\[
N_{chat} = U(1 + p_r + p_m)
\]

For example, with 100,000 user requests/month, 30% running rewrite and 20% running multi-query:

| Stage | Rate | Logical invocations |
|---|---:|---:|
| Answer generation | 100% | 100,000 |
| Rewrite | 30% | 30,000 |
| Multi-query | 20% | 20,000 |
| Total | — | 150,000 |

In this example, 150,000 is the number of ChatModel logical invocations, before accounting for retries, query decomposition, reranking, or compression. If the 20,000 expansion invocations average four variants each, there are 80,000 variant outputs (or another number if including the original query), which does not mean 80,000 ChatModel calls.

If both rewrite and multi-query run together on 10% of requests, clarify whether the two rates overlap. The general formula uses the actual count of requests executing each stage; do not blindly add percentages when cohorts overlap or run multiple executions.

## 20. Forecasting Cost with Retries and Multiple Sub-Questions

For complex requests, sum by actual execution count per stage:

\[
N_{chat} =
\sum_{u=1}^{U}
(R_u + M_u + D_u + C_u + K_u + G_u)
\]

Where each variable is the actual number of logical invocations for request \(u\), which can exceed one if a stage runs per sub-question or needs output repair. Then compute provider attempts to estimate the actual bill.

Example:

- 1 rewrite.
- 1 decomposition.
- 3 sub-questions, each expanded once separately.
- 1 reranking.
- 1 answer generation.

Total logical ChatModel invocations:

\[
1 + 1 + 3 + 1 + 1 = 7
\]

If a single expansion call handles all three sub-questions, the total could be five instead of seven. Prompt packaging and API design determine invocation counts; the number of generated queries does not by itself determine model call counts.

## 21. Optimizing Without Losing Retrieval Quality

Measures that can reduce cost:

- Run rewrite only when the query depends on history or has ambiguous structure.
- Run multi-query only when the baseline shows single-query recall is low.
- Use a single expansion call to generate a list of variants instead of separate calls per variant.
- Cap variant counts and deduplicate before retrieval.
- Use batch embedding when supported by the provider and adapter.
- Run parallel retrieval with bounded concurrency.
- Cache transformer outputs by query, history, and version.
- Skip reranking or compression when unnecessary and backed by evaluation.
- Use a smaller model for query transformation if quality is verified.
- Set deadlines and retry budgets per stage.

Do not cut variants by stripping queries that carry critical constraints. Never share caches across tenants or corpus versions. Every optimization must be evaluated on retrieval recall, context coverage, faithfulness, citation accuracy, and latency.

## 22. Benchmarking Workflow to Choose the Right Call Count

To decide whether to use rewrite, multi-query, or both:

1. Create a baseline using only the original query.
2. Run a rewrite-only configuration.
3. Run a multi-query-only configuration across several variant counts.
4. Run a rewrite-then-multi-query configuration if there is reason to need both.
5. Use the same golden dataset and corpus snapshot.
6. Measure ChatModel invocations, provider attempts, and input/output tokens.
7. Measure embedding requests/items, retrieval requests, and source counts.
8. Measure Recall@k, Precision@k, MRR/nDCG, context coverage, and answer quality.
9. Measure p50/p95/p99 latency, cost/request, and error rate.
10. Perform paired comparisons by domain, language, and difficulty.
11. Pick the configuration whose quality gain fits your budget and SLOs.
12. Define conditional enable/disable policies by query group and continue monitoring in production.

Do not pick a configuration solely because it achieves the highest Recall@k. If expansion pulls in noisy documents, the context budget may fill with noise and answer faithfulness may drop. End-to-end quality is the ultimate goal.

## 23. Common Mistakes

- **Counting every query variant as one ChatModel call:** confusing the output count of one expansion call with model invocation count.
- **Ignoring embedding calls:** counting only ChatModel while forgetting that the vector store may embed each query.
- **Not separating retrieval requests from model calls:** skewing load and billing forecasts.
- **Double-counting the original query:** failing to check whether the expander includes the original query.
- **Ignoring retries:** logical calls end up lower than actual provider attempts.
- **Enabling rewrite and expansion for every request:** driving up costs even for already clear queries.
- **Expanding too many variants:** increasing retrieval noise, duplicates, and latency.
- **Not measuring tokens per stage:** rewrite prompts with long history can cost more than expected.
- **Not versioning cache keys:** serving stale rewrite/expansion outputs after changing prompts or models.
- **Not measuring batching:** confusing embedding item counts with network request counts.
- **Optimizing call count alone:** degrading recall, coverage, or citation accuracy.

## 24. Practical Workflow in Spring AI RAG

When counting model calls caused by rewrite and multi-query, proceed in order:

1. Map the pipeline by stage: rewrite, expansion, decomposition, embedding, retrieval, rerank, compression, and answer.
2. Mark which stages actually call ChatModel, which call EmbeddingModel, and which only call a search backend.
3. Determine logical invocations of each transformer per request.
4. Determine final query variants, including rules for retaining the original query.
5. Calculate retrieval requests by query-source pairs or actual batching.
6. Calculate embedding requests and embedding items based on provider/adapter batching.
7. Count retries/fallbacks separately as provider attempts.
8. Measure input/output tokens per model stage and compute cost using the corresponding rate cards.
9. Measure sequential, fan-out, and queuing latencies separately.
10. Use Micrometer counters/Observations per stage; keep sensitive data out of metric tags.
11. Benchmark rewrite-only, multi-query-only, and combined setups on the same dataset.
12. Enable strategies conditionally and monitor quality, latency, and cost after deployment.

In Spring AI, `QueryTransformer` and `MultiQueryExpander` help structure query preparation steps; `VectorStoreDocumentRetriever` and adapters execute retrieval. To forecast cost accurately, the application must measure actual calls at each boundary. One expansion call can produce multiple queries with just a single ChatModel invocation; it is the final query count, batching behavior, and number of sources that govern resulting embedding and retrieval load. Separating these numbers allows designing RAG systems that meet search quality targets while staying within budget and latency bounds.

## 25. Self-Check

1. Why does the number of query variants not equal the number of ChatModel invocations?
2. How few ChatModel invocations can a single `MultiQueryExpander` call producing four variants require?
3. If rewrite runs once, expansion runs once, and answer generation runs once, what is the total number of ChatModel calls?
4. Why can retrieval requests equal the number of variants multiplied by the number of sources?
5. How does batching affect embedding request counts versus embedding item counts?
6. How should logical invocations and provider attempts be distinguished in retry scenarios?
7. Which fields must be included in cache keys for rewrite and multi-query results?
8. When should rewrite be enabled, and when should multi-query be enabled?
9. Why benchmark rewrite-only, multi-query-only, and combined setups on the same golden dataset?
10. Which quality metrics should be tracked alongside cost and latency?
