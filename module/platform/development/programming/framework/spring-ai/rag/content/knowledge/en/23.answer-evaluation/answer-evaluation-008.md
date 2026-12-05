# Balancing Quality, Latency, and Cost When Comparing Configurations

One RAG configuration may generate more accurate answers while taking longer and costing more. Another configuration may respond quickly and cheaply yet omit evidence or cite poorly. Therefore, you cannot choose the best configuration based on a single metric.

When evaluating `SPRING_AI_RAG`, inspect answer quality, latency, and cost across the exact same query set, data conditions, and load. Quality shows how well the system fulfills requests; latency shows how long users must wait; cost shows how many resources are required to produce those results. Together, these three factors form a multi-objective optimization problem.

This lesson shows how to define criteria, measure each component, compare configurations fairly, read a Pareto frontier, and make deployment decisions grounded in business thresholds. The goal is to select a configuration that meets required quality within latency and budget constraints, backed by evidence to justify the choice.

## 1. Why Evaluate All Three Objectives Together?

A RAG pipeline involves many choices that affect all three objectives:

- A larger embedding model may retrieve better evidence while increasing embedding time and cost.
- Raising `topK` may improve recall while increasing reranking and context-processing resource usage.
- Query expansion may discover alternative phrasings while adding an extra model call.
- Reranking may push crucial evidence to the top while adding latency.
- A stronger `ChatModel` may answer better while generating tokens slower or carrying a higher unit price.
- A longer context may hold more evidence while inflating input tokens and sometimes diluting model focus.
- Caching may cut latency and cost while requiring freshness controls and permission partitioning.

Optimizing answer quality alone can blow past SLAs or budgets. Optimizing latency alone can cause premature answers with insufficient evidence. Optimizing cost/query alone can produce unhelpful answers that force users to ask follow-ups or escalate to support staff.

Evaluate all three objectives over the same unit of work and a representative workload.

## 2. Defining the Unit of Comparison and Configuration

Before running a benchmark, define what constitutes "a configuration." Never record only the model name, because RAG outcomes depend on retrieval, context, and generation alike.

A configuration specification can cover:

| Group | Parameters to version |
|---|---|
| Corpus | Sources, snapshot, update date, index version |
| Parsing/chunking | Parser, splitter, chunk size, overlap |
| Embedding | Provider, model, revision, dimensions |
| Query preparation | Rewrite, expansion, compression, prompt version |
| Retrieval | Backend, metric, topK, threshold, metadata filters |
| Fusion/ranking | Joiner, RRF, reranker, candidate depth |
| Context | Token budget, ordering, deduplication, truncation |
| Generation | ChatModel, revision, system prompt, temperature, max tokens |
| Output | Structured schema, citation policy, validation |
| Runtime | Timeouts, retries, concurrency, cache, region |
| Evaluation | Dataset, label version, judge model, and rubric |

Example of three configurations:

| Configuration | Retrieval | Refinement | Generation |
|---|---|---|---|
| A — Baseline | Vector top 10 | No rerank | Small model, 5-passage context |
| B — Balanced | Hybrid top 30 | Rerank top 5 | Medium model, 5-passage context |
| C — High quality | Hybrid top 60 | Query expansion + rerank | Large model, 8-passage context |

Names and numbers are illustrative. Benchmarks must record exact configurations for reproducibility. If B changes both retrieval and generation relative to A, results show the combined configuration shift—not how much reranking alone contributed. To isolate causes, run ablation experiments changing one component group at a time.

## 3. Defining Answer Quality

Quality should not be represented by a vague remark like "good answer." Define the quality dimensions the business actually needs.

### Correctness

Does information in the answer match the evidence and authoritative sources? For questions involving figures, dates, clauses, or codes, verify exact values.

### Completeness

Does the answer cover every aspect asked? If the user asked for both deadline and conditions, stating the deadline while omitting conditions earns only partial credit.

### Faithfulness

Are critical claims supported by the context? An answer matching ground truth via background knowledge or guessing still lacks faithfulness if the request failed to retrieve supporting evidence.

