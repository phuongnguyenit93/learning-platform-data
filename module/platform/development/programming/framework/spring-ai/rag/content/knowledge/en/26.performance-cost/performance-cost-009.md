# Measuring Load and Cost on a Representative Question Set

A RAG pipeline may answer well during a single-user trial yet become slow, expensive, or less accurate when many users query it concurrently. Conversely, a change that trims token count or response latency may drop crucial documents, miss parts of a question, or raise the rate of ungrounded answers. Therefore, performance and cost must be measured on a representative question set under realistic load and alongside explicit quality criteria.

A RAG benchmark must answer three groups of questions:

- **Quality:** does the system retrieve the right evidence and produce answers that meet standards?
- **Performance:** how many requests can the system handle, and what is the latency of each stage and the full pipeline?
- **Cost:** how many tokens, embeddings, vector store resources, and infrastructure resources does each request consume, and what does one quality-passing answer truly cost?

Do not measure only average latency or token cost on a single question. Stratify test cases by intent, length, difficulty, and edge cases; run multiple load profiles; record the exact configuration; and compare results on the same test suite. This lesson explains how to build a reproducible measurement workflow for Spring AI RAG, from evaluation datasets to capacity, latency, and cost reports.

## Learning Objectives

After this lesson, you will be able to:

- Build a representative question set reflecting user behavior and hard RAG cases.
- Stratify test cases by intent, complexity, language, and evidence availability.
- Design reproducible benchmarks by pinning data, models, prompts, and indexes.
- Distinguish smoke, baseline, load, stress, spike, and soak tests.
- Measure throughput, concurrency, error rates, p50, p95, p99, and per-stage durations.
- Track input/output tokens, embeddings, reranking, caching, and infrastructure costs.
- Compute cost per request, cost per quality-passing answer, and monthly workload cost.
- Analyze trade-offs across quality, latency, and cost.
- Use Spring AI and Micrometer instrumentation to observe the pipeline.
- Build benchmark reports and regression gates for CI/CD.

## Why Use a Representative Question Set?

A simple question like "What is RAG?" usually needs one retrieval pass and a short answer. Another question might ask to compare multiple policies, find the latest version, synthesize several documents, handle missing sources, or enforce tenant filters. Those two requests consume vastly different resources.

If a benchmark uses only short questions, results will underestimate:

- Model invocation counts when using query rewriting, HyDE, or multi-query.
- Context token counts when retrieving many chunks.
- Reranker costs and multi-document synthesis overhead.
- Latency when the vector store returns large candidate sets.
- Failure rates when questions lack supporting evidence.
- Processing cost across languages or lengthy documents.

A representative question set must reflect both real traffic frequency and difficulty spread. Never pick only easy-to-answer questions or reuse only demo examples.

## Designing the Evaluation Dataset

### Stratifying by Intent and Complexity

Group questions into categories with distinct processing behavior:

| Question group | Characteristics | What to measure |
| --- | --- | --- |
| Direct lookup | Single fact or single document passage | Retrieval latency, precision, concise answer |
| Concept explanation | Needs synthesis across one or a few passages | Context size, completeness, groundedness |
| Multi-step procedure | Ordered steps or preconditions | Recall, completeness, synthesis latency |
| Comparison | Requires at least two sources or versions | Multi-document retrieval, citation coverage |
| Multi-part question | Contains multiple sub-questions | Query decomposition, model calls, completeness |
| Ambiguous question | Missing target entity or scope | Clarification rate, avoiding overly broad search |
| Unanswerable question | Corpus lacks the answer | Abstention accuracy, cost of unanswerable requests |
| Exact numbers/codes | Contains IDs, dates, amounts, or versions | Exact match, lexical retrieval, factual correctness |
| Time-sensitive question | Depends on version or effective date | Freshness, metadata filtering, source version |
| Access-controlled question | Requires tenant or ACL filters | Security correctness and filter latency |
| Multilingual question | Question and source in different languages | Retrieval quality and per-language tokens |
| Long, context-heavy question | Large prompt and context | Token budget, memory, latency, truncation |

Stratification catches configurations that boost easy questions while degrading critical categories. Tag each group with usage frequency and business impact to build meaningful aggregate weights.

