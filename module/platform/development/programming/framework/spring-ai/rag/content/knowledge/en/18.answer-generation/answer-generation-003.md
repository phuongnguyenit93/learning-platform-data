# Adapting Model Options to Provider Capabilities

## Why Can't One Option Set Be Used for Every Model?

Spring AI provides shared abstractions so applications can invoke multiple `ChatModel`s through a uniform programming model. However, abstractions do not give every provider and every model the same capabilities. One model may support `temperature` and `topP`; another may fix its generation behavior or reject certain parameters. One provider may support structured output via JSON Schema, tool calling, and streaming, while another model supports only a subset.

If an application sends the exact same set of options to every model, three types of issues can occur:

- The provider rejects the request because a parameter is unsupported or invalid for the selected model.
- The provider ignores an option, causing actual behavior to differ from what the application expects.
- Two models accept the same parameter but interpret or bound it differently, shifting quality, latency, and cost.

Therefore, the application must distinguish **Spring AI common options** from **provider-specific options**, and manage capabilities per concrete model. Parameter choices must be based on provider documentation, integration version, and actual testing.

In the **SPRING_AI_RAG** module, `ChatModel` generates answers based on the question and retrieved `Document`s. Model configuration affects faithfulness to evidence, output format, tool calling ability, response time, and token cost. A configuration suited for RAG answers may differ from one used for query rewriting, question classification, or summarization.

## Three Layers to Distinguish

When configuring generation, separate three layers:

1. **Provider and model capabilities:** features the model actually supports, such as `temperature`, output token limits, tool calling, JSON output, streaming, or multimodal inputs.
2. **API options:** fields that the Spring AI adapter allows passing to the provider, including common options and provider-specific extension fields.
3. **Application policy:** limits and values the product permits for each task, environment, and budget.

The presence of a property in an options class does not prove every model from that provider supports that property. Similarly, provider documentation stating a model supports a feature does not mean the adapter in your Spring AI version maps that feature completely.

A configuration can be type-valid in Java yet invalid for a specific model. Verify the entire path: model ID, provider, SDK/adapter version, serialized options, and service-side capabilities.

## Common Options vs. Provider-Specific Options

Spring AI provides the `ChatOptions` abstraction to represent common generation parameters. Common options help keep application code less tied to a specific provider. When specific features are needed, the application can use provider-specific options classes, such as `OpenAiChatOptions` or the options class for the integrated provider.

| Group | Examples | How to Choose |
|---|---|---|
| Common options | `model`, `temperature`, `topP`, output limits, stop sequences if supported by the adapter | Use when provider and model support the same semantics |
| Provider-specific options | reasoning effort, response format, seed, penalties, or API-specific parameters | Use the provider's options class and verify per concrete model |
| Model capabilities | tool calling, JSON Schema, streaming, vision/audio, reasoning | Check allowed model lists and version-specific capabilities |
| Application policy | `topK` context, language, token budget, timeout | Manage at the application layer; do not assume these are `ChatModel` parameters |

Do not try to force every provider-specific option into a superficial common abstraction. If a task depends on a specialized feature, explicitly declare which provider/model that task uses and verify capabilities before sending requests.

## Common Generation Parameters

### Temperature

`Temperature` controls randomness during token selection. Lower values generally produce more consistent outputs; higher values can produce more varied phrasing. Valid ranges and practical effects depend on the provider and model.

For RAG requiring answers closely grounded in documents, you can start with a low temperature if the model supports it. However, low temperature does not guarantee an answer is accurate or grounded. Retrieval quality, prompts, the model, and citation verification still determine reliability.

Some reasoning or specialized models may not allow changing temperature, or may only support a fixed value. In those cases, do not send this field merely because the application's shared configuration includes it.

### Top P

`Top P` restricts the candidate token set based on cumulative probability. It is a different way to adjust sampling than temperature. Not every provider recommends modifying both `temperature` and `topP` simultaneously; some APIs require adjusting only one of the two or enforce specific rules.

Use the model's default value as a baseline and change it only when an evaluation suite shows improvement. Do not copy the same `topP` value to another model without checking semantics and valid ranges.

