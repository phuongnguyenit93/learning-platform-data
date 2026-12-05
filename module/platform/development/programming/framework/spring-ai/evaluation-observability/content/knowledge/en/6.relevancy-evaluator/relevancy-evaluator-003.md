# RelevancyEvaluator: Initializing the Evaluator with the Right ChatClient.Builder

## 1. Context and Objectives

In a Spring AI application with Retrieval-Augmented Generation (RAG), an answer is generated from the **user question** and **retrieved documents**. To evaluate whether the answer is relevant to these two components, Spring AI provides `RelevancyEvaluator`, an implementation of `Evaluator`. This component uses a language model acting as a **judge** to produce a pass or fail verdict.

An implementation detail that is easy to overlook is: **which `ChatClient.Builder` should you pass to `RelevancyEvaluator`?** If the builder points to the wrong model, or carries RAG advisors, chat memory, tools, or the assistant's system prompt, the judging process can incur extra cost, suffer from interference, or return outputs in the wrong format.

In the `SPRING_AI_EVALUATION_OBSERVABILITY` module, choosing the builder for the evaluator directly ties into **dataset-driven evaluation** and tracking **quality, traces, metrics, cost, and latency** across changes to prompts, models, and pipelines. This lesson focuses on **initializing and configuring the evaluator**; it also explains how to use that evaluator in a RAG test.

After this lesson, you will:

1. Distinguish `ChatModel`, `ChatClient`, and `ChatClient.Builder` when creating an evaluator.
2. Initialize `RelevancyEvaluator` using the two approaches supported by the API.
3. Choose an appropriate model and builder configuration for the evaluation task.
4. Isolate the evaluator from the answering application's advisors, tools, and defaults.
5. Know how to wire the evaluator into Spring Boot, test it, and observe the results.

## 2. Distinguishing ChatModel, ChatClient, and ChatClient.Builder

All three components are involved in calling a model, but they have different responsibilities:

| Component | Responsibility | Example |
| --- | --- | --- |
| `ChatModel` | The chat model API (OpenAI, Ollama, or another provider) that processes content generation requests | Answering model or dedicated judge model |
| `ChatClient.Builder` | Configuration used to create a `ChatClient`: model, options, prompt defaults, advisors, tools, and related settings | `ChatClient.builder(judgeModel)` |
| `ChatClient` | The built client used to execute chat calls | `builder.build().prompt().user(...).call().content()` |
| `RelevancyEvaluator` | Builds the evaluation prompt from test data, uses `ChatClient.Builder` to call the judge, and interprets the verdict | `new RelevancyEvaluator(judgeBuilder)` |

A RAG flow typically involves **two model roles**:

~~~mermaid
flowchart LR
    Q["Question"] --> RET["Retriever"]
    RET --> DOC["Retrieved documents"]
    Q --> GEN["Answer ChatClient"]
    DOC --> GEN
    GEN --> ANS["Answer"]
    Q --> REQ["EvaluationRequest"]
    DOC --> REQ
    ANS --> REQ
    REQ --> EVAL["RelevancyEvaluator"]
    B["Judge ChatClient.Builder"] --> EVAL
    EVAL --> J["Judge ChatModel"]
    J --> RESULT["EvaluationResponse"]
~~~

The answering model (*answer model*) and the judging model (*judge model*) **can be the same model or different ones**. For test suites that compare prompt/model versions, an independently controlled judge model makes measurements more consistent. Using one model for both roles is still valid in learning examples or budget-constrained setups, but it can introduce shared bias and make analysis harder when the model changes.

Key technical point: the constructor takes a **`ChatClient.Builder`**, not an already-built `ChatClient` and not a `ChatModel` directly.

## 3. Approach 1: Direct Initialization via Constructor

This is the most concise approach when you already have the judge's `ChatModel`:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.evaluation.RelevancyEvaluator;
import org.springframework.ai.chat.model.ChatModel;

// judgeModel has been configured previously.
ChatClient.Builder judgeBuilder = ChatClient.builder(judgeModel);

