# Recording Quality Scores and Judge Status Separately

> **Chapter:** Custom Observability
>
> **Module:** SPRING_AI_EVALUATION_OBSERVABILITY — evaluate Spring AI application quality using datasets, relevance criteria, fact checking, and testing RAG or tool-calling flows. Also measure metrics, traces, cost, and latency to identify causes of quality degradation across prompt, model, and pipeline versions.
>
> **Technical context:** Java 21, Spring Boot 4.2.x, and Spring AI 2.1.x. Examples use Micrometer MeterRegistry/Observation; verify APIs against your actual dependency BOM.

## 1. Why Must Quality Scores and Judge Status Be Recorded Separately?

An evaluation pipeline may call an LLM judge to assess relevance, factuality, groundedness, or citation correctness. Each evaluation produces at least three distinct types of information:

1. **Quality score:** the numeric score returned by the evaluator for an answer or a criterion.
2. **Case verdict:** the business conclusion based on the score and policy, such as PASS, FAIL, or INCONCLUSIVE.
3. **Judge execution status:** the execution outcome of the evaluator, such as SUCCEEDED, TIMEOUT, PROVIDER_ERROR, or PARSE_ERROR.

These three signals are not interchangeable.

For example, the judge calls the model successfully, parses the JSON, and assigns a relevance score of 0.42. With a threshold of 0.70, the case receives a FAIL verdict, yet the judge execution still SUCCEEDED. If you record FAIL as a judge error, dashboards will falsely report that the evaluator is broken.

Conversely, suppose the judge times out and returns no score. Never record the score as 0, because that turns an infrastructure failure into evidence of a poor answer.

### Learning Outcomes

After this lesson, you will be able to:

1. Separate quality score, case verdict, and judge execution status.
2. Choose Counter, DistributionSummary, Timer, and Gauge for their intended purposes.
3. Normalize scores onto a meaningful scale and validate their range.
4. Record score distributions without creating per-case metric series.
5. Record judge status and duration independently of verdict.
6. Distinguish judge failures from answer failures.
7. Handle retries, missing scores, and duplicate evaluations.
8. Design a low-cardinality tag vocabulary.
9. Build dashboards covering score, status, coverage, and latency.
10. Test custom metrics using SimpleMeterRegistry.
11. Integrate custom metrics with Spring AI built-in observations.
12. Set security and retention boundaries for evaluation telemetry.

## 2. Three Data Axes to Separate

| Data | Question it answers | Example |
|---|---|---|
| Quality score | How good was the answer scored? | relevance = 0.82 |
| Case verdict | Did the case meet policy? | PASS |
| Judge status | Did the evaluator run and return a valid result? | SUCCEEDED |

An evaluation case can produce combinations such as:

| Judge status | Score | Verdict | Meaning |
|---|---:|---|---|
| SUCCEEDED | 0.95 | PASS | Judge ran well, answer passed |
| SUCCEEDED | 0.42 | FAIL | Judge ran well, answer failed |
| SUCCEEDED | 0.65 | INCONCLUSIVE | Score exists, but policy cannot conclude |
| TIMEOUT | None | None | Could not evaluate the case |
| PARSE_ERROR | None | None | Judge returned unparseable output |
| SKIPPED | None | None | Case is outside evaluation scope |

Do not infer judge status from verdict. And do not infer verdict from judge status.

## 3. Designing the Metric Schema Before Writing Code

A clean baseline schema can look like this:

| Metric name | Instrument | Key tags | Meaning |
|---|---|---|---|
| app.ai.evaluation.score | DistributionSummary | workflow, metric, evaluator | Distribution of valid scores |
| app.ai.evaluation.verdicts | Counter | workflow, metric, evaluator, verdict | Count of PASS/FAIL/INCONCLUSIVE cases |
| app.ai.judge.executions | Counter | workflow, evaluator, status | Judge attempts by execution status |
| app.ai.judge.duration | Timer | workflow, evaluator, status | Duration of a single judge attempt |
| app.ai.evaluation.cases | Counter | workflow, state | Count of eligible/scored/skipped cases |

Metric names and tags must stay stable across deployments. Do not turn case ID, run ID, user ID, or raw prompts into metric tags.

These metrics serve aggregate trend queries. Per-case detail still needs to be stored in a queryable, auditable evaluation result store.

