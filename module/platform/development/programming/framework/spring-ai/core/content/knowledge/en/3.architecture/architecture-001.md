# Model, ModelRequest, ModelResponse, and ModelOptions Abstractions

Spring AI defines a common contract for applications to send data to an AI model and receive results back. That contract is organized around four abstractions: **`Model`** performs the invocation, **`ModelRequest`** describes the input, **`ModelOptions`** represents the control options, and **`ModelResponse`** standardizes the output. With this separation, business code can work with familiar Java types while each provider's integration takes responsibility for converting to its proprietary protocol.

These four abstractions belong to the foundation of Spring AI Core. They are not limited to text conversations: the same design pattern is also used for embeddings, image generation, content moderation, speech-to-text, and text-to-speech. Understanding the relationships among them lets us read Spring AI APIs, know what data needs to be created, which options to configure, and what information to inspect after the model responds.

The generic signatures in this article illustrate the Spring AI 2.0.x API. Some earlier versions may differ in generic parameters, packages, or accessors; when applying them to a project, verify against the dependencies and Javadoc of the exact version in use.

## 1. The Big Picture

A model invocation can be read as a three-part contract: the request carries content and options; the model processes the request; the response carries the results along with metadata.

```mermaid
flowchart LR
    A[Spring Boot Application] --> B[Model]
    B --> C[Provider integration]
    C --> D[Provider / runtime API]
    D --> C
    C --> B
    B --> E[ModelResponse]
    A -. creates .-> F[ModelRequest]
    F -. contains .-> G[Instructions]
    F -. contains .-> H[ModelOptions]
    E --> I[ModelResult]
    E --> J[ResponseMetadata]
    A --> E
```

In the diagram, `ModelRequest` and `ModelOptions` are data prepared by the application. `Model` is the abstraction that invokes the model. A provider-specific implementation converts the request into the format required by the AI service, sends it over the network or to an internal runtime, and converts the result into a `ModelResponse`. The application receives standardized Java types instead of having to manually parse each service's custom JSON.

The four components answer four different questions:

| Abstraction | Role | Question to Answer |
|---|---|---|
| `Model` | Execution contract | How do we invoke the model? |
| `ModelRequest` | Input contract | What content or instructions need to be sent? |
| `ModelOptions` | Options contract | How do we want to control the inference process? |
| `ModelResponse` | Output contract | What results and metadata did the model return? |

## 2. `Model`: The General Model Invocation Contract

`Model` is a generic interface representing the operation of invoking an AI model. Instead of defining a separate method for each provider, Spring AI uses generics to bind a request type to its corresponding response type.

Excerpt of the generic API signature:

```java
public interface Model<
        TReq extends ModelRequest<?>,
        TRes extends ModelResponse<?>> {

    TRes call(TReq request);
}
```

`TReq` is the request type that the model accepts; `TRes` is the response type that the model returns. The generic constraints ensure that the request follows the `ModelRequest` contract and the response follows the `ModelResponse` contract. As a result, an `EmbeddingModel` cannot accidentally accept a chat `Prompt` if the request types are incompatible.

An implementation may represent a model served via a cloud API, a gateway, or a runtime running in internal infrastructure. `Model` does not dictate HTTP endpoints, API keys, or the provider's JSON structure. Those details belong in the specific integration.

### 2.1. Why Use Generics?

AI tasks require different input and output data. Chat requires a list of messages and returns conversational generations; embedding takes text or documents and returns vectors; image generation takes image creation instructions and returns image information. If every task used a single `String` type, the application would have to define its own data conventions and would struggle with compile-time type checking.

Generic types allow Spring AI to express clear relationships:

- A chat model accepts a `Prompt` and returns a `ChatResponse`.
- An embedding model accepts an embedding request and returns an `EmbeddingResponse`.
- An image generation model accepts an `ImagePrompt` and returns an `ImageResponse`.
- Audio or moderation models have specialized request and response types.

As a result, the common API maintains consistency without losing the specific structure of each task.

### 2.2. `call` and Synchronous Processing

