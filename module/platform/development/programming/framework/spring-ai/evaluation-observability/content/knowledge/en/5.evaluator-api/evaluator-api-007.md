# Handling Model Call Errors and Invalid Evaluation Results

## 1. When Does an Evaluation Actually Fail?

Suppose a RAG application receives the question "How long is the refund window?", the retrieved document states 30 days, and the model's answer also states 30 days. To measure quality, the application constructs an `EvaluationRequest` and invokes `RelevancyEvaluator` or `FactCheckingEvaluator`. Very different outcomes can occur:

- The judge evaluates the answer as failing a criterion and returns a valid `NO` verdict.
- The judge model provider returns HTTP 429 or 503, yielding no verdict at all.
- The judge times out, even though the original answer may still be correct.
- The judge returns "YES, because ..." while the parser only accepts exact `YES` or `NO`.
- A custom evaluator returns `null` or `Float.NaN` violating its own scoring contract.
- The evaluator receives documents from another turn or lacks mandatory evidence.

If you treat all of these as "the application answered wrongly", the pass rate can drop because of **evaluation system errors** rather than a decline in generation-model quality.

This lesson belongs to the **Evaluator API** chapter of the **SPRING_AI_EVALUATION_OBSERVABILITY** module. The module scope covers evaluating Spring AI applications with datasets, relevance/fact-checking criteria, testing RAG and tool calling, while combining metrics, traces, cost, and latency to investigate regressions across prompt, model, and pipeline versions.

**After this lesson, you can** classify errors, validate requests and responses, handle provider/timeout failures, read evaluator results accurately, design bounded retries, write error-simulating tests, and aggregate quality metrics without skewing denominators with judge errors.

## 2. The Evaluator Contract and What It Does Not Specify

In Spring AI, an evaluator implements the interface:

```java
package org.springframework.ai.evaluation;

@FunctionalInterface
public interface Evaluator {
    EvaluationResponse evaluate(EvaluationRequest evaluationRequest);
}
```

According to the Spring AI 2.1.0 Javadoc:

- `EvaluationRequest` carries the question `userText`, supporting documents `List<Document> dataList`, and response content `responseContent`.
- `EvaluationResponse.isPass()` returns `boolean`.
- `getScore()` returns `float`, with semantics depending on each implementation.
- `getFeedback()` returns `String`; `getMetadata()` returns `Map<String, Object>`.
- `EvaluationResponse` has a four-argument constructor when supplying a score, or a three-argument constructor when omitting a dedicated score.

This contract **does not itself define** enums like `TIMEOUT`, `INVALID_OUTPUT`, `MISSING_CONTEXT`, `RATE_LIMITED`, or `RETRYABLE`. Error states must be defined at the orchestration layer if detailed analysis is needed.

An evaluation attempt has two key possibilities to separate:

1. **Successfully evaluated:** a valid `isPass()==true` or `isPass()==false` verdict exists for a specific criterion.
2. **Not validly evaluated:** no reliable verdict exists due to input errors, judge invocation failures, or judge output violating the schema.

Calling `evaluate(...)` may throw an exception, leaving the caller without an `EvaluationResponse`. Conversely, a simple implementation might convert a malformed judge string into `false` and still return a response. Therefore, looking only at `isPass()` is not always enough for diagnosis.

### 2.1. A Score of 0 Does Not Mean the Model Errored

Do not write:

```java
// Incorrect across arbitrary implementations:
if (result.getScore() == 0.0f) {
    throw new IllegalStateException("Judge failed");
}
```

One evaluator might use `score=0` for a failing verdict; another might not supply a meaningful score even when `pass=true`. Do not infer infrastructure status from score. You need each implementation's specific score rules and execution-layer status data.

## 3. Error Classification Matrix

| Scenario | Application-Layer Status Category | Count as Quality Fail? |
|---|---|---|
| Judge returns valid `YES` and criterion passes | `EVALUATED_PASS` | No |
| Judge returns valid `NO` and criterion fails | `EVALUATED_FAIL` | Yes |
| Request is missing required question/context | `INVALID_INPUT` | No |
| Case intentionally lacks evidence to test abstention | Valid case under dedicated rubric | Per rubric verdict |
| Invalid API key, non-existent model ID | `EVALUATION_ERROR` | No |
| Rate limit, HTTP 503, timeout calling judge | `EVALUATION_ERROR` | No |
| Judge outputs malformed content | `INVALID_JUDGE_OUTPUT` if detected by adapter | No |
| Custom evaluator returns `null` or contract-violating score | `INVALID_RESULT` | No |
| Retrieval or generation failed before producing output | `PIPELINE_ERROR` | No answer to score |
| Tool called with wrong arguments | Tool-flow failure under dedicated criterion | May be a tool-check failure |

The status codes here are **illustrative application conventions**, not default Spring AI enums.

