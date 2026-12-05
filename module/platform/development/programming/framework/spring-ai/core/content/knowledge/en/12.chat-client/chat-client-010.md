# Reusing Client Configuration and Avoiding Shared Request State

`ChatClient` is Spring AI's fluent API for building prompts and invoking chat models. In a Spring Boot application, many requests often share the same provider, default model, system instructions, and operational options. Rebuilding the client for every request duplicates configuration and makes resource lifecycles harder to manage. Conversely, storing request content or conversation history in shared fields of a singleton service can mix data across users under concurrent requests.

The proper design is to create a configured `ChatClient` once in the Spring context and reuse it, while each call creates its own prompt, parameters, and conversation data scoped to that request. This lesson explains how to organize default configuration, create multiple purpose-specific clients, isolate request state, and test safety under concurrent calls.

## Learning Objectives

After this lesson, you will be able to:

- Explain which parts of `ChatClient` should be reused and which belong to each request.
- Create configured `ChatClient` beans in Spring Boot.
- Configure default system instructions and `ChatOptions` at client build time.
- Use `@Qualifier` when an application has multiple clients or models.
- Create fresh prompts, parameters, and options per call.
- Avoid storing user input, prompts, or conversation state in mutable fields of singleton services.
- Isolate conversation history by user/session and handle concurrent requests safely.
- Write tests proving that one user's request does not affect another's.

## 1. Distinguishing Client Configuration from Request State

An application usually has values that remain stable across its runtime:

- The `ChatModel` or provider chosen for a task.
- Default system instructions.
- Default `ChatOptions` such as temperature and output limits.
- Shared advisors or observability hooks.
- Timeout policies, retry policies, and operational limits configured at the provider layer.

These values belong in the initialization of the `ChatClient` bean.

By contrast, the following data changes on every call:

- The question or content submitted by the user.
- Template parameters such as language, document name, or backend-validated task type.
- Context snippets retrieved for the current request.
- Conversation ID and message history of a specific session.
- Options tuned for a specific task, when allowed by policy.
- `Prompt`, `ChatResponse`, and intermediate processing data.

Never store this second group of data in shared mutable fields of a singleton bean.

| Component | Appropriate Lifecycle | Example |
|---|---|---|
| Built `ChatClient` | Application-wide or a named bean | Document Q&A client |
| Default system instruction | Client configuration | Assistant response rules |
| Default `ChatOptions` | Client configuration | Default temperature |
| Request spec / prompt | Single call | Current question and context |
| Conversation ID | Single conversation session | Authenticated conversation ID |
| Message history | Partitioned conversation | User/assistant turns for that session |
| Response | Single call | Content and usage metadata |

## 2. Creating `ChatClient` Once in the Spring Context

Once the provider starter configures `ChatModel`, you can create a `ChatClient` bean in a configuration class:

```java
@Configuration
public class AiClientConfiguration {

    @Bean
    ChatClient assistantChatClient(ChatModel chatModel) {
        return ChatClient.builder(chatModel)
            .defaultSystem("""
                You are an assistant for the application.
                Answer clearly and state explicitly when facts are missing.
                """)
            .defaultOptions(ChatOptions.builder()
                .temperature(0.2)
                .maxTokens(700)
                .build())
            .build();
    }
}
```

`ChatClient.builder(chatModel)` creates a builder from the Spring-configured model. `defaultSystem(...)` and `defaultOptions(...)` configure defaults for requests using this client. After calling `build()`, the bean can be injected into multiple services and reused.

Exact method names or option fields may vary across Spring AI/provider versions. For example, `maxTokens` illustrates an output limit; verify which options your active adapter supports. Do not put API keys into the builder. Credentials, base URLs, and HTTP clients belong to Spring Boot provider configuration.

### Injecting the Client into a Service

```java
@Service
public class DocumentAnswerService {
    private final ChatClient assistantChatClient;

    public DocumentAnswerService(ChatClient assistantChatClient) {
        this.assistantChatClient = assistantChatClient;
    }

    public String answer(String question) {
        return assistantChatClient.prompt()
            .user(question)
            .call()
            .content();
    }
}
```

Each call to `prompt()` creates a new request spec to add content for the current turn. The service never needs to rebuild `ChatClient` or alter default configuration.

### Why Not Build the Client on Every Request?

