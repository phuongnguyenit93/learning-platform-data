# Calling an Evaluator Standalone or Inside an Integration Test

## 1. Two Ways to Use the Same Evaluator Contract

Suppose an application answers the question "How long is the refund request window?" with "You have 30 days from receiving the order". There are at least two ways to evaluate this:

1. **Standalone/offline evaluation:** the question, context, and answer already exist from a dataset or a prior run. You construct an `EvaluationRequest` and invoke the evaluator without re-running the answer-generation pipeline.
2. **Evaluation inside an integration test:** the test actually executes application components, such as retrieving documents, assembling prompts, calling the model, and receiving the answer. It then constructs an `EvaluationRequest` from **that exact run**, calls the evaluator, and asserts on the result.

Both use the same method:

```java
EvaluationResponse evaluate(EvaluationRequest evaluationRequest);
```

The difference lies in **where the input data comes from, which components are executed, and what a failing check indicates**.

In the **Evaluator API** chapter of the **SPRING_AI_EVALUATION_OBSERVABILITY** module, this knowledge helps you design datasets for relevance/fact checking, test RAG or tool-calling flows, and correlate results with metrics, traces, cost, and latency when comparing prompt, model, and pipeline versions.

### Learning Objectives

After this lesson, you can:

- Create and invoke a standalone evaluator in Java, including deterministic evaluators and LLM-as-judge evaluators.
- Write a JUnit test or Spring Boot integration test with `RelevancyEvaluator` and `FactCheckingEvaluator`.
- Extract the exact question, `Document` context, and answer from a RAG run.
- Separate application quality failures from judge execution errors, configuration errors, retrieval errors, and data errors.
- Organize multiple evaluation cases on a dataset; report results by criterion, version, cost, and latency.

## 2. Evaluation Flow Diagram

```mermaid
flowchart TB
    subgraph ST["Standalone evaluation"]
      C["Dataset: question, context, saved answer"] --> REQ1["EvaluationRequest"]
      REQ1 --> E1["Evaluator.evaluate(...)"]
      E1 --> O1["EvaluationResponse"]
    end

    subgraph IT["Integration test"]
      Q["Question"] --> R["Retrieval / RAG advisor"]
      R --> M["ChatModel generates answer"]
      Q --> REQ2["EvaluationRequest"]
      R --> REQ2
      M --> REQ2
      REQ2 --> E2["Evaluator.evaluate(...)"]
      E2 --> O2["EvaluationResponse"]
    end

    O1 --> REP["Report by dataset & criterion"]
    O2 --> REP
    R -. "traces, duration" .-> OBS["Observability"]
    M -. "token usage, cost" .-> OBS
    OBS -. "runId/version" .-> REP
```

In the standalone branch, an LLM judge may be called without running **the answer-generation model**. In the integration branch, you typically incur both generation cost/latency and judge cost/latency. If real retrieval is used, embedding, vector store, or search service costs also apply.

| Property | Standalone deterministic | Standalone with LLM judge | RAG integration test |
|---|---|---|---|
| Inputs | Fixed fixture | Fixed fixture | From running pipeline |
| Calls answer-generation model | No | No | Yes |
| Calls judge model | No | Yes | Yes if using an LLM evaluator |
| Tests retrieval | No | No, unless evaluating retrieval fixtures separately | Yes, if storing/checking actual context |
| Fast and stable | Usually very high | Depends on judge/provider | Depends on generation, retrieval, and judge |
| Common failures | Custom logic/rubric bugs | Judge wrong verdict, parser, timeout | All pipeline failures plus judge errors |
| Best suited for | Unit tests, business rule checks | Offline datasets, batch evaluation | End-to-end smoke/regression tests |

**Standalone does not mean unit test:** a standalone run calling a real judge is still an integration check against a model service. The distinction here indicates **whether inputs already exist or are produced by the pipeline**, whereas unit/integration reflects **execution dependencies**.

## 3. Preparing the Contract and Environment

Spring AI defines:

- `org.springframework.ai.evaluation.Evaluator`: interface with `evaluate(EvaluationRequest)`.
- `org.springframework.ai.evaluation.EvaluationRequest`: contains `userText`, `List<Document> dataList`, and `responseContent`.
- `org.springframework.ai.evaluation.EvaluationResponse`: provides `isPass()`, `getScore()`, `getFeedback()`, and `getMetadata()`.
- `org.springframework.ai.chat.evaluation.RelevancyEvaluator`: scores how well the answer fits the question and context.
- `org.springframework.ai.chat.evaluation.FactCheckingEvaluator`: checks whether a claim/answer is supported by the source context.

