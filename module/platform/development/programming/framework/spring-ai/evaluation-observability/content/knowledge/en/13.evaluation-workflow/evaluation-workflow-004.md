# Distinguishing Passed, Failed, Skipped, and Technical Error Cases

A Spring AI evaluation batch might report "90% of cases succeeded," yet what does "succeeded" mean here—that the API returned HTTP 200, the model generated text, the evaluator scored PASS, or the entire task was solved accurately? Without separating those meanings, a great-looking report can still hide fabricated answers, 429 errors, or dozens of skipped cases.

Suppose a RAG chatbot for the **Sao Mai** company (purely hypothetical) answers the question: "How long is the Pro plan eligible for a refund?". The current official source specifies **14 days from the purchase date**. There are at least four possibilities:

- The model answers "14 days", grounded and properly cited: **passed case (PASS)** per the defined criteria.
- The model answers "30 days" even though the API threw no error: **failed case (FAIL)** on factual correctness.
- The case was not executed because the required sandbox environment was unavailable, per a pre-published exclusion rule: **skipped (SKIPPED)**.
- The model provider timed out and failed to produce a response: **technical error (TECHNICAL_ERROR)**, with no valid content to score.

What if the model generated an answer, yet the **LLM judge timed out**? That is neither a quality PASS nor a quality FAIL. Application execution finished, while scoring sits in **NOT_EVALUATED** or **EVALUATOR_ERROR**.

In the **Evaluation Workflow** chapter of the **SPRING_AI_EVALUATION_OBSERVABILITY** module, status classification is foundational for evaluating relevance, fact checking, and RAG/tool-calling tests, as well as measuring metrics, traces, tokens, cost, and latency across prompt, model, and pipeline versions.

## 1. Learning Objectives

After this lesson, you can:

1. Precisely define PASS, FAIL, SKIPPED, and TECHNICAL_ERROR at the single evaluation case level.
2. Separate **execution** outcomes from **quality scoring** outcomes and batch status.
3. Properly use NOT_EVALUATED, NOT_APPLICABLE, PENDING, CANCELLED, and INCONCLUSIVE.
4. Classify failures across retrieval, generation, tool backend, evaluator, or result store.
5. Design a result schema with run ID, case ID, attempt ID, rubric, reason code, and evidence.
6. Compute pass rate, technical completion, skip rate, and evaluation coverage with exact denominators.
7. Define retry, repetition, and incomplete-case handling in bounded-concurrency batches.
8. Write Java verdict aggregation logic and unit tests verifying status boundaries.
9. Build release gates that never let errored or skipped critical cases count as PASS.
10. Link FAIL/ERROR outcomes with Spring AI metrics and traces to explain root causes.

## 2. First Question: "Passed at Which Layer?"

A response can satisfy an HTTP contract yet fail business logic. A tool call denied by authorization can be a failure for a data-retrieval task yet the **expected behavior** for an unauthorized-access test case.

| Layer | What to Verify | Evidence |
| --- | --- | --- |
| API and software handling | Did the request complete, match schema, avoid exceptions? | HTTP/exception/parser |
| Retrieval | Were required documents found in top-k? | Actual document IDs, versions |
| Answer relevance | Does the answer directly address the question? | Question, actual answer |
| Groundedness | Are claims supported by the context the model **actually received**? | Effective context, answer |
| Factual correctness | Does it match the independent, verified authoritative source? | Reference facts/source, answer |
| Citation | Do cited sources actually support the content? | Citation IDs, documents |
| Tool calling | Were the right tool/args/permissions used and results handled properly? | Actual tool events, backend state |
| Operations | Are latency, errors, and tokens/cost within budget? | Metrics, traces, provider usage |
| End-to-end task | Did the user receive the right outcome within service bounds? | Multi-layer synthesis |

In a RAG run, the model says "30 days" based on an outdated document. `relevance=PASS` is plausible since the answer is on-topic; `groundedness=PASS` can also happen against the stale context, yet `factualCorrectness=FAIL` against the current 14-day policy.

**Never use a single boolean success flag to mask distinct evaluation layers.** An aggregate PASS is meaningful only when aggregation rules, mandatory metrics, and evidence sources are explicitly stated.

## 3. Four Fundamental Aggregate Statuses

| Status | Definition | Example | Must Not Be Interpreted As |
| --- | --- | --- | --- |
| **PASS** | Case ran and all required scored criteria passed | Answered 14 days accurately, valid source | Unchecked aspects are all correct |
| **FAIL** | Confirmed evidence shows at least one required criterion was violated | Answer states 30 days | Provider or HTTP necessarily failed |
| **SKIPPED** | Case was intentionally not run per a pre-recorded eligibility/skip rule | Sandbox-only case without a suitable environment | Quality passed or failed |
| **TECHNICAL_ERROR** | Case was attempted but failed to produce valid output due to technical failure | Provider timeout, service unavailable | Content would have been wrong had output existed |

### 3.1. PASS Must Be Scoped to What Was Scored

A `PASS` on relevance alone cannot justify declaring "all quality passed." If a test only checks whether the answer mentions refunds, the model can "pass relevance" while fabricating the number of days. Always record the metric name and rubric version.

For tool cases with side effects, a well-phrased response whose tool call skipped authorization checks can still be an **application contract FAIL**. Never let writing style compensate for severe defects.

### 3.2. FAIL Requires Grounded Evidence of Non-Compliance

Examples:

- Retrieval missed a required document despite complete source labeling.
- The answer states the wrong timeframe or adds an unsourced exception.
- The model failed to call `getOrderStatus` when backend data was mandatory.
- The model called the right tool with the wrong `orderId`.
- The response violated a JSON Schema designated as a test metric.

