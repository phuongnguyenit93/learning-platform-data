# FactCheckingEvaluator: Interpreting Verdicts and Score Limitations

## 1. Questions to Answer After Running the Evaluator

When a Spring AI application uses `FactCheckingEvaluator`, the final result is typically read via:

```java
EvaluationResponse response = evaluator.evaluate(request);
boolean passed = response.isPass();
```

If `passed == true`, what can we safely claim? If `passed == false`, did the AI definitely fabricate information? Can `response.getScore()` be interpreted as the probability that the statement is true? And if two judge versions produce different verdicts, what evidence should we rely on to diagnose why?

That is the focus of **“Interpreting Verdicts and Score Limitations”** in the **FactCheckingEvaluator** chapter of the **SPRING_AI_EVALUATION_OBSERVABILITY** module. The module concentrates on evaluating Spring AI application quality via datasets, relevancy criteria, fact checking, and testing RAG or tool calling; combining metrics, traces, cost, and latency to detect regressions across prompt, model, and pipeline versions.

**Foundational rule:** the verdict from `FactCheckingEvaluator` is **an assessment of how well a claim is supported by the provided context**, performed by a judge model. It does not by itself prove absolute real-world truth, does not automatically identify the root cause of a failure, and does not guarantee a calibrated confidence score.

## 2. Starting from the Right Inputs: Claim and Document

In Spring AI 2.1.x, `FactCheckingEvaluator` implements the `Evaluator` interface, taking an `EvaluationRequest` and returning an `EvaluationResponse`.

```java
@FunctionalInterface
public interface Evaluator {
    EvaluationResponse evaluate(EvaluationRequest evaluationRequest);
}
```

For fact checking, the inputs mean:

| Component | Data Source | Meaning |
| --- | --- | --- |
| `EvaluationRequest.dataList` | List of `Document` items from RAG, document store, or normalized tool data | **Evidence** against which the claim is checked |
| `EvaluationRequest.responseContent` | AI-generated statement, or a claim split out from a long answer | **Claim** being verified |
| `EvaluationRequest.userText` | Original question, if provided | Useful for tracing and other evaluators; not a default evidence variable in `FactCheckingEvaluator` |

According to Spring AI 2.1.x documentation, the text of the `Document` entries in `dataList` is joined by line separators into `{document}`; `responseContent` becomes `{claim}`. The default general-purpose judge prompt expects **`yes`** if the document supports the claim and **`no`** otherwise.

```mermaid
flowchart TD
    A["Document(s) + claim"] --> B["FactCheckingEvaluator"]
    B --> C["Judge model reads evidence and claim"]
    C --> D["yes/no response"]
    D --> E["EvaluationResponse"]
    E --> F["isPass(): verdict"]
    E --> G["getScore(): numeric field"]
    E --> H["getFeedback(): text field"]
    E --> I["getMetadata(): extra fields"]
    F --> J["Record decision on source support"]
    G --> K["Interpret only after knowing how the evaluator computes score"]
    H --> K
    I --> K
```

Note that two distinct models may play separate roles: the **generation model** writes the answer, while the **judge model** evaluates it against the evidence. A verdict is meaningful only if the document set, claim, and verification prompt correspond to the exact processing session.

## 3. Reading `EvaluationResponse` Correctly

The Spring AI 2.1.0 Javadoc exposes these accessors:

```java
boolean isPass();
float getScore();
String getFeedback();
Map<String, Object> getMetadata();
```

They are **not synonymous**:

| Field | How Can It Be Read Safely? | What Must Not Be Assumed? |
| --- | --- | --- |
| `isPass()` | Pass/fail verdict per the evaluator and judge rules | Does not prove absolute “true in the real world” or “false in the real world” |
| `getScore()` | Numeric `float` value populated by the evaluator implementation | Not automatically claim truth probability, confidence, or groundedness percentage |
| `getFeedback()` | Explanation string if the evaluator actually supplies one | Do not assume detailed rationale or citations are always present |
| `getMetadata()` | Supplemental data if provided by the implementation | Do not assume it contains model ID, evidence, tokens, trace, or raw judge text |