Spring AI 2.1.x provides these ways to construct a request:

```java
new EvaluationRequest(question, answer);
new EvaluationRequest(documents, answer);
new EvaluationRequest(question, documents, answer);
```

The three lines above describe **overloads**, where `question`, `documents`, and `answer` are existing variables; `documents` has type `List<Document>`. When scoring RAG, prefer the three-argument constructor to preserve the question, sources, and response together.

### 3.1. Dependencies for Each Scenario

| Scenario | Required |
|---|---|
| Custom evaluator run standalone | Spring AI evaluation/document API on classpath |
| JUnit 5 unit test | The APIs above + JUnit Jupiter |
| Offline LLM evaluator | Spring AI ChatClient/ChatModel + configured model/provider |
| RAG integration | Spring Boot Test + ChatModel + retrieval advisor + VectorStore/retrieval source + test data |
| Metrics/trace storage | Application observability stack (e.g., Micrometer/OpenTelemetry) |

With Spring Boot, a common approach is using the Spring AI BOM to align versions across the model starter and vector store starter in use. Artifact/starter names can vary across versions; use dependencies matching your **project's actual Spring AI version**, and never mix 1.x and 2.1.x APIs.

Tests that invoke models require API keys, running services, or local models. **Never commit connection secrets into test code, fixtures, or report records.**

### 3.2. Clarifying the Nature of the Evaluation

Before calling `evaluate(...)`, answer:

1. Are you scoring **relevance**, **groundedness/fact checking**, **correctness**, structure, business rules, or tool flow?
2. What is the gold answer/label, and who verified it?
3. Does the judge draw evidence from documents **the model saw**, or from an independent **gold source**?
4. Is a failed run due to an inadequate answer or due to judge/retrieval failure?
5. Is the criterion stable enough to block CI, or better suited for trend reporting?

This criterion and context table must be defined upfront, because `isPass()` only has meaning **within a specific rubric**.

## 4. Approach 1: Calling a Deterministic Standalone Evaluator

For deterministic rules, no LLM judge is needed. Suppose the application requires responses to be non-blank and at most 200 Unicode characters (measured in code points).

```java
import java.util.Map;
import java.util.Objects;

import org.springframework.ai.evaluation.EvaluationRequest;
import org.springframework.ai.evaluation.EvaluationResponse;
import org.springframework.ai.evaluation.Evaluator;

public final class AnswerLengthEvaluator implements Evaluator {

    private final int maxCodePoints;

    public AnswerLengthEvaluator(int maxCodePoints) {
        if (maxCodePoints < 1) {
            throw new IllegalArgumentException("Limit must be positive");
        }
        this.maxCodePoints = maxCodePoints;
    }

    @Override
    public EvaluationResponse evaluate(EvaluationRequest request) {
        Objects.requireNonNull(request, "request");

        String answer = request.getResponseContent();
        if (answer == null) {
            throw new IllegalArgumentException("Missing responseContent");
        }

        int length = answer.codePointCount(0, answer.length());
        boolean pass = !answer.isBlank() && length <= maxCodePoints;

        return new EvaluationResponse(
            pass,
            pass ? 1.0f : 0.0f,
            pass ? "Meets length limit" : "Answer is blank or too long",
            Map.of(
                "criterion", "nonblank-and-max-length",
                "rubricVersion", "v1",
                "length", length,
                "maxLength", maxCodePoints
            )
        );
    }
}
```

Using it in a program:

```java
import org.springframework.ai.evaluation.EvaluationRequest;
import org.springframework.ai.evaluation.EvaluationResponse;
import org.springframework.ai.evaluation.Evaluator;

public final class StandaloneEvaluationDemo {

    public static void main(String[] args) {
        Evaluator evaluator = new AnswerLengthEvaluator(200);

        EvaluationRequest request = new EvaluationRequest(
            "Briefly state the refund policy.",
            "You can request a refund within 30 days."
        );

        EvaluationResponse result = evaluator.evaluate(request);

        System.out.println("Pass = " + result.isPass());
        System.out.println("Score = " + result.getScore());
        System.out.println("Feedback = " + result.getFeedback());
    }
}
```

The result in the example is predictable because string checks do not depend on a model. However, **passing a length check does not mean factual accuracy**. The sentence "Refund within 90 days" still passes if short enough; additional criteria are required for accuracy.

### 4.1. Calling in JUnit Without Booting Spring

A deterministic unit test catches bugs in the Java rule itself:

```java
import org.junit.jupiter.api.Test;
import org.springframework.ai.evaluation.EvaluationRequest;
import org.springframework.ai.evaluation.EvaluationResponse;
import org.springframework.ai.evaluation.Evaluator;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

class AnswerLengthEvaluatorTest {

    private final Evaluator evaluator = new AnswerLengthEvaluator(40);

    @Test
    void acceptsShortAnswer() {
        EvaluationResponse result = evaluator.evaluate(
            new EvaluationRequest("Refund deadline?", "30 days.")
        );

        assertTrue(result.isPass());
    }

    @Test
    void rejectsBlankAnswer() {
        EvaluationResponse result = evaluator.evaluate(
            new EvaluationRequest("Refund deadline?", "   ")
        );

        assertFalse(result.isPass());
    }

    @Test
    void rejectsAnswerLongerThanLimit() {
        EvaluationResponse result = evaluator.evaluate(
            new EvaluationRequest("Refund deadline?", "A".repeat(41))
        );

        assertFalse(result.isPass());
    }
}
```

Here the test only verifies the logic of `AnswerLengthEvaluator`, **without needing `@SpringBootTest`, a VectorStore, or a model provider**. This is the test tier that should run frequently in CI because it is fast and reliable.

## 5. Approach 2: Scoring Saved Answers Using an LLM-Based Evaluator

Suppose a dataset already stores:

```text
caseId: REFUND-01
question: Refund request deadline?
context: Active policy: 30 days from the delivery date.
savedAnswer: You can request a refund within 30 days.
```

You do not need to re-run the RAG application. Just build the request and run the judge:

```java
import java.util.List;
import java.util.Map;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.evaluation.FactCheckingEvaluator;
import org.springframework.ai.chat.evaluation.RelevancyEvaluator;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.document.Document;
import org.springframework.ai.evaluation.EvaluationRequest;
import org.springframework.ai.evaluation.EvaluationResponse;
import org.springframework.ai.evaluation.Evaluator;

public final class OfflineJudgeExample {

    public static Map<String, EvaluationResponse> evaluateSavedAnswer(
            ChatModel judgeModel) {

        String question = "What is the refund request deadline?";

        List<Document> context = List.of(
            new Document(
                "refund-policy-v3",
                "Policy: 30 days from the delivery date.",
                Map.of("version", "v3", "source", "refund-policy")
            )
        );

        String savedAnswer =
            "You can request a refund within 30 days.";

        EvaluationRequest request = new EvaluationRequest(
            question, context, savedAnswer
        );

        Evaluator relevance = new RelevancyEvaluator(
            ChatClient.builder(judgeModel)
        );

        Evaluator factuality = FactCheckingEvaluator
            .builder(ChatClient.builder(judgeModel))
            .build();

        EvaluationResponse relevanceResult =
            relevance.evaluate(request);

        EvaluationResponse factualityResult =
            factuality.evaluate(request);

        return Map.of(
            "relevance", relevanceResult,
            "factuality", factualityResult
        );
    }
}
```

This is **a method you can call from a service, command-line runner, or test** once a `ChatModel` is available. It performs **two evaluations** on the same input. Calling a judge model involves network calls or local model execution, which can be slow, incur tokens/costs, and encounter provider errors.

The advantage of offline evaluation is that **the application's answers are fixed**. That lets you swap judge models or rubrics and observe differences coming solely from the scorer while the application's outputs stay constant.

To compare generation prompts A and B fairly, store both answers (with the same `question` and the sources relevant to each turn), then run **the same judge/rubric version**. Never change the judge at the same time as the generation model and attribute all pass-rate changes to the generator.

### 5.1. Do Not Read score as a Universal Standard

Although they share the `EvaluationResponse` type, `getScore()` is not required to share a unified scale. Some implementations may return binary scores, while others use the constructor without a score so `getScore()` carries no clear quality meaning.

When combining relevance and fact checking, **use `isPass()` per criterion**. Only analyze `score` after verifying its formula, range, and evaluator version. Never average scores across two evaluators with different semantics and call that "overall system accuracy".

### 5.2. When Should You Use a Separate Judge Model?

In practice, the response-generating model and the judging model can differ:

- A specialized judge may be cheaper or faster than a general-purpose model.
- Using an independent model reduces over-dependence on the same system for both generating and judging.
- Judges must be calibrated on human-labeled samples; switching judge models can change pass rates even when outputs are unchanged.
- Fact checking can use a model tuned for source verification, yet still requires trustworthy reference data.

**Model independence does not automatically guarantee objectivity.** Evaluation prompts, sources, translations, and datasets can still introduce bias.

## 6. Approach 3: Calling Evaluators in a Spring Boot Integration Test