### Labeling Test Cases

Each test case should store the question, intent, scope, gold facts, required aspects, supporting sources, and expected abstention behavior. Example:

~~~json
{
  "caseId": "policy-refund-multi-part-004",
  "question": "Compare the refund limit and approval level between the current policy and the previous version.",
  "intent": "compare_policy_versions",
  "language": "vi",
  "complexity": "multi_document",
  "expectedEvidence": [
    "refund-policy-v4",
    "refund-policy-v3"
  ],
  "requiredAspects": [
    "current_refund_limit",
    "previous_refund_limit",
    "current_approval_role",
    "previous_approval_role",
    "effective_version"
  ],
  "mustAbstain": false,
  "priority": "high"
}
~~~

This is an application-defined schema. `expectedEvidence` supports retrieval recall; `requiredAspects` supports completeness; gold facts and versioned sources support factual correctness, groundedness, and citation evaluation.

Another case should represent missing evidence:

~~~json
{
  "caseId": "unsupported-feature-012",
  "question": "Does the service support automatic renewal for the Enterprise plan on holidays?",
  "intent": "product_capability",
  "expectedEvidence": [],
  "requiredAspects": [],
  "mustAbstain": true,
  "priority": "medium"
}
~~~

If the corpus contains no information about this feature, the system must clearly state that no supporting evidence was found. A confident answer that invents a policy is a quality failure regardless of low latency and token usage.

### Dataset Size and Splits

The dataset must be large enough to represent query groups, yet reliable labeling and version management matter even more. A starting setup can include:

- A development split for iterating on prompts, retrieval, and chunking.
- A fixed benchmark split for comparing configurations.
- A held-out regression split to prevent overfitting to one question set.
- A sanitized or access-protected production sample split to check real traffic distributions.

Do not place identical questions or near-duplicates in both development and evaluation splits if testing generalization. Whenever updating the corpus, update document versions and expected evidence together; otherwise benchmarks fail due to stale gold data rather than pipeline regressions.

### Weighting by Traffic Usage

Groups do not need equal weights. Report two views:

1. **Macro average:** compute per-group scores first and average them so rare groups are not drowned out.
2. **Traffic-weighted average:** weight by expected request distribution to reflect typical user experience.

Never rely on traffic-weighted averages alone, because rare yet high-risk groups can vanish inside the average. Always report high-impact cohorts separately, such as access control, financial data, policies, and exact-figure lookups.

## Pinning Configuration for Reproducible Benchmarks

Two runs can be compared fairly only when you know exactly what changed between them. Every benchmark run should store a manifest:

| Category | Fields to record |
| --- | --- |
| Application | Git commit, build version, runtime configuration |
| Chat Model | Provider, model ID, model version if available, temperature, max output tokens |
| Embedding | Model ID, dimensions, query/document mode, version |
| Vector store | Backend, collection/index, metric, index parameters |
| Corpus | Dataset version, document/chunk count, content hash |
| Chunking | Splitter, chunk size, overlap, metadata schema |
| Retrieval | `top-k`, threshold, filters, query transformers |
| Reranking | Model, `top-n`, cutoff, configuration |
| Prompt | System/user template versions and context formatting |
| Cache | Cache type, TTL, warm/cold state |
| Infrastructure | CPU, memory, replicas, network, region |
| Benchmark | Dataset hash, load profile, concurrency, run duration |

Never compare two runs when one ran with a warm cache and the other with a cold cache without stating so explicitly. Nor should you change model, chunking, and `top-k` at the same time and credit a single change for an improvement.

## Designing Workloads and Load Profiles

### Types of Load Tests

| Test type | Purpose | How to run |
| --- | --- | --- |
| Smoke | Verify the pipeline works | A few requests on small data |
| Baseline | Measure performance under low load | Low, steady request rate |
| Load | Measure under expected production load | Ramp up to target traffic |
| Stress | Find saturation point and overload behavior | Ramp beyond expected capacity |
| Spike | Test sudden traffic surges | Sharp ramp up then down |
| Soak | Detect degradation over time | Sustain steady load for an extended duration |

Smoke tests cannot replace load tests. A system that answers one request accurately has not proven it handles 50 concurrent requests.