If every call runs `ChatClient.builder(chatModel)...build()`, default configuration gets duplicated across multiple places. That makes it harder to keep control when updating system instructions, options, advisors, or observability. Building the client in the composition/configuration layer keeps configuration centralized and easy to review.

Building the client once also does not mean using only a single client for every task. If tasks require different system policies or models, create separate beans with explicit names.

## 3. Managing Default Configuration with Properties

Do not hardcode every value in a configuration class if it needs to vary by environment. Group application parameters into `@ConfigurationProperties`:

```java
@ConfigurationProperties(prefix = "app.ai.assistant")
@Validated
public record AssistantClientProperties(
    @NotBlank String systemPrompt,
    @DecimalMin("0.0") @DecimalMax("2.0") double temperature,
    @Positive int maxOutputTokens
) {}
```

Register the properties using `@ConfigurationPropertiesScan` on the application class or `@EnableConfigurationProperties` on a configuration class.

```yaml
app:
  ai:
    assistant:
      system-prompt: "Reply in English, and do not guess when facts are missing."
      temperature: 0.2
      max-output-tokens: 700
```

Then use those properties when creating the client:

```java
@Configuration
public class AiClientConfiguration {

    @Bean
    ChatClient assistantChatClient(
            ChatModel chatModel,
            AssistantClientProperties properties) {
        ChatOptions defaults = ChatOptions.builder()
            .temperature(properties.temperature())
            .maxTokens(properties.maxOutputTokens())
            .build();

        return ChatClient.builder(chatModel)
            .defaultSystem(properties.systemPrompt())
            .defaultOptions(defaults)
            .build();
    }
}
```

Numeric values are only illustrative. Value ranges and interpretation of temperature or token limits depend on the model/provider. If the provider has its own configuration namespace for model, API key, and endpoint, keep those settings in the corresponding provider configuration.

## 4. Multiple Clients for Multiple Tasks

An application may have separate clients for document Q&A, ticket classification, and summarization. Each client can use a different model, system instruction, or default options.

```java
@Configuration
public class AiClientConfiguration {

    @Bean("summaryChatClient")
    ChatClient summaryChatClient(
            @Qualifier("summaryChatModel") ChatModel model) {
        return ChatClient.builder(model)
            .defaultSystem("Summarize the document, preserving important facts.")
            .defaultOptions(ChatOptions.builder()
                .temperature(0.2)
                .maxTokens(900)
                .build())
            .build();
    }

    @Bean("classificationChatClient")
    ChatClient classificationChatClient(
            @Qualifier("classificationChatModel") ChatModel model) {
        return ChatClient.builder(model)
            .defaultSystem("Classify according to the provided label set.")
            .defaultOptions(ChatOptions.builder()
                .temperature(0.0)
                .maxTokens(120)
                .build())
            .build();
    }
}
```

This illustrates wiring for an application that has already declared the two corresponding `ChatModel` beans. If there is only one model, do not invent artificial qualifiers. Qualifier names must match actual beans; if a bean is missing, Spring fails during context startup.

A service injects the intended client:

```java
@Service
public class TicketClassificationService {
    private final ChatClient classificationChatClient;

    public TicketClassificationService(
            @Qualifier("classificationChatClient") ChatClient client) {
        this.classificationChatClient = client;
    }
}
```

Client selection should be decided by backend configuration per task. Never accept arbitrary bean names, providers, or model IDs from public requests.

## 5. Scoping Request Data to Each Invocation

A Spring service is normally a singleton. Multiple requests can invoke the same instance concurrently. Therefore, service fields should hold only stable dependencies such as `ChatClient`, repositories, or immutable properties.

Unsafe example:

```java
@Service
public class UnsafeAssistantService {
    private final ChatClient chatClient;
    private String currentQuestion;

    public UnsafeAssistantService(ChatClient chatClient) {
        this.chatClient = chatClient;
    }

    public String answer(String question) {
        this.currentQuestion = question;
        return chatClient.prompt()
            .user(this.currentQuestion)
            .call()
            .content();
    }
}
```

If two threads call `answer()` simultaneously, the second thread can overwrite `currentQuestion` before the first thread reads it. As a result, a request may end up answering someone else's question.

The safe version keeps data in local variables:

```java
@Service
public class AssistantService {
    private final ChatClient chatClient;

    public AssistantService(ChatClient chatClient) {
        this.chatClient = chatClient;
    }

    public String answer(String question) {
        String validatedQuestion = validate(question);

        return chatClient.prompt()
            .user(user -> user.text("Question: {question}")
                .param("question", validatedQuestion))
            .call()
            .content();
    }

    private String validate(String question) {
        if (question == null || question.isBlank()) {
            throw new IllegalArgumentException("question must not be blank");
        }
        return question.trim();
    }
}
```