**Quality failure** is a failing verdict from a properly executed evaluation. **Evaluation failure** occurs when the evaluation did not finish or failed to produce a reliable verdict. **Pipeline failure** belongs to retrieval, answer generation, tool execution, or application preprocessing and must be logged separately to pinpoint the cause.

## 4. Controlled Handling Flow

```mermaid
flowchart TD
    A["Dataset or RAG output"] --> B{"Inputs satisfy rubric?"}
    B -->|"No"| C["INVALID_INPUT / SKIPPED"]
    B -->|"Yes"| D["Call evaluator / judge"]
    D --> E{"Model call error?"}
    E -->|"Yes"| F{"Retryable and budget left?"}
    F -->|"Yes"| D
    F -->|"No"| G["EVALUATION_ERROR"]
    E -->|"No"| H{"Valid verdict?"}
    H -->|"No"| I["INVALID_JUDGE_OUTPUT or INVALID_RESULT"]
    H -->|"Yes"| J{"isPass()"}
    J -->|"true"| K["EVALUATED_PASS"]
    J -->|"false"| L["EVALUATED_FAIL"]
    C --> M["Dataset report + traces"]
    G --> M
    I --> M
    K --> M
    L --> M
```

This flow is orchestrated by the application. Not all built-in evaluators expose raw judge outputs to distinguish `NO` from malformed content. When that distinction matters, use an adapter/validator **before** producing the verdict or trace raw judge output through controlled mechanisms.

## 5. Validating Inputs According to Evaluator Semantics

A Java-valid `EvaluationRequest` is not guaranteed to contain enough data for scoring. Specifically:

- **Relevance:** needs the original question and the answer; if the rubric inspects context, it must have the exact context from the turn being scored.
- **Fact checking:** needs claims/answers and trustworthy evidence; sources must have appropriate scope, version, and effective dates.
- **Abstention:** context lacking facts can be a **valid** test case checking whether the model refuses to speculate.
- **Format:** JSON/length checks may need only response content, without documents.
- **Tool calling:** beyond response content, requires actual tool calls, arguments, and results; these values are not stored inside `EvaluationRequest`.

### 5.1. Example Validator for a RAG Check Requiring Full Evidence

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.evaluation.EvaluationRequest;

public final class EvaluationInputValidator {

    private EvaluationInputValidator() {}

    // Returns null if valid, otherwise returns an error code.
    public static String firstProblem(
            EvaluationRequest request,
            boolean requireQuestion,
            boolean requireEvidence,
            boolean requireAnswer) {

        if (request == null) {
            return "MISSING_REQUEST";
        }

        String question = request.getUserText();
        if (requireQuestion &&
                (question == null || question.isBlank())) {
            return "MISSING_QUESTION";
        }

        String answer = request.getResponseContent();
        if (requireAnswer &&
                (answer == null || answer.isBlank())) {
            return "MISSING_ANSWER";
        }

        List<Document> documents = request.getDataList();

        if (requireEvidence &&
                (documents == null || documents.isEmpty())) {
            return "MISSING_EVIDENCE";
        }

        if (requireEvidence) {
            for (Document document : documents) {
                if (document == null
                        || document.getText() == null
                        || document.getText().isBlank()) {
                    return "EMPTY_EVIDENCE_DOCUMENT";
                }
            }
        }

        return null;
    }
}
```

Usage for a criterion requiring question, documents, and answer:

```java
String invalidInput = EvaluationInputValidator.firstProblem(
    request, true, true, true
);