### Closed-Loop vs. Open-Loop Load

In closed-loop load testing, each virtual user sends the next request only after the previous one completes. When the system slows down, request submission slows down automatically. This models interactive users waiting for replies, yet can mask overload because incoming load drops as latency climbs.

In open-loop load testing, the load generator dispatches requests at a scheduled arrival rate regardless of response time. This tests whether the system sustains a target arrival rate. If the server slows down, queues grow rapidly and must be measured.

Use both where appropriate for your product. Document arrival rate, concurrency, think time, timeouts, and how rejected requests are handled.

### Building Production-Like Profiles

A representative workload should define:

- Share of each question type.
- Distributions of query length and context length.
- Share of multi-part questions.
- Share of queries requiring rewrite, HyDE, or multi-query.
- Cache hit vs. cache miss ratios.
- Streaming vs. non-streaming mix.
- New sessions vs. multi-turn follow-up conversations.
- Tenant counts, filter selectivity, and permission distributions.
- Share of unanswerable questions.
- Arrival rates across peak and off-peak windows.

Do not replay the exact same question in a loop. Repeated identical queries can inflate cache hits near 100%, understating real latency and cost. Run cold-cache, warm-cache, and mixed-cache profiles separately.

## Measuring Latency, Throughput, and Stability

### End-to-End Pipeline Latency

Total latency can be decomposed into:

\[
T_{total} =
T_{auth} + T_{rewrite} + T_{embed} + T_{search}
+ T_{rerank} + T_{prompt} + T_{generation} + T_{post}
\]

Not every request executes all stages. Using HyDE, multi-query, or an evaluator adds extra model calls and retrievals. For streaming, record both time to first token (TTFT) and total completion time; measuring TTFT alone misses how long users wait for the full answer.

Stages may run in parallel or overlap. Thus, the equation describes time components of one request; you cannot always sum per-stage p95 percentiles to derive end-to-end p95. Measure end-to-end latency directly and measure stage latencies separately for diagnostics.

### Percentiles Matter More Than Averages

| Metric | Meaning |
| --- | --- |
| p50 | Median, typical user experience |
| p90 | Latency of slower requests |
| p95 | Common SLO threshold |
| p99 | Latency tail, often reflecting queuing, retries, or slow dependencies |
| Max | Slowest request; sensitive to outliers and requires log correlation |

Average latency can conceal a cohort of very slow requests. Report p50/p95/p99 by query type and by stage rather than a single global percentile.

### Throughput and Errors

Track:

- Requests per second (RPS) received and completed.
- Successful responses per second.
- Error rates by error category.
- Timeouts, cancellations, and rate-limit responses.
- Queue depth and queue wait duration.
- Retry rates and average model/retriever calls per request.
- Share of requests rejected by quotas or circuit breakers.

During stress tests, distinguish requests sent, requests accepted, requests completed, and requests meeting quality criteria. High RPS where most replies are wrong or timed out is not useful capacity.

### Measuring Each Stage

| Stage | Latency and load signals to observe |
| --- | --- |
| Authentication/filtering | Auth duration, filter construction, ACL checks |
| Query transformation | LLM call count, tokens, timeouts |
| Query embedding | Latency, batch size, tokens or input count |
| Vector search | Latency, `top-k`, filter selectivity, backend CPU |
| Reranking | Candidate count, latency, tokens/compute |
| Context assembly | Chunk count, context bytes/tokens, deduplication |
| Generation | TTFT, total time, input/output tokens, finish reason |
| Citation/post-processing | Validation time, citation count, mapping errors |
| Cache | Hit/miss counts, lookup latency, invalidations |

Stage-level timing pinpoints bottlenecks. When generation dominates latency, optimizing the vector index barely moves user experience. When vector search stalls on filters or indexes, trimming output tokens will not fix the root cause.

## Measuring Tokens and Cost per Request

### Input and Output Tokens

Record separately for every model call:

- Input tokens: system prompt, user prompt, conversation history, and retrieved context.
- Output tokens: answer, hypothetical document, rewritten query, or intermediate text.
- Model ID and provider.
- Calls per request.
- Finish reason, errors, retries, and cancellations.

