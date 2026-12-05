# Distinguishing the Meaning of isPass and score Across Implementations

## 1. Same EvaluationResponse, Not the Same Scoring Scale

Consider a RAG application answering the question: "How long is the refund window?". The retrieved document states "Within 30 days from the delivery date", while the system answers: "You can request a refund within 30 days".

When evaluating this answer, one evaluator may return:

```text
isPass() = true
getScore() = 1.0
```

Another evaluator may return:

```text
isPass() = true
getScore() = 0.0
```

These two responses **do not necessarily contradict each other**. In Spring AI, `isPass()` is **an implementation's pass/fail verdict**, whereas `getScore()` is **a value that the implementation chooses how to populate**. There is no universal contract requiring every evaluator to return scores in `[0, 1]`, apply a `0.5` threshold, or treat scores as correctness probabilities.

This lesson belongs to the **Evaluator API** chapter of the **SPRING_AI_EVALUATION_OBSERVABILITY** module. The module aims to evaluate Spring AI application quality using datasets, relevance criteria, fact checking, and testing RAG and tool flows; while connecting results with metrics, traces, cost, and latency to analyze quality regressions across prompt, model, and pipeline versions.

**Learning objectives**

1. State clearly what `isPass()` and `getScore()` express, and what they do not express on their own.
2. Interpret values accurately from `RelevancyEvaluator` and `FactCheckingEvaluator` provided by Spring AI.
3. Design `pass` and `score` conventions for custom evaluators; separate quantitative scores from mandatory criteria.
4. Aggregate results across many cases/criteria without mixing incompatible scales.
5. Avoid misclassifying judge failures, missing data, or rubric changes as unfounded quality regressions.

## 2. The API Contract Does Not Mandate Scoring Rules

Spring AI provides the interface:

```java
package org.springframework.ai.evaluation;

@FunctionalInterface
public interface Evaluator {
    EvaluationResponse evaluate(EvaluationRequest evaluationRequest);
}
```

The input `EvaluationRequest` can contain the user's question, a list of `Document` instances as context, and the answer content to evaluate. The output `EvaluationResponse` provides these getters:

```java
boolean isPass();
float getScore();
String getFeedback();
Map<String, Object> getMetadata();
```

The two constructors of `EvaluationResponse` in the Spring AI 2.1.0 Javadoc are:

```java
// With score parameter:
new EvaluationResponse(
    boolean pass,
    float score,
    String feedback,
    Map<String, Object> metadata
);

// Without score parameter:
new EvaluationResponse(
    boolean pass,
    String feedback,
    Map<String, Object> metadata
);
```

The `new EvaluationResponse(boolean ...)` lines above describe **API signatures**, not Java statements that compile verbatim.

| Member | Guaranteed by the API Contract | Not Guaranteed by the Contract |
|---|---|---|
| `isPass()` | Is the boolean value returned by the evaluator | That all other criteria also pass; that the judge is definitely right |
| `getScore()` | Is a readable `float` value | Same scale/threshold/semantics across all evaluators |
| `getFeedback()` | Has a getter for textual feedback | That an explanation is always present or always reliable evidence |
| `getMetadata()` | Has a getter for a metadata map | That `runId`, rubric, or failed claim lists are always present |

**Key design rule:** when an API does not define how scores are computed, consumers must check the implementation or the contract published by the engineering team before feeding `score` into dashboards or test gates.

### 2.1. How to Read a Result

Consider:

```java
EvaluationResponse verdict = evaluator.evaluate(request);

boolean passed = verdict.isPass();
float score = verdict.getScore();
String feedback = verdict.getFeedback();
```

Avoid writing a blanket condition like:

```java
// WRONG when applied indiscriminately to every Evaluator:
boolean passed = verdict.getScore() >= 0.5f;
```

This condition silently **replaces the evaluator's rules** with a caller-invented threshold. It can turn a passing verdict into a fail, or vice versa. If the application wants to enforce a different threshold, it must explicitly declare that as **a new policy** at the consumer layer, version it, and verify scale compatibility.

## 3. Distinguishing Five Frequently Confused Concepts

| Term | Accurate Understanding | Example |
|---|---|---|
| **Verdict / pass** | The evaluator's final pass/fail judgment for one criterion | The answer is judged grounded in context |
| **Raw score** | The numeric value returned by the implementation | `0.0`, `1.0`, `4.0`, `0.75` |
| **Rubric / scale** | Convention for producing scores and whether higher or lower is better | `1–5`, higher is better |
| **Threshold** | Cutoff or rule converting a score into pass | `score >= 0.8` with no mandatory rule violations |
| **Confidence / probability** | A well-defined and calibrated probability | 20% error probability after calibration verification |

