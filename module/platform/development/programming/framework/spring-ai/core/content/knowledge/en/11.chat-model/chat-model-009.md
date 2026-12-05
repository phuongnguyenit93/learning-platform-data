# Limitations of ChatModel Provider Independence

Spring AI designs the Chat Model API as a common communication layer across many chat services and models. Applications can send a Prompt to ChatModel and receive a ChatResponse without calling the proprietary SDKs of OpenAI, Anthropic, Google GenAI, or Ollama directly. Thanks to this abstraction, changing providers often only requires swapping the starter, connection configuration, and injected bean.

However, this independence has limits. ChatModel standardizes how messages are sent and responses are received; it does not make every model share the same capabilities, parameters, quality, context limits, metadata, or operational behavior. When an application relies on provider-specific options or features that other models do not support, its code and behavior become tied to that choice.

This lesson explains which parts of ChatModel are portable, which parts remain tied to a provider/model, and how to structure an application so providers can be changed at a controlled cost.

## 1. What Does Provider Independence Mean?

In Spring AI, ChatModel is the low-level interface for sending chat requests to a provider. It accepts a Prompt and returns a ChatResponse; this interface also extends StreamingChatModel to support streaming APIs.

Basic flow:

~~~mermaid
flowchart LR
    A[Business service] --> B[ChatModel]
    B --> C[Provider integration]
    C --> D[Model API or runtime]
    D --> C
    C --> E[ChatResponse]
    E --> A
~~~

Business code can depend on ChatModel, Prompt, Message, ChatOptions, and ChatResponse. The provider integration is responsible for translating these portable objects into requests for the specific service and mapping responses back.

That independence has three levels:

1. **API-type independence:** application code calls the same interface and works with the same Prompt/ChatResponse structures.
2. **Partial configuration independence:** portable options can be used across providers, though support levels and interpretation may differ.
3. **Behavioral independence:** whether quality, capabilities, latency, limits, errors, and cost remain the same. This level is not guaranteed simply by using ChatModel.

Spring AI reduces direct reliance on proprietary SDKs and protocols for most standard chat flows. Applications still must evaluate the actual model before switching providers.

## 2. What Is Standardized by ChatModel

ChatModel provides a shared contract for sending prompts and receiving responses. Key components include:

| Component | Common role |
| --- | --- |
| ChatModel | Calls the model synchronously with a Prompt and receives a ChatResponse |
| StreamingChatModel | Receives response chunks as a reactive stream |
| Prompt | Wraps the list of Messages and model call options |
| Message | Represents content and roles such as system, user, assistant, or tool |
| ChatOptions | Portable set of chat options |
| ChatResponse | Wraps Generation candidates and response metadata |
| Generation | Represents a single output candidate and its metadata |

Example of calling a model through the interface:

~~~java
@Service
public class AssistantService {
    private final ChatModel chatModel;

    public AssistantService(ChatModel chatModel) {
        this.chatModel = chatModel;
    }

    public String answer(String question) {
        Prompt prompt = new Prompt(
            List.of(new UserMessage(question))
        );

        ChatResponse response = chatModel.call(prompt);
        return response.getResult()
            .getOutput()
            .getText();
    }
}
~~~

This service does not reference a provider's implementation class. When configuring the Spring context with a different ChatModel, the API call stays the same. In production applications, add checks for empty responses, finish status, and non-text outputs before returning the result.

For streaming, the same abstraction allows receiving a Flux of ChatResponse:

~~~java
public Flux<ChatResponse> streamAnswer(String question) {
    Prompt prompt = new Prompt(
        List.of(new UserMessage(question))
    );
    return chatModel.stream(prompt);
}
~~~

A uniform API shape allows the service to work with a common data stream. Time to first chunk, chunk splitting, per-chunk metadata, subscription cancellation, and actual streaming capability still need verification per integration and model.

## 3. Portable ChatOptions vs. Provider-Specific Options

ChatOptions defines a common set of parameters such as model, temperature, maxTokens, topP, topK, frequencyPenalty, presencePenalty, and stopSequences. It serves as the shared interface for configuring generation behavior.

Example:

~~~java
ChatOptions options = ChatOptions.builder()
    .model("model-id")
    .temperature(0.2)
    .maxTokens(500)
    .build();

Prompt prompt = new Prompt(
    List.of(new UserMessage("Summarize Spring Boot in three points.")),
    options
);

ChatResponse response = chatModel.call(prompt);
~~~

