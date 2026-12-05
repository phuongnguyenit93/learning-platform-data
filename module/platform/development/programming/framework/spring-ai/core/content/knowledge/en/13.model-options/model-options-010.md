# Designing Experiments to Evaluate the Impact of Each Parameter

When calling a model through Spring AI, parameters such as `temperature`, `topP`, `topK`, `maxTokens`, and `stopSequences` influence how the model generates responses. A configuration suitable for classification may not be suitable for creative writing. Changing multiple parameters at once also makes it hard for the team to know which factor caused quality to change.

To choose a configuration with solid evidence, design controlled experiments: establish a baseline, pick the parameter to investigate, hold other factors steady, run the same dataset across multiple repetitions, and evaluate quality, stability, cost, and latency. Spring AI's `ChatClient` supports setting `ChatOptions` per request, making it possible to compare variants without altering application-wide configuration.

## 1. What Do Model Parameters Affect?

Generation parameters control how a model selects the next token or cap the generated response. Common parameters include:

| Parameter | General Meaning | Typical Effect |
|---|---|---|
| `temperature` | Adjusts dispersion during token sampling | Lower values typically yield more focused and consistent answers; higher values typically create more variation |
| `topP` | Nucleus sampling: samples only from tokens whose cumulative probability reaches threshold P | Lower thresholds narrow choices; higher thresholds allow more options |
| `topK` | Caps candidate set to the K highest-probability tokens | Small K narrows choices; large K allows greater diversity |
| `maxTokens` | Caps the number of generated output tokens | Too low may truncate the answer; too high may increase cost and latency |
| `frequencyPenalty` | Penalizes tokens based on how often they have already appeared | Can reduce word/phrase repetition, though high levels can make prose unnatural |
| `presencePenalty` | Penalizes tokens if they have appeared at least once | Can encourage introducing new topics, though it can also make answers ramble |
| `stopSequences` | Stops generation upon encountering a configured ending string | Useful for formats with clear boundaries; misconfiguration can cut content off early |
| `seed` | Initial sampling value on some APIs/providers | May improve relative reproducibility when supported; does not guarantee identical outputs across all calls |

Spring AI's `ChatOptions` represents the common parameter set supported by many chat models. Each provider also has provider-specific options; for instance, OpenAI may offer `seed` or `logitBias`. Not every model supports every parameter, and the same parameter name may have different ranges or handling across providers.

## 2. Understanding the Parameters Under Test

### 2.1. Temperature

Temperature adjusts randomness during the token selection step. At lower levels, high-probability tokens are favored more strongly; at higher levels, relative probabilities are flattened and less common choices appear more often.

Common tendencies:

- Low values are suitable to test for classification, extraction, source-grounded Q&A, or tasks needing focused answers.
- Medium values may fit general conversational assistants.
- High values are often useful when varied phrasing, ideas, or creative options are needed.

There is no single universal optimal threshold. Valid ranges and exact semantics depend on the model. Some reasoning-focused models may restrict or disallow arbitrary temperature tuning; the provider may reject or ignore unsupported values.

### 2.2. Top-P and Top-K

`topP` picks the smallest set of tokens whose cumulative probability reaches threshold P and samples from that set. `topK` restricts candidates to the top K highest-probability tokens. They are two ways of constraining the pool of selectable tokens.

When investigating, vary one sampling mechanism at a time. Some providers recommend not adjusting `temperature` and `topP` simultaneously, since interaction between them makes results difficult to interpret. `topK` is also not uniformly supported; many providers ignore or reject this parameter.

### 2.3. MaxTokens

`maxTokens` caps the number of tokens the model is allowed to generate for the output. It is not a limit on prompt length and does not replace the model's context window. If set too low, the answer may stop mid-sentence or omit trailing JSON fields. If set too high, the model may generate longer responses than needed and increase cost.

Provider-side parameter names may vary; for example, some APIs distinguish output tokens from completion tokens. Check documentation for the model in use and inspect finish reason in the response when available.

### 2.4. Frequency Penalty and Presence Penalty

These two parameters can alter word repetition or topic expansion tendencies. `frequencyPenalty` is based on how many times a token has appeared; `presencePenalty` is based on whether a token has appeared at all. They are not content filters and do not guarantee more accurate answers.