Do not divide character length by a fixed constant and treat it as real token count. Tokenizers vary by model and language; Vietnamese may tokenize differently from English. Prefer usage metadata returned by the provider/model response. When usage is unavailable, label figures as estimates and state the estimation method.

### Model Cost

For each model call `i`:

\[
C_{model,i} =
\frac{I_i \times P_{in,i} + O_i \times P_{out,i}}{10^6}
\]

If the provider prices cached input tokens separately, split regular and cached input tokens:

\[
C_{model,i} =
\frac{I_{normal,i}P_{in,i} + I_{cached,i}P_{cached,i}
+ O_iP_{out,i}}{10^6}
\]

Where:

- \(I_i\): total input tokens when cached tokens are not separated.
- \(I_{normal,i}\): input tokens billed at standard input pricing.
- \(I_{cached,i}\): input tokens billed at the provider's cached rate.
- \(O_i\): output tokens.
- \(P_{in,i}\): price per million input tokens for that model.
- \(P_{cached,i}\): price per million cached input tokens if offered separately.
- \(P_{out,i}\): price per million output tokens for that model.

Use the split-cache formula only when provider usage distinguishes token buckets and publishes corresponding pricing. Otherwise, use the general formula and document cache handling in the manifest.

Total model cost for one request:

\[
C_{model,request} = \sum_{i=1}^{m} C_{model,i}
\]

Actual prices depend on provider, model, tier, cache discounts, batch discounts, region, and effective date. Version-control rate cards with effective dates inside benchmark configs; never hardcode prices in application code or assume today's prices remain static.

### Embedding Cost

Embeddings arise in two places:

- Ingestion: embedding documents/chunks when adding or updating the corpus.
- Query time: embedding questions, rewritten queries, or hypothetical documents.

When billed per token, the formula mirrors input tokens:

\[
C_{embedding} =
\frac{E_{tokens} \times P_{embedding}}{10^6}
\]

When billed per request, batch, or compute, follow the provider's billing model. Account for query embeddings separately from ingestion so one-time index creation costs are never conflated with per-question serving costs.

### Retrieval and Infrastructure Cost

Vector databases may bill by node/instance, storage, read/write units, requests, provisioned capacity, or usage. Additional components include:

- Compute for vector stores, databases, and rerankers.
- Storage for source files, chunk metadata, and vectors.
- Network egress and cross-region transfers.
- OCR, parsing, malware scanning, and object storage.
- Caches, queues, orchestration, and logging.
- Observability, trace retention, and dashboards.
- Redundancy and replica operating overhead.

Do not assign monthly bills directly to single requests unless using a clear denominator such as request count, tenant count, storage volume, or actual workload, and document the allocation method explicitly.

## Computing Cost per Successful Answer

Cost per submitted request does not capture delivered value. Requests can time out, be rejected, give wrong answers, or lack citations. To compare RAG setups fairly, compute cost per answer passing quality gates:

\[
C_{successful} =
\frac{C_{total\ workload}}
{N_{answers\ passing\ quality\ gates}}
\]

The numerator must include costs across every request in the workload—including failures, timeouts, retries, and answers failing quality gates—plus any fixed and ingestion costs allocated under your documented rule. The denominator is the count of outputs passing quality gates, not merely HTTP 200 responses or calls that did not throw exceptions.

Quality gates may require:

- Answer meets minimum relevance.
- Completeness satisfies required aspects.
- Zero critical factual errors.
- Groundedness and citation validity meet thresholds.
- Zero access-control violations.

If setup A is 20% cheaper per request yet only 70% pass quality checks, while setup B costs slightly more yet reaches 95%, cost per successful answer can reverse which setup wins.

### Illustrative Example

Suppose a workload has 1,000 requests:

| Metric | Setup A | Setup B |
| --- | ---: | ---: |
| Workload cost | 8 USD | 10 USD |
| Requests passing quality gate | 700 | 950 |
| Cost / submitted request | 0.008 USD | 0.010 USD |
| Cost / passing answer | 0.0114 USD | 0.0105 USD |

Setup B has a higher cost per submitted request, yet a lower cost per quality-passing answer. That is why cost must be tied to quality gates.