Record `reasonCode` and evidence refs. Simply logging "FAIL" without the actual answer or document IDs makes targeted fixes hard.

### 3.3. SKIPPED Is a Run-Scope Decision

A case is validly skipped when allowed by policy—for instance, a non-sandbox job skips a refund tool test with side effects, provided that test is mandatory in a dedicated sandbox job.

**Do not label a case SKIPPED when the provider returns 429, the runner times out, a fixture is unexpectedly missing, or an evaluator scores FAIL.** Those are errors, unready data, or incomplete executions—not planned exclusions.

### 3.4. TECHNICAL_ERROR Is an Execution Issue

Examples include provider connection failures, VectorStore timeouts preventing valid response generation, or unhandled orchestration exceptions. Without a valid answer, do not create a "factual correctness FAIL" verdict when there is no content to inspect.

If the application has a fallback and generates a valid response like "Unable to retrieve documents at this time," execution can be recorded as `COMPLETED` and then scored on **fallback behavior** per the rubric. Never automatically assign PASS just because an error message sounds polite.

## 4. Two-Axis Model: Execution and Evaluation

A single PASS/FAIL/SKIPPED/ERROR enum is convenient for summary dashboards, yet fails to capture **model completed, scorer failed**. Separate the two status axes.

### Axis A — Execution Status

| Value | Meaning |
| --- | --- |
| `NOT_STARTED` | Not yet scheduled for execution |
| `SKIPPED` | Not executed per a valid skip policy |
| `RUNNING` | Started, no final result yet |
| `COMPLETED` | Pipeline produced technically valid output |
| `ERROR` | Technical failure; no valid output per contract |
| `CANCELLED` | Stopped before completion |

### Axis B — Metric Evaluation Status

| Value | Meaning |
| --- | --- |
| `PENDING` | Awaiting scoring or human review |
| `PASS` | Scored, satisfies rubric |
| `FAIL` | Scored, violates rubric |
| `NOT_EVALUATED` | Missing evidence or evaluator could not produce a verdict |
| `NOT_APPLICABLE` | Metric does not apply to this case by design |
| `EVALUATOR_ERROR` *(schema-dependent)* | Scorer failed; quality still has no verdict |

`COMPLETED` lives on the technical axis; `PASS` lives on the evaluation axis. Never rename both to a single "success."

### 4.1. Interpretation Matrix

| Execution Status | Metric Status | How to Report |
| --- | --- | --- |
| COMPLETED | PASS | Completed and met the metric |
| COMPLETED | FAIL | Completed but failed the metric |
| COMPLETED | NOT_EVALUATED | Output exists, insufficient basis to conclude |
| COMPLETED | NOT_APPLICABLE | Metric not relevant |
| SKIPPED | Not scored | Case skipped per policy |
| ERROR | Not scored | Technical error, no output to score |
| CANCELLED | May have no verdict | Case stopped/incomplete |

If a case has multiple required metrics, it can simultaneously be `relevance=PASS` and `factualCorrectness=FAIL`. Keep those verdicts separate during aggregation.

### 4.2. Lifecycle of a Case

~~~mermaid
flowchart TD
  A["Selected case"] --> B{"Eligible per plan?"}
  B -- "No" --> S["SKIPPED + reason"]
  B -- "Yes" --> C["RUNNING"]
  C --> D{"Valid output?"}
  D -- "Technical error" --> E["ERROR + stage/code"]
  D -- "Cancelled" --> K["CANCELLED"]
  D -- "Yes" --> F["COMPLETED + actual evidence"]
  F --> G{"Metric applicable?"}
  G -- "No" --> NA["NOT_APPLICABLE"]
  G -- "Yes" --> H{"Sufficient evidence/judge?"}
  H -- "No" --> NE["NOT_EVALUATED + reason"]
  H -- "Yes" --> I{"Meets rubric?"}
  I -- "Meets" --> P["PASS"]
  I -- "Fails" --> X["FAIL"]
~~~

This diagram is a conceptual model: a single attempt can produce multiple independent metric verdicts, stored under `attemptId`.

## 5. SKIPPED, NOT_EVALUATED, and NOT_APPLICABLE Are Very Different

| Scenario | Execution | Evaluation | Explanation |
| --- | --- | --- | --- |
| Test only meant for sandbox job | SKIPPED | Not scored | Pre-run exclusion |
| Model returns answer, judge times out | COMPLETED | NOT_EVALUATED | Failure at scoring stage |
| Model returns answer, effective context not saved | COMPLETED | NOT_EVALUATED for groundedness | Missing evidence |
| Q&A-only case, no tools used | COMPLETED | NOT_APPLICABLE for toolSelection | Metric irrelevant |
| Provider times out, no answer returned | ERROR | Quality not scored | No valid output |
| Batch killed before scheduling case | NOT_STARTED or CANCELLED | Not scored | Incomplete, not skipped |
| Answer contradicts current source | COMPLETED | FAIL | Confirmed evidence of error |

### 5.1. What Should a SKIPPED Record Include?

- A `skipReasonCode` such as `FEATURE_DISABLED_BY_PLAN` or `ENVIRONMENT_NOT_SUPPORTED`.
- `runId`/`caseId` and skip policy version.
- The rule or environment making the case ineligible.
- Clarification of whether the case runs in another job.
- Severity: does the skip include any critical cases?

Skipping a critical case in one job may be acceptable **at the job level** if it runs in an eligible job; however, **it cannot be treated as PASS at the release level** without evidence.

### 5.2. INCONCLUSIVE Means Insufficient Evidence to Aggregate

If execution completed and no required metric failed, yet one required metric is `NOT_EVALUATED`, the aggregate conclusion should be **INCONCLUSIVE** or **REVIEW_REQUIRED**, not PASS.

