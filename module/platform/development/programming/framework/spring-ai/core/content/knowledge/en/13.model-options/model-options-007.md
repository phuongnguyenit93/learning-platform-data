# Extended Options Such as Seed and Repetition Control When Supported

Beyond basic options like model, temperature, and token limits, many chat models support additional parameters that control how content is generated. Two common groups are **seed** to initialize the random number generator state and **penalty** parameters to adjust the tendency to repeat tokens or topics.

In Spring AI, some options are standardized through `ChatOptions`, while many advanced options exist only in provider-specific option classes. For example, `OllamaChatOptions` provides `seed`, `repeatPenalty`, and `repeatLastN`; `OpenAiChatOptions` supports `seed`, `frequencyPenalty`, and `presencePenalty`. You cannot assume that a parameter available on one provider exists or has the same semantics on another.

Examples in this lesson are based on Spring AI 2.1.x. Verify your actual Spring AI version, provider, model, and runtime before using any option.

## 1. Where Extended Options Live in Spring AI

`ChatOptions` is the common contract for options that are relatively widespread across chat models, such as model name, temperature, top-p, top-k, max tokens, stop sequences, frequency penalty, and presence penalty. Specialized options are declared in provider-specific classes like `OllamaChatOptions` or `OpenAiChatOptions`.

They can be grouped as follows:

| Group | Examples | Scope |
|---|---|---|
| Common options | `temperature`, `topP`, `maxTokens` | Represented via `ChatOptions`, though support still depends on the model |
| Common penalties | `frequencyPenalty`, `presencePenalty` | Present in `ChatOptions`; interpretation and ranges may differ by provider |
| Seed | `seed` | Usually resides in provider-specific options; not a common `ChatOptions` property |
| Repetition penalty | `repeatPenalty`, `repeatLastN` | Specific to certain runtimes/models, such as Ollama |

This separation lets an application use the common API where possible while still accessing specialized features when supported by the provider.

## 2. What Is Seed?

When a model generates tokens, selecting the next token usually involves stochastic sampling. **Seed** is the initial value for the pseudorandom number generator used during sampling.

If the seed, prompt, model, sampling settings, and execution environment are kept unchanged, some providers can produce identical or nearly identical outputs across runs. This is a helpful tool for experiment reproducibility and debugging.

However, a seed is not a guarantee that every call will always return the exact same text. Results can still vary because:

- The model or model revision has changed.
- The provider updated the runtime, sampling algorithm, or hardware.
- Other parameters such as temperature, top-p, top-k, or penalties differ.
- The prompt, system message, conversation history, or retrieved data changed.
- Tools returned different data or the ordering of documents in the prompt changed.
- A distributed system or backend does not guarantee strict determinism.

Therefore, seed should be understood as a way to improve reproducibility within what the provider supports, not as a strict deterministic mode.

### 2.1. Seed in Ollama

`OllamaChatOptions` provides `seed(Integer)`. According to Ollama documentation, a specific seed value can help reproduce generation under identical conditions; the default value `-1` means the runtime chooses a seed automatically.

Example creating a request with a fixed seed:

```java
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.prompt.Prompt;
import org.springframework.ai.ollama.api.OllamaChatOptions;

OllamaChatOptions options = OllamaChatOptions.builder()
    .model("llama3.2")
    .seed(42)
    .temperature(0.2)
    .build();

Prompt prompt = new Prompt(
    "Explain dependency injection in Spring Boot in three bullet points.",
    options
);

ChatResponse response = chatModel.call(prompt);
String answer = response.getResult().getOutput().getText();
```

If you re-run the same prompt with the same configuration and model on a stable runtime, compare outputs to verify actual reproducibility. Do not rely on seed while neglecting to record the model tag and runtime version.

### 2.2. Seed in the OpenAI Integration

`OpenAiChatOptions` also provides `seed` for supporting models/APIs. OpenAI documentation describes this feature as best-effort: the same seed and parameters can yield more consistent results, though absolute determinism is not guaranteed. Some models or endpoints may not support seed.

Example:

```java
import org.springframework.ai.openai.OpenAiChatOptions;

OpenAiChatOptions options = OpenAiChatOptions.builder()
    .model("MODEL_NAME")
    .seed(42)
    .temperature(0.2)
    .build();
```

Replace `MODEL_NAME` with a model supported by your endpoint and account. If the API returns an invalid parameter error or states that the model does not support seed, remove this option or choose a compatible model per provider documentation.

## 3. Controlling Repetition

Models can repeat a word, phrase, sentence, or topic when generating long text. Some providers offer penalties to reduce the probability of choosing previously generated tokens. Several different mechanisms exist; do not assume names containing "penalty" are equivalent.

### 3.1. Frequency Penalty

`frequencyPenalty` adjusts token probabilities based on how many times that token has already appeared in prior content. In OpenAI-style APIs, positive values reduce the tendency to repeat frequently appearing tokens; negative values can encourage reuse.

This parameter is helpful when answers tend to repeat words or phrases. If set too high, the model may avoid reusing essential terminology, making technical responses inconsistent.

### 3.2. Presence Penalty

`presencePenalty` considers whether a token has appeared at all rather than how many times it appeared. Positive values encourage the model to introduce new content or topics; negative values can encourage continuing to reuse existing tokens.

Presence penalty can help content explore more facets, but setting it too high may cause the answer to drift away from the question or introduce unnecessary topics.

### 3.3. Repetition Penalty

`repeatPenalty` is a runtime-specific option in systems such as Ollama. It adjusts the penalty applied to repeated tokens within a context window defined by `repeatLastN`.

In Ollama, values greater than 1 typically penalize repetition more strongly; values below 1 relax the penalty. The default value is typically 1.1. This is a runtime-specific rule and should not be generalized to other providers.

`repeatLastN` specifies how many recent tokens are considered when applying the repetition penalty. According to Ollama, `0` disables this mechanism, `-1` uses the entire context window, and the default is typically 64.

Comparison table:

| Option | Based On | Typical Goal |
|---|---|---|
| `frequencyPenalty` | How many times a token has appeared | Reduce repetition of frequent tokens |
| `presencePenalty` | Whether a token has appeared or not | Encourage introducing new content |
| `repeatPenalty` | Runtime's repeated-token penalty mechanism | Limit repetition within the evaluated context region |
| `repeatLastN` | Length of recent token window | Define the scope where repetition penalty applies |

Do not turn all penalties up high simultaneously. Their mechanisms can overlap and cause the model to avoid repeating even necessary terminology, class names, JSON keys, or phrases that must stay consistent.

## 4. Configuring Seed and Repetition Penalty with Ollama

### 4.1. Default Configuration via application.yml

In Spring AI 2.1.x, Ollama chat properties reside under `spring.ai.ollama.chat`:

```yaml
spring:
  ai:
    model:
      chat: ollama
    ollama:
      base-url: http://localhost:11434
      chat:
        model: llama3.2
        seed: 42
        repeat-penalty: 1.1
        repeat-last-n: 64
        temperature: 0.2
```

These properties configure defaults for Ollama chat calls. Property names may differ in older release trains; some 1.x versions use the `spring.ai.ollama.chat.options.*` prefix. Do not mix old and new structures in the same configuration.

### 4.2. Overriding Per Request

When a business flow needs a specific seed or repetition penalty, pass `OllamaChatOptions` with the `Prompt`:

```java
import org.springframework.ai.chat.prompt.Prompt;
import org.springframework.ai.ollama.api.OllamaChatOptions;

OllamaChatOptions options = OllamaChatOptions.builder()
    .model("llama3.2")
    .seed(42)
    .repeatPenalty(1.15)
    .repeatLastN(64)
    .temperature(0.2)
    .build();

Prompt prompt = new Prompt(
    "Write a short guide on how to handle NullPointerException errors.",
    options
);

ChatResponse response = chatModel.call(prompt);
```

The values in the example are only starting points for experimentation, not optimal settings for every model. Evaluate on your application's data and tasks.

When calling `ChatModel.call(Prompt)` directly, options set in `Prompt` are typically used as the request's option set and may replace the model's default configuration. If you need to preserve other defaults, start from the model's existing options and create a copy via `mutate()` if supported by the implementation, then modify only the needed fields. With `ChatClient`, per-request option merging behaves differently from direct calls; check the documentation for your version.

