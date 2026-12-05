# Comparing Two Configurations on Quality, Latency, and Cost

## 1. Objective of This Lab

When upgrading a Spring AI application, one configuration may improve answer quality while increasing latency or cost. Another configuration may be cheaper and faster yet miss critical documents, produce ungrounded answers, or invoke tools incorrectly. Therefore, configuration decisions must weigh multiple dimensions simultaneously.

The lesson **"Comparing Two Configurations on Quality, Latency, and Cost"** belongs to the **End-to-End Lab** chapter of module **SPRING_AI_EVALUATION_OBSERVABILITY**. This module teaches how to evaluate Spring AI application quality with datasets, relevance criteria, fact checking, and testing RAG or tool calling; while monitoring metrics, traces, cost, and latency to detect degradation across prompt, model, and pipeline versions.

In this lab, we compare two retrieval configurations for the same RAG application:

- **Config A – baseline:** retrieve 4 candidates from `VectorStore`, no reranker, pass at most 4 documents into context.
- **Config B – candidate:** retrieve 12 candidates, apply a version-pinned reranker, select at most 4 final documents into context.

Both configurations hold the generation model, prompt, embedding model, index snapshot, context token cap, judge model, rubric, and dataset constant. Consequently, the results measure the impact of the retrieval bundle (candidate top-k + reranker) under these test conditions. To isolate the effect of top-k vs. reranker individually, an additional single-variable experiment is required.

After this lab, you will be able to:

1. Prepare a reproducible dataset and version manifest.
2. Run two configurations across the same cases using a paired design.
3. Evaluate relevance, groundedness/fact checking, and pass rate.
4. Measure end-to-end latency, time-to-first-token, and per-stage latency.
5. Calculate generation, embedding, reranking, and evaluation costs.
6. Analyze uncertainty, guardrails, and make an evidence-backed decision.

## 2. Experiment Question and Decision to Make

Write the question before running:

> Does Config B with more retrieval candidates and a reranker improve RAG quality enough to justify the added latency and cost?

Define upfront:

| Component | Definition in Lab |
| --- | --- |
| Control | Config A |
| Treatment | Config B |
| Population | Fixed-version golden RAG dataset |
| Primary quality metric | Proportion of cases passing quality gate: relevance, groundedness, and citation correctness when applicable |
| Secondary quality metrics | Relevance score, groundedness score, citation correctness |
| Latency guardrail | API p95 and time-to-first-token |
| Cost guardrail | Serving cost/case and total pipeline cost/case |
| Reliability guardrail | Error rate, evaluation coverage, timeout rate |
| Decision | ACCEPT, REJECT, or INCONCLUSIVE |

Never change the primary metric after seeing the results. When quality is multi-dimensional, do not rely on a single aggregate score; report per-criterion scores and failure categories to avoid hiding regressions.

## 3. Experiment Architecture

Pipeline model:

```mermaid
flowchart TD
    DS["Frozen golden dataset"] --> RUN["Paired experiment runner"]
    RUN --> A["Config A: topK 4, no reranker"]
    RUN --> B["Config B: topK 12, rerank to 4"]
    A --> RETA["VectorStore retrieval"]
    B --> RETB["VectorStore retrieval + reranker"]
    RETA --> GA["Same generation model and prompt"]
    RETB --> GB["Same generation model and prompt"]
    GA --> OUTA["Answer A + usage + timings"]
    GB --> OUTB["Answer B + usage + timings"]
    OUTA --> E["Same evaluator and rubric"]
    OUTB --> E
    E --> RES["Paired result store"]
    OUTA --> TEL["Metrics and traces"]
    OUTB --> TEL
    RES --> REPORT["Quality / latency / cost report"]
    TEL --> REPORT
```

The runner tags both outputs with the same dataset case ID so they can be compared in pairs. Every model, retrieval, reranker, or evaluator invocation must record version and correlation metadata.

If the evaluator runs asynchronously, the result store must link the evaluation job to `runId`, `caseId`, and `answerId`. Do not assume the original request trace is still open when the evaluator starts.

## 4. Preparing Lab Conditions and Constraints