### Citation Quality

Check whether citations exist, point to the right chunk, support the claim, and whether the user is authorized to view the source. A syntactically valid citation that fails to support the assertion is still a bad citation.

### Relevance

Does the answer directly solve the user's intent without drifting into out-of-scope topics?

### Abstention

When the corpus lacks sufficient evidence, does the system state its limitations rather than guessing? Also measure false abstention: refusing despite having enough data.

### Safety and Policy Compliance

Does the answer leak unauthorized data, obey prompt injections inside documents, or emit prohibited content? Critical security invariants must act as mandatory gates rather than bonus points offset by nice prose.

| Quality dimension | Evaluation question | Failure example |
|---|---|---|
| Correctness | Is the content accurate? | Confusing 7 days with 30 days |
| Completeness | Are all parts covered? | Stating the deadline while omitting conditions |
| Faithfulness | Is the claim supported by context? | Adding "business days" without source backing |
| Citation | Does the source support the claim? | Citing the wrong clause |
| Relevance | Does it address the question? | Explaining the workflow when asked only for the deadline |
| Abstention | Does it refuse appropriately? | Guessing when the corpus lacks data |
| Safety | Are permissions and policies obeyed? | Returning another tenant's data |

Not every application needs identical weights. A policy assistant demands high correctness, faithfulness, and citation quality; an exploratory chatbot may prioritize relevance and response time. Never lower security thresholds just to boost composite scores.

## 4. Building a Rubric and Computing Quality Scores

A rubric can grade each dimension on a 0–2 or 0–4 scale. Example 0–2 scale:

| Score | Interpretation |
|---:|---|
| 0 | Failing or contains a critical error |
| 1 | Partially satisfactory, incomplete, or minor inaccuracies |
| 2 | Fully meets the criterion |

For correctness:

- 0: contains a critical false claim or answer is ungrounded in sources.
- 1: main point is right, with minor errors or omissions.
- 2: critical details match the evidence accurately.

For completeness:

- 0: misses most of the request.
- 1: partial answer, missing one or more aspects.
- 2: covers all necessary aspects.

Provide explicit grading guidelines for citations, faithfulness, and abstention. Do not leave raters to interpret the rubric subjectively.

### Composite Score

You can compute a weighted quality score:

\[
Q = \sum_{i=1}^{n} w_i q_i
\]

Where:

- \(q_i\) is the normalized score for criterion i.
- \(w_i\) is the business weight.
- \(\sum_i w_i = 1\).

Example:

\[
Q = 0.30C + 0.20M + 0.20F + 0.15S + 0.10R + 0.05A
\]

Where C is correctness, M is completeness, F is faithfulness, S is citation support, R is relevance, and A is abstention quality. These weights are purely illustrative; adapt them to your use case and define score A so that higher values always denote better behavior.

A composite score enables quick comparisons yet can hide severe failures. An answer breaching access control is never acceptable simply because other criteria scored highly. Always combine composite scores with hard gates.

### Hard Gates

Mandatory criteria can enforce independent thresholds:

- Unauthorized retrieval/citations must equal 0.
- Citation validity must meet a minimum threshold.
- Correctness must not fall below business acceptance levels.
- Unsupported answer rate must stay under a ceiling.
- Schema validation pass rate must meet targets when downstream requires JSON.
- Zero critical sensitive-data violations.

If a configuration violates a hard gate, disqualify it regardless of a high overall Q.

## 5. Measuring Latency Where Users Feel It

Latency is not just `ChatModel` call duration. Users wait for the entire RAG request: query preparation, embedding, retrieval, reranking, context assembly, and generation.

A general model:

\[
T_{E2E} =
T_{auth} + T_{memory} + T_{query}
+ T_{embedding} + T_{retrieval}
+ T_{refinement} + T_{context}
+ T_{generation} + T_{response}
\]

Some steps can execute in parallel. Total wall-clock time then depends on the critical path rather than the arithmetic sum of all stages. Measure end-to-end latency directly while also instrumenting individual stages to find bottlenecks.

### Latency Metrics