## 4. Choosing the Right Micrometer Instrument

| Instrument | Use when | Example |
|---|---|---|
| Counter | Counting cumulative events | Judge timeout count |
| DistributionSummary | Recording distribution of non-duration measurements | Quality score 0..1 |
| Timer | Recording durations and counts | Judge evaluation duration |
| Gauge | Measuring instantaneous values | Number of pending evaluation jobs |

### Why Use DistributionSummary for Scores?

A score is a numeric measurement with a distribution. We typically need to know:
- how many valid scores were recorded;
- the mean score;
- the total score;
- histograms or percentiles;
- the proportion of scores falling into specific buckets.

Counter only counts occurrences and preserves no score distribution. Timer is for durations. Gauge reflects only the value at read time and is unsuitable for per-case history.

Do not create a Gauge per case or a meter tagged with case ID.

## 5. Normalizing Scores and Good/Bad Direction

Evaluators may return scores on different scales:
- 0 to 1;
- 1 to 5;
- 0 to 100;
- ordinal labels such as LOW/MEDIUM/HIGH.

Do not mix scales within the same metric series.

If a raw score lies in [min, max], it can be normalized as:

\[
s_{normalized}=\frac{s_{raw}-min}{max-min}
\]

This formula assumes higher scores are better. For metrics where lower values are better, define an explicit transformation and document its semantics. Do not blindly invert every score.

Examples:
- relevance 0.82: higher is better;
- hallucination rate 0.08: lower is better;
- latency 1.2 seconds: lower is better, but this is a duration, not a quality score.

Metric names must make semantics clear. Do not use a generic name like quality and mix relevance, toxicity, latency, and cost together.

## 6. Distinguishing Raw Score, Normalized Score, and Verdict Threshold

Three processing steps should be tracked explicitly:

1. **Raw score:** the original value from the evaluator, together with its schema/output version.
2. **Normalized score:** the value mapped onto a unified scale per metric definition.
3. **Verdict:** the result of applying a versioned threshold/policy to the normalized score.

Example:

| Raw output | Normalized score | Policy | Verdict |
|---:|---:|---|---|
| 4.5 / 5 | 0.90 | threshold 0.80 | PASS |
| 3.0 / 5 | 0.60 | threshold 0.80 | FAIL |
| 4.0 / 5 | 0.80 | threshold 0.80 | PASS if rule is >= |

Boundary conditions must be defined explicitly: strict greater-than or greater-than-or-equal. Do not change thresholds mid-batch without versioning the policy.

If score normalization or the rubric changes, create an appropriate metric/policy revision and preserve the raw evaluation result for auditing.

## 7. Score Distribution Is Not Verdict Count

Suppose 1,000 cases have relevance scores:
- mean = 0.84;
- p50 = 0.90;
- p90 = 0.98;
- 70 cases are below the 0.70 threshold.

The mean score does not directly tell you how many cases passed if thresholds or eligibility differ. Verdict counts alone also do not reveal the score distribution.

Record all of:
- score distribution;
- verdict count;
- judge execution status;
- eligible/scored counts.

Do not record only the mean score. A bimodal distribution clustered at 0.2 and 0.95 can have a fairly high mean while hiding a large group of failing cases.

Judge confidence is also a different quantity from answer quality. If the judge reports confidence in its own judgment, record it in a separate metric such as app.ai.judge.confidence and define how it is calibrated; do not merge confidence into relevance or factuality scores.

## 8. Defining a Vocabulary for Judge Execution Status

Use an enum with a finite set of values:

| Status | Meaning |
|---|---|
| SUCCEEDED | Judge returned valid output that parsed and validated successfully |
| INVALID_OUTPUT | Output violated the schema/contract |
| PARSE_ERROR | Parser could not read the output |
| TIMEOUT | Deadline exceeded |
| RATE_LIMITED | Provider rejected due to rate limit |
| PROVIDER_ERROR | Provider or transport failure |
| CANCELLED | Execution was cancelled |
| SKIPPED | Case was skipped per eligibility policy |

Agree on a clear boundary between INVALID_OUTPUT and PARSE_ERROR. For example, valid JSON missing the score field can be INVALID_OUTPUT, while malformed JSON syntax is PARSE_ERROR.

Do not use exception messages as status values. Messages can vary and may contain sensitive data.

