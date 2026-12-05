# Evaluator and the `evaluate` Contract in Spring AI

## 1. Why Does an AI Application Need an Evaluation Contract?

In a typical Java application, a function's output is usually verified against an expected value: `assertEquals(expected, actual)`. With large language models (LLMs), many differently worded answers can still be correct. Conversely, a fluent answer can be factually wrong, off-topic, or based on irrelevant documents.

For example, a RAG (Retrieval-Augmented Generation) system answering a question about a refund policy:

- **Question:** "How long do I have to request a refund?"
- **Retrieved document:** "Customers may request a refund within 30 days of receiving the order."
- **Answer A:** "You can request a refund within 30 days from the date you received the order."
- **Answer B:** "You have 90 days to request a refund."

Both sentences look linguistically plausible; only A is supported by the document. Testing only whether the application returns HTTP 200 or a non-empty answer will miss this error.

Spring AI provides the **`Evaluator` API** to represent a quality check with a uniform input and output type. This is the foundational part of the **SPRING_AI_EVALUATION_OBSERVABILITY** module: using datasets and criteria such as relevance/fact checking to evaluate the quality of each prompt, model, or RAG pipeline version; then combining those with metrics, traces, cost, and latency to identify the root cause of quality degradation.

**Learning outcomes:** after this lesson, you can read the `evaluate(...)` contract, construct an `EvaluationRequest` with the right data, interpret an `EvaluationResponse`, run a built-in evaluator or write your own, and understand the boundary between quality evaluation and system observability.

## 2. Core Contract: From Request to Response

The API belongs to the `org.springframework.ai.evaluation` package. Simplified form:

```java
@FunctionalInterface
public interface Evaluator {

    EvaluationResponse evaluate(EvaluationRequest evaluationRequest);
}
```

A single evaluation takes **one `EvaluationRequest`** and returns **one `EvaluationResponse`**. This signature serves as the common contract for swapping evaluators, testing multiple criteria, or running the same set of test cases. `@FunctionalInterface` also allows defining custom evaluators with a lambda or method reference.

In the current API, there is also a default helper method `doGetSupportingData(EvaluationRequest)` for retrieving context data; it is **not** an additional parameter of `evaluate(...)`.

```mermaid
flowchart LR
    Q["User question"] --> R["RAG / ChatClient / tool flow"]
    D["Retrieved documents"] --> R
    R --> A["AI answer"]
    Q --> E["EvaluationRequest"]
    D --> E
    A --> E
    E --> V["Evaluator.evaluate(...)"]
    V --> O["EvaluationResponse"]
    O --> T["Tests / quality reports"]
    R -. "Traces, token usage, latency" .-> M["Observability"]
    M -. "Correlate by run/version" .-> T
```

Note: `Evaluator` is **a contract for evaluating an existing result**. It does not automatically retrieve documents, invoke tools, generate answers, store datasets, or publish dashboards. Those responsibilities belong to the surrounding pipeline and measurement system.

### 2.1. `EvaluationRequest` — Data to Be Scored

In Spring AI 2.1.x, the main data type is:

```java
public class EvaluationRequest {
    // Shows the key members; not the full source code.
    private final String userText;
    private final List<Document> dataList;
    private final String responseContent;

    public EvaluationRequest(
            String userText,
            List<Document> dataList,
            String responseContent) { /* ... */ }

    public String getUserText() { /* ... */ }
    public List<Document> getDataList() { /* ... */ }
    public String getResponseContent() { /* ... */ }
}
```

| Member | Meaning | Things to keep in mind |
|---|---|---|
| `userText` | The user's original question/request | Keep the original intent; do not replace it with the judge's prompt. |
| `dataList` | `Document` instances serving as reference context | For RAG, usually the documents **actually retrieved** for that response turn. |
| `responseContent` | The generated answer content | This is the subject being evaluated, not the reference/gold answer. |

Constructors supported by the API:

```java
new EvaluationRequest(question, answer);
new EvaluationRequest(documents, answer);
new EvaluationRequest(question, documents, answer);
```

The two shorter forms are convenient for criteria that do not need all data. However, for **RAG context relevance**, you should pass all three: the question, documents, and answer. For **fact checking**, a reliable reference source is required; missing context can make the result meaningless.