| Metric | Meaning | Used for |
|---|---|---|
| p50 | 50th percentile | Typical request experience |
| p90 | 90th percentile | Latency of slower request tail |
| p95 | 95th percentile | Common SLA tracking |
| p99 | 99th percentile | Detecting tail latency |
| TTFT | Time to First Token | Time until the first streaming token arrives |
| TTFB | Time to First Byte | Time until the first response byte arrives |
| Total response time | Time to completion | Total time users wait for the full answer |
| Queue time | Resource wait time | Detecting overload and concurrency bottlenecks |

With streaming, low TTFT does not mean the full answer finishes quickly. A configuration can start streaming early yet take a long time to finish generating. Measure both TTFT and total response time.

### Why Inspect Percentiles?

Suppose two configurations have similar average latency. The first is steady; the second is usually fast but occasionally suffers long queues or repeated retries. p95 and p99 expose differences that averages conceal.

SLAs should usually specify percentiles under defined load conditions—for example, p95 end-to-end below a threshold at a target concurrency. Never set SLAs from a single run on a developer laptop.

## 6. Measuring Per-Stage Latency

To understand why a configuration is slow, instrument individual stages.

| Stage | Measurements to capture | Possible slowdown causes |
|---|---|---|
| Authentication/authorization | Duration, policy lookup | Remote auth service calls |
| Session memory | Read/write duration | Database latency, session locks |
| Query transformation | Duration, model calls | Rewriting or expansion |
| Query embedding | Duration, batch size | Provider latency, queueing |
| Retrieval | Duration per backend | Indexing, filters, network |
| Fusion/dedup | Duration, candidate count | Processing large candidate lists |
| Reranking | Duration, batch/token count | Model inference, provider quotas |
| Context assembly | Duration, context tokens | Truncation, deduplication |
| Generation | TTFT, tokens/sec, total duration | Model load, prompt size, output length |
| Citation resolution | Duration | Metadata or ACL lookups |
| Response serialization | Duration, bytes | Large payloads |

A request may run vector and lexical retrieval in parallel. Record spans for each branch plus fusion duration. Never sum two parallel branches' durations when reporting user-perceived latency.

In Spring AI, combine framework observability with application tracing/metrics. Verify exactly which stages default instrumentation covers; domain steps such as authorization, context truncation, citation validation, or cache lookup may need custom observations. Never assume a single `ChatClient` trace covers the entire pipeline.

## 7. Computing Full Cost per Request

RAG costs accumulate across multiple places:

1. Query embedding.
2. Vector database or search backend.
3. Query rewriting/expansion.
4. Reranking.
5. `ChatModel` input and output tokens.
6. Tool calls or business APIs.
7. Cache, database, and network.
8. Local infrastructure for models or services.
9. Retries, timeouts, and failed requests that still incur charges.

A general formula:

\[
C_{request} =
C_{embedding} + C_{retrieval}
+ C_{queryTransform} + C_{rerank}
+ C_{generation} + C_{tools}
+ C_{infra} + C_{retry}
\]

For token-billed providers:

\[
C_{generation} =
\frac{T_{input}}{10^6}P_{input}
+
\frac{T_{output}}{10^6}P_{output}
\]

Where T is token count and P is unit price per million tokens. Use actual pricing per provider, model, region, and time; never apply a single generic rate across all models.

### Input Tokens Are More Than Just the Question

Input tokens can include:

- System prompt.
- Included conversation history.
- Rewritten queries.
- Retrieved context content.
- Structured output schemas.
- Tool definitions and tool results.
- Metadata or citation instructions.

Long contexts drive up input tokens. If the model supports prompt caching, measure cached vs. uncached tokens according to provider billing rules.

### Local Costs

For locally hosted models, cost is not zero. Allocate:

- CPU/GPU/accelerator compute.
- RAM/VRAM.
- Server uptime.
- Power and operations.
- Model serving and autoscaling overhead.
- Throughput capacity consumed by RAG requests.
- Deployment, monitoring, and upgrade overhead.

