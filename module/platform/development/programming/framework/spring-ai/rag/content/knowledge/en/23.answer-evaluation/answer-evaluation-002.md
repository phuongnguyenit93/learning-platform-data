# Evaluator, EvaluationRequest, and EvaluationResponse

## Role of the Evaluator in RAG

A Retrieval-Augmented Generation (RAG) application needs to check the answer after the model generates content. An answer may be on-topic yet unsupported by the retrieved documents, omit part of the question, or contain information absent from the context. If you only check whether the response has text, the system will not know whether the answer is relevant and grounded.

Spring AI provides a small abstraction to organize this evaluation step: `Evaluator` takes an `EvaluationRequest` and returns an `EvaluationResponse`. These three types form a shared contract between the data to be evaluated, the evaluation logic, and the evaluation result.

- **`EvaluationRequest`** encapsulates the original question, the list of `Document`s serving as supporting context, and the answer content to inspect.
- **`Evaluator`** defines the evaluation operation. You can use built-in evaluators or implement your own custom rules.
- **`EvaluationResponse`** represents the outcome, including pass/fail status, score, feedback, and additional metadata.

In the **SPRING_AI_RAG** module, these types help evaluate answers against the exact retrieved documents, detect ungrounded content, verify quality in integration tests, and track RAG quality across changes to the retriever, prompt, or model.

Answer evaluation must be distinguished from retrieval evaluation. Retrieval evaluation measures whether relevant documents are found, typically via Recall@K, Precision@K, or MRR. Answer evaluation checks whether the generated content addresses the question and is supported by the context. The two steps complement each other: the retriever may find the right document while the model misinterprets it; or the model may generate fluent text while the retriever missed critical evidence.

## Evaluator as the Evaluation Contract

In Spring AI, `org.springframework.ai.evaluation.Evaluator` is a functional interface. Its core contract has a single method:

~~~java
package org.springframework.ai.evaluation;

@FunctionalInterface
public interface Evaluator {

    EvaluationResponse evaluate(EvaluationRequest evaluationRequest);

}
~~~

This is the high-level API signature. The interface also provides a default method `doGetSupportingData(...)` to extract supporting text from the `Document` list in the request. Because it is a functional interface, `Evaluator` can be implemented as a class, lambda, or method reference when the evaluation logic is simple.

An evaluator can be based on:

- **Deterministic rules:** checking that the response is non-empty, has valid formatting, or includes required citation markers.
- **Model-as-a-judge:** sending the question, context, and answer to another model to assess relevance or support.
- **Business checks:** verifying structured conditions such as numbers, statuses, or required fields.
- **Combined checks:** using rules to eliminate structural errors first, then applying a semantic evaluator to the remaining claims.

`Evaluator` only standardizes how evaluation is invoked and returned. It does not automatically know which criteria matter to your product. The application must choose the right evaluator for the goal, define pass thresholds, and handle cases where results are unreliable.

## What Does EvaluationRequest Contain?

`EvaluationRequest` belongs to the `org.springframework.ai.evaluation` package. In the current Spring AI API, this class holds three values:

| Getter | Type | Meaning |
|---|---|---|
| `getUserText()` | `String` | Original question or prompt sent by the user |
| `getDataList()` | `List<Document>` | Documents providing evidence/context for the answer |
| `getResponseContent()` | `String` | ChatModel response content to evaluate |

Commonly used constructors:

~~~java
new EvaluationRequest(userText, responseContent);

new EvaluationRequest(dataList, responseContent);

new EvaluationRequest(userText, dataList, responseContent);
~~~

The full constructor suits RAG because the evaluator receives the question, documents, and answer. The two shorter constructors are useful when an evaluation does not require one of those components.

Example:

~~~java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.evaluation.EvaluationRequest;

String question = "What should be done when an API key is exposed?";

List<Document> retrievedDocuments = List.of(
        new Document(
                "An exposed key must be revoked and replaced according to the incident response procedure.")
);