## 9. Defining a Vocabulary for Case Verdicts

Verdict describes the content evaluation result:

- PASS: score and policy requirements are satisfied.
- FAIL: score or assertions violate policy.
- INCONCLUSIVE: a result was produced, but the rubric cannot reach a conclusion.
- NOT_APPLICABLE: the metric does not apply to this case under the contract.

If judge execution fails, there is usually no verdict, not FAIL. You may store a NOT_EVALUATED state in the result store, but do not include it in the PASS/FAIL denominator.

Separating these two dimensions lets dashboards distinguish:
- answer quality is degrading;
- the evaluator is losing its ability to score;
- dataset eligibility is shifting.

## 10. Never Record Missing Scores as Zero

A score of 0 is a meaningful measurement when the evaluator genuinely scored 0. A missing score means no measurement exists.

Missing score scenarios:
- judge timeout;
- provider error;
- parse error;
- invalid output;
- case skipped;
- metric not applicable;
- pipeline cancelled before producing a verdict.

Setting missing = 0 artificially drags down the mean score and penalizes the model for judge failures.

How to handle it:
- do not call DistributionSummary.record when a score is invalid or absent;
- increment the judge status counter;
- increment the appropriate case state counter;
- report score coverage separately;
- preserve the missing reason in the evaluation result store.

## 11. Score Validity and Range Checks

Before recording a score, verify:
- the value is not null;
- it is finite (neither NaN nor infinity);
- it lies within the registered scale;
- the metric ID is in the allowlist;
- evaluator output passed parser and schema validation;
- the case is eligible for the metric;
- the score is not double-recorded due to retry/replay.

For example, if normalized scores belong to [0,1], a value of 1.7 must be rejected. Do not silently clamp it to 1.0, as clamping hides normalization or parser bugs.

When a score is invalid:
- record INVALID_OUTPUT/PARSE_ERROR according to cause;
- do not record the score;
- do not emit a PASS/FAIL verdict;
- keep a raw output reference in the access-controlled result store if investigation is needed.

## 12. Cardinality: Never Create Series per Case or Run

Appropriate tags typically include:

| Tag | Example values | Classification |
|---|---|---|
| workflow | support_answer, order_lookup | Low |
| metric | relevance, groundedness, factuality | Low |
| evaluator | llm_judge, rule_based | Low if allowlisted |
| status | succeeded, timeout, parse_error | Low |
| verdict | pass, fail, inconclusive | Low |
| environment | staging, prod | Low |

Do not use:
- case_id;
- run_id;
- request_id;
- user_id;
- prompt text;
- document ID;
- raw model name if model IDs churn continuously;
- exception messages.

Dataset revision, prompt revision, rubric revision, and provider request IDs generally belong in trace attributes or the evaluation result store. Only promote them to metric tags if their value set is genuinely bounded and has an approved cardinality budget.

## 13. Measuring Score Distributions with DistributionSummary

Before creating meters, declare a closed vocabulary for tags. The example below uses enums so callers cannot pass arbitrary case IDs or evaluator names into metric labels.

~~~java
package com.example.ai.observability;

public final class EvaluationMetricTags {

    private EvaluationMetricTags() {}

    public enum Workflow {
        SUPPORT_ANSWER("support_answer"),
        ORDER_LOOKUP("order_lookup");

        private final String tagValue;
        Workflow(String tagValue) { this.tagValue = tagValue; }
        public String tagValue() { return tagValue; }
    }

    public enum Metric {
        RELEVANCE("relevance"),
        GROUNDEDNESS("groundedness"),
        FACTUALITY("factuality"),
        CITATION_CORRECTNESS("citation_correctness");

        private final String tagValue;
        Metric(String tagValue) { this.tagValue = tagValue; }
        public String tagValue() { return tagValue; }
    }

    public enum Evaluator {
        LLM_JUDGE("llm_judge"),
        RULE_BASED("rule_based");

        private final String tagValue;
        Evaluator(String tagValue) { this.tagValue = tagValue; }
        public String tagValue() { return tagValue; }
    }

    public enum JudgeStatus {
        SUCCEEDED("succeeded"),
        INVALID_OUTPUT("invalid_output"),
        PARSE_ERROR("parse_error"),
        TIMEOUT("timeout"),
        RATE_LIMITED("rate_limited"),
        PROVIDER_ERROR("provider_error"),
        CANCELLED("cancelled"),
        SKIPPED("skipped");

