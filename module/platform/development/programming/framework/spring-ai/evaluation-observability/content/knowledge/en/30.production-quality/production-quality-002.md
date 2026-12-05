# Production Quality: Sampling Live Requests for Post-Response Evaluation

## 1. Why Sample Production Traffic?

A fixed benchmark helps compare prompts, models, and retrievers in a controlled environment. Real users, however, ask far more diverse questions: varied phrasing, long conversation contexts, new documents, missing data, tool timeouts, and many edge cases that are not yet in the current dataset.

If you evaluate only with benchmarks, the development team may miss defects that only appear in live traffic. If you run evaluators on every production request, judge model costs, processing time, and the volume of data that must be protected can grow rapidly. **Sampling live requests** produces a controlled subset for checking quality after the application has handled a request.

This lesson belongs to the **Production Quality** chapter of the **SPRING_AI_EVALUATION_OBSERVABILITY** module. The module evaluates Spring AI application quality using datasets, relevance criteria, fact checking, and RAG/tool calling tests; it also measures metrics, traces, cost, and latency to pinpoint the root cause of regressions across prompt, model, and pipeline versions.

The goal is to build an explainable sampling pipeline: knowing which requests are eligible, why one was selected, what its selection probability was, which data is retained, which evaluator ran, and how the results are used.

After this lesson, you will be able to:

- Choose the right sampling unit in an application with multiple model calls and tool calls.
- Distinguish evaluation sampling from distributed trace sampling.
- Design random, stratified, risk-based, and reservoir sampling.
- Combine a representative random sample with samples focused on rare errors.
- Record inclusion probability and policy version to interpret statistical results.
- Capture necessary context at processing time without storing all traffic indefinitely.
- Run evaluators asynchronously post-response while controlling queues, retries, concurrency, and cost.
- Evaluate relevance, factuality, retrieval, tool execution, and output quality on live traffic.
- Monitor coverage, sampling bias, and quality per cohort.

## 2. The Sampling Unit Is the Interaction, Not Individual Spans

A single user request can trigger many internal operations:

~~~mermaid
flowchart TD
    USER["One user request"] --> CHAT["ChatClient invocation"]
    CHAT --> RETRIEVAL["Retrieval / reranking"]
    CHAT --> MODEL1["Model operation #1"]
    MODEL1 --> TOOL["Tool execution"]
    TOOL --> MODEL2["Model operation #2"]
    MODEL2 --> ANSWER["Assistant response"]
    ANSWER --> EVAL["Post-response evaluation"]
~~~

If you sample individual spans independently, an evaluation case might retain only the second model call while missing the question, retrieval context, or tool result. In that situation, the evaluator cannot properly assess the final response.

The default unit should be the **interaction** or **assistant turn** that the user sees. All related model operations, advisor executions, retrieval spans, and tool calls must be linked back to that interaction.

| Unit | When to Use | Risk If Misused |
| --- | --- | --- |
| User request | One API request maps to one task | A single request may contain multiple assistant turns |
| Interaction / assistant turn | One AI output that needs evaluation | Must be clearly defined when a tool loop or retry creates multiple model calls |
| Conversation | Evaluating quality across an entire chat session | A long conversation may span many topics and many responses |
| Model operation | Analyzing a single model invocation | Does not represent the end-to-end user experience |
| Trace | Investigating execution path and latency | A trace does not necessarily contain the prompt, response, or evidence needed by an evaluator |
| Span | Analyzing a single step | Sampling individual spans easily breaks contextual relationships |

Generate an `interactionId` at the application layer and attach it to related events/spans using trace context or appropriate correlation metadata. `interactionId` is used to join records in the event store; do not turn it into a high-cardinality metric label.

## 3. Evaluation Sampling Differs from Trace Sampling

These two types of sampling address two distinct goals:

| Aspect | Evaluation Sampling | Trace Sampling |
| --- | --- | --- |
| Target | Interaction, assistant turn, or evaluation case | Distributed trace and its spans |
| Goal | Select real content for quality evaluation | Reduce the volume of telemetry traces to store |
| Required data | Input, response, RAG context/evidence, and needed metadata | Span attributes, events, timing, and trace relationships |
| Output | Evaluation job, scores, verdict, and review case | Trace exported or dropped |
| Decision unit | Typically the interaction | Trace ID |
| Executing system | Application sampling policy / evaluation pipeline | SDK sampler or collector tail sampler |

Spring AI provides observations and metrics for components such as `ChatClient`, `Advisor`, `ChatModel`, `EmbeddingModel`, and `VectorStore`. These observations help inspect timing and execution paths. However, prompts and completions are not exported by default because this data can be large and sensitive. Therefore, **a retained trace does not automatically contain enough content to run an evaluator**.