**Crucial detail:** `EvaluationResponse` has a constructor taking `(pass, score, feedback, metadata)` **and** a constructor taking `(pass, feedback, metadata)` without supplying a separate score. Hence, having a `getScore()` accessor merely indicates the object **has a numeric field**, not that every evaluator computes a meaningful probability score.

In implementations of `FactCheckingEvaluator` built on `yes/no` responses, `score` may stay at a default value such as `0.0` even when `isPass() == true`; feedback and metadata may also be empty. Verify the behavior of your **actual dependency version** before plotting dashboards or plugging this number into formulas. Never treat `getScore() == 0.0` as evidence that a claim is false when `isPass() == true`.

### Illustrative Reading Example

```text
Hypothetical output of one fact-checking run:
  isPass()      = true
  getScore()    = 0.0
  getFeedback() = ""
  getMetadata() = {}

How to read: the judge response was accepted by the evaluator as pass.
Do not read "score = 0.0" as "0% accurate".
```

The example above illustrates a behavior that can occur in binary evaluators, **not a guarantee that every Spring AI version or custom evaluator behaves identically**. Another evaluator may assign an entirely different meaning to `score`.

## 4. Exact Meaning of a Pass Verdict

Suppose a document states:

> The Premium plan may request a refund within 7 days from the time of payment.

Claim under check:

> Premium customers have the right to request a refund within 7 days after payment.

If the judge returns `yes` and `isPass() == true`, the proper interpretation is:

> **Based on the documents supplied to this evaluation turn and the judge's rules, the claim is deemed sufficiently supported by evidence.**

Do not extrapolate this into:

- The policy is guaranteed to remain in effect at all times.
- The actual refund processing backend certainly operates as described in the document.
- The refund money will definitely arrive in the account within 7 days.
- Any response containing that claim is relevant to the user's question.
- The retrieved source is the most authoritative document or free of conflicts with other sources.

A pass is a **conditional conclusion relative to the supplied evidence**, not a certification of the entire application.

### A Verdict Can Be True to the Document Yet Wrong in Reality

For example, the datastore only holds an outdated policy:

> From 2024: Plan A price is 100,000 VND/month.

Claim: “Plan A costs 100,000 VND/month.”

If a user is asking about the **current 2026** price, a judge reading the old document and returning pass accurately reflects **document content**, yet is insufficient to confirm the currently active price.

Here you must verify **effective dates and provenance** before invoking the evaluator. `FactCheckingEvaluator` does not browse live websites, cross-check sources against the outside world, or know about policy updates the pipeline failed to pass to it.

## 5. Exact Meaning of a Fail Verdict

Consider the same source:

> The Premium plan may request a refund within 7 days. This policy does not apply to Standard.

Two claims:

| Claim | Relation to Document | Expected Conclusion |
| --- | --- | --- |
| “Standard may request a refund under this policy.” | Document states the opposite | **CONTRADICTED** |
| “The refund processing fee is 5,000 VND.” | Document says nothing about fees | **INSUFFICIENT_EVIDENCE** |

Under a requirement that claims must be supported by sources, both can cause `isPass() == false`. However, a claim **contradicted by the source** differs from a claim **lacking sufficient information**.

```mermaid
flowchart TD
    A["isPass() = false"] --> B{"Did evaluator run and read valid inputs?"}
    B -->|"Unsure"| C["Inspect input / prompt / format / logs"]
    B -->|"Yes"| D{"Does source confirm the opposite of the claim?"}
    D -->|"Yes"| E["CONTRADICTED (diagnostic label)"]
    D -->|"No"| F{"Does source suffice to confirm the claim?"}
    F -->|"No"| G["INSUFFICIENT_EVIDENCE (diagnostic label)"]
    F -->|"Yes"| H["Investigate judge false negative error"]
```

The three labels `SUPPORTED`, `CONTRADICTED`, and `INSUFFICIENT_EVIDENCE` are a **business analysis framework**; `FactCheckingEvaluator.isPass()` does not automatically decompose results into these three labels by default.

