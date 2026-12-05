# Creating a Service Layer Wrapping ChatModel

`ChatModel` is Spring AI's core abstraction for sending a `Prompt` to a chat model and receiving a `ChatResponse`. You can call `ChatModel` directly from any Spring bean, but if controllers, use cases, and multiple services all construct prompts, choose options, and handle responses on their own, AI integration logic becomes duplicated and hard to control.

A service layer wrapping `ChatModel` creates a central point for building prompts, applying default options, calling the model, validating responses, and normalizing errors. This layer lets other components in the application use content generation through a clear API. This lesson explains how to design that service layer in Spring Boot, keep a clean boundary between technical integration and business logic, and test and operate it.

## Learning Objectives

After this lesson, you will be able to:

- Explain the role of `ChatModel` and why calls should be placed inside a service layer.
- Design a service API that accepts application requests and returns appropriate data types.
- Construct a `Prompt` from system/user messages and apply `ChatOptions`.
- Inject `ChatModel` via constructor injection in Spring Boot.
- Validate `ChatResponse`, handle empty results, and map provider errors.
- Add streaming when a use case needs incremental content delivery.
- Keep the service layer small, testable, and prevent Spring AI types from leaking into the domain.

## 1. `ChatModel` in Spring AI Architecture

`ChatModel` represents the capability to invoke a chat model. At the basic level, the application creates a `Prompt`, calls `chatModel.call(prompt)`, and receives a `ChatResponse`. `Prompt` carries the request's messages and options; `ChatResponse` holds the model-returned results along with metadata if supported by the provider.

Simple call flow:

```mermaid
flowchart TD
    C[Controller or use case] --> S[Chat service]
    S --> P[Build Prompt and ChatOptions]
    P --> M[ChatModel]
    M --> A[Provider adapter]
    A --> API[Provider API]
    API --> R[ChatResponse]
    R --> S
    S --> C
```

Spring AI starters typically configure `ChatModel` based on the provider and Spring Boot properties. Applications can inject this abstraction without manually creating an HTTP client or managing API keys inside the service layer.

### Why Wrap the Call?

A centralized service layer can handle:

- Constructing system messages and user messages according to application conventions.
- Choosing default or task-specific `ChatOptions`.
- Validating input data and size limits before sending.
- Calling `ChatModel` and inspecting the response structure.
- Translating provider errors into error types the application understands.
- Recording required metadata such as model, usage, latency, and completion status.
- Exposing a stable API for controllers or use cases.

As a result, controllers do not need to know how to construct a `Prompt`, and use cases do not need to depend on a single provider's response details.

### The Service Layer Should Not Do Everything

Do not turn the wrapper into a giant service containing every prompt, access check, data retrieval, business rule, and tool handler. Keep responsibilities distinct:

- Controllers accept HTTP requests and map input data.
- Use cases check permissions, state, and business rules.
- The AI integration service builds the appropriate request, calls `ChatModel`, and maps the result.
- Domain/application services validate the result before using it for business decisions.

For distinct tasks, you can create task-specific facades such as `DocumentSummaryService` or `TicketClassificationService` sharing a lower-level integration component. Avoid cramming every prompt type into a single method controlled by boolean flags or unchecked `taskType` strings.

## 2. Designing the Service Layer Contract

Before writing code, define what callers pass into the service and what they receive back. A simple API might take a question and return text:

```java
public interface ChatGenerationService {
    String generate(String userInput);
}
```

This is a good fit for a small feature that only needs text. When a task involves additional fields, use a request object instead of expanding the method with many separate parameters:

```java
public record ChatGenerationRequest(
    String instruction,
    String input
) {}
```

For results, you can return a string if the caller only needs the content. If the application needs normalized metadata, define a custom response type:

```java
public record GeneratedAnswer(
    String content,
    String model,
    Integer promptTokens,
    Integer completionTokens
) {}
```

Metadata fields may be absent because some providers do not return usage or model identifiers in the same way. Use appropriate nullable/optional types and never default token counts to 0 when they are actually unknown.

### Should It Return `ChatResponse` Directly?

If the wrapper is only a very thin internal integration layer, returning `ChatResponse` can be useful for adapters or technical layers needing full metadata. However, when `ChatResponse` enters controllers or the domain, those components become coupled to Spring AI's abstractions.

