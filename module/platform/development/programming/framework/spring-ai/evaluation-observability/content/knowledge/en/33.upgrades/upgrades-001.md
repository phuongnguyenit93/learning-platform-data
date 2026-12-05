# Comparing Evaluator APIs and Support Across Spring AI Versions

A development team upgrades Spring AI from 1.0.x to 1.1.x and then 2.x. Their RAG test suite previously used `RelevancyEvaluator` and `FactCheckingEvaluator`. After the upgrade, the code may fail to compile because the builder or data types in `EvaluationRequest` differ from the examples the team is referencing. Another, subtler failure: the code still runs, but the evaluator uses a different judge model, prompt, or context, making evaluation scores no longer comparable with the previous release.

This lesson helps you **compare evaluator APIs and support across Spring AI versions**. We will identify the core packages and contracts, compare the 1.0.x, 1.1.x, 2.0.x, and 2.1.x release lines, choose the corresponding constructors/builders, handle discrepancies between documentation and Javadocs, and build a verified upgrade workflow.

This lesson belongs to the **Upgrades** chapter of the **SPRING_AI_EVALUATION_OBSERVABILITY** module. The module covers evaluating Spring AI application quality using datasets, relevancy criteria, fact checking, and testing RAG or tool-calling flows; while also measuring metrics, traces, cost, and latency to detect regressions across prompt, model, and pipeline versions. Therefore, upgrading evaluators must preserve both **compilability** and **comparability of evaluation results**.

> **Upgrade rule:** check the signatures in the Javadocs for the exact resolved dependency version, then compile and run fixtures. Do not treat examples from snapshot or milestone branches as contracts for stable releases.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Identify the packages for the evaluator interface, request/response types, and built-in evaluators.
2. Distinguish the roles of `Evaluator`, `EvaluationRequest`, `EvaluationResponse`, `RelevancyEvaluator`, and `FactCheckingEvaluator`.
3. Compare key capabilities across Spring AI 1.0.x, 1.1.x, 2.0.x, and 2.1.x.
4. Choose the constructor or builder appropriate for the version in use.
5. Understand the context type change from `Content` in some early milestones to `Document` in the verified stable Javadocs.
6. Recognize inconsistencies between reference guide pages and Javadocs.
7. Configure an evaluator with a dedicated judge model and a controllable prompt.
8. Write RAG/fact-checking tests with clear input data and expected results.
9. Upgrade without mixing Spring AI artifacts from multiple version lines.
10. Distinguish API changes from quality changes caused by models, prompts, context, or evaluation data.

## 2. Evaluator API Map

Spring AI places the evaluator API in two packages:

| Package | Component | Role |
|---|---|---|
| `org.springframework.ai.evaluation` | `Evaluator` | Common contract for evaluating a request |
| `org.springframework.ai.evaluation` | `EvaluationRequest` | Input containing query, context, and response |
| `org.springframework.ai.evaluation` | `EvaluationResponse` | Evaluation result: pass, score, feedback, metadata |
| `org.springframework.ai.chat.evaluation` | `RelevancyEvaluator` | Evaluates whether the response is relevant to the query and context |
| `org.springframework.ai.chat.evaluation` | `FactCheckingEvaluator` | Checks whether a claim is supported by the context |

The two packages have an intentional boundary: data types and the evaluation contract live in `org.springframework.ai.evaluation`; evaluators built on `ChatClient` live in `org.springframework.ai.chat.evaluation`.

### 2.1. The Evaluator Contract

The core interface has the following shape:

~~~java
@FunctionalInterface
public interface Evaluator {
    EvaluationResponse evaluate(EvaluationRequest evaluationRequest);
}
~~~

`Evaluator` is a functional interface. Therefore, a custom implementation can use a class or a lambda if it only needs to implement the single abstract method. The `evaluate` method returns an `EvaluationResponse` synchronously; this API does not itself provide a test suite, batch runner, threshold policy, or dataset-level result storage mechanism.

### 2.2. EvaluationRequest

In the verified stable Javadocs, the request holds three pieces of data:

| Field | Type | Meaning |
|---|---|---|
| `userText` | `String` | The user's query text |
| `dataList` | `List<Document>` | Supporting context, typically documents retrieved from RAG |
| `responseContent` | `String` | Model-generated content to be evaluated |

Constructors published in the Javadocs:

~~~java
new EvaluationRequest(userText, dataList, responseContent);
new EvaluationRequest(dataList, responseContent);
new EvaluationRequest(userText, responseContent);
~~~

Use the constructor with `userText` and `dataList` when evaluating RAG relevancy. For fact-checking a claim against a document, you can use the constructor matching the context and claim according to the API of the version in use.

### 2.3. EvaluationResponse

`EvaluationResponse` provides the key result fields:

- `isPass()`: whether the criterion passed;
- `getScore()`: numeric score if provided by the evaluator;
- `getFeedback()`: explanatory feedback;
- `getMetadata()`: additional metadata.

Do not assume every evaluator produces scores on the same scale. For example, `RelevancyEvaluator` may map YES/NO answers to binary scores; custom evaluators may use a different scale. Store the evaluator ID, version, and rubric alongside the results.

## 3. Support Matrix by Version

The table below summarizes the APIs confirmed in the verified official documentation/Javadocs. It describes **API availability and shape**, and does not replace checking your project's actual resolved dependencies.

| Version Line | Evaluator API | RelevancyEvaluator | FactCheckingEvaluator | Context Type in Checked Stable Javadocs |
|---|---|---|---|---|
| **1.0.x** | Present since 1.0 | Constructor and builder; prompt customizable via builder | Constructor; overload accepting prompt; helper for Bespoke Minicheck | `List<Document>` in 1.0.9 Javadocs |
| **1.1.x** | Still supported | Constructor and builder; builder has `chatClientBuilder` and `promptTemplate` | Has builder with `chatClientBuilder` and `evaluationPrompt` | `List<Document>` in 1.1.x Javadocs |
| **2.0.x** | Still supported | Package and evaluate contract unchanged in 2.0.1 Javadocs | Builder and Bespoke Minicheck helper still present | `List<Document>` in 2.0.1 Javadocs |
| **2.1.x** | Still supported in stable 2.1.0 | Constructor, builder, and evaluate still present | Builder, prompt, and specialized helper still present | 2.1.x Javadocs show `Document`; stable reference guide has a `Content` example that needs verification |

