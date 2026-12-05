# Registering Quality Metrics with Custom Instrumentation When Needed

Spring AI and the Micrometer ecosystem provide observability into models, `ChatClient`, tools, and data components. Signals such as request count, latency, token usage, and technical errors show how the pipeline operates. Yet a request that succeeds technically does not guarantee it answered the question accurately, retrieved the right sources, or called the right tool. To measure those attributes, an application often needs **custom quality instrumentation** tied to the product's own evaluation results.

Custom instrumentation must start from a clear measurement contract: which unit the metric counts, who produces the verdict, what range a score spans, which states must not count as results, and along which dimensions data is aggregated. Without defining those points, a dashboard can report high relevance even when many cases went ungraded, or report low tool accuracy merely because an evaluator timed out.

This lesson belongs to the **Metric Design** chapter of the **SPRING_AI_EVALUATION_OBSERVABILITY** module. The module evaluates Spring AI application quality using datasets, relevance and fact-checking criteria, and RAG or tool-calling tests; while measuring metrics, traces, cost, and latency to pinpoint regression causes across prompt, model, and pipeline versions.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Determine when built-in operational metrics are insufficient and custom quality instrumentation is needed.
2. Distinguish technical success, task success, quality verdict, and evaluator execution outcome.
3. Design metric contracts for relevance, groundedness, fact checking, retrieval, and tool correctness.
4. Choose Counter, DistributionSummary, Timer, or Gauge according to exact semantics.
5. Register custom meters with Micrometer in a Spring Boot application.
6. Attach a custom `Observation` to an evaluation step without placing IDs or sensitive content into metric labels.
7. Integrate metrics with online evaluators, offline evaluation runners, and regression test results.
8. Write PromQL to compute pass rate, mean score, inconclusive rate, evaluator error rate, and latency.
9. Test metrics using `SimpleMeterRegistry` and validate data contracts.
10. Avoid double counting, high cardinality, and false quality regressions.

## 2. Why Is Custom Quality Instrumentation Needed?

Operational metrics answer questions such as:

- Did the model request complete?
- Did the provider return 429 or time out?
- How long did the tool handler take?
- How many tokens were consumed?
- Is the retrieval dependency failing?

Quality metrics answer different questions:

- Is the answer relevant to the request?
- Are claims supported by retrieved sources?
- Does the answer contradict known facts?
- Did the retriever find relevant documents in top-k?
- Did the model select the right tool and pass valid arguments?
- Did the business task satisfy its postconditions?

A request can return HTTP 200 with a successful model call and low latency yet wrong content. Looking solely at technical metrics leaves the dashboard green.

### 2.1. Example

A user asks for an order status. The model calls the tool successfully, the tool returns status DELIVERED, and the model answers "Your order is out for delivery."

| Layer | Result |
| --- | --- |
| HTTP request | Success |
| Model call | Success |
| Tool execution | Success |
| Business source of truth | Order already delivered |
| Fact checking | Fail: answer contradicts facts |
| Task quality | Fail |

This is why metrics for **verified quality outcome** are needed alongside technical metrics.

### 2.2. When Are Custom Metrics Not Needed?

Do not invent new metrics just because you can. First check existing metrics/observations in your Spring AI, Spring Boot, and Micrometer versions. If a built-in metric already expresses the exact unit and semantics needed, reuse it.

Custom metrics fit when:

- You need verdicts per a product-specific rubric.
- You need to measure fact-checking or relevance outcomes.
- You need to separate tool proposed, dispatched, executed, and business verified.
- You need to measure dataset/evaluation run coverage.
- You need outcome-based metrics that default instrumentation does not provide.

Never duplicate an existing metric under a different name with identical semantics. Two sources counting the same event can cause dashboards to double-count or show irreconcilable numbers.

## 3. Distinguishing Outcome Types

Before creating meters, define all possible outcomes. Never use a single boolean `success` across every layer.

| Concept | Question | Example |
| --- | --- | --- |
| Technical outcome | Did the component execute without technical error? | Provider returned a valid response |
| Task outcome | Did the user complete the task per contract? | Order status was found |
| Quality verdict | Did the output satisfy the rubric? | Groundedness PASS |
| Evaluator outcome | Did the evaluator run and return a conclusion? | Judge timeout |
| Business outcome | Were business postconditions verified? | Refund actually settled |

A successful model attempt does not mean the task succeeded. A tool returning HTTP 200 does not mean the business operation completed. An evaluator timeout does not mean quality FAILED.

### 3.1. Verdict Taxonomy

A minimal verdict set:

- `pass`: evaluator graded and result met the threshold.
- `fail`: evaluator graded and result missed the threshold.
- `inconclusive`: evaluation ran yet lacked evidence or could not conclude.
- `not_applicable`: criterion does not apply to the case.
- `skipped`: case skipped per policy.

Never lump all states into one pass/fail counter. `not_applicable` and `skipped` are not quality failures; `inconclusive` is not PASS.

### 3.2. Evaluator Execution Outcome

Measure evaluator execution status separately:

- `success`: evaluator returned a structured result.
- `timeout`: deadline expired.
- `error`: exception, provider failure, or invalid output.
- `cancelled`: run cancelled upon request.

For example, an evaluator can execute successfully yet return an `inconclusive` verdict. That is one successful evaluator execution, yet the case has no quality conclusion. The two dimensions answer two different questions.

## 4. Choose the Unit of Observation Before Choosing the Metric Type

Quality metrics often fail by mixing units:

- Logical task.
- Model turn.
- Tool call.
- Retrieval query.
- Evaluation case.
- Fact-checked claim.
- One criterion on one case.
- One evaluation run.

For instance, an answer has 5 claims and the evaluator grades all 5 claims. Counting 5 verdicts as 5 completed tasks inflates task counts.

### 4.1. Define the Event Contract

An evaluation event should define:

| Field | Meaning | Used in metrics? |
| --- | --- | --- |
| `case_type` | Bounded case category | Yes |
| `criterion` | Bounded criterion such as relevance/groundedness | Yes |
| `verdict` | pass/fail/inconclusive/not_applicable/skipped | Yes |
| `score` | Score value per rubric | Sample in distribution |
| `evaluator_outcome` | success/timeout/error/cancelled | Yes |
| `run_id` | Unique run ID | Trace/store |
| `case_id` | Unique case ID | Evaluation store |
| `claim_id` | Individual claim ID | Evaluation store |
| `rubric_version` | Rubric version | Metadata; tag only when version set is bounded |
| `evidence` | Source spans/doc references | Evaluation store/trace |

The metric contract must specify **exactly when each event is recorded once**. Evaluator retries must never accidentally count a completed case multiple times.

### 4.2. One Case with Multiple Criteria

If one case is graded on relevance, groundedness, and factual correctness, specify:

- Each criterion has its own verdict.
- A case can PASS relevance yet FAIL factual correctness.
- Overall case verdict follows the published rubric.
- Case completion increments only once when the evaluation run finalizes its state.

Never average verdict enums as if they were continuous numbers. If an aggregate score is needed, define an explicit formula and weights.

## 5. Choosing the Right Metric Type

Micrometer provides standard meter types. Choose based on data semantics.

| Meter | Use when | Example |
| --- | --- | --- |
| Counter | Counting cumulative events | Evaluation cases completed, quality FAIL |
| DistributionSummary | Non-duration numeric value distributions | Relevance score, groundedness score, retrieved document count |
| Timer | Measuring execution duration | Evaluator latency, evaluation case duration |
| Gauge | Instantaneous state | In-flight evaluation runs, queue depth |

### 5.1. Counter for Verdicts

Counter fits counting cases finalized with a verdict:

~~~text
app.ai.eval.criterion.completed{case_type="rag",verdict="pass"}
app.ai.eval.criterion.completed{case_type="rag",verdict="fail"}
app.ai.eval.criterion.completed{case_type="rag",verdict="inconclusive"}
~~~

The `criterion.completed` Counter increments once for each final outcome of a case-criterion per contract. If you need overall case completion counts, use a separate meter incremented only once all required criteria are finalized. Never re-increment on dashboard queries or report reads.

### 5.2. `DistributionSummary` for Scores

A relevance score from 0 to 1 is a numeric distribution. `DistributionSummary` keeps count, total, and optional histograms. It supports computing means and grouped distributions.

Do not track only the mean if tail distributions matter. Two versions sharing a 0.85 mean can still carry different quality risks if one has many more scores near 0.

### 5.3. Timer for Evaluator Latency

Timer measures judge/evaluator run duration. Record successes, timeouts, and errors with distinct `outcome` tags so p95 does not reflect only fast successful calls.

If the evaluator runs asynchronously, the timer must span the entire duration per contract: from receiving the case until a final verdict or terminal error state arrives.

### 5.4. Gauge for Backlog

Gauge fits currently running evaluation runs or queue depth at scrape time. Never use a Gauge to count total graded cases; that belongs in a Counter.

## 6. Designing a Metric Catalog for Spring AI Quality

A small metric catalog with clear contracts is far easier to maintain than dozens of overlapping metrics.

| Logical metric | Type | Bounded labels | Meaning |
| --- | --- | --- | --- |
| `app.ai.eval.criterion.completed` | Counter | `case_type`, `criterion`, `verdict` | Final result of one case-criterion |
| `app.ai.eval.score` | DistributionSummary | `case_type`, `criterion` | Distribution of valid scores |
| `app.ai.eval.execution` | Counter | `evaluator`, `outcome` | Evaluator execution outcome |
| `app.ai.eval.duration` | Timer | `evaluator`, `outcome` | Evaluation duration |
| `app.ai.eval.claim.checked` | Counter | `claim_type`, `verdict` | Claims checked |
| `app.ai.rag.retrieval.relevant` | Counter | `case_type` | Relevant documents found in labeled fixtures |
| `app.ai.tool.selection` | Counter | `tool_family`, `selection_outcome` | Tool selection evaluation result |
| `app.ai.eval.run.inflight` | Gauge | None or bounded `run_type` | Currently executing runs |

The names above are **application-defined custom metrics**, not claims that Spring AI exports these meters automatically.

### 6.1. Do Not Start with a Single Composite Quality Score Metric

A single composite score easily masks root causes:

- High relevance yet low factual correctness.
- High groundedness yet wrong tool selection.
- Good retrieval recall yet poor answer synthesis.
- High PASS rate yet low coverage.

Measure individual criteria first. If the product needs an overall score, define it in evaluation reports with an explicit rubric/version before considering a composite metric.

### 6.2. Pick Operationally Useful Labels

Commonly useful labels:

- `case_type`: `rag`, `tool`, `multi_turn`, `no_tool`, `other`.
- `criterion`: `relevance`, `groundedness`, `fact_check`, `tool_selection`, `other`.
- `verdict`: `pass`, `fail`, `inconclusive`, `not_applicable`, `skipped`.
- `evaluator`: `rule_based`, `model_judge`, `human`, `other`.
- `evaluator_outcome`: `success`, `timeout`, `error`, `cancelled`.

Add a dimension only when a specific dashboard/alert question needs it. Never use raw prompts, case IDs, run IDs, user IDs, document IDs, or exception messages as metric labels.

## 7. Defining Scores and Thresholds Before Recording Metrics

A score is meaningful only when its rubric, range, and interpretation are known.

Example relevance score:

- Score range: 0.0 to 1.0.
- 0.0: answer is irrelevant per rubric.
- 0.5: partially relevant yet missing key aspects.
- 1.0: fully satisfies relevance requirements.

These levels are illustrative only. A real rubric must document criteria and grading examples so human reviewers, rule-based evaluators, and model judges apply it consistently.

### 7.1. Score and Verdict Are Not Necessarily Equivalent

This example assumes the rubric normalizes scores to two decimal places and uses thresholds:

| Score | Verdict |
| --- | --- |
| 0.80–1.00 | PASS |
| 0.00–0.79 | FAIL |
| Insufficient evidence | INCONCLUSIVE |

Never turn INCONCLUSIVE into score 0. Nor assume score 0 is always FAIL if the rubric allows uncomputed scores or non-applicable criteria. For verdict-only criteria, `score` can be null; for scored criteria, callers must ensure `verdict` matches rubric thresholds before recording metrics.

### 7.2. Never Change a Rubric Silently

If the PASS threshold shifts from 0.80 to 0.85, the pass rate can drop even when answers did not change. Dashboards would then compare two different definitions.

Store the rubric version in the evaluation result store. Use `rubric_version` as a metric label only if concurrent values stay bounded and rollout comparison genuinely requires it. For long-term reporting, keep detailed results in the evaluation store and aggregate by batch.

### 7.3. Out-of-Range or Non-Finite Scores

Never record `NaN`, positive infinity, negative infinity, or out-of-range scores into `DistributionSummary`. Validate that the score is finite, lies within the rubric range, and that the evaluator returned a valid schema. If invalid, record evaluator outcome `error`/`invalid_output` and store the raw output in a controlled detail store.

## 8. Registering Custom Meters with Micrometer

In Spring Boot, inject `MeterRegistry` into a dedicated bean to register and update meters. Having a single class as the metric recording point prevents different code paths from inventing divergent names or tags.

### 8.1. The `QualityMetrics` Class

The example below uses Java 17 and Micrometer. Enums enforce bounded tag values; scores are validated before recording.

~~~java
import java.time.Duration;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.DistributionSummary;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.stereotype.Component;

@Component
public final class QualityMetrics {

    public enum CaseType {
        RAG("rag"),
        TOOL("tool"),
        MULTI_TURN("multi_turn"),
        OTHER("other");

        private final String tag;

        CaseType(String tag) {
            this.tag = tag;
        }

        public String tag() {
            return tag;
        }
    }

    public enum Criterion {
        RELEVANCE("relevance"),
        GROUNDEDNESS("groundedness"),
        FACT_CHECK("fact_check"),
        TOOL_SELECTION("tool_selection"),
        OTHER("other");

        private final String tag;

        Criterion(String tag) {
            this.tag = tag;
        }

        public String tag() {
            return tag;
        }
    }

    public enum Verdict {
        PASS("pass"),
        FAIL("fail"),
        INCONCLUSIVE("inconclusive"),
        NOT_APPLICABLE("not_applicable"),
        SKIPPED("skipped");

        private final String tag;

        Verdict(String tag) {
            this.tag = tag;
        }

        public String tag() {
            return tag;
        }
    }

    public enum Evaluator {
        RULE_BASED("rule_based"),
        MODEL_JUDGE("model_judge"),
        HUMAN("human"),
        OTHER("other");

        private final String tag;

        Evaluator(String tag) {
            this.tag = tag;
        }

        public String tag() {
            return tag;
        }
    }

    public enum ExecutionOutcome {
        SUCCESS("success"),
        TIMEOUT("timeout"),
        ERROR("error"),
        CANCELLED("cancelled");

        private final String tag;

        ExecutionOutcome(String tag) {
            this.tag = tag;
        }

        public String tag() {
            return tag;
        }
    }

    private final MeterRegistry registry;

    public QualityMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    public void recordVerdict(
            CaseType caseType,
            Criterion criterion,
            Verdict verdict,
            Double score
    ) {
        if (score != null) {
            if (!Double.isFinite(score) || score < 0.0 || score > 1.0) {
                throw new IllegalArgumentException(
                        "Score must be finite and within [0, 1]");
            }
            if (verdict == Verdict.INCONCLUSIVE
                    || verdict == Verdict.NOT_APPLICABLE
                    || verdict == Verdict.SKIPPED) {
                throw new IllegalArgumentException(
                        "This verdict must not carry a quality score");
            }
        }

        Counter.builder("app.ai.eval.criterion.completed")
                .tag("case_type", caseType.tag())
                .tag("criterion", criterion.tag())
                .tag("verdict", verdict.tag())
                .register(registry)
                .increment();

        if (score != null) {
            DistributionSummary.builder("app.ai.eval.score")
                    .baseUnit("score")
                    .serviceLevelObjectives(
                            0.25, 0.50, 0.70, 0.79, 0.80, 0.90, 1.00)
                    .tag("case_type", caseType.tag())
                    .tag("criterion", criterion.tag())
                    .register(registry)
                    .record(score);
        }
    }

    public void recordExecution(
            Evaluator evaluator,
            ExecutionOutcome outcome,
            Duration duration
    ) {
        if (duration == null || duration.isNegative()) {
            throw new IllegalArgumentException(
                    "Evaluation duration must be non-negative");
        }

        Counter.builder("app.ai.eval.execution")
                .tag("evaluator", evaluator.tag())
                .tag("outcome", outcome.tag())
                .register(registry)
                .increment();

        Timer.builder("app.ai.eval.duration")
                .tag("evaluator", evaluator.tag())
                .tag("outcome", outcome.tag())
                .serviceLevelObjectives(
                        Duration.ofMillis(100),
                        Duration.ofMillis(250),
                        Duration.ofMillis(500),
                        Duration.ofSeconds(1),
                        Duration.ofSeconds(2))
                .register(registry)
                .record(duration);
    }
}
~~~

### 8.2. Why Separate `recordVerdict` and `recordExecution`?

The two methods represent different timings and units:

- `recordExecution` is called once for every completed evaluator execution, including timeouts/errors.
- `recordVerdict` is called once when a criterion receives its final verdict per contract. An evaluator timeout does not produce a quality verdict.

If an evaluator retries three times and succeeds on the third attempt, the execution counter increments three times with the three corresponding outcomes, while the criterion verdict counter increments once when the criterion finalizes.

### 8.3. Never Create Meters from Raw Inputs

Using enums ensures code can only pass defined taxonomy values. When input comes from a model/provider/plugin, map it into the enum first. Never pass tool names, model IDs, prompts, or exception messages straight into tags.