Typically, keep `ChatResponse` inside the adapter and convert it to application-specific data types. Only let `ChatResponse` cross the boundary when the caller is genuinely a technical component working directly with Spring AI.

## 3. Injecting `ChatModel` with Spring Boot

When a provider starter is added to the project with valid configuration, Spring AI can auto-configure a `ChatModel` bean. The service layer receives the bean via constructor injection:

```java
@Service
public class BasicChatService {
    private final ChatModel chatModel;

    public BasicChatService(ChatModel chatModel) {
        this.chatModel = chatModel;
    }
}
```

Constructor injection makes dependencies explicit, supports testing with mocks/fakes, and ensures the service does not instantiate a new model on every call.

Do not instantiate a provider client or `ChatModel` manually inside `generate()`. Endpoint, API key, default model, HTTP client, and timeout settings belong in Spring Boot/provider configuration. The wrapper simply uses the Spring-managed bean.

### When Multiple `ChatModel` Beans Exist

If the application configures multiple providers or models, multiple beans of type `ChatModel` may exist. In that case, select the bean explicitly using `@Qualifier`, `@Primary`, or conditional configuration.

Example:

```java
@Service
public class SummaryChatService {
    private final ChatModel summaryModel;

    public SummaryChatService(
            @Qualifier("summaryChatModel") ChatModel summaryModel) {
        this.summaryModel = summaryModel;
    }
}
```

The bean name in the example must match a bean declared in the application configuration. Never rely on initialization order or dependency declaration order to pick a model.

## 4. Configuring Options for the Service

`ChatOptions` holds request-level options such as temperature, output token limit, and model if the adapter supports per-request model selection. Do not scatter hard-coded operational values across multiple classes.

You can group application configuration into `@ConfigurationProperties`:

```java
@ConfigurationProperties(prefix = "app.ai.chat")
@Validated
public record ChatServiceProperties(
    @NotBlank String systemInstruction,
    @DecimalMin("0.0") @DecimalMax("2.0") double temperature,
    @Positive int maxOutputTokens
) {}
```

Register configuration properties with `@ConfigurationPropertiesScan` on the application class or `@EnableConfigurationProperties` on an appropriate configuration class.

YAML example:

```yaml
app:
  ai:
    chat:
      system-instruction: "Answer clearly, do not speculate when facts are missing."
      temperature: 0.2
      max-output-tokens: 700
```

Valid temperature ranges and token limits depend on the model/provider. The example above only illustrates structure; verify valid ranges and supported options against the actual adapter. API keys and base URLs should live in the provider/secret configuration namespace rather than in `ChatServiceProperties` if the wrapper does not need to read them directly.

## 5. Building `Prompt` in the Service Wrapper

A basic wrapper can accept `ChatModel` and `ChatServiceProperties`, then build a prompt for each call:

```java
@Service
public class DefaultChatGenerationService implements ChatGenerationService {
    private final ChatModel chatModel;
    private final ChatServiceProperties properties;

    public DefaultChatGenerationService(
            ChatModel chatModel,
            ChatServiceProperties properties) {
        this.chatModel = chatModel;
        this.properties = properties;
    }

    @Override
    public String generate(String userInput) {
        if (userInput == null || userInput.isBlank()) {
            throw new IllegalArgumentException("userInput must not be blank");
        }

        Prompt prompt = new Prompt(List.of(
            new SystemMessage(properties.systemInstruction()),
            new UserMessage(userInput)
        ), ChatOptions.builder()
            .temperature(properties.temperature())
            .maxTokens(properties.maxOutputTokens())
            .build());

        ChatResponse response = chatModel.call(prompt);
        return extractText(response);
    }

    private String extractText(ChatResponse response) {
        if (response == null || response.getResult() == null
                || response.getResult().getOutput() == null) {
            throw new EmptyAiResponseException();
        }

        String text = response.getResult().getOutput().getText();
        if (text == null || text.isBlank()) {
            throw new EmptyAiResponseException();
        }
        return text;
    }
}
```

The example illustrates common Spring AI APIs: `ChatModel.call(Prompt)`, `Prompt`, `SystemMessage`, `UserMessage`, and `ChatOptions.builder()`. Builder signatures or option names may vary across versions; verify against the Spring AI dependency in use. `EmptyAiResponseException` is an application-defined exception class.