### Output Token Limits

Limiting output tokens controls answer length and cost. Parameter names may vary across APIs and models, such as general token limits or completion token limits. Some models have separate limits, some count reasoning tokens, or impose constraints between input and output.

Distinguish between:

- **Context window:** total input and output tokens the model can process within its limit.
- **Output token limit:** token limit the model is allowed to generate for a response.
- **RAG context budget:** portion of tokens the application reserves for the question, instructions, and retrieved documents.

Do not set the output limit equal to the entire context window. The application must leave room for system instructions, history, document context, and the answer itself. When a model or API changes the token limit field name, use the property supported by the provider in your adapter version.

### Stop Sequences

Some providers allow stopping generation when the model produces a specific string. Stop sequences can be useful for simple output formats, but they can truncate content if that string legitimately appears in an answer or code block. Avoid generic delimiters like newlines or brackets if they frequently appear in content.

For JSON or structured output, prefer supported response format/schema mechanisms rather than relying on stop sequences to enforce formatting.

### Penalties and Seed

Some APIs support frequency penalty or presence penalty to adjust token/topic repetition; some APIs support `seed` to improve reproducibility under certain conditions. These options are not universal and may be ignored or fail to guarantee identical outputs across runs.

Do not use penalties to mask prompt repetition issues or context containing duplicate chunks. Address deduplication and context structure first. `Seed` is useful for some comparative experiments, but should not be treated as an absolute reproducibility guarantee when models receive provider-side updates.

## Specific Capabilities to Verify

Beyond sampling parameters, a RAG application needs to verify model-level capabilities:

| Capability | Verification Question | Application Impact |
|---|---|---|
| Tool calling | Can the model emit schema-compliant tool calls and does the provider adapter support it? | Enables tool invocation or system queries |
| Structured output | Is JSON mode or JSON Schema supported? | Produces structured, easily verifiable responses |
| Streaming | Is token streaming supported and mapped properly by the adapter? | Displays partial results incrementally |
| Multimodal input | Does it accept images, audio, or other data types? | Processes documents containing images or speech |
| Multimodal output | Can it generate audio or non-text content? | Expands response types |
| Context window | What is the effective input limit? | Determines how many chunks and history fit |
| Reasoning controls | Are there effort parameters or reasoning modes? | Tunes latency, cost, and processing depth |
| Metadata/usage | Does it return usage, finish reason, and model identifier? | Tracks cost and diagnoses responses |

A feature can depend on both provider and model ID. For instance, one provider offers many models, yet only some support vision or tool calling. Maintain capability profiles per model, not merely by provider name.

## Using Provider-Specific Options in Spring AI

When using the OpenAI integration, an application can configure `OpenAiChatOptions` to set fields exposed by the adapter. The following example illustrates choosing a model and temperature for a model verified to support sampling:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.openai.OpenAiChatOptions;

// chatClient was created from an OpenAI ChatModel.
OpenAiChatOptions options = OpenAiChatOptions.builder()
        .model("gpt-4.1-mini")
        .temperature(0.2)
        .build();

String answer = chatClient.prompt()
        .options(options)
        .system("""
            Answer based on the provided evidence.
            If documents are insufficient, clearly state what is undetermined.
            """)
        .user(question)
        .call()
        .content();
~~~

This follows the OpenAI adapter's API style; the model ID and parameters must be checked against the actual model in use. If a model does not support `temperature` or the current provider API requires a different output limit field, omit or replace the corresponding field. Do not treat this example as a universal option set for all OpenAI models.

For other providers, use the options class provided by that integration. Exact class names, packages, builders, and fields depend on the dependency. If the application needs to keep providers swappable, isolate options construction in a dedicated factory or strategy rather than scattering provider-specific classes across controllers and business services.

## Separating Configuration by RAG Task

A RAG application often has multiple distinct generation tasks. You do not have to use the same model and options for all of them:

| Task | Goal | Configuration Direction |
|---|---|---|
| Document-grounded answering | Stick to evidence, clear presentation, with citations | Low temperature if supported; output limit tailored to question type |
| Query rewriting | Preserve intent and produce a short, standalone query | Short output; verify entities and conditions |
| Document summarization | Cover main ideas without dropping conditions | Sufficiently large context/output within model limits |
| Question classification | Stable labels, clear schema | Structured output if supported; short response |
| Metadata extraction | Structured and easily verifiable results | JSON Schema or constrained format if supported |
| Tool calling | Select and invoke tools per schema | Model with tool calling; server-side tool restrictions |

Separate `ChatClient` or `ChatModel` instances can be configured per task group. This gives control over model, timeout, options, and budget by objective. Even if a single model serves multiple tasks, maintain separate per-task policies and pass only parameters supported by that model.

## Building Policies and Options Factories

Instead of accepting arbitrary model names or parameters from requests, the application should use administrator-configured profiles. A profile defines the provider, model ID, allowed capabilities, and parameter bounds.

Example internal structure:

~~~java
public record GenerationProfile(
        String provider,
        String model,
        boolean supportsTemperature,
        boolean supportsTopP,
        double defaultTemperature,
        int maxOutputTokens) {
}
~~~

A factory can check the policy before creating options:

~~~java
import org.springframework.ai.chat.prompt.ChatOptions;
import org.springframework.ai.openai.OpenAiChatOptions;

public class OpenAiOptionsFactory {

    public ChatOptions forAnswer(GenerationProfile profile) {
        OpenAiChatOptions.Builder builder = OpenAiChatOptions.builder()
                .model(profile.model());

        if (profile.supportsTemperature()) {
            builder.temperature(profile.defaultTemperature());
        }

        return builder.build();
    }
}
~~~

Builder types and options construction must match your Spring AI version. The example uses OpenAI-specific options to illustrate the strategy; a factory for another provider should use the corresponding class. In practice, capability profiles should be defined from verified configuration—never let clients declare `supportsTemperature` or `supportsTopP` flags themselves.

If a model does not support a parameter, the factory should omit that parameter or reject invalid profiles per application policy. Do not send unsupported parameters hoping the provider will ignore them. If the provider silently ignores them, generation behavior can deviate from expectations without a clear error.

## Default Configuration and Per-Request Overrides

Default values can be set in Spring Boot configuration per provider. When a task requires different values, the application can pass corresponding options to the `ChatClient` prompt if the adapter supports it.

Clearly establish:

- Which values belong in deployment configuration.
- Which values are fixed in the task profile.
- Which values are allowed to vary per request.
- Min/max bounds and defaults when the client sends no parameters.
- How to handle requests asking for features unsupported by the model.

For example, a UI might let users choose answer length as "short", "medium", or "detailed". The server maps this choice to a predefined output token budget. Do not let clients pass an arbitrary token number exceeding the budget. Likewise, do not let end users choose endpoints or API keys.

When using a singleton `ChatClient`, avoid mutating default options on the shared object before each request. Create immutable options for the current call and pass them via `PromptSpec`. This prevents concurrent requests from overwriting each other's settings.

## Verifying Compatibility Before Putting a Model Into Use

Maintain a capability matrix alongside deployment configuration. For every allowed model, record:

- Exact provider and model ID.
- Spring AI adapter and SDK versions.
- Supported features: sampling, structured output, tool calling, streaming, multimodal.
- Input/output token limits and rate limits.
- Mandatory, forbidden, or fixed-value parameters.
- Timeouts, quotas, and cost budgets.
- Most recent verification date and smoke test result.

A verification workflow may include:

1. Validate configuration and model ID on startup.
2. Send a smoke test request containing no sensitive data.
3. Verify the provider accepts the expected options.
4. Check that the response has the expected format, finish reason, and usage metadata.
5. Test streaming or tool calling separately if the task requires them.
6. Record latency and errors per model.
7. Enable the profile for production use only after checks pass.

You do not need to invoke every feature on every health check. Smoke tests should run at deployment or when configuration/models change; periodic health checks should be lightweight and bounded.