String answer = """
        The exposed key must be revoked and a replacement credential issued.
        Then update the services currently using the old key.
        """;

EvaluationRequest request = new EvaluationRequest(
        question,
        retrievedDocuments,
        answer
);
~~~

In this example, `dataList` is the evidence that the evaluator can cross-check against the response. The application should pass the exact `Document`s actually used to generate the answer—after applying access control filters, deduplication, reranking, and context limits. Do not pass the entire corpus or all retrieval candidates into the request if the generating model only received a subset; otherwise, the evaluator will judge against a different context than the one the answer saw.

If the context in your pipeline only exists as a concatenated string, consider retaining the original `Document` list along with metadata during request orchestration. Source metadata supports traceability and citation verification, whereas default evaluators typically focus on text content.

## EvaluationResponse Represents the Result

`EvaluationResponse` also belongs to the `org.springframework.ai.evaluation` package. It stores the evaluation result in structured form:

| Getter | Type | Meaning |
|---|---|---|
| `isPass()` | `boolean` | Whether the result meets the evaluator's criteria |
| `getScore()` | `float` | Score returned by the evaluator |
| `getFeedback()` | `String` | Explanation or commentary on the result |
| `getMetadata()` | `Map<String, Object>` | Additional data for inspection and observability |

A full constructor lets you build custom results:

~~~java
new EvaluationResponse(
        pass,
        score,
        feedback,
        metadata
);
~~~

There is also a constructor without a score:

~~~java
new EvaluationResponse(
        pass,
        feedback,
        metadata
);
~~~

The meaning of `pass` depends on the evaluator's criteria. `score` should not be assumed by default to be a probability that the answer is correct or a scale directly comparable across all evaluators. For instance, one evaluator may return `0` or `1` for a `YES`/`NO` verdict; another may use an application-defined scale. Document the scale and passing threshold for each evaluator.

`feedback` should help developers understand why a check passed or failed. `metadata` can hold the criterion name, document count, evaluator version, detailed verdicts, or diagnostic data. Do not put full prompts, sensitive content, or user identifiers into metadata without a clear need and appropriate retention policies.

## Flow of Using the Three Types in an Evaluation

Basic flow:

1. `ChatModel` generates an answer from the question and RAG context.
2. The application retains the original question, the `Document`s placed into context, and the response.
3. The application constructs an `EvaluationRequest`.
4. Call `Evaluator.evaluate(request)`.
5. Read `EvaluationResponse` to decide test pass/fail, log quality metrics, or trigger follow-up handling.

~~~mermaid
flowchart TD
    Q[Original question] --> R[Retrieval]
    R --> D[Selected documents]
    Q --> G[ChatModel]
    D --> G
    G --> A[Answer]
    Q --> E[EvaluationRequest]
    D --> E
    A --> E
    E --> V[Evaluator]
    V --> O[EvaluationResponse]
    O --> P[Pass, score, feedback, metadata]
~~~

Do not evaluate a response by passing only the answer and omitting context when the goal is to verify groundedness in RAG. Without input evidence, the evaluator cannot determine whether the answer adheres to retrieved documents. For closed-book knowledge tasks, a different set of criteria and ground-truth sources is required.

## Using RelevancyEvaluator

`RelevancyEvaluator` is an `Evaluator` implementation in the `org.springframework.ai.chat.evaluation` package. It assesses whether an answer is relevant to the question and context. The evaluator uses a `ChatClient` to ask a model for a verdict.

Example following the Spring AI 2.1.0 API:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.evaluation.RelevancyEvaluator;
import org.springframework.ai.evaluation.EvaluationRequest;
import org.springframework.ai.evaluation.EvaluationResponse;
import org.springframework.ai.evaluation.Evaluator;

Evaluator relevancyEvaluator = new RelevancyEvaluator(
        ChatClient.builder(judgeChatModel)
);