if (invalidInput != null) {
    // Record INVALID_INPUT status and error code;
    // do not call the judge model for invalid requests.
}
```

This validator is **an application-designed rule**. Do not apply it universally to every evaluator: for instance, if you want to score a blank answer, blocking `responseContent=""` at input validation hides the test case. If you want to test refusal behavior when no sources exist, `dataList=[]` is not necessarily an error.

### 5.2. Source Quality Matters More Than a Non-Empty List

Distinguish:

| Data | Used For |
|---|---|
| Retrieved candidates | Evaluating retrieval before filtering/reranking |
| Final prompt context | Scoring the answer against what the model actually saw |
| Gold/reference documents | Scoring retrieval correctness or checking authoritative sources |
| Original question | Evaluating intent/relevance |
| Rewritten query | Diagnosing retrieval, not replacing the original question by default |
| Actual response | Answer content to score |

Do not swap in sources that "should have been retrieved" in place of the context the model used. Retrieval failures can be hidden if the judge sees better documents than the generation model actually saw.

## 6. Classifying Model Call Errors and Handling Options

Different SDKs/providers may throw different exception classes. Do not assume all errors are HTTP exceptions or share uniform status codes.

| Category | Common Symptoms | Handling |
|---|---|---|
| Invalid credentials or permissions | 401/403 | Fix configuration; do not retry verbatim |
| Invalid request | 400, prompt exceeds context window | Fix input/options |
| Non-existent/unsupported model | Wrong model ID, unsupported feature | Fix model/config |
| Rate limit | 429, possibly with `Retry-After` | Bounded retry if allowed by provider |
| Transient provider failure | 500/502/503/504 | Backoff with deadline control |
| Network/timeout | Connection failure, read timeout | Classify cause; may retry |
| Judge output violates schema | `YES because...`, broken JSON | Classify format error; tune prompt/parser |
| Pipeline broke before reaching judge | Vector store or tool error | Record generation/retrieval/tool error separately |

HTTP status codes are only directional hints. Some providers use custom error codes for exhausted hard quotas vs. temporary throttling; adapters should inspect provider error codes/headers as well.

### 6.1. Model Call Errors Are Not Failing Verdicts

If `evaluate(...)` throws an exception, from the application's perspective there is no valid `EvaluationResponse` for that turn. In a single JUnit integration test, let the exception fail the test and preserve the stack trace (with secret redaction). In a multi-case batch, catch the exception to record per-case errors and continue scoring the rest.

Avoid turning every exception into:

```java
// Do not do this as a default rule:
return new EvaluationResponse(
    false, 0.0f, "Model judge timeout", Map.of()
);
```

Doing so creates a **false quality failure** even though answer quality was never determined.

## 7. Invalid Judge Output: A Parser Problem

Spring AI documentation notes that `RelevancyEvaluator` uses a prompt asking the judge to choose `YES` or `NO`. One Spring AI branch compares **the entire whitespace-stripped string** against `yes`, case-insensitively. If the model replies with a longer explanation, that implementation can return `isPass()==false` and `score=0` even when the text contains `YES`.

| Raw judge output | Parser accepting only YES/NO | Appropriate interpretation |
|---|---|---|
| `YES` | Pass | Positive verdict |
| `NO` | Fail | Negative verdict |
| ` yes ` | Pass | Differs only in case/whitespace |
| `YES, the answer is supported` | Invalid | Output violates schema |
| `I cannot decide` | Invalid | Judge failed to provide requested verdict |
| `""` or null | Invalid | No verdict |

Warning: when a built-in evaluator already maps malformed strings to `EvaluationResponse(false, ...)`, inspecting `isPass()` and `getFeedback()` alone cannot reveal the cause. To isolate parser failures, capture raw judge output in a dedicated adapter and validate before constructing the response.

### 7.1. Strict Parser with an Unknown State

```java
import java.util.Locale;
import java.util.Optional;

public final class StrictYesNoParser {

    private StrictYesNoParser() {}

    public static Optional<Boolean> parse(String raw) {
        if (raw == null) {
            return Optional.empty();
        }

        String value = raw.strip().toUpperCase(Locale.ROOT);

        return switch (value) {
            case "YES" -> Optional.of(true);
            case "NO" -> Optional.of(false);
            default -> Optional.empty();
        };
    }
}
```

Quick check:

```java
Optional<Boolean> yes = StrictYesNoParser.parse(" YES ");
Optional<Boolean> no = StrictYesNoParser.parse("No");
Optional<Boolean> invalid = StrictYesNoParser.parse("YES, because...");

// yes     = Optional.of(true)
// no      = Optional.of(false)
// invalid = Optional.empty()
```

The advantage of `Optional.empty()` is clearly separating "no valid verdict" from "negative verdict". Do not use `startsWith("YES")` and accept ambiguous text like "YES and NO".

If using structured output (such as JSON with `verdict` and `reason`), validate the schema, allowed enum values, data types, and length limits upon receipt. Asking to "return JSON" in the prompt does not replace Java validation.

### 7.2. When Should You Fix the Prompt, Parser, or Model?

- Judge frequently appends explanations: tighten formatting instructions, cap output length appropriately, or use structured output.
- Judge expresses negation in multi-word phrases or another language: redefine the schema rather than guessing via substrings.
- Judge verdicts contradict expectations: inspect context, rubric, and gold labels.
- Retrieved data contains prompt injection: isolate fixed instructions from documents; add this scenario to test datasets.
- Provider errors occur: handle at the model-invocation layer, not by tweaking the parser.

## 8. Validating EvaluationResponse Against Your Own Contract

Beyond raw judge errors, a custom evaluator can produce anomalous outputs:

- Returning `null`.
- Returning `score=NaN` or infinity when finite numbers are required.
- Returning score `1.5` when the rubric specifies `[0,1]`.
- Missing feedback or metadata **when required by a custom rubric**.
- Returning `pass=true` when mandatory rubric conditions failed.

In particular, **a score of 0 is not an error by default**, and empty metadata/feedback is not invalid by default. Know each implementation's contract.

A dedicated validator for evaluators with normalized scores:

```java
import org.springframework.ai.evaluation.EvaluationResponse;

public final class UnitScoreValidator {

    private UnitScoreValidator() {}