Conversely, an interaction selected for evaluation might lack a complete trace if trace sampling dropped its spans. When you need trace links for evaluation samples, coordinate both policies or store a trace reference alongside the metadata envelope. Do not treat both sampling rates as identical.

### 3.1. Head Sampling and Tail Sampling

- **Head sampling** decides early when a trace starts, typically based on probability or attributes available at the start of the request.
- **Tail sampling** waits for additional spans to decide based on the final outcome, such as errors, latency, or attributes produced during processing.
- **Evaluation sampling** can decide before or after a response is produced, depending on the strategy and data needed for evaluation.

A tail sampler must hold trace state while waiting for a decision. With the OpenTelemetry Collector tail sampling processor, spans belonging to the same trace must be routed to the same collector instance for consistent decisions. You must configure appropriate decision wait times, trace limits, and memory limits; late spans arriving after the decision may not alter the initial decision.

Do not use tail sampling as an evaluator. A tail sampler only selects traces; it does not check whether a response is relevant or grounded.

## 4. Two-Stage Design: Sampling Decisions and Evidence Retention

Post-response sampling poses one practical issue: the evaluator needs the input, response, and context, yet if the application only decides to sample after the response completes, that data may already have been discarded.

A production design should separate the **metadata envelope** from the **evidence payload**:

1. When the request starts, create an `interactionId` and a small metadata envelope: tenant scope, task family, provider, requested model, prompt/retriever version, timestamp, and trace reference.
2. During processing, collect the outcome signals needed by the policy: HTTP status, tool failure, latency, timeout, token usage status, and evaluator pre-checks if any.
3. Select interactions according to the baseline random policy or post-processing conditions.
4. Promote only the evidence payload of selected interactions to the evaluation store.
5. Purge unselected staging data according to the configured TTL.
6. Run evaluators asynchronously and write results tied to the snapshot version.

~~~mermaid
flowchart TD
    REQ["Request starts"] --> ENV["Create interaction envelope"]
    ENV --> RUN["Run ChatClient / RAG / tools"]
    RUN --> OUTCOME["Capture outcome metadata"]
    OUTCOME --> POLICY{"Sampling policy"}
    POLICY -->|Selected| EVIDENCE["Promote protected evidence"]
    POLICY -->|Not selected| PURGE["Expire temporary evidence"]
    EVIDENCE --> QUEUE["Evaluation queue"]
    QUEUE --> JUDGE["Evaluator workers"]
    JUDGE --> RESULT["Versioned evaluation result"]
    RESULT --> DATASET["Review / dataset pipeline"]
~~~

### 4.1. Baseline Random Sampling Must Be Decided Early

If you want to evaluate input/response content without keeping raw content for every request, select a fraction of traffic as soon as the request starts. For selected requests, the system can create a protected evidence snapshot and submit it for evaluation only after the response completes.

This is still post-hoc evaluation: selection happens upfront, while the evaluator runs after the result is produced. The benefit is avoiding storing raw prompts and responses for every single request.

### 4.2. Risk-Based Sampling Needs Outcome Signals

Some conditions are only known after processing:

- HTTP/model/tool errors.
- Timeouts or latency exceeding a threshold.
- Cancelled streams.
- Retrieval returning an empty context.
- Tool loops exceeding the allowed iteration count.
- Truncated responses or safety/refusal markers.

To select these cases, the policy needs outcome metadata. If you want to evaluate the content, use one of two approaches:

- Maintain an encrypted candidate evidence store with a short TTL, bounded capacity, and strict access control; promote the payload only when the policy selects it.
- Keep a reference to evidence already stored by the application under a valid policy, and grant access to the evaluation worker only when selected.

Do not silently enable full prompt/completion logging just to support risk sampling. Retaining evidence must have a clear purpose, scope, and retention limit.

## 5. Sampling Strategies

No single rate fits every application. Choose the strategy based on your objective: estimating overall traffic quality, finding rare defects, comparing cohorts, or investigating incidents.

### 5.1. Simple Random Sampling

Every eligible interaction has the same selection probability `p`.

For example, `p = 0.02` means selecting roughly 2% of traffic. Out of 50,000 interactions, the expected sample size is about 1,000, though the actual count fluctuates randomly.

Advantages:

- Easy to explain and implement.
- Suitable for estimating overall quality if the sample is drawn properly.
- Independent of evaluator pre-scores or users submitting feedback.

Limitations:

- Rare errors may not appear in the sample.
- Low-traffic task families may yield too few samples.
- Does not guarantee sufficient sample counts per model or language.

### 5.2. Stratified Sampling

Divide traffic into strata before sampling. Stratification dimensions may include:

- Task family: Q&A, summarization, classification, code assistant.
- Pipeline: direct chat, RAG, tool calling, multi-step agent.
- Provider or model family.
- Language or region.
- Traffic channel or tenant tier.
- Outcome class: success, retry, timeout, tool failure.