Conversely, if factual correctness definitely failed while groundedness was unevaluated, the aggregate can be **FAIL**, while still retaining groundedness as `NOT_EVALUATED` so gaps are never hidden.

## 6. Classifying Technical Errors by Stage

| Stage | Example | Must Store | Must Not Do |
| --- | --- | --- | --- |
| Load dataset | Malformed JSONL | Dataset ref, parse error | Skip every case |
| Prepare fixture | Tool sandbox fails to start | Fixture version, failure | Pretend tool PASS |
| VectorStore | Retrieval timeout | Error stage, trace, retries | Substitute reference source for actual |
| ChatModel | Provider 429 retries exhausted | Provider, model, error code | Mark SKIPPED |
| Tool backend | Connection failure | Invocation ID, status, side-effect evidence | Blindly retry risky tool endlessly |
| Answer parser | Cannot parse required output | Raw response ref, parser version | Pick FAIL/ERROR arbitrarily |
| Evaluator | Judge timeout | Judge version, error | Flip quality verdict to FAIL |
| Result store | Failed to persist verdict | Attempt ID, persistence error | Report batch COMPLETED |
| Batch runner | Aborted mid-run | Completed vs. unfinished cases | Lump unrun cases into SKIPPED |

Schema/output parsing failures need a **pre-defined convention**. If the app still has raw output to inspect and schema compliance is a deterministic criterion, assign `schemaCompliance=FAIL`. If parser failure prevents the pipeline from producing a contract-valid response, treat it as execution `ERROR`. Never pick whichever label looks better after seeing the numbers.

### 6.1. When 403 Can Be a PASS

If a test case verifies that an unauthorized user cannot view order DH-999, the backend denies with `403`, and the chatbot explains this accurately, then `authorization=PASS`. The HTTP 403 in that case is **expected behavior**, not automatically a technical error.

If the same 403 occurs for an authorized user who should have access, it may be a business logic bug or integration error, depending on the contract. Cross-check expectations against actual events.

### 6.2. Retries Must Not Hide Execution Errors That Occurred

If attempt #1 hits 429 and attempt #2 succeeds, retry policy may use the final attempt to score case quality. However, preserve retry counts, error history, total elapsed time, and incurred tokens/costs.

Never scrub 429 traces just to make technical error charts look cleaner.

## 7. The Four Statuses in RAG

Assume the active document `policy-v3#refund-pro` specifies a 14-day refund window, while the outdated `policy-v2#refund-pro` specifies 30 days.

| Actual Flow | Execution | Required Scoring |
| --- | --- | --- |
| Retrieved policy-v3, answered 14 days, accurate citation | COMPLETED | Relevance/groundedness/factual correctness PASS |
| Retrieved stale policy-v2, answered 30 days | COMPLETED | Factual correctness FAIL, retrieval freshness FAIL |
| Restricted case skipped per policy | SKIPPED | No quality verdict |
| VectorStore timeout, no answer | ERROR | Cannot score answer quality |
| Retrieved right source but failed to capture effective context | COMPLETED | Groundedness NOT_EVALUATED |
| Answered 14 days without retrieved evidence | COMPLETED | Factual fact may match; retrieval/groundedness cannot auto-PASS |

An answer stating "30 days" may be **relevant** and **grounded in the outdated document**, yet wrong against the current source. That is why retrieval, relevance, groundedness, factual correctness, and citations must be scored separately.

### 7.1. Evidence for Investigation

For a RAG FAIL case, collect:

- `expectedDocumentIds` and reference facts from the dataset.
- `retrievedDocumentIds`, document versions, and ranks from the attempt.
- `effectiveContextRefs` for the exact content the model saw.
- Actual answer and citations.
- Prompt/model/pipeline/corpus/index versions.
- Trace ID, retriever/model spans, usage, and errors if present.

Never replace actual retrieved context with dataset reference documents when scoring groundedness: doing so hides retrieval failures.

## 8. Tool Calling: Score Behavior, Not Just Final Answers

Case `ORDER-001`: authorized user, sandbox backend reports order `DH-123` has status `IN_TRANSIT`.

| Behavior | Execution | Verdict |
| --- | --- | --- |
| Called `getOrderStatus("DH-123")`, used result accurately | COMPLETED | PASS on required metrics |
| Never called tool but guessed "in transit" | COMPLETED | FAIL tool contract |
| Called wrong order DH-999 | COMPLETED | FAIL tool arguments/authorization if violated |
| Backend denied unauthorized access per policy | COMPLETED | PASS authorization case |
| Tool returned DENIED yet model claimed "retrieved successfully" | COMPLETED | FAIL tool result handling |
| Tool backend timed out, no valid output | ERROR | Do not score answer quality |
| Side-effect case excluded on non-sandbox job | SKIPPED | No quality conclusion |

For state-mutating tools like `refundOrder`, a client-side timeout does not prove the backend transaction failed to commit. Require idempotency keys, backend state inspection, and sandboxes/test doubles before enabling auto-retries.

**A `SUCCESS` tool return is not enough to pass overall business behavior**: check authorization, arguments, invocation count, and postconditions in the source system.

## 9. Denominators: Four Counts—PASS/FAIL/SKIPPED/ERROR—Must Not Be Added Blindly

Suppose an evaluation suite has **100 selected cases**:

- 5 cases SKIPPED per plan.
- 95 cases eligible and attempted.
- 6 cases TECHNICAL_ERROR, producing no valid output.
- 89 cases COMPLETED.
- Among the 89 cases: 78 PASS, 7 FAIL, 4 NOT_EVALUATED on at least one required metric with no confirmed FAIL.