### 3.1. The 1.0.x Line

Spring AI 1.0.x already includes `Evaluator`, `EvaluationRequest`, `EvaluationResponse`, `RelevancyEvaluator`, and `FactCheckingEvaluator`.

Basic instantiation patterns:

~~~java
var relevancyEvaluator =
        new RelevancyEvaluator(ChatClient.builder(judgeChatModel));

var factCheckingEvaluator =
        new FactCheckingEvaluator(ChatClient.builder(judgeChatModel));
~~~

`RelevancyEvaluator` has a constructor taking `ChatClient.Builder` and a static `builder()`. In the 1.0.0 Javadocs, `FactCheckingEvaluator` has a constructor taking `ChatClient.Builder`, an overload taking an additional evaluation prompt, and the `forBespokeMinicheck` helper.

On this line, if code needs a custom fact-checking prompt, you can use the constructor overload published in that version's Javadocs:

~~~java
var evaluator = new FactCheckingEvaluator(
        ChatClient.builder(judgeChatModel),
        "Document: {document}\nClaim: {claim}"
);
~~~

Do not call `FactCheckingEvaluator.builder(...)` in 1.0.x code just because you saw builder examples in 1.1.x or 2.x documentation. The `FactCheckingEvaluator` builder is confirmed in Javadocs starting from 1.1.0.

### 3.2. The 1.1.x Line

The 1.1.x line keeps the package split and the `Evaluator.evaluate(EvaluationRequest)` contract. The `FactCheckingEvaluator` builder is now available, allowing clear chained configuration of the `ChatClient` and evaluation prompt:

~~~java
var factCheckingEvaluator = FactCheckingEvaluator
        .builder(ChatClient.builder(judgeChatModel))
        .evaluationPrompt("Document: {document}\nClaim: {claim}")
        .build();
~~~

`RelevancyEvaluator.Builder` has `chatClientBuilder(...)` and `promptTemplate(...)`:

~~~java
var relevancyEvaluator = RelevancyEvaluator.builder()
        .chatClientBuilder(ChatClient.builder(judgeChatModel))
        .promptTemplate(customRelevancyPrompt)
        .build();
~~~

Builders make configuration explicit when using a custom prompt. For `RelevancyEvaluator`, the constructor remains a concise way to instantiate it; for `FactCheckingEvaluator` in 1.1.x and later, use the public builder.

### 3.3. The 2.0.x Line

The 2.0.1 Javadocs continue to show:

- `Evaluator` in `org.springframework.ai.evaluation`;
- `EvaluationRequest` and `EvaluationResponse` in the same package;
- Both implementations in `org.springframework.ai.chat.evaluation`;
- `RelevancyEvaluator(ChatClient.Builder)` and `RelevancyEvaluator.builder()`;
- `FactCheckingEvaluator.Builder` with `chatClientBuilder` and `evaluationPrompt`;
- `FactCheckingEvaluator.forBespokeMinicheck(...)`.

No evaluator-specific breaking change was noted in the reviewed 2.0 migration notes. However, Spring AI 2.0 is a major line tied to the Spring Boot 4.1.x baseline according to the project's compatibility matrix. When upgrading from 1.1.x, you must also handle the platform upgrade, Java/Spring dependencies, and other application breaking changes; evaluator API compatibility does not mean the entire application only needs a version bump.

### 3.4. The 2.1.x Line and Current Status

As of **November 27, 2026**, the project's releases page marks Spring AI **2.1.0** as the latest stable release. That page also lists maintenance branches 2.0.3, 1.1.8, and 1.0.9.

In the 2.1.x line, the Javadocs still include the evaluators and builders listed above. The current Spring AI matrix pairs 2.1.x with Spring Boot 4.2.x. If your project is still on Spring Boot 3.5.x, the 1.1.x line is the listed compatible branch; do not upgrade a single evaluator artifact to 2.1.x to experiment inside a 1.1.x application.

**Documentation note on context types:** the Evaluation Testing guide in the stable 2.1.0 reference shows `List<Content>` in its `EvaluationRequest` description, whereas Javadocs of verified stable versions such as 1.0.9 and 2.0.1, along with the 2.1.x Javadocs, show `List<Document>`. This is an inconsistency between the guide page and the API reference. When compiling, prioritize the Javadocs for the exact resolved artifact/version and verify with the compiler; do not change production code solely based on a potentially outdated snippet.

## 4. Choosing the Right Evaluator for the Right Question

The two evaluators serve different goals. Do not use them interchangeably just because both return `EvaluationResponse`.

| Criterion | RelevancyEvaluator | FactCheckingEvaluator |
|---|---|---|
| Question | Is the response relevant and appropriate for the query/context? | Is the claim supported by the document/context? |
| Key inputs | Query, response, retrieved context | Claim/response and supporting document |
| Default prompt | Asks the judge to return YES or NO for relevancy | Places document and claim into a fact-checking prompt |
| Best fit | Evaluating overall RAG quality at the relevancy level | Verifying statement correctness based on evidence |
| Limitation | Can assess relevancy without proving every claim is true | Requires evidence; not a closed-book knowledge test without documents |

### 4.1. RelevancyEvaluator

`RelevancyEvaluator` sends the query, response, and context to the judge model. The default prompt asks it to return YES if the response fits the query and context, and NO otherwise.

This is useful for detecting:

- Off-topic answers;
- Failure to use the retrieved context;
- Answers that do not address the question;
- Response content unsupported by the context at an overall level.

It does not measure retrieval precision/recall on its own, does not verify individual claims separately, and does not guarantee the response is free of false details if the rest appears relevant.