## 5. Frequency and Presence Penalty with the OpenAI Integration

The OpenAI integration provides `OpenAiChatOptions` with `seed`, `frequencyPenalty`, and `presencePenalty` for supporting models/APIs.

```java
import org.springframework.ai.openai.OpenAiChatOptions;

OpenAiChatOptions options = OpenAiChatOptions.builder()
    .model("MODEL_NAME")
    .seed(42)
    .frequencyPenalty(0.2)
    .presencePenalty(0.1)
    .temperature(0.2)
    .build();

Prompt prompt = new Prompt(
    "Write a short introductory paragraph about Spring Boot.",
    options
);

ChatResponse response = chatModel.call(prompt);
```

Penalty values in OpenAI-style APIs usually range from -2.0 to 2.0. Check the limits of your specific model and endpoint; do not apply this range to Ollama's `repeatPenalty`.

### 5.1. Using an OpenAI-Compatible Server

Some OpenAI-compatible servers such as vLLM or Ollama expose additional server-specific parameters, such as `repetition_penalty`, `repeat_penalty`, or `top_k`. These parameters are not part of the standard OpenAI contract and have different names depending on the server.

Spring AI's `OpenAiChatOptions` supports `extraBody(Map<String, Object>)` to send extra parameters accepted by the target server:

```java
import java.util.Map;
import org.springframework.ai.openai.OpenAiChatOptions;

OpenAiChatOptions options = OpenAiChatOptions.builder()
    .model("MODEL_NAME")
    .extraBody(Map.of(
        "repetition_penalty", 1.05,
        "top_k", 40
    ))
    .build();
```

Key names must follow the server's exact API. For instance, some vLLM setups use `repetition_penalty`, whereas Ollama's native API uses `repeat_penalty`. Spring AI forwards `extraBody` fields without validating them; the server may reject unsupported parameters or ignore unrecognized ones.

If you use the native Ollama integration, prefer `OllamaChatOptions.repeatPenalty(...)` instead of sending it via `extraBody`. Use `extraBody` when you genuinely need a server-specific parameter through an OpenAI-compatible endpoint.

## 6. Choosing Values and Evaluating Impact

There is no set of seed or penalty values that fits every problem. Start from provider defaults, change one parameter at a time, and evaluate with a representative prompt set.

An experimentation workflow:

1. Select a representative set of task questions, including short questions, long questions, listing requests, and technical content.
2. Save the model, version, prompt, temperature, top-p, top-k, and current options as a baseline.
3. Fix the seed if supported by the provider and use the same inputs for comparison.
4. Change one penalty by a small amount while keeping other parameters unchanged.
5. Evaluate repetition, accuracy, completeness, terminology consistency, and adherence to instructions.
6. Re-run across multiple prompts to avoid overfitting to a single example.
7. Record the chosen configuration along with model/runtime version so measurements can be reproduced.

Evaluate tasks that require intentional repetition separately, such as:

- Source code generation where variable names, class names, and APIs must stay consistent.
- JSON generation with fixed keys or enum lists.
- Technical documentation that must reuse exact terminology.
- Creative content generation, where word repetition can make prose monotonous.
- Document summarization, where terms and proper nouns must be preserved accurately.

Excessively strong penalties can cause the model to avoid required keywords, rename the same concept, or produce unnatural phrasing. For code and structured output, structural correctness matters more than avoiding word repetition.

## 7. Seed and Reproducibility in Testing

Seed is useful when comparing two configurations or reproducing a bug. However, for a test run to be meaningful, record other details as well:

- Provider and endpoint being called.
- Model name, model tag, or revision.
- Spring AI version and runtime/provider version.
- Prompt content, system message, and message ordering.
- Full options: seed, temperature, top-p, top-k, penalties, stop sequences, and token limits.
- Input data, retrieved documents, and tool results if any.
- Execution timestamp and metadata/finish reasons returned by the provider.

Do not log API keys, auth tokens, or sensitive personal data for reproducibility. You can store a configuration identifier, model version, and sanitized prompt according to data policies.