        private final String tagValue;
        JudgeStatus(String tagValue) { this.tagValue = tagValue; }
        public String tagValue() { return tagValue; }
    }

    public enum Verdict {
        PASS("pass"),
        FAIL("fail"),
        INCONCLUSIVE("inconclusive"),
        NOT_APPLICABLE("not_applicable");

        private final String tagValue;
        Verdict(String tagValue) { this.tagValue = tagValue; }
        public String tagValue() { return tagValue; }
    }
}
~~~

Example recording a normalized relevance score:

~~~java
import io.micrometer.core.instrument.DistributionSummary;
import io.micrometer.core.instrument.MeterRegistry;

public final class EvaluationScoreMetrics {

    private final MeterRegistry registry;

    public EvaluationScoreMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    public void record(
            EvaluationMetricTags.Workflow workflow,
            EvaluationMetricTags.Metric metric,
            EvaluationMetricTags.Evaluator evaluator,
            double normalizedScore) {

        if (workflow == null || metric == null || evaluator == null
                || !Double.isFinite(normalizedScore)
                || normalizedScore < 0.0
                || normalizedScore > 1.0) {
            throw new IllegalArgumentException(
                    "normalizedScore must be finite and within [0, 1]");
        }

        DistributionSummary.builder("app.ai.evaluation.score")
                .description("Distribution of valid normalized evaluation scores")
                .baseUnit("score")
                .tag("workflow", workflow.tagValue())
                .tag("metric", metric.tagValue())
                .tag("evaluator", evaluator.tagValue())
                .publishPercentileHistogram()
                .serviceLevelObjectives(0.50, 0.70, 0.85, 0.95)
                .register(registry)
                .record(normalizedScore);
    }
}
~~~

The SLO boundaries here are examples for generating histogram buckets; they are not default acceptance thresholds. Use percentile histograms when aggregating quantiles across multiple instances; locally computed percentiles cannot be summed or averaged to obtain fleet-wide percentiles.

Micrometer's registry manages meters by name and tag set. With a finite tag set, repeated registrations with the same tags reuse the same meter.

## 14. Counting Case Verdicts with Counter

Verdict counts are cumulative events:

~~~java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;

public final class VerdictMetrics {

    private final MeterRegistry registry;

    public VerdictMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    public void record(
            EvaluationMetricTags.Workflow workflow,
            EvaluationMetricTags.Metric metric,
            EvaluationMetricTags.Evaluator evaluator,
            EvaluationMetricTags.Verdict verdict) {

        if (workflow == null || metric == null
                || evaluator == null || verdict == null) {
            throw new IllegalArgumentException("Metric tags are required");
        }
        Counter.builder("app.ai.evaluation.verdicts")
                .description("Evaluation case verdict count")
                .tag("workflow", workflow.tagValue())
                .tag("metric", metric.tagValue())
                .tag("evaluator", evaluator.tagValue())
                .tag("verdict", verdict.tagValue())
                .register(registry)
                .increment();
    }
}
~~~

Call this method only when a valid verdict exists. A judge timeout must never be recorded as a FAIL verdict.

For INCONCLUSIVE verdicts, keep a dedicated tag value. Do not force every result into PASS/FAIL when the rubric defines an inconclusive state.

## 15. Recording Judge Status and Duration with Counter/Timer

A judge execution is an independent attempt. Each attempt has a status and elapsed duration:

~~~java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.time.Duration;

public final class JudgeExecutionMetrics {

    private final MeterRegistry registry;

    public JudgeExecutionMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    public void record(
            EvaluationMetricTags.Workflow workflow,
            EvaluationMetricTags.Evaluator evaluator,
            EvaluationMetricTags.JudgeStatus status,
            Duration elapsed) {

        if (workflow == null || evaluator == null || status == null) {
            throw new IllegalArgumentException("Metric tags are required");
        }
        Counter.builder("app.ai.judge.executions")
                .description("Judge execution attempts by terminal status")
                .tag("workflow", workflow.tagValue())
                .tag("evaluator", evaluator.tagValue())
                .tag("status", status.tagValue())
                .register(registry)
                .increment();

        if (elapsed != null && !elapsed.isNegative()) {
            Timer.builder("app.ai.judge.duration")
                    .description("End-to-end duration of a judge attempt")
                    .tag("workflow", workflow.tagValue())
                    .tag("evaluator", evaluator.tagValue())
                    .tag("status", status.tagValue())
                    .publishPercentileHistogram()
                    .register(registry)
                    .record(elapsed);
        }
    }
}
~~~

