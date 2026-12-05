# Judge Failures Mistaken for Quality Failures

In a Spring AI evaluation pipeline, candidate model answers are often sent to an evaluator or LLM-as-a-judge to score relevance, groundedness, factual correctness, completeness, or tool-use correctness. When evaluation scores drop, the engineering team may conclude that the prompt/model just regressed and roll back a release. Yet if the judge timed out, the provider returned a quota error, the response violated the schema, the rubric was misconfigured, or the judge itself scored inconsistently, that low score does not reflect candidate quality.

**A failed evaluation run does not mean the candidate answered poorly.** The system must distinguish valid evaluation verdicts from evaluator execution failures, cases with insufficient evidence, and cases skipped by policy. Only valid verdicts belong in quality scores. Evaluator health needs its own metrics, traces, retry policies, calibration sets, and human adjudication workflows.

This lesson belongs to the **Troubleshooting** chapter of the **SPRING_AI_EVALUATION_OBSERVABILITY** module. The module evaluates Spring AI application quality with datasets, relevance criteria, fact checking, and RAG/tool-calling tests; while measuring metrics, traces, cost, and latency to detect regressions across prompt, model, and pipeline versions. It focuses on judge failures being mistaken for quality failures, helping teams separate candidate errors, evaluator errors, and evaluation infrastructure errors.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish candidate-quality failures from evaluator-execution failures.
2. Recognize provider, network, quota, timeout, schema, rubric, and judge behavior errors.
3. Design explicit evaluation statuses instead of forcing every case into pass/fail.
4. Separate quality metrics from evaluator health metrics.
5. Apply retries, timeouts, circuit breakers, and idempotency appropriately.
6. Validate judges using golden/calibration datasets and human labels.
7. Investigate low scores using traces, rubric versions, model versions, and protected metadata.
8. Build dashboards and alerts to detect evaluator degradation.
9. Implement result models and orchestration patterns in Java/Spring AI.
10. Write regression tests ensuring judge errors never distort quality scores or release gates.

## 2. Two Systems That Can Fail: Candidate and Evaluator

An evaluation run has at least two independent logical components:

- **Candidate system:** the pipeline under evaluation, including prompts, models, retrieval, tools, and application code.
- **Evaluator system:** the component producing verdicts/scores, including the judge model, rubric, grading prompt, parser, provider adapter, and infrastructure.

The candidate may answer wrongly while the evaluator works fine. Conversely, the candidate may answer accurately while the evaluator fails to reach its provider or misinterprets the rubric. Looking at a single score field makes it easy to conflate these two situations.

| Scenario | Candidate | Evaluator | Interpretation |
|---|---|---|---|
| **A — Genuine quality failure** | Ungrounded answer. | Ran cleanly, valid verdict. | Candidate `FAIL` on criterion. |
| **B — Judge unavailable** | Could be good or poor. | Provider timeout/5xx. | Evaluation `ERROR`; quality unknown. |
| **C — Invalid judge output** | Produced output. | Invalid JSON/schema or missing verdict. | Evaluation `ERROR`/`INCONCLUSIVE`; do not infer candidate `FAIL`. |
| **D — Judge misclassification** | Candidate meets requirements. | Judge returns wrong verdict. | Evaluator quality failure; needs calibration/adjudication. |
| **E — Rubric defect** | Candidate may pass. | Ambiguous/wrong-version rubric. | Evaluation invalid; fix rubric and rerun. |
| **F — Candidate failure confirmed** | Output fails criteria. | Validated judge and evidence-backed verdict. | Evidence-backed candidate quality regression. |

### 2.1. Quality Scores Are Meaningful Only When the Evaluator Is Valid

A score of `0` may mean the candidate failed, or it may mean a parser assigned a default when the judge call failed. Never use sentinel scores to represent execution failures. Unevaluated cases must carry a distinct status and remain excluded from quality denominators.

### 2.2. The Judge Is Also a System That Needs Observability

The judge has its own provider, latency, quotas, prompt, model version, schema, retries, and failure modes. Monitor evaluator health just like you monitor the candidate service, without mixing health metrics into quality metrics.

## 3. Lifecycle of an Evaluation Run

An evaluation flow typically includes:

1. Select an evaluation case and verify eligibility.
2. Run the candidate pipeline.
3. Persist candidate output/reference per policy.
4. Build judge inputs according to criterion and rubric version.
5. Check policies, call the judge provider, and receive the response.
6. Parse/validate the response.
7. Produce a verdict/score with provenance.
8. Aggregate quality metrics and evaluate release gates.

Errors at each step mean different things. A candidate generation timeout is a candidate execution error; a judge provider timeout is an evaluator execution error; a response parse failure is an evaluator protocol error; a valid `FAIL` verdict is a quality outcome. Preserve stage and error category to prevent confusion.