    public static String firstProblem(EvaluationResponse response) {
        if (response == null) {
            return "NULL_RESULT";
        }

        float score = response.getScore();

        if (!Float.isFinite(score)) {
            return "NON_FINITE_SCORE";
        }

        if (score < 0.0f || score > 1.0f) {
            return "OUT_OF_RANGE_SCORE";
        }

        return null;
    }
}
```

**Apply this validator only** when the evaluator commits to a `[0,1]` scale. For evaluators that do not emit meaningful scores, do not interpret 0 as a failing score or use it for quality gates.

## 9. Principles for Building the Orchestration Layer

The orchestration layer should handle:

1. Validating inputs against the rubric before calling the judge.
2. Separating exceptions, invalid outputs, and valid verdicts.
3. Recording case ID, criterion name, judge model, and prompt/rubric versions.
4. Tracking retry counts, duration, and cost (if available).
5. Letting batches continue if one case errors, without hiding stack traces needed for investigation.
6. Providing stable statuses for coverage and pass-rate reporting.

An `EvaluationRunner` class illustrating these principles is shown next. Every status in the runner is **an application convention**, not a Spring AI enum.

## 10. Java Example: EvaluationRunner Separating Statuses

For batch evaluation, an evaluator might error on one case while the remaining cases still need scoring. The class below records per-case classified outcomes.

```java
import java.util.Objects;

import org.springframework.ai.evaluation.EvaluationRequest;
import org.springframework.ai.evaluation.EvaluationResponse;
import org.springframework.ai.evaluation.Evaluator;

public final class EvaluationRunner {

    public enum Status {
        EVALUATED_PASS,
        EVALUATED_FAIL,
        INVALID_INPUT,
        INVALID_RESULT,
        EVALUATION_ERROR
    }

    public record Outcome(
        Status status,
        EvaluationResponse response,
        String errorCode,
        long durationNanos
    ) {}

    public static Outcome run(
            Evaluator evaluator,
            EvaluationRequest request) {

        Objects.requireNonNull(evaluator, "evaluator");

        // This example uses a policy requiring query, context, and answer.
        String inputError = EvaluationInputValidator.firstProblem(
            request, true, true, true
        );

        if (inputError != null) {
            return new Outcome(
                Status.INVALID_INPUT, null, inputError, 0L
            );
        }

        long started = System.nanoTime();

        try {
            EvaluationResponse response = evaluator.evaluate(request);
            long elapsed = System.nanoTime() - started;

            if (response == null) {
                return new Outcome(
                    Status.INVALID_RESULT, null, "NULL_RESULT", elapsed
                );
            }

            // Application validation: requires a finite score.
            // Does not impose a 0.5 threshold or require score > 0.
            if (!Float.isFinite(response.getScore())) {
                return new Outcome(
                    Status.INVALID_RESULT,
                    null,
                    "NON_FINITE_SCORE",
                    elapsed
                );
            }

            return new Outcome(
                response.isPass()
                    ? Status.EVALUATED_PASS
                    : Status.EVALUATED_FAIL,
                response,
                null,
                elapsed
            );
        }
        catch (RuntimeException ex) {
            // Log/trace the stack trace in a secured internal system.
            // Avoid exposing arbitrary messages containing secrets/PII in public reports.
            return new Outcome(
                Status.EVALUATION_ERROR,
                null,
                ex.getClass().getSimpleName(),
                System.nanoTime() - started
            );
        }
    }
}
```

Key usage points:

- `EVALUATED_FAIL` is a verdict returned by the evaluator, **distinct from** `EVALUATION_ERROR` when an exception occurs.
- `INVALID_INPUT` avoids calling the model for requests lacking required evidence under the configured policy.
- `INVALID_RESULT` captures a returned response that violates the custom contract.
- `durationNanos` measures only the evaluator invocation, excluding prior generation/retrieval.
- The runner **cannot detect all malformed judge outputs** if a built-in implementation already converted them into `false`. When needed, inspect raw outputs beforehand.
- Catching `RuntimeException` keeps batches running, yet can also catch programming bugs. Log exceptions internally and monitor error categories rather than swallowing them silently.
- When running a single JUnit integration test, let exceptions propagate so the test fails with a stack trace.

### 10.1. Consuming Outcome

```java
EvaluationRunner.Outcome outcome =
    EvaluationRunner.run(evaluator, request);

