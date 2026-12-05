# Isolating Evaluation System Errors from Quality Results

> **Chapter:** Custom Evaluators  
> **Module:** `SPRING_AI_EVALUATION_OBSERVABILITY` — evaluating Spring AI applications using datasets, relevancy, fact checking, and RAG/tool-calling testing; while using metrics, traces, cost, and latency to diagnose quality degradation across prompt, model, and pipeline versions.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **low-quality application responses** from **evaluator system failures unable to reach a verdict**.
2. Design evaluation outcomes with `PASS`, `FAIL`, `NOT_APPLICABLE`, and `ERROR`; know when to add an orchestration-level `NOT_RUN` status.
3. Classify timeouts, rate limits, missing evidence, judge response parsing errors, misconfigurations, and genuine RAG/tool-calling quality failures.
4. Build Java code wrapping Spring AI's `Evaluator`, enforcing deadlines, catching errors at the right layer, and returning structured results without turning `ERROR` into `FAIL`.
5. Compute **quality pass rate**, **evaluation coverage**, **evaluation error rate**, and release-gating thresholds separately.
6. Combine error records with metrics, traces, tokens, cost, and latency to resolve root causes and compare versions fairly.

## 1. The Problem: A Single `false` Result Can Hide Very Different Situations

Consider a RAG assistant test: the user asks about the refund window, the authoritative source states **7 business days**, and the application answers "14 days." If the evaluator runs normally and catches the discrepancy, that is a **quality FAIL**.

However, if the evaluator calls an LLM judge and receives HTTP 429, hits a timeout, or cannot read the document snapshot, we **have not proven** whether the answer is right or wrong. That is an **evaluation system ERROR**.

Collapsing both into `pass = false` causes multiple issues:

- Dashboards may report declining model quality when the actual fault is judge quota exhaustion.
- Candidate B may look worse than A simply because B's run experienced more timeouts.
- Conversely, dropping all evaluation errors from statistics without reporting coverage makes reports look artificially strong.
- Release gates may approve a release without ever verifying high-risk cases.

**Core idea:** An evaluator pipeline must answer two independent questions: "**Did the evaluation actually run to completion?**" and, **if so**, "**did the response pass?**"

| Situation | Quality Verdict Available? | Appropriate Status | Example |
|---|---|---|---|
| Evaluated successfully, satisfies condition | Yes | `PASS` | JSON matches schema, citations match sources |
| Evaluated successfully, violates condition | Yes | `FAIL` | Model returns wrong number of days, unauthorized tool call |
| Policy determines criterion is irrelevant | Not needed | `NOT_APPLICABLE` | Zero tool activity and case requires no tools |
| Needed evaluation, but evaluator or evaluation data failed | Not yet | `ERROR` | Judge timeout, missing snapshot, lost tool trace |
| Scheduler has not reached the check yet or intentionally skipped it | Not executed | `NOT_RUN` at orchestration layer | Judge step skipped after a hard gate FAILED |

**`NOT_RUN` does not mean `NOT_APPLICABLE`**. `NOT_APPLICABLE` should only come from policy and trusted data, whereas `NOT_RUN` reflects scheduler state and must be recorded separately for complete reporting.

### 1.1. Relationship with the Spring AI API

Spring AI provides `org.springframework.ai.evaluation.Evaluator`, taking `EvaluationRequest` and returning `EvaluationResponse`. Responses typically expose `isPass()`, `getScore()`, `getFeedback()`, and `getMetadata()`.

`EvaluationResponse` works well for **completed PASS/FAIL verdicts**. To reliably represent `ERROR` or `NOT_APPLICABLE`, applications should define an **outer outcome wrapper** rather than overloading `isPass() = false` for every failure mode.

Example:

```text
EvaluationRequest
    |
    v
Spring AI Evaluator  -- returns EvaluationResponse -->  PASS or FAIL
    |
    +-- exception / timeout / infra fault ------------>  ERROR (orchestrator)

Applicability policy confirms no check needed -------->  NOT_APPLICABLE
Scheduler has not executed task ---------------------->  NOT_RUN
```

In multi-dimensional evaluation systems, store **per-criterion outcomes** and evaluation-process statuses, not just a single aggregate score.

## 2. Separating Application Faults from Evaluator Faults

The most important boundary is **what is actually being measured**.

| Scenario | What Is Being Measured | Appropriate Status | Reason |
|---|---|---|---|
| Model returns JSON missing a brace; output parser runs normally | **Application** JSON contract | `FAIL` | Output violated contract |
| Valid JSON missing a required field | **Application** JSON contract | `FAIL` | Deterministic rule detected violation |
| **Evaluation system's** parser hits a config error and cannot run the validator | Test infrastructure | `ERROR` | Cannot yet judge the output |
| LLM judge returns text that fails to parse against the verdict schema | **Judge** infra/format | `ERROR` | Judge verdict is invalid |
| Judge returns a valid verdict that claims contradict sources | Application groundedness | `FAIL` | Valid evaluation verdict obtained |
| RAG context captured completely, confirming retrieval returned 0 docs; model fabricates answer | Groundedness / abstention | `FAIL` per policy | Sufficient evidence that application was not allowed to assert claims |
| Failed to capture RAG context; unknown whether model saw any documents | Evaluation system | `ERROR` | Mandatory evidence missing |
| Tool genuinely executed without authorization | Tool policy | `FAIL` | Trusted event proves violation |
| Failed to capture tool execution record despite mandatory tool check | Capture/evaluation system | `ERROR` | Cannot infer "no tool called" |
| Pure Q&A case requiring no tools and runtime confirms zero calls | Applicability rule | `NOT_APPLICABLE` | No target behavior to evaluate per chosen policy |