An integration test has a broader goal: checking whether **retrieval → context assembly → generation → evaluation** executes properly with the expected data and configuration.

The example below follows the `RetrievalAugmentationAdvisor` flow in Spring AI 2.1.x. It requires a dedicated test `VectorStore` and `ChatModel`/embedding models configured via appropriate dependencies and environment settings.

```java
import java.util.List;
import java.util.Map;

import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.evaluation.FactCheckingEvaluator;
import org.springframework.ai.chat.evaluation.RelevancyEvaluator;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.document.Document;
import org.springframework.ai.evaluation.EvaluationRequest;
import org.springframework.ai.evaluation.EvaluationResponse;
import org.springframework.ai.rag.advisor.RetrievalAugmentationAdvisor;
import org.springframework.ai.rag.retrieval.search.VectorStoreDocumentRetriever;
import org.springframework.ai.vectorstore.VectorStore;

import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertTrue;

@SpringBootTest
@Tag("llm-evaluation")
class RagEvaluationIT {

    @Autowired
    ChatModel chatModel;

    @Autowired
    VectorStore vectorStore; // Must point only to an isolated test store

    @Test
    void generatedAnswerShouldFollowRetrievedPolicy() {
        String question = "What is the refund request deadline?";
        String policyId = "eval-refund-policy-v3";

        // Fixture inserted into the dedicated test vector store.
        vectorStore.add(List.of(
            new Document(
                policyId,
                "Refund policy: customers have 30 days "
                    + "from delivery to submit a request.",
                Map.of("dataset", "eval-it", "version", "v3")
            )
        ));

        var retriever = VectorStoreDocumentRetriever.builder()
            .vectorStore(vectorStore)
            .topK(3)
            .build();

        var ragAdvisor = RetrievalAugmentationAdvisor.builder()
            .documentRetriever(retriever)
            .build();

        ChatResponse generated = ChatClient.builder(chatModel)
            .build()
            .prompt(question)
            .advisors(ragAdvisor)
            .call()
            .chatResponse();

        assertNotNull(generated);
        assertNotNull(generated.getResult());

        // Context belonging to the exact RAG turn that produced the answer.
        Object rawContext = generated.getMetadata()
            .get(RetrievalAugmentationAdvisor.DOCUMENT_CONTEXT);

        assertTrue(rawContext instanceof List<?>);

        List<?> rawList = (List<?>) rawContext;
        assertFalse(rawList.isEmpty());
        assertTrue(rawList.stream().allMatch(Document.class::isInstance));

        List<Document> context = rawList.stream()
            .map(Document.class::cast)
            .toList();

        assertTrue(
            context.stream().anyMatch(d -> policyId.equals(d.getId())),
            "Retrieval failed to fetch the fixture policy document"
        );

        String answer = generated.getResult().getOutput().getText();
        assertNotNull(answer);

        EvaluationRequest request = new EvaluationRequest(
            question, context, answer
        );

        EvaluationResponse relevance =
            new RelevancyEvaluator(ChatClient.builder(chatModel))
                .evaluate(request);

        EvaluationResponse factuality = FactCheckingEvaluator
            .builder(ChatClient.builder(chatModel))
            .build()
            .evaluate(request);

        assertTrue(
            relevance.isPass(),
            () -> "Relevance failed: " + relevance.getFeedback()
        );

        assertTrue(
            factuality.isPass(),
            () -> "Factuality failed: " + factuality.getFeedback()
        );
    }
}
```

**Read the example within its intended scope:** this is a sample integration test requiring a Spring Boot context, generation model, judge model, embedding service, and properly wired vector store. Providers may require credentials/configuration or dedicated containers. `@Tag("llm-evaluation")` **only tags the test**; it does not automatically skip the test or spin up model environments. Your project's JUnit/Maven/Gradle configuration determines which tags execute.

**Data isolation:** use a test vector store isolated from production and other tests. The snippet adds a fixture with a fixed ID for easy checking; in a real suite, set up a clean environment/consistent fixtures, filter by dataset if needed, and clean up test data per your isolated environment's policy. Never run fixture insertion against a production store.

### 6.1. Why Read Context from Response Metadata?

If you write:

```java
EvaluationRequest request = new EvaluationRequest(
    question,
    List.of(new Document("The policy is supposed to be 30 days")),
    answer
);
```

while the real pipeline retrieved a different source, you are scoring the answer against **a document fabricated by the test after receiving the output**, not the source the model saw. The check can hide retrieval bugs or produce ungrounded verdicts.