EvaluationRequest request = new EvaluationRequest(
        question,
        retrievedDocuments,
        answer
);

EvaluationResponse result = relevancyEvaluator.evaluate(request);

if (!result.isPass()) {
    System.out.println("The answer needs review: " + result.getFeedback());
}
~~~

`judgeChatModel` is the `ChatModel` selected as the evaluator model. You can use the same model type as the generator, but in high-reliability systems, consider a separate judge model to reduce the bias of a model grading its own outputs. The judge model must be tested on a sample set with human-verified labels.

`RelevancyEvaluator` focuses on the question: is the response appropriate for the query within the provided context? This is a useful check for RAG, but a `YES` verdict does not prove that every statement is true, every number is exact, or every citation points to the right location.

### Customizing the RelevancyEvaluator Prompt

You can supply a custom `PromptTemplate` to adjust the criteria. The template must preserve the three placeholders used by the evaluator:

- `query`: the user's question.
- `response`: the answer being evaluated.
- `context`: supporting content from the `Document`s.

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.evaluation.RelevancyEvaluator;
import org.springframework.ai.chat.prompt.PromptTemplate;

PromptTemplate promptTemplate = new PromptTemplate("""
    Evaluate the answer against the question and evidence.

    Reply YES only if the answer directly addresses the question
    and does not contradict the context.
    Reply NO if the answer is off-topic or introduces content
    not supported by the context.

    Query:
    {query}

    Response:
    {response}

    Context:
    {context}

    Verdict:
    """);

RelevancyEvaluator evaluator = RelevancyEvaluator.builder()
        .chatClientBuilder(ChatClient.builder(judgeChatModel))
        .promptTemplate(promptTemplate)
        .build();
~~~

A custom prompt changes the criteria and instructions received by the judge. If you rename required placeholders or request an output format incompatible with how the evaluator parses the verdict, evaluation may fail or produce wrong results. Test the prompt with passing, failing, and empty-context cases.

## Using FactCheckingEvaluator

`FactCheckingEvaluator` also implements `Evaluator`, but focuses on whether a claim is factually supported by the document. In this usage, `responseContent` is treated as the claim to verify, and the contents of the `Document`s serve as evidence.

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.evaluation.FactCheckingEvaluator;
import org.springframework.ai.evaluation.EvaluationRequest;
import org.springframework.ai.evaluation.EvaluationResponse;

FactCheckingEvaluator factChecker =
        FactCheckingEvaluator.builder(ChatClient.builder(judgeChatModel))
                .build();

EvaluationRequest request = new EvaluationRequest(
        question,
        retrievedDocuments,
        answer
);

EvaluationResponse result = factChecker.evaluate(request);
~~~

You can use the `forBespokeMinicheck(...)` factory when configuring a `ChatClient` with a compatible Bespoke Minicheck model:

~~~java
FactCheckingEvaluator factChecker =
        FactCheckingEvaluator.forBespokeMinicheck(
                ChatClient.builder(minicheckChatModel)
        );
~~~

`FactCheckingEvaluator` is helpful when you need to check whether a statement is supported by the context. It does not check every quality dimension such as tone, helpfulness, completeness, or business compliance. If a response is long and contains multiple claims, a single overall verdict may mask both true and false claims; split the answer into smaller claims and check each one individually when accuracy is critical.

### Customizing the Fact-Checking Prompt

The builder allows supplying a custom evaluation prompt. The default prompt uses two variables:

- `document`: the evidence content.
- `claim`: the statement to verify.

~~~java
FactCheckingEvaluator factChecker =
        FactCheckingEvaluator.builder(ChatClient.builder(judgeChatModel))
                .evaluationPrompt("""
                    Determine whether the claim is supported by the document.
                    Answer yes only when the document provides sufficient support.
                    If the document is silent or ambiguous, answer no.

                    Document:
                    {document}

                    Claim:
                    {claim}
                    """)
                .build();
~~~