```mermaid
flowchart TD
    CASE["Evaluation case"] --> CAND["Run candidate pipeline"]
    CAND -->|candidate execution error| CERR["Candidate execution error"]
    CAND -->|output produced| INPUT["Build criterion-specific judge input"]
    INPUT --> POLICY["Policy and rubric validation"]
    POLICY -->|invalid / denied| EERR["Evaluation error or skipped"]
    POLICY --> CALL["Call judge"]
    CALL -->|timeout / provider error| EERR
    CALL --> PARSE["Parse and validate verdict"]
    PARSE -->|invalid response| EERR
    PARSE --> VERDICT["Valid PASS / FAIL verdict"]
    VERDICT --> QUALITY["Candidate quality metrics"]
    EERR --> HEALTH["Evaluator health metrics"]
    CERR --> EXEC["Candidate execution metrics"]
```

The diagram separates three outcome groups: candidate execution, evaluator health, and candidate quality. A candidate failing to produce output counts toward operational success/error metrics; never assign a quality score automatically unless the rubric explicitly defines how to grade that case.

## 4. Categorizing Judge Failures

### 4.1. Infrastructure and Connectivity Errors

- DNS, TLS, proxy, or network failures.
- Connection refused/reset.
- Provider timeout or request deadline exceeded.
- HTTP 5xx or service unavailable.
- Rate limit/quota exhaustion.
- Open circuit breaker.

These are normally evaluator execution errors. Candidate quality remains undetermined.

### 4.2. Authentication and Provider Configuration Errors

- Expired, wrong-scope, or revoked API key.
- Wrong endpoint/model deployment.
- Region/endpoint outside allowlist.
- Request exceeding payload/token limits.
- Provider account out of quota or billing disabled.

Some errors are permanent until configuration is fixed. Retrying endlessly will not fix invalid credentials or a wrong endpoint.

### 4.3. Protocol and Response Errors

- Empty or truncated response body.
- Unparseable JSON.
- Missing required fields such as `verdict`, `score`, or `criterion`.
- Score out of range or wrong data type.
- Response does not match the case/criterion being evaluated.
- Provider returns a refusal or content-filter response instead of a verdict.

These are evaluator protocol/validation errors unless the rubric explicitly defines how to grade refusals. Never convert them into candidate `FAIL` automatically.

### 4.4. Rubric and Judge Prompt Errors

- Nonexistent or unapproved rubric version.
- Contradictory criteria inside the rubric.
- Grading prompt asks for JSON without specifying a schema.
- Criterion lacks evidence requirements.
- Score scale and pass threshold do not align.
- Prompt injection in candidate/evidence causes the judge to ignore the rubric.

These are configuration or evaluator design flaws. An HTTP 200 judge response does not prove the verdict is valid.

### 4.5. Quality Errors of the Judge Itself

- Judge is inconsistent when re-running the same case.
- Position bias in A/B comparisons.
- Verbosity bias, self-preference, or language bias.
- Judge ignores evidence or fabricates rationales.
- Judge misreads the criterion or threshold.
- Judge behavior shifts after a model/provider revision.

These are evaluator-quality issues. Calibration/human labels are required to verify them; never blame the candidate on a single judge score alone.

### 4.6. Genuine Candidate Quality Failures

Treat an outcome as a candidate quality failure only when candidate output exists, the evaluator ran under the right policy/rubric/version, the response passed schema validation, the verdict is grounded in valid evidence, and the evaluator is reliable on calibration sets. For instance, the candidate makes a claim unsupported by retrieved evidence and the judge cites that evidence to conclude `FAIL`.

## 5. Evaluation Status Model

Never force evaluation results into a boolean `passed` flag. Use statuses that express what actually happened.

| Status | Meaning | Included in Quality Denominator? |
|---|---|---|
| **PASS** | Candidate meets criterion under a valid verdict. | Yes. |
| **FAIL** | Candidate fails criterion under a valid verdict. | Yes. |
| **ERROR** | Evaluation did not complete due to execution/protocol/configuration error. | No. |
| **INCONCLUSIVE** | Response received, yet evidence or judge confidence is insufficient to conclude. | No; report separately. |
| **SKIPPED** | Case skipped due to eligibility/policy or run configuration. | No. |
| **CANDIDATE_ERROR** | Candidate pipeline failed to produce valid output. | No; tracked in separate execution metrics. |
| **REVIEW_REQUIRED** | Needs human adjudication before using the result. | Not yet; awaits adjudication. |

### 5.1. Quality Rate

With $N$ valid verdicts:

\[
quality\_pass\_rate = \frac{PASS}{PASS + FAIL}
\]

`ERROR`, `INCONCLUSIVE`, `SKIPPED`, and `REVIEW_REQUIRED` are excluded from the denominator. Report evaluation coverage alongside it:

\[
evaluation\_coverage =
\frac{PASS + FAIL}{Eligible\ cases}
\]

Low coverage can make pass rates look high while failing to represent the population. Always display both counts and coverage.

### 5.2. Never Assign a Default Score on Failure

Common bad practices:

- Catching all exceptions and returning score `0`.
- Assigning `FAIL` when the parser cannot read JSON.
- Reusing a previous run's score on timeout without marking it stale.
- Defaulting missing `verdict` fields to `FAIL`.
- Dropping all errors while still reporting quality scores over total eligible cases.

Instead, store status `ERROR`, error category, stage, attempt count, and correlation reference. Score only when a valid verdict exists.

### 5.3. Distinguishing Retries from New Evaluations

Retrying the same case/rubric/model is a new attempt of the same logical evaluation. Keep attempt history and an idempotency key so retries never double-count in denominators. Changing the rubric or judge model creates a new evaluation configuration/version requiring a new run identity.

## 6. Decision Tree for Diagnosing Low Scores

When dashboards show pass rates dropping, check in order:

1. Are valid verdict counts sufficient and is coverage stable?
2. Did evaluator error rate, timeout rate, or invalid-response rate rise?
3. Did judge provider/model, endpoint, quota, schema, or rubric change?
4. Did golden/calibration cases start failing at the same time?
5. Does human review confirm the candidate actually got worse?
6. If evaluator health and calibration are steady, inspect candidate prompt/model/retrieval/tool changes.

```mermaid
flowchart TD
    START["Pass rate drops"] --> COVER["Are coverage and valid verdict count stable?"]
    COVER -->|No| HEALTH["Investigate evaluator errors / skipped / missing"]
    COVER -->|Yes| CAL["Do golden calibration cases still pass?"]
    CAL -->|No| JUDGE["Judge, rubric, provider, or parser regression"]
    CAL -->|Yes| HUMAN["Does human adjudication confirm candidate defect?"]
    HUMAN -->|No| REVIEW["Investigate judge bias / uncertainty"]
    HUMAN -->|Yes| CAND["Investigate candidate prompt/model/RAG/tool"]
    HEALTH --> FIX["Fix evaluator pipeline and rerun"]
    JUDGE --> FIX
    REVIEW --> FIX
    CAND --> CHANGE["Confirm quality regression"]
```

Do not roll back a candidate solely because a dashboard score dropped if coverage or judge calibration degraded at the same time. Confirm that scores come from valid verdicts.

## 7. Collecting Evidence for Every Evaluation Attempt

An attempt record should capture enough metadata to reproduce and classify errors:

- Evaluation run ID and opaque case reference.
- Criterion and rubric version.
- Candidate pipeline, prompt, model, retrieval, and tool versions.
- Judge provider alias, model/version, and endpoint policy reference.
- Attempt number, start/end timestamps, and timeout budget.
- HTTP status/category and provider request reference if permitted.
- Parse/schema validation outcome.
- Evaluation status and normalized error category.
- Retry/circuit breaker decision.
- Correlation/trace reference.
- Calibration/configuration version.

Never put raw prompts, candidate answers, evidence, or provider bodies into metric labels. Any evaluation content stored must follow a content capture policy in a store with separate permissions and retention.

### 7.1. Never Use Raw Exception Messages as Error Categories

Normalize exceptions into enums such as `PROVIDER_TIMEOUT`, `RATE_LIMITED`, `AUTHENTICATION_FAILED`, `INVALID_RESPONSE_SCHEMA`, `RUBRIC_NOT_FOUND`, `JUDGE_REFUSAL`, `POLICY_DENIED`, or `UNKNOWN_EVALUATOR_ERROR`. Never use per-request changing messages as metric dimensions.

### 7.2. Recording the Failed Stage

`provider_call` differs from `response_parse`, `rubric_resolution`, or `policy_check`. Recording the stage pinpoints which component failed and stops every error from being counted as a provider failure.

## 8. Retries, Timeouts, and Circuit Breakers

Retries recover transient failures, yet can also increase cost, latency, and provider throttling.

### 8.1. Which Errors Should Be Retried?

| Error Category | Suggested Action |
|---|---|
| **Connect timeout / transient network** | Bounded retry with exponential backoff and jitter. |
| **HTTP 429** | Honor `Retry-After` if present; bound attempts and total deadline. |
| **HTTP 5xx** | Bounded retry if operation is idempotent and policy permits. |
| **Invalid API key / 401/403** | Do not keep retrying; report configuration/credential error. |
| **Unknown model / invalid endpoint** | Do not retry before fixing config. |
| **Malformed JSON/schema** | Optional single bounded repair/retry per separate protocol; otherwise `ERROR`. |
| **Rubric missing/invalid** | Do not retry provider; fix rubric/config. |
| **Judge low confidence** | Do not treat as transient; route to `INCONCLUSIVE`/`REVIEW_REQUIRED`. |