`call(request)` represents a synchronous invocation: the application sends a request and receives a response when the operation completes. For chat, this invocation style is suitable when the application needs the full answer before continuing processing.

Spring AI also has a separate streaming abstraction. `StreamingModel` allows receiving a stream of response chunks instead of waiting for the entire result. This is an alternative organization of the same request contract, useful when displaying content incrementally to the user. Each chunk may contain only part of the result, so a single chunk should not be treated as if it were always the final response.

## 3. `ModelRequest`: Encapsulating Input

`ModelRequest<T>` describes the data needed to invoke a model. `T` represents the instructions or input type of the task. Besides instructions, the request can also carry `ModelOptions` to customize how the model processes the input.

Excerpt of the contract:

```java
public interface ModelRequest<T> {

    T getInstructions();

    ModelOptions getOptions();
}
```

`getInstructions()` returns the main content that the model needs to process. This content depends on the task type: conversation may be a list of messages; another task may take text, documents, multimodal content, or image generation instructions.

`getOptions()` returns the request's options group. This value can be `null`, meaning the request does not specify custom options and the implementation can use the model's default configuration. The merging rules between default options and per-request options may depend on higher-level abstractions and the specific integration.

### 3.1. A Request Is Not an HTTP Request

`ModelRequest` is a Java object in the application. It is not synonymous with `HttpRequest`, does not contain full network headers out of the box, and does not force the application to manually construct JSON according to the provider's API.

The provider integration reads the content and options from the request, checks for support, and converts them into the target service's native structure. When the response comes back, the integration maps the data back into Spring AI types. This is the boundary that keeps business code decoupled from external protocols.

### 3.2. Example: `Prompt` as a `ModelRequest`

In the chat API, `Prompt` is the concrete request type. It encapsulates a list of `Message` objects along with chat options if provided.

```java
import org.springframework.ai.chat.prompt.Prompt;
import org.springframework.ai.chat.messages.SystemMessage;
import org.springframework.ai.chat.messages.UserMessage;
import java.util.List;

Prompt prompt = new Prompt(List.of(
    new SystemMessage("You are an assistant explaining Java concepts."),
    new UserMessage("Explain generic interfaces with a short example.")
));
```

A prompt can consist of multiple messages with different roles, such as system, user, and assistant. Thanks to this, the request preserves the conversation structure instead of concatenating all content into a single role-less string.

## 4. `ModelOptions`: Customizing Model Behavior

`ModelOptions` is a marker interface for options that can be passed to a model. It establishes a common type for requests to hold related configurations, while each task can define a specialized set of options.

```java
public interface ModelOptions {
}
```

`ModelOptions` itself does not impose a list of properties such as `temperature` or `maxTokens`. Specialized interfaces or classes define the properties that a model type supports. For example, `ChatOptions` extends `ModelOptions` and can represent model id, temperature, token limits, top-p, top-k, or stop sequences.

### 4.1. Why Are Options Separated from Instructions?

Instructions describe the content to be processed; options describe how the model should process that content. Separating the two parts lets the application change how results are generated without having to modify the prompt content.

For example, the same question can be sent with a configuration prioritizing stable answers or one allowing more diverse output. The question content stays the same, while the options can vary.

Some common groups of options:

| Option Group | Meaning | Notes |
|---|---|---|
| Model or deployment | Select the model/deployment to invoke | Accepted names are determined by the provider |
| `temperature` | Adjusts the level of randomness during generation | Not all models support or interpret this the same way |
| `topP`, `topK` | Controls how the next token is selected | Ranges and support depend on the model |
| `maxTokens` | Limits the amount of output tokens | Field names and limits may vary by provider |
| Stop sequences | Sequences that can cause generation to stop | Not all APIs support this the same way |
| Provider-specific options | Extended service parameters | May reduce portability across providers |

You should not assume that every implementation supports all common options. An integration may ignore, reject, or transform an option according to the provider's rules. Check the documentation for the specific model and evaluate actual results.

### 4.2. Default Options and Per-Request Options

Applications often configure some default values when initializing a model, and can then pass specific options for each request. For instance, a customer support service might set a low temperature for business answers, whereas a content creation feature might use a different configuration.