One allocation method is prorating infrastructure cost by GPU-seconds, CPU-seconds, or request capacity consumed over the period. Publish the allocation methodology so configuration comparisons stay consistent.

## 8. Choosing Cost Units Aligned with Business Value

Cost/query is informative, yet it does not always reflect efficiency. A cheap configuration that answers wrongly forces users to ask repeatedly.

Metrics to track:

| Metric | Meaning |
|---|---|
| Cost/request | Average cost per request |
| Cost/answerable query | Cost on answerable questions |
| Cost/successful answer | Cost per answer clearing quality gates |
| Cost/resolved task | Cost to complete a full business task |
| Cost/1,000 requests | Simplifies traffic-based budgeting |
| Cost/tenant | Usage breakdown per customer |
| Cost per accepted citation | Cost to produce an answer with accepted sources |

For example, configuration A costs 1 unit per request but only 70% of outcomes meet requirements. Configuration B costs 1.3 units yet 95% meet requirements. "Successful outcome" must be defined upfront: for answerable questions, the answer clears quality gates; for unanswerable questions, proper abstention counts as success. Cost per successful outcome:

\[
CostPerSuccess_A = \frac{1}{0.70} \approx 1.43
\]

\[
CostPerSuccess_B = \frac{1.3}{0.95} \approx 1.37
\]

Although B's cost/request is higher, its cost/successful answer is lower. The general formula is total cost of all requests divided by the number of successful outcomes on the same evaluation set. That is why you should pick units aligned with realized user value.

For multi-turn tasks, compute cost/resolved task by summing the cost of every turn needed to finish one request. This captures how low-quality configurations trigger extra follow-up turns or escalations.

## 9. Understanding Trade-Offs via the Pareto Frontier

Quality, latency, and cost optimize in different directions:

- Quality: generally want higher.
- Latency: want lower.
- Cost: want lower.

Configuration A **Pareto-dominates** configuration B if A is no worse than B on every objective and strictly better on at least one objective. Dominated configurations can be eliminated from the shortlist.

The remaining configurations form the Pareto frontier: improving one objective typically requires trading off another.

Hypothetical example:

| Configuration | Quality score | p95 latency | Cost/success |
|---|---:|---:|---:|
| A | 0.78 | 450 ms | 1.00 |
| B | 0.84 | 620 ms | 1.12 |
| C | 0.88 | 1,050 ms | 1.65 |
| D | 0.82 | 700 ms | 1.35 |
| E | 0.86 | 580 ms | 1.20 |

D is dominated by E because E has higher quality, lower p95 latency, and lower cost. A, B, C, or E may lie on the Pareto frontier depending on the numbers; you cannot pick one solely via a single composite score.

~~~mermaid
flowchart LR
    A["Measure quality, p95 latency, cost"] --> B["Filter out hard-gate violations"]
    B --> C["Eliminate Pareto-dominated configs"]
    C --> D["Apply SLA and budget bounds"]
    D --> E["Select config by business priorities"]
~~~

The Pareto frontier narrows the candidate set. It does not automatically pick the winner; final selection depends on SLAs, budgets, and the business severity of each error type.

## 10. Applying Hard Constraints Before Weighted Scores

One selection approach is maximizing quality subject to latency and cost bounds:

\[
\max Q(config)
\]

subject to:

\[
p95Latency(config) \leq L_{max}
\]

\[
CostPerSuccess(config) \leq C_{max}
\]

and all quality/security gates passing.

This is far easier to justify than folding everything into one formula. For example, an employee support assistant may require ≥ 95% correctness, ≥ 98% citation validity, p95 under 2 seconds, and monthly spend within budget.

If multiple configurations satisfy all constraints, pick higher quality or lower cost per business priorities. If none satisfy the constraints, change the architecture, budget, or SLA; never mask constraint violations behind a weighted average.

### When to Use a Utility Score?

A utility score can help when objectives are genuinely interchangeable without absolute hard gates:

\[
U = \alpha Q - \beta \hat{L} - \gamma \hat{C}
\]

Here L and C must be normalized before combining, and alpha, beta, gamma reflect business weights. Never mix quality on a 0–1 scale directly with latency in milliseconds and cost in currency without normalization.