### Why Validate Inputs Here?

The wrapper can perform general technical checks such as null, blank, length limits, or data types. Business checks—such as whether the user has permission to read a document or whether the document is allowed to be processed—still belong in the use case before calling the wrapper.

If the wrapper serves multiple tasks, do not apply a single system instruction across every scenario. You can pass a `ChatGenerationRequest` containing an instruction selected by the use case from a controlled policy, or create task-specific facades so callers cannot supply arbitrary system prompts.

### Avoid Sharing Mutable State Across Requests

`ChatModel` is typically used as a singleton bean. Do not store the current prompt, user input, response, or message history in mutable service fields. Create `Prompt` and per-call data locally per invocation so concurrent requests do not overwrite each other's context.

## 6. Handling `ChatResponse` and Metadata

`ChatResponse` contains more than text content. Depending on the provider, it may carry metadata about model, usage, finish reason, or observability details. If the service only returns `String`, decide whether metadata should be recorded before converting the result.

A general handling flow:

1. Check that the response exists.
2. Check that result/output has data.
3. Extract text and handle empty cases.
4. Read usage or metadata if returned by the provider.
5. Check whether the response completed normally or stopped due to a limit.
6. Convert content into the application's response type.

Example recording usage when available:

```java
ChatResponse response = chatModel.call(prompt);
var usage = response.getMetadata().getUsage();

if (usage != null) {
    log.info("AI usage: prompt={}, completion={}, total={}",
        usage.getPromptTokens(),
        usage.getCompletionTokens(),
        usage.getTotalTokens());
}
```

This snippet illustrates reading usage metadata in Spring AI versions that provide the corresponding API. Usage may be absent depending on the provider and request type; do not treat missing metadata as a generation failure. When logging, record only sanitized figures and metadata—never log API keys or prompts containing sensitive data.

### Truncated or Incomplete Results

If the provider indicates the response ended because an output limit was hit, the wrapper can flag an incomplete status or translate it into an appropriate error. Never return a truncated JSON snippet as if it were a valid result. For text tasks, you can return completion status alongside content so callers decide how to display it.

## 7. Normalizing Provider Errors

A `ChatModel` call can fail due to authentication, permissions, nonexistent models, rate limits, quotas, network errors, timeouts, context windows, or internal provider errors. If every layer had to understand each adapter's specific exceptions, switching providers would ripple changes across the application.

The wrapper can translate errors into application error types, for example:

| Application error type | Meaning | Usually appropriate behavior |
|---|---|---|
| `AiAuthenticationException` | Invalid credentials or missing permissions | Report configuration error; do not keep retrying |
| `AiRateLimitException` | Provider rate limiting | Back off per policy and cap retries |
| `AiProviderUnavailableException` | Provider temporarily unavailable | Bounded retry or approved fallback |
| `AiContextLimitException` | Prompt exceeds context limit | Trim history/context or split the task |
| `AiInvalidResponseException` | Empty response or contract violation | Log error and handle per use case |
| `AiRequestRejectedException` | Invalid request or model unsupported option | Fix request/configuration; do not retry as-is |

The exception names above are application-defined examples. Specific provider exceptions can differ across starters and versions.

### Only Retry Recoverable Errors

Not all errors should be retried. Rate limits or certain network errors may recover; authentication errors, nonexistent models, or context-overflow prompts usually will not resolve by resending the exact same request.

Designate a single layer responsible for retries to avoid multiplying call counts. If the HTTP client, wrapper, and use case all retry independently, one operation can trigger far more requests than expected, increasing cost and latency.

### Do Not Swallow Errors

Avoid catching every exception and returning an empty string or a fake answer. That prevents callers from distinguishing an empty model output from a provider failure. If fallback text is needed for the UI, surface an explicit error state and preserve the underlying cause for observability.

## 8. Providing a Streaming API When Needed

`ChatModel` supports streaming APIs in compatible adapters. Instead of waiting for the entire `ChatResponse`, the application can receive response chunks via `Flux<ChatResponse>`. The wrapper can expose a dedicated streaming method:

```java
public Flux<String> stream(String userInput) {
    if (userInput == null || userInput.isBlank()) {
        return Flux.error(
            new IllegalArgumentException("userInput must not be blank"));
    }

    Prompt prompt = buildPrompt(userInput);

    return chatModel.stream(prompt)
        .map(this::extractChunk)
        .filter(chunk -> !chunk.isEmpty());
}
```

Here, `buildPrompt(...)` shares prompt-building logic with the synchronous method, while `extractChunk(...)` reads content from a response chunk according to the Spring AI version's API. Verify how the adapter represents chunks, metadata, and stream errors; not every provider supports all streaming modes.

Streaming does not increase the context window or output limits. If a client disconnects, let the stream cancel and release resources. If saving results, mark completion only when the stream ends normally; mid-stream errors should not be treated as complete answers.

Do not add streaming merely because the API supports it. If the use case only needs one complete value before proceeding, a synchronous method is usually simpler.

## 9. Integrating the Service Layer with Use Cases and Controllers

An architecture might look like this:

```mermaid
flowchart TD
    HTTP[REST Controller] --> UC[Use case]
    UC --> PORT[ChatGenerationPort]
    PORT -. implemented by .-> ADAPTER[Spring AI Chat service]
    ADAPTER --> CM[ChatModel]
    CM --> PROVIDER[Provider]
    PROVIDER --> ADAPTER
    ADAPTER --> UC
    UC --> HTTP
```

For smaller projects, a use case can inject `ChatGenerationService` directly. For applications needing swappable adapters, define an interface in the application layer:

```java
public interface ChatGenerationPort {
    GeneratedAnswer generate(ChatGenerationRequest request);
}
```

Then, the implementation class uses Spring AI:

```java
@Component
public class SpringAiChatGenerationAdapter implements ChatGenerationPort {
    private final ChatModel chatModel;

    public SpringAiChatGenerationAdapter(ChatModel chatModel) {
        this.chatModel = chatModel;
    }

    @Override
    public GeneratedAnswer generate(ChatGenerationRequest request) {
        // Build Prompt, call ChatModel, validate ChatResponse,
        // then map to the application's data type.
        throw new UnsupportedOperationException("Illustrative outline");
    }
}
```

The method body is an illustrative placeholder for the adapter logic covered in earlier sections; in production code, implement it fully rather than leaving `UnsupportedOperationException`. Organizing via ports/adapters helps when use cases need framework independence, though it is not mandatory for every small application.

Controllers should only handle HTTP:

```java
@RestController
@RequestMapping("/api/assistant")
public class AssistantController {
    private final AskAssistantUseCase useCase;

    public AssistantController(AskAssistantUseCase useCase) {
        this.useCase = useCase;
    }

    @PostMapping
    public AnswerResponse ask(@RequestBody AskRequest request) {
        return useCase.execute(request);
    }
}
```

The controller does not need to know the provider, model ID, or `Prompt` structure. The use case authenticates the user and validates data before calling the port/service.

## 10. Security and Responsibility Boundaries

A wrapper centralizing AI calls is also the right place to enforce common technical safeguards:

- Validate input size before building requests.
- Never log secrets, Authorization headers, or sensitive data.
- Never accept arbitrary base URLs or model IDs from public users.
- Include only data the caller is authorized to use in prompts.
- Cap output tokens and processing timeouts per task.
- Validate outputs before returning them to use cases or executing tools.
- Never automatically forward data to an unapproved fallback provider.

The wrapper does not replace application-layer authentication and authorization. For instance, it can verify that `userInput` is non-blank, but it cannot determine on its own whether the user is permitted to read a document embedded in the input. The use case must enforce that check before calling the service.

## 11. Testing the Service Layer Wrapping `ChatModel`

### Unit Testing with Mocks or Fakes

You can mock `ChatModel` to verify the service builds prompts and handles responses properly. Cases to test:

- Null or blank inputs are rejected before calling the model.
- Prompt contains the expected system message and user message.
- `ChatOptions` are applied according to configuration.
- Valid responses are mapped to the expected content.
- Empty responses or blank outputs are handled explicitly.
- Exceptions from the model are translated into appropriate application errors.
- Missing metadata does not break a successful request.

Illustrative example with Mockito:

```java
@Test
void generateReturnsModelText() {
    ChatModel chatModel = mock(ChatModel.class);
    ChatServiceProperties properties = new ChatServiceProperties(
        "Answer concisely.", 0.2, 300);

    ChatResponse response = mock(ChatResponse.class);
    Generation generation = mock(Generation.class);
    AssistantMessage output = new AssistantMessage("Hello!");

    when(response.getResult()).thenReturn(generation);
    when(generation.getOutput()).thenReturn(output);
    when(chatModel.call(any(Prompt.class))).thenReturn(response);

    DefaultChatGenerationService service =
        new DefaultChatGenerationService(chatModel, properties);

    assertThat(service.generate("Hi there")).isEqualTo("Hello!");
    verify(chatModel).call(any(Prompt.class));
}
```

This is a test outline; properties constructors and response types must match the actual classes in your project. If your version's `ChatModel` or `ChatResponse` API differs, adjust the mocks to match that interface. Add tests that capture the `Prompt` to inspect messages and options rather than only verifying that the model was called.

### Testing Spring Configuration

Verify that the application context starts with the configured provider, properties bind properly, and the right `ChatModel` bean is injected. If multiple models exist, verify that qualifiers or bean conditions select the intended adapter.

### Integration Testing with a Provider

Integration tests use dedicated credentials with limited permissions and synthetic data. Verify authentication, endpoints, models, timeouts, streaming, or metadata when needed. Cap costs and avoid depending on a single fixed answer because LLM outputs are non-deterministic.

## 12. Observability and Operations

The service layer is a natural place to record common operational telemetry for model calls:

- Task name or request type.
- Configured or selected provider/model.
- Call duration and success/failure status.
- Input/output tokens if the provider returns usage.
- Finish reason or stream status if available.
- Retry count and normalized error category.
- Prompt/policy version if the application tracks versions.

Do not log verbatim prompts by default. When debugging is required, use controlled logging, mask sensitive data, and restrict access. Avoid using user IDs, prompt text, or request IDs as high-cardinality metric labels.

When changing providers/models, the wrapper can keep the application API stable, but you must re-run integration tests and quality evaluations because tokenization, options, context windows, metadata, and generation behavior can differ.

## 13. Common Design Mistakes

| Mistake | Consequence | How to fix |
|---|---|---|
| Controllers call `ChatModel` directly across endpoints | Duplicated prompt building and error handling | Centralize calls in a service/adapter |
| Creating `ChatModel` on every request | Wastes resources and bypasses Spring lifecycle | Inject the Spring-configured bean |
| Returning `ChatResponse` through the domain | Domain becomes coupled to Spring AI | Map to application data types |
| Storing prompts or responses in mutable fields | Concurrent requests can mix data | Use local variables per invocation |
| Swallowing exceptions and returning empty strings | Cannot distinguish errors from valid output | Normalize errors and preserve root causes |
| Retrying every error | Increases costs and fails to resolve config errors | Only retry transient errors within limits |
| Putting access rules inside the system prompt | Does not enforce authorization | Enforce permissions in use cases/backend |
| One service containing every AI task | Hard to maintain and test | Split task-specific facades, share a common adapter where appropriate |

## 14. Steps to Implement a ChatModel Service

When adding a service layer wrapping `ChatModel`, follow this sequence:

1. Define the use case and input/output contract.
2. Decide whether callers need a plain text string or a normalized response with metadata.
3. Inject `ChatModel` from Spring Boot/provider starter.
4. Group operational options into validated configuration.
5. Build `Prompt` with message roles and validated data.
6. Call `ChatModel.call(...)` and validate `ChatResponse`.
7. Normalize provider errors and centralize retries in one layer.
8. Add streaming only when the use case needs incremental results.
9. Write unit tests with mocks/fakes and controlled integration tests.
10. Record usage, latency, model, and status without exposing sensitive data.

## Conclusion

A service layer wrapping `ChatModel` creates a unified integration point between a Spring Boot application and a chat model. It accepts validated requests, constructs `Prompt`, applies `ChatOptions`, calls the model, validates `ChatResponse`, and translates results or errors into contracts the application understands.

Inject `ChatModel` via constructor, keep request data scoped per call, separate business rules from provider details, and test the wrapper with mocks/fakes before running integration tests. A small wrapper with clear responsibilities makes it easier to swap providers, control errors, and observe AI behavior.
