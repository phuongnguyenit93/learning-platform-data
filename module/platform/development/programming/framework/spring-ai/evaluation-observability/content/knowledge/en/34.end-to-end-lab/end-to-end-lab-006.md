# Building Evaluation Reports Together with Operational Dashboards

A Spring AI application can score high on a test dataset yet suffer timeouts, rising costs, or tool failures when serving real users. Conversely, a system can respond quickly and reliably while giving ungrounded answers or failing to address the question. Therefore, the engineering team needs to see AI quality and operational health in the same picture.

This lab builds an end-to-end workflow for a policy Q&A assistant using Spring AI and RAG. The workflow collects evaluator results from a versioned dataset, aggregates production metrics, surfaces data on dashboards, and generates a comparison report between two release versions. The examples use illustrative metric names and schemas; map them to your project's actual storage system, evaluators, and Spring AI version.

After this lab, you will be able to:

- Design shared metadata to link evaluation runs, prompt/model/index versions, and releases.
- Compute quality metrics from a dataset rather than looking only at a single aggregate score.
- Combine offline evaluation results with production metrics and traces.
- Design dashboards for quality, reliability, latency, tokens, and cost.
- Set alert thresholds and release gate conditions grounded in a baseline.
- Write release reports detailing changes, evidence, risks, and follow-up actions.

## 1. Context and Overall Architecture

Suppose a team is building a customer support policy assistant. The application receives questions, retrieves policy documents, invokes a model, and occasionally calls an order-lookup tool. Every change to prompts, models, embeddings, or indexes can impact quality and cost.

We need to answer two groups of questions:

- **Before release:** does the candidate version answer more accurately than the baseline? Does it degrade relevance, groundedness, or tool success, or increase cost on the test suite?
- **After release:** does live traffic show rising errors, latency, or cost? Do evaluator results on production samples indicate quality degradation?

Reference data architecture:

```mermaid
flowchart TD
    A[Versioned evaluation dataset] --> B[Evaluation runner]
    B --> C[Evaluator results]
    C --> D[(Evaluation result store)]
    E[Spring AI application] --> F[Logs / traces / metrics]
    F --> G[(Observability backend)]
    D --> H[Dashboard & report]
    G --> H
    I[Release metadata] --> D
    I --> G
    H --> J[Release gate / operational decision]
```

The evaluation result store retains results per case, per evaluator, and per run. The observability backend holds time series, logs, and traces for live traffic. Dashboards can query both datasources side by side, but must clearly distinguish offline evaluation data from production data. Never combine them into a single blended rate because their sampling methods and data distributions differ.

## 2. Defining Measurement Scope and Versioning

Before building a dashboard, standardize metadata so you know exactly which run produced a score. Every evaluation run needs at minimum:

| Field | Meaning |
|---|---|
| `evaluation_run_id` | Unique ID of the evaluator run |
| `dataset_id`, `dataset_version` | Dataset and version used |
| `application_version` | Application version or commit under test |
| `prompt_id`, `prompt_version` | Prompt/template used |
| `provider`, `model`, `model_deployment` | Actual configured model |
| `embedding_model`, `index_version` | Embedding configuration and retrieval index |
| `evaluator_name`, `evaluator_version` | Evaluator name and version |
| `run_started_at`, `run_completed_at` | Run timestamps |
| `environment`, `release_id` | Target environment and associated release |

A per-case result should also include `case_id`, `category`, `expected_behavior`, `score`, `verdict`, `latency_ms`, token usage, and error code if any. Do not use question text, answer text, `case_id`, `request_id`, or `trace_id` as high-cardinality metric labels. Those values belong in the result store or access-controlled logs.

### 2.1. Distinguishing Versions

Do not use a single `version` field for every component. Prompt, model, dataset, evaluator, and index have independent lifecycles. Example:

```json
{
  "release_id": "support-assistant-2026.11.27-rc2",
  "application_version": "git:8d1f2ab",
  "prompt_id": "policy-answer",
  "prompt_version": "24",
  "provider": "configured-provider",
  "model": "configured-model",
  "model_deployment": "support-chat-prod",
  "dataset_id": "policy-qa-regression",
  "dataset_version": "12",
  "evaluator_version": "3",
  "index_version": "policy-index-2026-11-20"
}
```

This metadata lets the team determine whether a score shift came from the prompt, model, data, evaluator, or index. If the evaluator changes how it grades, do not compare scores across evaluator versions as if the scale stayed constant. Re-run the baseline with the new evaluator or explicitly state the comparison limitation.