A 500 error from a tool invoked by the application is **not automatically** an evaluator `ERROR`: if runtime records the tool failing yet the model still claims "operation succeeded," the evaluator can report a **truthfulness FAIL**. Conversely, if the tool event itself was lost, evidence is insufficient to conclude—only then is it an evaluation `ERROR`.

### 2.1. Missing Data Does Not Always Mean the Same Thing

For RAG, explicitly capture both states:

```json
{
  "retrievalCaptured": true,
  "providedDocumentIds": [],
  "caseId": "rag-no-evidence-001"
}
```

This is evidence that **zero documents were supplied to the model**. If the model still makes source-dependent claims, it can FAIL per rubric.

```json
{
  "retrievalCaptured": false,
  "providedDocumentIds": null,
  "caseId": "rag-capture-lost-002"
}
```

This is a **capture error**; never treat null as an empty array to penalize the model. Whenever an evaluator requires this context, the status must be `ERROR` with a code like `MISSING_RAG_EVIDENCE`.

For tool calling, likewise distinguish `toolEvents = []` with `toolTraceCaptured = true` from `toolEvents = null` or incomplete capture.

## 3. Classifying ERROR Root Causes with Stable Codes

Never store only vague messages like "Something went wrong." Every ERROR needs a `reasonCode`, stage, retryability, and link to access-controlled traces/logs.

| Suggested `reasonCode` | Stage | Example Cause | Handling Direction |
|---|---|---|---|
| `EVALUATOR_TIMEOUT` | Judge/runtime | Judge exceeded deadline | Bounded retry, measure latency, check provider |
| `JUDGE_RATE_LIMITED` | Provider | Judge returned 429 | Backoff/jitter, throttle concurrency, check quota |
| `JUDGE_UNAVAILABLE` | Provider/network | 503, connection failure | Bounded retry, circuit breaker if needed |
| `INVALID_JUDGE_RESPONSE` | Parsing judge output | Judge failed to return valid verdict schema | Inspect judge prompt/schema/parser |
| `INVALID_JUDGE_SCORE` | Score normalization | `NaN`, `Infinity`, out of `[0,1]`, or wrong scale | Check evaluator version, adapter, and contract |
| `MISSING_RAG_EVIDENCE` | Capture | Lost `providedContext` | Fix capture pipeline; do not arbitrarily re-query |
| `MISSING_TOOL_TRACE` | Capture | Lost tool execution events | Fix trace/runtime instrumentation |
| `MISSING_REFERENCE_SNAPSHOT` | Reference data | Missing matching-version business record | Persist snapshots and verify source |
| `EVIDENCE_INTEGRITY_FAILED` | Evidence store | Byte hash mismatches receipt | Block re-scoring, investigate storage |
| `POLICY_VERSION_MISMATCH` | Orchestration | Rubric version or hash differs from expected | Pin policy; never mix yardsticks |
| `EVALUATOR_CONFIG_ERROR` | Initialization | Missing API key, incompatible schema | Fix config; do not blindly retry |
| `EVALUATOR_REJECTED` | Backpressure | Queue full, resource limit reached | Shed load, prioritize cases, tune capacity |
| `EVALUATION_INTERRUPTED` | Scheduling | Job canceled, worker stopped | Record state and reason, reschedule properly |

Reason codes form a **stable interface for machines and reports**. Never embed internal provider details, user payloads, keys, or customer data inside `reasonCode`; keep sensitive diagnostic data in ACL-protected logs/traces.

### 3.1. When Should `FAIL` Be Used Instead of `ERROR`?

Ask: "Without calling any further evaluation service, do I already have enough trustworthy data to prove a violation?"

- Model emits `{"amount":"100"}` when schema requires a number: JSON parser + schema validator ran normally ⇒ **FAIL**.
- Parser rejects invalid JSON **from the model**: that is a contract violation ⇒ **FAIL**, not an evaluator fault.
- Parser fails to initialize because the validator library is incompatible ⇒ **ERROR**.
- Tool record proves cancellation occurred without confirmation ⇒ **FAIL**.
- Tool record does not exist because the trace exporter broke ⇒ **ERROR**.
- LLM judge returns a valid `isPass = false` ⇒ **FAIL**; judge HTTP times out ⇒ **ERROR**.

Never let the model declare "my mistake is an ERROR." Classify strictly from **captured inputs**, component responsibilities, and published contracts.

## 4. Designing a Guarded Evaluation Pipeline

A scalable design typically separates three layers:

1. **Capture and verify evidence:** collect raw answer, supplied RAG documents, business snapshots, tool events, and prompt/model/pipeline versions.
2. **Run criterion evaluators:** select applicable criteria, verify required inputs exist, invoke deterministic evaluators or LLM judges, and manage deadlines/exceptions/retries.
3. **Aggregate and publish:** persist per-criterion outcomes, separate PASS/FAIL/N/A/ERROR, enforce hard gates, compute coverage, and link metrics/traces.

```mermaid
flowchart TD
  A["Case + application run"] --> B{"Required evaluation evidence complete?"}
  B -->|No| C["ERROR: evidence/capture"]
  B -->|Yes| D{"Criterion applicable?"}
  D -->|No| E["NOT_APPLICABLE"]
  D -->|Yes| F["Invoke Evaluator with deadline"]
  F --> G{"Valid verdict returned?"}
  G -->|No| H["ERROR: judge/config/timeout"]
  G -->|Yes| I{"Meets criterion?"}
  I -->|Yes| J["PASS"]
  I -->|No| K["FAIL"]
  C --> L["Per-criterion result"]
  E --> L
  H --> L
  J --> L
  K --> L
  L --> M["Aggregation / release gates"]
  M --> N["Quality report + coverage + traces"]
```