RelevancyEvaluator evaluator = new RelevancyEvaluator(judgeBuilder);
~~~

This can be written more concisely:

~~~java
RelevancyEvaluator evaluator =
        new RelevancyEvaluator(ChatClient.builder(judgeModel));
~~~

Both use `RelevancyEvaluator`'s default evaluation prompt. You do not need to create a `ChatClient` yourself by calling `build()` before passing it to the constructor.

### Why Not Pass a Built ChatClient?

The following snippet has the wrong parameter type:

~~~java
// INCORRECT: the constructor requires ChatClient.Builder.
ChatClient judgeClient = ChatClient.builder(judgeModel).build();
RelevancyEvaluator evaluator = new RelevancyEvaluator(judgeClient);
~~~

The correct way:

~~~java
ChatClient.Builder judgeBuilder = ChatClient.builder(judgeModel);
RelevancyEvaluator evaluator = new RelevancyEvaluator(judgeBuilder);
~~~

In the Spring AI 2.1.x implementation, on every `evaluate(...)` call, the evaluator extracts the fields from `EvaluationRequest`, renders the prompt, and makes a call equivalent to:

~~~java
String judgeOutput = chatClientBuilder
        .build()
        .prompt()
        .user(evaluationPrompt)
        .call()
        .content();
~~~

This explains why the evaluator must receive a **builder** and why that builder determines the model and default settings used for **the evaluation call**. This describes the current implementation's mechanism; if you upgrade Spring AI, verify the behavior against the source/API of your running version.

## 4. Approach 2: Using RelevancyEvaluator.builder()

When you need an extensible configuration—especially to **customize the evaluator's `PromptTemplate`**—use `RelevancyEvaluator`'s own builder:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.evaluation.RelevancyEvaluator;

RelevancyEvaluator evaluator = RelevancyEvaluator.builder()
        .chatClientBuilder(ChatClient.builder(judgeModel))
        .build();
~~~

This is equivalent in purpose to the direct constructor when no extra template is set.

If you need to change the judging criteria:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.evaluation.RelevancyEvaluator;
import org.springframework.ai.chat.prompt.PromptTemplate;

PromptTemplate judgePrompt = new PromptTemplate("""
    You are a judge evaluating the relevancy of a RAG answer.

    Question: {query}
    Answer: {response}
    Supporting context: {context}

    Reply YES if the answer properly addresses the question
    and aligns with the context. Otherwise reply NO.

    Output exactly one word: YES or NO.
    """);

RelevancyEvaluator evaluator = RelevancyEvaluator.builder()
        .chatClientBuilder(ChatClient.builder(judgeModel))
        .promptTemplate(judgePrompt)
        .build();
~~~

The three placeholders **`{query}`**, **`{response}`**, and **`{context}`** must be present in a custom template. `RelevancyEvaluator` uses them to insert the question, response, and supporting data. If any placeholder is missing, rendering may omit required data or fail depending on the template renderer and library version.

There are **two different builders** in this example:

- `ChatClient.builder(judgeModel)` creates the builder for the client calling the **judge model**.
- `RelevancyEvaluator.builder()` creates the builder for **the evaluator**, providing `chatClientBuilder(...)` and `promptTemplate(...)` methods.

Do not confuse `ChatClient.Builder` with `RelevancyEvaluator.Builder`, and do not use `ChatClient.Builder.defaultSystem(...)` as a full replacement for `RelevancyEvaluator.Builder.promptTemplate(...)`. Those two mechanisms affect different layers of the prompt.

## 5. What Makes a ChatClient.Builder "Appropriate"?

An appropriate builder must deliver reliable verdicts on **evaluation data** with acceptable cost and latency, while never accidentally carrying the assistant's question-answering logic into the judging call.