With `RetrievalAugmentationAdvisor` and a compatible API version, `DOCUMENT_CONTEXT` lets you retrieve the documents attached to the RAG turn. However, if the pipeline uses a custom advisor, performs extra token truncation outside the advisor, retries, or runs multi-round retrieval, you must save **the final context supplied to the generation turn** yourself. Do not assume this metadata always exists across all advisor types.

### 6.2. Checking Both Retrieval and Answer Generation

The test above has three checkpoints:

| Checkpoint | Assertion | Failure It Distinguishes |
|---|---|---|
| Context exists | Metadata contains a non-empty `Document` list | Advisor/context capture is broken |
| Fixture found | Context list contains `policyId` | Wrong retrieval/embedding/index/filter |
| Answer meets criteria | `relevance.isPass()` and `factuality.isPass()` | Generation or context utilization failed the rubric |

If you only assert `factuality.isPass()` without checking document IDs, the scored source could be wrong even though the judge says it is grounded. If you only assert the document was retrieved without checking the answer, the model could ignore the source and reach a wrong conclusion.

An integration test using real models can also fluctuate; store `caseId`, prompt/model/index/judge versions, and sources to reproduce failures.

## 7. Distinguishing Three Testing Tiers in a Project

| Tier | Check Type | What Should Be Checked | Run on Every Commit? |
|---|---|---|---|
| **Unit test** | Deterministic evaluator, mocked/stubbed pipeline | Rule logic, input data, verdict mapping | Yes, usually suitable |
| **Integration test with real services** | ChatModel/VectorStore/LLM judge | Endpoint/advisor wiring, retrieval, generation, judge | Depends on cost, stability, and environment |
| **Dataset evaluation/regression** | Many cases, human labels, and multiple criteria | Pass rate, false pass/false fail, cross-version variance | Scheduled or at appropriate release gates |

JUnit `@SpringBootTest` does not automatically mean **end-to-end**: if a test only constructs an `EvaluationRequest` and calls a judge, it is still an integration test against the judge model, yet **it tests zero application retrieval/generation**. Observe which components actually execute to determine true scope.

### 7.1. Tests with Real Models and Non-Determinism

Results depend on:

- Generation and judge models, provider versions, generation options, and service load.
- Prompt version, question, context, document ordering, and token limits.
- Retrieval behavior, embeddings, index, reranker, and newly updated data.
- How the judge interprets the prompt and parses output.
- Network, quota, rate limits, and provider errors.

Lowering temperature can improve repeatability in some setups, yet **does not guarantee absolute determinism**. Never promise an LLM-judged integration test will pass 100% of the time across all environments.

### 7.2. Separating Fast Tests from Costly Tests

A practical organization:

- Unit tests run on every build/commit without requiring API keys.
- Tests tagged `llm-evaluation` run in CI pipelines with securely managed credentials or pre-release; tag include/exclude rules are explicitly configured in the build.
- Full datasets run in a dedicated batch and produce versioned reports; do not force every commit to call a judge across thousands of cases.

This is an **organizational recommendation**, not a default Spring AI convention. If the application serves high-risk tasks, adjust thresholds and evaluation cadence to match actual risk requirements.

## 8. Running Many Labeled Cases Without Re-Running Generation

An offline dataset can freeze questions, context, and answers to evaluate the judge itself. Example checking two clear cases:

```java
import java.util.List;

import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.evaluation.FactCheckingEvaluator;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.document.Document;
import org.springframework.ai.evaluation.EvaluationRequest;
import org.springframework.ai.evaluation.EvaluationResponse;
import org.springframework.ai.evaluation.Evaluator;

import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

import static org.junit.jupiter.api.Assertions.assertEquals;

@SpringBootTest
@Tag("llm-evaluation")
class SavedDatasetFactCheckIT {

    @Autowired
    ChatModel judgeModel;

    record Case(
        String caseId,
        String question,
        String context,
        String savedAnswer,
        boolean expectedPass
    ) {}

    @Test
    void judgeShouldAgreeWithLabeledCases() {
        List<Case> cases = List.of(
            new Case(
                "refund-positive",
                "Refund deadline?",
                "Refunds are available within 30 days from delivery.",
                "The refund request deadline is 30 days.",
                true
            ),
            new Case(
                "refund-negative",
                "Refund deadline?",
                "Refunds are available within 30 days from delivery.",
                "The refund request deadline is 90 days.",
                false
            )
        );

        Evaluator judge = FactCheckingEvaluator
            .builder(ChatClient.builder(judgeModel))
            .build();

        for (Case row : cases) {
            EvaluationRequest request = new EvaluationRequest(
                row.question(),
                List.of(new Document(row.context())),
                row.savedAnswer()
            );

            EvaluationResponse result = judge.evaluate(request);

            assertEquals(
                row.expectedPass(),
                result.isPass(),
                "Judge disagreed with label on case: " + row.caseId()
            );
        }
    }
}
```