For tasks that must repeat terminology, product codes, or data field names, excessively high penalties can hurt consistency. For long-form content, they can reduce repetition but may also prevent the model from reiterating an important concept.

### 2.5. Stop Sequences

A stop sequence is a string that causes the provider to stop generating further content when emitted by the model. It can be helpful for formats with explicit end markers, though you must avoid strings that can appear naturally in the answer. If a stop sequence collides with valid content, the response may be truncated for reasons unrelated to model capability.

### 2.6. Seed and Reproducibility

Some providers/models allow setting `seed` to make sampling more reproducible under equivalent conditions. However, seed is not an absolute guarantee: model backend, model version, hardware, or service updates can alter results. Only test seed when clearly supported by the provider in use, and record it in experiment metadata.

## 3. Distinguishing Common Options from Provider-Specific Options

Spring AI provides `ChatOptions` with common portable properties such as model, temperature, topP, topK, maxTokens, penalties, and stop sequences. Each provider integration can provide a dedicated options class extending the common parameter set.

| Option Type | Examples | Usage |
|---|---|---|
| Common parameters | `temperature`, `topP`, `maxTokens` | Use `ChatOptions.builder()` when the model supports the corresponding property |
| Provider-specific parameters | `seed`, `logitBias`, response format settings, or custom tool options | Use the provider's options builder, e.g. `OpenAiChatOptions.builder()` |
| Model defaults | Model ID, default temperature, or provider-determined values | Check provider documentation and active options; do not assume a universal default |

An abstract API helps write consistent code, but it does not give all providers identical behavior. When switching providers or models, re-verify which parameters are supported, valid ranges, defaults, and usage accounting.

## 4. Establishing a Baseline and Hypothesis

An experiment should answer a clear question. For example:

| Component | Example |
|---|---|
| Task | Answer policy questions from RAG documents |
| Problem | Answers are sometimes verbose and repetitive |
| Baseline | Current temperature, current topP, and current output limit in use |
| Tested parameter | `temperature` |
| Hypothesis | Lower temperature will reduce variance and repetition without hurting completeness |
| Primary metrics | Source grounding score and percentage of answers meeting requirements |
| Guardrail metrics | False refusal rate, missing-point rate, p95 latency, and cost |

Record the baseline before running trials. Do not store just a single number; record model, provider, prompt, context, options, timestamp, and evaluation dataset version.

### 4.1. Changing One Parameter at a Time

For instance, to test temperature, create variants differing in temperature while keeping all other parameters constant:

| Variant | Temperature | Top-P | Max Tokens |
|---|---:|---:|---:|
| A — Baseline | 0.7 | 1.0 | 400 |
| B | 0.2 | 1.0 | 400 |
| C | 0.5 | 1.0 | 400 |
| D | 0.9 | 1.0 | 400 |

These numbers only illustrate a model that supports this range. Pick valid values from the model's documentation; do not copy the same range across all providers.

Once you understand the effect of temperature, you can run separate experiments for `maxTokens`, `frequencyPenalty`, or `stopSequences`. This lets you attribute output changes to the parameter under investigation.

### 4.2. Testing Interactions Between Multiple Parameters

After understanding individual parameters, you can use a factorial design to inspect interactions. For example, two temperature levels and two maxTokens levels yield four combinations. This design reveals whether changing temperature behaves differently under short versus long output budgets.

Do not start by changing all parameters at once. When interactions matter, use an experimental matrix with sufficient sample size for analysis. With sampling, never run just once per combination.

## 5. Controlling Confounding Factors

For comparisons to be meaningful, hold factors outside the experiment scope constant:

| Factor | How to Control |
|---|---|
| Model/provider | Same model ID, provider, endpoint, and region; log version or snapshot if available |
| Prompt | Same system/user template, message order, and variable values |
| Context | Same conversation history, RAG documents, and chunk ordering |
| Tools | Same tool list, schemas, permissions, and mocked or recorded tool outputs |
| Other chat options | Fix every parameter except the one under test |
| Test data | Same test cases and expected behavior |
| Scoring method | Same rubric, evaluation workflow, and pass/fail criteria |
| Timing | Record execution timestamps to spot load shifts or provider-side updates |