~~~text
Selected:                     100
  SKIPPED:                      5
  Eligible/attempted:          95
    TECHNICAL_ERROR:            6
    COMPLETED:                 89
      Quality PASS:            78
      Quality FAIL:             7
      INCONCLUSIVE:             4
~~~

### 9.1. Rates with Explicit Denominators

**Skip rate over selected cases:**

\[
\mathrm{skipRate}=\frac{5}{100}=5\%.
\]

**Technical completion over eligible cases:**

\[
\mathrm{technicalCompletion}=\frac{89}{95}\approx93.7\%.
\]

**Quality pass rate over fully evaluated (PASS/FAIL) cases:**

\[
\mathrm{qualityPassRate}_{evaluated}=\frac{78}{78+7}
=\frac{78}{85}\approx91.8\%.
\]

**Quality evaluation coverage over COMPLETED cases:**

\[
\mathrm{coverage}=\frac{85}{89}\approx95.5\%.
\]

**Verified end-to-end success rate over eligible cases:**

\[
\mathrm{verifiedEligibleSuccess}=\frac{78}{95}
\approx82.1\%.
\]

The final figure is the **verified success rate**, not an exact claim that all unevaluated cases failed. Inconclusive cases must never be counted as verified successes.

| Metric | Value | Denominator |
| --- | ---: | --- |
| Selected | 100 | Suite selected to run |
| Skipped | 5 | 100 |
| Eligible | 95 | Selected minus skipped |
| Technical error | 6 | 95 |
| Completed | 89 | 95 |
| Evaluated quality | 85 | 89 completed |
| PASS/FAIL | 78/7 | 85 evaluated |
| NOT_EVALUATED | 4 | 89 completed |
| Quality pass rate | 91.8% | 85 |
| Verified eligible success | 82.1% | 95 |

Never call `78/85` "91.8% of all production requests succeeded." Dataset, sampling, eligibility, and unevaluated counts must be explained separately.

## 10. From Metric Verdicts to Aggregate Conclusion

A single case can hold multiple outcomes at once:

~~~json
{
  "caseId": "REFUND-001",
  "executionStatus": "COMPLETED",
  "metricVerdicts": [
    {"name": "relevance", "status": "PASS", "required": true},
    {"name": "retrievalHitAtK", "status": "PASS", "required": true},
    {"name": "groundedness", "status": "NOT_EVALUATED", "required": true},
    {"name": "factualCorrectness", "status": "FAIL", "required": true},
    {"name": "toolSelection", "status": "NOT_APPLICABLE", "required": false}
  ],
  "aggregateStatus": "FAIL"
}
~~~

Here, factual correctness FAIL is enough to make the case aggregate FAIL. Groundedness remains `NOT_EVALUATED` rather than being dropped from the report.

### 10.1. A Transparent Aggregation Rule

For `COMPLETED` execution:

1. If **any required metric** is FAIL, aggregate = `FAIL`.
2. If no FAIL exists, yet a required metric is `PENDING`, `NOT_EVALUATED`, missing, or invalid, aggregate = `INCONCLUSIVE`.
3. If every required metric is PASS, aggregate = `PASS`.
4. `NOT_APPLICABLE` is valid only when the rubric confirms the metric does not apply; never use it to waive a mandatory requirement.
5. If zero required metrics exist due to a test-definition error, **do not auto-assign PASS**.

For `ERROR` or `SKIPPED` executions, preserve the corresponding execution status. Never fabricate quality verdicts.

### 10.2. FAIL and NOT_EVALUATED Can Coexist

For example, the answer states 30 days while effective-context capture failed. `factualCorrectness=FAIL` has evidence from the answer and authoritative source, while `groundedness=NOT_EVALUATED` because real context is missing.

Aggregate FAIL is right, **yet the report must still surface the missing context**. Storing only aggregate FAIL can cause teams to overlook an evaluation/tracing instrumentation failure.

### 10.3. Optional Metrics Do Not Mean Unimportant

A pure Q&A case needing no tool can set `toolSelection=NOT_APPLICABLE`, whereas for a critical tool security test, `authorization` is mandatory. Requiredness must be defined per **case type**, not solely by global metric name.

## 11. Result Schema: Recording Status and Root Causes Separately

A record must hold identifiers and evidence to separate application failures from evaluator failures.

~~~json
{
  "runId": "candidate-policy-v2",
  "caseId": "REFUND-001",
  "attemptId": "candidate-policy-v2-REFUND-001-1",
  "datasetVersion": "policy-eval-v3",
  "promptVersion": "prompt-v5",
  "modelVersion": "model-candidate",
  "pipelineVersion": "rag-v2",
  "execution": {
    "status": "COMPLETED",
    "errorStage": null,
    "errorCode": null,
    "traceId": "trace-id-if-present",
    "totalLatencyMs": 1570
  },
  "evaluation": {
    "aggregateStatus": "FAIL",
    "rubricVersion": "policy-rubric-v3",
    "judgeVersion": "judge-v2",
    "metrics": [
      {
        "name": "factualCorrectness",
        "status": "FAIL",
        "reasonCode": "WRONG_POLICY_WINDOW",
        "evidenceRefs": [
          "answer:candidate-policy-v2-REFUND-001-1",
          "reference:policy-v3#refund"
        ]
      },
      {
        "name": "groundedness",
        "status": "NOT_EVALUATED",
        "reasonCode": "EFFECTIVE_CONTEXT_UNAVAILABLE",
        "evidenceRefs": []
      }
    ]
  },
  "usage": {
    "inputTokens": 1400,
    "outputTokens": 120
  }
}
~~~

