# Top-p and Probability Distribution Sampling

Top-p is a parameter that controls how a language model selects the next token during text generation. This method is commonly known as nucleus sampling. Instead of always choosing from a fixed number of tokens, the model sorts tokens by probability, takes the smallest set whose cumulative probability reaches threshold p, and samples from that set.

In Spring AI, top-p is one of the portable chat options represented by ChatOptions. Applications can configure it via the builder or provider properties. However, the target provider and model determine whether the parameter is supported and how it interacts with temperature, top-k, or other provider-specific options.

## 1. Why Do We Need Top-p?

When generating an answer, a model predicts a probability distribution for the next token based on the prompt and previously generated tokens. For example, after the phrase "The sun rises in the", the model may assign high probability to "east", while still leaving small probabilities for other words.

If you always pick the highest-probability token, output can be more stable but less diverse. If you sample from the entire vocabulary, very unlikely tokens can also be chosen, increasing the risk of the answer going off track. Top-p restricts the candidate set by cumulative probability mass to balance focus and diversity.

Top-p is applied at every token selection step. After a token is chosen and added to the context, the model computes a new distribution for the next step; the nucleus set can therefore change continuously within the same response.

## 2. How Nucleus Sampling Works

The high-level process consists of four steps:

1. The model computes probabilities for candidate next tokens.
2. Sort tokens in descending order of probability.
3. Sum probabilities from highest to lowest until the cumulative sum reaches or exceeds the top-p threshold.
4. Discard tokens outside the selected set, renormalize probabilities within the remaining set, and sample one token.

For example, suppose the probability distribution at one step is as follows:

| Candidate Token | Probability | Cumulative Probability |
| --- | ---: | ---: |
| token A | 0.42 | 0.42 |
| token B | 0.25 | 0.67 |
| token C | 0.18 | 0.85 |
| token D | 0.10 | 0.95 |
| token E | 0.05 | 1.00 |

If top-p = 0.80, the model needs at least the first three tokens because the first two only reach 0.67, while the first three reach 0.85. The nucleus set is A, B, and C. The renormalized probabilities are approximately:

| Token | Original Probability | Probability in Nucleus Set |
| --- | ---: | ---: |
| token A | 0.42 | 0.42 / 0.85 ≈ 0.494 |
| token B | 0.25 | 0.25 / 0.85 ≈ 0.294 |
| token C | 0.18 | 0.18 / 0.85 ≈ 0.212 |

The model samples from these three tokens according to the new probabilities. Token A has the highest chance, but token B or C can still be picked.

~~~mermaid
flowchart TD
    A[Next-token probability distribution] --> B[Sort descending]
    B --> C[Sum cumulative probability]
    C --> D{Reached top-p threshold?}
    D -->|No| C
    D -->|Yes| E[Keep nucleus set]
    E --> F[Renormalize probabilities]
    F --> G[Sample next token]
~~~

Key point: top-p does not select a fixed percentage of tokens in the vocabulary. It keeps tokens whose summed probability reaches threshold p. One step may keep two tokens, while another step may keep dozens, depending on how concentrated the distribution is.

## 3. Meaning of Top-p Values

Top-p is usually configured in the range from 0 to 1, though valid ranges and boundary behavior must follow the model/provider in use.

| Illustrative Value | Typical Effect |
| --- | --- |
| 0.50 | Keeps only the head of the distribution totaling around 50% probability; candidate set is typically narrower |
| 0.80 | Keeps a relatively focused probability region, usually reducing unlikely choices |
| 0.90 | Keeps more possibilities, allowing greater diversity |
| 0.95 | Allows more tokens from the tail of the distribution |
| 1.00 | Does not truncate by probability mass; can still sample randomly across the full distribution |

These values are starting points for experimentation, not a quality scale. A low top-p does not guarantee a correct or shorter answer. A high top-p does not automatically make an answer more creative or useful.

As p decreases, the candidate set typically shrinks and the model tends to pick higher-probability tokens. As p increases, more less-common tokens can participate. However, base probabilities change with every context, so no fixed number of tokens corresponds to a given p value.

## 4. Distinguishing Top-p, Top-k, and Temperature

These three parameters affect sampling in different ways:

| Parameter | Mechanism | Question the Parameter Answers |
| --- | --- | --- |
| top-p | Keeps the smallest token set whose cumulative probability reaches p | How much probability mass is allowed to participate? |
| top-k | Keeps only the k highest-probability tokens | At most how many tokens are allowed as candidates? |
| temperature | Adjusts sharpness or flatness of the probability distribution before sampling | How concentrated or spread out should the distribution be? |

### 4.1. Top-p vs. Top-k

Top-k uses a fixed candidate count. If k = 20, at most the 20 highest-probability tokens are retained at each step, regardless of whether the probability distribution is concentrated or flat.

Top-p uses a cumulative probability threshold. When the distribution is very concentrated, just a few tokens may suffice to reach p. When the distribution is flatter, many tokens may be needed to reach the same threshold.

For example:

- Top-k = 5 always caps the candidate set at five tokens.
- Top-p = 0.90 might retain three tokens in one context but twenty tokens in another context.

Some runtimes allow enabling both top-k and top-p. In that case both filters can narrow the candidate set together, though the order of application and semantics depend on the implementation. Do not assume every provider supports combining both parameters.

### 4.2. Top-p vs. Temperature

Temperature scales logits before converting them to probabilities. Low temperature makes the distribution sharper, widening the gap between high-probability tokens and the rest. High temperature flattens the distribution, giving more tokens a chance.

Top-p then selects the candidate set by cumulative probability mass. Because temperature changes that distribution itself, changing temperature can also change the number of tokens in the nucleus set even when top-p stays unchanged.

Conceptually:

- Temperature affects the shape of the distribution.
- Top-p truncates the tail of the distribution by a cumulative threshold.

Do not treat the two parameters as completely independent knobs. OpenAI documentation recommends tuning either temperature or top_p for a request rather than altering both at once, because their interaction is hard to predict. Check the recommendations of your target provider.

## 5. Configuring Top-p in Spring AI

Spring AI includes top-p in ChatOptions to provide a common configuration approach. Example using ChatClient:

~~~java
ChatOptions samplingOptions = ChatOptions.builder()
    .topP(0.90)
    .build();

String answer = chatClient.prompt()
    .user("Explain dependency injection with an easy-to-understand example.")
    .options(samplingOptions)
    .call()
    .content();
~~~

In this example, the request sets top-p to 0.90. The model still selects tokens from the nucleus set according to the renormalized distribution; this value does not force the model to pick the highest-probability token.

You can configure a default top-p via provider application properties. Example with Spring AI 2.1.0 and OpenAI:

~~~yaml
spring:
  ai:
    openai:
      chat:
        top-p: 0.9
~~~

The property name above follows Spring AI 2.1.0 structure. 1.x versions use a different properties layout, such as nesting options under chat; check the documentation for your exact version before copying configuration.

### 5.1. Calling ChatModel Directly

When building a Prompt directly for ChatModel, you can pass ChatOptions containing top-p:

~~~java
ChatOptions options = ChatOptions.builder()
    .topP(0.85)
    .build();

Prompt prompt = new Prompt(
    List.of(new UserMessage("Write three headlines for an article introducing Spring AI.")),
    options
);

ChatResponse response = chatModel.call(prompt);
~~~

In Spring AI, options attached to a Prompt when calling ChatModel directly can replace the model's entire default options. If you only set top-p and omit model, maxTokens, or other defaults, do not assume they are automatically preserved. You can take the model's default options and create an implementation-appropriate mutated copy, or use ChatClient when partial overrides are desired.

With ChatClient, the model's default options are combined with client/request options using a delta mechanism. Specified values override accordingly; unspecified values keep their defaults. Verify behavior for the version you are using.

## 6. Top-p Support Depends on Provider and Model

ChatOptions has a topP() method, but the presence of this method does not guarantee every provider or model supports the parameter.

For example:

- OpenAI Chat API supports top-p on compatible models/endpoints and describes it as nucleus sampling.
- Ollama has a top_p parameter in its runtime; some configurations also combine top-k, min-p, or other samplers.
- A reasoning model or an OpenAI-compatible endpoint may not support top-p, may ignore the parameter, or may reject the request.
- Some providers may use provider-specific options or different sampling rules.

When choosing a provider/model, check:

1. Is top-p supported by the model?
2. What is the valid value range?
3. Can top-p be used alongside temperature, or does the provider recommend choosing one of the two?
4. Can top-p be combined with top-k, and what is the filtering order?
5. Is configuration set in application properties overridden by runtime options?
6. Does the provider return an error for invalid parameters or silently ignore them?

Do not set top-p globally and assume every model in the system will apply it identically. If a feature relies on specific sampling capabilities, verify model capabilities at configuration time and write corresponding contract tests.

## 7. Choosing Top-p by Task Type

Top-p should be chosen by experimenting on real application data. Some starting points for evaluation:

| Task | Starting Point to Try | Evaluation Criteria |
| --- | ---: | --- |
| Fixed-label classification | 0.70–0.90 | Classification accuracy, stability |
| Data extraction | 0.70–0.90 | Valid schema, accurate fields, minimal extra text |
| Document Q&A | 0.85–0.95 | Source faithfulness, completeness, no speculation |
| Diverse content writing | 0.90–0.98 | Variety, requirement fit, stays on topic |
| Idea brainstorming | 0.90–1.00 | Number of useful ideas and distinctiveness |

The ranges above are experimental starting values. Some models do not support every value or have their own default configurations. For tasks requiring JSON or DTOs, schemas, parsers, and validation usually matter more than simply lowering top-p.

## 8. Controlled Tuning Process

To evaluate the effect of top-p, keep other factors constant:

1. Choose a fixed model and version.
2. Use the same prompts, data, and system messages.
3. Keep temperature, max tokens, tools, and other options unchanged.
4. Run a baseline with default configuration or top-p = 1 if supported by the model.
5. Try several top-p levels, such as 0.80, 0.90, and 0.95.
6. Repeat each case multiple times because sampling is stochastic.
7. Score outputs against a rubric for accuracy, compliance, diversity, and edit rate.
8. Select the configuration that meets the application's quality and cost thresholds.

Do not draw conclusions from a single response. With non-deterministic outputs, compare result distributions across multiple runs. If variance control is needed, you can consider seed when supported by the provider/model; seed also does not guarantee immutable outputs across model versions or backends.

## 9. Monitoring Quality and Cost

Top-p affects token selection, not a direct limit on response length. Use maxTokens or the provider's corresponding limit to control output token counts.

When evaluating configurations, monitor:

- Rate of answers passing the evaluation rubric.
- Rate of outputs valid against the required schema or format.
- Level of diversity across runs.
- Rate of repetition, off-topic drift, or human edits required.
- Response latency and time to first token.
- Input/output tokens and cost per request.
- Errors caused by unsupported or rejected parameters from the provider.

Top-p does not directly set a token budget. Outputs can vary in length across runs, so actual cost still needs to be observed alongside maxTokens and prompt contents.

Do not log sensitive prompts or responses solely to analyze sampling. You can store model id, version, top-p, temperature, prompt version, token usage, latency, and evaluation results with private data stripped.

## 10. Testing Top-p in Applications

Unit tests should not assert that a prompt with a specific top-p must generate an exact sentence. Top-p is a configuration sent to the model; it does not predetermine which tokens will be chosen.

You can test configuration and passing options:

~~~java
ChatOptions options = ChatOptions.builder()
    .topP(0.90)
    .build();

assertThat(options.getTopP()).isEqualTo(0.90);
~~~

At the adapter or integration test layer, verify that the provider receives the expected top-p parameter and is not unexpectedly overridden. Against a real provider, test cases such as:

- Default values and runtime values.
- Boundary values accepted by the provider.
- Out-of-range values.
- Models that do not support top-p.
- Interaction with temperature and top-k.
- Changing models while keeping the configuration.

Evaluation tests should run multiple times on a representative prompt set. Compare quality, diversity, schema validity, and error rates instead of asserting character-by-character equality.

## 11. Common Pitfalls

| Symptom | Possible Cause | How to Handle |
| --- | --- | --- |
| No difference seen when changing top-p | Model is insensitive to parameter, prompt is overly constrained, or provider ignores option | Check model/endpoint and actual transmitted request |
| Request reports invalid parameter | Model or API does not support top-p or value is out of allowed range | Read provider docs and check capabilities |
| Results still vary with low top-p | Top-p still samples within the nucleus set; it does not force picking the top token | Evaluate multiple runs; do not treat top-p as deterministic mode |
| Temperature and top-p settings behave unpredictably | Both parameters alter the distribution together | Keep one parameter fixed while tuning |
| Runtime config drops other defaults | Prompt options replace all model options when calling ChatModel directly | Pass full options or use ChatClient delta merging |
| JSON output is still invalid | Top-p is not a schema validator | Use structured output, parsing, and validation |
| Answer is longer than expected | Top-p does not limit length | Set maxTokens or corresponding limit |

## 12. Goal-Based Configuration Tips

| Goal | Adjustment Direction |
| --- | --- |
| Want more focused output | Try lowering top-p step by step while keeping other parameters constant |
| Want more vocabulary variety | Try increasing top-p if supported by the model |
| Want shorter results | Adjust maxTokens and the prompt; do not use top-p to limit length |
| Want stable outputs | Reduce sampling in a controlled way, evaluate multiple runs, and validate results |
| Want schema control | Use structured output or native JSON Schema if supported by the model |
| Want to switch providers | Verify top-p and its semantics on each target model |

Top-p is a tool for controlling token generation diversity. It is useful when adjusting the choice range according to the model's probability distribution, but it does not replace clear prompts, token limits, schema validation, or quality evaluation.

## 13. References

- [Spring AI Reference — Chat Model API](https://docs.spring.io/spring-ai/reference/api/chatmodel.html): ChatOptions, topP, topK, and applying options at runtime.
- [Spring AI Reference — Prompt Engineering Patterns](https://docs.spring.io/spring-ai/reference/api/chat/prompt-engineering-patterns.html): explanation of Top-K, Top-P, and configuration examples via ChatOptions.
- [Spring AI Reference — OpenAI Chat](https://docs.spring.io/spring-ai/reference/api/chat/openai-chat.html): spring.ai.openai.chat.top-p property and recommendation to tune either top-p or temperature.
- [Spring AI Reference — Ollama Chat](https://docs.spring.io/spring-ai/reference/api/chat/ollama-chat.html): Ollama's top-p, top-k, and sampling options.

The ChatOptions examples and OpenAI configuration in this lesson are based on Spring AI 2.1.0. For other versions or providers, consult the corresponding documentation before applying.
