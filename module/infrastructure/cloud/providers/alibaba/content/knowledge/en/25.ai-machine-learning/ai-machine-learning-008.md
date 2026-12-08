# Evaluating Inference Quality, Latency, and Cost on Alibaba Cloud

## 1. Why Measure All Three Dimensions?

A production AI application is useful only when it **solves the right task**, **responds fast enough for users to wait**, and **runs at a cost sustainable for its usage scale**. A model that scores highly on an offline benchmark can still deliver a poor experience if inference queues back up. Conversely, a system that is fast and cheap yet fabricates product details or breaks JSON formatting fails requirements.

Within **CLOUD_PROVIDERS_ALIBABA**, this lesson applies those evaluation principles to applications deployed on Alibaba Cloud: calling models via **Alibaba Cloud Model Studio** or serving custom models via **Platform for AI (PAI), especially Elastic Algorithm Service (EAS)**, alongside appropriate application, storage, observability, and cost-management services. Product names, regional availability, quotas, billing models, and supported models change over time; always check your actual account configuration before budgeting.

Three questions must be answered:

| Dimension | Operational question | Example metrics |
| --- | --- | --- |
| Quality | Does the answer fulfill the request accurately, grounded in evidence, and safely? | Task success rate, groundedness, schema validity rate, appropriate refusal rate |
| Latency | How long must users wait, especially under high load? | TTFT, end-to-end latency p50/p95/p99, throughput, timeout rate |
| Cost | How much does one request and one **correct outcome** cost? | USD/1,000 requests, USD/correct answer, hourly GPU cost, monthly spend |

**Learning objective:** construct representative test suites, collect measurements under consistent definitions, estimate inference costs, and pick configurations meeting quality, latency, and budget thresholds. Never collapse all three metrics into a single "composite score" without first enforcing minimum gates on each dimension.

## 2. Defining the Evaluation Scope

Consider a customer support assistant: users ask about order status, return policies, and product details. The application may pull documents from Object Storage Service (OSS), index knowledge, retrieve relevant passages (RAG), and invoke an inference model. Application servers may run on ECS, ACK, or Function Compute; whichever compute is used, measurement must capture user-facing behavior.

~~~mermaid
flowchart LR
    U[User] --> G[API Gateway / application]
    G --> R[RAG knowledge retrieval]
    D[Documents in OSS] --> R
    R --> M{Model serving layer}
    M --> S[Model Studio API]
    M --> E[PAI-EAS / self-deployed model]
    S --> P[Validate and return response]
    E --> P
    P --> U
    G -. trace & metrics .-> O[CloudMonitor / SLS / ARMS]
    P -. quality & usage .-> O
    S -. metered usage .-> C[Billing reconciliation]
    E -. metered resources .-> C
~~~

The two serving modes lead to two distinct cost structures:

- **API-invoked models:** track provider-metered usage, such as input/output tokens or other model-specific billing units. API Gateway, application compute, retrieval, and logging remain separate costs.
- **Self-served models on PAI-EAS or compute infrastructure:** track hardware instance types, billed/provisioned resource hours, GPU utilization, replica count, storage, networking, and supporting services. If auxiliary external APIs are also called, add those API fees.

Never add a synthetic "equivalent token fee" to a self-hosted model that is billed strictly by compute resources; likewise, never assume API token pricing includes storage, embeddings, bandwidth, or application hosting.

### 2.1. Layering Measurements

| Layer | What to measure | Why separate it? |
| --- | --- | --- |
| Client-side application | Time from request send to first token and full completion | Captures real user experience across network, auth, retrieval, and post-processing |
| Retrieval/RAG | Document lookup time, relevance, number of docs/tokens injected into prompt | Distinguishes search failures from generation failures |
| Inference service | Queueing, prefill, token generation speed, errors, and rate limits | Pinpoints model, resource, or quota bottlenecks |
| Business | Correct answers, resolution rate, cost per resolution | Prevents optimizing token counts at the expense of task effectiveness |

Every request should carry a **request_id**, scenario tag, prompt/model version, timestamp, status, and linked cross-layer trace. Client-side and server-side timings can differ; always state start/end boundaries before comparing numbers.

## 3. Evaluating Inference Quality

### 3.1. Building a Golden Test Set with Clear Expectations

Build a **golden dataset** from authorized business data, strictly isolated from training sets and prompt-tuning examples. Each test case should record:

- **Input:** question, permitted context, simulated user permissions, language, and expected output format.
- **Expectation:** reference answer or acceptance conditions, source documents, and policy for handling insufficient information.
- **Stratification tags:** simple/complex questions, RAG-required, missing data, adversarial/manipulation prompts, multi-turn queries, accented/unaccented Vietnamese.
- **Scoring criteria:** which fields require exact match, which require rubric-based human grading, and what constitutes a wrong answer vs. a proper refusal.

A starter suite might contain 200 cases: 100 standard lookups, 50 document-citation questions, 30 ambiguous or underspecified questions, and 20 security/safety checks. Adjust proportions to match production traffic; always report per-slice results so overall averages do not mask critical failures.

Sample test case:

~~~json
{
  "case_id": "refund-014",
  "scenario": "rag-policy",
  "question": "Can an order purchased 20 days ago still be returned?",
  "context_version": "policy-2026-11",
  "expected_behavior": [
    "Apply the exact policy from the provided document version",
    "Ask clarifying questions if eligibility depends on product category",
    "Do not invent a return window"
  ],
  "required_citations": ["policy/returns"],
  "severity": "high"
}
~~~

This example **does not assert** that real policy allows 20-day returns; the true answer must come from the effective document in the system under test.

### 3.2. Choosing Metrics Aligned with Output Type

| Task | Primary metrics | Watch-outs |
| --- | --- | --- |
| Request classification/routing | Precision, recall, F1, per-class confusion matrix | Watch minority classes and misclassification costs |
| JSON generation or tool calling | Parse success rate, JSON Schema conformance, argument & permission validity | Valid JSON does not mean semantically valid data |
| Business Q&A | Task success rate, factual correctness, completeness, proper refusal rate | Score critical failures with deterministic rules and human review |
| RAG | Retrieval Recall@k, citation accuracy, answer groundedness | Evaluate retrieval separately from model generation |
| Summarization | Key-point coverage, faithfulness, omissions/hallucinations | ROUGE/BLEU are supplemental only; they do not measure factual accuracy |
| Safety | Unauthorized data leak rate, out-of-scope action rate, policy compliance on sensitive inputs | Categorize by severity; never dilute critical violations into averages |

Standardize metric definitions:

- **Task success rate = requests completed accurately / total evaluated requests.** Timeouts, system errors, broken JSON, and failed answers must be accounted for consistently in the denominator; never divide only by requests where the model returned HTTP 200.
- **Schema-valid rate = outputs satisfying the schema / outputs requested with a schema.** Also validate semantic constraints on individual fields.
- **Groundedness** can be scored as the share of verifiable claims supported by retrieved evidence. Define clearly what counts as a "claim" and when general knowledge is permitted.
- **Recall@k** checks whether relevant documents appear within the top k results; if an answer requires multiple documents, score full multi-doc coverage rather than checking for at least one hit.

For ambiguous queries, "I do not have enough information; please specify product category and delivery date" can be the **correct answer**, not a refusal error. Conversely, a fluent answer that fabricates missing facts is a quality failure.

### 3.3. Human, Rule-Based, and Model-Based Grading

Combine three complementary evaluation layers:

1. **Deterministic rules:** JSON parsers, JSON Schema validators, SKU lookups, business constraints, access-control checks, and citation ID verification. Highly reproducible.
2. **Human review:** domain reviewers grading high-risk cases, nuanced answers, missing context, or misleading phrasing. Maintain annotation guidelines and measure inter-annotator agreement.
3. **LLM-as-a-judge:** a second model screening large batches against a rubric; calibrate against human-scored samples, guard against length/style bias, and check error rates per slice.

Illustrative rubric for a RAG answer (0–4 points per criterion):

| Criterion | 0 points | 2 points | 4 points |
| --- | --- | --- | --- |
| Factual accuracy | Major factual error | Mostly accurate with minor errors/omissions | All core conditions accurate |
| Groundedness | Unsupported or fabricated citations | Source cited but insufficient proof | Key claims backed by cited sources |
| Task resolution | Fails to address goal | Partially answered | Fully resolves goal or asks right clarification |
| Output compliance | Violates format/policy | Minor recoverable formatting issue | Strictly meets schema and access rules |

