# Temperature and Output Variability During Generation

Temperature is a parameter that controls how a model selects the next token when generating content. Lower values typically concentrate the probability distribution on higher-scoring tokens, making outputs more stable with fewer variations. Higher values flatten the distribution, giving less likely tokens a greater chance of being chosen and generally producing more diverse answers.

In Spring AI, temperature can be passed via `ChatOptions` or provider-specific options when creating a `Prompt` or calling `ChatClient`. This parameter affects the sampling process; it is not a measure of accuracy, intelligence, or answer length. A low temperature does not guarantee that the model is always right or always produces the same result; a high temperature does not automatically make the answer more creative and useful.

## 1. How Does Temperature Affect Generation?

An LLM generates answers one token at a time. At each step, the model computes scores (logits) for candidate next tokens. The system converts these scores into a probability distribution and then selects a token according to a decoding strategy.

Temperature `T` adjusts the sharpness of the distribution before the sampling step. Given logit `z_i` for token `i`, a common formulation is:

\[
p_i = \frac{\exp(z_i/T)}{\sum_j \exp(z_j/T)}
\]

- When `T` is lower, differences between logits are amplified before softmax. High-logit tokens take up a larger share of probability; choices tend to be more focused.
- When `T` is higher, differences are compressed. Lower-scoring tokens receive more probability; outputs can be more diverse.
- When `T` approaches 0, many systems shift toward nearly always picking the highest-probability token. Exact handling at 0 is a provider implementation detail.

The illustration below uses three hypothetical logits to show how the distribution changes with temperature. This is a simple mathematical example, not a distribution measured from any specific model.

| Next Token | Hypothetical Logit | T = 0.5 | T = 1.0 | T = 2.0 |
|---|---:|---:|---:|---:|
| A | 2.0 | 0.84 | 0.67 | 0.51 |
| B | 1.0 | 0.11 | 0.24 | 0.31 |
| C | 0.0 | 0.02 | 0.09 | 0.19 |

At low temperature, token A takes most of the probability. As temperature increases, the probabilities allocated to B and C rise. In practice, models have a very large token vocabulary and the distribution changes after every generated token.

## 2. Low, Medium, and High Temperature

Temperature levels can be used as a starting point for experimentation, but you must follow the range and behavior supported by the model/provider.

| Relative Level | Typical Characteristics | Potentially Suitable Use Cases |
|---|---|---|
| Low | Lower variance, typically favors high-probability choices | Extraction, classification, criteria-based summarization, schema-based responses |
| Medium | Balance between consistency and variation | General Q&A, explanations, user assistance |
| High | More less-common choices, output can be diverse | Brainstorming, title suggestions, writing multiple phrasings |

The labels low/medium/high are relative only. A specific numeric value may produce different behavior across models. Some models or endpoints do not allow temperature, support only a specific range, or apply their own default value. Do not copy the same number across providers without checking the documentation for the model you are using.

### 2.1. Low Temperature Does Not Mean High Accuracy

Low temperature can make the model more consistent in how it selects tokens, but it does not add knowledge or verify facts. If the model does not have data on a store's return policy, setting a low temperature will not help it know the current policy. It can still give an incorrect answer phrased with high confidence.

For tasks requiring accuracy, pair an appropriate temperature with grounded data, document retrieval, schemas, validation, and business checks. If the answer depends on internal data, the backend must retrieve the right data and place the relevant portion into the context.

### 2.2. High Temperature Does Not Guarantee Useful Creativity

High temperature increases the chance of picking less common tokens, but results can also become repetitive, incoherent, or drift away from facts. For creative tasks, evaluate novelty, brand fit, variety across alternatives, and compliance with content constraints.

## 3. Configuring Temperature with ChatOptions

Spring AI provides `ChatOptions` to pass common options to `ChatModel`. You can attach options directly to a `Prompt`:

```java
import java.util.List;

import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.prompt.ChatOptions;
import org.springframework.ai.chat.prompt.Prompt;
import org.springframework.stereotype.Service;

@Service
public class ClassificationService {

    private final ChatModel chatModel;

    public ClassificationService(ChatModel chatModel) {
        this.chatModel = chatModel;
    }

    public String classify(String message) {
        ChatOptions options = ChatOptions.builder()
            .temperature(0.1)
            .build();

        Prompt prompt = new Prompt(
            List.of(new UserMessage("Classify the following request: " + message)),
            options
        );

        ChatResponse response = chatModel.call(prompt);
        return response.getResult().getOutput().getText();
    }
}
```