| Criterion | Desired for Judge | Problem When Misconfigured |
| --- | --- | --- |
| Model | A model capable of reading and understanding the test set's documents/language | Judge misunderstands context and produces wrong labels |
| Prompt intent | Only judge question + response + supporting sources | Judge continues answering the question instead of judging |
| Output format | Strictly `YES` or `NO` per the rubric | Judge outputs explanations or JSON, interpreted as fail |
| Advisors | Keep only advisors genuinely needed for evaluation | Memory/RAG alters the data being judged |
| Tools | Do not auto-enable business tools unless needed | Judge fetches new sources, adds cost, and skews measurement |
| User/system defaults | Do not conflict with the judge prompt | Chatbot's system prompt imposes an answering persona |
| Stability | Pin model, settings, and rubric when comparing runs | Pass rate fluctuates due to changes in the measurement instrument |
| Operations | Control tokens, timeouts, quotas, and tracing | Tests run slowly, hit rate limits, or exceed budget |

### 5.1. Use a Dedicated Builder for the Judge

Suppose the user-facing application has an `answerClient` wired with RAG and tools. Create **an independent builder** for judging:

~~~java
ChatClient answerClient = ChatClient.builder(answerModel)
        // RAG advisors or tools may be attached to the answering client.
        .build();

RelevancyEvaluator relevancyEvaluator =
        new RelevancyEvaluator(ChatClient.builder(judgeModel));
~~~

When you have a dedicated `ChatModel` for the judge, this makes the model source explicit. It does not automatically preserve all observability configurations or customizers that Spring Boot provides to the auto-configured `ChatClient.Builder`; that issue is addressed in the Spring Boot section below.

**Avoid** this pattern if `sharedBuilder` already carries RAG advisors, conversation memory, or default tools meant for the chatbot:

~~~java
// Prone to interference if sharedBuilder holds the answering assistant's configuration.
RelevancyEvaluator evaluator = new RelevancyEvaluator(sharedBuilder);
~~~

A RAG advisor on the judge can fetch extra documents based on **the entire evaluation prompt**; a memory advisor can inject conversation history that does not belong to the case; default tools can trigger extra calls outside the test design. Results then become difficult to compare and trace.

### 5.2. Dedicated Judge Model or Reusing the Answer Model?

**Sharing one model** fits demos, proofs of concept, or environments with a single provider. You can pass `ChatClient.builder(chatModel)` to both the answering client and the evaluator. This is simple, but both the judge and the answer may be affected simultaneously when model configuration changes.

**Using a separate model** is usually better when running regression suites, comparing multiple answer-model versions, or needing a stable benchmark:

~~~text
answerModelVersion = model-A-v2
judgeModelVersion  = judge-B-v1
judgePromptVersion = relevancy-rubric-v3
datasetVersion     = rag-eval-set-v5
~~~

To conclude that "changing the prompt increased the pass rate," keep **the judge model, rubric, and dataset fixed**. If you swap the judge model at the same time, scores may rise or fall purely because the ruler changed. Whenever changing the judge, calibrate against a human-labeled sample set.

### 5.3. Reducing Verdict Variance

For `YES`/`NO` judging, you generally want the model to be less creative and keep responses short. You can choose a low temperature (if supported by the provider/model), set an appropriate output token limit, write a clear system/rubric prompt, and require a single-word output.

However:

- How temperature, token limits, and seeds are configured depends on the Spring AI version and provider. Some models do not support all options, especially reasoning models with their own constraints.
- Temperature 0 **does not guarantee** fully deterministic results.
- Setting the token limit too low can truncate the verdict or produce an empty response.
- Do not change default options while a regression suite is in progress.

With `ChatClient.Builder`, default options are configured via `defaultOptions(...)`. Use `ChatOptions` or provider-specific options according to your Spring AI version's API, and keep them fixed across the entire evaluation run.

## 6. Initializing the Evaluator in Spring Boot

There are two common implementation patterns; the choice depends on the number of models and observability requirements.

### 6.1. Application with a Single ChatModel