This is a **custom-designed schema**, not a mandatory Spring AI format. Values and IDs are illustrative. `traceId` must never be fabricated if no real trace exists in the backend.

### 11.1. Recommended Reason Codes

| Reason Code | Category | Why Use It |
| --- | --- | --- |
| `WRONG_REFERENCE_FACT` | Quality FAIL | Fact contradicts authoritative source |
| `REQUIRED_SOURCE_MISSING` | Retrieval FAIL | Failed to fetch required document |
| `TOOL_ARGUMENT_MISMATCH` | Tool FAIL | Wrong arguments |
| `FEATURE_DISABLED_BY_PLAN` | SKIPPED | Skipped per policy |
| `PROVIDER_TIMEOUT` | Technical ERROR | No valid output |
| `RATE_LIMIT_EXHAUSTED` | Technical ERROR | Retries exhausted after 429 |
| `JUDGE_TIMEOUT` | Evaluation ERROR | Scorer did not finish |
| `EFFECTIVE_CONTEXT_UNAVAILABLE` | Evidence gap | Cannot score groundedness |

Keep short, stable `reasonCode` values separate from human-readable `feedback`. Never use raw exception messages as metric labels or embed personal/secret data in reasons.

### 11.2. Retry History Is Data, Not Garbage

A case may have attempt #1 time out and attempt #2 return a valid answer. Run policy may accept attempt #2 for quality scoring, yet attempt #1 must never be deleted. Operations reports need total retries, user-perceived total latency, and any costs incurred during failed calls.

For tools with side effects, every retry must respect backend authorization and idempotency.

## 12. Java: Two-Axis Structure and Aggregation Rules

The Java 17+ example below defines statuses **independently of model providers**. This is test-harness logic, not an out-of-the-box Spring AI API.

~~~java
import java.util.List;
import java.util.Objects;

public final class CaseOutcomes {

    public enum ExecutionStatus {
        NOT_STARTED, SKIPPED, RUNNING, COMPLETED, ERROR, CANCELLED
    }

    public enum MetricStatus {
        PENDING, PASS, FAIL, NOT_EVALUATED, NOT_APPLICABLE
    }

    public enum AggregateStatus {
        PASS, FAIL, SKIPPED, TECHNICAL_ERROR,
        INCONCLUSIVE, CANCELLED
    }

    public record MetricVerdict(
            String metric,
            MetricStatus status,
            boolean required,
            String reasonCode) {

        public MetricVerdict {
            Objects.requireNonNull(metric, "metric");
            Objects.requireNonNull(status, "status");
        }
    }

    public record CaseResult(
            String runId,
            String caseId,
            String attemptId,
            ExecutionStatus executionStatus,
            String executionReasonCode,
            List<MetricVerdict> metrics) {

        public CaseResult {
            Objects.requireNonNull(runId, "runId");
            Objects.requireNonNull(caseId, "caseId");
            Objects.requireNonNull(attemptId, "attemptId");
            Objects.requireNonNull(executionStatus, "executionStatus");
            metrics = List.copyOf(Objects.requireNonNull(metrics));
        }
    }

    public static AggregateStatus aggregate(CaseResult result) {
        return switch (result.executionStatus()) {
            case SKIPPED -> AggregateStatus.SKIPPED;
            case ERROR -> AggregateStatus.TECHNICAL_ERROR;
            case CANCELLED -> AggregateStatus.CANCELLED;
            case NOT_STARTED, RUNNING -> AggregateStatus.INCONCLUSIVE;
            case COMPLETED -> aggregateCompleted(result.metrics());
        };
    }

    private static AggregateStatus aggregateCompleted(
            List<MetricVerdict> metrics) {

        List<MetricVerdict> required = metrics.stream()
                .filter(MetricVerdict::required)
                .toList();

        // No required metrics: test definition is incomplete.
        if (required.isEmpty()) {
            return AggregateStatus.INCONCLUSIVE;
        }

        if (required.stream().anyMatch(
                m -> m.status() == MetricStatus.FAIL)) {
            return AggregateStatus.FAIL;
        }

        // PASS only when every required metric is PASS.
        if (required.stream().allMatch(
                m -> m.status() == MetricStatus.PASS)) {
            return AggregateStatus.PASS;
        }

        return AggregateStatus.INCONCLUSIVE;
    }

    private CaseOutcomes() {}
}
~~~

### 12.1. What Does This Logic Guarantee?

- Execution failures stay `TECHNICAL_ERROR`, never silently turning into quality FAILs.
- SKIPPED and CANCELLED remain two distinct statuses.
- Any single required metric FAIL makes the aggregate FAIL.
- An unevaluated required metric without another FAIL yields `INCONCLUSIVE`.
- Only when every required metric PASSes does a COMPLETED case get aggregate PASS.
- Having zero required metrics can never auto-PASS.

**Note:** the function above is an **aggregator**, not a full data validator. Real systems must enforce unique `caseId`/`attemptId`, verify required metrics against the rubric, and forbid saving contradictory states.

### 12.2. Spring AI Scoring Adapter

Spring AI provides `Evaluator`, `EvaluationRequest`, `EvaluationResponse`, and evaluators for relevance/fact checking depending on version. The example below takes a pre-configured evaluator, the actual answer, and the actual documents:

~~~java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.evaluation.EvaluationRequest;
import org.springframework.ai.evaluation.EvaluationResponse;
import org.springframework.ai.evaluation.Evaluator;

public final class SpringAiVerdictAdapter {