Each stratum can use a different rate. For example:

| Stratum | Illustrative Sample Rate | Reason |
| --- | ---: | --- |
| Direct chat success | 1% | Representative baseline |
| RAG success | 3% | Need to verify retrieval grounding |
| Tool calling | 5% | Multiple steps and multiple failure modes |
| Timeout/tool error | 100% within bounded quota | Investigate failure cases |
| Low-traffic language | 10% | Avoid overly small cohorts |

These rates are illustrative only. If you increase the rate for one stratum, aggregate results must account for the differing selection probabilities; otherwise, the sample will over-represent oversampled groups.

### 5.3. Risk-Based Sampling

Sample more heavily from interactions showing risk signals:

- Model errors or provider errors.
- Very high latency.
- Low retrieval scores or empty context.
- Tool execution failures.
- Safety filter triggers.
- Abnormal token usage or finish reasons.
- Unusually short or truncated responses.
- Submitted negative user feedback.

Risk-based sampling is valuable for discovering and diagnosing defects. However, **you cannot use a risk sample alone to estimate the error rate of all traffic** when selection probability depends on the error signals themselves.

Always maintain a baseline random sample alongside the risk sample. The baseline estimates overall quality; the risk sample surfaces cases that need investigation.

### 5.4. Systematic Sampling

Select every k-th request in arrival order, for instance one out of every 100 requests. This is simple to implement and distributes samples evenly over time, yet it can suffer from bias if traffic has periodic patterns aligned with k: batch jobs, campaign schedules, or hourly patterns.

If you use systematic sampling, randomize the starting point and check sample distribution across time, channel, and task family.

### 5.5. Reservoir Sampling

When there is only a stream of requests and the total number of interactions is unknown, reservoir sampling maintains a fixed-size sample of N items. Each new interaction has a chance to replace a currently retained item such that after processing M interactions, every interaction has probability N/M of being kept.

This is useful when drawing a representative sample from a completed window or batch. For online production systems needing immediate evaluation, random selection keyed by `interactionId` is usually simpler to implement.

### 5.6. Adaptive Sampling

You can adjust rates over time or based on system health, for example increasing sampling when:

- A new model or prompt has just rolled out.
- Quality guardrails dip.
- Errors or latency spike.
- A new task family emerges.
- An active incident is under investigation.

Whenever rates change, record the policy version and each interaction's actual selection probability. Never directly compare two periods with different sampling policies without adjusting for the difference.

## 6. Combining Baseline and Targeted Samples

A practical policy usually has three parts:

1. **Baseline random:** a small, steady rate across eligible traffic.
2. **Stratified sample:** higher sampling in product-critical or low-traffic groups.
3. **Risk/incident sample:** selecting interactions with anomalous errors, latency, or quality signals.

~~~mermaid
flowchart TD
    I["Eligible interaction"] --> B{"Baseline random selected?"}
    I --> S{"Stratum quota selected?"}
    I --> R{"Risk / incident rule matched?"}
    B --> UNION["Combine decisions"]
    S --> UNION
    R --> UNION
    UNION -->|Yes| KEEP["Select for evaluation"]
    UNION -->|No| DROP["Do not promote evidence"]
~~~

If an interaction matches multiple policies, you must define how inclusion probability is calculated.

There are two approaches:

- **Policy precedence:** one primary rule makes the decision, while other rules only attach reason codes. For example, incident rules take highest priority; if unmatched, apply stratified rules; finally, apply baseline random.
- **Independent random policies:** if random rules are independent with probabilities `p1, p2, ...`, the probability of being selected at least once is:

\[
P(\text{selected}) = 1 - \prod_i (1-p_i)
\]

For example, two independent policies with `p1 = 1%` and `p2 = 5%` yield a combined inclusion probability of 5.95%, not 6%. This formula holds only when selections are independent and both apply to that interaction.

Do not arbitrarily add policy rates together. Record the final inclusion probability, selection reasons, and policy version in the sample record.

## 7. Choosing Rates and Sample Sizes

A percentage alone does not tell you whether a sample is large enough. 1% of one million requests is 10,000 samples; 1% of 500 requests is only about 5 samples.

To estimate a proportion in a large population, the approximate simple random sample size formula is:

\[
n_0 = \frac{z^2 p(1-p)}{e^2}
\]

Where:

- `z` is the quantile for the confidence level; for 95%, `z ≈ 1.96` is commonly used.
- `p` is the expected proportion; if unknown, `p = 0.5` gives the most conservative sample size.
- `e` is the desired absolute margin of error.

For example, 95% confidence, `p = 0.5`, and a ±5 percentage-point margin of error:

\[
n_0 \approx \frac{1.96^2 \times 0.5 \times 0.5}{0.05^2}
\approx 384.16
\]

You can round up to about 385 samples for a simple estimate under the formula's assumptions. Actual sample size needs adjustment for population size, non-response, clustering, multiple strata, and comparison goals.