## Evaluating Quality When Changing Options

Changing a parameter can affect accuracy, length, consistency, and cost. Evaluation should use a representative RAG question set while holding corpus, embeddings, retriever, context, and prompt constant when comparing options.

Metrics to track:

| Metric | Meaning |
|---|---|
| Answer correctness | Is the answer accurate relative to evidence and the request? |
| Groundedness | Are statements supported by the context? |
| Citation accuracy | Do citations point to real sources and support the statements? |
| Format validity | Is the JSON or output schema valid? |
| Refusal/abstention quality | Does the model state clearly when evidence is missing? |
| Output tokens | Output length and cost |
| Latency | Time to first token and total duration |
| Provider error rate | Rate of requests rejected due to options or model capability |

Test one change at a time or use a small controlled matrix. Changing model, temperature, prompt, and `topK` simultaneously makes it hard to tell which factor altered quality. Save the model ID and effective options with the evaluation run so results can be reproduced within what the provider allows.

## Handling Models That Do Not Support a Parameter

If a provider returns an unsupported parameter or invalid request error:

1. Identify the actual model ID and provider that received the request.
2. Inspect the serialized options fields sent out.
3. Cross-check model/API documentation against the adapter version.
4. Remove or adjust parameters per the approved capability profile.
5. Re-run the smoke test and task evaluation suite.
6. Record the change in the capability matrix.

Do not automatically retry the same request multiple times. Invalid parameter errors are usually fixed configuration errors, not transient failures. Also avoid silently switching to another model if the fallback model has different data policies, quality, or cost. Fallbacks must be explicitly configured and observable.

## Security and Cost Control

Model options can affect where data is processed and what costs are incurred. Endpoints, providers, model IDs, and credentials must come from trusted server configuration. Never allow users to input arbitrary endpoints or pass API keys via prompts.

Limits to enforce:

- Allow only model IDs on an allowlist per task and environment.
- Cap output tokens, timeouts, concurrency, and rate limits.
- Cap RAG context before calling the model.
- Enable tool calling only for authorized tasks and tools; verify permissions server-side before execution.
- Never send sensitive data to unapproved providers.
- Never log API keys, authorization headers, or full sensitive prompts.
- Track usage metadata, model ID, latency, and provider errors using labels with reasonable cardinality.

`Temperature` or `topP` is not a security mechanism. Prompting the model not to leak data also does not replace authorization. Document access permissions must be enforced at the retrieval layer; tool invocation permissions must be verified on the server.

## Common Pitfalls

**Using identical options across all providers.** A provider or model may not support a field. Use capability profiles and dedicated options when needed.

**Assuming an options class field means the model supports it.** The adapter might accept the property while the underlying API/model rejects or ignores it. Test with the specific model ID.

**Setting low temperature and assuming the answer is guaranteed correct.** Deterministic sampling does not replace evidence and groundedness evaluation.

**Increasing output tokens to fix incomplete answers.** The cause may be missing context, unclear prompts, or model noncompliance. Inspect retrieval and prompts before raising the token budget.

**Sending sampling parameters to reasoning models that disallow them.** Omit parameters per the capability profile or use settings allowed by the model.

**Swapping models without checking structured output/tool calling.** Tasks may receive schema-invalid responses or fail to invoke tools as expected. Test each capability separately.

**Letting clients choose models and endpoints.** This can cause unexpected costs, use out-of-policy providers, or send data to unapproved locations. Enforce server-side allowlists and profiles.

**Retrying unsupported parameter errors repeatedly.** This is a configuration error. Fix the options and re-test instead of resending the same request.

## Takeaways

Spring AI provides common `ChatOptions` and provider-specific options classes, yet actual behavior still depends on the model ID, API, and adapter version. Manage capability profiles per model, select parameters such as `temperature`, `topP`, output token limits, and stop sequences only when supported, and verify tool calling, structured output, streaming, and multimodal features separately. Separate policies by RAG task, pass options per request without mutating shared state, enforce model and budget limits on the server, and verify with smoke tests alongside evaluations of quality, citations, latency, and cost.