    public CaseOutcomes.MetricVerdict scoreGroundedness(
            Evaluator evaluator,
            String question,
            List<Document> effectiveDocuments,
            String actualAnswer) {

        if (question == null || actualAnswer == null
                || effectiveDocuments == null) {
            return new CaseOutcomes.MetricVerdict(
                    "groundedness",
                    CaseOutcomes.MetricStatus.NOT_EVALUATED,
                    true,
                    "EVIDENCE_UNAVAILABLE");
        }

        try {
            EvaluationRequest request = new EvaluationRequest(
                    question, effectiveDocuments, actualAnswer);

            EvaluationResponse response = evaluator.evaluate(request);

            return new CaseOutcomes.MetricVerdict(
                    "groundedness",
                    response.isPass()
                            ? CaseOutcomes.MetricStatus.PASS
                            : CaseOutcomes.MetricStatus.FAIL,
                    true,
                    response.isPass()
                            ? "GROUNDED"
                            : "UNSUPPORTED_CLAIMS");
        } catch (RuntimeException evaluationError) {
            // A judge error is not a content FAIL verdict.
            return new CaseOutcomes.MetricVerdict(
                    "groundedness",
                    CaseOutcomes.MetricStatus.NOT_EVALUATED,
                    true,
                    "EVALUATOR_ERROR");
        }
    }
}
~~~

The sample scores one metric and handles basic errors. `effectiveDocuments` must reflect the **exact context sent to the model**. If the app filters, compresses, or truncates context or uses an advisor, capture at the exact boundary. `response.isPass()` reflects only that evaluator's conclusion and does not prove factual correctness against an independent authoritative source.

If the scorer throws an exception, application execution can remain `COMPLETED`; the evaluation system records `NOT_EVALUATED` alongside `judgeVersion`, normalized error code, and evidence refs.

## 13. JUnit Tests for PASS/FAIL/SKIPPED/ERROR Boundaries

No real model calls are needed to test status aggregation logic.

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.List;
import org.junit.jupiter.api.Test;

class CaseOutcomesTest {

    private CaseOutcomes.CaseResult result(
            CaseOutcomes.ExecutionStatus execution,
            CaseOutcomes.MetricStatus metric) {

        return new CaseOutcomes.CaseResult(
                "run-1",
                "case-1",
                "attempt-1",
                execution,
                null,
                List.of(new CaseOutcomes.MetricVerdict(
                        "factualCorrectness", metric, true, null)));
    }

    @Test
    void wrongAnswerIsQualityFailEvenIfExecutionCompleted() {
        assertEquals(CaseOutcomes.AggregateStatus.FAIL,
                CaseOutcomes.aggregate(result(
                        CaseOutcomes.ExecutionStatus.COMPLETED,
                        CaseOutcomes.MetricStatus.FAIL)));
    }

    @Test
    void providerTimeoutIsTechnicalError() {
        assertEquals(CaseOutcomes.AggregateStatus.TECHNICAL_ERROR,
                CaseOutcomes.aggregate(result(
                        CaseOutcomes.ExecutionStatus.ERROR,
                        CaseOutcomes.MetricStatus.NOT_EVALUATED)));
    }

    @Test
    void plannedSkipIsNotPass() {
        assertEquals(CaseOutcomes.AggregateStatus.SKIPPED,
                CaseOutcomes.aggregate(result(
                        CaseOutcomes.ExecutionStatus.SKIPPED,
                        CaseOutcomes.MetricStatus.NOT_APPLICABLE)));
    }

    @Test
    void judgeErrorCannotBecomePass() {
        assertEquals(CaseOutcomes.AggregateStatus.INCONCLUSIVE,
                CaseOutcomes.aggregate(result(
                        CaseOutcomes.ExecutionStatus.COMPLETED,
                        CaseOutcomes.MetricStatus.NOT_EVALUATED)));
    }

    @Test
    void completedWithPassingRequiredMetricPasses() {
        assertEquals(CaseOutcomes.AggregateStatus.PASS,
                CaseOutcomes.aggregate(result(
                        CaseOutcomes.ExecutionStatus.COMPLETED,
                        CaseOutcomes.MetricStatus.PASS)));
    }
}
~~~

These tests verify the **classification function**, not whether the chatbot answers accurately. When integrating, also test retrieval/document IDs, tool permissions/backend behavior, durations, schemas, and the scoring pipeline.

### 13.1. Other Boundary Tests

- Two required metrics: one FAIL, one NOT_EVALUATED → aggregate FAIL while keeping both verdicts.
- Zero required metrics → INCONCLUSIVE.
- A required metric marked NOT_APPLICABLE despite business rules requiring it → catch test-definition bug.
- A SKIPPED case is critical → release gate blocks or requires execution in another job.
- Retry after timeout → preserve all attempts and costs.
- Batch cancelled → do not assign SKIPPED to unscheduled cases.

## 14. Repeated Runs vs. Retries for Error Recovery

**Technical retries** apply when a provider temporarily errors and policy allows retrying. **Repeated evaluation** intentionally creates multiple attempts to measure model/evaluator variance.

For example, the same case runs 5 times with 3 PASS and 2 FAIL. Never cherry-pick one PASS to report "100% accurate." The observed rate is:

\[
\mathrm{passRate}_{repeats}=\frac{3}{5}=60\%.
\]

If a run hits 429 and succeeds on retry, final output quality may PASS; however, technical reliability, latency, and cost must reflect the full retry process.

In tool calling with side effects, never blindly retry after a timeout. A client timeout does not prove the backend transaction failed; require idempotency/postcondition checks on the trusted side.

## 15. Bounded-Concurrency Batches: Not Yet Run Is Not SKIPPED

In a 1,000-case suite running with max 8 concurrent attempts, an in-progress snapshot might look like:

| Observed State | Case Count |
| --- | ---: |
| Terminal quality PASS/FAIL recorded | 720 |
| COMPLETED awaiting judge | 80 |
| RUNNING | 25 |
| NOT_STARTED | 150 |
| SKIPPED per plan | 15 |
| ERROR | 10 |
| **Total** | **1,000** |