If a workload includes unanswerable questions where policy expects abstention, valid abstentions can count as passing outcomes. Explicitly define whether "successful answer" includes proper refusals; never drop those requests from the denominator arbitrarily.

## Allocating Ingestion and Fixed Costs

RAG incurs costs before any user asks a question:

- Fetching and storing files.
- Malware scanning and parsing/OCR.
- Chunking and embedding.
- Writing vectors, metadata, and indexes.
- Re-indexing when models, splitters, or metadata schemas change.

For fair comparisons, report:

1. **One-time ingestion cost:** total cost to build or rebuild the corpus.
2. **Incremental ingestion cost:** cost for newly added or updated documents.
3. **Serving cost:** cost to process queries and generate answers.
4. **Fixed monthly cost:** compute, storage, licenses, and baseline services.

You can amortize ingestion cost across expected queries over an index's lifetime:

\[
C_{amortized\ ingestion/query} =
\frac{C_{ingestion\ cycle}}
{N_{queries\ during\ index\ lifetime}}
\]

This is an accounting estimate for comparing options, not a request's marginal cost. Frequent index rebuilds or rapid corpus churn shorten index lifetime and raise amortized cost per query.

When reporting cost per successful answer, state clearly whether fixed and ingestion costs are folded into the numerator or reported separately. Never double-count the same bill—for example, counting the full vector store invoice inside serving cost while also amortizing that exact invoice per request.

### Cost by Tenant and Query Group

In multi-tenant systems, also report:

- Cost per tenant.
- Cost per active user or seat where applicable.
- Cost by intent category.
- Cost by model call type: rewrite, HyDE, generation, judge.
- Cost by context size and retrieved document count.

Never attach raw tenant IDs as metric labels when cardinality is high or privacy risks exist. Aggregate in a billing store or use access-controlled tenant keys.

## Instrumentation in Spring AI

Spring AI provides observability for components such as `ChatClient`/`ChatModel`, `EmbeddingModel`, and `VectorStore` via the Micrometer Observation ecosystem. Configure `ObservationRegistry`, `MeterRegistry`, and exporters suited to your dependency versions. Pair built-in observations with application-level stage metrics and usage accounting to link one RAG request across multiple model calls.

### Timing a Stage with Micrometer

Example service timing retrieval:

~~~java
public final class TimedRetriever {

    private final DocumentRetriever delegate;
    private final MeterRegistry meterRegistry;

    public TimedRetriever(
            DocumentRetriever delegate,
            MeterRegistry meterRegistry) {
        this.delegate = delegate;
        this.meterRegistry = meterRegistry;
    }

    public List<Document> retrieve(Query query) {
        Timer.Sample sample = Timer.start(meterRegistry);
        try {
            List<Document> documents = delegate.retrieve(query);
            meterRegistry.counter(
                "rag.retrieval.requests",
                "outcome", "success"
            ).increment();
            return documents;
        }
        catch (RuntimeException ex) {
            meterRegistry.counter(
                "rag.retrieval.requests",
                "outcome", "error"
            ).increment();
            throw ex;
        }
        finally {
            sample.stop(
                Timer.builder("rag.retrieval.duration")
                    .register(meterRegistry)
            );
        }
    }
}
~~~

This is a basic Micrometer example. `DocumentRetriever`, `Query`, `Document`, and `MeterRegistry` come from Spring AI and Micrometer depending on version; the timing wrapper is application code. In production code, pre-register `Timer` and `Counter` instances via builders/registries, keep tags low-cardinality, and record hit counts, `top-k`, or filter outcomes with separate metrics.

### Recording Model Usage

Create an adapter extracting usage metadata from provider responses:

~~~java
public record ModelUsage(
        String modelId,
        long inputTokens,
        long outputTokens,
        String callType,
        String outcome) {
}

public interface ModelUsageExtractor {
    ModelUsage extract(ChatResponse response, String callType);
}
~~~

`ModelUsageExtractor` depends on the usage metadata structure returned by your model and provider. Never assume every provider returns complete input/output tokens or identical cached-token accounting. When usage is missing, label data as estimated and never mix estimates with actual usage in reports.

Attach `callType` values such as `generation`, `rewrite`, `hyde`, or `evaluation` to see which step drives request cost. Avoid using query text, user IDs, document IDs, or raw prompts as metric tags.