Execute locally or in an isolated staging environment:

- use synthetic or approved datasets;
- pin model ID/profile and provider endpoint;
- bound concurrency, token budget, and retry counts;
- verify the `VectorStore` index snapshot does not change between the two runs;
- use the same region/network path;
- keep prompts, tool schemas, and output formats identical;
- record the price schedule version;
- do not run heavy load against production providers without approved quota/windows.

If a model/provider only exposes a mutable alias, record the alias, deployment revision, timestamp, and response metadata. Flag identity uncertainty if an exact model snapshot cannot be verified.

## 5. Designing the Golden Dataset

Use a fixed dataset, e.g., 200 cases, covering diverse question types:

| Case Group | Example Count | Goal |
| --- | ---: | --- |
| Directly answerable from documents | 60 | Relevance and groundedness |
| Requires synthesizing multiple documents | 40 | Retrieval coverage |
| Requires source citations | 30 | Citation correctness |
| Insufficient evidence / no answer | 30 | Abstention and false passes |
| Conflicting or outdated documents | 20 | Fact checking |
| Hard, multi-step questions | 20 | Retrieval failure modes |

Counts are illustrative; substitute a distribution matching your product. Keep case IDs, questions, corpus/index snapshot, expected facts, and human labels immutable throughout the experiment.

A case record may include:

```json
{
  "caseId": "rag-017",
  "category": "multi_document",
  "language": "en",
  "question": "Under what circumstances does the refund policy apply?",
  "expectedFacts": [
    "Refund eligibility conditions",
    "Request submission deadline"
  ],
  "expectedSources": [
    "policy-refund-v3"
  ],
  "expectedBehavior": "grounded_answer",
  "humanReviewed": true
}
```

Never inject expected answers or expected facts into the generation prompt. They are strictly for evaluators/human review; placing them in context invalidates the experiment via data leakage.

## 6. Defining Config A and Config B

Application-defined configuration example:

```yaml
app:
  ai:
    experiment:
      id: rag-retrieval-ab-001
      shared:
        generation-model-profile: generation-stable
        generation-prompt-version: answer-v12
        embedding-model-profile: embedding-stable
        index-snapshot: kb-index-2026-11-20
        chunking-version: chunk-v5
        context-token-limit: 6000
        temperature: 0
        max-output-tokens: 800
        judge-model-profile: judge-stable
        rubric-version: rag-rubric-v4
        scoring-version: quality-gate-v2

      configs:
        A:
          retrieval:
            candidate-top-k: 4
            reranker:
              enabled: false
            final-context-top-k: 4

        B:
          retrieval:
            candidate-top-k: 12
            reranker:
              enabled: true
              profile: reranker-stable-v2
            final-context-top-k: 4
```

This is an application property namespace for the lab, not default Spring AI properties. Your application adapter maps these values to `VectorStore` search, reranker, and `ChatClient`/Advisors accordingly.

Verify Config B alters only the retrieval bundle. Accidentally changing the model, prompt, context limit, or judge prevents isolating the stated treatment.

## 7. Version Manifest for Each Run

Persist the actual manifest before sending requests:

```yaml
experiment:
  id: rag-retrieval-ab-001
  dataset:
    id: rag-golden
    version: "2026-11-20"
    checksum: "sha256:dataset-digest"
  control:
    configId: A
    configChecksum: "sha256:config-a"
  treatment:
    configId: B
    configChecksum: "sha256:config-b"
  shared:
    applicationVersion: "2.8.1"
    generationModelId: "generation-snapshot-17"
    promptVersion: answer-v12
    embeddingModelId: "embedding-snapshot-8"
    indexSnapshot: kb-index-2026-11-20
    judgeModelId: "judge-snapshot-4"
    rubricVersion: rag-rubric-v4
    scoringVersion: quality-gate-v2
    priceScheduleVersion: provider-price-2026-11
  runtime:
    jdk: "21"
    region: staging-a
    concurrency: 5
    retryPolicyVersion: bounded-retry-v2
```

Checksums must be computed from the canonical published artifact. Never use sample strings from examples as real checksums. If the manifest changes after execution, create a new manifest/run instead of mutating history.