## 3. Designing the Dataset and Quality Metrics

The dataset must represent key business scenarios. For a policy assistant, include standard questions, multi-document questions, insufficient-information questions, out-of-scope questions, potentially misleading inputs, and scenarios where tools are unavailable.

A dataset sample can follow this structure:

```json
{
  "case_id": "refund-014",
  "category": "refund-policy",
  "input": {
    "question": "Under what circumstances can a customer request a refund?"
  },
  "expected": {
    "key_facts": [
      "Refund eligibility conditions",
      "Submission deadline",
      "Exceptions"
    ],
    "required_sources": ["refund-policy-v5"],
    "expected_behavior": "answer_with_citations"
  },
  "tags": ["rag", "policy", "multi_fact"]
}
```

Not every case requires a single canonical prose answer. For open-ended questions, you can grade by required facts, permitted sources, expected behavior, and a rubric. Review the dataset to ensure answers or evaluation documents do not leak into prompts in a way that gives away the answers.

### 3.1. Choosing Meaningful Metrics

| Group | Metric | Question Answered |
|---|---|---|
| Answer quality | Correctness / answer accuracy | Does the answer satisfy expected facts or ground truth? |
| Relevance | Relevance | Does the answer address the question's intent? |
| Grounding | Groundedness / faithfulness | Are claims supported by the supplied context? |
| Retrieval | Recall@k, hit@k, context relevance | Do required documents appear in top-k? |
| Tool | Tool success rate, argument validity | Was the tool selected and executed properly? |
| Safety | Policy violation rate, refusal correctness | Does the system comply with policy and refuse when appropriate? |
| Operations | Error rate, p50/p95/p99 latency, TTFT | Is the system reliable and fast enough? |
| Cost | Tokens/request, cost/request | How many resources does each request consume? |

Define metrics before measuring. For example, `groundedness` may be a 0–1 score from a context-based evaluator, whereas `answer_accuracy` may be a pass/fail verdict against a reference answer or rubric. Do not conflate the two metrics. For retrieval, Recall@k can only be computed when the dataset has labeled relevant documents or chunks.

### 3.2. Aggregating Scores Properly

For metrics scored in the 0–1 range, the sample mean can be computed as:

\[
\bar{x} = \frac{1}{N}\sum_{i=1}^{N}x_i
\]

However, averages can mask severe pockets of failure. Reports must also include:

- Sample count `N` and counts of skipped cases or evaluator errors.
- Score distribution: median, p10/p90, or histogram.
- Rubric pass rate.
- Results broken down by category, question type, data source, and RAG/tool path.
- Reviewed representative failure examples free of sensitive data.

When using LLM-as-a-judge, also track judge version, rubric, and consistency. For critical metrics, have humans independently grade a sample and compare against the automated evaluator. An evaluator score is not absolute truth; it is a measurement under the chosen rubric.

## 4. Storing Evaluation Results for Reporting

Run metadata and per-case results can be stored in a relational database. Illustrative schema:

```sql
CREATE TABLE evaluation_run (
    evaluation_run_id VARCHAR(80) PRIMARY KEY,
    release_id VARCHAR(120) NOT NULL,
    dataset_id VARCHAR(120) NOT NULL,
    dataset_version VARCHAR(40) NOT NULL,
    application_version VARCHAR(120) NOT NULL,
    prompt_version VARCHAR(40) NOT NULL,
    model_deployment VARCHAR(120) NOT NULL,
    evaluator_version VARCHAR(40) NOT NULL,
    index_version VARCHAR(120),
    started_at TIMESTAMP NOT NULL,
    completed_at TIMESTAMP,
    status VARCHAR(24) NOT NULL
);

CREATE TABLE evaluation_case_result (
    evaluation_run_id VARCHAR(80) NOT NULL,
    case_id VARCHAR(120) NOT NULL,
    category VARCHAR(80) NOT NULL,
    evaluator_name VARCHAR(80) NOT NULL,
    score DECIMAL(8, 5),
    verdict VARCHAR(24),
    latency_ms BIGINT,
    prompt_tokens INTEGER,
    completion_tokens INTEGER,
    error_code VARCHAR(80),
    PRIMARY KEY (evaluation_run_id, case_id, evaluator_name)
);
```

This schema is a starting model. If a case has multiple retries or multiple scoring attempts, add `attempt_id` or `result_id` and define explicitly how the final result is selected. Never write prompts, responses, or full document texts directly into summary tables unless payload storage is intentional and protected by separate access policies.