### 7.1. Sample Size per Cohort

If you want to compare RAG against direct chat, do not calculate only the total sample size. Each cohort needs enough samples to estimate separately. A sample of 1,000 interactions that contains only 12 tool calls is insufficient to draw conclusions about tool calling quality.

Track:

- Eligible interactions in each cohort.
- Selected interactions.
- Interactions whose evidence payload is actually ready.
- Succeeded evaluation jobs.
- Cases rejected by reviewers or marked as having insufficient data.

### 7.2. Small Samples Do Not Mean Zero Rate

If a stratum has zero samples in a window, the dashboard should display "insufficient data". Having zero defects in 20 samples does not prove the defect rate is 0. Report rates alongside sample counts and confidence intervals.

### 7.3. Adjusting for Population Size

When the total number of interactions is finite and the sample forms a large fraction, you can apply the finite population correction:

\[
n = \frac{n_0}{1 + \frac{n_0-1}{N}}
\]

Where `N` is the total number of eligible interactions in the population. This correction applies to sampling without replacement from a finite population; do not apply it mechanically to traffic data that exhibits time or cohort dependencies.

## 8. Inclusion Probability and Statistical Weighting

When interactions have different selection probabilities, you must store each interaction's inclusion probability.

Example:

| Interaction | Stratum | Inclusion Probability | Weight |
| --- | --- | ---: | ---: |
| A | Direct chat | 0.01 | 100 |
| B | RAG | 0.05 | 20 |
| C | Tool failure | 1.00 | 1 |
| D | Low-traffic language | 0.10 | 10 |

The basic weight is:

\[
w_i = \frac{1}{\pi_i}
\]

Where `πi` is the inclusion probability of interaction `i`.

If you oversample tool failures, a tool error in the sample does not carry the same traffic weight as a direct chat sample. When estimating a proportion or mean across the entire population, you can use the weighted ratio estimator:

\[
\hat{\mu} =
\frac{\sum_{i \in sample} w_i y_i}
{\sum_{i \in sample} w_i}
\]

With `y_i` as the outcome to estimate, such as evaluator pass = 1, fail = 0. Ensure inclusion probabilities are computed accurately and every interaction in the target population has a non-zero probability of selection.

When reporting results for each stratum individually, you can show the observed proportion within the stratum alongside its sample count; when aggregating across all traffic, apply weights matching the sampling design and population shares.

## 9. Recording the Sample Decision

A sample record should explain why an interaction was selected:

~~~json
{
  "sampleId": "sample-01JXYZ",
  "interactionId": "interaction-7f4b",
  "assistantTurnId": "turn-2",
  "samplingPolicyVersion": "production-eval-v4",
  "samplingUnit": "ASSISTANT_TURN",
  "selected": true,
  "selectionReasons": [
    "BASELINE_RANDOM",
    "RAG_STRATUM"
  ],
  "stratum": "RAG_SUCCESS",
  "inclusionProbability": 0.0298,
  "samplingWeight": 33.56,
  "selectedAt": "2026-11-27T12:00:00Z",
  "evidenceStatus": "READY"
}
~~~

IDs and numbers are examples only. `inclusionProbability` and `samplingWeight` in real usage must be calculated from the active policy, not hardcoded. Also store the seed/key version or deterministic bucket reference if selection uses hashing. Never store the secret salt directly in the sample record.

Recommended fields:

- Sample ID and interaction reference.
- Sampling unit.
- Policy version.
- Selected flag and selection reason.
- Stratum and cohort.
- Inclusion probability and sampling weight.
- Decision timestamp.
- Evidence reference and evidence status.
- Evaluator status after execution.

## 10. Stable Sampling Using a Hash of `interactionId`

For baseline random sampling, a stable implementation hashes a server-generated `interactionId` with a secret salt into a bucket from 0 to 9,999. If the selection rate is 2%, select buckets below 200.

Benefits:

- Retries or duplicate events for the same interaction do not alter the decision.
- Sample decisions are reproducible as long as the policy/key version is retained.
- No need to share random generator state across application instances.
- Workers can make identical decisions given the same algorithm and key version.

Pseudocode:

~~~java
int bucket = stableHmacBucket(interactionId, secretKey, 10_000);
boolean selected = bucket < 200; // 2%

SampleDecision decision = new SampleDecision(
        interactionId,
        selected,
        0.02,
        "production-eval-v4",
        "BASELINE_RANDOM");
~~~

This is pseudocode; the HMAC function must use a secret key managed by a secret manager. Do not use raw user IDs, emails, or prompts as the sampling key. Never write the secret key to logs. When rotating keys, record the key version and avoid accidentally changing sample decisions for already-processed interactions.

