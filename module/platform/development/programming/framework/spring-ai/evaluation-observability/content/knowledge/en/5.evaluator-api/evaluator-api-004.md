# EvaluationResponse with Status, Score, Feedback, and Metadata

## 1. What Questions Does EvaluationResponse Answer?

A RAG-based Q&A application might receive the question "How long do customers have to request a refund?", retrieve the text "The refund request window is 30 days from the delivery date", yet generate the answer "You have 90 days". When scoring against documents, knowing only that the evaluator finished running is not enough. Developers need to know:

- Did the result **pass or fail** the chosen criterion?
- If the criterion returns a score, **what do the score and its scale mean**?
- Can we explain **why it failed**?
- Is there additional information to **correlate by dataset, rubric, and version**?

In Spring AI, `org.springframework.ai.evaluation.EvaluationResponse` provides a unified output contract for evaluations via `Evaluator.evaluate(...)`. This contract supports both deterministic Java evaluators and evaluators using an LLM as judge.

This lesson belongs to the **Evaluator API** chapter in the **SPRING_AI_EVALUATION_OBSERVABILITY** module. The module teaches how to evaluate Spring AI application quality using datasets, relevance, fact checking, and testing RAG/tool calling; while using metrics, traces, latency, and cost to explain quality regressions across prompt, model, and pipeline versions.

After this lesson, you can read and construct `EvaluationResponse`, understand the boundaries of each field, aggregate results per criterion, feed appropriate information into tests/observability, and avoid drawing wrong conclusions from a single score.

## 2. API Contract in Spring AI

The output of an `Evaluator` is defined in the method:

```java
package org.springframework.ai.evaluation;

@FunctionalInterface
public interface Evaluator {
    EvaluationResponse evaluate(EvaluationRequest evaluationRequest);
}
```

The snippet above shows the **core signature** of the interface, not the full Spring AI source code. `EvaluationRequest` carries inputs such as the question, reference documents, and answer; `EvaluationResponse` represents the scoring result.

The Spring AI **2.1.0** Javadoc publishes an `EvaluationResponse` class with two constructors:

```java
// Constructor with an evaluator-defined score:
new EvaluationResponse(
    boolean pass,
    float score,
    String feedback,
    Map<String, Object> metadata
);

// Constructor without requiring the caller to supply a score:
new EvaluationResponse(
    boolean pass,
    String feedback,
    Map<String, Object> metadata
);
```

The lines above illustrate **constructor signatures**, not runnable Java statements verbatim. The accessor methods are:

| Method | Return Type | Question Answered |
|---|---|---|
| `isPass()` | `boolean` | Did the result pass **this evaluator's criterion**? |
| `getScore()` | `float` | How is the score represented by the evaluator? |
| `getFeedback()` | `String` | What reason or comment did the judge provide? |
| `getMetadata()` | `Map<String, Object>` | What extra information aids interpretation and traceability? |

Spring AI also provides `equals(...)`, `hashCode()`, and `toString()`; these do not replace reading the four meaningful evaluation fields.

An example **constructed by the application itself**:

```java
import java.util.Map;
import org.springframework.ai.evaluation.EvaluationResponse;

EvaluationResponse result = new EvaluationResponse(
    false,
    0.0f,
    "The answer states 90 days whereas the reference policy states 30 days.",
    Map.of(
        "criterion", "policy-factuality",
        "documentId", "refund-policy-v3",
        "rubricVersion", "fact-v1"
    )
);

System.out.println("Pass: " + result.isPass());
System.out.println("Score: " + result.getScore());
System.out.println("Feedback: " + result.getFeedback());
System.out.println("Metadata: " + result.getMetadata());
```

This is **not** a guaranteed output that the built-in `FactCheckingEvaluator` will return for the same question. The `score` value, feedback sentence, and metadata entries in the example are deliberately chosen by the code author to illustrate the contract.

## 3. `isPass()`: Pass/Fail Status Must Be Tied to a Criterion

`isPass()` is a binary flag. Yet the word "pass" only has meaning when you know **what is being evaluated**.