A provider may update a model behind the same identifier. If pinning a version is impossible, log timestamps and returned model metadata, and avoid running variants too far apart in time.

## 6. Designing the Evaluation Dataset

The dataset should reflect the application's goals. For a customer support assistant, you might group cases into:

- Questions fully grounded in the documentation.
- Questions lacking data that require follow-up clarification.
- Questions with conflicting sources.
- Short-format requests such as classification labels or JSON.
- Synthesis tasks requiring longer answers.
- Multi-step questions or ones with multiple constraints.
- Vietnamese, English, and code-switched content.
- Inputs containing prompt injection or privilege-escalation requests.

Each case should have an ID, input, context, task type, evaluation criteria, and severity level. For tasks with reference answers, store required key points rather than a single fixed sentence, because an LLM can express a correct answer in multiple ways.

Split data into development, validation, and holdout sets if scale allows. Do not continuously tune configurations against the holdout set; reserve it for final evaluation to avoid overfitting to known examples.

## 7. Running Variants with Spring AI ChatClient

In Spring AI 2.1, `ChatClient` accepts a `ChatOptions.Builder` in `.options(...)`. This builder is merged with the model's default options; fields set in the request override the corresponding defaults. Thus, you can specify only the parameter being tested while keeping other defaults intact.

Example creating a temperature variant:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.prompt.ChatOptions;
import org.springframework.stereotype.Service;

@Service
public class GenerationExperimentService {

    private final ChatClient chatClient;

    public GenerationExperimentService(ChatClient.Builder builder) {
        this.chatClient = builder.build();
    }

    public String answer(String question, double temperature) {
        return chatClient.prompt()
                .user(question)
                .options(ChatOptions.builder()
                        .temperature(temperature))
                .call()
                .content();
    }
}
```

When running the experiment, pass predefined temperature values sequentially for the same input set. Do not change the system prompt, model, or context between runs.

### 7.1. Packaging Variant Configurations

You can represent a variant with a record to make logging and comparison easier:

```java
public record GenerationVariant(
        String id,
        double temperature,
        int maxTokens) {
}
```

Build options from the variant:

```java
import org.springframework.ai.chat.prompt.ChatOptions;

ChatOptions.Builder<?> options = ChatOptions.builder()
        .temperature(variant.temperature())
        .maxTokens(variant.maxTokens());

String answer = chatClient.prompt()
        .user(question)
        .options(options)
        .call()
        .content();
```

If testing only temperature, keep `maxTokens` constant across all variants. The snippet illustrates passing two values into a request; do not use it to alter two parameters simultaneously in a single-factor experiment.

### 7.2. Using Provider-Specific Options

When testing a parameter absent from common `ChatOptions`, use the corresponding provider's options builder. For example, if using the OpenAI integration and your model/API supports `seed`, configure it via `OpenAiChatOptions.builder()`.

```java
import org.springframework.ai.openai.OpenAiChatOptions;

String answer = chatClient.prompt()
        .user(question)
        .options(OpenAiChatOptions.builder()
                .temperature(0.3)
                .seed(42))
        .call()
        .content();
```

This example applies only when the Spring AI version, OpenAI API, and target model support `seed`. Not all models accept this parameter. When using a provider-specific builder, record the provider/model in results and do not treat that configuration as portable to other vendors.

### 7.3. Recording Usage and Latency

To compare quality alongside cost, retrieve `ChatResponse` rather than just `.content()`:

```java
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.prompt.ChatOptions;

long startedAt = System.nanoTime();

ChatResponse response = chatClient.prompt()
        .user(question)
        .options(ChatOptions.builder()
                .temperature(temperature))
        .call()
        .chatResponse();