Where applicability and evidence checks happen can depend on the criterion: e.g., you do not need tool traces to score text relevancy, yet if tool policy is mandatory, a missing tool trace must yield ERROR. **Do not let one unrelated fault block every criterion**: each criterion should declare the exact evidence inputs it requires.

### 4.1. Does the Test Run Dataset Hold Enough Information?

```yaml
caseId: refund-042
datasetVersion: support-rag-v5
promptVersion: refund-prompt-v7
modelVersion: model-c
pipelineVersion: rag-v4
runId: app-run-042
question: "How long does a refund request take?"
rawAnswer: "Within 14 business days [doc:refund-policy-v3]."
ragExpected: true
retrievalCaptured: true
providedContext:
  - documentId: refund-policy-v3
    content: "Refunds within 7 business days."
    sourceVersion: 3
toolTraceCaptured: true
toolEvents: []
traceId: example-trace-id
```

This is an illustrative application-designed format, not a default framework YAML format. When captured completely as above, a fact-checking evaluator can detect a **quality FAIL**. If `providedContext` is missing due to a capture fault, it must return `ERROR`; never substitute "guessed" context or look up external Internet sources.

## 5. Java: Wrapping `Evaluator` with Timeouts and Four-State Outcomes

The pattern below uses an application-supplied `ExecutorService`, submits one task per criterion, and enforces a deadline. It prevents turning judge exceptions into `FAIL`. This is a **wrapper layer**, not a replacement for existing Spring AI evaluators.

### 5.1. Java 17+ Code: `ResilientCriterionRunner`

```java
import java.time.Duration;
import java.util.Objects;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Future;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

import org.springframework.ai.evaluation.EvaluationRequest;
import org.springframework.ai.evaluation.EvaluationResponse;
import org.springframework.ai.evaluation.Evaluator;

public final class ResilientCriterionRunner {

    public enum Status {
        PASS, FAIL, NOT_APPLICABLE, ERROR
    }

    public record CriterionResult(
            String criterionId,
            Status status,
            Double score,
            String reasonCode,
            String feedback) {

        public CriterionResult {
            if (criterionId == null || criterionId.isBlank()) {
                throw new IllegalArgumentException("Missing criterionId");
            }
            Objects.requireNonNull(status);
            Objects.requireNonNull(reasonCode);
            Objects.requireNonNull(feedback);
            boolean hasVerdict = status == Status.PASS || status == Status.FAIL;
            if (hasVerdict != (score != null)) {
                throw new IllegalArgumentException(
                        "PASS/FAIL requires score; N/A/ERROR must use null");
            }
            if (score != null && (!Double.isFinite(score)
                    || score < 0 || score > 1)) {
                throw new IllegalArgumentException(
                        "score must be finite and in [0,1]");
            }
        }
    }

    private final ExecutorService executor;

    public ResilientCriterionRunner(ExecutorService executor) {
        this.executor = Objects.requireNonNull(executor);
    }

    // applicable is determined from trusted policy/dataset,
    // NOT a flag self-reported by the model in its response.
    public CriterionResult run(
            String criterionId,
            boolean applicable,
            EvaluationRequest request,
            Evaluator evaluator,
            Duration timeout) {

        if (!applicable) {
            return new CriterionResult(
                    criterionId, Status.NOT_APPLICABLE, null,
                    "CRITERION_NOT_APPLICABLE",
                    "Criterion is outside case scope per policy.");
        }

        if (request == null || evaluator == null) {
            return error(criterionId, "MISSING_EVALUATION_INPUT",
                    "Missing required request or evaluator.");
        }

        if (timeout == null || timeout.isZero()
                || timeout.isNegative() || timeout.toMillis() == 0) {
            return error(criterionId, "INVALID_TIMEOUT_CONFIG",
                    "Invalid evaluation deadline.");
        }

        Future<EvaluationResponse> future;
        try {
            future = executor.submit(() -> evaluator.evaluate(request));
        }
        catch (RejectedExecutionException ex) {
            return error(criterionId, "EVALUATOR_REJECTED",
                    "Evaluation runner is overloaded.");
        }

        try {
            EvaluationResponse response =
                    future.get(timeout.toMillis(), TimeUnit.MILLISECONDS);

            if (response == null) {
                return error(criterionId, "JUDGE_NO_RESPONSE",
                        "Evaluator returned no verdict.");
            }

            // This pattern assumes evaluator normalized score to [0,1].
            // If an API/version uses a different scale, add a dedicated adapter.
            double score = response.getScore();
            if (!Double.isFinite(score) || score < 0 || score > 1) {
                return error(criterionId, "INVALID_JUDGE_SCORE",
                        "Score does not conform to declared scale.");
            }

            return new CriterionResult(
                    criterionId,
                    response.isPass() ? Status.PASS : Status.FAIL,
                    score,
                    response.isPass() ? "EVALUATOR_PASS" : "EVALUATOR_FAIL",
                    response.getFeedback() == null
                            ? "Evaluator provided no feedback."
                            : response.getFeedback());
        }
        catch (TimeoutException ex) {
            future.cancel(true);
            return error(criterionId, "EVALUATOR_TIMEOUT",
                    "Evaluator exceeded allowed time.");
        }
        catch (InterruptedException ex) {
            future.cancel(true);
            Thread.currentThread().interrupt();
            return error(criterionId, "EVALUATION_INTERRUPTED",
                    "Evaluation task was interrupted.");
        }
        catch (ExecutionException ex) {
            return error(criterionId, "EVALUATOR_EXECUTION_ERROR",
                    "Evaluator encountered an error during execution.");
        }
    }

    private static CriterionResult error(
            String criterionId, String reasonCode, String feedback) {
        return new CriterionResult(
                criterionId, Status.ERROR, null, reasonCode, feedback);
    }
}
```