It is important to understand the precedence rules of the API being used. With a direct `ChatModel.call(Prompt)` call, the options present in the `Prompt` may be used as a complete configuration set that replaces the model's default options; if you want to use the default configuration, you can leave the options in `Prompt` as `null`. `ChatClient` has its own mechanism for default configuration and per-request customization at the fluent API level. Do not assume both invocation methods merge options identically.

## 5. `ModelResponse`: Standardizing Output

`ModelResponse<T>` represents the result returned by the model. It provides access to a single result, a list of results, and metadata for the entire response.

Excerpt of the contract:

```java
public interface ModelResponse<T extends ModelResult<?>> {

    T getResult();

    List<T> getResults();

    ResponseMetadata getMetadata();
}
```

`getResult()` provides the first result if available. `getResults()` lets you iterate over all results returned by the model. `getMetadata()` provides response-level information, such as usage info or operational data supported by the integration.

In some situations, the model may not return the content results the application expects, so you should check for null or an empty list before accessing results. Response metadata may also omit certain fields if the provider does not supply them.

### 5.1. Distinguishing `ModelResponse` and `ModelResult`

`ModelResponse` is the outer wrapper for a single call. `ModelResult` represents each individual result and the metadata attached to that result.

For example, with chat:

- `ChatResponse` is the response of a chat invocation.
- `Generation` is one generated result in the response.
- `Generation` implements `ModelResult<AssistantMessage>`; the assistant content resides in the generation's output.
- `ChatResponseMetadata` contains response-level metadata, while `ChatGenerationMetadata` can contain metadata specific to each generation, such as finish reason.

A single request can produce multiple generations if the model configuration asks for multiple choices. In that case, `getResult()` only retrieves the first result; if the application needs to compare or display all choices, it must iterate over `getResults()`.

### 5.2. A Response Is More Than Text Content

Applications often only display the text portion, but a response can carry additional important information:

- Input and output token counts or equivalent usage information.
- The reason the model finished generating, such as normal completion, hitting the token limit, or requesting a tool call.
- Provider-supplied metadata, which can be used for observability, cost calculation, or further processing.
- Multiple generations if the model is configured to return multiple choices.

Therefore, simply calling an accessor to extract text and discarding the entire response may cause the application to lose data needed for logging, cost control, error diagnosis, or deciding the next step.

## 6. Connecting the Four Abstractions Through a ChatModel Example

The chat API is an intuitive example for seeing how the abstractions relate to one another. `ChatModel` is a specialization of `Model` that accepts a `Prompt` and returns a `ChatResponse`.

```java
public interface ChatModel
        extends Model<Prompt, ChatResponse>, StreamingChatModel {

    ChatResponse call(Prompt prompt);
}
```

In this relationship:

| Chat API | General Abstraction | Role |
|---|---|---|
| `ChatModel` | `Model<Prompt, ChatResponse>` | Invokes the chat model |
| `Prompt` | `ModelRequest<List<Message>>` | Holds the request's messages and options |
| `ChatOptions` | `ModelOptions` | Holds options specific to chat |
| `ChatResponse` | `ModelResponse<Generation>` | Holds generations and response metadata |
| `Generation` | `ModelResult<AssistantMessage>` | Holds the assistant output and generation metadata |

The processing flow can be represented as follows:

```mermaid
sequenceDiagram
    participant App as Spring Boot Service
    participant Req as Prompt / ModelRequest
    participant Model as ChatModel
    participant Provider as Provider integration
    participant AI as Model runtime
    participant Res as ChatResponse
    App->>Req: Create messages and ChatOptions
    App->>Model: call(prompt)
    Model->>Provider: Forward request
    Provider->>AI: Send request via native API
    AI-->>Provider: Model result
    Provider-->>Res: Map to Generation + metadata
    Res-->>App: Return standardized response
    App->>App: Validate result and execute business logic
```

### 6.1. Direct Call Example

The example below focuses on the request and response types. The specific provider is configured by Spring Boot through the corresponding starter and `ChatModel` bean.