### 8.2. Capping Total Duration

Set timeouts for connection, request, and the entire evaluation attempt. Retry budgets must fit inside the run deadline. Never let 3 retries × 60 seconds stretch a single evaluation into several minutes while dashboards show only one request.

### 8.3. Circuit Breakers

If the evaluator provider fails continuously, a circuit breaker prevents further requests and protects capacity/cost. When the circuit is open, the outcome is `ERROR` with category `CIRCUIT_OPEN` or `EVALUATOR_UNAVAILABLE`, not candidate `FAIL`.

### 8.4. Fallback Judges

Fall back to an alternate judge only if that provider is approved for the data class/purpose, the rubric is compatible, output schemas are validated, and the fallback is recorded in provenance. Never merge verdicts from two different judges as if they were the same evaluator version.

### 8.5. Never Retry a Quality `FAIL`

When a judge returns a valid `FAIL` verdict, retrying randomly until a `PASS` appears introduces bias. To measure judge stability, run a separate calibration protocol, save every attempt, and never cherry-pick the most favorable verdict.

## 9. Checking Response Schemas and Rubrics

### 9.1. Schema Validation

A verdict must specify criterion, status/verdict, score range, reason code, and evidence references per contract. Validate:

- Response parses cleanly.
- Required fields exist with the right types.
- Score lies within the defined range.
- Criterion/rubric version matches the request.
- Case/run reference is not mismatched.
- Evidence references belong to the submitted input.
- No contradictory fields exist, e.g., `PASS` verdict with score below the rule's threshold.

### 9.2. Structured Output Does Not Guarantee Semantic Accuracy

Valid JSON only proves format compliance. The judge can still misread the rubric or invent evidence. Semantic validation, calibration, and human review on a subset remain necessary.

### 9.3. Versioning Rubrics

Record rubric ID/version, effective date, criterion definitions, score scale, pass threshold, and approved examples. Never edit a rubric in place without bumping its version; otherwise old and new results cannot be compared fairly.

### 9.4. Rubric Changes Create a New Evaluation Population

If criteria or thresholds change, start a new run or segment clearly. Never compare scores across rubric versions as though on the same ruler. Run an overlap set to measure rubric migration impact.

## 10. Validating Judges with Golden and Calibration Cases

A golden set is a collection of cases with expected judgments verified by domain experts or a reliable adjudication process.

### 10.1. Calibration Set Contents

Cover:

- Clear passes and clear fails.
- Borderline/ambiguous cases.
- Missing or conflicting evidence.
- Multiple languages/locales.
- Long/short candidates, with and without citations.
- Prompt injection inside retrieved content.
- Tool success/failure and side-effect outcomes.
- Production model families and prompts.

### 10.2. Measuring Agreement

For binary labels, report accuracy/agreement, precision, recall, false-positive, and false-negative rates against adjudicated labels. For ordinal scores, use appropriate weighted agreement. Never look only at overall accuracy; break down by criterion, locale, model family, and difficulty.

### 10.3. Human Adjudication

When judge and golden labels disagree, reviewers inspect the case under that exact rubric version. Record the decision, normalized reason code, and reviewer reference. Never store raw PII in calibration reports. If the rubric is ambiguous, revise the rubric and bump its version.

### 10.4. Calibration Drift

Run the golden set periodically and before/after changes to provider, model, rubric, or parser. If the judge begins failing golden controls, pause using verdicts for release gates or route affected scopes to `REVIEW_REQUIRED`.

## 11. Measuring Judge Stability and Bias

### 11.1. Repeatability

Re-run a subset repeatedly using the same judge/rubric/config. Measure verdict flip rate, score variance, and agreement. Record temperature/seed when supported by the provider, without assuming the provider guarantees determinism.

### 11.2. Position Bias

For pairwise evaluations, swap A/B positions on a subset. If verdicts shift substantially with ordering, the judge is not stable enough for pairwise quality gates.

### 11.3. Verbosity Bias

Create answer pairs sharing identical facts at different lengths. The judge should not favor longer answers merely for word count. Rubrics must prioritize evidence and task success.

### 11.4. Self-Preference

Compare judge verdicts across outputs from multiple candidate model families. If the judge favors a specific style or family, calibrate against humans and consider an independent judge or rule-based checks.

### 11.5. Confidence Is Not Probability of Correctness

A self-reported confidence field from a judge does not prove the verdict has that probability of being right. Use confidence for gating only after calibrating it on a labeled set; otherwise treat it as a descriptive signal.

## 12. Separating Quality Metrics from Evaluator Health Metrics

Dashboards should have at least three metric groups:

| Group | Metrics | Meaning |
|---|---|---|
| **Candidate execution** | Candidate success rate, generation timeouts, retrieval/tool errors, latency. | Does the candidate pipeline run and produce outputs? |
| **Evaluator health** | Judge availability, provider error rate, timeouts, 429s, schema invalid rate, retries, circuit-open counts, calibration pass rate. | Is the evaluation system operating properly? |
| **Candidate quality** | Valid verdict count, PASS/FAIL rate, relevance/groundedness scores, criterion-level regressions. | How good is candidate output per a validated evaluator? |

### 12.1. Formulas and Denominators

\[
judge\_error\_rate =
\frac{ERROR}{Eligible\ evaluation\ attempts}
\]

\[
valid\_verdict\_rate =
\frac{PASS + FAIL}{Eligible\ evaluation\ cases}
\]

\[
candidate\_pass\_rate =
\frac{PASS}{PASS + FAIL}
\]

Denominator definitions must stay consistent across dashboards and reports. Separate attempt-level metrics from logical-case-level metrics so retries never inflate case counts.

### 12.2. Never Mix Judge Errors into Quality Trends

If judge error rate rises from 1% to 35%, pass rate over valid verdicts can still be computed, yet coverage drops sharply. Display both; never replace `ERROR` with `FAIL` or omit errors without reporting coverage.

### 12.3. Segmenting by Version

Break down by candidate prompt/model/pipeline version and judge provider/model/rubric/parser version. If both candidate and judge change in the same release, score drift cannot be attributed without a controlled comparison.

## 13. Dashboards and Alerting

### 13.1. Suggested Dashboard Panels

- Eligible cases, attempted cases, valid verdicts, and coverage.
- `PASS`/`FAIL`/`ERROR`/`INCONCLUSIVE`/`SKIPPED` counts.
- Candidate pass rate by criterion and candidate version.
- Judge error rate by provider/model/stage/error category.
- p50/p95 judge latency, timeouts, and retry distribution.
- Schema validation failure rate.
- Golden/calibration set pass rate and verdict flip rate.
- Human adjudication disagreement rate.
- Judge cost/token usage and fallback rate.

### 13.2. Alerts for Evaluator Health

Alert when provider timeouts/5xx/429 exceed thresholds, schema invalid rate rises, calibration sets fail, circuit breakers stay open, or evaluation coverage drops. Alerts should reference judge provider alias, stage, error category, and run reference—never prompts or evidence.

### 13.3. Alerts for Candidate Quality

Alert on quality regressions only when valid verdict counts meet minimum sample size, coverage is adequate, judge calibration is healthy, and comparisons use matching/compatible rubrics. If those conditions fail, fire an evaluator-health or inconclusive-result alert instead.

### 13.4. Two-Stage Release Gate

1. **Evaluator gate:** provider health, schema validity, golden calibration, and coverage meet thresholds.
2. **Candidate gate:** quality metrics on valid verdicts meet thresholds without severe criterion regressions.

If the evaluator gate fails, do not conclude candidate pass or fail from that data; hold the quality gate and investigate the evaluator.

## 14. Traces and Logs for Diagnosing Evaluators

A judge span should include metadata such as:

```text
evaluation.run_ref = run-opaque-71
evaluation.criterion = groundedness
evaluation.rubric.version = groundedness-v3
evaluation.status = ERROR
evaluation.stage = response_parse
evaluation.error_category = INVALID_RESPONSE_SCHEMA
judge.provider = approved-provider-a
judge.model_family = judge-family
judge.attempt = 2
judge.latency_ms = 840
candidate.pipeline.version = support-ai-v4
```

This is illustrative metadata. Use bounded values and opaque references; never attach raw case IDs, prompts, answers, evidence, or provider responses to metric labels/span attributes.

### 14.1. Traces Must Separate Candidate and Judge Spans

Candidate generation, retrieval/tool calls, and judge requests should be separate spans with clear parent/child relationships. When the judge times out, the trace shows the candidate completed while the judge stage failed. Operators avoid mistaking evaluator timeouts for model generation failures.

### 14.2. Log Error Categories, Not Raw Bodies

Log provider alias, sanitized status, error category, retryability, attempt, and correlation reference. If diagnostic bodies are needed, use a separate restricted capture policy with redaction and retention; never enable broad HTTP wire logging.

## 15. Java Example: Explicit-Status Evaluation Result Model

The types below are illustrative internal abstractions:

```java
public enum EvaluationStatus {
    PASS,
    FAIL,
    ERROR,
    INCONCLUSIVE,
    SKIPPED,
    CANDIDATE_ERROR,
    REVIEW_REQUIRED
}

public record EvaluationResult(
    String runRef,
    String caseRef,
    String criterion,
    EvaluationStatus status,
    Double score,
    String errorCategory,
    String rubricVersion,
    String judgeVersion,
    int attempts
) {
    public boolean hasValidVerdict() {
        return status == EvaluationStatus.PASS
            || status == EvaluationStatus.FAIL;
    }
}
```