`validatedQuestion` exists only for that method invocation. `ChatClient` is reused, while the request spec and dynamic data are created fresh for every call.

### Objects That Should Not Be Stored in Shared Fields

- User input or document content from the current request.
- `Prompt`, `ChatClient` request specs, or partially configured builders.
- Message lists that may be mutated per request.
- Template parameter maps reused and mutated across requests.
- `ChatResponse` or intermediate results from a previous user.
- Current session's conversation ID or message history.

If configuration must be held, use immutable properties or objects fully constructed before publishing the bean. If history must be stored, use a memory store partitioned by conversation/user rather than singleton fields.

## 6. Do Not Mutate a Shared Builder While Handling Requests

`ChatClient.Builder` is an object meant for configuring a client. Finish configuration and call `build()` during bean initialization. Never keep a builder in a service and change `defaultSystem`, `defaultOptions`, or the model per request.

Design pattern to avoid:

```java
// Avoid: mutating shared builder configuration per request.
sharedBuilder.defaultSystem(request.systemPrompt());
ChatClient client = sharedBuilder.build();
```

Two concurrent requests can interfere with builder state and cause a request to use the wrong configuration. Furthermore, letting public requests alter the system prompt opens a path for users to modify application policy.

If a task requires custom options, build a new `ChatOptions` instance inside the method and attach it to the request spec:

```java
public String summarize(String document, int outputLimit) {
    ChatOptions requestOptions = ChatOptions.builder()
        .temperature(0.2)
        .maxTokens(outputLimit)
        .build();

    return chatClient.prompt()
        .user(user -> user.text("Summarize the following document: {document}")
            .param("document", document))
        .options(requestOptions)
        .call()
        .content();
}
```

`outputLimit` must be checked against backend-permitted bounds before constructing options. How default options merge with per-request options can depend on the Spring AI/provider version; test the final effective values rather than assuming every option overrides identically.

## 7. Isolating Conversation History

Reusing `ChatClient` does not mean sharing history across all users. History must be stored and retrieved under an authenticated conversation identifier.

An appropriate flow:

1. The backend authenticates the user and identifies the tenant/conversation session.
2. Create or authorize access to the conversation ID.
3. Retrieve history belonging strictly to that conversation.
4. Select needed messages and enforce token limits.
5. Build the prompt for the current request using the shared client.
6. Persist the messages and result to the right conversation after processing succeeds.

Do not use a `currentConversationId` field in a singleton service. Likewise, do not use a hardcoded conversation ID across all requests if an advisor or memory store uses that ID to load history.

If using Spring AI's chat memory advisor, pass the conversation ID per request through the mechanism supported by your version. Derive the ID from authenticated context—never blindly trust a client-supplied ID without authorization checks. Advisor configuration can be reused, but conversation parameters must be per-call.

### Do Not Confuse Memory with Client Configuration

Client configuration describes how to invoke the model. Memory stores messages across conversations. The two have different lifecycles:

- `ChatClient` can be a singleton bean.
- An advisor can be configured alongside the client as long as it holds no mutable shared request state.
- Conversation IDs and history belong to individual sessions.
- The memory store must partition data and enforce access control.

Limiting message count does not guarantee token limits; also control content length when building prompts.

## 8. Handling Concurrent Requests and Reactive Flows

In a web environment, many requests can execute concurrently on the same service and the same `ChatClient`. Stateless service design prevents race conditions and data leaks.

With Reactor, keep required data in local variables or pass it explicitly through the reactive chain. Do not use `ThreadLocal` to hold user IDs, conversation IDs, or prompt context if execution can hop threads. When metadata must travel across a reactive pipeline, use Reactor `Context` or an appropriate context propagation mechanism.

Streaming example:

```java
public Flux<String> streamAnswer(String question) {
    String validatedQuestion = validate(question);

    return chatClient.prompt()
        .user(validatedQuestion)
        .stream()
        .content();
}
```

Each call to `streamAnswer` creates an isolated request spec and returns that request's publisher. Never store one user's `Flux` in a field to share with another user. Allow cancellation and errors to propagate properly to the subscriber, and never treat an interrupted stream as a completed result.

### Load Limits Still Must Be Managed