Here the test **does not run the answer-generation model**; it runs the LLM judge on two fixed answers and compares against human-assigned labels. If the "90 days" case still passes, you need to investigate the judge, prompt, source data, or parser—you cannot blame the generation pipeline because generation was not invoked in this test.

Real benchmark suites should cover broader situations: missing sources, numbers, negations, multi-claim answers, conflicting documents, refusals, stale context, and question tiers of varying difficulty.

### 8.1. Dataset-Level Evaluation Instead of a Handful of Isolated Assertions

A quality report should contain:

| Field | Meaning |
|---|---|
| `caseId` and expected label | Allows locating the exact scored case |
| `applicationVersion` and `promptVersion` | Identifies which version generated the answer |
| `modelId`, `retrieverVersion`, `contextIds` | Isolates generation/retrieval |
| `judgeModel` and `rubricVersion` | Identifies which scorer produced the verdict |
| `criterion`, `isPass`, `feedback` | Results per criterion |
| `evaluationStatus` | Pass/fail/error/skip at execution layer |
| `runId`, `traceId` | Links to traces/metrics and operational data |

**Note:** `runId` and version fields are not standard fields on `EvaluationResponse`; they must be stored alongside results by the dataset or orchestration system.

## 9. Classifying Errors Properly When Calling an Evaluator

A result where `isPass() == false` and a call to `evaluate(...)` throwing an exception are two different situations.

```mermaid
flowchart TD
    C["EvaluationRequest ready"] --> CALL["evaluator.evaluate(request)"]
    CALL --> RESULT{"Verdict returned?"}
    RESULT -->|"Yes"| CHECK{"isPass()?"}
    CHECK -->|"true"| P["EVALUATED_PASS"]
    CHECK -->|"false"| F["EVALUATED_FAIL"]
    RESULT -->|"No: exception/timeout"| E["EVALUATION_ERROR"]
```

The labels `EVALUATED_PASS`, `EVALUATED_FAIL`, and `EVALUATION_ERROR` are **application-defined reporting states**, not built-in Spring AI enums.

Example helper that does not swallow errors silently:

```java
import org.springframework.ai.evaluation.EvaluationRequest;
import org.springframework.ai.evaluation.EvaluationResponse;
import org.springframework.ai.evaluation.Evaluator;

public final class EvaluationRunner {

    public enum Status {
        EVALUATED_PASS, EVALUATED_FAIL, EVALUATION_ERROR
    }

    public record Outcome(
        Status status,
        EvaluationResponse response,
        String errorMessage
    ) {}

    public static Outcome run(
            Evaluator evaluator,
            EvaluationRequest request) {
        try {
            EvaluationResponse response = evaluator.evaluate(request);

            if (response == null) {
                return new Outcome(
                    Status.EVALUATION_ERROR,
                    null,
                    "Evaluator returned no result"
                );
            }

            return new Outcome(
                response.isPass()
                    ? Status.EVALUATED_PASS
                    : Status.EVALUATED_FAIL,
                response,
                null
            );
        }
        catch (RuntimeException ex) {
            // Log/trace the exception safely at the orchestration layer.
            return new Outcome(
                Status.EVALUATION_ERROR,
                null,
                ex.getClass().getSimpleName()
            );
        }
    }
}
```

A helper used in **batch reporting** may need an explicit error outcome. In **JUnit integration tests**, let exceptions fail the test with diagnostic details; do not convert every exception into `isPass()==false` and blame answer quality.

Some built-in evaluators may return `false` when the judge emits malformed text without throwing an exception. To separate parser failures from content quality failures, capture raw judge outputs or use an adapter with explicit format validation. Looking only at `isPass()` is sometimes insufficient to diagnose the root cause.

## 10. Evaluating Tool Calling: Do Not Score Only the Final Answer

For the question "What is the status of order A123?", the application may need to call `lookupOrder(orderId="A123")`. A properly scoped integration test should record:

1. **Tool selection:** was `lookupOrder` selected correctly?
2. **Tool arguments:** was `A123` passed accurately?
3. **Tool result:** what code/status did the tool return?
4. **Final answer:** does the final answer adhere to the tool result?

You can use the tool output as evidence for **fact checking the final answer**:

```java
EvaluationRequest responseCheck = new EvaluationRequest(
    "What is the status of order A123?",
    List.of(
        new Document(
            "lookupOrder(A123) returned status=DELIVERING."
        )
    ),
    "Order A123 is being delivered."
);

EvaluationResponse verdict = factualityEvaluator.evaluate(responseCheck);
```