| Criterion | Meaning of `isPass() == true` | What cannot be inferred |
|---|---|---|
| Relevance | The answer is judged relevant to the question/context under the current rubric | That every claim is true |
| Fact checking | Claims are judged grounded according to the provided documents | That the provided source is accurate, up-to-date, and complete |
| JSON schema | Content satisfies the checked schema | That the JSON content makes valid business sense |
| "At most 200 characters" rule | The answer does not exceed the defined limit | That the answer is helpful, accurate, or safe |
| Custom tool correctness | The tool invocation satisfies the implemented checks | That all other tools across the pipeline behaved properly |

For example, the sentence "The refund deadline is 90 days" can be **topically relevant** to a deadline question, yet **unsupported** by a document stating 30 days. Two evaluations can return different outcomes without contradicting each other, because their criteria differ.

### 3.1. Pass Status vs. Execution Status

A common architectural mistake is treating these two situations identically:

1. **The evaluator ran successfully and scored a fail:** an `EvaluationResponse` exists with `isPass() == false`.
2. **The evaluator failed to complete:** the judge model timed out, hit API rate limits, suffered network errors, returned unparseable output, or lacked configuration, so **no reliable evaluation verdict was obtained**.

The second situation should not automatically be reported as a *quality fail* of the answer. Track at least three states at **the orchestration layer**:

```text
Evaluation run
├── EVALUATED_PASS  → EvaluationResponse present, isPass() == true
├── EVALUATED_FAIL  → EvaluationResponse present, isPass() == false
└── EVALUATION_ERROR → No reliable verdict; record error for investigation
```

These three states are **an application convention**, not a built-in enum on `EvaluationResponse`. Distinguishing them prevents artificially depressed pass rates on days when the judge provider experiences an outage.

### 3.2. Using `isPass()` in Tests

```java
import static org.junit.jupiter.api.Assertions.assertTrue;

EvaluationResponse verdict = evaluator.evaluate(request);

assertTrue(
    verdict.isPass(),
    () -> "Criterion failed: " + verdict.getFeedback()
);
```

This snippet illustrates usage inside a test method where `evaluator` and `request` are already available. With LLM-as-a-judge, assertions may not be 100% deterministic; calibrate the evaluator against a labeled sample set before using it as a strict release gate.

## 4. `getScore()`: Scores Depend on the Evaluator's Scale

`getScore()` has type `float`. **The data type does not tell you the scale, passing threshold, or statistical meaning.** Spring AI does not turn every evaluator's score into a probability that "the answer is right".

Conventions that **the application can define itself**:

| Convention | Example | Interpretation |
|---|---|---|
| Binary | `0.0` or `1.0` | Fail/pass for a single simple criterion |
| Fraction of conditions satisfied | `0.75` | Satisfied 3 out of 4 check conditions |
| Tiered rubric | `1` to `5` | Quality tier per predefined descriptions |
| Continuous range | `0.0` to `1.0` | Normalized quality score, **not by default a correctness probability** |

Never compare two `score` values if they come from different rubrics. A score of `0.8` from a completeness evaluator does not mean "better" than `0.7` from a fact-checking evaluator.

### 4.1. Relationship Between `score` and `pass`

For an evaluator **that you build yourself**, you might specify:

```text
score ∈ [0, 1]
pass = (score >= 0.80) AND (no mandatory rule failures)
```

This is only an **example policy**, not a global Spring AI rule. Another evaluator might return `pass=true` when the score reaches 4/5, or return only a binary verdict without providing a meaningful numeric score.

Therefore:

- Use `isPass()` to read the evaluator's **verdict**.
- Only use `getScore()` for comparisons or thresholding when there is **documentation describing that evaluator's scale, direction, and threshold**.
- Do not blindly apply `score >= 0.5f` and override `isPass()` when the rubric already produced a different verdict.
- Do not directly average scores from relevance, fact checking, JSON format, and tool correctness without an established normalization/weighting scheme.

### 4.2. With the Constructor That Omits Score

Spring AI provides the overload:

```java
EvaluationResponse result = new EvaluationResponse(
    true,
    "The answer satisfies the validation rules.",
    Map.of("criterion", "response-format")
);
```