The Timer here measures the full judge attempt across your chosen boundary: preparing the request, calling the judge, parsing, and validating output. If Spring AI already emits an observation for the provider model call, keep that span as a child; the custom Timer measures the broader end-to-end judge operation.

Do not record negative durations. If an attempt times out, the elapsed time up to the deadline can still be recorded with status TIMEOUT.

## 16. Counting Judge Attempts vs. Counting Evaluation Cases

A single case can produce multiple judge attempts due to retries:

~~~text
case-42
  attempt-1 -> TIMEOUT
  attempt-2 -> PROVIDER_ERROR
  attempt-3 -> SUCCEEDED -> score 0.82 -> PASS
~~~

In this scenario:
- judge executions = 3;
- timeout count = 1;
- provider error count = 1;
- successful judge count = 1;
- final score count = 1;
- final verdict count = 1.

Do not record the score 0.82 three times. The score distribution represents the final accepted outcome under your retry policy, not every intermediate attempt. If you want to analyze raw judge attempts, create a separate metric with clear semantics.

Metrics are non-idempotent counters. If messages are replayed, the same Counter can increment again. Deduplicate in the pipeline/result store before emitting metric events, or accept at-least-once semantics and document the limitation.

## 17. Counting Coverage and Case States

An evaluation batch should track:
- eligible cases;
- successfully judged cases;
- cases with a verdict;
- skipped cases;
- cases without a score;
- duplicate/replayed results if the pipeline can produce them.

You can use a dedicated Counter:

~~~java
Counter.builder("app.ai.evaluation.cases")
        .tag("workflow", "support_answer")
        .tag("state", "eligible")
        .register(registry)
        .increment();
~~~

State must come from a closed vocabulary: eligible, scored, skipped, judge_error, invalid_output, or inconclusive.

Do not compute coverage by dividing judge executions by eligible cases, because retries can make the numerator larger than the denominator. Coverage must be based on unique case IDs with valid results. Aggregate metrics are telemetry; the evaluation result store is the source of truth for exact per-run coverage.

## 18. Batch Metrics and Run-Level Reports

Metrics backends typically aggregate over time windows, whereas evaluation reports need results per run.

Example run report:

| Field | Value |
|---|---:|
| Eligible cases | 1,000 |
| Unique scored cases | 980 |
| PASS | 900 |
| FAIL | 80 |
| INCONCLUSIVE | 0 |
| Judge execution attempts | 1,030 |
| Judge succeeded attempts | 995 |
| Timeout attempts | 20 |
| Parse error attempts | 15 |
| Score coverage | 98% |

Do not try to stuff run IDs into metric tags just to build batch reports. Store run-level aggregates and per-case outcomes in a database or object store; metrics should reflect aggregate trends.

## 19. Judge Reliability and Answer Quality on Dashboards

Maintain two separate dashboard groups.

### Judge Health

- judge execution count by status;
- judge success rate;
- timeout/rate-limit/provider-error/parse-error rates;
- judge duration p50/p95;
- output schema invalid rate;
- score coverage and freshness.

### Answer Quality

- score distribution by metric;
- PASS/FAIL/INCONCLUSIVE verdicts;
- score p50/p90 or histogram buckets;
- quality trends by workflow;
- eligible/scored case counts;
- regressions across dataset/report slices.

If the judge success rate drops, score coverage may also drop. Never conclude that answer quality dropped based solely on the count of successfully judged cases. Check measurement health before interpreting quality trends.

## 20. Alerting: Alert on the Right Kind of Incident

| Alert | Signal | Meaning |
|---|---|---|
| Judge timeout spike | TIMEOUT rate increases | Provider/network/deadline issue |
| Judge parse error spike | PARSE_ERROR increases | Prompt/schema/parser regression |
| Judge success rate low | SUCCEEDED / attempts decreases | Evaluation service instability |
| Score coverage low | Unique scored / eligible decreases | Batch missing verdicts |
| Quality regression | Score/verdict shifts on the same benchmark | Answer quality may have degraded |
| Judge duration high | p95 judge duration exceeds budget | Evaluation pipeline slowdown |
| No fresh evaluation | No valid run within expected window | Pipeline stopped or stale |