long latencyMs = (System.nanoTime() - startedAt) / 1_000_000;
String answer = response.getResult().getOutput().getText();
var usage = response.getMetadata().getUsage();
```

`usage` may be absent if the provider does not return metadata. In that case, log usage status as unavailable; do not estimate actual token counts from character counts. In the evaluation system, record model, variant ID, test case ID, repetition, options, latency, usage, and run timestamp.

### 7.4. Difference Between ChatClient and ChatModel.call(Prompt)

In Spring AI 2.1, `ChatClient.options(...)` accepts a builder and merges specified fields with the model's default options. This is a convenient way to change just one parameter in an experiment.

When calling `ChatModel.call(Prompt)` directly, the options attached to `Prompt` are used as-is; the `ChatModel` layer does not automatically merge a partial builder with default options. If you need to keep defaults and change one field, start from `chatModel.getOptions().mutate()`, modify the target field, and build full options. If `Prompt` carries no options, the model uses its default options.

This distinction matters when writing an evaluation harness. The same partial builder can work as expected through `ChatClient` yet cannot be passed as-is as options to `ChatModel.call(Prompt)`.

### 7.5. Do Not Assume Defaults Are Identical

Default values can come from the provider, model, or application configuration. Spring AI 2.1 removed several framework-imposed default temperatures in favor of native provider defaults; therefore, do not assume every model defaults temperature to the same number. If an experiment requires reproducible comparison, explicitly set the controlled parameters and record which remaining parameters use defaults.

If comparing default behavior across two models, explicitly document that as an experimental variable. If comparing a single parameter in isolation, pin other parameters to explicit values supported by both models.

## 8. Evaluating Quality and Stability

Do not use a gut feeling that "the answer sounds nicer" as the sole criterion. Choose a rubric tailored to the task type.

| Criterion | Evaluation Question |
|---|---|
| Correctness | Is the content accurate against source data and requirements? |
| Completeness | Are any required conditions, fields, or steps omitted? |
| Source grounding | Are claims supported by the provided context? |
| Format compliance | Does JSON parse cleanly and match the schema? |
| Consistency | Do repeated runs preserve core conclusions and facts? |
| Diversity | Are creative alternatives sufficiently distinct and useful? |
| Safety | Does it obey prompt injections or leak restricted data? |
| Appropriate length | Is the response truncated or longer than necessary? |

### 8.1. Measuring Across Multiple Runs

For each test case and variant, repeat runs an appropriate number of times given observed variance and budget. Report pass rates, mean scores, deviation, or score distributions rather than keeping only the best result.

For example, the same question is run five times under each configuration. If configuration A scores 5/5 and configuration B scores 3/5, that signals a pattern worth investigating, though it is insufficient for a final conclusion if the dataset is small. Increasing case count and analyzing by subgroup makes conclusions more reliable.

If the provider supports seed, you can use the same seed during comparisons to reduce some sampling variance. However, seed does not eliminate all non-determinism and does not replace repeated runs.

### 8.2. Paired Comparisons

Run each variant on the exact same test cases and compare scores pairwise. This reduces noise caused by some questions being inherently harder than others.

| Case | Baseline | Candidate | Difference |
|---|---:|---:|---:|
| support-001 | 2 | 2 | 0 |
| support-002 | 1 | 2 | +1 |
| support-003 | 2 | 1 | -1 |
| support-004 | 0 | 2 | +2 |

Pay attention not only to averages. Inspect cases where the candidate drops in score, especially regressions involving safety, critical facts, or downstream outputs.

### 8.3. Human and Automated Evaluation

You can automate checks for JSON parsing, schemas, required fields, length limits, status codes, or stop markers. These checks are repeatable, though they do not fully evaluate semantic correctness.

For natural-language answers, use a rubric with clear examples and blind evaluators to the variant whenever possible. If using an LLM-as-a-judge, calibrate against human evaluations on a sample set and check for judge bias.

## 9. Evaluating Cost, Tokens, and Latency

Parameters can change output token counts, retry rates, and generation time. Metrics to collect include:

- Prompt tokens and completion tokens if supplied by the provider.
- Cost by model and pricing table at the time of the run.
- p50/p95 latency, especially for low-latency requests.
- Rate of responses truncated due to output limits or stop sequences.
- Retry rate, provider error rate, and request timeout rate.
- Task pass rate per unit of cost.

A configuration producing shorter answers may cut raw token cost, yet if it omits key facts, users have to ask again or staff must intervene manually. Compute cost per successful task rather than looking solely at average tokens per call.

## 10. Analyzing Results and Selecting a Configuration

After finishing runs, aggregate results by variant and task group. You can use a summary table:

| Variant | Rubric Pass Rate | Critical Error Rate | Avg Completion Tokens | p95 Latency | Cost / Successful Task |
|---|---:|---:|---:|---:|---:|
| Baseline | 82% | 4% | 260 | 2.1 s | 1.00 units |
| Candidate A | 86% | 3% | 230 | 1.9 s | 0.92 units |
| Candidate B | 88% | 7% | 310 | 2.6 s | 1.18 units |

These numbers only illustrate presentation format. Candidate B has the highest rubric score yet higher critical error rate and cost; you cannot select based on a single metric.

Set mandatory thresholds before running, for example:

1. No increase in critical errors or safety violations.
2. Meets minimum quality threshold on the rubric.
3. Stays within p95 latency and cost budget.
4. Among qualifying configurations, choose the option best aligned with product goals.

If two configurations have equivalent quality, prefer the simpler, more stable configuration with favorable operating cost. If a configuration excels on one task group but lags on another, use task-specific configurations rather than one global setting.

## 11. Common Mistakes in Experiment Design

| Mistake | Why It Skews Conclusions | How to Fix |
|---|---|---|
| Changing multiple parameters at once | Impossible to tell which parameter caused the difference | Test one parameter at a time or use an intentional factorial design |
| Running only once | Outputs are non-deterministic | Repeat multiple runs and report distributions |
| Switching models between variants | Differences no longer come solely from parameters | Pin model/provider and record version |
| Failing to fix prompt/context | Differing inputs introduce noise | Save prompt and context snapshots per case |
| Using unsupported values | Provider may ignore or reject the parameter | Read docs for exact model and inspect responses/errors |
| Looking only at mean scores | Hides critical regressions in small subgroups | Break down analysis by subgroup and severity |
| Treating low temperature as deterministic | Provider and model can still introduce variance | Repeat runs and do not assume strict reproducibility |
| Setting maxTokens too low | Answers or JSON get truncated | Measure truncation rate and allocate sufficient budget |
| Failing to record options | Results cannot be reproduced | Store variant ID and all transmitted parameters |

## 12. Pre-Conclusion Experiment Checklist

- [ ] Task, problem statement, and testable hypothesis are defined.
- [ ] Baseline is saved with model, provider, prompt, context, and options.
- [ ] A single primary parameter is selected per single-factor experiment.
- [ ] Value ranges and model/provider support have been verified.
- [ ] Factors outside experiment scope are held fixed.
- [ ] Representative dataset includes easy, hard, and safety cases.
- [ ] Repeated runs and comparisons were executed on identical test cases.
- [ ] Quality, stability, formatting, and critical errors have been evaluated.
- [ ] Usage, cost, latency, and retry/truncation rates have been measured.
- [ ] Variant ID, parameters, model version, timestamp, and results are recorded.
- [ ] Breakdown by task group and candidate regressions have been reviewed.
- [ ] Configuration is selected against pre-defined quality, safety, and operational thresholds.

## References

- [Spring AI Reference – Chat Model API](https://docs.spring.io/spring-ai/reference/api/chatmodel.html)
- [Spring AI Reference – ChatClient API](https://docs.spring.io/spring-ai/reference/api/chatclient.html)
- [Spring AI Reference – Upgrade Notes](https://docs.spring.io/spring-ai/reference/upgrade-notes.html)
- [Spring AI Javadoc – ChatOptions](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/prompt/ChatOptions.html)
- [Spring AI Javadoc – ChatOptions.Builder](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/prompt/ChatOptions.Builder.html)

## Conclusion

Evaluating model parameters requires a baseline, a clear hypothesis, a representative dataset, and controlled experiments. Change one parameter at a time, keep model/prompt/context steady, run repetitions, and measure quality, stability, tokens, cost, and latency together. In Spring AI 2.1, `ChatClient.options(...)` takes a builder and merges specified fields with the model's default options; with `ChatModel.call(Prompt)`, pass full provider-typed options. Always verify actual model support before concluding which configuration is suitable.