> **Version note:** older reference documentation sometimes describes `dataList` as `List<Content>`. The Spring AI 2.1.x Javadoc uses `List<Document>`. Always verify against the actual Spring AI version in your project when copying examples.

### 2.2. `EvaluationResponse` — How to Read the Verdict

Spring AI provides the following members:

| API | Type | Role |
|---|---|---|
| `isPass()` | `boolean` | Pass/fail verdict for the evaluator's criterion. |
| `getScore()` | `float` | Score defined by the evaluator. |
| `getFeedback()` | `String` | Explanation or evaluation message, if provided by the evaluator. |
| `getMetadata()` | `Map<String, Object>` | Supplementary information such as rubric, metrics, sample IDs, or diagnostic data. |

Example structure of a response produced by a **custom evaluator**:

```java
EvaluationResponse result = new EvaluationResponse(
    false,                       // pass
    0.0f,                        // score on this evaluator's scale
    "Answer exceeds character limit",
    Map.of("criterion", "max-length", "limit", 200)
);

boolean passed = result.isPass();
float score = result.getScore();
String feedback = result.getFeedback();
```

The API has two constructors: `(boolean pass, float score, String feedback, Map<String, Object> metadata)` and `(boolean pass, String feedback, Map<String, Object> metadata)`.

**Do not infer `pass` from `score` using a fixed threshold if the evaluator has not defined that rule.** `isPass()` is the conclusion already made by the evaluator; the meaning and scale of `score` depend on each implementation. Some built-in evaluators may return binary scores; you should not treat that as a probability like "the answer is 80% correct" or as an absolute objective metric. `feedback` may be empty and `metadata` may not contain useful details.

## 3. Two Commonly Used Evaluators in Spring AI

Spring AI provides implementations in `org.springframework.ai.chat.evaluation`.

| Criterion | `RelevancyEvaluator` | `FactCheckingEvaluator` |
|---|---|---|
| Question to answer | Does the answer fit the question **and the context**? | Are the answer's claims supported by the documents? |
| Required data | Question, answer, context | Answer/claims and grounding documents |
| Errors to detect | Off-topic answers, not grounded in relevant documents | Claims unsupported by the source, fabricated information |
| Method | Uses an LLM as a judge with a relevance prompt | Uses an LLM/judge to verify claims against documents |
| Cannot replace | Verifying every fact in the answer | Evaluating helpfulness, completeness, or clarity of the answer |

For example, the answer "You have 90 days to request a refund" may **look relevant** to a question about the refund deadline, yet be **wrong according to the document** stating 30 days. Therefore, a serious evaluation system typically needs multiple criteria instead of drawing conclusions from a single one.

An answer like "I do not have enough data to confirm" may contain no fabricated facts; that does not mean the answer satisfies the user's request. Alongside groundedness/factuality, you may need additional criteria such as correctness against a reference answer, completeness, or tool-use correctness.

### 3.1. Integration Test Example: Scoring Relevance and Factuality

The following example uses Spring Boot Test with a `ChatModel` configured via the project's starter/provider. To make the contract easy to follow, the input document is hardcoded; in real RAG, replace it with the `Document` instances retrieved during that exact query turn.

```java
import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.evaluation.FactCheckingEvaluator;
import org.springframework.ai.chat.evaluation.RelevancyEvaluator;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.document.Document;
import org.springframework.ai.evaluation.EvaluationRequest;
import org.springframework.ai.evaluation.EvaluationResponse;
import org.springframework.ai.evaluation.Evaluator;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

import static org.junit.jupiter.api.Assertions.assertTrue;

@SpringBootTest
class EvaluatorContractIT {

    @Autowired
    ChatModel judgeModel;

    @Test
    void answerShouldBeRelevantAndSupportedByDocuments() {
        String question = "How long can customers request a refund?";

        List<Document> retrievedDocuments = List.of(
            new Document(
                "Refund policy: customers may request a refund "
                + "within 30 days of receiving the order.")
        );

        String answer = "You can request a refund within 30 days "
            + "from the date you received the order.";

        EvaluationRequest request = new EvaluationRequest(
            question,
            retrievedDocuments,
            answer
        );

        Evaluator relevance = new RelevancyEvaluator(
            ChatClient.builder(judgeModel)
        );

        Evaluator factuality = FactCheckingEvaluator
            .builder(ChatClient.builder(judgeModel))
            .build();

        EvaluationResponse relevanceResult = relevance.evaluate(request);
        EvaluationResponse factResult = factuality.evaluate(request);

        assertTrue(
            relevanceResult.isPass(),
            "Answer failed relevance check: "
                + relevanceResult.getFeedback()
        );
        assertTrue(
            factResult.isPass(),
            "Answer is not supported by documents: "
                + factResult.getFeedback()
        );
    }
}
```