A judge-health alert should not trigger the same response as a quality regression. A judge outage requires restoring the evaluator; a quality regression requires investigating model, prompt, retrieval, or tool behavior.

For offline batches, alerting on run completion/freshness is usually more meaningful than minute-by-minute alerts.

## 21. Integrating with Spring AI Observations and Tracing

Spring AI can emit observations for ChatClient, ChatModel, and other instrumented components. Those observations are useful for measuring provider calls, token usage, and latency.

Custom evaluation metrics add domain semantics:
- whether the metric being scored is relevance or groundedness;
- whether the evaluator role is judge or rule-based;
- whether output parsed and validated successfully;
- whether the case verdict is PASS/FAIL/INCONCLUSIVE;
- normalized score distribution.

Do not create an extra custom span with the exact same provider-call boundary just to record a score. Instead:
- keep the Spring AI model observation for the judge call;
- add a business/evaluation case observation wrapping the entire judge operation;
- record DistributionSummary once the score is valid;
- record the status Counter for each attempt;
- store run/case references in traces or the result store per policy.

## 22. Protecting Data and Controlling Metric Cardinality

Do not put the following fields into metric tags or span attributes without an explicit policy:
- raw prompts;
- expected answers;
- generated answers;
- retrieved document text;
- user/account identifiers;
- emails, phone numbers, addresses;
- tool arguments;
- API keys or access tokens.

Use tags with a finite vocabulary. Use opaque references for trace drilldown when needed, and store full data in a system with access control, retention, and audit logging.

Metric tags are not a database. Avoid tags such as:
- run_id;
- case_id;
- request_id;
- document_id;
- prompt hashes if every request produces a new hash;
- exception messages.

Even if a hash obscures the content, each distinct hash still creates a new time series and can be reversed via dictionary attacks if not carefully designed.

## 23. JUnit 5: Testing Score and Judge Metrics

Use SimpleMeterRegistry to verify metric names, tags, and measurements without needing a Prometheus server.

### File JudgeMetricsRecorderTest.java

~~~java
package com.example.ai.observability;

import static org.junit.jupiter.api.Assertions.*;

import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import java.time.Duration;
import org.junit.jupiter.api.Test;

class JudgeMetricsRecorderTest {

    @Test
    void recordsScoreDistributionWithoutCaseIdTag() {
        SimpleMeterRegistry registry = new SimpleMeterRegistry();
        EvaluationScoreMetrics metrics = new EvaluationScoreMetrics(registry);

        metrics.record(
                EvaluationMetricTags.Workflow.SUPPORT_ANSWER,
                EvaluationMetricTags.Metric.RELEVANCE,
                EvaluationMetricTags.Evaluator.LLM_JUDGE,
                0.82);
        metrics.record(
                EvaluationMetricTags.Workflow.SUPPORT_ANSWER,
                EvaluationMetricTags.Metric.RELEVANCE,
                EvaluationMetricTags.Evaluator.LLM_JUDGE,
                0.94);

        var summary = registry.find("app.ai.evaluation.score")
                .tags("workflow", "support_answer",
                      "metric", "relevance",
                      "evaluator", "llm_judge")
                .summary();

        assertNotNull(summary);
        assertEquals(2, summary.count());
        assertEquals(1.76, summary.totalAmount(), 0.000001);
        assertFalse(summary.getId().getTags().stream()
                .anyMatch(tag -> tag.getKey().equals("case_id")));
    }

    @Test
    void rejectsOutOfRangeAndNonFiniteScores() {
        SimpleMeterRegistry registry = new SimpleMeterRegistry();
        EvaluationScoreMetrics metrics = new EvaluationScoreMetrics(registry);

        assertThrows(IllegalArgumentException.class,
                () -> metrics.record(
                        EvaluationMetricTags.Workflow.SUPPORT_ANSWER,
                        EvaluationMetricTags.Metric.RELEVANCE,
                        EvaluationMetricTags.Evaluator.LLM_JUDGE,
                        1.2));
        assertThrows(IllegalArgumentException.class,
                () -> metrics.record(
                        EvaluationMetricTags.Workflow.SUPPORT_ANSWER,
                        EvaluationMetricTags.Metric.RELEVANCE,
                        EvaluationMetricTags.Evaluator.LLM_JUDGE,
                        Double.NaN));

        assertNull(registry.find("app.ai.evaluation.score").summary());
    }