A shared client does not automatically cap concurrent in-flight requests. If the provider enforces rate limits or the application has a concurrency budget, configure limits at the appropriate layer using a rate limiter, bulkhead, semaphore, or gateway. Do not attempt to manage concurrent load by sharing a mutable request object or locking the entire service without a specific reason.

## 9. Testing Reusability and State Isolation

### Testing Default Configuration

Verify that beans are created with the expected model, system instructions, default options, and advisors. When multiple clients exist, confirm qualifiers wire the right client to each service.

### Testing Request Independence

Invoke the service with two different inputs and capture the `Prompt` sent to `ChatModel`. Verify each prompt contains only its own input and zero data from the other request.

Conceptual example using Mockito:

```java
ArgumentCaptor<Prompt> promptCaptor = ArgumentCaptor.forClass(Prompt.class);

service.answer("Question A");
service.answer("Question B");

verify(chatModel, times(2)).call(promptCaptor.capture());
List<Prompt> prompts = promptCaptor.getAllValues();

assertThat(prompts.get(0)).containsUserText("Question A");
assertThat(prompts.get(1)).containsUserText("Question B");
```

`containsUserText(...)` here is a hypothetical test helper to illustrate the idea; replace it by inspecting the message list from `Prompt` using the actual API. Also assert that the first prompt contains no data from B and the second prompt contains no data from A.

### Concurrency Testing

Use an executor or concurrency test utility to submit multiple simultaneous requests with distinct marker payloads. A mock `ChatModel` can record received prompts and return corresponding responses. Confirm no request receives another request's input, conversation ID, or result.

Do not test only sequentially; race conditions typically surface only when calls overlap in time.

### Testing Conversation Isolation

Create two conversations belonging to two different users or tenants, save separate messages, and send follow-up requests for each conversation. Verify each prompt receives only authorized history. Also test cases where a user guesses or sends someone else's conversation ID; the backend must reject it or withhold that history.

### Testing Streaming and Cancellation

Verify each subscriber receives only its request's stream, cancellation does not disrupt other requests, and an error on one stream does not terminate another request's publisher. Never use a shared mutable buffer to assemble content from multiple streams.

## 10. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Building `ChatClient` on every request | Duplicated config and hard-to-manage lifecycles | Build the bean in the configuration layer |
| Mutating a shared `ChatClient.Builder` | Concurrent requests can receive wrong configuration | Configure the builder only at initialization |
| Storing user input in a singleton field | Request data can overwrite each other | Use local variables per invocation |
| Storing `Prompt` or request spec in a field | Requests can share dynamic data | Create a fresh prompt/spec inside each method |
| Using a hardcoded conversation ID | Multiple users' histories get mixed together | Use an authenticated ID per conversation |
| Using `ThreadLocal` in a reactive pipeline | Context can be lost or attached to the wrong thread | Pass explicitly or use Reactor `Context` |
| Sharing a mutable list/map for templates | Parameters can mutate mid-render | Create dedicated or immutable collections per request |
| Letting clients pick arbitrary models | Access to unapproved models or unexpected costs | Map tasks to approved clients/models |
| Assuming a singleton caps concurrency automatically | Can exceed rate limits or overload the system | Apply dedicated load limits and rate controls |

## 11. Implementation Workflow

When adding `ChatClient` to a Spring AI application, follow this order:

1. Identify task groups and required models/providers.
2. Define default system instructions, options, and advisors for each client.
3. Create `ChatClient` beans in a configuration class using Spring-injected models.
4. Use bean names and `@Qualifier` when multiple clients exist.
5. Inject clients into services via constructors.
6. Create fresh prompts, template parameters, and request options on every call.
7. Keep history in a memory store partitioned by conversation/user.
8. Avoid mutable fields, builder mutation, and `ThreadLocal` for request data.
9. Test request independence, concurrency, conversation isolation, and cancellation.
10. Monitor concurrency, latency, usage, and errors; never log sensitive content.

## Conclusion

A configured `ChatClient` can be created once in the Spring context and reused across requests. System instructions, default options, models, and advisors belong to client configuration; questions, template parameters, prompts, conversation IDs, and message history belong to each invocation or conversation session.

Keep singleton services stateless, never mutate shared builders while processing requests, create fresh request specs and dynamic data per call, and partition memory by authenticated conversation. This structure lets you reuse shared client configuration while protecting privacy and correctness when many users call the model concurrently.