### 4.2. FactCheckingEvaluator

`FactCheckingEvaluator` evaluates whether a claim is supported by the context. The Javadocs describe this evaluator as intended for grounded factuality: the claim is checked against the provided document.

Use it when you need to check:

- Whether a statement is supported by a document;
- Whether the response adds details not present in the evidence;
- Whether a critical claim contradicts the context;
- Whether the fact-checking outcome passes or fails under a defined rubric.

Do not use it as a general-knowledge question-answering check when no reference document is supplied. If a response is long and contains multiple propositions, split it into atomic claims and evaluate each claim or design a dedicated rubric.

## 5. Dependencies and Configuring the Judge Model

Built-in evaluators use `ChatClient.Builder`. Therefore, your application needs the Spring AI Chat Client API and a `ChatModel` acting as the judge. The judge model can differ from the model generating the answers.

### 5.1. Version Management with the BOM

Abbreviated Maven example:

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.ai</groupId>
            <artifactId>spring-ai-bom</artifactId>
            <version>${spring-ai.version}</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>

<dependencies>
    <dependency>
        <groupId>org.springframework.ai</groupId>
        <artifactId>spring-ai-client-chat</artifactId>
    </dependency>

    <!-- Choose the provider starter used as the judge model. -->
    <dependency>
        <groupId>org.springframework.ai</groupId>
        <artifactId>spring-ai-starter-model-openai</artifactId>
    </dependency>
</dependencies>
~~~

This is an example for Maven and the OpenAI provider. If you use Ollama, Anthropic, Bedrock, or another provider, replace the starter with the corresponding artifact. Do not declare individual versions for separate Spring AI modules when using the BOM; otherwise, modules from different release lines may be resolved.

`spring-ai-client-chat` contains `ChatClient` and the evaluator implementations. The provider starter supplies model configuration so `ChatClient.Builder` can call the judge. If the project already pulls these dependencies via another starter, avoid redundant declarations.

### 5.2. Separating the Judge Model from the Generation Model

The bean configuration example below uses the `FactCheckingEvaluator` API from 1.1.x onward. For 1.0.0, replace the `FactCheckingEvaluator` bean creation with that line's public constructor.

~~~java
@Configuration
class EvaluationConfiguration {

    @Bean
    RelevancyEvaluator relevancyEvaluator(ChatModel judgeChatModel) {
        return new RelevancyEvaluator(
                ChatClient.builder(judgeChatModel));
    }

    @Bean
    FactCheckingEvaluator factCheckingEvaluator(
            ChatModel judgeChatModel) {
        return FactCheckingEvaluator.builder(
                ChatClient.builder(judgeChatModel))
                .build();
    }
}
~~~

The example uses the same bean type for illustration. In production, you can create a dedicated model for the evaluator configured with low temperature, output limits, and appropriate cost controls. It does not have to use the same model or provider as the generation model.

### 5.3. Relationship Between ChatClient and ChatModel

The evaluators take `ChatClient.Builder` as configuration input, though the public factory/constructor varies by version. Create the builder from the judge model:

~~~java
ChatClient.Builder judgeClientBuilder =
        ChatClient.builder(judgeChatModel);
~~~

`RelevancyEvaluator` accepts the builder via its constructor or its own builder. `FactCheckingEvaluator` uses a public constructor in 1.0.0 and a static builder from 1.1.x onward. Do not pass an already-built `ChatClient` when the signature requires `ChatClient.Builder`.

## 6. Example of Using EvaluationRequest in RAG

The following example assumes the retrieval pipeline has returned a list of `Document` objects and the generation model has produced a response. The context given to the evaluator must be the exact evidence the pipeline provided to the model, not a fresh retrieval query that might return different documents.

~~~java
import java.util.List;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.evaluation.RelevancyEvaluator;
import org.springframework.ai.document.Document;
import org.springframework.ai.evaluation.EvaluationRequest;
import org.springframework.ai.evaluation.EvaluationResponse;

public class RagEvaluationExample {

    public EvaluationResponse evaluate(
            ChatModel judgeChatModel,
            String question,
            List<Document> retrievedDocuments,
            String generatedAnswer) {

        var evaluator = new RelevancyEvaluator(
                ChatClient.builder(judgeChatModel));

        var request = new EvaluationRequest(
                question,
                retrievedDocuments,
                generatedAnswer
        );

        return evaluator.evaluate(request);
    }
}
~~~

Using the result:

~~~java
EvaluationResponse result = evaluate(
        judgeChatModel,
        question,
        retrievedDocuments,
        generatedAnswer
);

if (!result.isPass()) {
    throw new AssertionError(
            "RAG response failed relevance evaluation: "
                    + result.getFeedback());
}
~~~

In real tests, persist the feedback, score (if present), and metadata alongside the sample ID. Do not keep only a boolean and discard all failure reasons.

### 6.1. Fact-Checking a Claim

Example with `FactCheckingEvaluator` on 1.1.x and later:

~~~java
var evaluator = FactCheckingEvaluator.builder(
        ChatClient.builder(judgeChatModel)).build();

String evidence =
        "The service was introduced in version 1.0.0.";
String claim =
        "The service was introduced in version 2.0.0.";

var request = new EvaluationRequest(
        List.of(new Document(evidence)),
        claim
);

EvaluationResponse result = evaluator.evaluate(request);

assertThat(result.isPass()).isFalse();
~~~

With Spring AI 1.0.0, create the evaluator using the public constructor instead of the builder:

~~~java
var evaluator = new FactCheckingEvaluator(
        ChatClient.builder(judgeChatModel));
~~~

In the two-parameter constructor, the context is the list of documents and the response content is the claim to check. When you also need to pass the user's question for the rubric, use the three-parameter constructor.

### 6.2. Preserving the Exact Context Used During Generation

A common mistake is performing generation with documents retrieved at time T1, while the evaluator re-runs retrieval at T2. Two different contexts can yield two different verdicts, leaving you unsure which evidence the model actually answered against.

Capture accurately:

- The list of documents sent to the generation model;
- Required document IDs and metadata;
- Context order/version if the pipeline includes reranking or compression;
- The generated response content;
- The prompt/model/tool version of the run.

Do not simply re-query the vector store with the original question and treat that as the original context.

## 7. Customizing Prompts According to Each Line's API

### 7.1. RelevancyEvaluator with a Custom PromptTemplate

The `RelevancyEvaluator` builder allows configuring a `PromptTemplate`. The template should keep three placeholders:

- `query` — the user's question;
- `response` — the answer to evaluate;
- `context` — the supporting context.

Example:

~~~java
PromptTemplate promptTemplate = new PromptTemplate("""
    You are an evaluator for a retrieval-augmented assistant.

    Determine whether the answer addresses the user's query
    and is supported by the supplied context.

    Return only YES or NO.

    Query:
    {query}

    Answer:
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

If a placeholder is missing or renamed without updating the rendering logic, the evaluator may not receive complete data. Keep the contract placeholders and change only the rubric/wording.

### 7.2. FactCheckingEvaluator with a Custom Prompt

From the 1.0.x line, you can pass a prompt to the constructor overload published in the stable 1.0.0 Javadocs. From the 1.1.x line, the builder allows setting the prompt via `evaluationPrompt`:

~~~java
FactCheckingEvaluator evaluator = FactCheckingEvaluator
        .builder(ChatClient.builder(judgeChatModel))
        .evaluationPrompt("""
                Document: {document}
                Claim: {claim}

                Decide whether the document supports the claim.
                Return only YES or NO.
                """)
        .build();
~~~

The placeholder names `document` and `claim` reflect the fact-checking prompt contract. If you change the prompt, preserve them or inspect the implementation of the version in use to verify which variables are rendered.

### 7.3. A Prompt Change Is an Evaluator Change

Even when the Java API stays unchanged, editing the prompt can alter verdicts. Therefore, version all of the following:

- Evaluator implementation/version;
- Prompt template/version;
- Judge model and model parameters;
- Dataset version;
- Context construction/reranking version;
- Thresholds and score aggregation logic.

Do not fold a new prompt into the same baseline and conclude that the generation model improved.

## 8. Constructor and Builder Differences to Watch Out For

The two evaluators do not share the same builder history. This is a frequent cause of compile errors when upgrading from 1.0.x to 1.1.x.

| API | Spring AI 1.0.0 | Spring AI 1.1.x and Later in Verified Javadocs |
|---|---|---|
| `new RelevancyEvaluator(ChatClient.Builder)` | Present | Present |
| `RelevancyEvaluator.builder()` | Present | Present |
| `RelevancyEvaluator.Builder.chatClientBuilder(...)` | Present | Present |
| `RelevancyEvaluator.Builder.promptTemplate(...)` | Present | Present |
| `new FactCheckingEvaluator(ChatClient.Builder)` | Present | No longer a public factory; use builder |
| `new FactCheckingEvaluator(ChatClient.Builder, String)` | Present | Internally managed constructor; use builder with `evaluationPrompt` |
| `FactCheckingEvaluator.forBespokeMinicheck(...)` | Present | Present |
| `FactCheckingEvaluator.builder(ChatClient.Builder)` | Not present in verified 1.0.0 Javadocs | Present |
| `FactCheckingEvaluator.Builder.evaluationPrompt(...)` | Not present in verified 1.0.0 Javadocs | Present |

### 8.1. Code Compatible with 1.0.x

If you need to support 1.0.0 as well, use the published public constructors:

~~~java
var relevancy = new RelevancyEvaluator(
        ChatClient.builder(judgeChatModel));

var factChecking = new FactCheckingEvaluator(
        ChatClient.builder(judgeChatModel));

var factCheckingWithPrompt = new FactCheckingEvaluator(
        ChatClient.builder(judgeChatModel),
        "Document: {document}\nClaim: {claim}"
);
~~~

`RelevancyEvaluator.builder()` is also present in the 1.0.0 Javadocs:

~~~java
var relevancy = RelevancyEvaluator.builder()
        .chatClientBuilder(ChatClient.builder(judgeChatModel))
        .promptTemplate(customPrompt)
        .build();
~~~

### 8.2. Code Using the Builder for FactCheckingEvaluator from 1.1.x

When the baseline is 1.1.x, 2.0.x, or 2.1.x, you can write:

~~~java
var factChecking = FactCheckingEvaluator.builder(
            ChatClient.builder(judgeChatModel))
        .evaluationPrompt("Document: {document}\nClaim: {claim}")
        .build();
~~~

There is no single public constructor or builder for generic `FactCheckingEvaluator` that works across both 1.0.0 and 1.1.x+. If you must support both simultaneously, use version-specific factories/source sets or separate adapter modules per baseline. When using Bespoke Minicheck, the helper `forBespokeMinicheck(ChatClient.Builder)` is published in both 1.0.0 and newer Javadocs, so it can serve as a common entry point after confirming the right provider/model.

### 8.3. Helper for Bespoke Minicheck

The 1.0.0 Javadocs already publish `FactCheckingEvaluator.forBespokeMinicheck(ChatClient.Builder)`. This helper configures the evaluator for the Bespoke Minicheck model. The judge model must be properly configured for your provider/runtime; the helper does not install Ollama, download the model, or create an endpoint.

~~~java
var evaluator = FactCheckingEvaluator.forBespokeMinicheck(
        ChatClient.builder(minicheckChatModel));
~~~

Using a judge model specialized for fact checking can reduce cost or improve speed for the target task, though you still need to measure false positives/false negatives on your project's dataset.

## 9. Upgrading Between Version Lines

### 9.1. From Milestone to Stable 1.0.x

Some very early milestones used `List<Content>` in `EvaluationRequest`. The 1.0.0-M4 Javadocs show this type; subsequent milestones switched to `Document`. The stable 1.0.9 Javadocs use `List<Document>`.

If the project is on a milestone, check the exact resolved milestone. Do not infer stable signatures from M4 examples, and do not change the context type before confirming the dependency.

### 9.2. From 1.0.x to 1.1.x

- Keep the `org.springframework.ai.evaluation` package for request/response/interface types.
- Keep the `org.springframework.ai.chat.evaluation` package for evaluator implementations.
- Use `List<Document>` in `EvaluationRequest` per the stable 1.0.9/1.1.x Javadocs.
- You may switch `FactCheckingEvaluator` from constructor to builder if you want to use `evaluationPrompt` per the 1.1.x API.
- If using the `RelevancyEvaluator` builder, keep `query`, `response`, and `context` in the custom template.

You are not forced to replace every constructor with a builder if the application does not need a custom prompt. Minimal changes reduce the risk of unintended behavioral shifts.

### 9.3. From 1.1.x to 2.0.x

- Align all Spring AI artifacts via the 2.0.x BOM.
- Ensure the Spring Boot baseline matches the 2.0.x line.
- Check the 2.0 migration guide for the whole application, especially model modules, advisors, tool calling, and third-party dependencies.
- Keep evaluator imports and request/response mappings if the Javadocs for the 2.0.x release in use confirm the same contract.
- Re-run the evaluator golden set because the model provider, prompt, or context pipeline may have changed during the same upgrade wave.

The 2.0.1 Javadocs still show `Evaluator.evaluate(EvaluationRequest)` and the implementations in `org.springframework.ai.chat.evaluation`. Do not treat that as proof that every RAG/tool component or every application integration has no breaking changes.

### 9.4. From 2.0.x to 2.1.x

- Upgrade the BOM and provider starters together to the same 2.1.x line.
- Verify the Spring Boot 4.2.x baseline against the current Spring AI compatibility matrix.
- Confirm `EvaluationRequest` in the exact version's Javadocs, especially since the stable 2.1.0 guide page and Javadocs display inconsistent context types.
- Compile a minimal test constructing `EvaluationRequest` from `List<Document>`.
- Re-run the baseline and record evaluator/prompt/model versions to distinguish API migration from changes in judge behavior.

Do not use `2.1.1-SNAPSHOT` as evidence for capabilities of the stable 2.1.0 release. Snapshots are work-in-progress code; APIs can change before release.

## 10. Workflow for Verifying APIs in a Project

A guide page may be outdated, Javadocs may belong to another branch, and dependency resolution may pull an unexpected version. Verify against the dependency actually being built.

### 10.1. Checking the Dependency Tree

Maven:

~~~bash
mvn dependency:tree -Dincludes=org.springframework.ai
~~~

Gradle:

~~~bash
./gradlew dependencies --configuration runtimeClasspath
~~~

Check that all Spring AI artifacts belong to the same release line. If you see one 1.1.x module and another 2.0.x module in the same runtime, fix dependency management before debugging evaluators.

### 10.2. Checking the Compile Contract

Create a small compile test containing the imports and constructors/builders you intend to use:

~~~java
import java.util.List;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.evaluation.FactCheckingEvaluator;
import org.springframework.ai.chat.evaluation.RelevancyEvaluator;
import org.springframework.ai.document.Document;
import org.springframework.ai.evaluation.EvaluationRequest;
import org.springframework.ai.evaluation.EvaluationResponse;

class EvaluatorApiCompatibilityTest {

    void compileAgainstResolvedSpringAi(
            ChatModel judgeModel,
            String question,
            String answer) {

        List<Document> context = List.of(
                new Document("A service was introduced in version 1.0.")
        );

        EvaluationRequest request =
                new EvaluationRequest(question, context, answer);

        RelevancyEvaluator relevancy =
                new RelevancyEvaluator(ChatClient.builder(judgeModel));

        FactCheckingEvaluator factChecking =
                new FactCheckingEvaluator(ChatClient.builder(judgeModel));

        EvaluationResponse result = relevancy.evaluate(request);
        boolean passed = result.isPass();
    }
}
~~~

This is a compile-contract sample; an executable test needs a real judge provider configuration or an appropriate test double. When targeting 1.1.x and later specifically, add a compile test for the `FactCheckingEvaluator` builder.

### 10.3. Checking Javadocs for the Exact Artifact

When compile errors occur:

1. Confirm the resolved version from the dependency tree;
2. Open the Javadocs for that exact version—do not use the `current` URL if building an older version;
3. Check packages, constructors, and methods;
4. Check the generic type of `EvaluationRequest.getDataList()`;
5. Inspect the artifact source if anything in the Javadocs is unclear;
6. Compile a small sample before modifying the entire integration.

Do not rely on IDE auto-imports to guess packages. The evaluator implementation classes and core evaluation types reside in two different packages.

## 11. What the Evaluator API Supports and What It Does Not Replace

`Evaluator` is a primitive for evaluating a single request. It helps invoke a judge model under a common contract and receive a basic structured result.

| Need | Built-in Evaluator API | What the Application Must Add |
|---|---|---|
| Evaluate relevancy of a response | `RelevancyEvaluator` | Dataset, thresholds, and aggregation |
| Fact-check claims against context | `FactCheckingEvaluator` | Claim splitting, evidence selection, and review |
| Use a dedicated judge model | `ChatClient.Builder` | Provider configuration, budget, and retries |
| Customize prompts | Builder/constructor depending on version | Prompt versioning and regression baselines |
| Run a single request | `evaluate(EvaluationRequest)` | Batch runner, concurrency, rate limiting |
| Store results | `EvaluationResponse` returns data | Persistence, sample ID, trace links, history |
| Compare across versions | Not built in | Evaluation pipeline and dashboard |

The evaluator API does not itself provide a dataset registry, orchestration, batch scheduling, metrics aggregation, trace correlation, or a comprehensive rubric for RAG/tool calling. Those are layers to build in the application's evaluation pipeline.

### 11.1. Do Not Treat Judge Verdicts as Ground Truth

Both `RelevancyEvaluator` and `FactCheckingEvaluator` rely on a model to make judgments. Results can change with the judge model, prompt, temperature, context, provider, or model revision.

For critical criteria, you should:

- Combine deterministic assertions with judge scores;
- Use a human-labeled sample set for calibration;
- Track false passes and false fails;
- Persist model/prompt/dataset versions;
- Set thresholds and `INCONCLUSIVE` handling rules in the application layer;
- Never let a judge certify a business effect that the audit ledger has not confirmed.

## 12. Preserving Comparability When Upgrading Evaluators

A project may compile cleanly after an upgrade while evaluator scores shift. That alone does not prove the generation model became better or worse.

Factors that can shift verdicts:

- Judge model/provider or model revision;
- Temperature, max output tokens, retries, and timeouts;
- Default prompt or custom prompt;
- Context type, document ordering, metadata, and truncation;
- Dataset samples, expected labels, or claim-splitting logic;
- Spring AI evaluator implementation;
- Provider response parsing or judge output formatting.

### 12.1. Storing Metadata for Every Evaluation Run

An evaluation record should contain at minimum:

| Metadata | Purpose |
|---|---|
| `sampleId` and `datasetVersion` | Identifies the test case and data snapshot |
| `springAiVersion` | Library version executing the evaluator |
| `evaluatorType` and `evaluatorVersion` | Distinguishes evaluators and custom adapters |
| `promptVersion` | Identifies the rubric/prompt |
| `judgeModel` and `judgeModelRevision` | Identifies the scoring model |
| `judgeParameters` | Temperature, token cap, seed if supported by the provider |
| `contextVersion`/`retrievalVersion` | Identifies the evidence sent to the judge |
| `generationModel` and `promptVersion` | Identifies the system that produced the response |
| `pass`, `score`, `feedback` | Evaluator output |
| `latency`, `tokenUsage`, `cost` | Measures evaluator operation |
| `traceId`/`evaluationRunId` | Traces the run |

You do not need to cram all metadata into metric tags. Store details in the evaluation result store; metrics should only use low-cardinality dimensions.

### 12.2. Running the Same Golden Set Before and After Upgrading

Recommended workflow:

1. Lock the dataset version and keep the samples unchanged;
2. Record prompts/models/configs of both generation and judge;
3. Run evaluators on the baseline version;
4. Upgrade Spring AI and re-run the same fixtures;
5. Compare pass rate, score distribution, feedback categories, latency, and tokens/cost;
6. Classify changes caused by API, prompt, judge model, context, or generation model;
7. Review samples that flipped from PASS to FAIL and vice versa;
8. Update the baseline only after the reasons are understood and approved by the owning team.

If you want to isolate the impact of the Spring AI version, keep the judge model, prompt, context, and dataset fixed. If a provider/model was replaced at the same time, explicitly record that as a separate variable in the experiment.

### 12.3. Do Not Compare Scores Across Different Scales

`EvaluationResponse.getScore()` does not guarantee every evaluator or custom evaluator uses the same scale. Before aggregating scores across versions, define:

- Score range;
- Mapping from raw judge response to score;
- Pass/fail threshold;
- Handling of invalid outputs;
- Handling of timeouts/retries;
- Rules for verdicts with insufficient evidence.

For default evaluators returning binary verdicts, pass rate and a confusion matrix on a labeled set are usually easier to interpret than inventing an undefined composite score.

## 13. API Selection Guide by Scenario

| Project Scenario | Recommended API | Compatibility Notes |
|---|---|---|
| Simple RAG integration test | `RelevancyEvaluator(ChatClient.Builder)` | Constructor present in all verified lines |
| RAG needing a custom rubric | `RelevancyEvaluator.builder()` | Builder and `promptTemplate` present in Javadocs 1.0.0+ |
| Fact check on Spring AI 1.0.0 | `new FactCheckingEvaluator(ChatClient.Builder)` | Public constructor in 1.0.0 Javadocs |
| Custom-prompt fact check on 1.0.0 | `new FactCheckingEvaluator(ChatClient.Builder, String)` | Public overload published in 1.0.0 Javadocs |
| Fact check on 1.1.x/2.x | `FactCheckingEvaluator.builder(ChatClient.Builder)` | Configure prompt via `evaluationPrompt` |
| Using Bespoke Minicheck | `FactCheckingEvaluator.forBespokeMinicheck(...)` | Helper present in 1.0.0 Javadocs and newer checked lines |
| Custom business criteria | Custom `Evaluator` or evaluator wrapper | Define your own rubric, persistence, and verdict |
| Tool sequence/trace evaluation | Application deterministic evaluator + trace evidence | Built-in evaluators do not score tool sequences |

### 13.1. When Should You Write a Custom Evaluator?

Write a custom evaluator when the criterion is neither relevancy nor grounded fact checking, for example:

- One tool must be called before another tool;
- A write tool may only be called when preconditions are met;
- The final answer must cite exact document IDs;
- The agent must not claim a side effect before the ledger confirms it;
- A response must conform to a specific JSON schema or business policy.

Keep deterministic checks for conditions verifiable in code. Use a judge model for semantic aspects hard to express as rules. Do not delegate side-effect authorization to an evaluator that only returns YES/NO.

## 14. Post-Upgrade Compatibility and Quality Tests

| Test | Scenario | Expected Outcome |
|---|---|---|
| **TC01 — Package contract** | Compile imports for Evaluator, request/response, and both evaluators | No package drift outside the selected version |
| **TC02 — 1.0 Relevancy constructor** | Create `RelevancyEvaluator(ChatClient.Builder)` | Compiles on 1.0.0 |
| **TC03 — 1.0 Relevancy builder** | Use builder, chatClientBuilder, promptTemplate | Compiles on 1.0.0 |
| **TC04 — 1.0 FactChecking constructor** | Create evaluator via public constructor | Compiles on 1.0.0 |
| **TC05 — 1.0 FactChecking prompt** | Use constructor with evaluationPrompt | Compiles on 1.0.0 |
| **TC06 — 1.1 FactChecking builder** | Use builder(...).evaluationPrompt(...).build() | Compiles on 1.1.x |
| **TC07 — 2.x package contract** | Compile evaluator imports on 2.0.x/2.1.x | Packages and methods match the exact version's Javadocs |
| **TC08 — Context generic** | Construct request from `List<Document>` | Compiles against resolved stable API |
| **TC09 — Milestone compatibility** | Build with M4 artifact using `List<Content>` | Do not mix milestone signatures into stable |
| **TC10 — Judge model isolation** | Use a separate judge model | Requests are routed to the intended model |
| **TC11 — Relevance positive** | Response fits the context | PASS under rubric |
| **TC12 — Relevance negative** | Off-topic response | FAIL under rubric |
| **TC13 — Fact check positive** | Claim supported by evidence | PASS |
| **TC14 — Fact check negative** | Claim contradicts evidence | FAIL |
| **TC15 — Missing evidence** | Claim lacks supporting context | Do not conclude supported |
| **TC16 — Prompt placeholders** | Missing query/response/context or document/claim | Test catches misconfiguration |
| **TC17 — Judge invalid output** | Model returns content outside YES/NO or expected format | Record error/unknown per policy |
| **TC18 — Timeout/retry** | Judge provider timeout | Retry/terminal outcome clearly recorded |
| **TC19 — Dataset repeatability** | Run the same sample multiple times | Variance is measured and recorded |
| **TC20 — Context identity** | Evaluator receives the exact context used by generation | No unintended re-retrieval |
| **TC21 — Prompt version drift** | Change evaluator prompt | New baseline gets its own version |
| **TC22 — Model revision drift** | Judge model changes revision | Results separated by cohort |
| **TC23 — Dependency alignment** | BOM resolves mixed Spring AI versions | CI detects line-mismatched artifacts |
| **TC24 — Regression report** | Compare baseline and candidate | Sample-level diff and aggregate metrics produced |

### 14.1. Assertions Needed in CI

- Compile tests for the target API version;
- Dependency tree check ensuring no mixed Spring AI release lines;
- Positive and negative fixtures for each evaluator;
- Prompt placeholder validation;
- Recording evaluator/model/prompt/dataset versions;
- Verification that context is passed intact per contract;
- Logging latency, usage, and judge errors;
- Never treating infrastructure errors or judge timeouts as a PASS verdict;
- Exporting per-sample diffs for reviewers to inspect verdict flips.

## 15. Evaluator Upgrade Workflow in CI/CD

1. **Lock the baseline:** record Spring AI BOM, Spring Boot, Java, provider starter, and judge model.
2. **Check the release line:** identify the stable version compatible with the current Spring Boot baseline.
3. **Read the exact version's Javadocs:** verify packages, constructors, builders, and generic types.
4. **Update dependencies together:** use the BOM; do not pin individual modules separately.
5. **Make minimal API edits:** change constructors/builders or context types only when the compiler requires it.
6. **Run compile-contract tests:** catch package/signature mismatches early.
7. **Run the golden evaluation set:** use the locked dataset and prompt version.
8. **Compare results:** pass rate, false pass/fail, feedback, latency, token usage, and cost.
9. **Check traces:** confirm evaluator calls have the required trace/spans and correlation IDs.
10. **Review regressions:** inspect samples whose verdicts flipped and identify the root cause.
11. **Update the baseline:** only after changes are understood and accepted.
12. **Release:** document the version matrix and rollback instructions if judge behavior degrades.

### Pre-Merge Upgrade Checklist

- [ ] Spring AI artifacts use the same BOM/version line.
- [ ] Spring Boot is compatible with the selected Spring AI line.
- [ ] Evaluator and core evaluation imports use the right packages.
- [ ] `FactCheckingEvaluator` uses the constructor or builder appropriate for the version.
- [ ] `EvaluationRequest` uses the context type matching the Javadocs of the resolved artifact.
- [ ] No milestone/snapshot APIs are used in stable source code.
- [ ] Judge model and generation model are clearly separated/identified.
- [ ] Prompt placeholders are validated.
- [ ] Golden dataset is kept unchanged during comparison.
- [ ] Evaluator/model/prompt/dataset versions are recorded.
- [ ] CI includes positive/negative tests and compile-contract tests.
- [ ] Regression report includes sample-level verdict diffs.

## 16. Practice Exercises

### Exercise 1 — Choosing the Right Constructor for the Version

The project is on Spring AI 1.0.0. You need to create a `FactCheckingEvaluator` with a custom prompt. Which API should you use? Why is the builder from the 1.1.x examples not suitable?

### Exercise 2 — Upgrading to 1.1.x

After upgrading, code calling `new FactCheckingEvaluator(ChatClient.Builder)` fails to compile. Which API should you switch to? What are the placeholders in the prompt?

### Exercise 3 — Context Type

A 1.0.0-M4 milestone example uses `List<Content>`, whereas the stable 1.0.9 Javadocs use `List<Document>`. The project resolves 1.0.9. Which type do you choose and where do you verify it?

### Exercise 4 — Distinguishing Relevancy and Fact Checking

A response stays on topic but states an incorrect number compared to the document. Which evaluator should be used to check the false claim? Why is a relevancy pass insufficient?

### Exercise 5 — Dedicated Judge Model

The generation model is a large model; the judge model is a smaller model. Which object should be passed to the evaluator? Why does the API accept `ChatClient.Builder`?

### Exercise 6 — Results Changed After Upgrading

After upgrading Spring AI, the pass rate rose from 82% to 91%. List the variables to inspect before concluding that generation quality improved.

### Exercise 7 — Snapshot vs. Stable

A 2.1-SNAPSHOT guide snippet uses `Document`, while the stable 2.1.0 testing page shows `Content`. How do you handle this discrepancy before merging?

### Exercise 8 — Closed-Book Fact Checking

You want to ask the evaluator "What is the capital of a country?" without providing any context. Is `FactCheckingEvaluator` appropriate? Describe how to choose an evaluation method.

### Exercise 9 — Tool Workflow

You need to verify that the agent calls `lookup_order` before `create_ticket`. Should you use `RelevancyEvaluator` to score tool ordering? Propose an appropriate check layer.

### Exercise 10 — Compatibility Matrix

An internal library must support both Spring AI 1.0.x and 2.1.x. Explain how to organize adapters/factories so that the new `FactCheckingEvaluator` builder is not called on a 1.0.x runtime.

### Suggested Answers

1. Use the public constructor `new FactCheckingEvaluator(ChatClient.Builder, String)` published in the 1.0.0 Javadocs. The `FactCheckingEvaluator` builder is not present in the verified 1.0.0 API.
2. Use `FactCheckingEvaluator.builder(ChatClient.Builder).evaluationPrompt(...).build()`. Keep `document` and `claim` in the prompt.
3. Use `List<Document>` because the resolved dependency is stable 1.0.9; check the 1.0.x Javadocs and run a compile test.
4. Use `FactCheckingEvaluator` to verify the claim against evidence. `RelevancyEvaluator` only checks whether the response fits the query and context overall.
5. Create a `ChatClient.Builder` from the judge `ChatModel` via `ChatClient.builder(judgeChatModel)`, then pass the builder to the evaluator.
6. Check judge model/revision, prompt, temperature, dataset, context, retrieval/reranking, evaluator implementation, and provider parsing.
7. Check the Javadocs for the exact artifact/version and run a compile test. Do not use a snapshot as a contract for stable; if reference prose does not match Javadocs, document the discrepancy and use the resolved binary signature.
8. Not appropriate because `FactCheckingEvaluator` performs grounded fact checking, which requires a document/context. Use a closed-book benchmark with an answer key or an evaluator suited for knowledge rubrics.
9. Use a deterministic action/trace evaluator linking proposal, dispatch, and callback via IDs; `RelevancyEvaluator` does not evaluate execution order.
10. Create adapter modules per version line or build profiles/source sets. The 1.0 factory uses the constructor; the 1.1+/2.x factory uses the builder. Expose only a stable internal interface to shared code.





## References

- [Spring AI — Evaluation Testing](https://docs.spring.io/spring-ai/reference/api/testing.html): `Evaluator` contract, `RelevancyEvaluator`, `FactCheckingEvaluator`, and RAG examples.
- [Spring AI 1.0.0 — Evaluator Javadocs](https://docs.spring.io/spring-ai/docs/1.0.0/api/org/springframework/ai/evaluation/Evaluator.html): interface and `evaluate` method.
- [Spring AI 1.0.0 — RelevancyEvaluator Javadocs](https://docs.spring.io/spring-ai/docs/1.0.0/api/org/springframework/ai/chat/evaluation/RelevancyEvaluator.html): constructor, builder, and `evaluate`.
- [Spring AI 1.0.0 — FactCheckingEvaluator Javadocs](https://docs.spring.io/spring-ai/docs/1.0.0/api/org/springframework/ai/chat/evaluation/FactCheckingEvaluator.html): constructor, custom prompt overload, and Minicheck helper.
- [Spring AI 1.0.0-M4 — EvaluationRequest Javadocs](https://docs.spring.io/spring-ai/docs/1.0.0-M4/api/org/springframework/ai/evaluation/EvaluationRequest.html): `Content` type in early milestone.
- [Spring AI 1.0.x — API Index](https://docs.spring.io/spring-ai/docs/1.0.x/api/index-all.html): stable 1.0.x Javadocs, including `EvaluationRequest` with `Document`.
- [Spring AI 1.1.0 — FactCheckingEvaluator.Builder](https://docs.spring.io/spring-ai/docs/1.1.0/api/org/springframework/ai/chat/evaluation/FactCheckingEvaluator.Builder.html): builder and `evaluationPrompt`.
- [Spring AI 1.1.x — RelevancyEvaluator.Builder](https://docs.spring.io/spring-ai/docs/1.1.x/api/org/springframework/ai/chat/evaluation/RelevancyEvaluator.Builder.html): configuring `ChatClient` and `PromptTemplate`.
- [Spring AI 2.0.1 — RelevancyEvaluator Javadocs](https://docs.spring.io/spring-ai/docs/2.0.1/api/org/springframework/ai/chat/evaluation/RelevancyEvaluator.html): evaluator API on the 2.0.x line.
- [Spring AI 2.0.1 — EvaluationRequest Javadocs](https://docs.spring.io/spring-ai/docs/2.0.1/api/org/springframework/ai/evaluation/EvaluationRequest.html): `Document` context type and constructors.
- [Spring AI stable — RelevancyEvaluator Javadocs](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/chat/evaluation/RelevancyEvaluator.html): API of the current stable release.
- [Spring AI stable — FactCheckingEvaluator Javadocs](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/chat/evaluation/FactCheckingEvaluator.html): builder, Minicheck helper, and `evaluate` of the current stable release.
- [Spring AI stable — EvaluationRequest Javadocs](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/evaluation/EvaluationRequest.html): constructors and context type in the stable API reference.
- [Spring AI 2.1.x — Evaluators Reference](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/evaluation/evaluators.html): evaluator documentation for the in-development 2.1 branch; use for snapshot reference only.
- [Spring AI Releases](https://github.com/spring-projects/spring-ai/releases): release status and release notes.
- [Spring AI Repository](https://github.com/spring-projects/spring-ai): Spring Boot compatibility matrix across Spring AI branches.

**Conclusion:** The evaluator API exists across the verified Spring AI 1.x and 2.x lines, but how `FactCheckingEvaluator` is instantiated changed noticeably between 1.0.x and 1.1.x+. `RelevancyEvaluator` has had both a constructor and a builder since 1.0.0; `FactCheckingEvaluator` used a public constructor in 1.0.0 before moving to a builder in newer lines. When upgrading, align versions via the BOM, read the Javadocs for the exact artifact, verify the `Document`/`Content` type with the compiler, and re-run your golden dataset with versioned judge/prompt/context metadata. Doing so lets you separate API errors from evaluation quality shifts and preserve comparability across versions.