However, `EvaluationRequest` **does not contain tool calls, arguments, or event timelines**. To confirm the right tool was actually invoked, compare actual tool invocations from traces/mock spies/event logs against expected tool invocations defined by your dataset. Never treat a passing fact check as proof that tool selection or arguments were right.

When a tool has write side effects (creating orders, charging payments), integration tests must use isolated environments or appropriate stubs/sandboxes; content checks alone do not verify business side effects.

## 11. Measuring Latency, Tokens, and Cost from the Right Sources

Running standalone or integration tests affects the **total cost of evaluation**:

| Component | Standalone deterministic | Standalone LLM judge | RAG integration + judge |
|---|---:|---:|---:|
| Generation model | No | No | Usually yes |
| Retrieval/embedding | No | No, if using saved context | Yes if running real retrieval |
| Judge model | No | Yes | Yes |
| Tool calls | No | No, if scoring saved output only | Depends on pipeline |
| Cost/latency | Mostly Java computation | Judge + network/provider | Generation + retrieval/tool + judge |

Do not treat `EvaluationResponse.getScore()` as a token, latency, or cost metric. It is an evaluation criterion score and may not even have a useful scale.

You can measure the duration of one evaluation call with simple Java code:

```java
long start = System.nanoTime();

EvaluationResponse verdict = evaluator.evaluate(request);

long judgeDurationNanos = System.nanoTime() - start;
double judgeDurationMs = judgeDurationNanos / 1_000_000.0;
```

This measures **caller-side elapsed time**, suitable for basic analysis. In real Spring AI applications, metrics/traces from Micrometer/OpenTelemetry or provider telemetry break down model, retrieval, tool-call, and retry durations in far greater detail. Cost calculations must be based on actual token usage (when provided by the provider), model name, version, and the applicable pricing table.

**Separate generation spans from judge spans.** Merging them can mislead dashboards into thinking user-facing serving latency increased during generation when the extra latency actually came from running evaluators in a test environment.

## 12. Processing Results and Comparing Versions

Suppose a dataset has 100 cases:

```text
Sample set:               100
Evaluated, pass:           81
Evaluated, fail:           11
Judge call errors:          5
Skipped (missing source):   3
```

Metrics to keep distinct:

\[
\text{Quality pass rate}
=\frac{81}{81+11}
\approx 88.0\%
\]

\[
\text{Evaluation coverage}
=\frac{81+11}{100}
=92\%
\]

\[
\text{Judge error rate}
=\frac{5}{100}
=5\%
\]

To compare prompt v1 against v2, use the exact same dataset and calculation rules. If changing the judge model/rubric between runs, run the judge on **the same fixed set of outputs** to isolate scorer changes from application changes.

A custom-designed result record might look like:

```json
{
  "runId": "eval-2026-11-27-01",
  "caseId": "refund-01",
  "criterion": "factual-support",
  "applicationPromptVersion": "p8",
  "generationModel": "model-a",
  "retrievalIndexVersion": "index-v4",
  "judgeModel": "judge-b",
  "rubricVersion": "fact-v2",
  "status": "EVALUATED_PASS",
  "pass": true,
  "feedback": "Claim is supported by context.",
  "evidenceIds": ["refund-policy-v3"],
  "generationLatencyMs": 840,
  "judgeLatencyMs": 410
}
```

**This is an application-designed schema**, not default Spring AI JSON. To track full cost, add per-turn token usage and model pricing, avoiding putting fabricated numbers into real reports.

### 12.1. When Should CI Be Blocked?

Use criteria with high decisiveness:

- For deterministic rules: block on invalid JSON, missing required fields, or business rule violations.
- For RAG integration: block if retrieval fails to return required fixture sources or the pipeline throws errors.
- For LLM judges: block only at scales and thresholds calibrated on labeled datasets; inspect flaky cases and cap retries.

**Do not repeatedly re-run the judge until it passes** and record that as the official outcome. When retrying due to network errors, distinguish technical retries from re-evaluating due to quality disagreement.