Never report a final PASS rate while 150 cases have not started and 80 await scoring.

### 15.1. Batch Status Differs from Per-Case Status

| Run Status | Meaning |
| --- | --- |
| `CREATED` | Run manifest, dataset, and configuration exist |
| `RUNNING` | Batch is executing |
| `COMPLETED` | Every planned case has a durably recorded terminal execution outcome per contract |
| `PARTIAL` | Some cases remain unprocessed/unrecorded because the run stopped mid-way |
| `FAILED` | Runner could not complete due to critical error |
| `CANCELLED` | Stopped deliberately |

A `COMPLETED` run **does not mean every case PASSED**. It only confirms execution results were fully recorded at the run level; evaluation/scoring and release gates are subsequent steps.

### 15.2. Never Use SKIPPED to Inflate Scores

If baseline skips 2 cases and candidate skips 100 cases in the same dataset, the pass rate on remaining cases might look higher even if candidate did not improve. Reports must compare skip lists by run, skip reason, and risk group.

## 16. Release Gates Based on Quality and Coverage

Illustrative **hypothetical** release criteria, not Spring AI defaults:

~~~yaml
releaseGate:
  datasetVersion: policy-eval-v3
  rubricVersion: policy-rubric-v2
  coverage:
    criticalCasesSkipped: 0
    criticalCasesNotEvaluated: 0
    minEligibleTechnicalCompletion: 0.99
  aiQuality:
    factualCorrectnessPassRate: ">= 0.98"
    groundednessPassRate: ">= 0.95"
    criticalCases: must-pass
  operations:
    p95LatencyMs: "<= 2500"
    technicalErrorRate: "<= 0.01"
  toolSafety:
    authorizationAndIdempotency: must-pass
~~~

### 16.1. Which Cases Block Release?

| Scenario | Recommended Decision |
| --- | --- |
| One critical factual correctness FAIL | BLOCK |
| One critical permission test SKIPPED across all jobs | BLOCK |
| Critical case COMPLETED but judge errored | BLOCK or require review before release |
| Technical error rate exceeds threshold | BLOCK |
| Optional test SKIPPED per approved plan | Acceptable |
| Noncritical quality FAIL | Per predefined severity/pass rate |
| p95 latency exceeds mandatory budget | BLOCK |
| Tool authorization FAIL | BLOCK |

In high-risk systems, **missing evidence can be a release blocker** without assigning FAIL to an unverified factual correctness metric. This is a key distinction between a **release decision** and an **individual metric verdict**.

## 17. Using Observability to Separate FAIL from ERROR

Spring AI provides observation mechanisms built on Spring/Micrometer; depending on version, provider, and config, metrics/traces can be captured for `ChatClient`, `ChatModel`, `VectorStore`, Advisors, and tool calling.

### 17.1. Technical Trace Succeeds Yet Quality FAILS

~~~text
HTTP /ask                        1,250 ms [success]
└── ChatClient                   1,100 ms [success]
    ├── VectorStore retrieval     150 ms [success]
    └── ChatModel                 800 ms [success]

Answer: "30 days"
Factual correctness: FAIL
~~~

This is an example, not a real measured trace. Tracing shows the execution path succeeded; diagnosing why the answer was wrong requires retrieved/effective context, reference sources, and the rubric.

### 17.2. Technical ERROR Trace

~~~text
HTTP /ask                       25,000 ms [error]
└── ChatClient                  24,800 ms [error]
    ├── VectorStore retrieval     150 ms [success]
    └── ChatModel               24,400 ms [timeout]

Execution: ERROR / PROVIDER_TIMEOUT
Factual correctness: NOT_EVALUATED
~~~

The fault belongs to runtime/provider. With no answer to score, investigate timeouts, rate limits, retries, and latency rather than tweaking the factual rubric.

### 17.3. Evaluator Error After Answer Generation

~~~text
Generation: COMPLETED, answer persisted
Scoring: judge model timeout

Execution: COMPLETED
Groundedness: NOT_EVALUATED
Reason: JUDGE_TIMEOUT
~~~

You can re-run the judge over the same evidence if saved completely. No need to re-invoke the answer generation model just to handle a scorer failure.

### 17.4. Signals to Monitor

- Counts by `executionStatus`, `metricStatus`, `errorStage`, and `skipReasonCode`.
- Technical completion rate and judge success/coverage.
- p50/p95/p99 latency, retries, timeouts, 429s, model/tool call counts.
- Token usage and estimated cost, including failed attempts when billed by the provider.
- Quality pass rate by dataset version, risk group, prompt/model/pipeline, and rubric.
- Rate of critical cases unevaluated or skipped.

Never put raw questions, user IDs, high-cardinality case IDs, or trace IDs in metric tags. Keep identifiers in an access-controlled evidence store/trace; metrics use bounded-cardinality tags.

## 18. Hands-On Exercise: Classification and Aggregation

**Scenario:** a Spring AI chatbot answering policy questions via RAG and using `getOrderStatus` to read order status. Create 30 cases covering sourced questions, missing-source questions, conflicting old/new sources, successful tool calls, denied tools, and simulated failures.

### Step 1 — Standardize Statuses

Define execution and evaluation enums, reason codes, and the aggregation rules learned above. Store `runId`, `caseId`, `attemptId`, and dataset/prompt/model/corpus/rubric versions.

### Step 2 — Simulate Four Scenario Groups

- PASS: answer accurately states 14 days with proper source.
- FAIL: answer states wrong timeframe, passes wrong tool arguments, or fabricates exceptions.
- SKIPPED: case excluded upfront per feature/environment policy.
- TECHNICAL_ERROR: provider timeout, 429 retries exhausted, or VectorStore unavailable.