    @Test
    void recordsJudgeTimeoutWithoutCreatingAnAnswerVerdict() {
        SimpleMeterRegistry registry = new SimpleMeterRegistry();
        JudgeExecutionMetrics metrics = new JudgeExecutionMetrics(registry);

        metrics.record(
                EvaluationMetricTags.Workflow.SUPPORT_ANSWER,
                EvaluationMetricTags.Evaluator.LLM_JUDGE,
                EvaluationMetricTags.JudgeStatus.TIMEOUT,
                Duration.ofSeconds(5));

        var executions = registry.find("app.ai.judge.executions")
                .tags("workflow", "support_answer",
                      "evaluator", "llm_judge",
                      "status", "timeout")
                .counter();

        var duration = registry.find("app.ai.judge.duration")
                .tags("workflow", "support_answer",
                      "evaluator", "llm_judge",
                      "status", "timeout")
                .timer();

        assertNotNull(executions);
        assertEquals(1.0, executions.count(), 0.000001);
        assertNotNull(duration);
        assertEquals(1, duration.count());
        assertEquals(5.0, duration.totalTime(java.util.concurrent.TimeUnit.SECONDS),
                0.000001);
        assertNull(registry.find("app.ai.evaluation.verdicts").counter());
    }

    @Test
    void answerFailCanComeFromASuccessfulJudgeExecution() {
        SimpleMeterRegistry registry = new SimpleMeterRegistry();
        JudgeExecutionMetrics judgeMetrics = new JudgeExecutionMetrics(registry);
        VerdictMetrics verdictMetrics = new VerdictMetrics(registry);

        judgeMetrics.record(
                EvaluationMetricTags.Workflow.SUPPORT_ANSWER,
                EvaluationMetricTags.Evaluator.LLM_JUDGE,
                EvaluationMetricTags.JudgeStatus.SUCCEEDED,
                Duration.ofMillis(900));
        verdictMetrics.record(
                EvaluationMetricTags.Workflow.SUPPORT_ANSWER,
                EvaluationMetricTags.Metric.RELEVANCE,
                EvaluationMetricTags.Evaluator.LLM_JUDGE,
                EvaluationMetricTags.Verdict.FAIL);

        var judgeSuccess = registry.find("app.ai.judge.executions")
                .tags("workflow", "support_answer",
                      "evaluator", "llm_judge",
                      "status", "succeeded")
                .counter();
        var answerFail = registry.find("app.ai.evaluation.verdicts")
                .tags("workflow", "support_answer",
                      "metric", "relevance",
                      "evaluator", "llm_judge",
                      "verdict", "fail")
                .counter();

        assertEquals(1.0, judgeSuccess.count(), 0.000001);
        assertEquals(1.0, answerFail.count(), 0.000001);
        assertNull(registry.find("app.ai.judge.executions")
                .tags("workflow", "support_answer",
                      "evaluator", "llm_judge",
                      "status", "provider_error")
                .counter());
    }

    @Test
    void doesNotRecordNegativeDuration() {
        SimpleMeterRegistry registry = new SimpleMeterRegistry();
        JudgeExecutionMetrics metrics = new JudgeExecutionMetrics(registry);

        metrics.record(
                EvaluationMetricTags.Workflow.SUPPORT_ANSWER,
                EvaluationMetricTags.Evaluator.LLM_JUDGE,
                EvaluationMetricTags.JudgeStatus.PROVIDER_ERROR,
                Duration.ofMillis(-1));

        var executions = registry.find("app.ai.judge.executions")
                .tags("workflow", "support_answer",
                      "evaluator", "llm_judge",
                      "status", "provider_error")
                .counter();

        var duration = registry.find("app.ai.judge.duration")
                .tags("workflow", "support_answer",
                      "evaluator", "llm_judge",
                      "status", "provider_error")
                .timer();

        assertEquals(1.0, executions.count(), 0.000001);
        assertNull(duration);
    }
}
~~~