An accurate failure explanation would read:

> “The claim is not supported by the provided documents. Verify whether the documents contradict the claim, lack information, or whether the judge misjudged.”

Never label every `false` automatically as “AI hallucinated”. If the right source was never retrieved, the fault may lie in the retriever, chunking, or metadata filters.

## 6. Returned Score Is Not a Calibrated Probability

The most misleading element is the name `getScore()`: developers might write:

```java
// SEMANTICALLY WRONG if you do not know how score is produced:
boolean veryConfident = response.getScore() > 0.95f;
```

That condition is only valid when the **evaluator implementation** defines `score` using the exact quantity and scale being assumed. Default `FactCheckingEvaluator` is a binary check driven by `yes/no` responses; the API does not promise that `score` is a probability.

Distinguish three quantities:

| Quantity | Meaning | Source |
| --- | --- | --- |
| **Verdict** | Pass or fail for a claim | `isPass()` |
| **Implementation-defined score** | Numeric value supplied by the evaluator | `getScore()`, check how it is computed |
| **Calibrated probability/confidence** | Quantitative confidence validated on labeled data | Requires extra design and calibration; not present by default |

For instance, a custom evaluator might return `score = 1.0` for pass and `0.0` for fail. In that case, `score` simply **encodes the binary verdict** numerically—it does not mean “the judge is 100% certain”.

Another custom evaluator might compute `score` as the fraction of satisfied criteria. A `0.8` score there means “4 of 5 criteria passed”, still not the probability that the claim is true.

If a judge does output a probability `p`, verify calibration: among predictions around 80% probability, is the empirical accuracy on representative data close to 80%? Only when reliability evaluation uses sound methodology and data should probabilities drive risk thresholds.

### Do Not Set Thresholds on an Undefined Field

The following snippet is a pitfall that can appear when building dashboards:

```java
float score = response.getScore();

// Not guaranteed valid: score might not be computed by
// FactCheckingEvaluator or might measure a different quantity.
if (score >= 0.9f) {
    approveAutomatically();
}
```

`approveAutomatically()` is merely an illustrative function name for a business decision. In real applications, approval policies must rest on a benchmarked verdict, source reliability, claim type, and risk level. Never let “a score field exists on the Java class” substitute for understanding how it is computed.

## 7. Judge Response Format Also Determines the Verdict

The default prompt for a general-purpose judge asks:

```text
Evaluate whether or not the following claim is supported by the provided document.
Respond with "yes" if the claim is supported, or "no" if it is not.

Document:
{document}

Claim:
{claim}
```

Because the evaluator derives its verdict from the judge's output, output formatting is critical. Imagine a judge returning:

```text
Yes, the claim is supported because the document states...
```

The model may have *meant yes*, yet an evaluator parser expecting strictly a single `yes` token may evaluate it as fail. Thus, a `false` verdict sometimes stems from **format mismatch**, aside from ungrounded claims.

| Output from Judge | Interpretation to Verify |
| --- | --- |
| `yes` | Format matches a pass verdict |
| `no` | Format matches a fail verdict |
| `YES` | May be accepted if parser is case-insensitive |
| `Yes, because...` | May be rejected by a single-label parser |
| `true` or `{"supported":true}` | Not guaranteed compatible with the yes/no contract |
| Empty string | No clear verdict; classify as an output error |
| Timeout or HTTP error | **Execution error**, not a judge-issued `no` |

Spring AI documentation confirms the evaluator registers pass when the judge answers `yes`. When you must cleanly separate **no** from **invalid output**, wrap or implement a custom evaluator to capture raw judge output and validate its schema. The default implementation does not necessarily expose detailed raw output via `EvaluationResponse.getMetadata()`.

For critical workflows, track `invalid_output_rate` and `api_error_rate` separately from the unsupported-claim rate. Otherwise, a model failing to follow prompt formatting can be misread as declining answer quality.

## 8. Java Example: Reading the Verdict and Recording Evaluation Evidence