In this example, the service uses a low temperature as a starting point for a classification task. It still needs to validate inputs and verify the label returned by the model. If the provider does not support temperature or does not accept `0.1`, the request may fail or the value may be ignored depending on the provider integration.

You can set a client-level default using `defaultOptions(...)`:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.prompt.ChatOptions;
import org.springframework.context.annotation.Bean;

@Bean
ChatClient classificationClient(ChatClient.Builder builder) {
    return builder
        .defaultOptions(ChatOptions.builder()
            .temperature(0.1)
            .build())
        .build();
}
```

Default values are appropriate when requests belonging to the same use case have similar requirements. If a task requires different behavior, specify per-request options instead of changing shared configuration.

## 4. Overriding Temperature Per Request with ChatClient

`ChatClient` allows configuring options on individual calls:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.prompt.ChatOptions;
import org.springframework.stereotype.Service;

@Service
public class ContentAssistant {

    private final ChatClient chatClient;

    public ContentAssistant(ChatClient.Builder builder) {
        this.chatClient = builder.build();
    }

    public String createVariants(String productFacts) {
        return chatClient.prompt()
            .system("Create varied phrasings without adding product facts.")
            .user("Write three short introductions based on the data: " + productFacts)
            .options(ChatOptions.builder()
                .temperature(0.8)
                .build())
            .call()
            .content();
    }
}
```

Here, the specific request uses a higher temperature to explore multiple phrasings. Request options are applied according to Spring AI's and the provider's option-merging mechanism. Unspecified fields may continue using defaults; this detail should be verified for the version and adapter in use.

Do not let end users freely pass arbitrary temperature values into the backend. If the product offers a creativity slider, map UI choices like "consistent", "balanced", and "diverse" to values that have been tested and permitted by the provider.

## 5. Temperature and Other Decoding Parameters

Temperature is not the only parameter affecting token selection. Some providers also support top-p, top-k, frequency penalty, presence penalty, or stop sequences. Not all models support all of these parameters.

| Parameter | General Effect | Relationship to Temperature |
|---|---|---|
| Temperature | Adjusts concentration of probability distribution | Directly changes variability of the sampling step |
| Top-p | Samples only from tokens whose cumulative probability reaches threshold p | Truncates the tail of the distribution before token selection |
| Top-k | Restricts choice to the top k highest-scoring tokens | Limits the candidate set |
| Frequency penalty | Reduces tendency to repeat previously appearing tokens as defined by provider | Adjusts repetition likelihood, does not replace temperature |
| Presence penalty | Adjusts tendency to introduce new topics/tokens as defined by provider | Affects content novelty, not directly distribution sharpness |
| Max output tokens | Caps the number of generated tokens | Controls resource length, not randomness |

Do not change multiple parameters at the same time without a baseline. If the output changes, it will be hard to tell which factor caused the change. Keep other parameters fixed and vary one variable at a time in a controlled experiment.

## 6. Does Temperature Equal to 0 Make Output Deterministic?

A temperature of 0 cannot be treated as a guarantee that every call will return the exact same string. Some providers interpret 0 as picking the highest-probability token, yet results can still vary due to:

- Model or model snapshot updates on the provider side.
- Distributed serving systems, batching, or runtime changes.
- Decoding implementation and tie-breaking for tokens with nearly equal scores.
- Subtle changes in prompt, conversation history, retrieved data, or message ordering even when the surface question looks identical.
- Providers not supporting the exact same temperature semantics across models.

Therefore, treat low temperature as a way to reduce variance within a given configuration, not as a mechanism guaranteeing absolute reproducibility. If you need to reproduce a result for investigation, record the model ID/snapshot if available, prompt version, options, timestamp, provider, and input data permitted for storage.

## 7. Choosing Temperature by Use Case

Start from the goal of the task rather than picking one global value for the entire application.