switch (outcome.status()) {
    case EVALUATED_PASS -> {
        // Increment passing evaluated cases.
    }
    case EVALUATED_FAIL -> {
        // Increment failing quality cases.
    }
    case INVALID_INPUT, INVALID_RESULT, EVALUATION_ERROR -> {
        // Increment cases without a reliable quality verdict.
    }
}
```

In this example, `evaluator` and `request` are already configured at the call site; this integrates into a service or test runner.

If using a custom parser, you can extend `Status` with `INVALID_JUDGE_OUTPUT`. **Assign that status only when there is evidence the judge output violated the schema**; never lump every `isPass()==false` into the invalid bucket.

## 11. Retries: Only for Recoverable Failures

Retries can make evaluators more resilient to transient glitches, yet they increase latency, tokens, and cost. Define an explicit policy:

| Incident | Retry? | Why? |
|---|---|---|
| Transient 429 with `Retry-After` | Possibly, within budget | Provider requested throttling |
| 502/503 or flaky network | Possibly, bounded | Likely self-recovering |
| Read timeout | Depends on cause and deadline | Prior attempt may already have been billed |
| 401/403 | Usually no | Credentials/permissions will not fix themselves on retry |
| 400 due to oversized prompt | No | Request must be fixed |
| Input missing context | No | Fix fixture or classify abstention |
| Judge returns valid `NO` verdict | **No** | That is a quality conclusion |
| Judge returns invalid JSON/YES-NO schema | Do not retry indefinitely | Fix prompt/parser; cap attempts |

Pseudocode for a bounded strategy:

```text
maxAttempts = 3
totalDeadline = 12 seconds
retry only when provider error is classified as transient

for attempt in 1..maxAttempts:
    if remainingDeadline <= 0:
        return EVALUATION_ERROR
    try:
        raw = callJudgeWithFixedQuestionContextAndAnswer()
        return validateAndParse(raw)
    catch transientProviderError:
        if attempt == maxAttempts:
            return EVALUATION_ERROR
        respect Retry-After, or use bounded exponential backoff + jitter
    catch nonRetryableError:
        return EVALUATION_ERROR
```

This is **illustrative pseudocode**, not a default Spring AI configuration. Attempt caps, deadlines, and backoff intervals depend on provider SLAs and acceptable costs.

**Never retry simply because the evaluator returned `isPass()==false`.** Looping until the judge says `YES` introduces bias and corrupts statistics. Retry only on execution errors or under an explicit policy for malformed output, while recording attempt counts.

### 11.1. Retrying the Judge vs. Retrying Generation and Tool Calls

- Retrying the judge on a **fixed answer** preserves the exact subject under evaluation.
- Retrying generation may produce a different answer; assign a new attempt ID and store both output versions.
- Retrying tools with side effects like order creation/payment can duplicate actions; use idempotency keys or transaction guards, and usually do not re-run tools solely because the judge errored.
- A timeout does not guarantee the provider never processed the request; a timed-out attempt can still incur tokens/cost.

Record `attemptCount`, error category, total duration, token usage, and estimated total cost per case. Do not count three retry attempts as three independent answers.

### 11.2. Timeout Layers

A system may have:

1. HTTP client connect/read timeouts.
2. Per-judge-call deadline.
3. Total per-case deadline across retries.
4. Batch/CI job deadline.

Outer deadlines must encompass inner deadlines. A test allowing five attempts of up to 30 seconds each will easily blow through CI time budgets without an overall deadline.

## 12. Unit Tests Simulating Errors Without an API Key

Because `Evaluator` is a functional interface, you can use lambdas to simulate verdicts or exceptions. This tests **classification logic** without calling a real model.

```java
import java.util.List;
import java.util.Map;

import org.junit.jupiter.api.Test;
import org.springframework.ai.document.Document;
import org.springframework.ai.evaluation.EvaluationRequest;
import org.springframework.ai.evaluation.EvaluationResponse;
import org.springframework.ai.evaluation.Evaluator;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;

class EvaluationRunnerTest {

    private EvaluationRequest validRequest() {
        return new EvaluationRequest(
            "How long is the refund window?",
            List.of(new Document(
                "Policy: 30 days from delivery."
            )),
            "The window is 30 days."
        );
    }

    @Test
    void validNegativeVerdictIsQualityFail() {
        Evaluator judge = request -> new EvaluationResponse(
            false, 0.0f, "Failed fact checking", Map.of()
        );

        EvaluationRunner.Outcome outcome =
            EvaluationRunner.run(judge, validRequest());

        assertEquals(
            EvaluationRunner.Status.EVALUATED_FAIL,
            outcome.status()
        );
    }

    @Test
    void exceptionIsEvaluationError() {
        Evaluator judge = request -> {
            throw new IllegalStateException("simulated timeout");
        };

        EvaluationRunner.Outcome outcome =
            EvaluationRunner.run(judge, validRequest());

        assertEquals(
            EvaluationRunner.Status.EVALUATION_ERROR,
            outcome.status()
        );
        assertNull(outcome.response());
    }

    @Test
    void nullResultIsInvalid() {
        Evaluator judge = request -> null;

        EvaluationRunner.Outcome outcome =
            EvaluationRunner.run(judge, validRequest());

        assertEquals(
            EvaluationRunner.Status.INVALID_RESULT,
            outcome.status()
        );
    }

    @Test
    void missingEvidenceIsBlockedForThisRubric() {
        EvaluationRequest invalid = new EvaluationRequest(
            "Refund deadline?",
            List.of(),
            "30 days."
        );

        Evaluator judge = request -> {
            throw new AssertionError("Judge must not be called");
        };

        EvaluationRunner.Outcome outcome =
            EvaluationRunner.run(judge, invalid);

        assertEquals(
            EvaluationRunner.Status.INVALID_INPUT,
            outcome.status()
        );
    }