Judge outputs still require testing. A stricter prompt can reduce ambiguity, but it does not completely eliminate grading errors, bias, or model misinterpretation of evidence.

## Comparing RelevancyEvaluator and FactCheckingEvaluator

| Criterion | RelevancyEvaluator | FactCheckingEvaluator |
|---|---|---|
| Core question | Is the answer relevant to the question and context? | Is the claim supported by the document? |
| Evaluation target | Response in relation to query and context | Claim against evidence |
| Key inputs | Query, response, Document context | Claim and Document context |
| Best suited for | Checking relevance of a RAG answer | Checking whether statements are supported |
| Limitations | Does not prove all claims are true or citations accurate | Does not measure completeness, usefulness, or style |

Both evaluators can be used together. `RelevancyEvaluator` checks whether the answer stays on the question and fits the context; `FactCheckingEvaluator` checks whether claims are grounded. For critical systems, add dedicated evaluators for completeness, citation validity, policy compliance, or formatting.

Do not add verdicts together into a total score without defining weights and policy rules. For instance, an answer can be relevant yet contain an unsupported claim. Averaging the two scores can hide a serious factuality error behind a high relevancy score.

## Implementing a Custom Evaluator

When built-in evaluators do not meet your requirements, you can implement the interface. The example below checks minimal structure: the answer is non-empty and includes a citation marker when the request has context. This is purely a structural check; it does not verify that the citation actually supports the content.

~~~java
import java.util.Map;

import org.springframework.ai.evaluation.EvaluationRequest;
import org.springframework.ai.evaluation.EvaluationResponse;
import org.springframework.ai.evaluation.Evaluator;

public class AnswerShapeEvaluator implements Evaluator {

    @Override
    public EvaluationResponse evaluate(EvaluationRequest request) {
        String answer = request.getResponseContent();

        boolean hasAnswer =
                answer != null && !answer.isBlank();

        boolean hasContext =
                request.getDataList() != null
                        && !request.getDataList().isEmpty();

        boolean hasCitationMarker =
                answer != null && answer.matches("(?s).*\\[S[0-9]+].*");

        boolean pass = hasAnswer
                && (!hasContext || hasCitationMarker);

        String feedback = pass
                ? "Response passes basic structural checks."
                : "Response is empty or missing a citation marker when context is present.";

        return new EvaluationResponse(
                pass,
                pass ? 1.0f : 0.0f,
                feedback,
                Map.of(
                        "hasAnswer", hasAnswer,
                        "hasContext", hasContext,
                        "hasCitationMarker", hasCitationMarker
                )
        );
    }
}
~~~

Usage:

~~~java
Evaluator shapeEvaluator = new AnswerShapeEvaluator();

EvaluationResponse shapeResult =
        shapeEvaluator.evaluate(request);
~~~

This example demonstrates how to construct a custom `EvaluationResponse`. It does not check whether the citation ID belongs to the request's source set, nor whether the source supports the claim. In a production system, validate membership using server-side mapping and add a claim-evidence verification step if you want to measure groundedness.

Because `Evaluator` is a functional interface, short rules can also be written as lambdas. When rules have multiple branches, metadata, or dedicated tests, a named class is usually easier to read and maintain.

## Combining Multiple Evaluators in a Workflow

An application can run multiple evaluators on the same `EvaluationRequest`. For example:

1. Check response structure and citation markers.
2. Check relevance with `RelevancyEvaluator`.
3. Check support with `FactCheckingEvaluator`.
4. Aggregate results according to application policy.

~~~java
import java.util.List;

public record EvaluationCheck(
        String name,
        EvaluationResponse response) {
}

List<EvaluationCheck> checks = List.of(
        new EvaluationCheck(
                "answer-shape",
                shapeEvaluator.evaluate(request)),
        new EvaluationCheck(
                "relevancy",
                relevancyEvaluator.evaluate(request)),
        new EvaluationCheck(
                "fact-check",
                factChecker.evaluate(request))
);