### 8.4. Pre-Register Meters Early or Lazily?

Micrometer meters are normally created when the builder's `register` method runs. The example above creates meters on first method call. If dashboards must show zeros for every criterion/case type from the start, pre-register a small known set of combinations during startup.

Do not pre-register the Cartesian product of many large dimensions. Only initialize series the dashboard genuinely needs; inspect scrape and exporter output to confirm zeros are exported as expected.

## 9. Attaching a Custom `Observation` to an Evaluation Step

Metrics aggregate by group. `Observation` creates an activity scope that links logs/traces and execution timing. When an application already uses Micrometer Observation/Tracing, you can wrap evaluators or quality checks with a custom `Observation`.

### 9.1. Custom `Observation` Example

~~~java
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import org.springframework.stereotype.Component;

@Component
public final class EvaluationObservation {

    private final ObservationRegistry observationRegistry;

    public EvaluationObservation(
            ObservationRegistry observationRegistry
    ) {
        this.observationRegistry = observationRegistry;
    }

    public void observe(
            QualityMetrics.CaseType caseType,
            QualityMetrics.Criterion criterion,
            String runReference,
            Runnable evaluation
    ) {
        // runReference must be an opaque reference, free of PII or prompt text.
        Observation.createNotStarted(
                        "app.ai.evaluation",
                        observationRegistry)
                .lowCardinalityKeyValue(
                        "case_type", caseType.tag())
                .lowCardinalityKeyValue(
                        "criterion", criterion.tag())
                .highCardinalityKeyValue(
                        "evaluation_run_ref", runReference)
                .observe(evaluation);
    }
}
~~~

This demonstrates the Micrometer `Observation` API. The observation starts before the verdict exists; after the evaluator finishes, code records the verdict via `QualityMetrics`. Never put raw prompts, user IDs, or private data into span attributes.

### 9.2. Low-Cardinality vs. High-Cardinality

Low-cardinality values may be turned into metric tags by Observation handlers. Use only bounded values such as `component`, `case_type`, `criterion`, and `outcome`.

High-cardinality values fit trace/span attributes better when allowed by the tracing backend and privacy policy. Never promote run ID, case ID, conversation ID, or trace ID into metric tags. Even when high-cardinality keys do not spawn metric series under standard handlers, that data still needs retention, access controls, and size bounds.

### 9.3. Do Not Duplicate Spring AI Observations

Spring AI already instruments framework operations like `ChatClient`/model/tool depending on version and config. Custom Observations should wrap unmeasured business steps such as evaluation, rubric scoring, or business verification. Avoid creating duplicate spans over the exact same operation just to get a different metric name.

## 10. Integrating with Online and Offline Evaluation

Custom quality metrics can be emitted from two primary flows.

### 10.1. Online Evaluation

Online evaluation inspects a slice of production traffic or high-risk tasks.

Reference flow:

1. Request completes and stores necessary outputs/traces per policy.
2. Select sample or trigger evaluator per rules.
3. Evaluator runs synchronously or asynchronously.
4. Record evaluator execution outcome.
5. If a valid verdict is produced, record the quality metric exactly once.
6. Persist evidence and evaluator metadata to the result store.

You do not need to run a model judge on every request. Sampling controls cost and latency, provided reports disclose sampling rates and selection methods so sampled results are not misread as full traffic.

#### 10.1.1. Recording Execution and Verdict at the Right Points

Synchronous flow example:

~~~java
import java.time.Duration;
import java.util.concurrent.TimeoutException;

long started = System.nanoTime();
QualityMetrics.ExecutionOutcome outcome =
        QualityMetrics.ExecutionOutcome.ERROR;

try {
    EvaluationResult result = evaluator.evaluate(input);

    qualityMetrics.recordVerdict(
            result.caseType(),
            result.criterion(),
            result.verdict(),
            result.score());

    outcome = QualityMetrics.ExecutionOutcome.SUCCESS;
    return result;
} catch (TimeoutException ex) {
    outcome = QualityMetrics.ExecutionOutcome.TIMEOUT;
    throw ex;
} finally {
    qualityMetrics.recordExecution(
            QualityMetrics.Evaluator.MODEL_JUDGE,
            outcome,
            Duration.ofNanos(System.nanoTime() - started));
}
~~~

This is an integration skeleton; `EvaluationResult`, `evaluator`, and `input` belong to the application domain. Other runtime exceptions retain the default `ERROR` outcome. For async evaluators, place the equivalent `finally` logic inside completion/cancellation callbacks rather than immediately after creating a `Future`/`Publisher`.

### 10.2. Offline Evaluation

Offline evaluation runs versioned datasets with fixed fixtures and rubrics:

1. Create an evaluation run with dataset/rubric/model/prompt metadata.
2. Execute each case and collect outputs.
3. Record aggregated metrics by `case_type`/`criterion`/`verdict`.
4. Store run summaries and case-level evidence in the evaluation store.
5. Compare against baselines under identical dataset, rubric, and conditions as closely as possible.

Do not push individual run IDs/case IDs as labels into Prometheus. Use metrics for aggregate trends; use the evaluation store for drill-down.

### 10.3. Do Not Mix Online and Offline in the Same Denominator

Online samples can be skewed by traffic distributions and sampling policies. Offline datasets may balance case types and emphasize edge cases. Merging them into one pass rate hides where changes came from.

Use a bounded label `evaluation_mode=online|offline` if comparison is needed. Define denominators and aggregation windows separately for each mode.

## 11. Choosing Quality Criteria for RAG

RAG has multiple measurement points. Never let a single relevance score represent the whole pipeline.