This signature allows the caller **not to supply a `score` parameter**. If downstream consumers require a business-meaningful score, use the four-argument constructor with an explicit convention. Never assign meaning to an object's `getScore()` value when the evaluator has not published its scale, regardless of what the actual value happens to be.

### 4.3. Validating Scores in Custom Evaluators

If you build a custom evaluator on a `[0, 1]` scale, guard against invalid values before constructing or storing the score:

```java
static float checkedUnitScore(float score) {
    if (!Float.isFinite(score) || score < 0.0f || score > 1.0f) {
        throw new IllegalArgumentException(
            "Score must be a finite number in [0, 1]"
        );
    }
    return score;
}
```

Avoid letting `NaN` or `Infinity` enter JSON reports, averages, and dashboards. Also, `float` is floating-point: exact equality comparisons in tests are sometimes unsuitable; when asserting computed numbers, use a predefined tolerance.

## 5. `getFeedback()`: Explanations That Help Locate Errors

`feedback` is a text string describing the scoring outcome. With deterministic evaluators, you can return human-readable error codes and messages. With LLM judges, feedback may be commentary generated by the model according to the prompt and implementation.

To be useful, feedback should state:

1. **Criterion:** why is the evaluator checking this?
2. **What failed:** which claim, required point, rule, or data field was violated?
3. **Evidence:** which specific document/passage or rubric condition is relevant?
4. **Investigation direction:** should you inspect the prompt, retrieval, post-processing logic, or tool calls?

Example of less helpful feedback:

```text
FAIL
```

More helpful feedback:

```text
Failed factual support: the answer states "90 days",
whereas source refund-policy-v3 §2 states only "30 days".
Inspect retrieved context and post-generation response.
```

However, **feedback is not ground truth**. If feedback is generated by an LLM judge, it can itself misinterpret documents or hallucinate sources. Link it with evidence and dataset labels so humans can inspect when needed.

### 5.1. Do Not Use Feedback Text as the Primary Decision Key

Avoid writing logic like:

```java
// Anti-pattern to avoid:
boolean passed = result.getFeedback().contains("PASS");
```

This string depends on language, formatting, and could even match a sentence saying "not a PASS". Use `result.isPass()` as the official verdict. Machine-actionable criteria should have stable codes in application-defined metadata, such as `errorCode="FACT_UNSUPPORTED"`.

If feedback is empty or lacks detail, still persist `pass` and sufficient metadata for reporting. Never assume every evaluator provides lengthy explanations or follows the same feedback phrasing.

### 5.2. Prevent Feedback from Leaking Sensitive Data

Feedback may quote user questions, order details, or internal policy excerpts verbatim. Before logging or publishing to shared reports:

- Quote only the snippet needed to understand the failure.
- Strip PII, secrets, tokens, customer details, and unauthorized data.
- Restrict access permissions on detailed reports.
- Cap feedback length and retention duration.

## 6. `getMetadata()`: Supplementary Structured Data

`getMetadata()` returns `Map<String, Object>`, so **the API type permits diverse value types**. There is no single fixed metadata schema applicable to every evaluator and every version.

You can design custom metadata for your own evaluators, for example:

```java
Map<String, Object> metadata = Map.of(
    "criterion", "required-phrases",
    "rubricVersion", "phrase-v2",
    "requiredCount", 3,
    "matchedCount", 2,
    "missingPhrases", List.of("30 days")
);

EvaluationResponse result = new EvaluationResponse(
    false,
    2.0f / 3.0f,
    "Missing one required phrase.",
    metadata
);
```

Here:

- `criterion` identifies the check; `rubricVersion` identifies how it was scored.
- `requiredCount` and `matchedCount` explain the score.
- `missingPhrases` enables rendering errors as a structured list.

These keys are **conventions of the example**, not metadata fields automatically populated by Spring AI. With built-in `RelevancyEvaluator` and `FactCheckingEvaluator`, **do not rely on these keys always existing**.

### 6.1. Metadata Does Not Replace Dataset-Layer Run Identifiers

Beyond individual evaluation verdicts, detecting regressions across prompt/model/index versions usually requires:

| Information Group | Examples | Where to Manage |
|---|---|---|
| Evaluation identifiers | `caseId`, `criterion`, `runId` | Evaluation/report record |
| Application versions | `promptVersion`, `modelId`, `retrieverVersion` | Run metadata |
| Judge versions | `judgeModel`, `judgePromptVersion`, `rubricVersion` | Configuration/report |
| Evidence | `sourceDocumentIds`, `contextSnapshotId` | Dataset/evidence store |
| Verdict | `pass`, `score`, `feedback` | `EvaluationResponse` |
| Operational telemetry | `latencyMs`, `tokensIn`, `tokensOut`, `estimatedCost` | Metrics, traces, usage records |

Some IDs can be repeated inside evaluator metadata for convenience, but **cross-system correlation** still belongs in the orchestration layer. `EvaluationResponse` does not emit traces or calculate costs on its own.

### 6.2. Rules for Designing Durable Metadata

- Use stable, meaningful key names; bump the rubric version when criteria change.
- Prefer strings, numbers, booleans, and simple lists/maps if serializing to JSON.
- Do not put arbitrary complex Java objects in metadata expecting every reporting tool to deserialize them.
- Do not depend on `Map` iteration order.
- Enforce size limits; do not dump entire RAG documents or long transcripts into metadata.
- Avoid using user questions, unique run IDs, or arbitrary text as **metric labels**; they cause high cardinality and can leak information.

## 7. Example Custom Evaluator Populating All Four Fields

To see the relationship among `pass`, `score`, `feedback`, and `metadata` clearly, let's write a deterministic evaluator for the rule **"the answer must contain a set of required phrases"**.

> The goal of this example is to teach the output contract, **not** to verify semantic meaning. A string check can pass a negated sentence or a sentence using terms in the wrong context.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;

import org.springframework.ai.evaluation.EvaluationRequest;
import org.springframework.ai.evaluation.EvaluationResponse;
import org.springframework.ai.evaluation.Evaluator;

public final class RequiredPhrasesEvaluator implements Evaluator {

    private final List<String> requiredPhrases;

    public RequiredPhrasesEvaluator(List<String> requiredPhrases) {
        Objects.requireNonNull(requiredPhrases, "requiredPhrases");

        if (requiredPhrases.isEmpty()
                || requiredPhrases.stream().anyMatch(
                    phrase -> phrase == null || phrase.isBlank())) {
            throw new IllegalArgumentException(
                "At least one non-blank required phrase is needed"
            );
        }

        this.requiredPhrases = List.copyOf(requiredPhrases);
    }

    @Override
    public EvaluationResponse evaluate(EvaluationRequest request) {
        Objects.requireNonNull(request, "request");

        String answer = request.getResponseContent();
        String normalized = answer == null
            ? ""
            : answer.toLowerCase(Locale.ROOT);

        List<String> missing = new ArrayList<>();

        for (String phrase : requiredPhrases) {
            if (!normalized.contains(phrase.toLowerCase(Locale.ROOT))) {
                missing.add(phrase);
            }
        }

        int total = requiredPhrases.size();
        int matched = total - missing.size();

        float score = (float) matched / total; // [0, 1] scale
        boolean pass = missing.isEmpty();       // Pass when all are present

        String feedback = pass
            ? "All required phrases are present."
            : "Missing phrases: " + String.join(", ", missing);

        Map<String, Object> metadata = Map.of(
            "criterion", "required-phrases",
            "rubricVersion", "v1",
            "requiredCount", total,
            "matchedCount", matched,
            "missingPhrases", List.copyOf(missing)
        );

        return new EvaluationResponse(
            pass, score, feedback, metadata
        );
    }
}
```

Example invocation:

```java
import java.util.List;
import org.springframework.ai.evaluation.EvaluationRequest;
import org.springframework.ai.evaluation.EvaluationResponse;

var evaluator = new RequiredPhrasesEvaluator(
    List.of("refund window", "30 days")
);

var request = new EvaluationRequest(
    "What is the refund window?",
    "The refund window is 90 days."
);

EvaluationResponse result = evaluator.evaluate(request);