boolean allPassed = checks.stream()
        .allMatch(check -> check.response().isPass());
~~~

This is a simple orchestration example. In production, you do not have to run every evaluator on every request. Select evaluators based on risk level, question type, or lifecycle stage. Model-based evaluators add latency and cost; run them offline, in integration tests, in shadow mode, or via sampling when synchronous blocking is unnecessary.

If an evaluator fails due to a timeout or provider unavailability, distinguish an evaluation error from a failing verdict. Do not convert a judge error into `isPass=false` and conclude the answer is wrong; likewise, do not default it to pass. Return an evaluation-unavailable status, retry according to policy, or store the request for later re-evaluation.

## Using Evaluator in RAG Integration Tests

A common usage is testing the end-to-end pipeline with fixed questions. After calling `ChatClient` with `RetrievalAugmentationAdvisor`, extract the original question, the context from metadata, and the response text to build an `EvaluationRequest`.

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.evaluation.RelevancyEvaluator;
import org.springframework.ai.evaluation.EvaluationRequest;
import org.springframework.ai.evaluation.EvaluationResponse;
import org.springframework.ai.rag.advisor.RetrievalAugmentationAdvisor;

class RagEvaluationIntegrationTest {

    @Test
    void generatedAnswerShouldBeRelevantToRetrievedContext() {
        String question =
                "What are the steps in the procedure for handling an exposed API key?";

        var chatResponse = ChatClient.builder(chatModel).build()
                .prompt(question)
                .advisors(ragAdvisor)
                .call()
                .chatResponse();

        EvaluationRequest request = new EvaluationRequest(
                question,
                chatResponse.getMetadata().get(
                        RetrievalAugmentationAdvisor.DOCUMENT_CONTEXT),
                chatResponse.getResult().getOutput().getText()
        );

        RelevancyEvaluator evaluator =
                new RelevancyEvaluator(ChatClient.builder(judgeChatModel));

        EvaluationResponse result = evaluator.evaluate(request);

        assertThat(result.isPass()).isTrue();
    }
}
~~~

This is an integration test pattern following the Spring AI 2.1.0 API. `chatModel`, `judgeChatModel`, and `ragAdvisor` are dependencies configured for the test. The metadata key `RetrievalAugmentationAdvisor.DOCUMENT_CONTEXT` provides the `Document` context used by the advisor during the flow. Ensure the actual runtime type retrieved from metadata matches the `EvaluationRequest` constructor in your Spring AI version.

To make tests more stable:

- Use a small test corpus with deterministic content that does not mutate during execution.
- Verify beforehand that retrieval returns the expected `Document`s.
- Use a sufficiently stable judge model or mock evaluators in unit tests.
- Keep live judge models in dedicated integration tests.
- Do not assert only `isPass()`; on failure, log safe feedback for diagnostics.
- Avoid depending on exact word-for-word matches if the generating model is non-deterministic.

LLM-as-a-judge outcomes can vary with model version, prompt, sampling parameters, and context content. If you need deterministic CI, use deterministic checks for structural requirements and run judge models in dedicated integration/evaluation suites with controlled thresholds.

## Evaluating on Exact Context and Keeping Data Safe

A reliable `EvaluationRequest` must accurately reflect the input received by the generating model. If context was truncated due to a token budget, the evaluator should receive the post-truncation context. If a reranker reordered items, the evaluator should receive the actual order and set of sent `Document`s. If documents were excluded by permission filters, never include them in the evaluation request.

Key principles:

- Use the original question in `userText` to verify whether the response answers the user's true intent.
- Pass only the `Document`s actually used as evidence, not the entire corpus.
- Keep source metadata in the pipeline for tracing, while sending only necessary content to the judge.
- Apply access controls before constructing the evaluation request.
- Do not send sensitive data to unapproved judge providers.
- Do not log full questions, contexts, and responses in default logs.
- Limit evaluation frequency and context size to control cost.