### 4.1. Aggregation Queries

Example query for averages, pass rates, and sample counts per evaluator:

```sql
SELECT
    r.evaluation_run_id,
    c.evaluator_name,
    COUNT(*) AS evaluated_cases,
    AVG(c.score) AS average_score,
    PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY c.score) AS median_score,
    SUM(CASE WHEN c.verdict = 'PASS' THEN 1 ELSE 0 END) * 1.0
        / NULLIF(COUNT(*), 0) AS pass_rate,
    AVG(c.latency_ms) AS average_latency_ms,
    AVG(COALESCE(c.prompt_tokens, 0) + COALESCE(c.completion_tokens, 0)) AS average_tokens
FROM evaluation_run r
JOIN evaluation_case_result c
  ON c.evaluation_run_id = r.evaluation_run_id
WHERE r.evaluation_run_id = :evaluationRunId
  AND r.status = 'COMPLETED'
GROUP BY r.evaluation_run_id, c.evaluator_name;
```

`PERCENTILE_CONT` syntax varies across database engines; substitute the matching percentile function. For production data, filter by time range and release version; never mix in-progress or failed runs into completed results.

If multiple evaluators use different scales, aggregate each evaluator separately. Create a composite score only after defining normalization, weights, and missing-score handling. Always display the components of a composite score so readers understand how it was constructed.

## 5. Collecting Operational Metrics from Spring AI Applications

Offline evaluation shows whether a version passes the test suite. Production metrics show how the application behaves under live traffic. With Spring Boot, Micrometer provides APIs to record `Counter`, `Timer`, `Gauge`, and `DistributionSummary`, exporting them through the configured registry.

The example below records request counts and latency with Micrometer. Tags are restricted to bounded values such as model, operation, and status:

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.stereotype.Component;

@Component
public class AiRequestMetrics {

    private final MeterRegistry registry;

    public AiRequestMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    public Timer.Sample start() {
        return Timer.start(registry);
    }

    public void completed(
            Timer.Sample sample,
            String model,
            String status) {

        registry.counter(
                "spring.ai.requests",
                "model", model,
                "operation", "chat",
                "status", status
        ).increment();

        sample.stop(registry.timer(
                "spring.ai.request.duration",
                "model", model,
                "operation", "chat",
                "status", status
        ));
    }