This snippet uses only common fields of ChatOptions. However, the same property name does not guarantee identical handling across every provider. A model may ignore a parameter, enforce different value ranges, or support it with different semantics.

Provider integrations also provide their own options classes, such as OpenAiChatOptions, AnthropicChatOptions, or MistralAiChatOptions. These can expose additional fields absent from portable ChatOptions, such as seed, logit bias, response format, or provider-specific reasoning settings.

| Choice | Advantages | Trade-offs |
| --- | --- | --- |
| Portable ChatOptions | Easy to reuse and swap providers | Covers only common parameters; support still varies by model |
| Provider-specific options | Full access to provider-specific features | Configuration code depends on provider classes and semantics |
| Configuration via application properties | Separates config from source code, convenient per environment | Property names and structure still follow the provider |

Keep portable ChatOptions in the business layer. If a feature needs provider-specific options, translate from business configuration to provider options inside the integration layer. Avoid having domain services accept or return OpenAiChatOptions or AnthropicChatOptions.

Note on option merging: when calling ChatModel.call(Prompt) or stream(Prompt) directly, a Prompt with options is used in place of the model's default options. To use the model's defaults, construct a Prompt without options. When using ChatClient, the options API provides customizer/delta mechanisms to override part of the default values. Verify the semantics of the Spring AI version in use before relying on configuration merging.

## 4. Differences That Remain Provider- and Model-Dependent

### 4.1. Model Capabilities

A single provider can offer many models with different feature sets. A text model may not accept images; a multimodal model may accept images but not process audio; another model may support video or documents.

Capabilities to verify include:

- Streaming and chunk formats.
- Tool/function calling.
- Structured output or native JSON Schema.
- Images, audio, video, and documents.
- Context windows and output token limits.
- Embeddings, reranking, or moderation if the application needs models beyond chat.
- Reasoning or provider-specific metadata.

Do not conclude a model supports a feature merely because another model from the same provider supports it. Verify the exact model id, API version, and configured integration.

### 4.2. Parameters and Interpretation

Temperature, topP, topK, and maxTokens are familiar names, yet providers may have different valid ranges, defaults, or limits. Some models do not support sampling controls or disallow changing certain parameters.

When switching models, check:

1. Is the parameter supported by the provider?
2. Is the valid value range the same?
3. Does the max token setting correspond to input limits, output limits, or the combined total?
4. Does the model silently ignore the parameter without raising an error?
5. Do results change noticeably even when the configuration stays the same?

Do not assume a temperature of 0 produces strictly deterministic outputs. Model versions, prompts, backends, and other factors can still cause outputs to vary.

### 4.3. Structured Output

Spring AI can instruct the model to return content matching a schema and convert the response into a DTO through ChatClient. Application-layer conversion reduces reliance on a single provider's proprietary JSON format.

However, structured output has two distinct forms:

- **Spring AI-layer conversion:** the application instructs the model to produce JSON and parses it into a Java type. This is portable, though the model can still return schema-invalid output.
- **Native structured output:** the provider accepts a schema or response format at the API level and enforces constraints server-side. Support depends on the provider and model.

If the application requires structured results, parse and validate the DTO after receiving the response. When using native structured output, verify that the target provider/model supports the required schema mode. Do not treat successful deserialization as proof that the data is valid for business logic.

### 4.4. Tool Calling

Tool calling can be expressed via portable abstractions, but loop execution depends on the API and Spring AI version.

In Spring AI 2.1, calling ChatModel directly with tool definitions returns a response containing tool call requests. ChatModel does not execute tools on its own and does not automatically call the model again. The caller must inspect tool calls, verify permissions, execute the tools, and send the updated history back to the model.

With ChatClient, ToolCallingAdvisor can manage the tool-calling loop and compose with other advisors. This makes ChatClient suitable for most chat, RAG, and assistant applications. Use ChatModel directly when the application needs to control its own orchestrator or build low-level infrastructure.

Do not assume tool-calling code from Spring AI 1.x behaves identically in 2.x. Read the upgrade notes when upgrading versions.

### 4.5. Multimodality and Message Parts

Spring AI's Message API can represent text, media, tool calls, tool results, and other content parts. Being able to pass a MediaPart through the portable abstraction does not mean every model accepts every media type.

Verify MIME formats, sizes, image counts, file limits, data transfer methods, and supported modalities. A model may accept images but not video; one integration may support PDFs while another requires the application to extract text beforehand.

### 4.6. Metadata and Provider-Specific Payloads