**Prerequisites to run:** the project has the appropriate Spring AI dependencies, JUnit 5, a `ChatModel` provider, and the required connection configuration. Because the test calls a real judge model, it can consume tokens, incur latency, and occasionally produce different results across runs. This is an **LLM-as-a-judge integration test**, not a pure unit test, and cannot be guaranteed to pass identically across all models.

Although the example uses a single `ChatModel`, production systems can use a **separate judge model** to avoid over-reliance on the model under test, control costs, and calibrate verdict reliability.

### 3.2. Passing the Exact RAG Context into `EvaluationRequest`

In RAG applications, a common mistake is taking documents that "should have been retrieved" from a fixture while the actual pipeline retrieved a different set of documents. When that happens, evaluation misses retrieval failures.

A realistic test flow needs to keep three elements from **the same run** together:

1. The user question sent to `ChatClient`.
2. The retrieved document set that the model received as context.
3. The final answer generated by the model.

Example sketch showing how to extract metadata when using `RetrievalAugmentationAdvisor` (assuming `chatClient` and `ragAdvisor` are already configured):

```java
String question = "What is the refund deadline?";

ChatResponse chatResponse = chatClient.prompt()
    .user(question)
    .advisors(ragAdvisor)
    .call()
    .chatResponse();

Object contextValue = chatResponse.getMetadata()
    .get(RetrievalAugmentationAdvisor.DOCUMENT_CONTEXT);

if (!(contextValue instanceof List<?> rawDocuments)
        || !rawDocuments.stream().allMatch(Document.class::isInstance)) {
    throw new IllegalStateException(
        "Could not retrieve the Document list from the RAG retrieval turn");
}

List<Document> contextDocuments = rawDocuments.stream()
    .map(Document.class::cast)
    .toList();

String answer = chatResponse.getResult().getOutput().getText();

EvaluationRequest request = new EvaluationRequest(
    question, contextDocuments, answer
);
EvaluationResponse verdict = relevanceEvaluator.evaluate(request);
```

Types to import for the corresponding integration include `ChatResponse`, `Document`, `EvaluationRequest`, `EvaluationResponse`, and `RetrievalAugmentationAdvisor`. Availability of `DOCUMENT_CONTEXT` depends on the advisor and API version used; if you implement a custom pipeline, you must capture and pass the retrieved document list yourself.

**A passing evaluator verdict does not prove the right documents were retrieved:** relevance and fact checking may only evaluate the answer against the supplied context set. If retrieval misses an important source or returns stale documents, you need separate retrieval evaluation (e.g., recall@k, precision@k against ground-truth source labels, freshness, and document access permissions).

## 4. Implementing a Deterministic Rule-Based `Evaluator`

Not every criterion requires calling an LLM. For example, a system enforces a 200-character limit on short answers. You can use the exact `evaluate(...)` contract with a deterministic scorer:

```java
import java.util.Map;

import org.springframework.ai.evaluation.EvaluationRequest;
import org.springframework.ai.evaluation.EvaluationResponse;
import org.springframework.ai.evaluation.Evaluator;

public final class MaxLengthEvaluator implements Evaluator {

    private final int maxCodePoints;

    public MaxLengthEvaluator(int maxCodePoints) {
        if (maxCodePoints < 1) {
            throw new IllegalArgumentException("Limit must be positive");
        }
        this.maxCodePoints = maxCodePoints;
    }

    @Override
    public EvaluationResponse evaluate(EvaluationRequest request) {
        String answer = request.getResponseContent();
        int actual = answer.codePointCount(0, answer.length());
        boolean passed = actual <= maxCodePoints;

        return new EvaluationResponse(
            passed,
            passed ? 1.0f : 0.0f,
            passed ? "Valid length" : "Answer is too long",
            Map.of(
                "criterion", "max-code-points",
                "actual", actual,
                "limit", maxCodePoints
            )
        );
    }
}
```

Usage:

```java
Evaluator lengthEvaluator = new MaxLengthEvaluator(200);
EvaluationResponse result = lengthEvaluator.evaluate(
    new EvaluationRequest("Please summarize the refund policy", answer)
);

if (!result.isPass()) {
    // Log the result or fail the test according to project policy.
}
```

This check is consistent, fast, and consumes zero judge tokens; however, **length does not imply correctness**. Do not use it as a substitute for relevance or factuality evaluation.

You can also implement an `Evaluator` for JSON structure, required fields, forbidden terms, or explicit business rules. For tool calling, evaluate the invocation trace separately: whether the tool was called, whether the tool name was correct, whether parameters were valid, and whether the result was used properly. **`EvaluationRequest` itself does not contain tool call lists or traces**, so scoring those criteria requires capturing logs/traces at the orchestration layer and designing dedicated evaluators or supplemental checks.

## 5. Designing an Evaluation Dataset Instead of Checking a Single Example

One `EvaluationResponse` describes only **one evaluation**. To compare prompt/model/pipeline versions, you need a dataset with expected labels and multiple failure cases.

| Case | Question | Context / Reference Answer | Answer Under Test | Expected |
|---|---|---|---|---|
| TC-01 | "Refund deadline?" | 30 days from receipt | "Within 30 days after receiving the order." | Relevance pass, fact checking pass |
| TC-02 | "Refund deadline?" | 30 days from receipt | "Within 90 days." | Fact checking fail |
| TC-03 | "Refund deadline?" | 30 days from receipt | "We have many product colors." | Relevance fail |
| TC-04 | "International shipping policy?" | Context does not contain international shipping policy | "Free worldwide shipping is available." | Must not make claims when evidence is missing |

The "Expected" values in the table are **labels defined by the dataset designer**; an LLM evaluator may reach a different verdict and should be reviewed by human evaluators when disagreements arise.

Each dataset sample should record at least:

- `caseId`, question, context or document identifiers (with version), actual answer, and expected answer/label.
- Criterion name, rubric/judge prompt version, and judge model.
- Application prompt version, answer-generation model, and retrieval configuration (top-k, filters, embedding/index version).
- `isPass()`, `score`, `feedback`, useful metadata, and the run identifier.

After running the entire dataset, you can compute the **pass rate per criterion**, disagreement rate with human labels, rate of the judge mistakenly marking wrong answers as passing (false positive), and rate of marking correct answers as failing (false negative). If you need stability statistics, rerun the same cases multiple times under identical conditions and analyze variance. Do not conclude a pipeline is "better" based on only a few samples or an unexplained average score.

### 5.1. Combining Multiple Criteria

For a RAG case, a composite evaluation rule might be:

```text
PASS(case) =
    relevance.isPass()
    AND factuality.isPass()
    AND businessRules.isPass()
```

This policy is an **application-defined rule**, not a built-in Spring AI method. Store results per criterion to know the exact cause of failure; a single aggregated boolean hides the difference between "off-topic", "ungrounded", and "business rule violation".

For critical criteria such as data leakage or creating invalid orders, you can enforce mandatory gates; for user-experience quality criteria like conciseness, you can track rates or separate thresholds. Always calibrate thresholds against human-verified labels.

## 6. Connecting Evaluation with Observability

The `Evaluator` API returns **content quality** verdicts. Metrics and traces reflect **operational behavior**. These two data sources must be linked via run/case identifiers and configuration versions to diagnose root causes.

| Question to answer | Primary data source |
|---|---|
| Does the answer stay on topic for the question? | `RelevancyEvaluator` |
| Are the claims supported by documents? | `FactCheckingEvaluator` |
| Which documents did the pipeline use? | RAG retrieval metadata / trace |
| Which tools were called, with what arguments, and did they succeed? | Tool invocation trace or event log |
| How long did the turn take? | Timer/span duration |
| How many tokens and estimated cost? | Provider usage stats, applicable pricing table, cost calculation |
| Which change caused errors to spike? | Comparison by prompt/model/index/pipeline version |

For example, after changing the embedding model, the fact-checking failure rate increases while latency drops. Do not jump to the conclusion that the judge got worse: inspect the retrieved context per case, recall@k, index version, and the retrieval step trace. If the context is right yet the answer still fabricates facts, analyze the generation prompt and model next. If only the judge changed, rerun on the same fixed set of answers to isolate the judge's impact from the application's.