**Code assumptions:**

- `Evaluator` is initialized by the application using the matching Spring AI version; `EvaluationRequest` carries the question, context `Document` items, and response from that exact run.
- `response.getScore()` uses `[0,1]`. If an evaluator returns binary labels or a different scale, add a semantically accurate adapter instead of imposing arbitrary thresholds.
- `applicable` comes from policy, never from a model-emitted flag. Mandatory source-capture failures must be caught before calling `run()`.
- Sensitive exception details must never leak verbatim into `feedback`. Authorized loggers/tracers can record exceptions and trace IDs separately.
- `Future.cancel(true)` **does not guarantee** aborting an in-flight HTTP request to a provider or refunding tokens/cost. Pair deadlines with client/provider timeouts.

### 5.2. Executors Must Be Resource-Bounded

Never create an unbounded thread pool or queue for every evaluation query. In production applications:

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

var executor = new ThreadPoolExecutor(
        4, 4,
        0, TimeUnit.MILLISECONDS,
        new ArrayBlockingQueue<>(32),
        new ThreadPoolExecutor.AbortPolicy());

var runner = new ResilientCriterionRunner(executor);

// Executor follows application lifecycle: shut down when service stops.
// Never call shutdown while evaluation tasks are still active.
```

With a bounded queue, `RejectedExecutionException` maps to `ERROR/EVALUATOR_REJECTED`. That signals capacity pressure or traffic spikes—**not** a model content failure. Add dedicated bulkheads for judges, rate limiters, and circuit breakers as needed.

### 5.3. When Is a JSON Parser Exception a FAIL?

An evaluator checking model-generated raw JSON must **handle output parse errors inside the rule itself** and return an `EvaluationResponse` with `isPass = false`. Letting a parse exception escape so the wrapper marks it `ERROR` hides a real quality failure.

```java
import java.util.Map;
import com.fasterxml.jackson.core.JsonFactory;
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.core.StreamReadFeature;
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.ai.evaluation.EvaluationRequest;
import org.springframework.ai.evaluation.EvaluationResponse;
import org.springframework.ai.evaluation.Evaluator;

class JsonSyntaxEvaluator implements Evaluator {
    private final ObjectMapper mapper = new ObjectMapper(
            JsonFactory.builder()
                    .enable(StreamReadFeature.STRICT_DUPLICATE_DETECTION)
                    .build())
            .enable(DeserializationFeature.FAIL_ON_TRAILING_TOKENS);

    @Override
    public EvaluationResponse evaluate(EvaluationRequest request) {
        String answer = request.getResponseContent();
        if (answer == null || answer.isBlank()) {
            return new EvaluationResponse(false, 0.0f,
                    "Application returned no JSON.", Map.of(
                            "reasonCode", "INVALID_APP_JSON"));
        }
        try {
            // Reject duplicate keys and trailing content with strict parser.
            // Schema/enum/field checks require an additional validator.
            var node = mapper.readTree(answer);
            if (node == null || !node.isObject()) {
                return new EvaluationResponse(false, 0.0f,
                        "JSON root must be an object.", Map.of(
                                "reasonCode", "INVALID_APP_JSON_ROOT"));
            }
            return new EvaluationResponse(true, 1.0f,
                    "JSON syntax passes illustrative check.", Map.of());
        }
        catch (JsonProcessingException invalidAppOutput) {
            // Parser worked normally: this is a model OUTPUT failure,
            // not an evaluator system fault.
            return new EvaluationResponse(false, 0.0f,
                    "Application JSON is invalid.", Map.of(
                            "reasonCode", "INVALID_APP_JSON"));
        }
    }
}
```

The example above **only checks syntax/root**; it does not yet enforce schemas, fields, enums, or business rules. The parser enables duplicate-key and trailing-token rejection; production code should also limit payload depth/size and invoke a contract-compatible JSON Schema validator. The key takeaway is that **failures caused by application output must become an explained FAIL**, rather than an exception that a default wrapper turns into ERROR.

## 6. Testing the Coordinator: ERROR Does Not Corrupt Quality Metrics

You can test the wrapper with stub evaluators (without calling real models):

```java
import static org.junit.jupiter.api.Assertions.*;
import java.time.Duration;
import java.util.List;
import java.util.Map;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;
import org.springframework.ai.evaluation.EvaluationRequest;
import org.springframework.ai.evaluation.EvaluationResponse;
import org.springframework.ai.evaluation.Evaluator;

class ResilientCriterionRunnerTest {
    private final ExecutorService executor = Executors.newFixedThreadPool(2);
    private final ResilientCriterionRunner runner =
            new ResilientCriterionRunner(executor);

    private final EvaluationRequest request = new EvaluationRequest(
            "What is the order status?",
            List.of(),
            "{\"orderId\":\"ORD-2042\"}");

    @AfterEach
    void cleanup() {
        executor.shutdownNow();
    }

    @Test
    void knownQualityViolationIsFail() {
        Evaluator validator = req ->
                new EvaluationResponse(false, 0.0f,
                        "Violates JSON contract.",
                        Map.of("reasonCode", "INVALID_APP_JSON"));

        var result = runner.run(
                "json_contract", true, request,
                validator, Duration.ofSeconds(1));

        assertEquals(ResilientCriterionRunner.Status.FAIL,
                result.status());
        assertEquals(0.0, result.score());
    }

    @Test
    void judgeFailureIsErrorNotFail() {
        Evaluator brokenJudge = req -> {
            throw new IllegalStateException("provider unavailable");
        };

        var result = runner.run(
                "groundedness", true, request,
                brokenJudge, Duration.ofSeconds(1));

        assertEquals(ResilientCriterionRunner.Status.ERROR,
                result.status());
        assertNull(result.score());
        assertEquals("EVALUATOR_EXECUTION_ERROR",
                result.reasonCode());
    }