ChatResponse and Generation expose common metadata, but providers can return additional provider-specific fields. For example, finish reasons, usage, model identifiers, refusal markers, or reasoning details may differ.

In newer APIs, some reasoning content may carry a provider-bound OpaquePayload. The model that produced the payload may require the application to send it back intact on the next turn. Another provider may ignore that payload. Consequently, conversation history can be moved between providers at the common message level, without guaranteeing all metadata or provider-specific content retains its meaning.

If the application needs auditing or cost tracking, normalize fields with shared meaning in the integration layer and keep provider-specific data in an extended metadata area.

### 4.7. Errors, Retries, and Observability

Providers can use different error codes and exception types for:

- Authentication failures or missing permissions.
- Quota exhaustion or rate limits.
- Invalid requests.
- Nonexistent or unavailable models.
- Timeouts, network errors, or service outages.
- Content refusals or policy restrictions.

Spring AI and underlying libraries can provide retries or observability, yet how providers report usage, status, traces, and errors still differs. Do not retry every exception. Retries should apply only to transient errors, with bounded attempts, backoff, overall timeouts, and cost awareness.

## 5. ChatModel and ChatClient at the Provider Boundary

ChatModel is the low-level interface for sending a Prompt and receiving a ChatResponse. It fits when direct request/response control or a custom orchestrator is needed.

ChatClient is the application-level fluent API. It simplifies building prompts, setting defaults, and composing advisors for memory, retrieval, observability, or tool calling. For typical chat apps, ChatClient is usually the more convenient entry point.

~~~mermaid
flowchart TD
    A[Business service] --> B[ChatClient or application port]
    B --> C[Portable Prompt / ChatOptions]
    C --> D[ChatModel]
    D --> E[Provider adapter]
    E --> F[Cloud API or local runtime]
    F --> E
    E --> G[Portable ChatResponse + metadata]
    G --> B
    B --> H[Validation and domain mapping]
~~~

To keep boundaries clear:

- The domain knows only business requests and application result types.
- Application services invoke an internal port or gateway.
- The Spring AI adapter maps the port to Prompt, ChatOptions, and ChatResponse.
- Provider-specific options and error mapping stay inside the adapter.
- Provider/model selection configuration lives in the deployment or Spring configuration layer.

## 6. Designing a Gateway to Bound Dependencies

For applications with multiple AI features, define an internal interface representing the business need:

~~~java
public interface SupportAssistant {
    SupportAnswer answer(SupportQuestion question);
}
~~~

Implementation using Spring AI:

~~~java
@Service
public class SpringAiSupportAssistant implements SupportAssistant {
    private final ChatModel chatModel;

    public SpringAiSupportAssistant(ChatModel chatModel) {
        this.chatModel = chatModel;
    }

    @Override
    public SupportAnswer answer(SupportQuestion question) {
        Prompt prompt = new Prompt(List.of(
            new SystemMessage(
                "You are a support assistant. Answer concisely and clearly state when facts are missing."
            ),
            new UserMessage(question.text())
        ));

        ChatResponse response = chatModel.call(prompt);
        String text = response.getResult().getOutput().getText();

        return new SupportAnswer(text);
    }
}
~~~

This is a minimal example illustrating the boundary. Production applications must validate responses, handle tool calls/refusals, timeouts, errors, and schemas. When switching providers, the adapter can remain unchanged if only portable APIs are used; if a provider-specific feature is needed, changes stay confined to configuration or the adapter implementation.

Avoid creating a gateway so generic that it loses business meaning. Methods such as answerSupportQuestion, summarizeDocument, or classifyTicket are usually easier to control and test than a single method taking an arbitrary map.

## 7. Switching Providers Without Rewriting the Whole Application

A provider switch typically requires the following steps:

1. Select the target model and verify mandatory features.
2. Swap the starter dependency and provider configuration in the deployment environment.
3. Configure credentials, endpoint, model id, and request limits.
4. Map portable ChatOptions and remove or replace provider-specific options.
5. Re-verify prompts, message roles, tool calling, and structured output.
6. Run contract tests and evaluation tests on a representative dataset.
7. Compare quality, latency, throughput, usage, errors, and cost.
8. Roll out in a controlled manner and keep the ability to roll back to the previous configuration.

If application code uses only portable abstractions, switching providers may require no changes to domain services. However, behavior must still be re-evaluated because the same prompt does not guarantee equivalent outputs.

## 8. Falling Back Between Providers Is Not Always Safe