**Raw score is not confidence.** Returning `0.8f` does not turn the result into "80% sure it's correct". Passing 4 out of 5 conditions, a 4/5 rubric rating, and an 80% probability are three completely different quantities.

**Pass is not absolute correctness.** If only relevance is scored, `isPass()==true` states that the answer meets the relevance criterion under the judge method used; it does not prove every claim in the answer is true.

**Threshold is not model quality.** Raising a threshold from `0.7` to `0.9` can drop the pass rate even when every model output is unchanged. Record the threshold/rubric version when comparing runs.

## 4. RelevancyEvaluator: pass and score Move Together as a Binary Verdict

`org.springframework.ai.chat.evaluation.RelevancyEvaluator` is Spring AI's built-in implementation for asking a judge model whether an answer fits the user's question and provided context.

In the Spring AI 2.1.x implementation inspected in source, the evaluator sends three components to the judge prompt:

```text
query    = original question (userText)
response = answer to score (responseContent)
context  = Document contents in dataList
```

The default prompt asks the judge to reply with only `YES` or `NO`. The implementation trims/normalizes the output string and compares it against `yes` (case-insensitive). Equivalent illustrative logic:

```java
// PSEUDOCODE summarizing the implementation;
// not a verbatim copy of Spring AI source code.
String judgeText = callJudgeWithQueryResponseContext(request);
String normalized = judgeText == null ? "" : judgeText.strip();

boolean passing = "yes".equalsIgnoreCase(normalized);
float score = passing ? 1.0f : 0.0f;

return new EvaluationResponse(
    passing, score, "", Map.of()
);
```

**Interpretation under this implementation:**

| Judge replies | `isPass()` | `getScore()` | Interpretation |
|---|---:|---:|---|
| `YES` | `true` | `1.0` | Judge gives a relevant verdict |
| `NO` | `false` | `0.0` | Judge gives an irrelevant verdict |
| `yes`, after whitespace trimming | `true` | `1.0` | Case-insensitive |
| `YES, because the answer is on topic` | May be `false` | `0.0` | Strict parser does not match the whole string as `YES` |
| Empty response | `false` in null-safe parser logic | `0.0` | Not necessarily proof that the application answer is wrong |

The `1.0` score here is **an encoding of a positive verdict**, not a continuous relevance score. You do not get values like `0.73` from this evaluator to interpret as "73% relevant".

### 4.1. Consequences of a Strict Parser

A judge model might output:

```text
Yes, the answer is relevant because it matches the context.
```

A human reader sees an affirmation. Yet if the parser requires **the entire response** to equal `YES`, the result can be `pass=false` and `score=0`.

That can be **a judge output-format compatibility error**, not necessarily a quality defect in the answer under test.

How to handle it:

1. Use a prompt requiring exactly one token `YES`/`NO`; tune max output tokens if the provider supports it.
2. Write tests with a mock judge returning `YES`, `NO`, `YES.`, empty strings, and malformed outputs to understand the parser in your dependency version.
3. When multi-field feedback/JSON is needed, write a dedicated evaluator or adapter with a clear output structure rather than changing the prompt and assuming the built-in parser can read it.
4. Track judge execution/formatting errors separately when the application has data to identify them; do not automatically interpret every `false` as "application LLM answered off-topic".

### 4.2. When Can You Average the Score?

Because the standard `RelevancyEvaluator` score is `0` or `1` aligned with pass, given **N successfully evaluated cases using the same parser/rubric version**, we have:

\[
\operatorname{mean(score)}=\frac{\#\text{pass}}{N}=\operatorname{passRate}
\]

This is an **identity resulting from this specific score assignment**. Do not carry that conclusion over to `FactCheckingEvaluator` or custom evaluators when they do not assign scores the same way.

For example: 7 passes, 3 fails ⇒ pass rate `7/10=70%` and mean(score) also equals `0.7` for that specific binary batch. That does **not** mean each answer is 70% accurate.

## 5. FactCheckingEvaluator: Use isPass, Do Not Use score as a Proxy

`org.springframework.ai.chat.evaluation.FactCheckingEvaluator` checks whether a claim in the answer is supported by the context document.

Default inputs focus on:

```text
document = supporting document content
claim    = statement/answer to verify
```

Spring AI provides factory methods for standard models and a prompt variant tailored for Bespoke Minicheck:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.evaluation.FactCheckingEvaluator;
import org.springframework.ai.chat.model.ChatModel;

public final class JudgeConfigurationExample {

    public static FactCheckingEvaluator create(ChatModel judgeModel) {
        return FactCheckingEvaluator
            .builder(ChatClient.builder(judgeModel))
            .build();
    }

    public static FactCheckingEvaluator createForMinicheck(
            ChatModel minicheckModel) {
        return FactCheckingEvaluator.forBespokeMinicheck(
            ChatClient.builder(minicheckModel)
        );
    }
}
```

Note: the `forBespokeMinicheck` variant uses a prompt specific to that model; an appropriate provider/model must be configured. The example above only instantiates the evaluator and does not invoke the model API.

In the Spring AI 2.0.x/2.1.x implementation branch inspected, `FactCheckingEvaluator` constructs `EvaluationResponse` using the **three-argument constructor without passing a score**:

```java
// PSEUDOCODE illustrating result characteristics:
boolean passing = judgeSaidYes;
return new EvaluationResponse(passing, "", Map.of());
```

The constructor without a score parameter initializes `score` to `0.0f` by default in that implementation. Therefore:

| Fact-checking verdict | `isPass()` | `getScore()` | Interpretation |
|---|---:|---:|---|
| Claim judged supported by judge | `true` | `0.0` | Fact check passes; **no meaningful quantitative score** |
| Claim judged unsupported by judge | `false` | `0.0` | Fact check fails; score is still 0 |
| Judge outputs format outside `YES`/`NO` | May be `false` depending on parser | `0.0` | Inspect judge output and implementation version |

**Biggest pitfall of this lesson:** `FactCheckingEvaluator.isPass() == true` at the same time as `getScore() == 0.0f` can be completely normal behavior. Never flip a passing verdict to fail just because "the score is 0".

A dashboard computing average fact-checking scores from `getScore()` may always display `0` even when the system passes most cases. To report the fact-checking success rate, **count `isPass()`** and divide by the number of successfully evaluated cases.

> Score assignment and parsers are **implementation details** and may change across releases. When upgrading Spring AI, inspect the source/bytecode or write regression tests pinned to the exact version before relying on this behavior. The "default score of 0" description reflects the inspected implementation branch; the Javadoc declares constructors/getters without defining score semantics for every evaluator.

### 5.1. Proof Without Calling an LLM

You can immediately see the difference between the three- and four-argument constructors using the `EvaluationResponse` API itself:

```java
import java.util.Map;

import org.springframework.ai.evaluation.EvaluationResponse;

public class ScoreConstructorExample {

    public static void main(String[] args) {
        EvaluationResponse passWithoutScore =
            new EvaluationResponse(true, "supported", Map.of());

        EvaluationResponse passWithBinaryScore =
            new EvaluationResponse(true, 1.0f, "supported", Map.of());

        System.out.println(passWithoutScore.isPass()); // true
        System.out.println(passWithoutScore.getScore()); // 0.0

        System.out.println(passWithBinaryScore.isPass()); // true
        System.out.println(passWithBinaryScore.getScore()); // 1.0
    }
}
```

Both objects pass. They differ in **the decision to supply a score** when constructing the response. In implementations that omit score, `0.0` should be treated as **a score with no published semantics**, rather than evidence of low quality.

## 6. Comparison Matrix Across Implementations

| Implementation | What does `isPass()` mean? | Typical score rule | Can you average `getScore()` to report quality? |
|---|---|---|---|
| Built-in `RelevancyEvaluator` | Judge replies `YES` given query, response, context | `1.0` if pass, `0.0` if not | Equivalent to pass rate only for the same implementation/rubric and evaluated batch |
| Built-in `FactCheckingEvaluator` | Claim is judged supported by sources | Has a branch returning `0.0` even when `pass=true` because no score is passed | **No**; use pass rate from `isPass()` |
| Custom length-check evaluator | Length satisfies limit | May be `1/0` or character ratio, depending on design | Only when a clear, goal-appropriate score convention exists |
| Custom JSON-schema evaluator | Content matches schema | May be `1/0` only; or no score provided | Not by default |
| Custom rubric evaluator | Rubric score and mandatory rules satisfied | E.g., `1–5` integer or normalized `0–1` | Only within the same rubric/scale/version |
| Custom composite evaluator | Composite rule satisfied, e.g., relevance **and** factuality both pass | Must be defined by the application; no default | Never average scores from different scales blindly |
| Custom tool-flow evaluator | Tool selection/arguments/result match the case | May have multiple sub-criteria, each with its own label | Must define aggregation rules and store details |

In the table, custom evaluators are **design examples**, not mandatory built-in Spring AI classes. The `Evaluator` interface itself only specifies taking a request and returning a response, without restricting how scores are computed.

## 7. Two Evaluators Scoring the Same Answer Can Produce Different Passes

Suppose:

```text
userText:
  "How long is the refund request window?"

dataList:
  "Current policy: request a refund within 30 days of receiving the order."

responseContent:
  "You have 90 days to request a refund."
```

The answer is still **on the right topic of the refund deadline**, yet the number of days **is not supported by the document**.

| Evaluation method | Expected outcome from annotators | Interpretation limit |
|---|---|---|
| Topical relevance | May pass because it answers the kind of information asked | Does not confirm the number 90 is accurate |
| Strict context-aware relevance | May fail due to mismatch with the 30-day context | Depends on rubric and judge |
| Factual support | Fails because "90 days" contradicts "30 days" in source | Does not automatically verify whether the source is the latest policy |
| Correctness against gold answer 30 days | Fails | Requires independent ground truth |
| "One short sentence" format | May pass | Evaluates formatting only |

Note: built-in `RelevancyEvaluator` **does include context in its prompt**, so you cannot assert it will definitely pass "90 days" in this scenario. The takeaway is that **different criteria measure different dimensions**; actual behavior must be verified against a labeled dataset.

### 7.1. Example Calling Both Built-In Evaluators

```java
import java.util.List;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.evaluation.FactCheckingEvaluator;
import org.springframework.ai.chat.evaluation.RelevancyEvaluator;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.document.Document;
import org.springframework.ai.evaluation.EvaluationRequest;
import org.springframework.ai.evaluation.EvaluationResponse;

public final class BuiltInEvaluatorComparison {

    public static void compare(ChatModel judgeModel) {
        EvaluationRequest request = new EvaluationRequest(
            "Refund deadline?",
            List.of(new Document(
                "Policy: 30-day refund window from order delivery."
            )),
            "You have 90 days to request a refund."
        );

        var relevance = new RelevancyEvaluator(
            ChatClient.builder(judgeModel)
        );
        var factuality = FactCheckingEvaluator
            .builder(ChatClient.builder(judgeModel))
            .build();

        EvaluationResponse r = relevance.evaluate(request);
        EvaluationResponse f = factuality.evaluate(request);

        System.out.printf(
            "relevance: pass=%s score=%s%n",
            r.isPass(), r.getScore()
        );

        System.out.printf(
            "factuality: pass=%s score=%s%n",
            f.isPass(), f.getScore()
        );
    }
}
```

This is an integration example requiring a valid `ChatModel` and judge model connection. **Do not hardcode expected runtime outputs** because judge responses depend on the model, prompt, context, and parser behavior. The program only illustrates reading verdicts/scores separately per implementation.

## 8. Designing score and pass for Custom Evaluators

A well-designed implementation should document at least:

| Custom Contract Component | What to Document |
|---|---|
| `criterion` | Which property is being evaluated? |
| `scale` | Which values are valid? `0–1`, `1–5`, or `0/1`? |
| `direction` | Is higher better or lower better? |
| `threshold` | What score is required to pass? |
| `hardConstraints` | Which condition failures block passing regardless of score? |
| `missingDataPolicy` | When data is missing, is it fail, skip, or evaluation error? |
| `rubricVersion` | Which version of the scoring logic applies? |

### 8.1. Example: Scoring Two Requirements with a Proportional Score and Mandatory Conditions

Task: the answer must include **a policy code** and **a deadline**, where the deadline is mandatory. Score by the fraction of the two conditions present; pass only when both are present.

```java
import java.util.Map;
import java.util.Objects;

import org.springframework.ai.evaluation.EvaluationRequest;
import org.springframework.ai.evaluation.EvaluationResponse;
import org.springframework.ai.evaluation.Evaluator;

public final class PolicyFieldsEvaluator implements Evaluator {

    @Override
    public EvaluationResponse evaluate(EvaluationRequest request) {
        Objects.requireNonNull(request, "request");

        String content = Objects.requireNonNull(
            request.getResponseContent(),
            "responseContent"
        );

        boolean hasPolicyCode = content.contains("RF-30");
        boolean hasDeadline = content.contains("30 days");

        int matched = (hasPolicyCode ? 1 : 0)
            + (hasDeadline ? 1 : 0);

        float score = matched / 2.0f;

        // Both are required: the threshold here is effectively 1.0.
        boolean pass = hasPolicyCode && hasDeadline;

        String feedback = pass
            ? "Both policy code and deadline are present."
            : "Missing RF-30 code or 30 days deadline.";

        return new EvaluationResponse(
            pass,
            score,
            feedback,
            Map.of(
                "criterion", "policy-required-fields",
                "rubricVersion", "v1",
                "scale", "0-to-1",
                "threshold", 1.0f,
                "hasPolicyCode", hasPolicyCode,
                "hasDeadline", hasDeadline
            )
        );
    }
}
```

Typical outputs:

| `responseContent` | `score` | `pass` |
|---|---:|---:|
| "Under RF-30, the deadline is 30 days." | `1.0` | `true` |
| "Under RF-30, you may request a refund." | `0.5` | `false` |
| "The deadline is 30 days." | `0.5` | `false` |
| "You may request a refund." | `0.0` | `false` |

This evaluator **checks string presence**, not whether a statement is factually true. "Does not apply a 30 days deadline" still contains the phrase `30 days`, so verifying meaning requires appropriate rubrics/logic.

### 8.2. Example: High Score Yet pass Is Still false

Suppose a validator has five style criteria plus one hard constraint **containing no information contradicting the source**:

```text
styleScore = 0.96              // Style score computed by a separate evaluator
grounded = false               // Mandatory groundedness condition
pass = styleScore >= 0.80 AND grounded
     = false
```

`isPass()==false` even though `score==0.96` **is not a contradiction**: the score and the verdict check different things. However, if you design a single `EvaluationResponse` holding both, state clearly in metadata that `score` here is the **style score**, while `pass` includes groundedness.

A cleaner practice is usually **keeping two separate `EvaluationResponse` instances**, then combining verdicts at the test layer, because a single score easily obscures which criterion failed.

### 8.3. Example: Lower Score Still Passes When Allowed by the Rubric

An evaluator checking "at least 3 of 4 optional fields" might return:

```java
EvaluationResponse result = new EvaluationResponse(
    true,
    0.75f,
    "Met 3/4 conditions; required minimum is 3.",
    Map.of(
        "criterion", "optional-fields",
        "rubricVersion", "v1",
        "requiredMinimum", 3,
        "matched", 3,
        "total", 4
    )
);
```

The 0.75 score is **the proportion of satisfied conditions**, not a 75% confidence level.

## 9. When Should You Omit Score?

Some checks are inherently **pass or fail** and have no meaningful quality ordering: "Is the JSON valid?", "Did the tool pass the right order ID?", "Was a strict limit exceeded?".

For such evaluators, there are two transparent choices:

1. **Represent verdict only**; use the constructor without a score parameter and document that `getScore()` is not a meaningful metric.
2. **Represent a binary `0/1` score**; document `score=1` for pass, `0` for fail.

These two choices cannot be swapped silently once score-based reports have been built.

Example for a JSON check:

```java
EvaluationResponse formatResult =
    new EvaluationResponse(
        true,
        "JSON is valid against the current schema.",
        Map.of(
            "criterion", "json-schema",
            "schemaVersion", "1.4"
        )
    );
```

Here, passing status is read via `formatResult.isPass()`. Never treat it as a failure simply because `getScore()` defaults to 0.

If a report requires a shared score column, display `score` as **unavailable/not applicable** at the reporting layer when an implementation provides no score semantics; do not treat `0` as poor quality. Because the Java `float` API cannot represent `null`, applications need **metadata or evaluator configuration** to distinguish "no score" from "an actual score of 0".

## 10. Aggregating Multiple Implementations: Never Add or Subtract Scores Arbitrarily

Suppose one case produces these results:

| Criterion | `pass` | `score` | Meaning |
|---|---:|---:|---|
| Built-in relevance | `true` | `1.0` | Encodes YES verdict |
| Built-in fact checking | `true` | `0.0` | Score carries no discriminative value |
| Custom length check | `true` | `1.0` | Within limit |
| Custom completeness | `false` | `0.75` | Covered 3/4 points, all 4 required |

A flawed calculation:

```text
averageScore = (1.0 + 0.0 + 1.0 + 0.75) / 4
             = 0.6875
pass = averageScore >= 0.7
     = false
```

This conclusion is **unreliable** because one `0` score does not mean "failure", and `0.75` belongs to a different rubric. The `0.7` threshold was not defined by any evaluator either.

### 10.1. Safe Aggregation: Keep Verdicts Per Criterion

If all criteria are mandatory:

```java
import java.util.Map;

import org.springframework.ai.evaluation.EvaluationResponse;

public final class GatePolicy {

    public static boolean allRequiredPass(
            Map<String, EvaluationResponse> results) {

        if (results.isEmpty()) {
            throw new IllegalArgumentException(
                "Missing results for mandatory criteria"
            );
        }

        return results.values().stream()
            .allMatch(EvaluationResponse::isPass);
    }
}
```

This snippet is only valid if the caller guarantees `results` contains **all mandatory criteria** and every entry is a valid verdict. If one criterion is missing and an incomplete map is passed, `allMatch` can produce a false pass. In real systems, validate the set of required keys before aggregating.

Example application policy:

```text
casePass =
    relevancePass
    AND factCheckingPass
    AND toolUsePass
```

This is an **application-defined AND rule**, not a default Spring AI feature. It can be replaced with a severity-tiered policy (critical/non-critical), which should be versioned and documented with rationale.

### 10.2. When a Composite Score Is Required

Compute one only after defining completely:

- Valid score scale and optimization direction for each criterion.
- Score normalization rules; criteria without scores must be excluded or mapped via a published rule.
- Weights and their business meaning.
- Hard constraints evaluated **independently** of the composite score.
- Handling of evaluator errors, skipped cases, missing documents, and out-of-range values.

For example, with two **custom** evaluators, both providing `[0,1]` scores for quantities calibrated to be comparable:

\[
S=0.6S_{\text{accuracy}}+0.4S_{\text{completeness}}
\]

If `accuracy=0.9` and `completeness=0.7`, then `S=0.82`. Yet this is an **application-defined formula**. You may still need `accuracyPass==true` as a blocking condition; otherwise, a high completeness score could mask a serious fact-checking failure.

Never plug the built-in `FactCheckingEvaluator`'s `score` into this formula when its score does not follow the assumed scale.

## 11. Distinguishing Evaluation Failures from Judge or Pipeline Errors

The orchestration layer should track three independent states:

```mermaid
flowchart TD
    START["Start evaluating a case"] --> CALL["Call evaluator"]
    CALL --> CHECK{"Valid verdict?"}
    CHECK -->|"No: timeout/exception/invalid parse"| ERROR["EVALUATION_ERROR"]
    CHECK -->|"Yes"| PASS{"isPass()?"}
    PASS -->|"true"| OK["EVALUATED_PASS"]
    PASS -->|"false"| NOK["EVALUATED_FAIL"]
```

This is an **application reporting model**, not a built-in enum. Many built-in evaluators may return `pass=false` when the judge outputs an unexpected format without throwing a separate error; to tell them apart, inspect the raw judge response via an adapter or appropriate observability hooks.

| Scenario | Reliable `EvaluationResponse`? | Recommended Recording |
|---|---|---|
| Judge returns valid `NO` | Yes | `EVALUATED_FAIL` |
| Judge returns valid `YES` | Yes | `EVALUATED_PASS` |
| Judge returns `YES, because...` causing parser mismatch | May yield `false` from parser; insufficient to claim content failure | Inspect judge output and flag format error if evidenced |
| Judge model timeout or HTTP error | No normal verdict | `EVALUATION_ERROR` |
| Insufficient documents for fact-checking criterion | Insufficient evidence to conclude per rubric | `SKIPPED` or data error per policy |
| Tool failed, application could not produce an answer | Cannot evaluate answer normally | Record application pipeline error separately |

Forcing every error into `pass=false` makes the application pass rate plummet on days the judge service has an outage. Dropping all errors without reporting coverage yields overly optimistic metrics. Publish both **quality pass rate** and **evaluation coverage/error rate**.

## 12. Dataset Reporting: Denominators and Labels Must Be Consistent

Suppose there are 100 test cases:

```text
Total cases:                100
Evaluated, pass:             78
Evaluated, fail:             12
Judge errors:                 8
Skipped (missing data):       2
```

Then:

\[
\operatorname{qualityPassRate}=\frac{78}{78+12}=86.67\%
\]

\[
\operatorname{evaluationCoverage}=\frac{78+12}{100}=90\%
\]

\[
\operatorname{judgeErrorRate}=\frac{8}{100}=8\%
\]

Never report "78% pass rate" alone without clarifying the denominator and the 10 cases lacking verdicts.

### 12.1. Score-Independent Pass Rate Function

Java example operating on results filtered to cases **that actually received a verdict**:

```java
import java.util.List;

import org.springframework.ai.evaluation.EvaluationResponse;

public final class QualityMetrics {

    private QualityMetrics() {}

    public static double passRate(List<EvaluationResponse> evaluated) {
        if (evaluated.isEmpty()) {
            throw new IllegalArgumentException(
                "No validly evaluated cases"
            );
        }

        long count = evaluated.stream()
            .filter(EvaluationResponse::isPass)
            .count();

        return (double) count / evaluated.size();
    }
}
```

This function uses the exact same definition for relevance, fact checking, and custom evaluators. Report pass rate **separately per criterion**, because the same answer can pass relevance while failing factuality.

### 12.2. Criterion Record with Full Semantics

Example **application-designed report schema**:

```json
{
  "runId": "run-2026-11-27-01",
  "caseId": "refund-010",
  "criterion": "fact-check",
  "evaluatorImplementation": "FactCheckingEvaluator",
  "springAiVersion": "2.1.0",
  "judgeModel": "judge-model-id",
  "judgePromptVersion": "fact-yes-no-v1",
  "status": "EVALUATED_PASS",
  "pass": true,
  "rawScore": 0.0,
  "scoreSemantics": "not-applicable",
  "normalizedScore": null,
  "rubricVersion": "policy-fact-v1",
  "retrievalIndexVersion": "refund-index-v3"
}
```

Here `rawScore=0.0` is the readable technical value; `scoreSemantics="not-applicable"` and `normalizedScore=null` prevent readers from **misinterpreting 0 as a poor quality score**. Version, ID, and status fields are stored by the evaluation system at the reporting layer and do not appear automatically from `EvaluationResponse`.

If `evaluatorImplementation` or the parser changes between two runs, direct score comparisons can lose meaning. Keep a fixed set of answers to test **the judge itself** before and after upgrades.

## 13. Example Unit Test Locking Down Score Rules Before CI

Using the `EvaluationResponse` API, you can write a deterministic unit test to lock down constructor semantics:

```java
import java.util.Map;

import org.junit.jupiter.api.Test;
import org.springframework.ai.evaluation.EvaluationResponse;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

class EvaluationResponseScoreContractTest {

    @Test
    void booleanPassCanBeTrueWhileScoreIsDefaultZero() {
        EvaluationResponse response =
            new EvaluationResponse(
                true,
                "Supported by source.",
                Map.of("criterion", "fact-support")
            );

        assertTrue(response.isPass());
        assertEquals(0.0f, response.getScore(), 0.00001f);
    }

    @Test
    void binaryScoreMustBeProvidedExplicitly() {
        EvaluationResponse response =
            new EvaluationResponse(
                true,
                1.0f,
                "Met binary criterion.",
                Map.of("criterion", "boolean-rule")
            );

        assertTrue(response.isPass());
        assertEquals(1.0f, response.getScore(), 0.00001f);
    }
}
```

This test **does not call a model**, demonstrating that `isPass` and `score` are two separate values. It does not replace integration tests verifying the parser and logic of `FactCheckingEvaluator` against your actual dependency version.

### 13.1. Checklist When Upgrading Spring AI

- Pin Spring AI/Judge versions in reports when making comparisons.
- Check whether `EvaluationResponse` constructors changed default score behavior.
- Check whether `RelevancyEvaluator` continues mapping `YES` to `pass=true, score=1`.
- Check whether `FactCheckingEvaluator` began emitting meaningful scores or still uses the constructor without score.
- Check how the parser handles `YES`, `NO`, whitespace, punctuation, null, and malformed outputs.
- Re-check rubrics/prompts, judge model versions, and metadata/feedback explanations.
- Inspect regressed cases on gold-labeled sets, avoiding equating score shifts with pipeline quality changes.

## 14. Connecting Scores with Traces, Metrics, Cost, and Latency

In the **SPRING_AI_EVALUATION_OBSERVABILITY** module, quality and operations must be observed side by side:

| Data | What does it measure? | Should it come from `getScore()`? |
|---|---|---|
| Relevance `isPass()` | Share meeting question/context per rubric | No; count verdicts |
| Fact-checking `isPass()` | Share of claims supported by context per judge | No; count verdicts |
| Custom rubric score | Rating on a published scale | Yes, if score has clear semantics |
| Input/output tokens | Resources consumed by the model | No; read usage |
| Request cost | Estimate from tokens, model, and unit price | No |
| Latency | Retrieval/generation/judge duration | No; measure via timers/spans |
| Tool invocation correctness | Valid tool name/arguments/result | Requires logs/traces or dedicated evaluator |
| Judge error | Failure executing the evaluation check | No; track outcome separately |

For example, after a prompt change, the fact-checking pass rate drops while latency and cost also drop. To tell whether this is a real trade-off or merely judge drift, link the same `caseId`/`runId` with prompt version, model version, retrieval context snapshot, and judge version, then open traces for cases that flipped from pass to fail.

**Do not attach question strings or feedback as metric labels** due to high cardinality and potential sensitive data exposure. Use only bounded labels such as `criterion`, `outcome`, and `evaluatorVersion`; store detailed text in secured reports/logs.

### 14.1. Tracking Trade-Offs with Separate Measures

A valid comparison table might look like:

| Version | Relevance pass rate | Fact-check pass rate | P95 latency | Est. cost/turn |
|---|---:|---:|---:|---:|
| Prompt v1 | 91% | 84% | 1.8 s | $0.004 |
| Prompt v2 | 93% | 79% | 1.4 s | $0.003 |

These numbers are illustrative only. Here **fact-check pass rate is computed from `isPass()`**, not mean(`getScore()`). P95 latency and cost are measured separately. To draw conclusions, verify identical datasets, sufficient sample sizes, consistent rubrics/judges, and source reliability.

Never pick prompt v2 solely because it is cheaper and faster when fact checking may have regressed. Acceptable trade-offs are business decisions based on risk and quality thresholds.

## 15. Typical Mistakes and How to Avoid Them

| Mistake | Wrong Conclusion That Can Appear | How to Handle |
|---|---|---|
| `getScore()==0` ⇒ fail | Passing `FactCheckingEvaluator` results counted as failures | Use `isPass()` and metadata describing score semantics |
| `isPass()==true` ⇒ factual correctness | Passing relevance mistaken for zero hallucinations | Evaluate factuality/correctness separately |
| `score=0.8` ⇒ 80% accuracy | Loses rubric meaning and reliability | Document scale, threshold, and calibration if probability is needed |
| Averaging all evaluator scores | Incompatible scales mixed together | Report per criterion; build composites only by explicit design |
| Setting `score>=0.5` for all evaluators | Overrides implementation's verdict | Use `isPass()`; override only via transparent policy |
| Judge returns `YES.` and parser returns fail | Format error treated as content failure | Inspect judge output and parser |
| Judge timeout assigned `pass=false` | Application quality blamed unfairly | Track evaluation error/coverage separately |
| Not recording rubric/judge versions | "Regression" caused by the scorer changing | Version them and run on a fixed sample set |
| Using `getScore()` for token/latency metrics | Confuses quality with operations | Measure usage/timers/traces independently |
| Watching only mean score, ignoring critical fails | Severe business errors get masked | Hard gate on critical criteria and inspect individual cases |

## 16. Self-Check Questions

**Question 1.** `FactCheckingEvaluator` returns `isPass()==true` and `getScore()==0.0f`. Is the response broken?

**Answer:** Not necessarily. In the implementation branch using the constructor without score, `0.0f` is a default value carrying no quality-score semantics; `isPass()` is the verdict to read.

**Question 2.** Does a score of `1.0` from `RelevancyEvaluator` mean relevance is exactly 100%?

**Answer:** No. In the binary implementation, `1.0` encodes the judge replying `YES`. It is not a calibrated probability or continuous degree of relevance.

**Question 3.** A custom evaluator returns `pass=false` and `score=0.95`. Is that valid?

**Answer:** Yes, if the score measures a continuous quantity and the verdict also depends on a mandatory condition or a higher threshold. However, the application must document the rule clearly to prevent confusion.

**Question 4.** Can you average the scores of RelevancyEvaluator and FactCheckingEvaluator to compute a "RAG quality score"?

**Answer:** You should not. The relevance score is binary, while built-in fact checking may not emit a meaningful score. Report pass rates separately per criterion; a composite requires separately designed and validated rules.

**Question 5.** The judge times out without returning an `EvaluationResponse`. Should you assign `score=0` and count it as a quality failure?

**Answer:** Not by default. Track evaluation errors separately, publish coverage and error rates, and draw quality conclusions only when grounded verdicts exist.

**Question 6.** Why can changing the judge prompt alter pass rates even when the answer model does not change?

**Answer:** The judge prompt and parser govern how outputs are interpreted. Altering the rubric or `YES`/`NO` formatting can change verdicts. Version the judge and evaluate on a fixed set of outputs.

## 17. References

- [Spring AI 2.1.0 — EvaluationResponse Javadoc](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/evaluation/EvaluationResponse.html): constructors with/without score and getters.
- [Spring AI — Evaluators (2.1)](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/evaluation/evaluators.html): purpose of `RelevancyEvaluator`, `FactCheckingEvaluator`, prompts, and RAG examples. For stable documentation, select the 2.1.0 branch on the Spring AI site.
- [Spring AI — RelevancyEvaluator source](https://github.com/spring-projects/spring-ai/blob/main/spring-ai-client-chat/src/main/java/org/springframework/ai/chat/evaluation/RelevancyEvaluator.java): how `YES` maps to `pass=true, score=1` and other strings map to `pass=false, score=0`.
- [Spring AI — FactCheckingEvaluator source](https://github.com/spring-projects/spring-ai/blob/main/spring-ai-client-chat/src/main/java/org/springframework/ai/chat/evaluation/FactCheckingEvaluator.java): how claim/document prompts are built and verdicts created. Check against the exact release tag your project uses.
- [Spring AI — Evaluator Javadoc](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/evaluation/Evaluator.html): `evaluate(EvaluationRequest)` contract.
- [Spring AI — Evaluation Testing](https://docs.spring.io/spring-ai/reference/api/testing.html): testing and applying evaluators for RAG.
- [Spring AI — Observability](https://docs.spring.io/spring-ai/reference/observability/index.html): operational signals to connect with evaluation results.

*Specific score tables describe the Spring AI implementation inspected at authoring time; these are implementation details rather than interface invariants. For any other Spring AI version, inspect the corresponding source and run tests for the judge/parser before comparing metrics across versions.*