| Use Case | Goal | How to Start Testing |
|---|---|---|
| Ticket classification | Stable, easily verifiable labels | Low temperature or provider default if unsupported by model |
| Field extraction from text | Consistent, schema-compliant output | Low temperature; combine with structured output and validation |
| Document summarization | Retain key content, limit embellishment | Low to medium; evaluate coverage and source faithfulness |
| Q&A with RAG | Stay grounded in retrieved documents | Low to medium; check citations and refusal when sources are lacking |
| Brainstorming | Many distinct alternatives | Medium to high; evaluate diversity and relevance |
| Marketing copywriting | Varied phrasings while staying factual | Medium to high; verify brand voice and product claims |

These are starting directions, not optimal formulas. A model may perform well at a different level; some reasoning models may disallow tuning temperature or require a fixed value. Prioritize provider documentation and evaluation results on representative data.

## 8. Evaluating Variability with Repeated Trials

To know whether a temperature setting is appropriate, run the same input set multiple times at different levels in a controlled environment. Keep the model, prompt, data, remaining options, and provider version constant if possible.

Testing workflow:

1. Prepare a representative input set for the use case, including both typical and edge cases.
2. Choose several temperature levels supported by the model, including a low value and higher levels for comparison.
3. Run each input multiple times at each level; record configuration and results.
4. Evaluate using appropriate criteria: label accuracy, schema validity, source grounding, diversity, or usefulness.
5. Compare error rates, stability, and cost; pick the level that meets product goals.

Example experiment log table:

| Input | Temperature | Run | Output | Evaluation |
|---|---:|---:|---|---|
| Ticket A | 0.1 | 1 | DELIVERY | Correct |
| Ticket A | 0.1 | 2 | DELIVERY | Correct |
| Ticket A | 0.7 | 1 | DELIVERY | Correct |
| Ticket A | 0.7 | 2 | OTHER | Incorrect |

The rows above only illustrate how to log trials, not benchmark figures. For classification, you can measure accuracy, precision, recall, and unparseable output rate. For creative tasks, you can evaluate diversity, relevance, factual accuracy, and manual rubric scoring. Do not evaluate variability solely by checking whether two strings are byte-for-byte identical.

### 8.1. Recording Enough Information to Compare

An experiment record should include:

- Provider and model ID/snapshot.
- Prompt or template version.
- Temperature and all other decoding options.
- Input or a safely handled identifier for the input.
- Timestamp, run number, finish reason, and usage if provided by the provider.
- Evaluation result against a rubric or ground-truth label.

Do not store secrets or unnecessary personal data just to reproduce experiments. If input data is sensitive, use identifiers, anonymized data, or synthetic datasets.

## 9. Common Mistakes

| Symptom | Possible Cause | How to Handle |
|---|---|---|
| Temperature has no effect | Provider/model ignores or does not support the parameter | Check model capabilities and actual transmitted request |
| Request is rejected | Value is outside allowed range or model has specific constraints | Use valid range per provider documentation |
| Low temperature still produces varying results | Model/runtime/provider changed or decoding is not strictly deterministic | Log model snapshot and options; evaluate across multiple runs |
| High temperature creates inaccurate content | Broader distribution causes less common tokens to be picked | Strengthen source grounding, data constraints, and output evaluation |
| Answer is cut off | Confusing temperature with length limit or `maxTokens` too low | Adjust output token limit separately |
| Unfair comparison between two levels | Prompt, model, or other parameters were changed at the same time | Hold all other variables constant in trials |

## 10. Operational Principles

- Configure temperature per use case rather than using an arbitrary single value for every task.
- Verify that the model/provider supports the parameter and value range before sending requests.
- Use low temperature when consistency is prioritized, combined with grounded data, structured output, and validation to increase reliability.
- Use high temperature when exploring diverse phrasings is needed, while evaluating relevance and factual accuracy.
- Do not treat temperature 0 as a guarantee of determinism.
- Keep other parameters fixed when benchmarking and run repeated trials on a representative dataset.
- Record model, prompt, options, and necessary metadata to observe changes while protecting sensitive data.

Temperature is a tuning knob in the token sampling process. It helps shift how focused or diverse the output is, but it does not replace prompt design, supplying accurate data, validating outputs, and evaluating quality. By selecting temperature through controlled testing for each use case, a Spring AI application can better balance consistency and response diversity.