The recorder classes from earlier sections belong in their corresponding package. These are instructional examples and were not compiled or executed within the scope of writing this guide; when adding them to a project, include Micrometer Core and JUnit 5 from your BOM.

## 24. Metric Recording Workflow for an Evaluation Case

~~~text
Eligible case
    |
    v
Start judge attempt
    |
    +--> Record judge duration and terminal status
    |
    v
Judge output valid?
    |
    +-- No --> Record judge status only
    |
    +-- Yes
          |
          v
      Normalize score
          |
          v
      Validate score range
          |
          +-- Invalid --> INVALID_OUTPUT / PARSE_ERROR
          |
          +-- Valid
                |
                v
            Persist unique case result
                |
                v
            Record score distribution
                |
                v
            Apply versioned threshold policy
                |
                v
            Record PASS / FAIL / INCONCLUSIVE
~~~

This sequence separates execution health from answer quality. In real systems, persisting the result and publishing metrics may not share a single transaction; use an outbox/event-processing pattern or replay mechanism with deduplication to avoid losing or double-counting metrics.

### Case Example

- Eligible case.
- Judge attempt 1 times out after 5 seconds.
- Retry attempt 2 succeeds after 1.2 seconds.
- Output is valid, relevance score = 0.82.
- Threshold revision v3 is 0.80.
- Verdict = PASS.

Metrics:
- judge executions: timeout +1, succeeded +1;
- judge duration: record 5 seconds and 1.2 seconds;
- score distribution: record 0.82 once;
- verdict count: PASS +1;
- unique scored cases: +1.

## 25. Production Readiness Checklist for Score and Judge Metrics

- [ ] Quality score, case verdict, and judge status are separated.
- [ ] Score scale and good/bad direction are defined.
- [ ] Raw scores and normalized scores are never mixed.
- [ ] Missing scores are never recorded as zero.
- [ ] Scores are validated as finite and in-range before recording.
- [ ] DistributionSummary is used for score distributions.
- [ ] Counter is used for verdicts and judge statuses.
- [ ] Timer is used for judge attempt durations.
- [ ] Retry attempts do not double-count score distributions.
- [ ] Judge failures are never recorded as answer FAIL.
- [ ] INCONCLUSIVE and NOT_APPLICABLE have clear semantics.
- [ ] Metric names and tags follow a stable schema.
- [ ] case_id, run_id, and request_id are not used as metric tags.
- [ ] Dataset/prompt/rubric revisions are stored in reports or traces per policy.
- [ ] Score coverage is computed from unique eligible cases.
- [ ] The result store is the source of truth for run-level reports.
- [ ] Counter replay/delivery semantics are understood and handled.
- [ ] Judge health and answer quality have separate dashboards and alerts.
- [ ] Spring AI built-in observations are not duplicated.
- [ ] Raw prompts, answers, documents, and secrets never appear in telemetry.
- [ ] Unit tests check score range, tags, status, and duration.
- [ ] Integration tests verify exporters/histograms against the actual BOM.

## References

1. [Micrometer — Distribution Summaries](https://docs.micrometer.io/micrometer/reference/concepts/distribution-summaries.html): recording distributions of numeric values.
2. [Micrometer — Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html): measuring durations, counts, and histograms.
3. [Micrometer — Counters](https://docs.micrometer.io/micrometer/reference/concepts/counters.html): counting cumulative events.
4. [Micrometer — Histograms and Percentiles](https://docs.micrometer.io/micrometer/reference/concepts/histogram-quantiles.html): percentile histograms and SLO buckets.
5. [Spring Boot — Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): Micrometer registry and metrics endpoints.
6. [Spring AI — Observability](https://docs.spring.io/spring-ai/reference/observability/): built-in observations and token usage.
7. [OpenTelemetry — Semantic Conventions for GenAI](https://opentelemetry.io/docs/specs/semconv/gen-ai/): model operation and token usage attributes.
8. [OWASP — Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): protecting sensitive data in telemetry.

> **Key Takeaway:** Score tells you the answer's quality; verdict tells you whether the case met policy; judge status tells you whether the evaluator ran successfully. Record scores with DistributionSummary, verdicts/statuses with Counter, and durations with Timer, keep tag vocabularies finite, and never turn a judge failure into a score of 0 or an answer FAIL.