You can use Micrometer and OpenTelemetry at the observability layer, but **calling `evaluate(...)` does not automatically measure all tokens, cost, latency, or publish dashboards**. Those data points must be collected and correlated by the application's observability infrastructure. Do not store sensitive user data verbatim in reports or traces unless strictly necessary.

## 7. Common Mistakes and How to Handle Them

| Mistake | Consequence | How to handle |
|---|---|---|
| Passing the gold answer into `responseContent` | Evaluates the reference answer instead of actual output | Store input, context, and output together under `runId`. |
| Using documents that do not match the executed RAG turn | Misses retrieval failures or stale context | Extract context from metadata/trace of that exact run. |
| Calling only `RelevancyEvaluator` and concluding no hallucination | May miss false information that sounds relevant | Combine fact checking with checks against authoritative sources. |
| Concluding "fact check passed" without context | Evaluation lacks grounding | Require context or define a different criterion for closed-book cases. |
| Treating `getScore()` from different evaluators as a single shared scale | Misinterprets score comparisons | Document the rubric, scale, and threshold for each evaluator. |
| Using the same LLM to generate and judge without calibration | Can introduce bias and lack independence | Evaluate the judge on human-labeled samples and test alternative judge models. |
| Running the judge synchronously on every production request | Increases cost, latency, and cascading failure risk | Use offline/CI evaluation or asynchronous sampling as needed operationally. |
| Monitoring only pass rate while ignoring tokens/latency/traces | Hard to pinpoint regression root causes | Tie evaluation results to telemetry and pipeline versions. |

Retrieved document inputs may contain untrusted instructions. For LLM-as-a-judge, treat context strictly as **reference data**, preventing document contents from overriding the rubric. Security checks, source access control, and sensitive data protection must be enforced at the appropriate layers; a relevance/factuality check alone does not replace those safeguards.

## 8. Recommended Practice Workflow

1. Create a small dataset containing correct answers, off-topic answers, answers contradicting documents, and insufficient-evidence cases; assign expected labels via human reviewers.
2. Run the answer-generation pipeline; keep the question, actual context, and response together as an identifiable record.
3. Construct `EvaluationRequest`, call `RelevancyEvaluator` and `FactCheckingEvaluator`; use custom evaluators for deterministic rules.
4. Store `isPass()`, `score`, `feedback`, and `metadata` separately per criterion; inspect cases where the judge disagrees with human labels.
5. Tag results with prompt version, model version, retrieval/index version, and telemetry for tokens, latency, and tool calls.
6. Re-run the dataset after changes; inspect regressed cases, open traces to pinpoint the faulty step, and improve that specific step.

### Self-Check Questions

**Question 1.** What does `evaluate(...)` take and return?  
**Answer:** It takes an `EvaluationRequest` and returns an `EvaluationResponse`. This is the common interface across evaluators.

**Question 2.** Can we conclude an answer is completely accurate when `RelevancyEvaluator.isPass() == true`?  
**Answer:** No. An answer can be relevant while still containing false claims or lacking source support.

**Question 3.** Why must we pass the `Document` list that was actually retrieved?  
**Answer:** Because RAG quality depends on the data the model actually saw. Passing another source hides retrieval errors and makes evaluation results unreliable.

**Question 4.** Does `EvaluationResponse.getScore()` directly represent token cost or latency?  
**Answer:** No. That is the evaluation score defined by each evaluator. Token usage, cost, and latency must come from the corresponding telemetry/usage metrics.

## 9. References

- [Spring AI — Evaluation Testing](https://docs.spring.io/spring-ai/reference/api/testing.html): concepts, `RelevancyEvaluator`, and `FactCheckingEvaluator`.
- [Javadoc — Evaluator](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/evaluation/Evaluator.html): `evaluate(...)` signature and helper methods.
- [Javadoc — EvaluationRequest](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/evaluation/EvaluationRequest.html): constructors, getters, and context data type.
- [Javadoc — EvaluationResponse](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/evaluation/EvaluationResponse.html): status, score, feedback, and metadata.
- [Javadoc — FactCheckingEvaluator](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/chat/evaluation/FactCheckingEvaluator.html) and [RelevancyEvaluator](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/chat/evaluation/RelevancyEvaluator.html): built-in implementations.

*Java examples use the Spring AI 2.1.x API as a reference baseline; when using a different version, verify Javadoc compatibility with your actual dependencies before compiling.*