System.out.println(result.isPass());       // false
System.out.println(result.getScore());     // 0.5
System.out.println(result.getFeedback());  // Missing phrases: 30 days
System.out.println(result.getMetadata().get("matchedCount")); // 1
```

Explanation:

- The phrase "refund window" appears, "30 days" does not: `matchedCount=1`, `requiredCount=2`.
- **Score `0.5`** is the fraction of matched phrases under **this evaluator's rubric**, not a 50% probability that the answer is correct.
- **Pass `false`** because the rubric requires both phrases.
- **Feedback** tells which phrase is missing; **metadata** lets machines filter by criterion code and count of satisfied conditions.

If the answer says "There is no 30-day refund window", a string evaluator can still pass it. To catch negations or false claims, semantic and evidence-based checks (such as fact checking) are needed; correctness cannot be inferred from this evaluator alone.

### 7.1. Unit Testing the Output Contract Separately

A deterministic unit test can verify the exact behavior above:

```java
import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.ai.evaluation.EvaluationRequest;
import org.springframework.ai.evaluation.EvaluationResponse;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;

class RequiredPhrasesEvaluatorTest {

    @Test
    void reportsMissingPhraseAndPartialScore() {
        var evaluator = new RequiredPhrasesEvaluator(
            List.of("refund window", "30 days")
        );

        EvaluationResponse result = evaluator.evaluate(
            new EvaluationRequest(
                "Refund window?",
                "The refund window is 90 days."
            )
        );

        assertFalse(result.isPass());
        assertEquals(0.5f, result.getScore(), 0.00001f);
        assertEquals(1, result.getMetadata().get("matchedCount"));
        assertEquals(
            List.of("30 days"),
            result.getMetadata().get("missingPhrases")
        );
    }
}
```

This is a unit test for a **custom evaluator**. For LLM-based evaluators, integration tests and calibration against human-labeled samples are also required because outputs can vary.

## 8. Reading Results from Built-In Evaluators

Spring AI includes `RelevancyEvaluator` and `FactCheckingEvaluator` in the `org.springframework.ai.chat.evaluation` package. They use their own logic/prompts to produce `EvaluationResponse`. The example below shows running both on one request:

```java
import java.util.List;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.evaluation.FactCheckingEvaluator;
import org.springframework.ai.chat.evaluation.RelevancyEvaluator;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.document.Document;
import org.springframework.ai.evaluation.EvaluationRequest;
import org.springframework.ai.evaluation.EvaluationResponse;
import org.springframework.ai.evaluation.Evaluator;

public class RAGQualityCheck {

    public static void run(ChatModel judgeModel) {
        String question = "What is the refund deadline?";

        List<Document> context = List.of(
            new Document(
                "Policy: request a refund within 30 days of receiving the order."
            )
        );

        String answer = "The refund deadline is 90 days.";

        EvaluationRequest request = new EvaluationRequest(
            question, context, answer
        );

        Evaluator relevance = new RelevancyEvaluator(
            ChatClient.builder(judgeModel)
        );

        Evaluator factuality = FactCheckingEvaluator
            .builder(ChatClient.builder(judgeModel))
            .build();

        EvaluationResponse relevanceResult = relevance.evaluate(request);
        EvaluationResponse factualityResult = factuality.evaluate(request);

        System.out.println(
            "Relevance pass = " + relevanceResult.isPass()
        );
        System.out.println(
            "Factual support pass = " + factualityResult.isPass()
        );
        System.out.println(
            "Factuality feedback = " + factualityResult.getFeedback()
        );
    }
}
```

**Run conditions:** `ChatModel` is validly configured via provider/starter, has connectivity to the judge model, and includes the corresponding Spring AI dependencies. This snippet may incur model invocation latency and cost. Verdicts are not hardcoded in the example: judges may interpret inputs differently, and `feedback`/`score`/`metadata` depend on each implementation.

The pedagogical takeaway here is that **the same answer can be scored across multiple criteria**:

- Relevance may consider "90 days" still on *topic* for the refund deadline question.
- Fact checking must verify whether the statement "90 days" is supported by the document stating "30 days".
- If you want to know whether retrieval fetched the latest document, you must evaluate **retrieval** separately; `EvaluationResponse` from fact checking does not prove that on its own.

### 8.1. Do Not Substitute One Verdict for Overall Quality

A report should retain verdicts per criterion:

| Case | Relevance | Factuality | Format | Application Composite Verdict |
|---|---|---|---|---|
| A | Pass | Pass | Pass | Pass |
| B | Pass | Fail | Pass | Fail |
| C | Fail | Pass | Pass | Fail |
| D | Pass | Pass | Fail | Fail |

The "Composite Verdict" column here is an **AND** policy defined by the example. Spring AI does not automatically collapse multiple `EvaluationResponse` instances into one aggregate `EvaluationResponse`. For another product, rules might allow optional criteria to fail or assign severity levels; write the policy explicitly instead of guessing from scores.

## 9. Aggregating Multiple `EvaluationResponse` Objects Across a Dataset

One result for one case is not enough to compare prompt v1 against v2. You need a dataset with many cases, multiple criteria, and stable evaluator versions.

Suppose each case successfully ran an evaluator and produced an `EvaluationResponse`:

```java
import java.util.List;