If you reuse the same bucket across multiple policies, clearly define how they combine. For instance, a single hash bucket can produce nested samples: every interaction selected at 1% is also in the 5% group. In that case, the union probability is not the sum of independent probabilities; compute it according to the actual rule.

## 11. Creating the Interaction Envelope and Evidence Snapshot

A lightweight interaction envelope can be recorded for every request:

~~~json
{
  "interactionId": "interaction-7f4b",
  "assistantTurnId": "turn-2",
  "conversationRef": "conv-opaque",
  "provider": "openai",
  "modelFamily": "gpt-family",
  "promptVersion": "support-v12",
  "retrieverVersion": "kb-retriever-v5",
  "taskFamily": "RAG_QA",
  "startedAt": "2026-11-27T12:00:00Z",
  "traceReference": "trace-ref-opaque"
}
~~~

The envelope contains the metadata needed for stratification and linking records. It does not necessarily contain prompts, completions, or raw context.

When an interaction is selected, the evidence snapshot can include:

| Component | Contents |
| --- | --- |
| User input | Redacted input or secure reference |
| Assistant output | Redacted response or secure reference |
| Retrieval evidence | Document/chunk IDs, versions, ranks, scores |
| Tool execution | Tool name/version, status, duration, and sanitized result reference |
| Model context | Provider, requested/reported model, generation parameters |
| Pipeline context | Prompt, retriever, index, reranker, advisor, and tool schema versions |
| Runtime | Latency, TTFT, usage status, token counts, and error category |
| Trace | Trace reference, not the raw trace payload |

### 11.1. Preserve Point-in-Time Snapshots

Do not re-query the current vector store to replace old context. The corpus or index may have been updated after the interaction completed. Store document versions, chunk IDs, and content hashes to know the exact evidence used.

Similarly, do not take the current prompt template and attach it to an old interaction. Store the prompt version or an immutable configuration reference.

### 11.2. Evidence Is Not Indefinite Logging

If raw content must be saved for evaluators to read, store it in a dedicated evidence store with encryption, access control, auditing, and a TTL. The sample store should hold only references and metadata. Once evidence exceeds its retention period, the sample record can transition to `EXPIRED` and can no longer be rerun; never reconstruct data from current configuration.

## 12. Running Evaluators After the Response Completes

Evaluation jobs should run asynchronously. User requests should not wait for a judge model or fact-checking job to finish.

A typical flow:

1. The application finishes returning the response to the user.
2. The interaction snapshot is marked `COMPLETED`.
3. The sampling policy confirms the interaction is selected.
4. An outbox event is published to a queue.
5. An evaluation worker loads the evidence under granted permissions.
6. The worker runs the evaluator and saves the result.
7. Cases needing attention are sent to the review queue or dataset pipeline.

Spring AI provides the `Evaluator` interface with `EvaluationRequest` containing user text, context data, and response content. `RelevancyEvaluator` checks whether the response is relevant to the question and context; `FactCheckingEvaluator` evaluates whether claims are supported by the context. Choose evaluators matching the interaction type; do not run fact checking without reliable evidence.

### 12.1. Example Evaluator Invocation

~~~java
EvaluationRequest request = new EvaluationRequest(
        interaction.userText(),
        interaction.retrievedContents(),
        interaction.responseContent());

EvaluationResponse response = evaluator.evaluate(request);
~~~

This is a conceptual example; specific evaluators and request construction depend on the Spring AI version. `RelevancyEvaluator` and `FactCheckingEvaluator` can use a different model from the one that generated the response. Record the evaluator model, evaluator version, prompt/rubric version, and timestamp so results remain explainable.

### 12.2. Separate Evaluators from Model Generation

An evaluator is a distinct model operation or evaluation task. It has its own token usage, latency, and failure rate. Do not lump evaluator costs into generation costs without distinguishing roles.

If the evaluator uses the same provider or model as generation, prevent dashboards from merging both into a single "model latency" metric. Tag low-cardinality roles or operation types such as `GENERATION`, `EMBEDDING`, `JUDGE`, and `FACT_CHECK`.

### 12.3. Do Not Treat an LLM Judge as Ground Truth

An LLM judge can make mistakes, exhibit stylistic bias, or favor longer answers. Use clear rubrics, calibrate on a human-reviewed set, and measure agreement between evaluators and human reviewers.

Keep fields separate:

- Evaluator score/verdict.
- Evaluator model and version.
- Rubric version.
- Human review verdict.
- Evidence reference.
- Disagreement status.

If the evaluator lacks sufficient context, the result should be `INCONCLUSIVE` or `INSUFFICIENT_EVIDENCE`, rather than forcing `PASS`/`FAIL`.

## 13. Queues, Retries, and Evaluation Cost

Post-response evaluation can build up a backlog when traffic spikes or the judge provider slows down. The queue needs:

- Bounded concurrency per provider/model.
- Rate limits and token/cost budgets.
- Dedicated timeouts for evaluation.
- Retries with exponential backoff and jitter.
- Idempotency key based on `sampleId + evaluatorVersion`.
- A dead-letter queue for jobs that fail permanently.
- Queue age and oldest-job-age metrics.
- Circuit breakers when the evaluator provider fails.
- Priority policies for incident samples and baseline samples.

Do not retry indefinitely. A failing evaluation job must never fail a user request or block a response that has already been sent.

### 13.1. Job Prioritization

A sample priority policy might be:

1. Incident/security/critical error samples.
2. Regression candidates after a rollout.
3. Baseline random samples.
4. Routine backfills or replays.

Priority affects only processing order and must never alter the recorded sample probability. If a job is skipped due to exceeding the cost budget, explicitly record `SKIPPED_BUDGET` rather than deleting the sample record.

### 13.2. Cost Estimation

Approximate evaluation cost:

\[
C_{eval} =
N_{jobs} \times
(C_{judge\ input} + C_{judge\ output} + C_{retrieval})
\]

This formula is conceptual; use the pricing table or cost model for the corresponding provider, plus storage and operational costs where applicable.

Track separately:

- Selected interactions.
- Executed evaluation jobs.
- Judge input/output tokens.
- Estimated cost per evaluator model.
- Retry counts and failed jobs.
- Evidence storage bytes and retention.

## 14. Avoiding Sampling Bias

A sample becomes skewed if the selection policy favors cases that are easy to detect or cheap to store.

Key principles:

- Always keep a stable baseline random sample.
- Do not sample only interactions with negative feedback.
- Do not sample only traces with errors; include successful interactions too.
- Do not skip low-traffic languages or task families.
- Record the inclusion probability for every sample.
- Monitor evidence availability; if one stratum frequently lacks evidence, evaluation results for that stratum will be biased.
- Keep non-selected counts to know sample coverage.
- Whenever the policy changes, version it and analyze each period separately.

### 14.1. User Feedback Is Not a Random Sample

Users who voluntarily submit ratings tend to have had either very good or very bad experiences. This is self-selection bias. Keep feedback samples separate from the production random sample; you may combine them for investigation, but never pool them as if they shared the same inclusion probability.

### 14.2. Do Not Exclude Failures Just Because There Is No Response

If you only sample successful interactions, the system will miss timeouts, provider errors, stream cancellations, and tool failures. Those outcomes are still production cases worth investigating.

For requests with no response content, relevance or fact-checking evaluators may not be runnable. However, you can still create an operational evaluation case capturing availability, error category, and latency. Record the evaluation type separately.

## 15. Measuring Quality by Cohort and Version

Once samples are collected, slice them along meaningful dimensions:

- Prompt version.
- Model/provider and model revision.
- Retriever/index/reranker version.
- Task family and language.
- Direct chat, RAG, tool calling.
- Successful, timeout, error, cancelled.
- Sampling policy version.
- Evaluator/rubric version.

Do not merge cohorts with different distributions and conclude that a new model is better. For instance, if model A receives mostly simple direct chat while model B handles heavy RAG and tool tasks, overall averages may reflect task mix differences rather than model quality.

When comparing candidate versions:

1. Use the same dataset replay to test for regressions under controlled conditions.
2. Use production sampling to confirm behavior on live traffic.
3. Keep the same evaluator/rubric version or calibrate when it changes.
4. Compare cohort-by-cohort before looking at aggregates.
5. Report sample count and uncertainty alongside scores.
6. Monitor latency, token usage, and cost alongside quality.

## 16. Metrics for Sampling and the Evaluation Pipeline

The following metrics are application-defined examples, not default Spring AI metric names:

| Metric | Meaning |
| --- | --- |
| ai_eval_sampling_candidates_total | Number of eligible interactions |
| ai_eval_sampling_decisions_total | Number of decisions by policy and outcome |
| ai_eval_samples_selected_total | Number of selected interactions |
| ai_eval_evidence_promoted_total | Number of promoted evidence snapshots |
| ai_eval_evidence_expired_total | Number of expired or deleted evidence records |
| ai_eval_jobs_total | Number of evaluation jobs by status |
| ai_eval_job_duration_seconds | Evaluation processing duration |
| ai_eval_queue_oldest_age_seconds | Age of the oldest job in the queue |
| ai_eval_tokens_total | Evaluator token usage |
| ai_eval_cost_estimated_total | Estimated evaluator cost |
| ai_eval_outcomes_total | `PASS`/`FAIL`/`INCONCLUSIVE` outcomes by dimension |

Use bounded-cardinality labels such as `provider`, `task_family`, `policy`, `sample_reason`, `evaluator_version`, and `status`. Never use `interactionId`, `traceId`, user ID, prompt, response, or document ID as metric labels.

### 16.1. Selection Rate Over Eligible Interactions