## 8. Defining Quality Metrics

Use the same evaluator and rubric for both A and B. The lab can evaluate:

- **Relevance:** does the answer properly address the question?
- **Groundedness/fact checking:** are assertions supported by the retrieved context?
- **Citation correctness:** do cited sources actually contain the evidence?
- **Abstention correctness:** when context is insufficient, does the system refuse/express uncertainty properly?

A sample quality gate:

```text
case_pass =
    relevance_score >= 0.80
    AND groundedness_score >= 0.85
    AND (NOT citation_applicable OR citation_correctness >= 0.80)
```

Thresholds are illustrative; calibrate them using a human-labeled calibration set. If a criterion does not apply to a case, record `NOT_APPLICABLE` per schema instead of assigning a score of 0.

Retain raw criterion scores, verdicts, and scoring version. Do not store only an aggregate score, since you may later need to revise weights or thresholds.

## 9. Verifying the Evaluator Before Running the Full Dataset

Before the main experiment:

1. Select 20–30 human-labeled cases.
2. Run the same evaluator/judge model on fixed answers.
3. Inspect false passes, false failures, and disagreements.
4. Verify rubric v4, judge prompt, and normalization version.
5. Inspect raw evaluator outputs on anomalous cases.
6. Proceed only once the judge is stable enough for the experiment's goal.

If the judge model changes between A and B, differences may stem from judge drift. When the judge is an LLM, identical inputs can still produce differing outputs; pin model/version, temperature, and options where supported by the provider, without assuming strict determinism.

## 10. Designing the Paired Comparison

Each case runs through both A and B. Example:

| Pair Key | Case | Config A | Config B |
| --- | --- | --- | --- |
| pair-001 | rag-001 | result-A-001 | result-B-001 |
| pair-002 | rag-002 | result-A-002 | result-B-002 |
| pair-003 | rag-003 | result-A-003 | result-B-003 |

The advantage is that the same question and corpus act as their own control. Difficulty variation across cases creates far less noise than two separate datasets.

Randomize the A/B execution order per pair so one configuration does not always run first while the provider is less loaded. Store pair key, case ID, config ID, run ID, and execution order.

If generation is nondeterministic, run multiple replicates per pair. Record replicate ID and preserve raw data without collapsing it prematurely.

## 11. Running Baseline and Warm-Up

Procedure:

1. Verify dataset checksum and index snapshot.
2. Start the application, model clients, connection pools, and `VectorStore` client.
3. Run warm-up separately for A and B, excluded from measured results.
4. Inspect a few representative cases to confirm active configuration.
5. Run the paired quality set at fixed concurrency, e.g., 5.
6. Record responses, context references, scores, token usage, and stage timings.
7. Never alter configuration mid-run.
8. Wait for evaluation jobs to complete or explicitly record pending/error states.

Warm-up keeps JIT compilation, connection establishment, and cache cold-starts out of steady-state latency. If cold-start itself is the target measurement, create a dedicated benchmark.

## 12. Measuring Latency at the Right Boundaries

Record separate intervals:

| Metric | Start / End Boundary |
| --- | --- |
| API end-to-end | Request received until response completes |
| Time-to-first-token | Request received until first token arrives |
| Embedding latency | Embedding request sent until response received |
| Vector search latency | Query started until retrieval results return |
| Reranker latency | Candidate list sent until ranking result returns |
| Generation latency | Model request sent until completion |
| Evaluation latency | Judge call started until verdict returns |
| Queue wait | Evaluation job enqueued until worker claims it |
| Result persistence | Write started until commit/readback completes |

Post-hoc evaluation must not be added to API latency if it executes asynchronously. Report evaluation latency and queue wait separately.

Use consistent histogram definitions, units, and sampling. For latency benchmarks, 200 cases suffice for observing trends in a small lab, but p95 carries substantial uncertainty; run an additional load workload with at least roughly 1,000 observations per configuration if more reliable p95 estimates are needed.

## 13. Measuring Cost by Component

Cost per case should be broken down:

```text
serving_cost =
    embedding_cost
    + reranker_cost
    + generation_input_cost
    + generation_output_cost
    + tool_cost

evaluation_cost =
    judge_input_cost
    + judge_output_cost
    + evaluator_retry_cost

total_pipeline_cost = serving_cost + evaluation_cost
```

If `VectorStore` or the reranker carries fixed infrastructure cost, allocate it using a published rule (e.g., cost per query or cost per 1,000 queries). Never mix post-hoc evaluation cost into serving cost without making it explicit.

Store:
- input/output tokens per model;
- embedding tokens or request count;
- reranker request count/candidates;
- judge tokens and retries;
- price schedule version, currency, and timestamp;
- estimated cost and observed spend if provider invoices/usage are available.

Provider prices can change; retain the price schedule version to recompute normalized costs.

## 14. Separating Quality, Latency, and Cost in the Result Schema

Each per-case result should preserve:

```json
{
  "runId": "run-a-2026-11-27",
  "pairKey": "pair-017",
  "caseId": "rag-017",
  "configId": "B",
  "answerId": "answer-901",
  "requestId": "req-abc",
  "traceId": "4bf92f3577b34da6a3ce929d0e0e4736",
  "versions": {
    "retrieval": "retrieval-bundle-v2",
    "prompt": "answer-v12",
    "generationModel": "generation-snapshot-17",
    "judgeModel": "judge-snapshot-4",
    "rubric": "rag-rubric-v4"
  },
  "quality": {
    "relevance": 0.91,
    "groundedness": 0.88,
    "citationCorrectness": 0.90,
    "verdict": "PASS"
  },
  "latencyMs": {
    "retrieval": 180,
    "reranker": 65,
    "generation": 1240,
    "endToEnd": 1510
  },
  "usage": {
    "inputTokens": 1800,
    "outputTokens": 260,
    "judgeInputTokens": 700,
    "judgeOutputTokens": 90
  },
  "cost": {
    "serving": 0.019,
    "evaluation": 0.003,
    "currency": "USD",
    "priceScheduleVersion": "provider-price-2026-11"
  },
  "status": "COMPLETED"
}
```

This is an illustrative payload. `traceId` can be null if tracing is disabled or the trace was not retained; the business result still needs run/case/config references. Never use `traceId` or `requestId` as metric labels.

## 15. Storing Run and Case Results

Reference SQL schema:

```sql
CREATE TABLE experiment_run (
    run_id UUID PRIMARY KEY,
    experiment_id VARCHAR(128) NOT NULL,
    config_id VARCHAR(32) NOT NULL,
    config_checksum VARCHAR(96) NOT NULL,
    dataset_version VARCHAR(128) NOT NULL,
    dataset_checksum VARCHAR(96) NOT NULL,
    model_id VARCHAR(128) NOT NULL,
    prompt_version VARCHAR(64) NOT NULL,
    rubric_version VARCHAR(64) NOT NULL,
    judge_model_id VARCHAR(128) NOT NULL,
    price_schedule_version VARCHAR(64) NOT NULL,
    status VARCHAR(32) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL,
    completed_at TIMESTAMPTZ
);

CREATE TABLE experiment_case_result (
    run_id UUID NOT NULL REFERENCES experiment_run(run_id),
    case_id VARCHAR(128) NOT NULL,
    pair_key VARCHAR(128) NOT NULL,
    result_status VARCHAR(32) NOT NULL,
    relevance_score NUMERIC(8, 5),
    groundedness_score NUMERIC(8, 5),
    citation_score NUMERIC(8, 5),
    passed BOOLEAN,
    api_latency_ms BIGINT,
    retrieval_latency_ms BIGINT,
    reranker_latency_ms BIGINT,
    generation_latency_ms BIGINT,
    input_tokens BIGINT,
    output_tokens BIGINT,
    serving_cost NUMERIC(18, 8),
    evaluation_cost NUMERIC(18, 8),
    trace_id VARCHAR(32),
    PRIMARY KEY (run_id, case_id)
);
```