    @Test
    void nonFiniteScoreIsNotAllowedByRunner() {
        Evaluator judge = request -> new EvaluationResponse(
            true, Float.NaN, "Has verdict", Map.of()
        );

        EvaluationRunner.Outcome outcome =
            EvaluationRunner.run(judge, validRequest());

        assertEquals(
            EvaluationRunner.Status.INVALID_RESULT,
            outcome.status()
        );
    }
}
```

These are unit tests for the orchestration layer. They do not prove that built-in `RelevancyEvaluator` or `FactCheckingEvaluator` handle parsers/exceptions identically to a custom lambda. If relying on a specific version's parser behavior, write separate integration tests with fixed model outputs or a mockable judge adapter.

### 12.1. Testing the Parser

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

class StrictYesNoParserTest {

    @Test
    void acceptsOnlyExplicitVerdicts() {
        assertEquals(
            true, StrictYesNoParser.parse(" YES ").orElseThrow()
        );
        assertEquals(
            false, StrictYesNoParser.parse("no").orElseThrow()
        );
        assertTrue(
            StrictYesNoParser.parse("YES, because...").isEmpty()
        );
        assertTrue(StrictYesNoParser.parse("").isEmpty());
        assertTrue(StrictYesNoParser.parse(null).isEmpty());
    }
}
```

Expand test cases to cover localized outputs, punctuation, missing JSON fields, contradictory `YES/NO`, very long strings, and prompt-injection payloads inside reference documents.

## 13. RAG and Tool Calling: Do Not Blame Every Error on the Judge

In a RAG pipeline, errors can arise before the evaluation step:

```mermaid
flowchart LR
    U["User question"] --> R["Retrieval"]
    R --> C["Context assembly"]
    C --> G["Generation"]
    G --> A["Final answer"]
    U --> Q["EvaluationRequest"]
    C --> Q
    A --> Q
    Q --> J["Judge"]
    J --> V["Evaluation outcome"]
    R -. "Retrieval error" .-> X["Pipeline diagnostics"]
    G -. "Generation error" .-> X
    J -. "Judge error" .-> X
```

| Step | Symptom | Classification |
|---|---|---|
| Retrieval | Vector store timeout, documents outside dataset | Pipeline/retrieval error |
| Context assembly | Documents taken from another run, answer-bearing passage truncated | Input/pipeline error |
| Generation | Provider error, failed to generate answer | Pipeline/generation error |
| Evaluation | Judge quota exhausted or auth error | Evaluation error |
| Parser | Judge returned wrong schema | Invalid judge output |
| Tool selection | Wrong tool chosen for the request | Tool-flow quality fail when test tracks expected/actual calls |
| Tool execution | Tool timed out, returned no result | Tool/pipeline execution error |

Spring AI illustrates extracting `RetrievalAugmentationAdvisor` context via `DOCUMENT_CONTEXT` metadata on `ChatResponse`. However, not all advisors expose identical metadata. With custom or multi-round RAG pipelines, capture the actual `Document` objects supplied to the model at each step yourself.

### 13.1. When Sources Are Missing, Do Not Automatically Assume Error

When asked about a policy not yet in the knowledge base:

- It may be a valid **abstention** test case, and "I do not have enough information" deserves a positive evaluation.
- It may be a **retrieval failure** if the gold document exists yet the pipeline failed to fetch it.
- The user may lack permission to view the source; do not bypass access controls to feed evidence to the judge.
- The fixture author may have forgotten to supply context.

To tell these apart, you need an `answerable` label, a gold source set, access-control metadata, and rubric rules. Never use `dataList.isEmpty()` as your sole signal.

### 13.2. Testing Tool Calling Requires Execution Traces

For example, the user asks for the status of order A123 and the model calls `lookupOrder(orderId="A132")`. Even so, the final answer happens to sound right.

Scoring the final answer might pass, yet **tool arguments** were still wrong. Alongside `EvaluationRequest`, you need actual tool names, arguments, results, expected calls, and traces/event logs to evaluate tool-use correctness separately.

When a tool has side effects, never re-invoke the real tool just because the judge missed a result; use isolated test environments, mocks, or appropriate idempotency guards.

## 14. Observing Metrics, Traces, Tokens, and Cost

Spring AI provides observability for components such as `ChatClient`, `ChatModel`, Advisors, VectorStore, and tool calling. However, **individual `EvaluationResponse` instances do not automatically build an application pass/fail dashboard**. Build structured evaluation records or dedicated metrics at the orchestration layer.

Suggested table:

| Application-Defined Metric | Purpose |
|---|---|
| `evaluation_cases_total` | Number of cases in the dataset |
| `evaluation_attempts_total` | Total attempts including retries |
| `evaluation_evaluated_total` | Cases with a valid pass/fail verdict |
| `evaluation_errors_total` | Execution errors calling the judge |
| `evaluation_invalid_total` | Invalid inputs/outputs/responses |
| `evaluation_duration_seconds` | Duration of judge calls |
| `evaluation_coverage` | Share of cases with a reliable verdict |
| `evaluation_quality_pass_rate` | Pass rate over cases with a verdict |

These are **suggested metric names**, not a built-in Spring AI metric catalog. `ChatModel` observability can emit token usage metrics, documented as `gen_ai.client.token.usage`. Tokens and costs must come from the provider and applicable pricing tables, never from `EvaluationResponse.getScore()`.

### 14.1. Example Using Micrometer for Per-Case Outcomes

```java
import java.util.concurrent.TimeUnit;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;

public final class EvaluationTelemetry {

    private EvaluationTelemetry() {}

    public static void record(
            MeterRegistry registry,
            String criterion,
            EvaluationRunner.Outcome outcome) {

        String status = outcome.status().name();

        Counter.builder("app.ai.evaluation.cases")
            .description("Cases by outcome status")
            .tag("criterion", criterion)
            .tag("status", status)
            .register(registry)
            .increment();

        Timer.builder("app.ai.evaluation.duration")
            .description("Evaluator execution duration")
            .tag("criterion", criterion)
            .tag("status", status)
            .register(registry)
            .record(outcome.durationNanos(), TimeUnit.NANOSECONDS);
    }
}
```

Keep the value sets of `criterion` and `status` bounded. Never put verbatim questions, feedback, documents, `caseId`, or per-run `runId` into metric labels; those have high cardinality and can be sensitive. To investigate why a case failed, look up a correlation ID in access-controlled reports/logs/traces.

### 14.2. Separating Generation Duration from Judge Duration

Track at least:

```text
retrievalDuration
generationDuration
toolExecutionDuration
judgeDuration
generationTokens
judgeTokens
generationEstimatedCost
judgeEstimatedCost
evaluationAttemptCount
```

Do not lump total judge duration into user-facing latency and conclude the generation model slowed down. Judge retries can incur charges even if the client timed out. Record usage **per attempt** when provided by the provider.

### 14.3. Preventing Data Leaks When Logging

Prompts, completions, retrieved documents, and tool arguments may contain PII or secrets. Spring AI documentation warns that enabling logging of prompt/completion content and tool-call arguments/results carries data-exposure risks; many payload types are not logged by default.

Log normalized error codes, stage, status, attempt, version, and trace ID. Enable raw judge output logging only in controlled environments with retention limits, PII/secret redaction, and never print raw exception messages to end users.

## 15. Computing Quality Pass Rate and Coverage with the Right Denominator

Suppose there are 100 cases:

| Status | Count |
|---|---:|
| `EVALUATED_PASS` | 81 |
| `EVALUATED_FAIL` | 9 |
| `INVALID_INPUT` | 5 |
| `EVALUATION_ERROR` | 3 |
| `INVALID_JUDGE_OUTPUT` | 2 |
| **Total** | **100** |

Only `81 + 9 = 90` cases have valid quality verdicts.

\[
\text{Quality pass rate}=\frac{81}{81+9}=90\%
\]

\[
\text{Evaluation coverage}=\frac{81+9}{100}=90\%
\]

\[
\text{Judge error rate}=\frac{3}{100}=3\%
\]

\[
\text{Invalid judge output rate}=\frac{2}{100}=2\%
\]

Calling `81/100=81%` the quality pass rate mixes evaluation errors into application failures. Reporting 90% pass without stating 90% coverage hides the 10 cases lacking verdicts. Always report **pass rate, coverage, error rate, dataset size, and criterion**.

A case retried three times that eventually passes is still **one passing case**, while the three attempts are recorded in attempt, latency, and cost metrics. Do not multiply the case denominator by retry counts.

### 15.1. Comparing Versions

When the failure rate rises from prompt v10 to v11:

1. Verify identical dataset, gold sources, and evaluation settings.
2. Keep or explicitly record the judge model, judge prompt/parser, and rubric version.
3. Compare cases that flipped from pass to fail rather than looking only at averages.
4. Inspect cases with judge errors or missing data; they are not evidence of quality degradation.
5. Open retrieval/generation/tool traces for those specific cases.
6. If only the judge changed, re-run on the same fixed set of answers to separate judge effects from application effects.

Token or latency increases/decreases can be clues, yet do not prove direct causality without inspecting per-case data.

## 16. Operating by Environment

| Environment | Appropriate Strategy |
|---|---|
| Unit test | Surface Java/validator bugs clearly; use mock evaluators, no model calls |
| Integration test | Let provider or RAG errors fail the test; keep stack traces secure |
| Batch evaluation | Catch errors per case to continue; record status and coverage |
| CI/CD quality gate | Enforce pass thresholds **and** judge coverage/reliability requirements |
| Production monitoring | Sample or evaluate asynchronously when fitting latency/cost budgets |
| Tools with side effects | Isolate environments, avoid blind retries; enforce idempotency |