~~~promql
sum(rate(ai_eval_sampling_decisions_total{decision="SELECTED"}[1h]))
/
sum(rate(ai_eval_sampling_decisions_total{
  decision=~"SELECTED|NOT_SELECTED"
}[1h]))
~~~

This is the sample rate over eligible interactions, not the rate over all HTTP requests if many HTTP requests do not create an interaction.

### 16.2. Evaluation Queue Backlog

~~~promql
max(ai_eval_queue_oldest_age_seconds)
~~~

If queue age grows continuously, evaluators are processing slower than jobs arrive or the worker/provider is throttled. Monitor queue depth, worker concurrency, and failed jobs together.

### 16.3. Evaluation Job Success Rate

~~~promql
sum(rate(ai_eval_jobs_total{status="SUCCEEDED"}[1h]))
/
sum(rate(ai_eval_jobs_total[1h]))
~~~

Do not count `SKIPPED_BUDGET` or `INCONCLUSIVE` as evaluator failures if your operational definitions separate those states.

### 16.4. Tracking Samples by Stratum

~~~promql
sum by (task_family, sample_reason) (
  rate(ai_eval_samples_selected_total[1h])
)
~~~

This query shows which groups samples come from. Compare against eligible traffic along the same dimensions to spot under-sampled strata or overly aggressive policies.

## 17. Dashboards and Alerts

A dashboard should have four panels:

| Panel | Contents |
| --- | --- |
| Sampling coverage | Eligible, selected, inclusion rate, sample count by stratum |
| Evaluation pipeline | Queue depth, oldest age, job duration, retries, DLQ |
| Quality | Relevance, fact-check, tool correctness, `INCONCLUSIVE` rate |
| Cost and operations | Judge tokens/cost, generation latency, tool failures, evidence storage |

Alert when:

- The sampling decision rate diverges significantly from the expected policy rate.
- An important stratum receives zero samples over multiple windows.
- Evidence promotion fails or evidence expires before workers read it.
- Queue age exceeds the SLA.
- Evaluator error rate rises or provider rate limits trigger.
- Judge token usage/cost exceeds budget.
- Quality scores drop after a model/prompt/retriever rollout.
- The `INCONCLUSIVE` rate rises due to missing context or evidence.

Do not alert on a tiny sample alone. Require a minimum sample count, time window, and baseline before creating an incident.

## 18. Data Protection and Access Control

Production sampling is no excuse to copy all traffic into an analytics warehouse.

- Collect only the payload needed by evaluators and defined purposes.
- Redact PII, secrets, credentials, and cross-tenant data before promoting.
- Encrypt the evidence store and transmit data over secure channels.
- Separate permissions for evaluator workers and the reviewer UI.
- Audit reads, downloads, and exports of evidence.
- Set TTLs for staging and retention limits for sampled evidence.
- Keep raw content out of metrics and trace attributes.
- Never enable global prompt/completion logging solely to build evaluation datasets.
- Never place raw prompts, responses, document text, or tool arguments into baggage or metric labels.
- Delete or anonymize evidence per data policy; retain aggregate metadata only while a valid purpose remains.

Spring AI does not export prompts/completions by default because they can be large and sensitive. Tool arguments/results are also not exported in observations by default. Keep these protective defaults and use a controlled evidence pipeline whenever content evaluation is needed.

## 19. End-to-End Implementation Workflow

1. Define the objective: estimate overall quality, find rare bugs, compare cohorts, or investigate incidents.
2. Choose interaction or assistant turn as the sampling unit.
3. Generate `interactionId` and a metadata envelope at the start of each request.
4. Set the baseline random rate and the strata to monitor.
5. Define risk rules and quotas for errors, latency, and tool failures.
6. Compute inclusion probabilities for each policy combination.
7. Store the sampling policy version, selection reason, and weight.
8. Choose when to retain evidence: pre-selection, secure staging TTL, or reference to an evidence store.
9. After the response finishes, promote the evidence of selected samples.
10. Publish evaluation jobs via a transactional outbox or reliable event mechanism.
11. Run `Evaluator`/`RelevancyEvaluator`/`FactCheckingEvaluator` asynchronously.
12. Record evaluator/rubric version, model, scores, verdict, and usage.
13. Route failing or uncertain cases to human review.
14. Create evaluation cases with provenance from confirmed defects.
15. Monitor sample coverage, queues, cost, and quality by cohort.
16. Version policies and compare results before and after changes.

## 20. Production Testing Checklist