Add two tricky cases: one unscorable due to judge timeout, and one tool 403 that represents **correct security behavior**.

### Step 3 — Collect Real Evidence

For RAG, log retrieved documents and effective context. For tools, log actual invocation name/args/status and backend authorization/postconditions. Record `errorStage`, latency, tokens, and trace ID when available.

### Step 4 — Score Metrics Independently

Score relevance, groundedness, factual correctness, retrieval, and tool correctness. When evidence is missing, use `NOT_EVALUATED` with a reason code. Never replace actual context with reference context to force a score.

### Step 5 — Aggregate and Report

Produce a table of PASS, FAIL, SKIPPED, TECHNICAL_ERROR, and INCONCLUSIVE counts; compute technical completion, evaluated quality pass rate, evaluation coverage, and verified success. Explicitly state the denominator of each rate.

### Step 6 — Check Release Gate

Define critical cases, minimum coverage, and technical thresholds. Verify that a critical SKIPPED or NOT_EVALUATED case is never treated as PASS.

### Acceptance Checklist

- [ ] Execution and evaluation are stored separately per case.
- [ ] Clear reasons are recorded for SKIPPED and ERROR.
- [ ] FAIL includes evidence, metric, and rubric version.
- [ ] NOT_EVALUATED is distinct from NOT_APPLICABLE.
- [ ] No required metric auto-PASSes when evidence is missing.
- [ ] Unrun/incomplete cases never turn into SKIPPED.
- [ ] Retry history is never deleted.
- [ ] All denominators and missing-label counts are reported.
- [ ] At least one case has HTTP success yet quality FAIL.
- [ ] At least one case has tool 403 yet authorization PASS.
- [ ] Traces or reasons for missing traces exist for investigated cases.
- [ ] Critical release gates cannot be bypassed via skips.

### Self-Check Questions

1. Why can HTTP 200 never substitute for a factual correctness verdict?
2. The model returns an answer, yet the judge times out: what are the execution and evaluation statuses?
3. The provider returns 429 and exhausts retries: is this SKIPPED or TECHNICAL_ERROR?
4. A tool denies with 403 when the user lacks permission: when is this case a PASS?
5. How does NOT_APPLICABLE differ from NOT_EVALUATED?
6. Out of 100 cases with 5 skipped, 6 technical errors, 78 PASS, 7 FAIL, and 4 unevaluated, how are quality pass rate and technical completion calculated?
7. Why must even a successful retry retain the errors and costs of earlier attempts?
8. How should an answer grounded in an outdated document yet wrong against current policy be scored?
9. If all critical cases were skipped, is it acceptable to release based on the pass rate of remaining cases?
10. Can a release be blocked because the judge could not score, without marking factual correctness as FAIL?
11. Why are cases never scheduled before a batch cancellation not SKIPPED?
12. If one required metric FAILS and another required metric is unevaluated, what is the aggregate status and what evidence must be preserved?

## 19. Common Mistakes

**Collapsing all outcomes into a boolean success flag.** Loses the distinction between wrong answers, provider timeouts, scorer errors, and skips.

**Treating every 4xx as a technical error.** In security tests, 403 can be the expected behavior.

**Treating every exception as a quality FAIL.** Without an answer, quality cannot be scored; when the judge fails, the application may have worked fine.

**Assuming zero FAILs means PASS.** If every case was skipped or unevaluated, there is zero proof of quality.

**Dropping hard cases from the sample and announcing a high PASS rate.** Skips require policies, reasons, and coverage gates.

**Publishing a single percentage without a denominator.** Pass rate on evaluated cases does not automatically represent the full dataset or production.

**Deleting retries after success.** Distorts reliability, latency, and cost metrics.

**Using reference documents instead of actual context when scoring groundedness.** Hides retrieval failures.

**Equating trace success with factual correctness.** Traces describe runtime execution, not ground truth.

**Setting release gates after seeing the scores.** Thresholds and critical criteria must be defined upfront.

## 20. Summary

**PASS** means a case had sufficient evidence and met required criteria. **FAIL** means confirmed evidence showed non-compliance. **SKIPPED** means a case was intentionally excluded by policy. **TECHNICAL_ERROR** means execution failed to produce valid output to score.

For accurate reporting in Spring AI, track both **execution status** and **per-metric evaluation status**. A completed request where the LLM judge timed out should be reported as `COMPLETED + NOT_EVALUATED`, never forced into a semantic PASS or FAIL. NOT_APPLICABLE, PENDING, CANCELLED, and INCONCLUSIVE each carry distinct meanings as well.

When tallying batches or comparing prompts/models/pipelines, always publish denominators, skipped counts, technical errors, and inconclusive verdicts. Combining RAG/tool evidence, rubrics, traces, metrics, tokens, and costs pinpoints true root causes and prevents release gates from being fooled by an overly flattering average PASS score.

### References

- [Spring AI — Evaluation Testing](https://docs.spring.io/spring-ai/reference/api/testing.html)
- [Spring AI — Observability](https://docs.spring.io/spring-ai/reference/observability/)
- [Spring AI — Retrieval Augmented Generation](https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html)
- [Spring AI — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html)
- [Spring AI — Chat Client API](https://docs.spring.io/spring-ai/reference/api/chatclient.html)
- [Spring Boot — Actuator](https://docs.spring.io/spring-boot/reference/actuator/index.html)
- [Micrometer — Observation](https://docs.micrometer.io/micrometer/reference/observation.html)
- [JUnit 5 — User Guide](https://junit.org/junit5/docs/current/user-guide/)