### Request-Level Correlation

Every request should propagate a trace/request ID across:

- RAG request start and end.
- Every `ChatModel` call.
- Every embedding call.
- Every vector search.
- Reranking and post-processing.
- Token usage and cost estimates.
- Cache lookups and retries.

Use traces to investigate individual requests; use aggregated metrics to monitor trends. Never put trace IDs into metric labels because their values are unbounded.

### Guarding Against High Cardinality and Sensitive Data

Restrict metric tags to bounded sets such as model family, stage, outcome, query class, and environment. Never put prompts, responses, tokenized URLs, document content, or user identifiers in labels. If payload tracing is needed for debugging, enforce redaction, retention limits, and access controls.

## Measuring Caching Properly

Caching can cut latency and cost, yet benchmarks must reflect realistic hit rates:

- Cold cache: no entries stored yet.
- Warm cache: entries populated and keys repeat.
- Mixed cache: hit/miss distribution resembling production.

Measure separately:

- Hit rate and miss rate.
- Lookup latency.
- Request cost on hits vs. misses.
- Cache expiration and invalidation rates.
- Quality and freshness of cached answers.

Never report warm-cache results as default performance when real users submit diverse queries. Cache keys must include model/prompt versions, tenant and access permissions, corpus/index versions, and any factors that alter results.

## Evaluating Trade-Offs Across Quality, Latency, and Cost

Common optimizations shift all three dimensions simultaneously:

| Change | Potential benefit | Risks to measure |
| --- | --- | --- |
| Lower `top-k` | Cuts context tokens and latency | Drops evidence, hurts recall/completeness |
| Raise `top-k` | Can raise recall | Longer context, costlier rerank/generation |
| Shrink chunk size | Finer passage precision | More chunks, larger vector storage, more hits |
| Grow chunk size | Fewer total chunks | Noisier context and higher token usage |
| Use smaller model | Cuts cost and latency | Lower factuality or synthesis quality |
| Add query rewrite/HyDE | Can boost retrieval recall | Extra model calls and query drift |
| Add multi-query | Increases coverage | More embeddings/searches and higher cost |
| Add reranker | Improves ranking | Adds latency and compute |
| Trim context | Cuts input tokens | Drops critical conditions |
| Cache answers | Cuts serving cost | Stale answers or scope leakage |

Never accept an optimization solely because cost drops. Compare each change on the same dataset and workload, then verify quality gates per query group.

### Pareto Frontier

A configuration is dominated if another option is simultaneously cheaper, faster, and equal or better in quality. Undominated options form the Pareto frontier. Choose an option matching your SLOs and budget instead of searching for one universally "best" setting.

Example:

| Configuration | Quality pass rate | p95 latency | Cost / successful answer |
| --- | ---: | ---: | ---: |
| A: top-k 3, small model | 82% | 1.8 s | 0.007 USD |
| B: top-k 5, medium model | 94% | 2.5 s | 0.009 USD |
| C: top-k 8 + reranker | 96% | 3.4 s | 0.013 USD |

These figures are illustrative only. If your SLO requires at least 93% quality pass rate and p95 under 3 seconds, setup B fits better than A or C. If complex queries demand higher accuracy, conditionally route them to C.

## Capacity Planning and SLOs

### Estimating Concurrency

With average arrival rate \(\lambda\) requests/second and average processing time \(W\) seconds, average concurrent requests can be estimated via Little's Law:

\[
L = \lambda \times W
\]

For example, 20 requests/second averaging 2 seconds corresponds to roughly 40 concurrent requests in steady state. That is an average, not a safe concurrency cap. Factor in traffic bursts, p95 latency, queuing, provider quotas, and model calls per request.

### Tying SLOs to Quality

A RAG SLO can combine:

- End-to-end p95 latency under an agreed threshold.
- Successful request completion rate.
- Quality pass rate on the representative question set.
- Minimum citation validity or groundedness.
- Zero access-control violations.
- Cost per successful answer within budget.

Never define SLOs purely on latency. A system can hit latency targets by giving overly terse answers, skipping retrieval, or abstaining excessively. Pair quality and security guardrails alongside latency SLOs.