| Criterion | Evaluation unit | Suggested measurement |
| --- | --- | --- |
| Retrieval precision@k | Query with ground truth | Fraction of top-k retrieved docs that are relevant |
| Retrieval recall@k | Query with gold relevant doc set | Fraction of relevant docs found in top-k |
| MRR | Query | Reciprocal rank of the first relevant result |
| nDCG@k | Query with graded relevance | Ranking order quality |
| Context relevance | Retrieved chunk/query | Judge or human rubric |
| Answer relevance | Answer/case | Whether the answer addresses the question |
| Groundedness | Claim/answer | Whether claims are backed by evidence |
| Faithfulness | Answer/source context | Whether content stays faithful to context |
| Citation correctness | Citation/claim | Whether the citation actually supports the claim |

### 11.1. Compute Retrieval Recall Only with Ground Truth

Recall@k requires knowing the gold set of relevant documents. Without ground truth, you cannot call retrieved document counts "recall." You can record document counts or evaluator relevance proxies, provided they are named accurately.

### 11.2. Do Not Substitute Chunk Count for Quality

Returning 20 chunks is not inherently better than returning 5 chunks. Count is an operational/context-size metric. Relevance, recall, and groundedness are quality metrics requiring rubrics or reference labels.

### 11.3. Specify the Measurement Level

If grading 10 chunks for one query, separate chunk-level relevance samples, query-level retrieval verdicts, and task-level answer verdicts. Otherwise, a query returning more chunks dominates the mean score more than another query.

## 12. Choosing Quality Criteria for Tool Calling

Tool calling also requires multi-step measurement. A model proposing a tool does not mean the tool ran; a tool executing successfully does not mean the business action completed.

### 12.1. Stages to Distinguish

| Stage | Event | Suggested metric |
| --- | --- | --- |
| Tool proposal | Model proposes tool/function | Proposed tool family |
| Tool selection | Does chosen tool match expected action? | Selection verdict |
| Argument validation | Do arguments match schema and policy? | Argument validation outcome |
| Dispatch | Dispatcher permits or denies | Dispatch decision |
| Execution | Handler actually executes | Execution outcome/latency |
| Business verification | Source of truth confirms postconditions | Verified business outcome |

A tool denied by policy is not an execution timeout. A handler returning success while the business operation remains PENDING is not a verified completion.

### 12.2. Tool Selection Accuracy

With a dataset specifying expected tools:

\[
\text{Tool selection accuracy}
=\frac{\text{Cases selecting the right tool}}{\text{Cases expecting a tool}}
\]

Explicitly define cases requiring no tool, cases where multiple tools are valid, and cases where the right tool was chosen with wrong arguments.

### 12.3. Business Verification

For write operations like creating a refund, record verified success only when the source of truth confirms completion per contract. If the tool returns ACCEPTED/PENDING, metrics should reflect `accepted`/`pending` or operation states separately.

If a timeout occurs when the backend might already have received the command, check operation ID/idempotency state before retrying. Do not record a business failure solely because the client missed the response.

## 13. PromQL for Quality Metrics

The Micrometer Prometheus registry typically normalizes meter names into Prometheus metric names and adds meter-type suffixes. The queries below assume the exporter emits the illustrated series; verify actual scrape output before using them.

### 13.1. PASS Rate Over Conclusive Verdicts

~~~promql
sum by (case_type, criterion) (
  rate(app_ai_eval_criterion_completed_total{verdict="pass"}[15m])
)
/
sum by (case_type, criterion) (
  rate(app_ai_eval_criterion_completed_total{verdict=~"pass|fail"}[15m])
)
~~~

The denominator includes only PASS and FAIL—criteria with a binary verdict. Exclude INCONCLUSIVE, NOT_APPLICABLE, and SKIPPED from this denominator. If the denominator is 0 or the query is empty, display N/A/no evaluated criteria.

### 13.2. Inconclusive Rate

~~~promql
sum by (case_type, criterion) (
  rate(app_ai_eval_criterion_completed_total{verdict="inconclusive"}[15m])
)
/
sum by (case_type, criterion) (
  rate(app_ai_eval_criterion_completed_total{
    verdict=~"pass|fail|inconclusive"
  }[15m])
)
~~~

A rising inconclusive rate may point to missing evidence, unclear rubrics, unstable evaluators, or shifting case/criterion mixes. Check evaluator execution errors separately to locate the cause.

### 13.3. Computing Mean Score Properly

`DistributionSummary` exports count and sum. Grouped mean must divide total sum by total count:

~~~promql
sum by (case_type, criterion) (
  rate(app_ai_eval_score_sum[15m])
)
/
sum by (case_type, criterion) (
  rate(app_ai_eval_score_count[15m])
)
~~~

Never average per-instance or per-group means when sample counts differ. Compute the weighted mean via `sum/count`.

### 13.4. Evaluator Execution Error Rate

~~~promql
sum by (evaluator) (
  rate(app_ai_eval_execution_total{outcome=~"timeout|error"}[5m])
)
/
sum by (evaluator) (
  rate(app_ai_eval_execution_total[5m])
)
~~~

This is the rate of evaluator attempts ending in timeout/error. It is not the quality failure rate.

### 13.5. Evaluator Latency p95

When Timer histograms are enabled:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, evaluator, outcome) (
    rate(app_ai_eval_duration_seconds_bucket[5m])
  )
)
~~~

Keep `outcome` to see latency differences across success, timeout, and error. Looking only at success can make percentiles look good while timeouts are dropped from the histogram.

### 13.6. Ratio of Scores Meeting Threshold

If `DistributionSummary` publishes histogram/SLO buckets at boundaries 0.79, 0.80, and 1.00:

~~~promql
sum by (case_type, criterion) (
  rate(app_ai_eval_score_bucket{le="1.0"}[15m])
)
-
sum by (case_type, criterion) (
  rate(app_ai_eval_score_bucket{le="0.79"}[15m])
)
~~~

With scores normalized to two decimal places, this expression counts samples from 0.80 to 1.00 by subtracting the `0.79` bucket from the `1.0` bucket. If the rubric uses unrounded continuous scores, emit a dedicated pass-threshold Counter or design boundaries matching actual precision; never infer `score >= 0.8` from the `le="0.8"` bucket. To get the threshold ratio, divide by total score count. Verify exact bucket boundaries and how the exporter formats them; SLO buckets must be pre-configured.