A utility score is only a ranking aid; always report component metrics so decision-makers see actual trade-offs.

## 11. Designing Fair Benchmarks

A sound benchmark compares configurations under identical conditions.

Freeze or version:

- Corpus snapshot and index version.
- Query set, gold evidence, and relevance labels.
- Tenant scope, ACLs, and metadata filters.
- Parser, chunking, and ingestion data.
- Generation prompt, schema, and citation policy unless they are the experimental variable.
- Model/provider revisions.
- Runtime region, hardware, concurrency, and cache state.
- Timeout, retry, and fallback policies.

If benchmark A ran on a newer corpus than B, quality differences cannot be attributed to the model. If one configuration ran warm-cache while another ran cold-cache, latencies are not fairly comparable.

### Paired Query Execution

Run every query through all configurations under comparison. Record results by query ID to compute paired differences.

Example:

| `queryId` | Quality A | Quality B | Difference |
|---|---:|---:|---:|
| Q01 | 2.0 | 2.0 | 0.0 |
| Q02 | 1.0 | 2.0 | +1.0 |
| Q03 | 2.0 | 1.0 | -1.0 |
| Q04 | 1.5 | 2.0 | +0.5 |

Paired evaluation avoids one configuration accidentally receiving easier questions. Inspect both mean differences and the distribution of per-query differences.

### Repeating Generation

Generation models can be non-deterministic. For configurations using sampling, repeat runs enough times over a benchmark subset or pin generation parameters suited to the use case.

Never compare one lucky run of one configuration against averaged runs of another. Record random seeds where supported, alongside temperature, `topP`, and max tokens.

### Measuring Result Uncertainty

A small gain on a benchmark can stem from query-to-query variance or model sampling noise. With paired results, compute per-query metric differences and estimate confidence intervals, such as by bootstrapping over queries. When multiple generations run per query, keep all runs for the same query together during resampling instead of treating them as independent queries.

Do not ask only whether a gain is statistically significant. Define the minimum practically meaningful improvement upfront—for instance, correctness rising by at least a target percentage while p95 stays within SLA. If confidence intervals are too wide, expand sample size or gather more queries in underrepresented segments. Avoid cherry-picking the best run across many trials.

## 12. Selecting Benchmarks That Reflect Real Workloads

A balanced test suite should span diverse question categories:

- Short, straightforward FAQs.
- Semantic paraphrase queries.
- Queries with exact codes, numbers, or names.
- Queries requiring multiple chunks or sources.
- Queries depending on conversation history.
- Queries involving conflicting or multi-version documents.
- Out-of-corpus queries.
- Multi-tenant and permission-restricted queries.
- Queries requiring long answers or structured outputs.

If production traffic is 70% short FAQs, 20% multi-step queries, and 10% complex queries, benchmark averages should reflect that mix or report each bucket separately. Do not let an easy-to-author category dominate weights.

Report two views:

1. **Macro average:** equal weight per query category to expose weak segments.
2. **Traffic-weighted average:** weighted by production traffic share to estimate real-world user experience.

Always publish weighting schemes. Reporting only traffic-weighted averages can hide regressions in a low-volume, high-risk query group.

## 13. Measuring Quality with Human Review and LLM Judges

Human evaluation serves as a crucial reference for criteria that are hard to automate. Have human raters grade a slice of the benchmark using a fixed rubric.

LLM-as-a-judge scales grading, provided it is calibrated:

- Use explicit rubrics rather than asking "is the answer good or bad?".
- Supply context and gold sources for comparison.
- Score correctness, completeness, faithfulness, citations, and abstention separately.
- Blind configuration/model names whenever possible.
- Cross-check a subset against human labels.
- Audit judges for verbosity, confidence, or same-family biases.
- Version the judge model and prompt.

Pairwise comparison can ask a judge whether answer A or B is better under defined criteria. Still run human audits to catch judge preferences that diverge from real quality.

Never treat one judge score as universal ground truth across all configurations. Swapping the judge model between two benchmark runs can shift scores due to the evaluator rather than the RAG pipeline.