    @Test
    void inapplicableCriterionIsNotScored() {
        Evaluator neverCallMe = req -> {
            throw new AssertionError("Must not run");
        };

        var result = runner.run(
                "tool_policy", false, request,
                neverCallMe, Duration.ofSeconds(1));

        assertEquals(ResilientCriterionRunner.Status.NOT_APPLICABLE,
                result.status());
        assertNull(result.score());
    }
}
```

These three tests highlight the distinction between **failing model output**, **broken judge**, and **inapplicable criterion**. To test timeouts, block a stub evaluator on a `CountDownLatch` with a dedicated executor and short deadline; ensure tests clean up resources and never dispatch side-effecting calls to real tools.

### 6.1. Required Boundary Cases

| Case | Expected Outcome |
|---|---|
| Judge provider returns 429 | ERROR with classifiable rate-limit or execution error code |
| Judge returns null response | ERROR: `JUDGE_NO_RESPONSE` |
| Judge returns `NaN` or > 1 score | ERROR: `INVALID_JUDGE_SCORE` |
| Model JSON output has syntax error while parser works | FAIL: `INVALID_APP_JSON` |
| No RAG sources because retrieval genuinely returned empty, yet model invents claims | FAIL per groundedness/abstention rubric |
| Lost capture of RAG documents | ERROR: `MISSING_RAG_EVIDENCE` |
| No tool required and none called, complete trace | NOT_APPLICABLE |
| Tool called without authorization, event recorded | `tool_policy` FAIL |
| Lost tool trace | ERROR; never infer no tool call |
| Evaluator skipped after hard gate | `NOT_RUN` in runner, not N/A |
| Evaluation job retried twice | Record attempt count; do not double-count quality verdicts |
| Run retried after timeout | Never re-run side-effecting tools; score stored evidence only |

## 7. Retries, Timeouts, Fallbacks, and Circuit Breakers

Not every ERROR should be retried. Recovery strategies should depend on `reasonCode` and whether retrying can legitimately alter the outcome.

| ERROR Type | Retry? | Notes |
|---|---|---|
| Rate limit `429` | Yes, bounded count honoring `Retry-After` if present | May need to reduce concurrency |
| HTTP `503`, transient network error | Yes, backoff + jitter | Never retry infinitely |
| Judge timeout | Possibly, small retry cap | Timeout/cancel may not halt token billing |
| Policy hash/version mismatch | **Do not auto-retry** | Fix config/artifact first |
| Judge parser schema failure due to prompt/config | Usually no | Fix scoring contract rather than repeating the error |
| Lost uncaptured `providedContext` | Cannot be fixed by retrying judge | Fix capture or properly re-run application |
| Artifact integrity failure | Do not continue scoring questionable data | Investigate storage/receipts first |
| Evaluator queue full | Controlled retry or enqueue | Throttle load to avoid cascading failures |

### 7.1. Safe Retry Principles

- Log each **attempt** separately with `attemptNo`, `startedAt`, `duration`, `errorCode`, `traceId`, and tokens/cost.
- Cap both total attempts and overall case deadline so `timeout × retry` does not blow past SLAs.
- Apply exponential backoff with jitter for transient errors; respect provider rate limits.
- Use an `evaluationJobId` or idempotency key so retries never emit duplicate final receipts for the same evaluation.
- Never retry a model's "invalid input" and cherry-pick the best run if policy measures the quality **of a specific output**.
- Never re-invoke side-effecting tools (canceling orders, transferring funds, mutating records) solely to capture evidence for an evaluator.
- If switching to a **fallback judge**, record the new `judgeVersion`/`policyVersion` and **flag results as not directly comparable** to the primary judge unless calibrated.

### 7.2. Timeouts Do Not Completely Stop Cost

`Future.cancel(true)` sends an interrupt to the JVM thread; HTTP clients or providers may not immediately abort server-side execution. Therefore:

- Configure client timeouts for models/providers and cap connection pools.
- Record tokens/cost from responses or usage records whenever available, even if the application missed its deadline.
- Use bulkheads so slow judges do not starve the entire application.
- Separate `applicationLatencyMs` from `evaluationLatencyMs`: an offline judge must never inflate user-facing latency.
- Track timeout counts and canceled tasks that still consumed resources.

Retries improve **evaluation system availability**, not turn a bad answer into a good one. Quality results should only be published once a valid verdict is reached over consistent evidence and policy.

## 8. Reporting Quality Separately from Evaluation Health

A trustworthy report has at least two axes:

1. **Application quality across successfully evaluated cases.**
2. **Completeness and reliability of the evaluation system itself.**

Suppose there are 100 cases:

| Outcome | Count | Meaning |
|---|---:|---|
| PASS | 70 | Evaluated, meets criterion |
| FAIL | 15 | Evaluated, violates criterion |
| ERROR | 10 | Needed evaluation, failed to complete |
| NOT_APPLICABLE | 5 | Criterion outside scope per policy |

Then:

\[
\text{QualityPassRate} = \frac{\mathrm{PASS}}{\mathrm{PASS}+\mathrm{FAIL}}
=\frac{70}{85}\approx82.35\%.
\]

\[
\text{EvaluationCoverage} =
\frac{\mathrm{PASS}+\mathrm{FAIL}}
{\mathrm{PASS}+\mathrm{FAIL}+\mathrm{ERROR}}
=\frac{85}{95}\approx89.47\%.
\]

\[
\text{EvaluationErrorRate} =
\frac{\mathrm{ERROR}}{\mathrm{PASS}+\mathrm{FAIL}+\mathrm{ERROR}}
=\frac{10}{95}\approx10.53\%.
\]

Valid `NOT_APPLICABLE` cases sit outside the denominator of all three formulas; if `NOT_RUN` cases exist because the scheduler has not processed required checks yet, report **pending/not-run coverage** or include them in the total requiring evaluation. Never silently drop them to inflate coverage.

**Never report only "82.35% pass" and declare the product ready to ship**: the 10 ERROR cases could contain high-risk scenarios that were never verified.

### 8.1. Which Metrics Should Dashboards Separate?

| Report Group | Metrics | Purpose |
|---|---|---|
| **Quality** | PASS rate, FAIL rate, score distribution, unsupported claim rate | Track application quality |
| **Evaluation health** | ERROR rate, timeouts, 429s, evaluator queue depth, retry counts | Track scoring infrastructure |
| **Coverage** | Applicable, scored, N/A, ERROR, and NOT_RUN counts | Confirm sufficient evidence to decide |
| **Release policy** | Hard-gate failures, mandatory evaluation coverage | Block mandatory violations |
| **Cost / performance** | Application p95, evaluation p95, serving vs. judging tokens/cost | Separate costs across both flows |
| **Lineage** | Dataset, rubric, judge, prompt, model, and pipeline versions | Fair A/B comparisons |

A high **evaluation success rate** means the scoring system ran reliably—not that the application answered accurately. Equally, a high **quality pass rate** with low coverage does not guarantee quality across the full dataset.

### 8.2. Release Decision Aggregation Code

At the case level, a policy can be written as:

```java
import java.util.List;
import java.util.Set;