### 13.7. Offline Runs Do Not Always Fit Short Rate Windows

If an evaluation runner runs only nightly, a 5-minute `rate` is empty most of the time. Use `increase` over a window covering the batch or read run summaries from the evaluation store. Never turn idle periods between batches into a 100% PASS rate.

## 14. Controlled Configuration of `DistributionSummary` and Histograms

If you only need mean scores, count and sum usually suffice. If you need distributions, threshold shares, or quantiles, configure histograms intentionally.

Example score in range 0..1 with monitored thresholds:

~~~java
DistributionSummary.builder("app.ai.eval.score")
        .baseUnit("score")
        .serviceLevelObjectives(
                0.25, 0.50, 0.70, 0.79, 0.80, 0.90, 1.00)
        .tag("case_type", caseType.tag())
        .tag("criterion", criterion.tag())
        .register(registry)
        .record(score);
~~~

SLO boundaries let you inspect sample counts below/above selected thresholds. If general percentile histograms are needed, enable percentile histograms per backend/registry support; note that this raises series count and storage cost.

Before enabling:

1. Pick thresholds meaningful to the rubric.
2. Count label combinations.
3. Multiply by bucket count and auxiliary series.
4. Check scrape output.
5. Assess query cost and retention.

Never enable histograms on every metric just because you can.

## 15. Placing Instrumentation at the Right Boundaries

Recording metrics too early or too late creates broken semantics.

### 15.1. Record Execution Outcome When the Evaluator Finishes

One evaluator invocation can:

- Succeed and return a verdict.
- Succeed yet return an inconclusive verdict.
- Time out.
- Fail parsing/schema validation.
- Be cancelled.

Execution counters/timers record at the end of every attempt. Quality verdict counters record only when a case is finalized with a valid verdict.

### 15.2. Record Verdict Once at Result Commit Time

If the evaluation pipeline has retries, queue redeliveries, or worker restarts, result recording needs idempotency. Do not record criterion completion every time a message is processed if the same run/case/criterion was already finalized earlier.

One approach is storing evaluation results with a unique key `(run_id, case_id, criterion)`; emit the criterion completion metric only when the insert or state transition succeeds. Metrics are not a source of truth for deduplication. If you need overall case completion counts, emit a separate metric exactly once after all required criteria are finalized.

### 15.3. Distinguish Streaming Partial vs. Final Results

In streaming responses, interim scores or partial claim extractions are not final verdicts. Record quality verdicts only when the evaluation contract confirms completion. If partial progress needs tracking, create a separate metric with a clear name and semantics.

### 15.4. Do Not Measure the Evaluator via the Verdicts It Emits

Evaluator execution errors must be recorded even when no quality verdict is produced. Recording metrics only inside the verdict branch makes evaluator timeouts vanish from dashboards and overstates quality coverage.

## 16. Calibration and Reliability of Model Judges

A model judge is an evaluator that can err, drift, or shift across model/prompt versions. Judge score metrics are not automatically ground truth.

### 16.1. Calibrate Against Human-Labeled Samples

Build a sample set graded by humans under the same rubric. Compare:

- Agreement rate between judge and human.
- Precision/recall for the critical FAIL label.
- False pass rate.
- False fail rate.
- Inconclusive rate.
- Stability across repeated judge runs on identical inputs.

Compute these statistics over the ground-truth sample set, storing confusion matrices and metadata in the evaluation store. Production metrics can track agreement rates over bounded cohorts if the sample is designed to be representative.

### 16.2. Judge Versions

When changing judge model, system prompt, or rubric, verdict distributions can shift even when the main application did not change. Record judge model/version, judge prompt version, and rubric version in run metadata. If canary comparison in metrics is needed, use bounded, time-limited release cohorts.

### 16.3. Do Not Rely on a Model Judge as the Sole Oracle

Combine deterministic checks, source-of-truth verification, retrieval ground truth, human review, and model judges. For high-stakes tasks, a false pass can be far costlier than evaluator cost; match verification rigor to risk.

## 17. Cardinality, Privacy, and Cost of Quality Instrumentation

Quality instrumentation can rapidly inflate cardinality if dataset/case/version IDs enter tags.

Never use these as metric labels:

- Prompt text, answer text, or user queries.
- User IDs, tenant IDs, or conversation IDs.
- Evaluation run IDs, case IDs, or claim IDs.
- Document IDs, chunk IDs, or citation URLs.
- Raw tool names from arbitrary plugins.
- Judge exception messages or raw provider responses.

Keep these details in access-controlled evaluation stores, traces, or logs. Metric labels should contain only bounded sets such as `case_type`, `criterion`, `verdict`, `evaluator`, and `outcome`.

### 17.1. Evaluator Cost

Model judges also consume tokens and incur latency/cost. When tracking this, separate:

- Judge input/output tokens.
- Judge request count.
- Judge estimated cost or provider billed cost.
- Evaluator latency.
- Cases with valid verdicts.

Define units clearly: tokens per evaluator attempt vs. tokens per completed case. Retries can raise cost for a case; do not divide cost by attempts if dashboards want cost per completed case.

### 17.2. Never Put Per-Claim Scores into a Metric Tag

Scores are sample values of a `DistributionSummary`, not label values. Never create tags like `score="0.81"`, `score="0.82"` ...; that yields near-infinite cardinality. Record scores via `record(value)`.

## 18. Quality Dashboards and Alerts

A quality dashboard should have separate panels:

| Panel | Metric | Question |
| --- | --- | --- |
| Criterion coverage | completed criteria / expected criteria | How many criteria have final results? |
| PASS rate | pass / (pass + fail) | Among decided cases, how many passed? |
| Inconclusive | inconclusive / decided-or-completed | How often does the judge fail to conclude? |
| Score distribution | Mean, buckets, or quantiles | How is the score distribution shifting? |
| Evaluator availability | timeout/error rate | Can we trust the evaluation results? |
| Evaluator latency | p50/p95 | How long does evaluation take? |
| RAG retrieval quality | recall/precision proxy with ground truth | Is the retriever fetching right docs? |
| Tool selection | selection accuracy | Did the model pick the right tool? |
| Verified business outcome | confirmed success/failure/pending | Did business tasks settle? |
| Judge cost | tokens/cost per completed case | What is the cost of quality checks? |