    public void recordTokens(String model, long totalTokens) {
        registry.summary(
                "spring.ai.tokens.per.request",
                "model", model
        ).record(totalTokens);
    }
}
```

At the request handler, call `start()` at entry and `completed()` on exit paths, ensuring both successes and failures are recorded with the proper `status`. Token usage should come from provider metadata when available. If the provider omits usage, never guess token counts and record them as exact measurements.

The example illustrates the Micrometer API; metric names are normalized by the backend registry. In production, configure histogram/percentile buckets on timers to match your backend and SLOs. If you split metrics by release or prompt version, use only bounded values with deliberate cardinality management. Never add `request_id`, `trace_id`, `conversation_id`, questions, or document IDs as tags.

## 6. Building an Actionable Dashboard

A dashboard should not be just a wall of charts. Each panel should answer a question and point to the next investigation step. You can use Grafana or an equivalent tool to combine metrics datasources, the evaluation database, and the log/trace backend.

### 6.1. Dashboard Layout

An operations and quality dashboard can be organized into six rows:

| Row | Panels | Purpose |
|---|---|---|
| 1. Release context | Release, prompt, model, index, dataset/evaluator version | Identify the exact versions being viewed |
| 2. Quality | Correctness, relevance, groundedness, pass rate, sample count | View AI quality and measurement confidence |
| 3. Retrieval & tools | Recall@k, empty retrieval rate, tool success/failure | Isolate retrieval and action failures |
| 4. Reliability & latency | Request rate, error rate, p50/p95/p99, TTFT | Spot errors and latency regressions |
| 5. Cost & usage | Tokens/request, cost/request, total cost, retries | See resource and cost impact |
| 6. Investigation | Error breakdown, trace links, top regression categories | Drill from aggregate signals to evidence |

At the top of the dashboard, add filters for `environment`, `service`, `release_id`, `model`, and time range. For evaluation data, add `dataset_version` and `evaluator_version`. Filters must reflect each datasource accurately: a production release may not yet have a matching evaluation run, or an offline run may not yet be deployed.

### 6.2. Choosing Chart Types

- **Stat panel:** current values such as error rate, pass rate, p95 latency, and cost/request.
- **Time series:** request rate, latency, token rate, errors, and cost over time.
- **Bar chart:** compare metrics across releases, models, categories, or tools.
- **Heatmap/histogram:** latency or evaluator score distributions.
- **Table:** regressed cases, error buckets, versions, and access-controlled links to evidence.
- **Trace link:** open traces by `trace_id` from logs or exemplars; never render sensitive payloads directly inside panels.

Always display sample counts alongside rates. A 100% pass rate over 5 samples does not carry the same confidence as 100% over 5,000 samples. For rates or mean scores, show confidence intervals or at least warn when sample size is too small.

### 6.3. Example PromQL Queries

The queries below assume metrics are exported with matching names and labels. Actual names may vary by registry and exporter configuration.

Error rate over total requests in 5 minutes:

```promql
sum(rate(spring_ai_requests_total{status="error"}[5m]))
/
clamp_min(sum(rate(spring_ai_requests_total[5m])), 1)
```

Request throughput by model:

```promql
sum by (model) (rate(spring_ai_requests_total[5m]))
```

P95 latency when Timer exports histogram buckets:

```promql
histogram_quantile(
  0.95,
  sum by (le, model) (
    rate(spring_ai_request_duration_seconds_bucket[5m])
  )
)
```

If the Timer does not export histogram buckets, `histogram_quantile` will not return valid results. Enable percentile histograms in Micrometer/registry and verify `_bucket` series actually exist. Never substitute average latency for p95 when detecting slow tails.

## 7. Setting Alert Thresholds and Release Gates

Dashboards help humans observe; alerts notify when action is needed. Thresholds should reflect baselines, SLOs, and business impact. An illustrative set of thresholds:

| Metric | Example Condition | Action |
|---|---|---|
| Error rate | Exceeds 2% over 10 minutes with sufficient requests | Inspect provider, tools, dependencies, and error traces |
| p95 latency | Exceeds agreed SLO over 10 minutes | Inspect model deployment, retrieval, retries, and queues |
| Tool success rate | Drops more than 5 percentage points vs. baseline | Inspect tool schemas, timeouts, and dependencies |
| Groundedness | Drops more than 0.05 on same dataset/evaluator and sufficient sample size | Block release or require review of regressed cases |
| Correctness pass rate | Any critical case fails or drops past threshold | Review data, prompt, model, and rubric |
| Cost/request | Rises more than 20% vs. baseline without approved reason | Inspect tokens, retries, context size, and model routing |

These are illustrative thresholds and must be calibrated per product. Avoid alerting on a single sample or a ratio with a tiny denominator. Use minimum sample counts, time windows, and severity tiers to reduce false alarms.

### 7.1. Pre-Deployment Release Gates

A pipeline can block a release if any of the following occurs:

1. A critical test case fails, such as giving wrong advice on a high-risk policy.
2. Correctness or groundedness drops past threshold vs. baseline on the same dataset and evaluator version.
3. Tool success or retrieval recall drops significantly.
4. p95 latency or cost/request exceeds the approved budget.
5. Evaluator errors, dataset errors, or missing samples undermine result reliability.

Do not check only the overall mean score. A release can improve many routine questions while breaking a critical scenario group. Define critical categories and impact-weighted regression thresholds. Whenever the evaluator or dataset changes, record it as a measurement change and re-run the baseline appropriately.

## 8. Comparing Baseline and Candidate

Suppose current release `R1` and candidate `R2` are evaluated on the same dataset version 12 and evaluator version 3. The table below uses simulated numbers to illustrate how to interpret results:

| Metric | R1 Baseline | R2 Candidate | Change |
|---|---:|---:|---:|
| Correctness pass rate | 0.91 | 0.94 | +3 percentage points |
| Relevance mean | 0.92 | 0.93 | +0.01 |
| Groundedness mean | 0.95 | 0.89 | -0.06 |
| Tool success rate | 0.98 | 0.98 | Unchanged |
| p95 latency | 1,450 ms | 1,720 ms | +18.6% |
| Average tokens/request | 1,180 | 1,430 | +21.2% |

`R2` improves correctness, yet groundedness drops sharply while latency and token consumption rise. This requires investigation: the candidate may be guessing right answers by chance or adding claims unsupported by context; the new prompt may be longer or the model may be taking extra turns. Do not conclude `R2` is better based solely on correctness.

For meaningful comparisons:

- Use the same dataset version, evaluator version, sampling strategy, and run conditions wherever possible.
- Keep model/deployment, prompt, embedding, and index metadata explicit.
- Compare by category and critical cases, not just aggregate metrics.
- Report sample size, missing results, evaluator errors, and score distributions.
- When results sit close to thresholds, use bootstrapping or appropriate statistical methods to estimate uncertainty.
- Re-check a regression sample with human reviewers when LLM-as-a-judge may be biased.

For live traffic, compare windows with matching traffic conditions and segments. Never compare a peak day to a quiet day while ignoring shifts in request volume, question types, or tenant mix.

## 9. Writing an Evaluation Report for a Release

Dashboards suit continuous monitoring. A release report captures point-in-time results so reviewers can read independently and make a go/no-go decision. A concise, evidence-backed report should include:

1. **Release details:** release ID, commit, prompt/model/index versions, environment, and evaluation timestamp.
2. **Evaluation scope:** dataset ID/version, sample count, categories, evaluator/rubric version, and data limitations.
3. **Quality results:** correctness, relevance, groundedness, retrieval, tools, and critical cases.
4. **Operational results:** error rate, p50/p95/p99 latency, TTFT, token usage, retries, and cost/request.
5. **Baseline comparison:** absolute delta, relative delta, sample size, and regressed cohorts.
6. **Analysis:** evidence-backed root causes, plus access-controlled trace or case references.
7. **Decision:** pass, conditional pass, or block; approver and remaining conditions.
8. **Post-release monitoring:** dashboard, alerts, canary window, and rollback criteria.

### 9.1. Release Report Template

```markdown
# Evaluation & Operations Report — <release_id>