Spring Boot with Spring AI can auto-configure a **prototype**-scoped `ChatClient.Builder`, allowing you to inject the builder into a constructor or `@Bean`.

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.evaluation.RelevancyEvaluator;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class SimpleEvaluationConfig {

    @Bean
    RelevancyEvaluator relevancyEvaluator(ChatClient.Builder chatClientBuilder) {
        return new RelevancyEvaluator(chatClientBuilder);
    }
}
~~~

Usage:

~~~java
import org.springframework.ai.chat.evaluation.RelevancyEvaluator;
import org.springframework.ai.evaluation.EvaluationRequest;
import org.springframework.ai.evaluation.EvaluationResponse;
import org.springframework.stereotype.Service;

@Service
public class AnswerQualityService {

    private final RelevancyEvaluator evaluator;

    public AnswerQualityService(RelevancyEvaluator evaluator) {
        this.evaluator = evaluator;
    }

    public EvaluationResponse evaluate(EvaluationRequest request) {
        return evaluator.evaluate(request);
    }
}
~~~

This approach is beneficial when the auto-configured `ChatClient.Builder` already has the needed customizers and observability wired in. However, you must verify that **the defaults configured on the builder** are suitable for a judge. If the project registers global default advisors or tools, separate out a builder for the evaluator instead of reusing that configuration as-is.

### 6.2. Application with Separate Answer and Judge Models

If you have configured a dedicated `ChatModel` bean named `judgeChatModel` for judging, you can inject it explicitly:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.evaluation.RelevancyEvaluator;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class JudgeEvaluationConfig {

    @Bean
    RelevancyEvaluator relevancyEvaluator(
            @Qualifier("judgeChatModel") ChatModel judgeModel) {

        ChatClient.Builder judgeBuilder = ChatClient.builder(judgeModel);
        return new RelevancyEvaluator(judgeBuilder);
    }
}
~~~

The example above **assumes the `judgeChatModel` bean already exists**. If it is not registered, the application will fail to start. `@Qualifier` disambiguates the selection when multiple `ChatModel` beans exist.

Note on **observability**: according to Spring AI documentation for multi-model setups, calling `ChatClient.builder(chatModel)` directly may bypass some customizers and observability infrastructure used by Spring Boot's auto-configured builder. When you need to preserve tracing and customizers for the judge client, apply the `ChatClientBuilderConfigurer` mechanism provided by Spring AI for your version. Verify the actual configuration rather than assuming a manually created builder automatically emits full traces.

With multiple `ChatModel` beans, Spring Boot can also encounter **ambiguity** errors when selecting a default bean. Configure qualifiers/`@Primary` and corresponding builders cleanly according to your application architecture; do not pick a model arbitrarily just to silence an injection error.

### 6.3. Managing Builder Lifecycle

Creating `RelevancyEvaluator` once and reusing it across evaluation turns is usually sensible. There is no need to instantiate a new evaluator per case if the model and rubric do not change. However, **do not continue mutating a `ChatClient.Builder` shared** with other code after passing it to the evaluator; because the implementation may call `build()` on the builder at evaluation time, later mutations can affect test runs.

An easy-to-control convention:

- Create the judge builder at configuration time.
- Attach only the shared, necessary options right there.
- Pass the builder into the evaluator.
- Consume the evaluator via dependency injection.
- Change judge settings through explicit configuration/versioning rather than mutating the builder at runtime.

## 7. Verifying the Evaluator Works After Initialization

Successful initialization only confirms the object exists. You need to run an evaluation request to verify the judge is configured properly.

Example in an integration class with an injected `RelevancyEvaluator`:

~~~java
import java.util.List;

import org.springframework.ai.chat.evaluation.RelevancyEvaluator;
import org.springframework.ai.document.Document;
import org.springframework.ai.evaluation.EvaluationRequest;
import org.springframework.ai.evaluation.EvaluationResponse;

public class RelevancyExample {

    private final RelevancyEvaluator evaluator;

    public RelevancyExample(RelevancyEvaluator evaluator) {
        this.evaluator = evaluator;
    }