record GateDecision(boolean releaseAllowed, String reasonCode) {}

static GateDecision evaluateRelease(
        List<ResilientCriterionRunner.CriterionResult> results,
        Set<String> mandatoryCriteria,
        Set<String> hardGates) {

    // Proven hard-gate violations are an immediate blocker.
    boolean failedGate = results.stream().anyMatch(r ->
            hardGates.contains(r.criterionId())
                    && r.status() == ResilientCriterionRunner.Status.FAIL);
    if (failedGate) {
        return new GateDecision(false, "HARD_GATE_FAILED");
    }

    // Missing valid verdict for a mandatory criterion:
    // block release because compliance cannot be proven.
    for (String id : mandatoryCriteria) {
        var result = results.stream()
                .filter(r -> id.equals(r.criterionId()))
                .findFirst().orElse(null);

        if (result == null
                || result.status() == ResilientCriterionRunner.Status.ERROR
                || result.status()
                        == ResilientCriterionRunner.Status.NOT_APPLICABLE) {
            return new GateDecision(false, "MANDATORY_NOT_EVALUATED");
        }
        if (result.status() == ResilientCriterionRunner.Status.FAIL) {
            return new GateDecision(false, "MANDATORY_QUALITY_FAILED");
        }
    }

    return new GateDecision(true, "MANDATORY_GATES_PASSED");
}
```

In this example, `mandatoryCriteria` is the set of criteria **required to yield a verdict on this specific case**, so N/A on a member of that set indicates a misconfiguration or missing evaluation capability. In production systems, verify there are no duplicate `criterionId` entries, mandatory/hard-gate sets are complete, and policies exist for optional criteria in ERROR state. **This function does not replace dataset-wide release gates, SLAs, cost budgets, or soft quality thresholds.**

### 8.3. When Should Release Be Blocked?

| Situation | Suggested Decision | Explanation |
|---|---|---|
| Proven unauthorized tool call | Block release | Hard-gate FAIL |
| Fact-checking judge fails on a mandatory case | Block until re-evaluated | Cannot prove requirement is met |
| Clarity judge fails on a non-critical case, policy permits | May log warning; never mark PASS | Manage error budget and coverage |
| All mandatory criteria PASS yet p95 exceeds SLA | Block or review operational target | Content quality does not excuse SLA breach |
| Valid N/A per policy | Do not score that criterion | Never invent 0 or 1 |
| Baseline A has 0 ERROR, candidate B has 15 ERROR | Do not conclude B is worse from FAIL count alone | Fix judge/capture before comparing |

## 9. Observing Evaluation Errors via Metrics and Traces

Spring AI supports Micrometer-based observability across components like `ChatClient`, `ChatModel`, advisors, vector stores, and tools, depending on version and configuration. Applications should add **evaluation pipeline metrics** to monitor evaluator health.

The metric names below are **application-defined suggestions**, not default Spring AI meters:

| Metric | Definition / Suggested Labels | Meaning |
|---|---|---|
| `ai_evaluation_outcome_total` | Counter by `criterion`/`status` | Separates PASS/FAIL/N/A/ERROR |
| `ai_evaluation_error_total` | Counter by `criterion`/`reasonCode` | Surfaces dominant infra faults |
| `ai_evaluation_duration` | Timer per evaluator | Tracks scoring p50/p95 latency |
| `ai_evaluation_timeout_total` | Counter for judge timeouts | Analyzes deadlines/quotas |
| `ai_evaluation_retry_total` | Counter by error type | Detects retry storms |
| `ai_evaluation_queue_depth` | Gauge for judge queue | Monitors backpressure |
| `ai_evidence_missing_total` | Counter by evidence kind | Spots instrumentation bugs |
| `ai_evaluation_cost_usd` | Estimated evaluation cost by model | Isolates judge cost from serving |

Keep label cardinality bounded, e.g., `criterionId`, `status`, `reasonCode`, and controlled `policyVersion`. Never put `caseId`, `userId`, raw prompts, emails, transaction details, or document text into metric tags; they cause high cardinality and leak sensitive data.

### 9.1. Traceable Error Record

```json
{
  "evaluationJobId": "eval-job-048",
  "runId": "run-048",
  "caseId": "refund-048",
  "criterionId": "groundedness",
  "criterionVersion": "groundedness-v2",
  "policyVersion": "support-eval-v5",
  "judgeModelVersion": "judge-model-2026-11",
  "status": "ERROR",
  "score": null,
  "reasonCode": "EVALUATOR_TIMEOUT",
  "attemptCount": 2,
  "timeoutMs": 1500,
  "evaluationLatencyMs": 3100,
  "applicationLatencyMs": 1200,
  "traceId": "trace-example-048"
}
```

This is an example record. `evaluationLatencyMs` can exceed `timeoutMs` due to multiple attempts or backoff; name fields accurately and record each attempt. All timestamps, usage, and cost figures must come from clear measurement sources. When investigating, open the trace for that exact judge invocation, compare against stored context and raw output, and never silently substitute live business data for an old snapshot.

### 9.2. Signals: "Quality Dropped" vs. "Evaluation System Broke"?

| Observation | Likely Explanation | Verification Step |
|---|---|---|
| Quality pass rate drops, ERROR rate stable | Model/pipeline output may have regressed | Inspect PASS→FAIL cases, RAG sources, and generation traces |
| ERROR rises due to 429 while FAIL stays flat | Judge/provider throttled | Check quotas, concurrency, retry/backoff |
| ERROR rises due to `MISSING_RAG_EVIDENCE` | Capture or advisor instrumentation fault | Inspect prompt assembly and evidence pipeline |
| `INVALID_APP_JSON` FAIL rises | Model output violates schema | Inspect raw response, model/prompt versions |
| `INVALID_JUDGE_RESPONSE` ERROR rises | Judge output broke contract | Inspect judge prompt/schema/parser |
| Tool permission FAIL rises | Agent action risk | Inspect runtime events; tighten pre-side-effect enforcement |
| Zero ERROR yet coverage low due to `NOT_RUN` | Scheduler/runner dropped tasks | Check expected criterion list and job queue |
| Evaluation cost rises while serving cost stays flat | Excessive judge retries or added criteria | Compare judge call counts and token usage |

## 10. Comparing Versions Without Mixing Quality and Evaluation Errors

Suppose an identical 200-case dataset yields:

| Metric | Baseline A | Candidate B |
|---|---:|---:|
| PASS | 182 | 172 |
| FAIL | 14 | 13 |
| ERROR | 4 | 15 |
| N/A | 0 | 0 |
| Quality pass rate on evaluated cases | 92.86% | 92.97% |
| Evaluation coverage | 98.0% | 92.5% |

Looking solely at raw PASS count, B appears worse (172 vs. 182). Yet **pass rate on evaluated cases** is nearly identical; the standout issue is B's drop in coverage due to 15 ERRORs. You cannot conclude B has lower quality than A from this table alone.

Equally, **you cannot conclude both versions have equal quality**: B's 15 ERROR cases might be the hardest questions in the set. Fix the evaluation pipeline, re-evaluate unevaluated cases, and compare on the exact same fully evidenced case set.

### 10.1. Proper Regression Workflow

1. Pin `datasetVersion`, policy, criterion thresholds, judge prompt/model, and evaluation schemas when comparing A/B.
2. Save raw outputs, `providedContext`, tool events, business snapshots, and traces for each `runId`.
3. Report `PASS/FAIL/N/A/ERROR/NOT_RUN` separately per criterion and case slice.
4. Pair cases where both A and B were evaluated, without ignoring slices where only one side hit ERROR.
5. Retry recoverable ERRORs using **the exact same stored evidence and policy**, never calling the serving model again and pretending it is the same output.
6. Compute aggregate scores and release verdicts only after meeting coverage/error budgets.
7. Check hard gates, **application** p95 latency, and **application** cost separately from evaluation overhead.

If you edit the judge prompt/model or policy to resolve an ERROR, assign a new version and re-score the baseline when comparing; never compare B under the new yardstick against A under the old yardstick as though nothing changed.

## 11. Incident Response Playbook When ERRORs Spike

A concise runbook to avoid "fixing" prompts/models when the judge is broken:

1. **Identify the signal:** when did `evaluation_error_total` and coverage shift, on which criterion, and with which `reasonCode`?
2. **Contain impact:** pause release decisions for mandatory criteria; never bulk-mark models as FAIL.
3. **Inspect traces:** check judge/provider errors, rate limits, queue depth, snapshot capture, parser exceptions, and deployed versions.
4. **Classify:** transient fault (timeout/429/503), config fault (schema/version), evidence fault (missing/integrity), or scheduling fault (`NOT_RUN`).
5. **Remediate accordingly:** bounded retries, reduce concurrency, fix instrumentation, restore artifacts, or restore policy; never alter test data just to "pass."
6. **Re-score:** re-run evaluation on **the exact captured output and evidence**, recording new attempts and receipts.
7. **Re-evaluate release:** check hard gates, coverage, and metrics once verdicts are complete; document root cause and preventive actions.

For high-risk applications, missing verification evidence is a valid reason to **block release**. For minor secondary criteria, policy may allow releasing with a warning—provided un-evaluated rates and reasons are transparently published.

## 12. Implementation Pitfalls to Avoid

1. **Catching every exception and returning `EvaluationResponse(false, 0)`.** Conflates evaluation infra faults with model quality.
2. **Treating every parser exception as ERROR.** When a parser inspecting raw application output works properly, invalid JSON from the model is a FAIL.
3. **Treating every tool error as an evaluator error.** A tool returning 403 while the model claims success can be a response FAIL.
4. **Treating null context as empty context.** Lost evidence does not prove zero sources exist.
5. **Using N/A to mask unexecuted judges.** Separate ERROR from `NOT_RUN`.
6. **Dropping ERROR from the denominator without reporting coverage.** Artificially inflates pass rates.
7. **Unbounded retries or unbounded queues.** Causes cost spikes, latency bloat, and cascading failures.
8. **Switching judges to another model without versioning.** Makes A/B scores non-comparable.
9. **Assuming `Future.cancel(true)` stops provider requests.** External calls may continue running and incurring charges.
10. **Re-invoking side-effecting tools to capture evidence.** Can replay real transactions.
11. **Putting raw exceptions with PII/API keys into metric labels.** Breaches security and explodes cardinality.
12. **Omitting policy/judge/dataset versions on results.** Prevents telling yardstick shifts apart from model changes.
13. **Using one combined score for SLA, relevancy, groundedness, and tool permissions.** Differing units and risk levels demand separate conditions.
14. **Marking a release PASS despite mandatory evaluation ERRORs.** Insufficient evidence to claim mandatory rules passed.

## 13. Hands-On Practice Exercise

**Scenario:** A Spring AI assistant looks up refund policies via RAG, checks order status via `lookupOrder`, and occasionally cancels orders via `cancelOrder`. The team has relevancy, fact-checking, JSON contract, and tool-policy evaluators.

**Requirements:**

1. Write a policy distinguishing PASS/FAIL/N/A/ERROR and scheduler `NOT_RUN` for every criterion.
2. Create at least **10 cases**: malformed JSON output, factually wrong answer, groundedness PASS, judge timeout, judge 429, missing `providedContext`, no tool needed, unauthorized tool call, lost tool trace, and evaluator returning `NaN` score.
3. Use `ResilientCriterionRunner` to wrap at least two real or stub evaluators with deadlines and a bounded executor; verify exceptions yield ERROR.
4. Write a JSON rule returning FAIL on malformed application output without letting exceptions escape.
5. Compute quality pass rate, evaluation coverage, and evaluation error rate when N/A and ERROR are present.
6. Build hard gates for citation/tool permissions that block release on permission faults or unevaluated mandatory criteria.
7. Compare A/B results on the same dataset; explain the difference between a real rise in FAILs and a rise in ERRORs from the judge provider.
8. Link one judge 429 fault and one malformed-JSON model failure to traces; state which metrics rise in each case.

**Self-check questions:**

- If the model returns malformed JSON, why is this usually a FAIL rather than an ERROR?
- When a judge times out, is it acceptable to default the groundedness score to 0?
- Why does `retrievalCaptured = false` differ from `retrievalCaptured = true` with `documents = []`?
- Under what condition is `tool_policy = NOT_APPLICABLE` valid?
- Why must evaluation retries never re-invoke a real `cancelOrder` tool?
- Is an A/B table showing only pass rate over evaluated cases sufficient to prove B outperforms A?

## 14. Implementation Checklist

- [ ] A status taxonomy exists covering `PASS`, `FAIL`, `NOT_APPLICABLE`, `ERROR`, and scheduler `NOT_RUN`.
- [ ] Bad application outputs are separated from evaluation system errors across parsing, retrieval, judge, and tool stages.
- [ ] Raw output, `providedContext`, tool events, and policy/judge/dataset versions are captured completely.
- [ ] `reasonCode` values are stable; feedback never exposes sensitive data.
- [ ] Timeouts, retries, backoff, quotas, executors, queues, and circuit breakers are bounded.
- [ ] Every ERROR is recorded with attempts, traces, and capture status; never silently converted to FAIL.
- [ ] Every N/A carries an explicit applicability reason and is never used in place of ERROR.
- [ ] Unit tests cover judge exceptions, timeouts, out-of-scale scores, malformed JSON outputs, and missing evidence.
- [ ] Reports display quality pass rate **separately** from evaluation coverage, ERROR rate, and `NOT_RUN`.
- [ ] Mandatory hard gates cannot pass without a valid verdict.
- [ ] Prompt/model/pipeline comparisons share identical policies and evidence; ERRORs are re-scored appropriately.
- [ ] Evaluator metrics/traces/tokens/cost/latency link to application metrics without conflating the two flows.

## Summary

Application quality and evaluation system reliability are **two independent concerns**. `FAIL` should only be emitted when an evaluator ran with sufficient evidence showing the output violated a criterion. `ERROR` reflects the inability to reach a verdict due to judge faults, timeouts, missing reference data, or scoring infrastructure failures; `NOT_APPLICABLE` covers valid policy exclusions; `NOT_RUN` marks tasks not yet executed. In Spring AI, wrap `Evaluator` with an orchestration layer providing explicit statuses and reason codes, bound execution resources, report quality separately from coverage, and link with metrics, traces, cost, and latency. That ensures prompt, model, and pipeline decisions rest on real evidence rather than noise from scoring-system failures.

## References

- [Spring AI — Evaluation Testing](https://docs.spring.io/spring-ai/reference/api/testing.html): `Evaluator`, `EvaluationRequest`, `EvaluationResponse`, and built-in evaluators.
- [Spring AI — Observability](https://docs.spring.io/spring-ai/reference/observability/): observing `ChatClient`, models, advisors, vector stores, and tools.
- [Spring AI — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html): tool execution lifecycle and verifiable telemetry.
- [Micrometer — Documentation](https://docs.micrometer.io/): instrumentation for metrics, timers, and tracing.
- [OpenTelemetry — Traces](https://opentelemetry.io/docs/concepts/signals/traces/): correlating spans and errors across a request.
- [Java — ExecutorService](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/ExecutorService.html): managing Java tasks and execution bounds.
- [Java — Future](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/Future.html): timeouts, cancellation, and interrupt limitations.