You can configure a backup model when the primary provider fails. However, fallback should not be treated as simply swapping a URL.

Before routing a request to a fallback provider, verify:

- Is the request's data permitted to be sent to that provider?
- Does the fallback model support the required modalities and tools?
- Are the schema, token limits, and refusal handling compatible?
- Do outputs from the fallback model meet quality thresholds?
- Do retries or fallbacks push cost and latency over budget?
- Must users be notified or must the model that handled the request be logged?

For sensitive operations, failing closed or escalating to an operator may be preferable to automatically routing to another provider. Fallback must be a controlled business policy.

## 9. Testing Portability

No single unit test proves an application is portable. Test across multiple layers:

| Test type | What to verify |
| --- | --- |
| Domain service unit tests | Service calls the right port, validates results, and enforces business rules |
| Adapter tests | Prompt, messages, options, and responses are mapped accurately |
| Provider contract tests | Target model supports streaming, tools, media, and required options |
| Evaluation tests | Answer quality, schema adherence, citations, and human-edit rate |
| Resilience tests | Timeouts, rate limits, retries, fallbacks, and stream cancellation |
| Cost/performance tests | Latency, token usage, throughput, and cost under expected load |

Unit tests should mock ChatModel or the gateway to test logic without network calls. Provider contract tests should run against each supported provider/model. Evaluation tests use representative prompts and datasets rather than exact string comparisons because models are non-deterministic.

Maintain a capability matrix by task:

| Task | Minimum requirements | How to verify |
| --- | --- | --- |
| Text Q&A | System/user messages, token limits | Check quality and language |
| Streaming | Chunks, cancellation, mid-stream errors | Measure time to first chunk and total duration |
| DTO extraction | JSON/schema, parser, and validation | Test valid schemas and malformed data |
| Tool calling | Send tool schema and process results | Test permissions, arguments, multi-turn loops |
| Images/documents | Media types and payload limits | Test real files by MIME/size |
| Fallback | Data policy and backup model capability | Simulate failures and verify routing path |

## 10. Checklist Before Committing to Multi-Provider Support

- [ ] Domain does not reference provider-specific options or exception classes.
- [ ] Clear adapter/gateway exists for model calls.
- [ ] Provider configuration, model id, and credentials stay outside the domain.
- [ ] Used ChatOptions have been verified on each model.
- [ ] Streaming, tool calling, structured output, and media have been tested individually.
- [ ] Provider-specific metadata is stored in an extended area rather than forced into misleading common fields.
- [ ] Error mapping and per-error-category retry policies are in place.
- [ ] Fallbacks comply with data, quality, and cost policies.
- [ ] Contract tests and evaluation tests exist for each deployed model.
- [ ] Provider/model/version can be identified in logs and traces without exposing sensitive data.

## 11. Conclusion

ChatModel gives basic communication with chat models a unified Java contract. This reduces direct SDK coupling and allows switching providers with fewer changes in application code.

Limitations emerge when applications need provider-specific features, specialized parameters, or rely on model-specific behavior. Therefore, portability must be engineered through domain boundaries, adapters, configuration, and per-provider test suites. Using ChatModel is the foundation for reducing coupling; testing actual capabilities and behavior determines whether switching is safe.

## 12. References

- [Spring AI Reference — Chat Model API](https://docs.spring.io/spring-ai/reference/api/chatmodel.html): ChatModel contract, Prompt, ChatOptions, ChatResponse, and message parts.
- [Spring AI Reference — Chat Models Comparison](https://docs.spring.io/spring-ai/reference/api/chat/comparison.html): comparison of modalities, tool calling, streaming, retries, observability, and structured output by integration.
- [Spring AI Reference — Prompt Engineering Patterns](https://docs.spring.io/spring-ai/reference/api/chat/prompt-engineering-patterns.html): portable ChatOptions and model-specific options.
- [Spring AI Reference — ChatModel Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools/chatmodel-tool-calling.html): tool-calling behavior at the ChatModel layer and execution loops.
- [Spring AI Reference — Choosing a Model Provider](https://docs.spring.io/spring-ai/reference/get-started/choose-provider.html): switching providers and using multiple models.
- [Spring AI Upgrade Notes](https://docs.spring.io/spring-ai/reference/upgrade-notes.html): API and behavioral changes across versions.

Details regarding tool calling, options, and metadata in this article are based on Spring AI 2.1.0. If your project uses the 1.x line or another version, consult the Javadocs and upgrade notes before applying.