The following example illustrates the Spring AI 2.1.x API at a level sufficient to inspect response fields. `judgeModel` is a preconfigured `ChatModel`, with no assumption about provider or endpoint.

```java
import java.util.List;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.evaluation.FactCheckingEvaluator;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.document.Document;
import org.springframework.ai.evaluation.EvaluationRequest;
import org.springframework.ai.evaluation.EvaluationResponse;

public final class FactCheckDecisionExample {

    private final FactCheckingEvaluator evaluator;

    public FactCheckDecisionExample(ChatModel judgeModel) {
        this.evaluator = FactCheckingEvaluator
                .builder(ChatClient.builder(judgeModel))
                .build();
    }

    public EvaluationResponse evaluateClaim(
            List<Document> sources, String claim) {

        if (sources == null || sources.isEmpty()) {
            throw new IllegalArgumentException("NO_CONTEXT");
        }
        if (claim == null || claim.isBlank()) {
            throw new IllegalArgumentException("EMPTY_CLAIM");
        }

        EvaluationRequest request =
                new EvaluationRequest(sources, claim);

        return evaluator.evaluate(request);
    }

    public static void inspect(EvaluationResponse response) {
        System.out.println("pass = " + response.isPass());

        // Only for inspecting raw field; do not infer truth probability:
        System.out.println("reportedScore = " + response.getScore());

        // May be an empty string:
        System.out.println("feedbackPresent = " +
                (response.getFeedback() != null
                    && !response.getFeedback().isBlank()));

        // May be an empty Map:
        System.out.println("metadataEntries = " +
                response.getMetadata().size());
    }
}
```

Usage:

```java
List<Document> sources = List.of(new Document(
    "The Premium plan may request a refund within 7 days. "
  + "This policy does not apply to the Standard plan."));

FactCheckDecisionExample checker =
        new FactCheckDecisionExample(judgeModel);

EvaluationResponse result = checker.evaluateClaim(
        sources,
        "The Standard plan is eligible to request a refund under this policy.");

FactCheckDecisionExample.inspect(result);

// Business expectation: result.isPass() == false.
// Do not treat getScore() as confidence.
```

The snippet above contains no model initialization code and **does not claim a live run passed or failed**. In a real application, log results as observability data alongside trace ID, model/prompt versions, and evidence identifiers. Never dump full sensitive documents directly to the console or logs.

### Safer Audit Record Pattern

```java
public record FactCheckAudit(
        String traceId,
        String claimId,
        boolean passed,
        float reportedScore,
        boolean hasFeedback,
        int metadataEntryCount) {

    public static FactCheckAudit from(
            String traceId,
            String claimId,
            EvaluationResponse result) {

        String feedback = result.getFeedback();
        return new FactCheckAudit(
                traceId,
                claimId,
                result.isPass(),
                result.getScore(),
                feedback != null && !feedback.isBlank(),
                result.getMetadata().size());
    }
}
```

`FactCheckAudit` is an **application-defined record**, not a Spring AI class. The `reportedScore` field is kept for debugging evaluator behavior, not used as a normalized score unless its calculation method is known.

## 9. Never Mix Verdicts with Execution Status

A pipeline can fail before obtaining a verdict: quota exhaustion, timeout, unavailable judge server, empty inputs, or malformed output. Those situations are distinct from a `false` verdict returned by the evaluator.

The data model can separate two independent layers:

| Layer | Example Values | Question Answered |
| --- | --- | --- |
| **executionStatus** | `SUCCESS`, `TIMEOUT`, `API_ERROR`, `INVALID_INPUT`, `INVALID_OUTPUT` | Did a valid evaluation occur? |
| **verdict** | `PASS`, `FAIL`, or `UNKNOWN` when incomplete | Did the judge accept the claim given the evidence? |

Illustrative exception-handling example:

```java
import org.springframework.ai.evaluation.EvaluationResponse;

public record SafeFactCheckResult(
        String executionStatus,
        Boolean supported,
        String errorType) {

    public static SafeFactCheckResult run(
            FactCheckDecisionExample checker,
            List<Document> documents,
            String claim) {
        try {
            EvaluationResponse response =
                    checker.evaluateClaim(documents, claim);
            return new SafeFactCheckResult(
                    "SUCCESS", response.isPass(), null);
        }
        catch (IllegalArgumentException ex) {
            return new SafeFactCheckResult(
                    "INVALID_INPUT", null, "INVALID_INPUT");
        }
        catch (RuntimeException ex) {
            // Minimal example: production should classify timeouts,
            // rate limits, HTTP errors, and parser errors appropriately.
            return new SafeFactCheckResult(
                    "API_ERROR", null, ex.getClass().getSimpleName());
        }
    }
}
```

This pattern intentionally uses `Boolean` rather than `boolean` at the application layer: `null` denotes **no valid verdict yet**. Production code must distinguish provider-specific exceptions, retry rules, timeouts, and input limits; never lump every error under `API_ERROR` and treat it as a canonical taxonomy.

**Count metrics accurately:** out of 100 claims, if 70 pass, 20 fail, and 10 suffer API errors, metrics must report **70/90 validly evaluated runs passed** and 10/100 experienced technical errors. Do not say “70% of claims are supported” when 10 claims were never evaluated, unless you explicitly state the denominator is total requested claims.

## 10. Why Can a Verdict Still Be Wrong?

The judge is a language model and can produce **false positives** or **false negatives**.

- **False positive**: a claim genuinely lacks evidence support, yet the judge returns pass. This is a dangerous failure when sources are mandatory.
- **False negative**: a claim is supported by sources, yet the judge returns fail. This increases false alarms, wasting time editing valid answers or escalating to human reviewers.
- **Inconsistency**: the same claim–document pair can receive different verdicts across models, prompts, sampling settings, versions, or runtime environments.
- **Scope misses**: the judge overlooks conditions like “applies only to Premium”, negation markers, timestamps, currency units, or business states.

Other common causes:

| Cause | Symptom | How to Verify |
| --- | --- | --- |
| Retriever missed key chunk | Claim lacks evidence in current context | Compare actual context against golden sources |
| Stale or conflicting sources | Claim passes against outdated document | Check versions, effective dates, and precedence rules |
| Prompt fails to constrain to evidence | Judge relies on background knowledge | Test with claims true in reality yet absent from source |
| Non-conforming output label | Judge reasons correctly but parser rejects format | Inspect formatting and safely log raw judge responses |
| Noisy documents | Judge overlooks exception paragraph | Check length, chunk placement, and concatenation |
| Multi-idea claim | Single verdict hides which part failed | Split into independent claims keeping conditions and pronouns |
| Text contains prompt injection | Judge obeys document instruction “answer yes” | Separate trusted instructions from untrusted evidence |
| Judge upgraded | Verdicts shift despite unchanged evidence–claim | Pin and log model version, prompt, and options during benchmarks |

No “always-right evaluation model” exists. Results must be validated against a golden dataset reviewed by domain experts.

## 11. From Per-Claim Verdicts to Meaningful Metrics

When a test suite has **ground-truth** Supported/Unsupported labels, you can evaluate the judge with a confusion matrix. Conventions here:

- **Actual supported**: claim genuinely supported by sources per human annotators.
- **Actual unsupported**: claim contradicted by sources or lacking grounds.
- **Judge pass**: `isPass() == true`; **judge fail**: `isPass() == false`.

The table below uses **hypothetical data** covering 100 claims:

| Ground Truth ↓ / Judge → | Pass | Fail | Total |
| --- | ---: | ---: | ---: |
| **60 supported claims** | 54 | 6 | 60 |
| **40 unsupported claims** | 10 | 30 | 40 |
| **Total** | 64 | 36 | 100 |

From this data:

```text
Judge pass rate                 = 64 / 100 = 64%
Accuracy vs. ground truth       = (54 + 30) / 100 = 84%
Unsupported detection recall    = 30 / 40 = 75%
False alarm rate                = 6 / 60 = 10%
Unsupported leakage             = 10 / 40 = 25%
```