Invariant to enforce: `PASS`/`FAIL` must carry a valid score/verdict; `ERROR`, `SKIPPED`, and `INCONCLUSIVE` states must carry no candidate quality score. You can use sealed result types instead of nullable scores so the compiler helps enforce this invariant.

## 16. Java Example: Classifying Judge Errors

Do not classify based on message text. Adapters should map exceptions/provider statuses to error categories:

```java
public enum JudgeErrorCategory {
    CONNECT_TIMEOUT,
    PROVIDER_UNAVAILABLE,
    RATE_LIMITED,
    AUTHENTICATION_FAILED,
    INVALID_ENDPOINT,
    INVALID_RESPONSE_SCHEMA,
    RUBRIC_CONFIGURATION,
    POLICY_DENIED,
    CIRCUIT_OPEN,
    UNKNOWN
}

public record JudgeFailure(
    JudgeErrorCategory category,
    boolean retryable,
    String providerAlias,
    int attempt
) {}
```

Policy example:

```java
public boolean shouldRetry(JudgeFailure failure) {
    return failure.retryable()
        && failure.attempt() < 3
        && switch (failure.category()) {
            case CONNECT_TIMEOUT, PROVIDER_UNAVAILABLE, RATE_LIMITED -> true;
            default -> false;
        };
}
```

This is illustrative logic. Real implementations must consider `Retry-After`, deadlines, provider-specific throttling, idempotency, and budgets. Never retry `AUTHENTICATION_FAILED`, `INVALID_ENDPOINT`, `POLICY_DENIED`, or rubric configuration errors.

## 17. Java Example: Orchestrating the Judge Without Turning Errors into `FAIL`

Pseudocode for one evaluation attempt:

```java
public EvaluationResult evaluate(
    EvaluationCase evaluationCase,
    CandidateOutput candidate,
    JudgeConfiguration config
) {
    try {
        JudgeInput input = judgeInputFactory.create(
            evaluationCase, candidate, config.rubricVersion()
        );
        JudgeResponse response = judgeClient.call(input, config);
        ValidatedVerdict verdict = verdictValidator.validate(
            response, config.rubricVersion()
        );

        return resultFactory.fromValidVerdict(
            evaluationCase, verdict, config
        );
    } catch (JudgeProviderException ex) {
        return resultFactory.error(
            evaluationCase,
            normalize(ex),
            config
        );
    } catch (InvalidJudgeResponseException ex) {
        return resultFactory.error(
            evaluationCase,
            JudgeErrorCategory.INVALID_RESPONSE_SCHEMA,
            config
        );
    }
}
```

This is pseudocode illustrating the principle. Do not catch `Throwable` indiscriminately and proceed normally; unexpected programming errors must be reported and handled per application policy. `resultFactory.error` must produce status `ERROR`, never score `0` or verdict `FAIL`. If candidate generation fails, record `CANDIDATE_ERROR` at the candidate stage.

## 18. Example Calling Spring AI `ChatClient` for a Judge

Spring AI `ChatClient` can call a `ChatModel` configured specifically for the judge. Exact API details vary by version/provider:

```java
public JudgeResponse callJudge(
    JudgeInput input,
    ChatClient judgeClient
) {
    String raw = judgeClient.prompt()
        .system(system -> system.text(
            "Use rubric version {rubricVersion}. " +
            "Return JSON with criterion, verdict, score and reasonCode."
        ).param("rubricVersion", input.rubricVersion()))
        .user(user -> user.text(
            "Criterion: {criterion}\nQuestion: {question}\nAnswer: {answer}"
        )
        .param("criterion", input.criterion())
        .param("question", input.question())
        .param("answer", input.candidateAnswer()))
        .call()
        .content();

    return judgeResponseParser.parse(raw);
}
```

This is an illustrative example, not a fixed API contract across all Spring AI releases. In production, invoke through an adapter with timeouts, provider policies, retries/circuit breakers, and safe error mapping. Successful parsing alone is not enough; validate criterion, rubric, score range, and evidence before issuing a verdict. Never log raw prompts/responses.

## 19. Investigating a Pass-Rate Drop

Suppose a dashboard shows groundedness pass rate dropping from 94% to 71% after a deployment. Before rolling back the candidate:

1. Compare eligible count, valid verdict count, and evaluation coverage before vs. after.
2. Check judge error rate, 429s, timeouts, schema failures, and retry distributions.
3. Compare judge provider/model/rubric/parser versions.
4. Run the golden set against both the current and prior judge versions.
5. Human-review a sample across `PASS`, `FAIL`, `ERROR`, and borderline cases.
6. If judge health is normal, compare candidate outputs on the exact same dataset/rubric.
7. Confirm a candidate regression only when valid verdicts and calibration are trustworthy.