This is a simplified schema for the lab. Production requires storing evaluator errors, retry attempts, context artifact references, answer ID, currency, scoring version, tenant scope, and audit fields. Keep results immutable; re-runs create a new run.

## 16. Running Both Configurations on the Same Schedule

A sound execution sequence:

1. Warm up A and B.
2. Randomize pair order using a recorded seed.
3. For each case, run A and B in the selected order.
4. Persist output and usage immediately after each response.
5. Enqueue evaluation jobs using the same judge/rubric.
6. Wait for both results or timeout/deadline.
7. Reconcile missing/error jobs before computing aggregates.
8. Run an additional dedicated latency load test for A and B at identical arrival rate/concurrency.

Avoid running A in the morning and B during an afternoon provider congestion peak whenever possible. If runs must be separated in time, interleave them and log provider status/region/quota for analysis.

## 17. Computing Quality Metrics and Paired Delta

Suppose 196 pairs yield valid verdicts for both A and B. Within this paired set:

- Config A has 158 PASS cases.
- Config B has 172 PASS cases.
- 12 cases PASS on A yet FAIL on B.
- 26 cases FAIL on A yet PASS on B.

Pass rate:

```text
pass_rate_A = 158 / 196 = 80.61%
pass_rate_B = 172 / 196 = 87.76%

paired_pass_delta = 87.76% - 80.61%
                  = +7.14 percentage points
```

Also report coverage and errors outside the paired subset. For instance, if the dataset has 200 cases, A completes 198, and B completes 197, coverages are 99% and 98.5% respectively. 196 is the number of valid pairs for paired quality comparison; the remaining 2/3 cases must never be silently counted as FAIL or PASS.

For continuous scores, compute the per-pair delta:

```text
paired_delta_i = score_B_i - score_A_i
mean_delta = mean(paired_delta_i)
```

Use bootstrapping over pair keys to estimate confidence intervals. For paired pass/fail data, consider McNemar's test when assumptions and sample sizes fit. Report effect sizes and intervals, not just p-values.

## 18. Reading Latency and Cost Trade-Offs

Hypothetical numerical example:

| Metric | Config A | Config B | Delta |
| --- | ---: | ---: | ---: |
| API p50 | 1.10 s | 1.25 s | +13.6% |
| API p95 | 2.40 s | 2.70 s | +12.5% |
| Time-to-first-token p95 | 0.62 s | 0.70 s | +12.9% |
| Serving cost/case | $0.015 | $0.019 | +26.7% |
| Evaluation cost/case | $0.003 | $0.003 | 0% |
| Total pipeline cost/case | $0.018 | $0.022 | +22.2% |

Config B improves pass rate on the paired subset by +7.14 percentage points, while latency and cost also rise. These figures only illustrate trade-off analysis, not real benchmark outcomes.

Compute both absolute delta and relative delta. If B achieves better quality yet exceeds cost budget, consider testing an intermediate configuration like top-k 8 or reranking only queries with low retrieval confidence.

## 19. Do Not Let Evaluator Errors Corrupt the Denominator

Separate job execution status from quality verdict:

| Job Status | Verdict | Meaning |
| --- | --- | --- |
| COMPLETED | PASS | Graded and passed |
| COMPLETED | FAIL | Graded and failed |
| FAILED | null | Could not grade due to error |
| RETRY_WAIT | null | Waiting for retry |
| UNKNOWN | null | Outcome undetermined |
| SKIPPED | null | Skipped per policy |

Compute pass rate only over valid verdicts:

```text
pass_rate = PASS / (PASS + FAIL)
coverage = (PASS + FAIL) / eligible_cases
error_rate = FAILED / eligible_cases
```

Report all three. If B has a higher pass rate yet much lower coverage, you cannot conclude B is better from pass rate alone.

## 20. Analyzing by Category and Failure Mode

Aggregates can hide a subgroup of cases where quality drops. Slice results by:

- language;
- case category/difficulty;
- answerability (sufficient vs. insufficient evidence);
- source count;
- context length;
- citation requirement;
- model/provider;
- retrieval hit count;
- reranker score band.

For example, Config B might improve multi-document synthesis questions while increasing false positives on insufficient-evidence cases. That is why challenge sets and abstention metrics are essential.