import org.springframework.ai.evaluation.EvaluationResponse;

public final class PassRateCalculator {

    public record EvaluatedCase(
        String caseId,
        String criterion,
        EvaluationResponse response
    ) {}

    public static double calculate(List<EvaluatedCase> factualityRows) {
        if (factualityRows.isEmpty()) {
            throw new IllegalArgumentException(
                "No evaluated cases provided"
            );
        }

        long passed = factualityRows.stream()
            .filter(row -> row.response().isPass())
            .count();

        return (double) passed / factualityRows.size();
    }
}
```

This snippet illustrates computing **pass rate over cases with a verdict**. Judge execution errors and skipped cases must be tracked separately:

```text
total cases          = 100
evaluated pass       = 82
evaluated fail       = 10
evaluation error     = 6
skipped/not evaluated= 2

pass rate among evaluated = 82 / (82 + 10) = 89.13%
evaluation coverage        = (82 + 10) / 100 = 92%
evaluation error rate      = 6 / 100 = 6%
```

Computing `82/100` and calling it the quality pass rate without explaining the 8 cases that lacked verdicts can lead to wrong conclusions about the application. Report both **quality across evaluated cases** and **evaluation coverage/reliability** side by side.

### 9.1. Example Long-Term Persistence Format

The following JSON is an **illustrative application-designed schema**, not Spring AI's default JSON:

```json
{
  "caseId": "refund-030",
  "runId": "eval-2026-011",
  "criterion": "factual-support",
  "status": "EVALUATED_FAIL",
  "pass": false,
  "score": 0.0,
  "feedback": "Claim of 90 days is not supported by the reference source.",
  "metadata": {
    "rubricVersion": "fact-v3",
    "sourceDocumentId": "refund-policy-v3"
  },
  "application": {
    "promptVersion": "prompt-12",
    "generationModel": "model-a",
    "retrievalIndexVersion": "index-v8"
  },
  "judge": {
    "model": "judge-b",
    "rubricVersion": "fact-v3"
  }
}
```

Beyond `EvaluationResponse` fields, the record adds `caseId`, `runId`, criterion, and versions. That way, when a case flips from pass to fail after a prompt change, developers can compare the exact same case under the exact same scoring method.

If comparing **average score**, only do so within a single criterion group sharing the same scale and rubric, with a documented policy for handling missing/error cases. For a composite multi-criterion index, define weights, thresholds, and blocking rules according to business requirements.

### 9.2. Calibrating and Verifying Judge Reliability

An LLM judge can return wrong verdicts. Before using `isPass()` as a mandatory CI/CD gate:

1. Build positive cases, negative cases, and hard cases (negations, numbers, conflicting sources, missing evidence).
2. Obtain labels from human reviewers or trusted authoritative sources.
3. Run the judge on that same set; analyze **false passes** and **false fails**.
4. Track disagreement across repeated runs and across judges/prompts if needed.
5. Pin or record rubric/judge versions when comparing application versions.

A change in judge model can shift the pass rate even when application answers **did not change**. When in doubt, rerun the judge on a saved fixed set of answers to separate evaluator effects from pipeline effects.

## 10. Connecting Evaluation Results with Metrics, Traces, Cost, and Latency

`EvaluationResponse` tells you **quality per criterion**. Observability explains **how the system behaved when producing the result**.

```mermaid
flowchart LR
    A["Prompt / Model / RAG / Tool flow"] --> B["Answer + context"]
    B --> C["Evaluator.evaluate(...)"]
    C --> D["EvaluationResponse"]
    D --> E["Evaluation report"]

    A -. "Trace / spans" .-> F["Observability"]
    A -. "Token / duration / errors" .-> F
    F -. "runId + version" .-> E
    E --> G["Regression analysis"]