```java
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.model.Generation;
import org.springframework.ai.chat.prompt.Prompt;
import org.springframework.stereotype.Service;

@Service
class KnowledgeAnswerService {

    private final ChatModel chatModel;

    KnowledgeAnswerService(ChatModel chatModel) {
        this.chatModel = chatModel;
    }

    String answer(String question) {
        Prompt request = new Prompt(question);
        ChatResponse response = chatModel.call(request);

        Generation result = response.getResult();
        if (result == null) {
            throw new IllegalStateException("Model did not return a generation");
        }

        return result.getOutput().getText();
    }
}
```

Here, `Prompt` is the concrete request; `ChatModel` is the execution abstraction; `ChatResponse` is the overall response; `Generation` is a result within the response. In a real-world application, the service also needs to handle timeouts, provider errors, content validation, and data policies.

If metadata is needed, you can retain the entire `ChatResponse` instead of returning only a text string. That allows the service or an observability layer to read usage and finish reason when provided by the provider.

### 6.2. Where Does ChatClient Fit?

`ChatClient` is a higher-level abstraction designed for a fluent chat invocation experience. It helps build prompts, pass contextual information, and choose how to retrieve content or the response. `ChatClient` uses `ChatModel` underneath; it does not replace `ModelRequest` or `ModelResponse` in the generic contract.

```java
String answer = chatClient.prompt()
    .user("Explain ModelOptions in Spring AI.")
    .call()
    .content();
```

When you need detailed control over the request or need to read full metadata, you can work with `Prompt`, `ChatModel`, and `ChatResponse`. When you want a readable API for application logic, `ChatClient` is often the convenient choice.

## 7. This Design Pattern Applies to Multiple Model Types

The four abstractions establish a shared structure across many tasks. Each task provides appropriate request, options, and response types:

| Task | Model Abstraction | Typical Request | Typical Response |
|---|---|---|---|
| Conversation | `ChatModel` | `Prompt` | `ChatResponse` |
| Vector embedding | `EmbeddingModel` | `EmbeddingRequest` | `EmbeddingResponse` |
| Image generation | `ImageModel` | `ImagePrompt` | `ImageResponse` |
| Moderation | `ModerationModel` | `ModerationPrompt` | `ModerationResponse` |
| Speech to text | `TranscriptionModel` | Transcription prompt/request | Transcription response |
| Text to speech | `TextToSpeechModel` | Synthesis prompt/request | Audio response |

Specific interface or class names may differ by version and integration. What they share is that each specialized model still follows the request, options, model call, and response structure.

For example, a RAG application can use `EmbeddingModel` to convert documents into vectors and `ChatModel` to generate answers. The two models have different requests and responses, but the code organization remains familiar: create the right request type, invoke the corresponding model, read the response, and inspect metadata.

## 8. Customizing Providers While Preserving the Application Contract

One benefit of these abstractions is that an application can swap implementations without rewriting all of its business logic. For example, a service depending on `ChatModel` can be supplied with an implementation connecting to a cloud provider or an internal runtime.

However, a shared Java contract does not mean all providers behave identically. Differences can appear in:

- Supported options and how they are interpreted.
- Context limits, token limits, media size limits, or number of generations.
- Metadata structure, finish reason, and usage information.
- Support for streaming, tool calling, structured output, and multimodality.
- Authentication rules, timeouts, rate limits, and service errors.

Therefore, business logic should rely on the common capabilities that the application genuinely needs. If a provider-specific feature is required, place that dependency at the integration or configuration boundary, document it clearly, and test it when switching implementations.

## 9. Inspecting and Handling Responses Responsibly

Having a response converted into Java types does not mean the content inside is always accurate or appropriate for the business domain. The application must verify both the completeness of the response and the validity of the result.

Some checks that should be in place:

- Whether a response was returned; `getResult()` may have no value.
- Whether `getResults()` contains the expected number of elements.
- Whether output content is empty, exceeds limits, or is malformed.
- Whether the finish reason indicates the result was truncated due to a token limit or requires a tool call.
- Whether usage and metadata are available for measuring cost, latency, and diagnostics.
- Whether the result exceeds permissions, leaks data, or suggests actions violating business rules.