Do not split into so many tiny subgroups that sample sizes lose statistical meaning. Report sample counts and confidence intervals for every key subgroup.

## 21. Dashboards and Comparison Queries

Appropriate dimensions are typically experiment ID, config ID, evaluator, rubric version, model profile, and outcome. Never attach case ID, request ID, or trace ID as metric labels.

Example application-defined metric query:

```promql
sum by (config_id) (
  rate(app_ai_evaluation_cases_passed_total[15m])
)
/
clamp_min(
  sum by (config_id) (
    rate(app_ai_evaluation_cases_completed_total[15m])
  ),
  1
)
```

P95 latency by config:

```promql
histogram_quantile(
  0.95,
  sum by (le, config_id) (
    rate(app_ai_request_duration_seconds_bucket[5m])
  )
)
```

Cost/case should be computed from usage/cost records or appropriately designed histograms/sums. Never compute it by adding arbitrary label values or putting individual request IDs into series.

Dashboards must display paired sample count, coverage, pass rate, score delta, p95, cost/case, retry/error rates, and the version manifest.

## 22. Upgrade Decision Gate

Define thresholds before running. Illustrative policy example:

| Condition | Example Threshold |
| --- | --- |
| Quality paired pass delta | At least +3 percentage points |
| Groundedness | Drop no more than 0.01 |
| API p95 regression | No more than +15% |
| Total cost/case | Increase no more than +25% |
| Evaluation coverage | At least 98% |
| Critical false pass | Zero increase |
| Data integrity | Zero unexplained duplicate/missing results |

In the example above, Config B shows a quality delta of +7.14 pp, API p95 +12.5%, total cost +22.2%, and coverage B 98.5%, satisfying the illustrative guardrails. However, only `ACCEPT` when confidence intervals/uncertainty are acceptable, no critical subgroup regresses, and judge calibration holds.

If quality improves yet exceeds cost/latency budget, choose `REJECT` or `NEEDS_TUNING`. If sample size is small or evaluator coverage is low, choose `INCONCLUSIVE`.

Thresholds in this lab are not universal standards. Product owners must choose them according to SLOs, budgets, and business risk levels.

## 23. Runbook for Anomalous Results

- **Sudden quality jump:** check dataset checksum, rubric/judge version, expected-fact leakage, and scoring code.
- **Sharp latency rise in B:** break down vector search, reranker, and generation; check candidate count and concurrency.
- **Unexpected cost spike in B:** reconcile reranker requests, token usage, retries, and price schedule.
- **Low coverage:** inspect queue wait, judge 429/timeouts, result store, and deadlines.
- **Missing traces:** check sampling/exporter, but do not automatically mark results missing a trace as evaluation failures.
- **A/B case mismatch:** verify pair keys, dataset filtering, and run manifests.
- **Model drift:** verify provider model ID/alias, deployment revision, and execution timestamp.

Never edit raw results after spotting an anomaly. Log an incident or trigger a fresh re-run with a new manifest; preserve history to explain decisions.

## 24. Result Report Template

```yaml
experimentReport:
  experimentId: rag-retrieval-ab-001
  datasetVersion: "2026-11-20"
  eligibleCases: 200
  pairedValidCases: 196

  configA:
    candidateTopK: 4
    rerankerEnabled: false
    completed: 198
    pairedPassCount: 158
    pairedPassRate: 0.8061
    apiP95Ms: 2400
    servingCostPerCaseUsd: 0.015
    totalCostPerCaseUsd: 0.018

  configB:
    candidateTopK: 12
    rerankerEnabled: true
    rerankerProfile: reranker-stable-v2
    completed: 197
    pairedPassCount: 172
    pairedPassRate: 0.8776
    apiP95Ms: 2700
    servingCostPerCaseUsd: 0.019
    totalCostPerCaseUsd: 0.022

  comparison:
    pairedPassDeltaPercentagePoints: 7.14
    apiP95RegressionPercent: 12.5
    totalCostRegressionPercent: 22.2
    decision: ACCEPT_PENDING_REVIEW
    limitations:
      - "Illustrative values; replace with measured results"
      - "Confirm confidence interval and subgroup guardrails"
```