### Locating the Saturation Point

Step load up incrementally and observe:

- Does useful throughput keep rising with arrival rate?
- Do p95/p99 latencies spike sharply?
- Does queue depth grow continuously?
- Do model providers return 429s or timeouts?
- Does the vector store show rising CPU, connection waits, or query latency?
- Do retries amplify load?
- How do error rates and quality pass rates shift?

The saturation point is where useful throughput stops growing while latency, queues, or errors climb rapidly. Keep operating capacity below saturation with headroom for bursts, deployments, failovers, and provider variance.

## Controlled Cost Optimization

### Reducing Model Calls

- Enable rewrite or HyDE only for query classes with measured gains.
- Avoid invoking a separate model for classification when simple rules suffice.
- Consolidate steps when doing so preserves control and quality.
- Cap retries and never retry non-recoverable errors.
- Batch ingestion/embedding calls when supported by providers and latency budgets.

### Controlling Context and Output

- Pick `top-k` based on recall and quality gates.
- Deduplicate chunks and strip redundant content.
- Bound conversation history by relevance and token budget.
- Keep prompts concise, clear, and versioned.
- Cap output tokens by question type.
- Avoid sending unneeded metadata or entire documents when excerpts suffice.

### Difficulty-Based Routing

Direct lookups can use smaller models and simple retrieval. Multi-part questions or version comparisons can use query decomposition, reranking, and stronger models. Base routing on verifiable query features evaluated on test sets; avoid overly intricate classifiers whose routing cost exceeds the savings.

### Budgets and Guardrails

Enforce quotas on:

- Input/output tokens per request.
- `ChatModel` call counts.
- Query expansion counts.
- Retrieval and rerank candidate counts.
- Maximum processing duration.
- Estimated cost by tenant or workload.

When budgets are exceeded, drop optional steps, fall back to approved policy models, return bounded partial results noting limitations, or fail gracefully. Never strip security filters, citation validation, or mandatory checks just to save cost.

## Standard Benchmark Workflow

~~~mermaid
flowchart TD
    A["Select representative dataset"] --> B["Freeze manifest and corpus"]
    B --> C["Choose workload profile"]
    C --> D["Warm-up and baseline"]
    D --> E["Run load/stress/soak"]
    E --> F["Collect stage metrics, tokens, and cost"]
    F --> G["Score quality on the same request set"]
    G --> H["Compute cost per successful answer"]
    H --> I["Compare SLOs and Pareto frontier"]
    I --> J["Analyze bottlenecks and regressions"]
    J --> K["Archive report, manifest, and decision"]
~~~

Execution sequence:

1. Select and version a representative query set.
2. Freeze corpus, index, models, prompts, splitters, and retrieval settings.
3. Define load profile, concurrency/arrival rate, timeouts, and cache mode.
4. Run smoke tests and warm-up to avoid measuring cold initialization accidentally.
5. Run a low-load baseline.
6. Run load, stress, and soak tests per goals.
7. Collect stage latencies, throughput, errors, token usage, and infrastructure metrics.
8. Score quality across relevance, completeness, factual correctness, groundedness, and citations.
9. Compute cost per request, cost per successful answer, and amortized ingestion cost.
10. Compare across query groups and SLOs.
11. Iterate with controlled single-variable configuration changes.
12. Archive manifests, raw results, summaries, and decisions.

Run benchmarks multiple times when providers or infrastructure show variance. Report medians and dispersion across runs; never cherry-pick the single best run as representative.

## Benchmark Report Example

A useful report should contain:

| Section | Contents |
| --- | --- |
| Run identity | Run ID, timestamp, commit, and dataset version |
| Configuration | Models, embeddings, vector store, `top-k`, prompts, cache |
| Workload | Query mix, arrival rate, concurrency, test duration |
| Quality | Relevance, completeness, factual correctness, groundedness, citations |
| Performance | p50/p95/p99, TTFT, throughput, queues, error rates |
| Usage | Input/output tokens, embedding units, model calls/request |
| Cost | Models, embeddings, vector store, storage, parsers, fixed costs |
| Capacity | Saturation point, headroom, provider quotas |
| Findings | Bottlenecks, regressions, affected query groups |
| Decision | Accept, reject, or needs follow-up benchmarking |