    public boolean check() {
        String question = "How long can online orders be returned or exchanged?";

        List<Document> context = List.of(new Document(
                "Policy: online orders may request a return or exchange " +
                "within 14 days from the delivery date."));

        String answer = "The return request window is 14 days from delivery.";

        EvaluationRequest request =
                new EvaluationRequest(question, context, answer);

        EvaluationResponse result = evaluator.evaluate(request);

        return result.isPass();
    }
}
~~~

This case is **expected to pass**, because the answer accurately states the information supplied by the context. Still, `isPass()` is the verdict of **the live judge model**, so its exact value cannot be asserted before calling the real model.

In Spring AI 2.1.x, `RelevancyEvaluator` interprets the judge's answer by trimming leading/trailing whitespace and comparing case-insensitively to `YES`:

| Judge Text Output | Expected Result in the Described Implementation |
| --- | --- |
| `YES` | `isPass() = true`, `getScore() = 1.0` |
| ` yes ` | `isPass() = true`, `getScore() = 1.0` |
| `NO` | `isPass() = false`, `getScore() = 0.0` |
| `YES, because the answer is relevant.` | `isPass() = false` due to extra text |
| `{"answer":"YES"}` | `isPass() = false` because output is JSON |
| Empty string / invalid response | Fails under the comparison logic above |

This score is **binary**, not a "100% correct answer" probability. That makes a rubric requiring a single-word output essential.

Connection errors, quota exhaustion, timeouts, authentication failures, or client exceptions are **different from a valid `NO` verdict**. In a test runner, record those failures under a separate **evaluation error** status so they do not distort the pass rate.

## 8. Minimal Spring Boot Integration Test Example

Assume the application already provides a `RelevancyEvaluator` bean from the `@Configuration` above, along with test dependencies and access to the judge model:

~~~java
import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.evaluation.RelevancyEvaluator;
import org.springframework.ai.document.Document;
import org.springframework.ai.evaluation.EvaluationRequest;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

import static org.assertj.core.api.Assertions.assertThat;

@SpringBootTest
class RelevancyEvaluatorIntegrationTest {

    @Autowired
    private RelevancyEvaluator relevancyEvaluator;

    @Test
    void relevantAnswerShouldPass() {
        EvaluationRequest request = new EvaluationRequest(
            "How many days is the return policy for online orders?",
            List.of(new Document(
                "Buyers may request a return or exchange for online orders " +
                "within 14 days from the time of delivery.")),
            "Online orders have a 14-day return request window."
        );

        var evaluation = relevancyEvaluator.evaluate(request);

        assertThat(evaluation.isPass()).isTrue();
    }
}
~~~

This test depends on an external judge model, so it may **not be 100% deterministic**, and incurs cost and latency. Nor does it prove the entire retrieval pipeline or real-world facts are correct; it only tests the evaluator with a single case's triple.

When bringing the evaluator into real RAG tests, replace `List.of(new Document(...))` with **the actual documents passed to the generator** (for example, context taken from `RetrievalAugmentationAdvisor` metadata) and replace `responseContent` with **the final answer from that RAG turn**. Do not retrieve documents a second time just to feed the judge, as that can diverge from the sources actually used.

## 9. Prompt Customization: Keeping the Rubric Inside RelevancyEvaluator

Even a well-configured `ChatClient.Builder` is not enough if the evaluation prompt does not reflect business goals. Spring AI supports setting a custom rubric via `RelevancyEvaluator.Builder.promptTemplate(...)`.

For example, an internal policy assistant must directly answer the question and not contradict the source text:

~~~java
PromptTemplate rubric = new PromptTemplate("""
    You are evaluating the relevancy of a RAG answer.

    USER QUESTION:
    {query}

    ANSWER:
    {response}

    REFERENCE CONTEXT:
    {context}

    Reply YES when the answer directly addresses the question,
    matches the reference information, and does not contradict the source.
    Otherwise, reply NO.

    You must reply with only YES or NO, with no other characters.
    """);

RelevancyEvaluator evaluator = RelevancyEvaluator.builder()
        .chatClientBuilder(ChatClient.builder(judgeModel))
        .promptTemplate(rubric)
        .build();