Overall case coverage requires a separate case-level meter or run summary in the evaluation store. Never divide `criterion.completed` by `expected cases` because one case can have multiple criteria.

### 18.1. Quality Regression Alerts

A quality regression alert needs:

- Comparison within the same `case_type`/`criterion` and rubric.
- A minimum sample size.
- Coverage monitoring to verify enough samples arrived.
- Sustained threshold breach over a window or consecutive batches.
- Separation of judge/evaluator changes from changes to the evaluated model/prompt.

For example: alert when PASS rate drops more than 5 percentage points from baseline across at least 200 decided cases in a batch. This is illustrative only; pick thresholds per SLO and risk level.

### 18.2. Evaluator Unavailable Alerts

If evaluator timeouts/errors spike, quality dashboards may lack results. Alert on evaluator availability separately. Never fire a quality regression alert before sufficient verdicts exist; alert on low evaluation coverage or evaluator unavailability instead.

### 18.3. Tracking Score Drift

A steady mean score does not guarantee a steady distribution. Watch histograms/quantiles and the share of scores below thresholds. Compare under the same rubric, case mix, and evaluator calibration.

## 19. Testing Custom Quality Instrumentation

Quality metrics must be tested for **values**, **presence**, **counting units**, and **recording timing**. Tests checking only that a meter exists will miss double counting or out-of-range scores.

### 19.1. Unit Tests with `SimpleMeterRegistry`

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertThrows;

import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

class QualityMetricsTest {

    @Test
    void recordsAValidZeroScoreAsARealSample() {
        var registry = new SimpleMeterRegistry();
        var metrics = new QualityMetrics(registry);

        metrics.recordVerdict(
                QualityMetrics.CaseType.RAG,
                QualityMetrics.Criterion.RELEVANCE,
                QualityMetrics.Verdict.FAIL,
                0.0);

        var verdictCounter = registry.find(
                        "app.ai.eval.criterion.completed")
                .tag("case_type", "rag")
                .tag("criterion", "relevance")
                .tag("verdict", "fail")
                .counter();

        var scoreSummary = registry.find("app.ai.eval.score")
                .tag("case_type", "rag")
                .tag("criterion", "relevance")
                .summary();

        assertEquals(1.0, verdictCounter.count(), 0.000001);
        assertEquals(1L, scoreSummary.count());
        assertEquals(0.0, scoreSummary.totalAmount(), 0.000001);
    }

    @Test
    void inconclusiveVerdictDoesNotCreateAScoreSample() {
        var registry = new SimpleMeterRegistry();
        var metrics = new QualityMetrics(registry);

        metrics.recordVerdict(
                QualityMetrics.CaseType.RAG,
                QualityMetrics.Criterion.GROUNDEDNESS,
                QualityMetrics.Verdict.INCONCLUSIVE,
                null);

        var verdictCounter = registry.find(
                        "app.ai.eval.criterion.completed")
                .tag("verdict", "inconclusive")
                .counter();
        var scoreSummary = registry.find("app.ai.eval.score")
                .tag("criterion", "groundedness")
                .summary();

        assertEquals(1.0, verdictCounter.count(), 0.000001);
        assertNull(scoreSummary);
    }

    @Test
    void invalidScoreIsRejectedBeforeAnyVerdictIsRecorded() {
        var registry = new SimpleMeterRegistry();
        var metrics = new QualityMetrics(registry);

        assertThrows(IllegalArgumentException.class, () ->
                metrics.recordVerdict(
                        QualityMetrics.CaseType.RAG,
                        QualityMetrics.Criterion.RELEVANCE,
                        QualityMetrics.Verdict.PASS,
                        1.5));

        var verdictCounter = registry.find(
                        "app.ai.eval.criterion.completed")
                .tag("verdict", "pass")
                .counter();

        assertNull(verdictCounter);
    }
}
~~~

These tests assume `QualityMetrics` is in the same package or imported. Adjust imports if your project uses different JUnit assertion helpers.

### 19.2. Testing Execution Outcomes Separately

On evaluator timeout:

- Execution counter increments by one with `outcome=timeout`.
- Timer receives one sample with `outcome=timeout`.
- Quality verdict counter does not increment.
- Score summary receives no new sample.

On evaluator success with inconclusive verdict:

- Execution counter increments by one with `outcome=success`.
- Quality verdict counter increments by one with `verdict=inconclusive`.
- Score summary records no sample if the rubric produces no score.

### 19.3. Integration Tests with Prometheus Registry

`SimpleMeterRegistry` tests Micrometer logic, yet does not verify post-exporter series names or histogram buckets. Integration tests should:

1. Initialize the Prometheus registry used by the application.
2. Record PASS, FAIL, INCONCLUSIVE, and evaluator timeout fixtures.
3. Capture scrape exposition.
4. Verify metric names, labels, count/sum, and bucket boundaries.
5. Verify no case ID, run ID, prompt, or user ID appears in labels.
6. Compare series counts against the cardinality budget.

### 19.4. Testing Idempotency and Retries

Simulate the same `(run, case, criterion)` being processed twice due to queue redelivery. Only the state transition from pending to terminal should record criterion completion. Evaluator attempts still record separately for each execution.

Metrics do not replace idempotency in the evaluation result store. If the result store lacks deduplication, a Counter can increment twice for one case with no way for dashboards to detect it.

## 20. Hands-On Exercise

**Context:** A Spring AI assistant uses RAG to answer policy questions, calls an order lookup tool, and uses a model-judge evaluator to grade relevance, groundedness, fact checking, and tool selection.

### Part A — Design the Metric Contract