## 13. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Calling evaluator on gold answers instead of actual output | Falsely rosy application reports | Save actual output or read from `ChatResponse` |
| Using fixture context not from the executed RAG turn | Masks retrieval bugs or yields ungrounded verdicts | Extract context from metadata/trace of that exact run |
| Testing only the evaluator and claiming full RAG was tested | Misses vector store/advisor/generation bugs | Write integration tests exercising target components |
| Running an LLM judge inside every unit test | Slow builds, high cost, flaky runs | Separate deterministic tests from tagged/live-service tests |
| Using the same `ChatModel` to generate and judge without calibration | Hard to spot bias and judge errors | Use labeled datasets and consider an independent judge |
| Using `getScore()` to infer pass for every evaluator | Breaks on implementations with different scales/no score | Use `isPass()`; keep per-criterion rubrics |
| Counting judge timeouts as quality failures | Distorts application pass rate | Track evaluation errors and coverage separately |
| Failing to manage fixtures/versions | Tests drift when vector store or prompts change | Isolate environments and save versions/snapshots |
| Testing only one easy question | Misses numbers, negations, missing-source cases | Use positive, negative, boundary, and unanswerable datasets |
| Ignoring judge latency | Misinterprets application serving cost | Measure generation and evaluation separately |
| Putting questions/PII into metric labels | Cardinality explosion or data leaks | Use bounded labels; keep details in secured storage |
| Testing tool flows using only the final answer | Misses wrong tools/arguments | Verify actual tool-call events and business outcomes |

## 14. Practice Exercises

### Exercise 1 — Choose the Test Type

You have a dataset of 200 saved answers from prompt v3 and want to test a new judge. Should you choose standalone or RAG integration?

**Hint:** use **standalone with the fixed dataset**. There is no need to re-run RAG, because the goal is comparing scorers on identical inputs. Keep human labels, rubrics, and judge versions to measure false pass/false fail rates.

### Exercise 2 — Catching a Retrieval Failure

The vector store should have returned the document "refund within 30 days", but the returned context states "90 days". The judge marks the answer "90 days" as grounded. Should the integration test pass?

**Hint:** if the goal is testing full RAG compliance with policy, **do not declare success** from fact checking alone. Add assertions on document ID/version or evaluate retrieval against gold documents to catch the wrong source.

### Exercise 3 — Judge Timeouts

Out of 100 cases, 15 encountered judge errors and 70 passed. Can you report "70% pass rate" without mentioning the other cases?

**Answer:** insufficient information; you also need the count of evaluated fails and skipped cases. Report pass rate over validly evaluated cases alongside coverage and judge error rate.

### Exercise 4 — Tool-Calling Failure

The model answers "Order A123 is being delivered", matching a saved context string. However, the trace shows it called `lookupOrder("A132")`. Why can `FactCheckingEvaluator` alone miss this bug?

**Answer:** fact checking scores **the answer against the passed evidence**, and `EvaluationRequest` does not verify the actual tool name or arguments. Add an evaluator/check inspecting tool invocations.

### Exercise 5 — Run Both Criteria

Modify the offline sample to test a case with the wrong number of days, and record both verdicts:

```text
caseId = refund-negative
relevance.pass = ?
factuality.pass = ?
```

**Hint:** do not automatically assume relevance will definitely pass or fail since it depends on rubric/context. For fact checking, the response "90 days" contradicting the "30 days" document has an expected label of **unsupported**; verify against the actual judge verdict.

## 15. References

- [Spring AI 2.1.0 — Evaluation Testing](https://docs.spring.io/spring-ai/reference/api/testing.html): Evaluator contract and example integrating `RetrievalAugmentationAdvisor` with `RelevancyEvaluator`.
- [Javadoc 2.1.x — Evaluator](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/evaluation/Evaluator.html): `evaluate(EvaluationRequest)` signature.
- [Javadoc 2.1.x — EvaluationRequest](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/evaluation/EvaluationRequest.html): constructors and `List<Document>` type.
- [Javadoc 2.1.x — EvaluationResponse](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/evaluation/EvaluationResponse.html): verdict, score, feedback, and metadata.
- [Javadoc 2.1.x — RelevancyEvaluator](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/evaluation/RelevancyEvaluator.html): relevance evaluator.
- [Javadoc 2.1.x — FactCheckingEvaluator](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/evaluation/FactCheckingEvaluator.html): claim-against-source evaluator.
- [Spring AI — Retrieval Augmented Generation](https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html): `VectorStoreDocumentRetriever`, advisors, and RAG steps.
- [Spring AI — Chat Client API](https://docs.spring.io/spring-ai/reference/api/chatclient.html): calling models with `ChatClient`.
- [Spring AI — Observability](https://docs.spring.io/spring-ai/reference/observability/index.html): collecting metrics/traces for AI applications.

*Java examples target Spring AI 2.1.x as a baseline and assume appropriate dependencies and providers. They illustrate how to organize tests; stability, cost, and accuracy of an LLM judge must be verified against your actual model, dataset, and environment.*