~~~

The snippet above assumes `PromptTemplate`, `RelevancyEvaluator`, and `ChatClient` are imported, and `judgeModel` exists in the runtime context.

**Distinguishing three configuration mechanisms**:

| Configuration | Effect |
| --- | --- |
| `ChatClient.Builder.defaultSystem(...)` | Adds default system instructions for calls made by the built client |
| `ChatClient.Builder.defaultAdvisors(...)` | Applies advisors to the client's calls |
| `RelevancyEvaluator.Builder.promptTemplate(...)` | Defines **the judging prompt content** using the three placeholders `{query}`, `{response}`, `{context}` |

If you already have a dedicated rubric, do not attach a default system prompt such as "You are a sales assistant, advise on products" to the judge builder. It can cause the model to answer the question instead of merely evaluating it.

If evaluation requirements expand to "prove every claim is supported by the source," consider combining with `FactCheckingEvaluator` or an appropriate groundedness rubric. `RelevancyEvaluator` primarily returns a **relevancy** signal and does not replace all correctness checks.

## 10. Observing Judge Cost, Latency, and Outcomes

Initializing the judge builder also ties into measurement infrastructure. Each `evaluate(...)` turn calls a model to judge; it can generate extra requests, tokens, and latency on top of answer-generation cost.

Example of what a RAG system might record:

~~~text
request_id = rag-eval-0127
answer_model = model-A
judge_model = model-J
prompt_version = answer-prompt-08
judge_prompt_version = relevancy-rubric-03
dataset_version = return-policy-test-v04

retrieval_latency_ms = 120
generation_latency_ms = 840
evaluation_latency_ms = 410
relevancy_pass = true
~~~

This is an **illustrative observability record format**, not exact metric/attribute names automatically emitted by Spring AI. Depending on your Micrometer/Observation setup and provider, you may collect different spans, token usage, and metadata. Verify against your live application before relying on a specific metric field.

Where permitted by data policy, record:

- Case ID, dataset version, answer prompt, answer model, and RAG pipeline.
- Judge model version, judge rubric, and options (if applicable).
- Status `PASS`, `FAIL`, or `EVALUATION_ERROR` along with the error reason if available.
- Retrieval, generation, and judge latencies; corresponding token usage and estimated cost.
- IDs of the supporting documents actually sent to the evaluator, optionally with hashes or versions.

If upgrading the answer model causes the pass rate to drop while the judge model and rubric stay constant, traces and document IDs help distinguish **retrieval** faults, **generation** faults, and judge instability. If **you change the judge at the same time**, the two evaluation runs no longer use the same ruler: recalibrate against a benchmark sample set.

Separating judge cost from user-serving cost prevents mistaking test-induced latency or token overhead for an answer-model issue. In production, evaluation can be run via sampling, in batches, or off the synchronous request path to control resource usage.

## 11. Initialization Pitfalls and How to Handle Them

| Symptom | Likely Cause | How to Check |
| --- | --- | --- |
| Java reports the constructor does not accept `ChatClient` | Passed the object returned by `build()` instead of the builder | Use `new RelevancyEvaluator(ChatClient.builder(judgeModel))` |
| Error "chatClientBuilder cannot be null" | Passed `null` or forgot to configure the evaluator builder | Supply `.chatClientBuilder(...)` before `build()` |
| Spring Boot reports multiple `ChatModel` beans | Answer model and judge model not disambiguated | Use `@Qualifier` or configure beans appropriately |
| Almost every case fails | Judge outputs explanations/JSON instead of `YES` | Inspect rubric and judge output; accept only a single word |
| Judge invokes unexpected retrieval/tools | Builder carries application advisors or default tools | Use a dedicated judge configuration |
| Local run has traces, but judge has no span | Manually created builder bypassed customizers/observability | Check `ChatClientBuilderConfigurer`, registry, and provider settings |
| Tests become slower after enabling evaluation | Each case adds an LLM judge call | Measure latency by stage; limit batch size/concurrency |
| A case flips labels across runs | Judge model, options/rubric, or provider changed | Pin versions and log labels alongside input data |
| Judge passes an answer containing fabricated details | Relevancy rubric is too broad or lacks groundedness check | Combine with fact checking and human review labels |