### 19.1. Example Number Interpretation

| Metric | Before Deployment | After Deployment |
|---|---:|---:|
| Eligible cases | 1,000 | 1,000 |
| Valid verdicts | 980 | 620 |
| Evaluator errors | 20 | 380 |
| `PASS` | 921 | 440 |
| `FAIL` | 59 | 180 |
| Pass rate on valid verdicts | 93.98% | 70.97% |
| Evaluation coverage | 98% | 62% |

Pass rate dropped sharply, yet evaluator errors also jumped from 2% to 38%. There is insufficient evidence to conclude candidate quality dropped. Classify all 380 errors and verify calibration. If most are provider timeouts after an endpoint switch, this is an evaluator availability incident. If the 620 valid verdicts pass calibration and human review confirms wrong answers, a candidate regression may also coexist; record both incidents separately.

### 19.2. Comparing Within the Same Cohort

If the new candidate version was judged only on easier or harder cases, scores are not directly comparable. Use paired cases/stratified cohorts, preserve sampling metadata, and report missing cases.

## 20. Testing and Regression Test Matrix

| Test | Scenario | Expectation |
|---|---|---|
| **JERR01 — Provider timeout** | Judge provider times out. | Result is `ERROR`, no quality score. |
| **JERR02 — HTTP 429** | Provider rate limit. | Bounded retry; ends as `ERROR` if budget exhausted. |
| **JERR03 — HTTP 5xx** | Provider unavailable. | Retry per policy; never assign `FAIL`. |
| **JERR04 — Invalid credentials** | Provider returns 401/403. | Do not keep retrying; configuration error. |
| **JERR05 — Circuit open** | Circuit breaker is open. | `ERROR`/`CIRCUIT_OPEN`. |
| **JERR06 — Empty response** | Judge response is blank. | `ERROR`/`INVALID_RESPONSE`. |
| **JERR07 — Invalid JSON** | Response cannot be parsed. | `ERROR`/`INVALID_RESPONSE_SCHEMA`. |
| **JERR08 — Missing verdict** | JSON misses required field. | `ERROR`, do not default to `FAIL`. |
| **JERR09 — Score out of range** | Score outside rubric range. | Response is rejected. |
| **JERR10 — Rubric mismatch** | Request and response/rubric versions mismatch. | `ERROR`/`CONFIGURATION`. |
| **JERR11 — Judge refusal** | Provider returns refusal instead of verdict. | `INCONCLUSIVE`/`ERROR` per policy; not automatic candidate `FAIL`. |
| **JERR12 — Candidate valid fail** | Judge returns `FAIL` with valid schema and evidence. | Candidate `FAIL`. |
| **JERR13 — Golden control fail** | Judge misgrades a golden case. | Evaluator calibration alert. |
| **JERR14 — Verdict instability** | Same case flips `PASS`/`FAIL` on rerun. | Measure flip rate; `REVIEW_REQUIRED` if above threshold. |
| **JERR15 — Position bias** | Swapping A/B positions changes verdict. | Detect judge bias. |
| **JERR16 — Retry deduplication** | One logical case has multiple attempts. | Only one final verdict enters denominator. |
| **JERR17 — Quality denominator** | Dataset has `ERROR`/`SKIPPED`/`INCONCLUSIVE`. | Only valid `PASS`/`FAIL` compute quality rate; coverage reported separately. |
| **JERR18 — Provider fallback** | Fallback to alternate judge. | Provider/version recorded; policy re-validated. |
| **JERR19 — Rubric change** | Threshold/rubric version changes. | New run/version created; never merge scores blindly. |
| **JERR20 — Candidate regression** | Candidate wrong while judge health/golden set pass. | `FAIL` counts toward candidate quality. |
| **JERR21 — Candidate execution error** | Candidate generation times out before judge. | `CANDIDATE_ERROR`, kept separate from judge errors. |
| **JERR22 — Missing calibration** | New judge version uncalibrated. | Blocked from release gates until policy permits. |
| **JERR23 — Human adjudication** | Judge and reviewer disagree. | Record review outcome and disagreement metric. |
| **JERR24 — Metrics separation** | Provider errors climb. | Fires evaluator health alert without triggering candidate quality regression. |

### 20.1. Golden Canary Before Release

Before using a new judge in production evaluation, run an approved set of golden cases. If calibration misses thresholds, block judge rollout or switch verdicts to review-only. Repeat whenever changing model revisions, provider endpoints, rubrics, parsers, or judge prompts.

### 20.2. Tests Independent of a Live Fixed Judge

Unit tests use a deterministic fake judge to verify orchestration/status logic. Integration tests use a mock HTTP provider to simulate timeouts, 429s, 5xx, and malformed responses. Only calibration tests call real judges on a dedicated schedule and budget; never make CI depend on external network/provider availability.