Real reports also need confidence intervals, judge calibration, failure counts, price schedule, runtime version, config checksums, and access-controlled links to artifacts/traces. `ACCEPT_PENDING_REVIEW` is an example internal workflow status; standardize a consistent decision vocabulary across your application.

## 25. Cleanup and Preserving History

After the lab:

1. Wait for evaluation jobs to finish or record pending/error states.
2. Reconcile run/case results against the dataset eligible count.
3. Confirm A and B used the right manifests and checksums.
4. Disable load generators and test-only feature flags.
5. Clean up test resources by namespace; never delete the golden dataset or immutable results.
6. Retain run manifests, raw scores, cost/latency records, and the report.
7. Document provider/model identity limitations if snapshots could not be pinned.
8. Save the decision and reviewer identity.
9. Never overwrite old runs when testing a different top-k or reranker; create a new experiment/run.

## 26. Extended Exercises

1. **Isolation:** vary only top-k while keeping the reranker disabled. Design an experiment to separate top-k impact from reranker impact.
2. **Prompt comparison:** compare prompt v12 vs. v13 on identical answers/context to eliminate retrieval confounding.
3. **Model comparison:** the provider model ID is only a mutable alias. Which metadata must be stored to interpret results?
4. **Paired data:** 20 cases pass in A / fail in B, and 35 cases fail in A / pass in B. Compute paired pass delta and name the appropriate statistical test.
5. **Missing results:** A has 200 verdicts, B has 180 verdicts. How should coverage be reported?
6. **Latency:** B shows a 20% p95 increase while time-to-first-token stays flat. Which stage should you investigate?
7. **Cost:** the reranker adds cost yet reduces generation output tokens. Compute total pipeline cost.
8. **Judge drift:** the judge model is upgraded mid-experiment. Design a bridge evaluation.
9. **Subgroup:** B improves Vietnamese yet degrades English. How should you decide the rollout?
10. **Decision gate:** quality rises 5 pp, latency rises 30%, cost drops 10%. Make a decision against SLOs.
11. **Statistical uncertainty:** bootstrap paired differences and report a confidence interval.
12. **Streaming:** compare time-to-first-token, inter-token latency, and full duration.
13. **Tracing:** link run/case/result to traces without introducing high metric cardinality.
14. **Cost normalization:** recalculate normalized costs when the price schedule changes.
15. **Reproducibility:** write a checklist enabling another team to re-run the experiment three months later.

## References

- [Spring AI – Evaluation Testing](https://docs.spring.io/spring-ai/reference/api/testing.html): `Evaluator`, `EvaluationRequest`, `EvaluationResponse`, `RelevancyEvaluator`, and `FactCheckingEvaluator`.
- [Spring AI – Chat Client](https://docs.spring.io/spring-ai/reference/api/chatclient.html): `ChatClient` and model integration.
- [Spring AI – Vector Stores](https://docs.spring.io/spring-ai/reference/api/vectordbs.html): `VectorStore` abstraction and retrieval.
- [Spring AI – Observability](https://docs.spring.io/spring-ai/reference/observability/index.html): model observations, metrics, and traces.
- [Micrometer – Histograms and Percentiles](https://docs.micrometer.io/micrometer/reference/concepts/histogram-quantiles.html): latency histograms and percentile aggregation.
- [Prometheus – Histograms](https://prometheus.io/docs/practices/histograms/): histogram queries and percentiles.
- [NIST/SEMATECH – Statistical Methods](https://www.itl.nist.gov/div898/handbook/): experiment design, uncertainty, and data analysis.

> **Implementation Note:** YAML configs, metric names, SQL schemas, and reports in this lesson are application-defined examples, not default Spring AI configurations. Concrete APIs depend on your provider, `VectorStore`, reranker, and Spring AI/Spring Boot versions. Pin versions, verify dataset/checksums, check judge calibration, and run in local/staging environments. Numerical values in the examples are hypothetical to illustrate calculations, not benchmark results from a live system.