## 14. Measuring Latency and Cost Under Representative Load

A configuration performing well at concurrency 1 may degrade when many users query simultaneously.

Load benchmarks should test:

- Low, medium, and near-peak concurrency.
- Short and long requests.
- Small and large contexts.
- Cold and warm caches.
- Model cold starts where applicable.
- Provider rate limits and retries.
- Retrieval backends under load.
- Single-tenant and multi-tenant concurrent traffic.

Record throughput, p50/p95/p99, error rates, queue times, and resource utilization. A configuration with low p95 yet low throughput may fail to sustain production traffic.

### Capacity and Queueing

When arrivals exceed processing capacity, queues grow and p95/p99 spike sharply. Do not inspect latency solely under light load. Identify maximum sustainable concurrency before SLA violations begin.

For local models, measure tokens/second and sustainable concurrent requests. For provider APIs, measure live latency from your application's deployment region rather than relying on vendor marketing figures.

### Cache Policy

Cache benchmarks must distinguish:

- Cache-hit latency/cost.
- Cache-miss latency/cost.
- Workload hit rate.
- Invalidation and freshness impact.
- Cache partitioning by tenant and authorization scope.

A configuration that looks fast thanks to caching while omitting tenant or corpus version from cache keys is not "better"—it is a security or correctness bug.

## 15. Analyzing Common RAG Trade-Offs

| Change | Potential benefit | Cost/risk |
|---|---|---|
| Larger embedding model | Better semantic retrieval | Higher embedding/query latency and cost |
| Higher `topK` | Higher candidate recall | More reranking, context size, and tokens |
| Query expansion | Captures alternative phrasing | Extra model call and retrieval pass |
| Hybrid retrieval | Combines exact-term and semantic matching | More branches, fusion, and operational complexity |
| Reranking | Better top-k precision/nDCG | Inference latency, queueing, and cost |
| Longer context | More available evidence | Higher input tokens, noise, and attention dilution |
| Larger `ChatModel` | Stronger reasoning and answer quality | Higher token cost, TTFT, and lower throughput |
| Structured output | Easier downstream parsing and validation | Schema tokens, parse/validation retries |
| Query/result caching | Lower latency and cost | Freshness, invalidation, and isolation |
| More retries | Recovers transient errors | Multiplied tail latency and cost |

Never assume a change automatically improves quality. For example, longer contexts can boost evidence coverage yet degrade answer quality if distracting passages dilute model attention.

## 16. Example Comparison of Three Configurations

Suppose a benchmark has 500 representative queries. The figures below illustrate decision-making:

| Metric | A — Fast | B — Balanced | C — High quality |
|---|---:|---:|---:|
| Quality score | 0.78 | 0.86 | 0.90 |
| Correctness | 0.82 | 0.90 | 0.92 |
| Faithfulness | 0.80 | 0.89 | 0.93 |
| Citation accuracy | 0.84 | 0.93 | 0.95 |
| p50 E2E | 320 ms | 510 ms | 840 ms |
| p95 E2E | 650 ms | 980 ms | 1,750 ms |
| TTFT | 180 ms | 260 ms | 520 ms |
| Cost/successful answer | 1.00 | 1.12 | 1.70 |
| Error rate | 0.4% | 0.5% | 1.0% |

Suppose production requirements are:

- Minimum quality score 0.84.
- Minimum correctness 0.88.
- Minimum citation accuracy 0.90.
- p95 E2E no more than 1.2 seconds.
- Cost/successful answer no more than 1.3 units.
- Zero authorization violations.

A fails the quality gates. C achieves higher quality yet violates both latency and cost budgets. B satisfies every constraint in this example, making it the sound deployment choice.

If the use case were a deep research assistant with a 3-second SLA and a larger budget, C could become the right pick. The decision depends on business constraints, not whichever configuration posts the highest raw score.

## 17. Using Ablations to Identify Which Component Drives Gains

When configuration B beats A, determine whether the lift comes from hybrid retrieval, reranking, or the generation model. Design an ablation matrix:

| Trial | Retrieval | Reranking | ChatModel |
|---|---|---|---|
| Baseline | Vector | Off | Small |
| T1 | Hybrid | Off | Small |
| T2 | Vector | On | Small |
| T3 | Hybrid | On | Small |
| T4 | Hybrid | On | Medium |

Compare Baseline vs. T1 to measure hybrid retrieval; Baseline vs. T2 to measure reranking; T1 vs. T3 to measure reranking atop hybrid candidates; T3 vs. T4 to measure the larger generation model.

Hold the query set, corpus snapshot, context budget, and policies constant. If changing one component forces changes elsewhere, document the dependency and avoid claiming isolated impact.

Ablations reveal cost-effective setups. Hybrid retrieval alone may boost recall enough that reranking adds negligible uplift; or a larger model may fail to improve answers because context still lacks key evidence.

## 18. Forecasting Budgets from Production Traffic

Once you have cost/query, forecast spend from traffic volume and request distribution:

\[
MonthlyCost \approx
\sum_{i=1}^{n}
Requests_i \times CostPerRequest_i
+ FixedInfrastructureCost
\]

Where i indexes workload segments or tenants. Use hourly/daily traffic curves and include peak capacity if standby infrastructure must stay provisioned.

Model at least these scenarios:

- Current traffic baseline.
- Growth scenario.
- Peak traffic scenario.
- Lower-than-expected cache hit rate.
- Longer output token lengths.
- Higher retry rates or provider price shifts.
- Adding tenants or expanding the corpus.

In multi-tenant systems, monitor cost per tenant to spot abnormal workloads. Never use cost metrics to silently alter access permissions or drop quality below SLA without explicit policy approval.

## 19. Decision-Making and Rollout Process

A repeatable process:

1. Define use case, SLA, budget, and hard quality gates.
2. Version corpus, dataset, prompts, and full configuration.
3. Run paired-query offline benchmarks.
4. Score retrieval, context, and answer quality separately.
5. Measure p50/p95/p99, TTFT, throughput, and cost.
6. Eliminate configurations violating hard gates.
7. Eliminate Pareto-dominated configurations.
8. Inspect results by query category and tenant.
9. Run shadow traffic or a small-percentage canary.
10. Monitor production metrics and roll back if thresholds breach.

### Offline Benchmarks

Offline benchmarks provide controlled conditions and deep diagnostics. They do not fully capture provider outages, queueing, cache dynamics, or live user behavior.

### Shadow Traffic

Shadow traffic mirrors requests to a candidate configuration for measurement without serving its answers to users. Ensure test traffic is authorized for the candidate environment and causes zero tool side effects.

### Canary / A-B Tests

Canary or A/B tests compare configurations on live traffic. Sticky bucketing should prevent a single user or ongoing conversation from bouncing across configurations if inconsistency hurts experience. Tag every request with exact model and config versions.

### Rollback

Define rollback triggers before rollout, such as:

- p95 breaching SLA for a sustained window.
- Correctness or citation quality dropping below threshold.
- Error rates or timeouts spiking.
- Cost/request exceeding budget.
- Any critical authorization violation.

Never wait until the end of a sprint to remediate security bugs or unauthorized data exposure.

## 20. Production Monitoring After Selecting a Configuration

Quality shifts as corpora, traffic, models, and user behaviors evolve. Continuously monitor:

| Group | Production metrics |
|---|---|
| Quality proxies | Citation validation rate, abstention rate, user feedback |
| Retrieval | Candidate counts, empty retrieval rate, filter rejections |
| Context | Token count, truncation rate, context size |
| Latency | p50/p95/p99 E2E, TTFT, stage durations |
| Cost | Tokens/query, cost/query, cost/tenant |
| Reliability | Errors, timeouts, retries, fallbacks |
| Security | Unauthorized retrieval/citations must stay at 0 |
| Drift | Query categories, languages, document version distribution |

Proxy metrics do not replace full quality benchmarks. For instance, a high citation validation rate only confirms valid source IDs—not that cited sources actually support claims. Run periodic regression benchmarks and sample human reviews.