## Release context
- Application version:
- Prompt version:
- Model/deployment:
- Embedding/index version:
- Dataset/evaluator version:
- Evaluation window:

## Evaluation coverage
- Total cases:
- Passed / failed / skipped:
- Critical categories:
- Known limitations:

## Quality results
- Correctness pass rate:
- Relevance:
- Groundedness:
- Retrieval Recall@k:
- Tool success rate:
- Critical regressions:

## Production readiness
- Error rate:
- p95 latency / TTFT:
- Tokens and cost per request:
- Retry / fallback rate:
- SLO status:

## Baseline comparison
- Improvements:
- Regressions:
- Sample size and uncertainty:

## Decision
- Status: PASS / CONDITIONAL PASS / BLOCK
- Rationale:
- Required actions and owners:
- Canary / rollback criteria:
```

Never let a report consist solely of dashboard screenshots. Record key values, time windows, filters, and datasource versions so readers understand how the numbers were produced. Links to dashboards or traces are supporting references; the report must explain its conclusions on its own.

## 10. Lab Workflow from Data to Release Decision

Execute the following steps sequentially in a test environment:

### Step 1: Prepare a Versioned Dataset

- Create dataset `policy-qa-regression` with defined categories.
- Assign stable `case_id` values and expected behaviors to each sample.
- Record data sources and human reviewers.
- Bump the version whenever cases or expected facts change.

### Step 2: Run Baseline and Candidate

- Select a current release as the baseline.
- Run the exact same dataset, evaluators, and model settings for the candidate.
- Store run metadata and per-case results.
- Mark evaluator errors, timeouts, and skipped cases separately.

### Step 3: Compute Aggregate Results

- Compute pass rate, mean, median, and score distributions.
- Group by category, evaluator, and critical tag.
- Compute retrieval/tool metrics if the dataset has matching labels.
- Build a baseline/candidate comparison table without omitting sample counts.

### Step 4: Enable Application Observability

- Record request counters, durations, token usage, and statuses.
- Enable tracing for models, retrieval, and tool calls per configuration.
- Correlate logs and traces via correlation IDs.
- Verify redaction and avoid using request IDs as metric labels.

### Step 5: Build the Dashboard

- Add the release context row and version filters.
- Add quality panels querying the evaluation result store.
- Add reliability, latency, and cost panels querying the metrics backend.
- Add regression tables and access-controlled trace links.
- Verify each panel against a run with known outcomes.

### Step 6: Configure Alerts and Release Gates

- Define SLOs for latency and error rate.
- Define quality thresholds per dataset/evaluator version.
- Add minimum sample counts and critical-failure conditions.
- Test alerts using synthetic data or a staging environment.

### Step 7: Write the Report and Decide

- Summarize improvements, regressions, and measurement limits.
- Record a pass, conditional pass, or block decision.
- Assign owners and deadlines for remaining action items.
- Define the canary rollout, dashboard monitoring, and rollback plan.

## 11. Investigating When Dashboards Show Degradation

Dashboards show where to look; traces, events, and evaluation cases provide the evidence to find root causes. Use this troubleshooting guide:

| Symptom | Check First | Evidence to Inspect |
|---|---|---|
| Groundedness drops, relevance stable | Context retrieval, index, and prompt template | Regressed cases, chunk ID, rank/score, prompt version |
| Correctness drops in one category | Dataset facts, source documents, and rubric | Expected facts, source version, evaluator output |
| p95 rises while tokens stay flat | Provider latency, queues, retrieval, and network | Trace span durations and retries |
| Tokens/request increase | Context size, prompt template, tool loop | Usage metadata, message count, model call count |
| Tool success drops | Tool schema, timeouts, dependencies | Tool call ID, error code, spans, and deployment |
| Offline eval looks good yet production degrades | Dataset coverage and traffic distribution | Production samples, category mix, release metadata |
| Metric spikes right after deploy | Instrumentation, duplicate events, or retries | Event count, code version, traces, and scrape behavior |

During investigations, keep `evaluation_run_id`, `case_id`, or `trace_id` to look up details in the corresponding system. Open raw payloads only when metadata is insufficient and the investigator is authorized. Document root cause, blast radius, and remediation in the incident report; never paste raw conversations or sensitive data into dashboards.

## 12. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Blending offline scores and production metrics into one score | Loses meaning due to different distributions and sampling | Show both sources side by side with explicit source and window |
| Showing only average scores | Hides failing subgroups and outliers | Add distributions, categories, pass rates, and critical cases |
| Omitting dataset/evaluator versions | Cannot reproduce or compare results | Attach versions to every evaluation run |
| Using trace/request IDs as metric labels | Cardinality explodes | Keep IDs in logs/traces; metrics use bounded tags |
| Alerting on tiny sample sizes | Noisy alerts and ungrounded decisions | Add minimum sample counts and stabilization windows |
| Comparing models when index or dataset also changed | Cannot isolate cause of change | Record every version and run isolated experiments |
| Relying solely on an LLM judge | Can amplify judge bias or rubric flaws | Calibrate with human review and test the evaluator |
| Dashboard lacks filters/time range labels | Readers misinterpret numbers | Display filters, datasources, time windows, and release context |

## 13. Extended Practice Exercise

Use a dataset of at least 50 cases and create two evaluation runs for two prompt versions. Then simulate a release where correctness rises while groundedness drops and p95 latency increases.

Required deliverables:

1. A metadata table for the two evaluation runs.
2. An aggregate table by evaluator and category, including sample counts.
3. A dashboard containing quality, retrieval/tool, reliability, latency, and cost panels.
4. At least two alerts with minimum sample or time-window conditions.
5. A release report with baseline comparison, regressions, measurement limitations, and decision.
6. An investigation guide for at least one regression linking to reference cases or traces.

**Completion criteria:** a reviewer can identify which release was evaluated, which dataset/evaluator versions were used, where quality changed, whether production meets SLOs, how costs shifted, and why the team made its release decision. Every conclusion must trace back to an aggregate metric, evaluation case, or observability signal.

## 14. Operational Dashboard Readiness Checklist

- [ ] Evaluation runs store release, dataset, evaluator, prompt, model, and index versions.
- [ ] Per-case results record verdict, score, and error/skipped states.
- [ ] Metrics have clear definitions, scales, sources, and aggregation rules.
- [ ] Offline evaluation and production observability are clearly separated on dashboards.
- [ ] Dashboards display sample counts, time ranges, release context, and active filters.
- [ ] Quality panels include distributions and category breakdowns.
- [ ] Reliability panels include error rate, latency percentiles, and SLO status.
- [ ] Cost panels include token usage, retries, and cost/request when pricing data exists.
- [ ] Alerts specify thresholds, windows, minimum sample counts, and on-call owners.
- [ ] Release gates cover critical cases and per-category regressions.
- [ ] Trace/evidence links are access-controlled; raw payloads do not appear on dashboards.
- [ ] Release reports document baseline, measurement limitations, decision, and rollback criteria.

When evaluation reports and operational dashboards share common version metadata, the engineering team can connect test outcomes to live production behavior. Reports show whether a candidate meets quality criteria; dashboards show how the system continues performing after release. Together, these two sources of evidence drive release decisions, regression investigations, and improvement priorities backed by traceable data.