For structured output, parsing into a Java object is only the conversion step. The application must still validate the schema, check value domains, and apply business rules before saving or executing the data.

For streaming, distinguish intermediate chunks from the assembled response. A chunk may contain incomplete text or partial data for a tool call; actions should not be executed from incomplete data alone.

## 10. Testing the Abstractions

Testing can follow the boundaries of each abstraction to avoid depending on a real AI service in every test.

### 10.1. Unit Testing at the Business Layer

Mock `ChatModel` or an application interface wrapping it to verify that the service constructs prompts correctly, handles empty responses, handles errors, and applies business rules. Unit tests do not need to call a real provider.

### 10.2. Request/Response Mapping Tests

For custom integrations, test converting `ModelRequest` into the native payload and mapping the returned payload into `ModelResponse`. Specifically test unsupported options, missing metadata, and multiple results.

### 10.3. Integration Tests with a Provider

Use a test environment and managed credentials to verify configuration, endpoints, authentication, and model compatibility. Do not include API keys in test code or logs.

### 10.4. Testing Errors and Non-Determinism

Simulate timeouts, rate limits, empty responses, conversion errors, and content failing validation. When evaluating model quality, check criteria and constraints on the output rather than requiring an identical text string every time.

## 11. Common Misconceptions

- **`Model` is a concrete model.** It is a general interface; the implementation connects to a specific model or runtime.
- **`ModelRequest` is the HTTP request itself.** It is a Java object representing instructions and options; the provider integration converts it into a network request.
- **`ModelOptions` already contains all parameters.** It is a marker interface; specialized options declare properties and supported capabilities.
- **`ModelResponse` only contains a text string.** A response can contain multiple results, metadata, and termination info.
- **`getResult()` always has a value.** You must check the result before accessing the output.
- **`ModelResponse` and `ModelResult` are the same.** The response wraps one or more results; each result has its own output and metadata.
- **Every provider supports options identically.** A shared contract does not eliminate differences in model and provider capabilities.
- **Using `ChatClient` means you do not need to understand `ChatModel`.** `ChatClient` is a high-level API built on top of `ChatModel`; understanding the underlying layer helps you better control requests and responses.

## 12. Self-Check Questions

1. Why does `Model` use two generic parameters for request and response? What is the benefit of this approach compared to an interface that only accepts and returns `String`?
2. What pieces of data does `ModelRequest` contain? Why should instructions and options be separated?
3. What does `ModelOptions` being a marker interface mean? Why should you not assume every provider supports all options?
4. Distinguish between `ModelResponse`, `ModelResult`, response-level metadata, and per-result metadata.
5. In the chat API, which general abstractions do `ChatModel`, `Prompt`, `ChatOptions`, `ChatResponse`, and `Generation` correspond to?
6. Why does an application need to check `getResult()` and the finish reason before using the returned content?
7. If migrating from a cloud provider to an internal runtime, which parts of the application can remain unchanged and which parts need to be retested?

## Conclusion

`Model` defines AI invocation using explicit request and response types. `ModelRequest` encapsulates instructions along with options; `ModelOptions` provides a common type for specialized options; `ModelResponse` standardizes the list of results and metadata. In chat, that relationship appears through `ChatModel`, `Prompt`, `ChatOptions`, and `ChatResponse`. Understanding these classes helps you build Spring AI integrations that are well-structured, easy to test, and adaptable across implementations according to operational needs.

## References

- [Spring AI Reference: Generic Model API](https://docs.spring.io/spring-ai/reference/api/generic-model.html)
- [Spring AI Reference: Chat Model API](https://docs.spring.io/spring-ai/reference/api/chatmodel.html)
- [Spring AI Reference: Prompts](https://docs.spring.io/spring-ai/reference/api/prompt.html)
- [Spring AI API: `ModelRequest`](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/model/ModelRequest.html)
- [Spring AI API: `ModelResponse`](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/model/ModelResponse.html)