## 21. Practice Exercise

A regression run has 500 eligible cases. The dashboard reports candidate pass rate dropped from 92% to 68%. At the same time, the judge provider endpoint was changed, the response parser was upgraded, and retry counts rose. 100 cases have no verdict, yet the pipeline is assigning score `0` to every unparseable case.

### Questions

1. Why is the current pass rate untrustworthy?
2. Which evaluation statuses must be separated?
3. Which metadata/versions must be compared?
4. How do you determine whether the fault lies with the provider, parser, or candidate?
5. When should the golden set be run?
6. Which retries make sense and which retries must stop?
7. Design the pass rate and coverage formulas after fixing.
8. When is human adjudication needed?
9. Which alerts should exist for evaluator health?
10. How must the release gate behave if judge calibration fails?

### Suggested Answers

**1.** 100 parse failures given score `0` distort both numerator and denominator; they are evaluator errors, not candidate `FAIL`s.

**2.** `PASS`, `FAIL`, `ERROR`, `INCONCLUSIVE`, `SKIPPED`, `CANDIDATE_ERROR`, and `REVIEW_REQUIRED`.

**3.** Provider endpoint/model, rubric version, judge prompt, parser version, timeout/retry config, candidate prompt/model/pipeline, and dataset/sampling version.

**4.** Inspect stage/error categories, mock provider responses, replay identical candidate outputs through old vs. new parsers, and run the golden set against the new endpoint.

**5.** Before judge/parser rollout, after configuration changes, and periodically in production to detect calibration drift.

**6.** Retry transient timeouts/429s/5xx within deadlines and budgets. Stop retrying invalid credentials, wrong endpoints, broken rubrics, or policy denials.

**7.** `pass_rate = PASS / (PASS + FAIL)`; `coverage = (PASS + FAIL) / eligible_cases`. Report `ERROR`/`INCONCLUSIVE`/`SKIPPED` separately.

**8.** When judge and golden labels disagree, on borderline cases, unstable verdicts, or high-risk release decisions.

**9.** Provider timeouts/429/5xx, schema invalid rate, calibration failures, circuit open, retry rate, and coverage drops.

**10.** Do not use uncalibrated judge verdicts as a quality gate. Hold the evaluation release decision, investigate the judge, and rerun once the evaluator is valid.

## 22. Takeaways

The judge is a component that can fail and misgrade. Count a candidate as `FAIL` only when candidate output exists, the judge executed cleanly, the response matches the schema, the rubric/version match, and the evaluator is reliable. Use `PASS`, `FAIL`, `ERROR`, `INCONCLUSIVE`, `SKIPPED`, `CANDIDATE_ERROR`, and `REVIEW_REQUIRED`; never turn timeouts, malformed JSON, or provider errors into score `0`. Separate candidate execution, evaluator health, and candidate quality metrics; report both pass rate and coverage. Apply bounded retries to transient failures, never retry configuration errors or quality `FAIL`s; fallbacks require explicit policy and provenance. Golden/calibration sets, repeatability tests, and human adjudication catch judge drift and bias. When pass rates drop, verify evaluator health and calibration before concluding a candidate regression. That ensures release decisions rest on valid verdicts rather than being skewed by a broken judge.

### References

- [Spring AI — Chat Client API](https://docs.spring.io/spring-ai/reference/api/chatclient.html): calling `ChatModel` via the `ChatClient` abstraction.
- [Spring AI — Structured Output](https://docs.spring.io/spring-ai/reference/api/structured-output-converter.html): converting model output to structured types and validation limits.
- [Spring AI — Observability](https://docs.spring.io/spring-ai/reference/observability/index.html): observing Spring AI components.
- [OpenTelemetry — Exception Recording](https://opentelemetry.io/docs/specs/semconv/exceptions/exceptions-spans/): recording exceptions in spans.
- [Resilience4j — Retry](https://resilience4j.readme.io/docs/retry): retry policies and attempt limits.
- [Resilience4j — CircuitBreaker](https://resilience4j.readme.io/docs/circuitbreaker): protecting dependencies when errors surge.
- [NIST — AI Risk Management Framework](https://www.nist.gov/itl/ai-risk-management-framework): validity, reliability, measurement, and monitoring for AI systems.
- [NIST — AI RMF Playbook](https://airc.nist.gov/AI_RMF_Knowledge_Base/Playbook): guidance on managing, measuring, and monitoring AI risks.
- [OWASP — Top 10 for LLM Applications](https://owasp.org/www-project-top-10-for-large-language-model-applications/): prompt injection and risks when using LLM judges.
- [Google — Rules of Machine Learning](https://developers.google.com/machine-learning/guides/rules-of-ml): measurement, baselines, and evaluating model changes.