| Scenario | Expected Verification |
| --- | --- |
| Baseline random with retried `interactionId` | Sample decision stays identical under the same policy/key version |
| Interaction with multiple model calls | Only one sample record created per chosen sampling unit |
| RAG interaction selected | Snapshot preserves document/chunk versions and retrieval scores |
| Tool loop with multiple tool calls | All related execution summaries linked to the same interaction |
| HTTP/model error | Risk sample selected per policy/quota |
| Interaction without response | Operational case created; relevance evaluator is not faked |
| Two policies select the same interaction | Inclusion probability calculated properly, not arbitrarily summed |
| Low-traffic stratum | Dashboard displays sample count and insufficient data |
| Evidence payload missing | Job transitions to `INCONCLUSIVE`/`INSUFFICIENT_EVIDENCE` |
| Worker receives duplicate event | Idempotency prevents unintended double evaluation |
| Evaluator provider timeout | Bounded retries, DLQ, and no impact on user response |
| Queue exceeds budget | Job marked `SKIPPED_BUDGET` and sample record remains |
| Trace sampling drops the trace | Evaluation evidence can still be evaluated |
| Trace tail sampling keeps an error trace | Trace retention is not confused with evaluation sample selection |
| Sampling policy changes | New policy version and inclusion probability recorded |
| Evidence TTL expires | Job reports `EXPIRED` without substituting current context |
| Privacy review | PII/secrets redacted and access audited |

## 21. Hands-On Exercises

### Exercise 1. Baseline Random Sampling

Create a policy selecting 1% of assistant turns using a stable hash of `interactionId`. Record the policy version, inclusion probability, and sample reason. Send duplicate events to verify the same interaction is not selected twice.

### Exercise 2. Stratified RAG and Tool Calling

Split traffic into direct chat, RAG, and tool calling. Use different rates for each stratum. Compute inclusion probabilities and weights; compare raw means against weighted means.

### Exercise 3. Risk-Based Sampling

Select interactions with timeouts, tool failures, or latency above threshold. Ensure the baseline random sample remains active to estimate overall quality. Verify quotas during an error spike.

### Exercise 4. Post-Response Evaluation with `RelevancyEvaluator`

After a response completes, feed user input, response, and retrieved context into an evaluator worker. Record evaluator model/version and verdict. Compare against a human-reviewed set.

### Exercise 5. Tail Sampling for Traces

Configure OpenTelemetry Collector tail sampling to retain traces with errors or high latency. Route spans by trace ID to the same collector. Check decision wait, memory limits, and late spans; compare the trace sample with the evaluation sample.

### Exercise 6. Checking Sampling Bias

Oversample a low-traffic task family. Calculate raw and weighted proportions. Explain why a risk sample does not represent the population without inclusion probabilities.

### Exercise 7. Production Dashboard

Build a dashboard displaying eligible/selected counts, sample rates by stratum, evidence availability, queue age, evaluator success rate, relevance/fact-check scores, judge cost, and latency. Test the zero-sample case to verify the dashboard shows "insufficient data".

## 22. Summary

Sampling live requests lets you check AI quality under real user and production data conditions, but it must be designed as an explainable, auditable process:

- Choose interaction or assistant turn as the sampling unit so full context for an output is preserved.
- Distinguish evaluation sampling from head/tail trace sampling; keeping a trace does not automatically mean evidence is available for evaluators.
- Combine baseline random sampling with stratified and risk-based sampling.
- Store inclusion probability, policy version, reason, and weight for sound statistical interpretation.
- Create a metadata envelope for traffic; retain/promote evidence payloads strictly by policy, authorization, and TTL.
- Run evaluators asynchronously post-response with idempotency, retry limits, queue budgets, and a DLQ.
- Keep user feedback, evaluator verdicts, and human reviews as distinct signals.
- Report sample counts, coverage, and uncertainty; never treat a risk sample as representative of all traffic.
- Link results to prompt/model/retriever versions, RAG evidence, tool execution, latency, and cost.

When production sampling is properly designed, live requests become a source of provenance-backed evaluation cases. The development team can catch bugs absent from benchmarks, pinpoint affected cohorts, and verify candidate versions before wider rollout.

## References

- [Spring AI 2.1.0 Reference — Evaluation Testing](https://docs.spring.io/spring-ai/reference/api/testing.html): `Evaluator`, `EvaluationRequest`, `RelevancyEvaluator`, and `FactCheckingEvaluator`.
- [Spring AI 2.1.0 Reference — Observability](https://docs.spring.io/spring-ai/reference/observability/index.html): `ChatClient`, `Advisor`, `ChatModel`, `EmbeddingModel`, `VectorStore` observations, metrics, traces, and default suppression of prompt/completion export.
- [OpenTelemetry Collector Contrib — Tail Sampling Processor](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/processor/tailsamplingprocessor): trace-level policies, decision wait, state/memory, and requirement to route spans of the same trace to one collector.
- [OpenTelemetry — Sampling](https://opentelemetry.io/docs/concepts/sampling/): head sampling and tail sampling concepts.
- [OpenTelemetry — Trace Context](https://www.w3.org/TR/trace-context/): propagating trace context across services.