### Checklist Before Using the Evaluator in a Regression Suite

1. **Right model:** confirm the builder is bound to the chosen judge model, not accidentally the answer model.
2. **Right client behavior:** no default advisors, chat memory, tools, or system prompts that can distort the judging turn.
3. **Right rubric:** template includes `{query}`, `{response}`, and `{context}`; requires `YES`/`NO` output.
4. **Right data:** `EvaluationRequest` matches the question, supporting documents, and response from **the same execution turn**.
5. **Right logging:** separate judge verdicts from technical errors and record judge/rubric/dataset versions.
6. **Right operational limits:** monitor tokens, quotas, timeouts, retries, latency, and judge cost.
7. **Right data policy:** strip or mask sensitive data before sending to an external judge or writing logs/traces.

## 12. Practice Exercises

### Exercise 1: Compare the Two Initialization Approaches

Write two snippets that construct `RelevancyEvaluator` from the same `judgeModel`:

- Direct constructor: `new RelevancyEvaluator(ChatClient.builder(judgeModel))`.
- Evaluator builder: `RelevancyEvaluator.builder().chatClientBuilder(...).build()`.

Use the same `EvaluationRequest`; identify the similarities and differences between the two approaches when no custom template is set.

### Exercise 2: Identify a Noisy Builder

Suppose an application has an `answerClient` configured with `QuestionAnswerAdvisor` and `MessageChatMemoryAdvisor`. Explain why reusing a builder from that client for the judge can skew evaluations. Then write a separate `@Bean` for the evaluator using `judgeChatModel`.

### Exercise 3: Control Output Formatting

Create a rubric in your target language requiring exactly one word `YES` or `NO`. Test one case that matches the context and one off-topic case. Record any run where the judge produces malformed output, if it occurs; separate formatting failures from answer quality judgments.

### Exercise 4: Evaluate RAG Across Versions

Prepare a set of at least 10 cases with reference labels. Run two versions of the answer prompt using **the same judge model and rubric**. Record `caseId`, pass/fail, model version, prompt version, latency, and token usage for the judging turns. Analyze at least two cases whose statuses changed, cross-referencing with the supporting documents from each turn.

## 13. Summary

`RelevancyEvaluator` requires a **`ChatClient.Builder` configured for the judge role**. The simplest form is `new RelevancyEvaluator(ChatClient.builder(judgeModel))`; when you need a custom rubric, use `RelevancyEvaluator.builder().chatClientBuilder(...).promptTemplate(...).build()`.

Keeping the judge model, rubric, and data sources consistent across runs makes relevancy measurements meaningful when comparing prompt/model/pipeline versions. Isolate the judge builder from the assistant's advisors, tools, and system prompts; and track cost, tokens, and latency of the evaluation turns themselves so you can pinpoint causes of quality degradation with evidence.

## References

- [Spring AI Reference — Evaluation Testing](https://docs.spring.io/spring-ai/reference/api/testing.html): `RelevancyEvaluator`, `EvaluationRequest`, default prompt, and custom prompts.
- [Spring AI Reference — Chat Client API](https://docs.spring.io/spring-ai/reference/api/chatclient.html): creating `ChatClient.Builder`, default configurations, and using multiple models.
- [Spring AI API — RelevancyEvaluator.Builder](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/evaluation/RelevancyEvaluator.Builder.html): `chatClientBuilder(...)`, `promptTemplate(...)`, and `build()`.
- [Spring AI source — RelevancyEvaluator.java](https://github.com/spring-projects/spring-ai/blob/main/spring-ai-client-chat/src/main/java/org/springframework/ai/chat/evaluation/RelevancyEvaluator.java): client-building mechanism, prompt rendering, and `YES`/`NO` interpretation.