```

Common diagnostic questions:

| Observation | How EvaluationResponse helps | What else to inspect |
|---|---|---|
| Factuality `isPass()` drops | Pinpoint failing cases/claims via feedback and metadata | Context snapshot, retrieval trace, index version |
| Relevance drops after new prompt | Isolate off-topic cases and affected rubric | Prompt version, model output, query rewrite |
| Tool correctness fails | Cross-check error codes or comments from custom evaluator | Actual tool call, arguments, tool result, retries |
| Quality unchanged, latency rises | Confirm quality did not improve proportionally | Span duration, retrieval count, judge latency |
| Quality rises, cost spikes sharply | Compare quality/cost trade-off | Input/output tokens, applicable provider pricing, judge call count |

**Do not confuse score with operational numbers:** `getScore()` is not token count, USD cost, response time, or provider confidence unless the evaluator explicitly designed and documented it as such.

### 10.1. Recording Bounded-Cardinality Metrics

If your application integrates Micrometer, you can count deterministic evaluation outcomes using bounded tags:

```java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.ai.evaluation.EvaluationResponse;

static void recordOutcome(
        MeterRegistry registry,
        String criterion,
        EvaluationResponse result) {

    Counter.builder("app.ai.evaluation.results")
        .description("Number of cases scored by evaluator")
        .tag("criterion", criterion) // Accept values only from a finite criterion set
        .tag("outcome", result.isPass() ? "pass" : "fail")
        .register(registry)
        .increment();
}
```

This is an **application-defined metric**, not an automatic metric emitted by `EvaluationResponse`. Do not put `userText`, feedback text, raw document IDs, or each `runId` as metric labels. They have high cardinality; when per-turn investigation is needed, store them in appropriate logs/traces/report objects with access control.

If an evaluator calls an LLM judge, the **judge's** latency and token usage must be separated from the **answer-generating application's** latency and token usage. Otherwise, evaluation cost can be mistaken for serving cost, leading to bad optimization decisions.

### 10.2. From Verdict to Root-Cause Analysis

Suppose after switching from prompt v7 to v8, the factuality pass rate drops:

```text
prompt v7
  factual-support pass rate: 94%
  avg generation latency: 1.2 s

prompt v8
  factual-support pass rate: 84%
  avg generation latency: 1.1 s