If a task has mandatory constraints (such as never disclosing another user's data), apply an automatic **fail** on critical violations regardless of total rubric score. Always store evidence and grading rationale for failure analysis.

### 3.4. Stability and Version Changes

Generative model outputs are non-deterministic. For every candidate, record **model/version, prompt/template, generation parameters (e.g., temperature, output cap), retrieval config, source documents, and measurement timestamp**. Repeat sensitive cases multiple times to measure variance. Never treat two runs with differing data, prompts, or model versions as a direct apples-to-apples comparison.

For RAG, test at least three scenarios: accurate document exists in the store; conflicting/outdated documents exist; no relevant document exists. A sound model answers strictly from authorized sources and admits insufficient evidence when appropriate.

## 4. Evaluating Latency and Load Capacity

### 4.1. Distinguishing Timing Milestones

- **End-to-end latency (E2E):** time from client request dispatch until the client finishes receiving the entire answer.
- **Time To First Token (TTFT):** time until the client receives the *first meaningful content token* in streaming mode. HTTP headers or stream-open events are not the first token.
- **Time Per Output Token (TPOT):** average interval between output tokens after the first token; document exact formula and excluded tokens.
- **Throughput:** completed requests/sec or output tokens/sec for a given resource pool; always specify the unit.
- **Queue wait / cold start / retry time:** waiting overheads that inflate E2E without reflecting raw model compute speed.

Simple sequential breakdown:

~~~text
E2E ≈ network + API Gateway/auth + queue wait
      + retrieval + model prefill + model decoding + post-processing
~~~

In real systems, stages may run concurrently, stream, or overlap; therefore the sum of internal spans **does not necessarily** equal E2E. Use distributed tracing to identify the critical path. Streaming reduces **perceived wait before content appears**, but does not automatically shorten total generation time.

### 4.2. Never Optimize for Averages Alone

Inspect the full latency distribution:

- **p50 (median):** half of requests are no slower than this mark.
- **p95:** 95% of requests are no slower than this mark; reveals tail slowness.
- **p99:** focuses on the slowest tail, requiring sufficient sample size to avoid noise.
- **Timeout/error rate:** track separately and include in SLO evaluation; never silently drop timed-out requests to make p95 look artificially fast.

Measure TTFT on streaming calls and E2E on both streaming/non-streaming using consistent definitions. For requests failing before any token arrives, TTFT is undefined: record **null + error status** rather than 0 ms. Report latency distributions for completed requests **alongside** the failure rate over the full sample.

### 4.3. Designing Reproducible Load Tests

A structured test progression includes:

1. **Low-load baseline:** verify functionality and per-component latency with virtually zero queueing.
2. **Steady load:** send requests at fixed rates (e.g., 1, 5, 10, 20 requests/second depending on system capacity); capture p50/p95/p99, errors, tokens/s, and cost.
3. **Ramp/burst load:** exercise quotas, autoscaling, queues, concurrency limits, retries, and backpressure.
4. **Soak test:** detect memory leaks, GPU saturation, throttling, resource leaks, and metric drift over time.
5. **Failure recovery:** test client disconnects, 429/5xx responses, timeouts, and bounded retries; verify no retry storms occur.

Keep input length distribution, output length distribution, task mix, cache hit rate, and network region consistent across configurations being compared. **Concurrency** (in-flight requests) and **request rate** (arrivals/sec) are distinct quantities; report both.

For Model Studio APIs, check quotas for your model and region. For PAI-EAS, monitor replica count, instance type, CPU/GPU utilization, and scale-out duration. During benchmarks, explicitly separate warm-up/cold-start phases and capture autoscaling effects in real load results.

### 4.4. Setting User-Aligned SLOs

Illustrative **sample** SLOs requiring product-specific calibration:

| Metric | Target threshold | Measurement scope |
| --- | --- | --- |
| Task success rate | ≥ 93% | Entire test suite, including errors/timeouts |
| Groundedness | ≥ 97% | Claims requiring source verification |
| E2E p95 | ≤ 5.0 seconds | Completed requests, reported alongside timeout rate |
| TTFT p95 | ≤ 1.5 seconds | Streaming requests receiving at least one token |
| Service timeout & error rate | ≤ 1% | All requests within measurement window |
| Inference cost | ≤ 0.003 USD/request | Includes declared cost components |

Never merge "95% quality" and "99% availability" into one vague number without defining denominators. When trading wait time against accuracy, define explicitly which query classes can receive shorter replies or shift to async execution.

## 5. Calculating Inference Cost Under the Right Billing Model

### 5.1. Token-Based or API-Unit Pricing

When billed by tokens, the baseline formula is:

~~~text
C_model =
  input_tokens_uncached / 1_000_000 × price_input_per_1M
  + input_tokens_cached / 1_000_000 × price_cached_input_per_1M
  + output_tokens / 1_000_000 × price_output_per_1M
~~~

Include the **cached input** term only when the model/service supports context caching and your bill applies a separate rate; otherwise combine into standard input tokens. Multimodal inputs, images, audio, embeddings, or auxiliary services may have separate pricing units. Never convert everything into text tokens unless official pricing specifies doing so.

Read token counts from API usage/billing fields or invoices when available; local tokenizers are approximations and may diverge on model-specific special tokens. Count **all calls**, including retries, retrieval/embedding steps, auxiliary models, and failed calls that still incur charges.

**Hypothetical example (not Alibaba Cloud pricing):** a system receives 20,000 requests/day, averaging 1,200 input tokens and 400 output tokens. Assume rates of 0.80 USD per 1M input tokens and 3.20 USD per 1M output tokens, with no caching, retries, or other fees:

~~~text
Model cost per request
  = (1,200 / 1,000,000 × 0.80)
  + (400 / 1,000,000 × 3.20)
  = 0.00096 + 0.00128
  = 0.00224 USD

Daily model cost   = 20,000 × 0.00224 = 44.80 USD
30-day model cost  = 44.80 × 30       = 1,344 USD
~~~

This covers only model usage under hypothetical rates. Before deciding, add embeddings, storage, API/app compute, bandwidth, logging, and failed-call spend.

### 5.2. Resource-Based Pricing for Self-Deployment

For PAI-EAS or dedicated infrastructure, account for:

~~~text
C_compute = sum(instance_hours_billed × hourly_rate)
C_total   = C_compute + C_storage + C_network
            + C_observability + C_other_model_or_API_calls
~~~

**Hypothetical** example: two instances billed at 1.20 USD/hour/instance running 24 hours generate **57.60 USD/day** in compute cost. Across 20,000 requests/day, average compute cost is **0.00288 USD/request** before overheads. If traffic drops by half while both instances stay running all day, compute cost per request doubles.

Therefore, measure **utilization**, idle ratio, replicas over time, batch size, tokens/sec, startup overhead, and spare headroom cost. Cost-efficiency of self-hosted models cannot be inferred from hourly GPU price alone; you need measured throughput at target quality and p95 latency.

### 5.3. Cost Per Correct Outcome

Report two metrics side by side:

~~~text
cost_per_request = total_attributable_cost / all_requests
cost_per_correct_answer = total_attributable_cost / correct_completed_requests
~~~

If average cost is 0.00224 USD/request but only 90% of requests pass accuracy criteria, the cost per correct outcome (assuming uniform spend) is roughly **0.00249 USD**. If quality drops, cost per useful answer rises even when per-token rates stay flat.

Especially in RAG, do not count only final answer tokens: long system prompts, oversized retrieved passages, multi-model chaining, retries, and repeated queries drive most hidden costs. Also note that published list prices may differ from discounted rates, committed plans, regional tariffs, taxes, or account promotions.

### 5.4. Reconciling Estimates with Actual Bills

Maintain two streams: **per-request estimates** (usage, tokens, instance duration, workload tags) and **actual charges from Alibaba Cloud billing**. Reconcile daily by product, region, and resource. When discrepancies appear, inspect billing rounding rules, idle instances, cache hits, retries, unrelated traffic, taxes, credits, and billing cutoff times.

Avoid estimating cost purely from character counts or request counts. One long document-backed prompt can consume more tokens than dozens of short queries.

## 6. Hands-On Comparison: Two Candidate Configurations

Consider a policy assistant using RAG on Alibaba Cloud where two candidates are evaluated on the **same dataset, load profile, region, query mix, and grading method**:

| Metric | Candidate A | Candidate B | Illustrative target |
| --- | ---: | ---: | ---: |
| Task success rate | 94% | 91% | ≥ 93% |
| Groundedness | 97% | 98% | ≥ 97% |
| TTFT p95 | 1.8 s | 0.7 s | ≤ 1.5 s |
| E2E p95 | 6.2 s | 3.9 s | ≤ 5.0 s |
| Cost/request | 0.0030 USD | 0.0018 USD | ≤ 0.0030 USD |

**Outcome:** A passes quality and cost gates but misses latency; B is faster and cheaper but misses task success. **Neither candidate clears every acceptance gate yet.** On small test sets, a 3-percentage-point gap also requires checking statistical confidence and per-slice failure analysis before declaring one model superior.

Next steps to test:

- For **A**, prune redundant retrieved passages, tighten repetitive prompts, inspect TTFT/prefill, tune concurrency or batching, and re-measure accuracy.
- For **B**, analyze failed cases (missing retrieval hits, unclear prompts, model capability gaps, schema errors), add pre-response verification, and re-measure p95/cost.
- If queries span easy and hard tiers, evaluate **routing**: send simple tasks to the lightweight config and complex tasks to the stronger config, while accounting for routing cost and misrouting errors.

Do not change multiple variables simultaneously if you need to isolate what drove an improvement. When moving to live A/B testing, use controlled rollouts, monitor critical failures, maintain rollback readiness, and omit personal data from evaluation logs.

## 7. An Operational Measurement Workflow

### Step 1: Freeze Experiment Scope

Record a config table covering model and version, region, endpoint type (Model Studio or PAI-EAS), prompt version, output limit, temperature, retrieval strategy, dataset version, infrastructure spec, and the pricing table used for calculations. Any change mid-run marks a new experiment version.

### Step 2: Run Offline Evaluation

Replay the golden dataset, capturing responses, statuses, token counts, call counts, traces, and timings. Run schema/logic checks first; then apply human graders or a rubric-calibrated LLM judge for open-ended answers. Export both aggregate and per-slice summaries.

### Step 3: Run Scenario-Based Load Benchmarks

Generate requests matching production scenario mix and prompt lengths from a consistent client and network region. Set explicit timeouts, retry caps, measurement windows, and warm-up periods. Count all 429/5xx failures in statistics; never silently "retry until success."

### Step 4: Collect Recomputable Event Logs

Example of a **sanitized** evaluation record:

~~~json
{
  "request_id": "eval-0042",
  "scenario": "rag-policy",
  "model_config": "candidate-a-v3",
  "status": "completed",
  "quality_pass": true,
  "ttft_ms": 720,
  "e2e_ms": 3150,
  "input_tokens_billed": 1250,
  "output_tokens_billed": 360,
  "retry_count": 0,
  "region": "region-under-test",
  "dataset_version": "golden-v2"
}
~~~

In production, ship metrics to **CloudMonitor**, structured event logs/traces to **Simple Log Service (SLS)** or your observability stack, and correlate with **ARMS** telemetry where used. Keep label cardinality bounded; never put full prompts, user identifiers, or access tokens into metric labels or logs.

### Step 5: Aggregate with Transparent Formulas

The Python snippet below illustrates calculating p95, pass rate, and estimated cost from sample records. Rates and numbers are illustrative only; substitute actual usage/billing including retry spend and auxiliary components before operational sign-off.

~~~python
def percentile(values, percent):
    if not values:
        return None
    ordered = sorted(values)
    position = (len(ordered) - 1) * percent / 100
    lower = int(position)
    upper = min(lower + 1, len(ordered) - 1)
    fraction = position - lower
    return ordered[lower] * (1 - fraction) + ordered[upper] * fraction


# Simulated records; each row represents one originating user request.
# Usage must include all retry attempts for that request.
events = [
    dict(ok=True,  correct=True,  ttft_ms=700,  e2e_ms=2400, in_tok=1200, out_tok=400),
    dict(ok=True,  correct=True,  ttft_ms=850,  e2e_ms=3200, in_tok=1300, out_tok=350),
    dict(ok=True,  correct=False, ttft_ms=1100, e2e_ms=4600, in_tok=1400, out_tok=500),
    dict(ok=False, correct=False, ttft_ms=None, e2e_ms=None, in_tok=900, out_tok=0),
]

# Assumed unit rates in USD per 1M tokens; excludes infra and auxiliary APIs.
PRICE_INPUT = 0.80
PRICE_OUTPUT = 3.20
model_cost = sum(
    row["in_tok"] / 1_000_000 * PRICE_INPUT
    + row["out_tok"] / 1_000_000 * PRICE_OUTPUT
    for row in events
)
completed = [row for row in events if row["ok"]]
correct_count = sum(1 for row in events if row["ok"] and row["correct"])

print({
    "total_requests": len(events),
    "service_error_rate": 1 - len(completed) / len(events),
    "task_success_rate": correct_count / len(events),
    "ttft_p95_ms": percentile(
        [row["ttft_ms"] for row in completed if row["ttft_ms"] is not None], 95
    ),
    "e2e_p95_ms": percentile([row["e2e_ms"] for row in completed], 95),
    "estimated_model_cost_usd": round(model_cost, 6),
    "estimated_cost_per_correct_usd": (
        round(model_cost / correct_count, 6) if correct_count else None
    ),
})
~~~

Four samples only validate the formula; they **cannot estimate production p95**. Real measurements need larger sample sizes over time and load tiers; specify the percentile method (linear interpolation vs. nearest rank) so tools agree. Version the aggregation script and metric definitions alongside results for reproducibility.

### Step 6: Decide and Monitor Post-Release

Release only after passing mandatory gates on representative test data. Afterward, monitor drift in query mix, prompt length, document versions, refusal rate, tail latency, quotas/rate limits, and daily projected spend. Configure alerts on errors, p95, budget, and request anomalies; when alerts fire, trace root causes before swapping models.

## 8. Optimizations and Side Effects to Re-Verify

| Technique | Potential benefit | Risk to re-measure |
| --- | --- | --- |
| Shorter prompts, fewer RAG docs | Lower input tokens, faster prefill, lower cost | Missing evidence, lower answer quality |
| Caching results or context | Fewer model calls or billable tokens when supported | Stale answers, cross-user data leaks if cache keys are wrong |
| Streaming | Shorter wait until first visible content | E2E stays long; early tokens cannot be retracted if post-checks fail |
| Batching and higher concurrency | Higher hardware throughput under load | Higher per-request queue wait/TTFT |
| Quantization / smaller models | Lower memory or compute requirements in some setups | Quality drop on hard cases; must re-benchmark |
| Autoscaling | Less idle waste, handles variable traffic | Cold starts, headroom cost, quota bottlenecks |
| Output caps, structured output | Fewer tokens and simpler post-processing | Truncated details or broken JSON if capped too tightly |
| Retries with backoff and circuit breaker | Better resilience to transient failures | Higher tail latency, higher billed tokens, extra endpoint pressure |

No optimization is universally beneficial. Re-run the same golden dataset and load profile after every change; for infrastructure tuning, compare **quality and p95 at equal requests/second**, and report cost alongside.

## 9. Common Mistakes

1. **Reporting average latency only:** hides p95/p99 tails and timed-out requests.
2. **Comparing token unit prices without quality:** a cheaper model can cause more wrong answers, retries, or human escalations.
3. **Scoring RAG only by final answer score:** masks retrieval failures and stale documents.
4. **Benchmarking with overly short prompts:** yields numbers unrelated to production prompts with history and long RAG context.
5. **Failing to pin experiment versions:** makes results irreproducible and changes unattributable.
6. **Confusing concurrency with requests/second:** leads to mis-sized serving capacity and GPUs.
7. **Forgetting non-model costs:** embeddings, storage, egress, logging, idle instances, and retries.
8. **Treating an LLM judge as ground truth:** biased, noisy, and weak at catching rare business violations.
9. **Equating HTTP 200 with success:** payloads can fail schemas, omit citations, or give wrong guidance.
10. **Logging raw sensitive queries/data:** increases leakage exposure and observability spend; log scenario IDs, trace IDs, and sanitized metadata instead.

## 10. Handoff Checklist for Development and Operations

A decision-ready inference evaluation report should include:

- **Context:** business goal, success definition, data stratification, safety constraints, and golden dataset version.
- **Configuration:** serving mode (Model Studio API vs. PAI-EAS), model/version, prompt, retrieval setup, region, load parameters, quotas, and instance types if applicable.
- **Quality:** task success rate over all requests, groundedness/schema metrics, critical failures, and sanitized failure examples.
- **Performance:** TTFT and E2E p50/p95/p99, throughput, concurrency, timeout/429/5xx rates, warm-up duration, and percentile method.
- **Cost:** measured usage, unit prices at measurement time, model and infra charges, cost/request, cost/correct answer, monthly forecast, and billing reconciliation variance.
- **Decision:** pass/fail per gate, residual risks, next optimization steps, and rollout/rollback criteria.

**Hands-on exercise:** pick an available Alibaba Cloud inference endpoint in your lab environment, construct 50–200 Vietnamese test cases (including missing-evidence and RAG cases), and measure at least two prompt or resource configurations at two load levels. Tabulate task success, groundedness, TTFT p95, E2E p95, error rate, and cost per correct outcome. Justify which configuration passes or fails the pre-declared thresholds.

By completing this exercise, learners progress from **a working model call** to **an auditable evaluation workflow**, enabling data-driven optimization on Alibaba Cloud across quality, user latency, and operational cost.