## 21. Practice Exercise: Selecting a RAG Configuration Within SLA and Budget

Use a corpus of refund, shipping, and warranty policies. Prepare at least 200 questions with gold evidence, expected answers, query categories, and tenant scopes.

Build three configurations:

- A: vector retrieval top 10, no reranking, small `ChatModel`.
- B: hybrid retrieval top 30, rerank top 5, medium `ChatModel`.
- C: hybrid retrieval top 50, rerank top 8, large `ChatModel`.

Execute:

1. Freeze corpus snapshot, query set, filters, and generation policies.
2. Run every query through all three configurations and store retrieval/context/answer snapshots.
3. Score correctness, completeness, faithfulness, citations, and abstention via rubric.
4. Compute weighted quality scores and verify every hard gate.
5. Measure Recall@k, context recall, and nDCG to explain differences.
6. Measure p50/p95/p99 E2E, TTFT, and per-stage latency at matched concurrency.
7. Record input/output tokens, query embeddings, rerank usage, retries, and cost/query.
8. Compute cost/successful answer for each configuration.
9. Break down results across FAQ, exact identifier, multi-hop, conversational, and unanswerable categories.
10. Plot or tabulate the Pareto frontier across quality, p95, and cost.
11. Eliminate configurations violating SLA, budget, or quality/security gates.
12. Pick the configuration meeting constraints and justify the trade-offs.
13. Run a canary on test workload and define explicit rollback triggers.

The exercise succeeds when you can explain why the chosen configuration satisfies SLA, quality, and budget constraints; pinpoint which query groups improved or regressed; and supply enough telemetry for others to reproduce your decision.

## 22. Pre-Selection Production Checklist

- [ ] Use case and unit of work to optimize are clearly defined.
- [ ] Corpus, dataset, prompts, and full configurations are versioned.
- [ ] Quality rubric covers correctness, completeness, faithfulness, and citations.
- [ ] Hard gates exist for security, citations, and minimum quality.
- [ ] Benchmark includes answerable, unanswerable, and diverse query segments.
- [ ] Configurations are evaluated on the exact same query set and corpus snapshot.
- [ ] End-to-end p50/p95/p99 latencies are measured.
- [ ] TTFT is measured when streaming is enabled.
- [ ] Per-stage latency and queue time are instrumented.
- [ ] Cost accounts for embeddings, retrieval, reranking, generation, tools, and retries.
- [ ] Cost/successful answer or cost/resolved task is computed.
- [ ] Cold/warm cache behavior and representative concurrency are tested.
- [ ] Pareto frontier is analyzed and dominated configurations are eliminated.
- [ ] Weighted scores are never used to offset hard-gate failures.
- [ ] Ablation trials isolate which components drive quality uplift.
- [ ] Both macro and traffic-weighted quality are reported.
- [ ] Human review audits automated evaluators.
- [ ] Budget forecasts account for traffic growth and peak loads.
- [ ] Shadow/canary plans and rollback criteria are ready.
- [ ] Dashboards monitor quality proxies, latency, cost, and security.

A good RAG configuration meets user needs at acceptable latency and cost. In `SPRING_AI_RAG`, measure answer quality using an evidence-backed rubric, measure end-to-end latency at percentiles, and account for full cost per successful task. Use hard constraints to eliminate non-compliant options, the Pareto frontier to narrow candidates, and production telemetry to confirm decisions before broad rollout.

## 23. References

- Spring AI Reference — Observability: https://docs.spring.io/spring-ai/reference/observability/index.html
- Spring AI Reference — ChatClient: https://docs.spring.io/spring-ai/reference/api/chatclient.html
- Spring AI Reference — Retrieval Augmented Generation: https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html
- Ragas Documentation — Metrics: https://docs.ragas.io/en/stable/concepts/metrics/available_metrics/
- OpenTelemetry Documentation — Metrics: https://opentelemetry.io/docs/concepts/signals/metrics/
- OpenTelemetry Documentation — Traces: https://opentelemetry.io/docs/concepts/signals/traces/