Do not report only one grand total. Include breakdowns by intent and complexity so readers see which cohorts drive cost or slow down the system.

## Common Mistakes

| Mistake | Consequence | Remedy |
| --- | --- | --- |
| Using only a few demo questions | Unrepresentative of real workloads | Stratify datasets by intent and difficulty |
| Measuring only average latency | Masks tail latency | Report p50/p95/p99 per stage |
| Testing only single-request concurrency | Unknown capacity limits | Run load/stress tests with concurrency and arrival rates |
| Using only closed-loop tests | Masks queuing when system slows | Add open-loop tests |
| Benchmarking only with warm caches | Understates cost and latency | Report cold, warm, and mixed cache runs |
| Failing to freeze corpus/models/prompts | Incomparable results | Save manifests and version everything |
| Counting only generation tokens | Misses rewrite, HyDE, embedding, rerank costs | Track every model call and stage |
| Tracking only cost/request | Ignores answer pass rates | Track cost per successful answer |
| Omitting ingestion costs | Skews index strategy comparisons | Report one-time and amortized costs |
| Estimating tokens from characters | Skews across models and languages | Use provider usage metadata or mark estimates explicitly |
| Tuning `top-k` without measuring quality | Drops critical evidence | Enforce per-group quality gates |
| Uncontrolled retries | Unplanned cost and load spikes | Cap retries, deadlines, and circuit breakers |
| Putting query/user IDs in metric tags | High cardinality and data exposure risks | Use bounded tags and access-controlled traces |

## Implementation Checklist

- [ ] Representative dataset covers intents, difficulty levels, languages, and unanswerable cases.
- [ ] Test cases include required aspects, expected evidence, and gold facts.
- [ ] Separate development, benchmark, and regression splits exist.
- [ ] Corpus, models, prompts, embeddings, splitters, and indexes are versioned.
- [ ] Load profiles specify arrival rate, concurrency, cache mode, and duration.
- [ ] Appropriate smoke, baseline, load, stress, spike, and soak tests are included.
- [ ] p50/p95/p99, TTFT, throughput, errors, and queue depth are measured.
- [ ] Retrieval, embedding, rerank, generation, and post-processing latencies are tracked separately.
- [ ] Input/output tokens and model call counts are recorded per request.
- [ ] Actual usage is kept separate from token estimates.
- [ ] Costs include models, embeddings, vector stores, storage, parsers, and infrastructure.
- [ ] Cost per successful answer is computed against explicit quality gates.
- [ ] Ingestion and fixed costs are allocated using a documented method.
- [ ] Cold, warm, and mixed cache behavior is measured with properly scoped keys.
- [ ] Quality never drops below thresholds during latency/cost optimizations.
- [ ] Capacity headroom and quality-backed SLOs are established.
- [ ] Metric tags remain low-cardinality and free of sensitive data.
- [ ] Manifests, raw results, and benchmark decisions are archived.

## Key Takeaways

Measuring RAG load and cost starts with a representative question set labeled with intent, difficulty, evidence, and expected outcomes. Run the exact same dataset across controlled load profiles, freeze manifests, and measure every stage independently. Report p50/p95/p99 latencies, throughput, errors, queuing, token usage, and costs across all model calls—not just final generation.

Cost figures become truly meaningful only when tied to quality. Compute cost per successful answer against quality gates while separating ingestion, serving, and baseline infrastructure costs. With Spring AI, combine model, embedding, and vector store observability with application metrics to trace full requests. Validate every tweak to `top-k`, models, caching, query transformations, or context budgets on the same dataset so you never trade away answer quality for nicer-looking latency or cost numbers.

## References

- Spring AI Reference: Observability — https://docs.spring.io/spring-ai/reference/observability/index.html
- Spring AI Reference: Metrics — https://docs.spring.io/spring-ai/reference/observability/metrics.html
- Micrometer Documentation: Timers — https://docs.micrometer.io/micrometer/reference/concepts/timers.html
- Micrometer Documentation: Observation — https://docs.micrometer.io/micrometer/reference/observation.html
- Google SRE Book: Service Level Objectives — https://sre.google/sre-book/service-level-objectives/