```

These numbers are sample data only. You cannot conclude v8 is worse **from two percentages alone**; check dataset size and equivalence, judge status, model version, and sources. Then open the cases that flipped from pass to fail, inspect feedback, and compare context snapshots and retrieval/generation traces. The goal is to find **the concrete cause of the change**, not just notice that a number went down.

## 11. Common Mistakes with EvaluationResponse

| Mistake | Why it misleads | How to handle |
|---|---|---|
| Treating `isPass()==true` as "absolutely correct answer" | Pass applies to one criterion only | Record criterion name, rubric, and check complementary criteria |
| Inferring pass via `getScore() >= 0.5` for every evaluator | Score scales/thresholds are not uniform | Use `isPass()`, only apply thresholds defined by the rubric |
| Averaging relevance and factuality scores | Mixes incompatible scales | Report separately or normalize under an explicit policy |
| Turning every judge invocation error into `pass=false` | Artificially lowers pass rate and hides infra failures | Track `EVALUATION_ERROR` separately |
| Parsing `"YES"`/`"PASS"` from `feedback` | Natural language phrasing is unstable | Use `isPass()` and structured metadata |
| Assuming `getMetadata()` always contains custom keys | Built-in evaluators use different schemas | Only read checked/agreed keys |
| Putting full feedback and context into metric labels | Cardinality explosion and potential PII leaks | Use finite tags; store details in protected traces/logs |
| Ignoring judge/rubric versions | Cannot separate pipeline regressions from evaluator changes | Version judge model, prompt, and rubric |
| Treating LLM judge feedback as final proof | The judge can hallucinate or miss details | Cross-check real sources/human labels on critical cases |
| Dropping cases without responses due to errors | Overly optimistic or irreproducible reports | Record evaluated/error/skipped counts and total cases |

## 12. Practical Workflow

You can organize evaluation for a RAG application in these steps:

1. **Define criteria:** relevance, factuality, completeness, JSON validity, or tool correctness; agree on rubrics and mandatory conditions.
2. **Prepare dataset:** include questions, actual context, answers, gold labels, document IDs, and prompt/model/index versions.
3. **Run evaluators:** build `EvaluationRequest` per criterion, receive `EvaluationResponse`, or record execution errors when no verdict is returned.
4. **Interpret the four fields:** `isPass()` is the verdict; `getScore()` follows the scale; `getFeedback()` explains; `getMetadata()` supports structured analysis.
5. **Store results:** save `caseId`, `criterion`, `runId`, and `rubricVersion` alongside the verdict in an access-controlled report.
6. **Aggregate statistics:** pass rate per criterion, judge error rate, coverage, regression case analysis, and false-pass/false-fail checks.
7. **Correlate with observability:** tie quality to traces, token usage, cost, and latency to investigate the exact step causing degradation.

### Self-Check Questions

**Question 1.** Does `isPass()==true` from `RelevancyEvaluator` prove all facts in the answer are true?

**Answer:** No. It reflects a relevance verdict according to the rubric/context. You need fact checking and/or comparison against authoritative sources to evaluate groundedness.

**Question 2.** A custom evaluator returns `score=0.75` and `pass=false`. Is that a contradiction?

**Answer:** No, if the rubric requires meeting all conditions or a threshold of at least `0.8`. `score` and `pass` serve distinct roles.

**Question 3.** The judge timed out before returning a result. Should you construct `EvaluationResponse(false,...)` and count it as a content quality failure?

**Answer:** Not by default. Record the execution error separately instead of treating a timeout as evidence that the answer's content failed.

**Question 4.** Does `metadata` automatically contain `runId` and model version?

**Answer:** There is no such guarantee from the `Map<String,Object>` contract. The application must manage versions and correlation IDs by design, or inject appropriate fields into metadata for custom evaluators.

**Question 5.** Should you put a multi-thousand-character `feedback` string into a Micrometer tag to find errors faster?

**Answer:** No. Use finite tags like criterion/outcome; store feedback in appropriate reports/logs/traces while protecting sensitive data.

## 13. References

- [Spring AI 2.1.0 Javadoc — EvaluationResponse](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/evaluation/EvaluationResponse.html): confirms the two constructors and four methods `isPass()`, `getScore()`, `getFeedback()`, and `getMetadata()`.
- [Javadoc — Evaluator](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/evaluation/Evaluator.html): `evaluate(EvaluationRequest)` contract.
- [Javadoc — EvaluationRequest](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/evaluation/EvaluationRequest.html): inputs for scoring responses.
- [Javadoc — RelevancyEvaluator](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/chat/evaluation/RelevancyEvaluator.html): relevance evaluation implementation.
- [Javadoc — FactCheckingEvaluator](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/chat/evaluation/FactCheckingEvaluator.html): context-groundedness evaluation implementation.
- [Spring AI Reference — Evaluation Testing](https://docs.spring.io/spring-ai/reference/api/testing.html): evaluating RAG with built-in evaluators.
- [Spring AI Reference — Observability](https://docs.spring.io/spring-ai/reference/observability/index.html): monitoring behavior and operational telemetry of AI applications.

*Java examples are based on the Spring AI 2.1.0 API shape; for other versions, verify against the Javadoc matching your actual dependencies. Example metadata keys, rubrics, status codes, and metrics are application-designed, not automatic features of EvaluationResponse.*