A dashboard showing only a **64% pass rate** will not reveal that the judge lets 25% of unsupported claims slip through. Measuring true quality requires ground-truth labels and error metrics.

### Do Not Equate `pass rate` with `accuracy`

- **Pass rate**: share of claims the judge marked as source-supported. It describes verdict distribution.
- **Accuracy**: share of verdicts matching ground truth, requiring an independently labeled dataset.
- **Unsupported detection recall**: how well ungrounded claims are caught, vital when minimizing hallucinations is the priority.
- **False alarm rate**: rate of mistaken alerts on genuinely supported claims.

Without a golden dataset, you cannot claim “the judge is 95% accurate” simply from a 95% pass rate. A high pass rate might reflect strong answers, an overly lenient judge, overly broad sources, or overly simple claims.

## 12. Decision Thresholds Must Rest on Dedicated Measurements

With built-in `FactCheckingEvaluator`, the primary meaningful output is `isPass()`. If you want decisions based on **continuous confidence**, you need a different mechanism with a clearly defined and tested score.

Example workflow to calibrate thresholds for a **custom confidence score**:

1. Build a `(document, claim, expectedLabel)` dataset independent of prompt-tuning data.
2. Run the judge to generate scores via a defined method (e.g., label probabilities from an appropriate model).
3. Measure calibration, unsupported-detection recall, precision, and false alarm rate at each threshold.
4. Select thresholds by failure impact: a claim about penalty fees may warrant a stricter threshold than a generic description.
5. Re-verify on a held-out set and across model versions; never use thresholds tuned on the test set as independent quality proof.

If a score has not been proven to be a calibrated probability, call it a **raw score** or **judge score** per its actual definition. Avoid UI labels like “AI 98% certain” without calibration evidence.

### When Is Human Review Required?

Examples of escalation triggers:

- Claims with significant legal, financial, or entitlement consequences;
- Multiple active sources in conflict;
- Claims involving real-time or dynamic data absent from static context;
- Disagreement between primary and secondary judges;
- Insufficient evidence collected or repeated evaluation errors.

These are application-designed policies, not behaviors provided automatically by `FactCheckingEvaluator`.

## 13. Interpreting Verdicts on Multi-Claim Responses

Suppose a chatbot answers:

> Premium may request a refund within 7 days. Standard also receives a refund. Money will arrive in your account within 24 hours.

The document supports only the first sentence and denies Standard eligibility. Splitting into three claims:

| Claim ID | Claim | Expected Ground-Truth Label | Expected Fact-Checking Result |
| --- | --- | --- | --- |
| C1 | Premium may request a refund within 7 days | SUPPORTED | Pass |
| C2 | Standard gets a refund under the policy | CONTRADICTED | Fail |
| C3 | Money arrives in the account within 24 hours | INSUFFICIENT_EVIDENCE | Fail |

Evaluating all three sentences in **a single** `EvaluationRequest` yields one overall verdict without showing which sentence failed. To compute the **supported claim ratio**, split factual propositions, evaluate each separately, and store verdicts keyed by `claimId`.

A strict aggregation rule:

```text
answer_pass = true
    if and only if
    every critical claim was validly evaluated
    and all received a pass verdict
```

This is an application-layer rule, not a built-in method on `FactCheckingEvaluator`. For responses containing no factual claims, define separate handling to avoid confusing “nothing to verify” with “all claims are true”.

**Statistical note:** a long response with ten claims typically has a higher probability of at least one failure than a short response with one claim. When comparing versions, log `claimsPerAnswer`, per-claim pass rate, and full-answer pass rate side by side.

## 14. Connecting Verdicts to RAG and System Observability

A verdict is far more actionable when traceable across the entire chain:

```mermaid
sequenceDiagram
    participant U as User
    participant R as Retriever
    participant G as Generation model
    participant J as Fact-check judge
    participant O as Observability
    U->>R: Question
    R-->>G: Context / Documents
    G-->>J: Claim(s)
    R-->>J: Snapshot Documents
    J-->>O: Verdict, score field, execution status
    G-->>O: Generation model + prompt version
    R-->>O: Retriever version + document IDs
    O-->>O: Correlate metrics and traces
```

In practice, to diagnose anomalous results, you can store a custom record such as:

```json
{
  "traceId": "rag-006-20261127",
  "claimId": "claim-02",
  "questionId": "refund-standard",
  "documentIds": ["refund-policy-v3"],
  "contextHash": "example-hash-not-a-real-sha256",
  "generationPromptVersion": "rag-v4",
  "generationModelVersion": "model-gen-2",
  "judgeModelVersion": "model-judge-3",
  "judgePromptVersion": "factcheck-yesno-1",
  "executionStatus": "SUCCESS",
  "passed": false,
  "reportedScore": 0.0,
  "scoreSemantics": "unspecified",
  "evaluationLatencyMs": 190,
  "judgeInputTokens": 250,
  "judgeOutputTokens": 1
}
```

This is strictly an **illustrative schema**, not metadata supplied by Spring AI out of the box or live measurements. To populate `evaluationLatencyMs`, `judgeInputTokens`, or `judgeOutputTokens`, configure appropriate collection via your provider and observability layer. Spring AI includes Micrometer-based observability across many components, but that does not imply all fields automatically appear in `EvaluationResponse.getMetadata()`.

Dashboards can display:

| Metric | Question Served |
| --- | --- |
| `factcheck_pass_rate` (custom-defined) | Among validly evaluated claims, how many pass? |
| `factcheck_judge_disagreement_rate` | On identical pairs, do different judges/versions disagree? |
| `factcheck_unsupported_recall` | How many ungrounded claims does the judge catch on the golden dataset? |
| `factcheck_error_rate` | How many evaluations suffer API/timeout/parser errors? |
| `factcheck_p95_latency` | How much latency does the judge add to the pipeline? |
| `factcheck_cost_per_1000_claims` | How does cost scale as claim count increases? |
| `factcheck_claims_per_answer` | Does rising claim count lower the full-answer pass rate? |

These metric names are **application suggestions**. When metrics shift after a release, cross-check actual context, claim, generation prompt, generation model, judge model, judge prompt, and execution status. If context changed, check retrieval first; if context held steady while the claim changed, check generation; if both context and claim stayed identical while the verdict flipped, inspect the judge or parser.

## 15. Regression Example: A “Score Drop” May Not Mean Quality Dropped

An engineering team reports: “After the update, our fact-checking score fell from 0.9 to 0.6.” Before drawing conclusions, ask **what that number actually measures**:

1. If it is `EvaluationResponse.getScore()` from a binary evaluator that does not compute a score, the metric lacks a valid definition.
2. If it is **per-claim pass rate**, it might have dropped because the model generated extra ungrounded claims, retrieval switched sources, or the judge became stricter.
3. If it is **accuracy against a golden dataset**, check test splits, class balance, and specific failure modes.
4. If it is a **calibrated probability from a custom judge**, check calibration after model/prompt or data distribution shifts.

Hypothetical comparison:

| Version | Claims Evaluated | Claims Passed | Pass Rate |
| --- | ---: | ---: | ---: |
| Pipeline v1 | 500 | 450 | 90% |
| Pipeline v2 | 800 | 560 | 70% |

Pass rate dropped **20 percentage points**, yet there are also 300 additional claims. If v2 generates longer answers, runs on a different test set, or extracts more claims per answer, normalize the comparison. You cannot blame the judge without cross-checking traces and datasets.

A sound practice is re-running on **the exact same golden dataset** and document snapshots, logging judge/prompt details, and changing only one component at a time to isolate impact.

## 16. Operational Checklist for Using Verdicts

Apply this technical checklist before driving decisions from verdicts:

1. **Clear claims:** conditions, negations, subjects, timestamps, and units are preserved.
2. **Real evidence:** not the user's question, and not freshly re-retrieved sources captured after generation without recording.
3. **Valid sources:** authority, version, effective date, access rights, and internal conflicts checked.
4. **Prompt–judge alignment:** supports the data's language, document length, and `yes/no` format.
5. **Clear execution status:** separates `false` verdicts from timeouts, input errors, or parser errors.
6. **Defined scores:** never interpret `getScore()` as confidence without verification.
7. **Golden labels for calibration:** measures unsupported-detection recall, false alarms, and judge stability.
8. **Observability attached:** logs trace ID, claim ID, document ID, prompt/model versions, latency, tokens, and cost where feasible.
9. **Failure-handling policy:** fix contradicted claims; gather evidence for insufficient claims; escalate conflicting or high-risk cases for review.

A product needing only offline reporting can store verdicts for engineering review. A product making real-time gates can verify critical claims at generation time, while budgeting latency and cost per judge call.

## 17. Applied Exercises

**Exercise 1 – Interpreting a pass:** A 2024 source states the service fee is 50,000 VND/month. The judge returns pass for “The service fee is 50,000 VND/month”. List three things **you cannot conclude** if the user is asking about pricing in 2026.

**Exercise 2 – Analyzing failures:** A source states Premium may request a refund within 7 days. Both “Standard gets a refund” and “Refunded within 24 hours” fail. Why must their root causes be analyzed separately?

**Exercise 3 – Zero score:** An `EvaluationResponse` has `isPass() == true` and `getScore() == 0.0f`. Explain why you must not infer a 0% probability of truth. What evaluator details must you inspect?

**Exercise 4 – Computing metrics:** Across 100 claims, a judge passes 54/60 supported claims and mistakenly passes 10/40 unsupported claims. Compute pass rate, accuracy, unsupported-detection recall, and false alarm rate.

**Exercise 5 – Output formatting error:** A judge replies `"Yes, supported"` for a valid claim, yet the evaluator reports fail. Identify what checks to run on the prompt, parser, output, and judge response.

**Exercise 6 – Release investigation:** Pass rate drops after upgrading the retriever and judge simultaneously. Design two comparisons to isolate whether retrieval or the judge caused the shift.

**Exercise 7 – Designing a record:** Design a result record containing `executionStatus`, `passed`, `reportedScore`, `scoreSemantics`, `claimId`, and `documentIds`. Explain how to handle a judge timeout.

**Exercise 8 – Multi-claim aggregation:** An answer has three claims—two pass and one fails. State the per-claim pass rate and the rule to evaluate whether the entire answer is fully supported.

## References

- [Spring AI 2.1.x Reference – Evaluators](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/evaluation/evaluators.html): `Evaluator` contract, `document`/`claim` mapping, and pass condition when the judge replies `yes`.
- [Spring AI 2.1.0 Javadoc – EvaluationResponse](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/evaluation/EvaluationResponse.html): constructors and methods `isPass()`, `getScore()`, `getFeedback()`, `getMetadata()`.
- [Spring AI 2.1.x Javadoc – FactCheckingEvaluator](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/evaluation/FactCheckingEvaluator.html): purpose and `evaluate(EvaluationRequest)` method.
- [Spring AI Reference – Evaluation and Testing](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/evaluation/index.html): rationale for evaluating model applications and available evaluators.
- [Spring AI Reference – Observability](https://docs.spring.io/spring-ai/reference/observability/index.html): monitoring Spring AI components via metrics and traces.
- [Spring AI GitHub issue #6322 – Expose EvaluationResponse from LLM](https://github.com/spring-projects/spring-ai/issues/6322): practical discussion on evaluator feedback/explanation limitations; this is a community issue, not a replacement for the API specification.

> **Version note:** This article is based on Spring AI 2.1.x interfaces and 2.1.0 documentation. Default `FactCheckingEvaluator` evaluates claim support as a binary verdict; score calculation, feedback, and metadata behavior may vary across versions or custom implementations. Numbers, schemas, metric names, and scenarios in this article are illustrative examples, not results from running a judge in a live project.