1. Pick observation units for task, evaluation case, criterion, claim, and tool call.
2. Define verdicts `pass`/`fail`/`inconclusive`/`not_applicable`/`skipped`.
3. Define evaluator execution outcomes `success`/`timeout`/`error`/`cancelled`.
4. Specify when `case completed` is recorded and how to prevent double counting on retries.
5. Define score domain, thresholds, and handling of missing scores.

### Part B — Choose Meters

Match each need with Counter, DistributionSummary, Timer, or Gauge:

1. Count of PASS/FAIL case-criterion results.
2. Distribution of relevance scores from 0 to 1.
3. Model judge latency.
4. Number of in-flight evaluation runs.
5. Count of fact-checked claims.
6. Count of evaluator timeouts.

Explain why you should not use a Gauge for total completed cases or use scores as labels.

### Part C — Implement Instrumentation

1. Create the `QualityMetrics` class with `MeterRegistry`.
2. Use enums or allowlists for `case_type`, `criterion`, `verdict`, and `evaluator`.
3. Record execution outcome separately from quality verdict.
4. Record `DistributionSummary` only when a valid score exists.
5. Add a custom `Observation` wrapping evaluation.
6. Verify high-cardinality attributes never become metric labels.

### Part D — Write PromQL

1. Compute PASS rate over PASS + FAIL.
2. Compute INCONCLUSIVE rate.
3. Compute mean score by dividing total sum by total count.
4. Compute evaluator error rate.
5. Compute p95 evaluator latency.
6. Compute the share of scores above threshold 0.8 if histogram buckets are configured.

### Part E — Incident Analysis

After a deploy:

- Relevance PASS rate drops from 94% to 86%.
- Inconclusive rate jumps from 2% to 9%.
- Evaluator timeouts rise from 0.5% to 6%.
- Mean groundedness score stays nearly flat.
- Evaluation coverage drops from 98% to 83%.

Determine:

1. Is there enough evidence to conclude application quality degraded?
2. Which portion could stem from evaluator availability?
3. Which rubric, judge version, and dataset mix details must be checked?
4. Which traces/logs/evaluation records should be opened?
5. Which alert should fire first: quality regression or evaluator unavailable?

### Self-Check Questions

- Why does technical success not equal quality PASS?
- Why must evaluator timeouts never be recorded as quality FAIL?
- If one case has three criteria, how many times does criterion completion increment, and when does overall case completion increment?
- When should you use `DistributionSummary` instead of `Counter`?
- Why is a score a sample value rather than a label?
- When is a custom `Observation` needed alongside Spring AI observations?
- Why should online samples and offline datasets not share one denominator?
- What kind of ground truth does retrieval recall require?
- Why does tool execution success differ from business verified success?
- How do you prevent double-counting a case when an evaluator retries?
- Why are human-labeled samples needed to calibrate a model judge?
- When should histograms be enabled on quality scores?

## 21. Key Takeaways

1. **Add custom instrumentation only when built-in metrics cannot answer the quality question.** Avoid duplicating meters with identical semantics.
2. **Separate technical outcome, task outcome, quality verdict, evaluator outcome, and business outcome.** They have distinct units and recording points.
3. **Define the metric contract before writing code.** Explicitly choose case, criterion, claim, score domain, and finalization timing.
4. **Counter counts verdicts, DistributionSummary records scores, Timer measures evaluator latency, and Gauge reads instantaneous state.**
5. **Evaluator execution errors are not quality FAILs.** Record execution metrics even when no verdict exists.
6. **Record scores only when valid per rubric.** Missing, inconclusive, and not-applicable must never silently become zero.
7. **Record criterion verdicts exactly once.** Use result-store idempotency to handle retries and redeliveries; overall case completion gets its own meter.
8. **Use bounded labels.** `case_type`, `criterion`, `verdict`, and `evaluator` belong in labels; IDs and request content belong in traces/stores.
9. **Metrics aggregate; evaluation stores hold evidence.** Use traces to inspect step-by-step execution and reports to drill down.
10. **Model judges require calibration.** Track agreement with human labels, evaluator availability, and version drift.
11. **Histograms carry cardinality costs.** Pick buckets matching the rubric and dashboard questions.
12. **Quality dashboards must show coverage.** PASS rate alone is insufficient when evaluators are timing out or many cases remain incomplete.

## References

- [Micrometer Reference — Meter Concepts](https://docs.micrometer.io/micrometer/reference/concepts.html): meters, registries, and tags.
- [Micrometer Reference — Counters](https://docs.micrometer.io/micrometer/reference/concepts/counters.html): counting cumulative events.
- [Micrometer Reference — Distribution Summaries](https://docs.micrometer.io/micrometer/reference/concepts/distribution-summaries.html): numeric value distributions.
- [Micrometer Reference — Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html): measuring duration and count.
- [Micrometer Reference — Observations](https://docs.micrometer.io/micrometer/reference/observation.html): Observation API, low/high-cardinality key values.
- [Micrometer Reference — Histograms and Percentiles](https://docs.micrometer.io/micrometer/reference/concepts/histogram-quantiles.html): histograms, SLO boundaries, and percentiles.
- [Spring Boot Reference — Actuator Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): `MeterRegistry`, custom meters, and exporting.
- [Spring AI Reference — Observability](https://docs.spring.io/spring-ai/reference/observability/): observability for `ChatClient`, models, and tools.
- [Prometheus — Histograms and Summaries](https://prometheus.io/docs/practices/histograms/): buckets, count, sum, and quantiles.
- [Prometheus — Query Functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate`, `increase`, and `histogram_quantile`.
- [OpenTelemetry — Metrics Data Model](https://opentelemetry.io/docs/specs/otel/metrics/data-model/): measurement semantics and aggregation.

**Version note:** Micrometer APIs, Observation handlers, Prometheus naming conventions, and Spring AI instrumentation depend on version and configuration. `app.ai` metrics in this lesson are application custom examples, not a default built-in list. Before deploying, verify APIs for your dependencies, scrape exposition, and actual evaluator contracts.