If evaluation gates a critical workflow, the fallback policy when the judge is unavailable (fail-closed vs. fail-open) must match business risk. Never apply fail-open or fail-closed blindly across all products.

## 17. Practice Scenarios

### Scenario 1 — Judge Changed and Quality Appears to Drop

Application version and dataset remain unchanged. After swapping the judge model, the relevance pass rate drops sharply. Some raw judge outputs look like `YES, this is relevant`.

**Analysis:** inspect the formatting contract and parser first. If the parser only accepts exact `YES`, this may be a judge output-compatibility issue. Address it at the judge/prompt/parser layer, add regression tests, and re-run on the same fixed outputs before blaming the generation model.

### Scenario 2 — Score Is Only 0

A custom evaluator returns `isPass()==true, getScore()==0.0f`.

**Analysis:** this is not necessarily a bug. Inspect the implementation's constructor and scale. Evaluators can omit meaningful scores while still returning a passing verdict. Never infer provider failure from a 0 score.

### Scenario 3 — Quota Exhausted Mid-Batch

In a 200-case dataset, 150 cases received verdicts; the remaining 50 hit rate limits.

**Analysis:** report quality pass rate **over the 150 cases with verdicts**, alongside 75% coverage and the count of errored/stopped cases. If retries occurred, report attempts and cost. Never conclude the prompt got worse simply because 50 cases were not scored.

### Scenario 4 — Fact Checking Missing Context

Reference documents were not passed into the request; the judge cannot verify the answer.

**Analysis:** verify the goal. If evaluating fact checking with mandatory sources, report missing evidence. If testing refusal behavior when data is absent, this is a valid case requiring a dedicated abstention rubric.

### Self-Check Questions

**Question 1.** Should you retry when an evaluator returns a valid `isPass()==false`?  
**Answer:** No. That is a quality verdict, not a transient error.

**Question 2.** Is an HTTP 429 error counted as a quality failure?  
**Answer:** No. It is an evaluation execution failure; bounded retries may apply per provider policy.

**Question 3.** Looking only at `EvaluationResponse(false,...)`, can you distinguish a judge returning `NO` from a judge returning `YES because...`?  
**Answer:** Not reliably. If the implementation mapped both to false, you need raw judge output or a custom adapter/parser to diagnose it.

**Question 4.** Why separate generation latency from judge latency?  
**Answer:** So evaluation duration is not misattributed to user-facing serving time, and to accurately attribute cost and latency to each component.

**Question 5.** A case took three attempts and eventually passed; how many quality cases should be counted?  
**Answer:** One passing case, and three attempts in operational metrics.

## 18. Checklist and References

Before publishing evaluation results, confirm:

- [ ] Inputs match the rubric and exact context of the RAG turn.
- [ ] Pass/fail verdicts are separated from judge call errors and invalid inputs/outputs.
- [ ] Parsers are tested on `YES`, `NO`, null, empty strings, and verbose outputs.
- [ ] Bounded retries and overall deadlines are enforced; never retry to force a pass.
- [ ] Judges, prompts, parsers, rubrics, and datasets are versioned.
- [ ] Quality pass rate is reported alongside coverage/error rate.
- [ ] Generation tokens, latency, and cost are separated from evaluation metrics.
- [ ] Prompts, context, raw outputs, and logs are protected against data leaks.

**Official documentation:**

1. [Spring AI Reference — Evaluation Testing](https://docs.spring.io/spring-ai/reference/api/testing.html): `Evaluator`, `RelevancyEvaluator`, `FactCheckingEvaluator`, and RAG examples.
2. [Javadoc — EvaluationRequest](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/evaluation/EvaluationRequest.html): input data and constructors.
3. [Javadoc — EvaluationResponse](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/evaluation/EvaluationResponse.html): `isPass()`, `getScore()`, `getFeedback()`, `getMetadata()`.
4. [Javadoc — Evaluator](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/evaluation/Evaluator.html): `evaluate(EvaluationRequest)` contract.
5. [Spring AI — RelevancyEvaluator source](https://github.com/spring-projects/spring-ai/blob/main/spring-ai-client-chat/src/main/java/org/springframework/ai/chat/evaluation/RelevancyEvaluator.java): inspect parser logic on the source branch matching your dependency version.
6. [Spring AI Reference — Observability](https://docs.spring.io/spring-ai/reference/observability/index.html): metrics/traces for models, advisors, tool calling, and observability data security.
7. [Spring AI Reference — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html): tool execution behavior and diagnostic signals.

*Error statuses, parsers, runners, validators, retry policies, report schemas, and metric names in this lesson are application-designed examples. They are not built-in features of the Evaluator interface. Verify source/Javadoc matching your actual Spring AI version before compiling and deploying.*