If the judge is an external service, question content, documents, and answers may leave the application boundary. Apply the same data classification policies and approved-provider rules as when calling the generating model.

## Interpreting Results and Avoiding Over-Conclusion

An `EvaluationResponse` represents the outcome of one specific check, not a blanket certification that the answer is completely accurate.

For example:

- `isPass() = true` from `RelevancyEvaluator` indicates the judge assessed the response as relevant to the query and context per the evaluator's prompt.
- `isPass() = true` from `FactCheckingEvaluator` indicates the claim was deemed supported by the document per the evaluator's criteria.
- `score` is only meaningful according to how its implementation computes it.
- `feedback` helps explain the verdict, though feedback itself is model-generated and can be wrong.
- `metadata` provides auxiliary data; the application should define which fields are stable and safe to consume.

Do not infer from a single pass verdict that citations are accurate, all aspects are covered, policies are obeyed, or claims hold outside the context. Those criteria require dedicated evaluators or checks.

Calibrate evaluators against a sample dataset labeled by domain experts. Measure precision/recall of pass/fail verdicts, false-positive and false-negative rates, run-to-run stability, and cost. Whenever you change the judge model or prompt, re-run the calibration suite to detect behavioral shifts.

## Common Pitfalls

**Passing only the answer into `EvaluationRequest`.** Without the query or context, the evaluator cannot assess the relationship among question, evidence, and response. Use the full constructor for RAG.

**Passing the entire corpus as context.** The judge may see evidence that the generating model never saw, making grading artificially lenient. Pass only the `Document`s actually used in generation.

**Using the rewritten query instead of the original question.** Evaluation may miss the user's original intent. Keep the original question in `userText`; store any rewritten query separately in harness metadata if needed.

**Treating `RelevancyEvaluator` as a comprehensive fact checker.** A relevant response can still contain false claims. Add `FactCheckingEvaluator` or a claim-level verifier.

**Treating `score` as a probability of correctness.** The API only exposes a `float`; its meaning depends on the implementation. Document the scale and calibrate on labeled data.

**Using the same model for generation and judging without checking bias.** A model may be overly lenient toward its own phrasing style. Consider an independent judge and compare with human review.

**Treating dependency failures as a fail verdict.** A timeout does not prove the response is wrong. Separate evaluation errors from pass/fail outcomes.

**Running multiple evaluators synchronously on every request.** Latency and cost can grow substantially. Select evaluators by risk or run them offline/shadow when appropriate.

**Blindly trusting metadata returned by a model.** Evaluator feedback and metadata are still model outputs. Validate types, cap sizes, and never use them directly as commands or authorization decisions.

## Key Takeaways

`Evaluator` defines the evaluation operation, `EvaluationRequest` carries the original question, supporting `Document` list, and response to inspect, and `EvaluationResponse` returns the verdict, score, feedback, and metadata. `RelevancyEvaluator` checks alignment among the answer, question, and context; `FactCheckingEvaluator` checks whether claims are supported by evidence. Pass the exact `Document`s actually used during generation, separate judge errors from verdicts, calibrate evaluators on labeled data, and never treat a single pass result as a complete guarantee of accuracy. These types form the foundation for testing and monitoring RAG answer quality in a structured way.

## References

- [Spring AI Reference – Evaluation Testing](https://docs.spring.io/spring-ai/reference/api/testing.html)
- [Spring AI API – Evaluator](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/evaluation/Evaluator.html)
- [Spring AI API – EvaluationRequest](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/evaluation/EvaluationRequest.html)
- [Spring AI API – EvaluationResponse](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/evaluation/EvaluationResponse.html)
- [Spring AI API – RelevancyEvaluator](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/chat/evaluation/RelevancyEvaluator.html)
- [Spring AI API – FactCheckingEvaluator](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/chat/evaluation/FactCheckingEvaluator.html)