In unit tests, mock `ChatModel` to verify that the application passes the expected options. Integration tests can use a real model/provider in a dedicated environment to evaluate behavior. Seed does not replace mocking because business-logic tests still require fast, deterministic outcomes.

For model evaluation, do not compare output text solely character-by-character. Combine quantitative metrics and content evaluation: unnecessary repetition counts, factual accuracy, structural validity, consistent terminology, and requirement completion.

## 8. Limits and Risks of Advanced Options

- **Unsupported:** the model or endpoint may reject the option or ignore it.
- **Scale differences:** Ollama's `repeatPenalty` does not use the same scale as OpenAI-style `frequencyPenalty` or `presencePenalty`.
- **Non-deterministic outputs:** seed only improves reproducibility where supported by the provider; model/runtime updates can still change outputs.
- **Content side effects:** high penalties can drop essential terminology or corrupt JSON or source code.
- **Option conflicts:** combining strong temperature, top-p, top-k, and penalties can make the token distribution hard to predict.
- **Portability:** provider-specific option classes couple code to a specific integration; re-testing is required when switching providers.
- **Cost and latency:** seed usually does not reduce cost; penalties also do not guarantee shorter answers. Token limits and prompts are what must be measured directly.

Never use seed as a security mechanism or cryptographic source of randomness. If business logic needs secure random values, generate them using an appropriate security library in the application.

## 9. Common Mistakes

| Symptom | Possible Cause | How to Handle |
|---|---|---|
| `.seed(...)` is not recognized | Using common `ChatOptions` or another provider's options class | Use the specialized options class supported by the model integration |
| Provider reports invalid parameter | Model/endpoint does not support seed or penalty | Check documentation and omit unsupported options |
| Results still differ despite identical seed | Model, prompt, runtime, or backend changed | Record full environment and options; do not expect absolute determinism |
| Text becomes unnatural or strained | Penalty set too high | Lower penalty, test one parameter at a time, and evaluate on a broader prompt set |
| JSON or code drops repeated terms | Penalty lowers probability of required keywords | Reduce/disable penalty and validate structured output/schema |
| Repetition penalty has no effect | Wrong property used, wrong endpoint, or model does not support it | Inspect actual transmitted request and provider/runtime docs |
| OpenAI-compatible server ignores extraBody | Wrong key name or server does not support it | Use exact parameter names per server and inspect response/logs |

## 10. Self-Check Questions

1. Which part of token generation does seed affect? Why does seed not guarantee identical outputs every time?
2. Distinguish `frequencyPenalty`, `presencePenalty`, and `repeatPenalty`.
3. Why do `seed` and `repeatPenalty` not belong to the common options of every chat model?
4. How does `repeatLastN` affect the scope of repetition penalty?
5. When using Ollama, why should you configure `OllamaChatOptions` instead of assuming `ChatOptions` has every property?
6. When using an OpenAI-compatible server, what are the benefits and risks of `extraBody`?
7. To reproduce a model bug, what information besides seed needs to be saved?
8. Why can high penalties degrade source code or JSON quality?

## Conclusion

`seed` helps control sampling state and aids reproducibility within what the provider allows. `frequencyPenalty` and `presencePenalty` are common options supported by many chat models with distinct semantics; `repeatPenalty` and `repeatLastN` are examples of Ollama-specific options. Use the proper provider options class, verify model support, change one parameter at a time, and evaluate on real data. To reproduce a result, record the full prompt, model, runtime, and options—not just the seed.

## References

- [Spring AI 2.1.x – Chat Model API and ChatOptions](https://docs.spring.io/spring-ai/reference/api/chatmodel.html)
- [Spring AI 2.1.x – Ollama Chat](https://docs.spring.io/spring-ai/reference/api/chat/ollama-chat.html)
- [Spring AI 2.1.x – OpenAI Chat](https://docs.spring.io/spring-ai/reference/api/chat/openai-chat.html)
- [Spring AI API – OllamaChatOptions](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/ollama/api/OllamaChatOptions.html)
- [Spring AI API – ChatOptions](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/prompt/ChatOptions.html)
- [Ollama API – Generate / Chat options](https://docs.ollama.com/api)
