# Fluent API and Request Construction Phases

In the **SPRING_AI_CORE** module, `ChatClient` is Spring AI's fluent API that helps Spring Boot applications build chat requests, invoke the model, and read results in an easy-to-follow chain of operations. Instead of manually creating a `Prompt`, calling `ChatModel`, and extracting `ChatResponse` for every task, the application can start from `chatClient.prompt()`, add system/user messages, pass options, and finish with `call()` or `stream()`.

The fluent API is organized into phases with distinct responsibilities: configuring and creating the client, declaring the request content, choosing the execution mode, and then reading the result in the appropriate data type. Understanding these phases keeps the code readable, avoids calling the model prematurely, and makes it clear where to validate data, handle errors, and observe metadata.

After this lesson, you will be able to:

- Explain the roles of `ChatClient.Builder`, `ChatClient`, the request spec, and the response spec.
- Create a `ChatClient` from a `ChatModel` and set up default configuration.
- Build a request using fluent calls such as `system()`, `user()`, `messages()`, and `options()`.
- Distinguish between when `call()` and `stream()` execute.
- Read results as plain text, `ChatResponse`, or structured output.
- Organize a Spring Boot service that uses `ChatClient` and handle errors at the right boundary.

## 1. ChatClient in the Chat Processing Flow

`ChatClient` is a high-level façade built on top of a `ChatModel`. It provides an API to describe the request and choose how to receive the response. The actual provider/model is still determined by `ChatModel` and the Spring AI configuration.

```mermaid
flowchart TD
    A[ChatModel bean] --> B[ChatClient.Builder]
    B --> C[build]
    C --> D[ChatClient]
    D --> E[prompt]
    E --> F[System / User / Messages / Options]
    F --> G{Execution}
    G -->|call| H[CallResponseSpec]
    G -->|stream| I[StreamResponseSpec]
    H --> J[content / ChatResponse / entity]
    I --> K[Flux content / Flux ChatResponse]
```

| Component | Responsibility | When Used |
|---|---|---|
| `ChatClient.Builder` | Receives the model and configures defaults for the client. | When configuring a bean or creating a client. |
| `ChatClient` | Holds configuration and provides the entry point for creating a request. | In a service that needs to invoke the model. |
| Request spec | Collects messages, options, advisors, or related information for a request. | After `prompt()` and before execution. |
| `CallResponseSpec` | Provides ways to read the response of a synchronous call. | After `call()`. |
| `StreamResponseSpec` | Provides a stream of responses over time. | After `stream()`. |

Exact spec type names may vary by Spring AI version, but the API usage pattern remains chained: configure client → build request → choose call/stream → read response.

## 2. Creating a ChatClient from a ChatModel

If the application already has a `ChatModel` bean, you can create a `ChatClient` using the builder:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ChatClientConfiguration {

    @Bean
    ChatClient supportChatClient(ChatModel chatModel) {
        return ChatClient.builder(chatModel)
            .defaultSystem("""
                You are a customer support assistant.
                Reply in English, clearly and politely.
                If the provided data is insufficient, clearly state the limitation.
                """)
            .build();
    }
}
```

`ChatClient.builder(chatModel)` creates a builder bound to the configured model. `defaultSystem(...)` sets the default system instruction for requests created from this client. `build()` completes creating the client so Spring can inject it into services.

For simple cases, you can use `ChatClient.create(chatModel)` to quickly create a client from a model without customizing the builder. The builder is useful when you need default system prompts, options, or advisors.

You should create the client in Spring configuration and reuse it via dependency injection. Avoid creating a new client for every HTTP request if the client's configuration does not change. If the application uses multiple models or multiple conversation policies, create separate clients by function and use `@Qualifier` to inject the right bean.

## 3. Request Construction Phase with prompt()

Once you have a `ChatClient`, call `prompt()` to start creating a new request:

```java
var request = supportChatClient.prompt();
```

This call begins a request spec. At this stage, the application can add system instructions, user questions, message lists, options, and supported extensions. No model call is made merely by calling `prompt()`.

You can also start from a pre-built `Prompt`:

```java
import java.util.List;

import org.springframework.ai.chat.messages.SystemMessage;
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.ai.chat.prompt.Prompt;

Prompt prompt = new Prompt(List.of(
    new SystemMessage("You are a Spring technical assistant."),
    new UserMessage("Explain Spring Bean.")
));

String answer = supportChatClient.prompt(prompt)
    .call()
    .content();
```

`prompt(Prompt)` is suitable when another layer is already responsible for building the `Prompt` object. If you want to take advantage of `ChatClient`'s fluent style, use `prompt()` and add each part directly.

## 4. Adding System Instructions and User Messages

The request spec provides methods to add content by role. `system(...)` is used for instructions managed by the application; `user(...)` is used for the user's question or input data.

```java
String answer = supportChatClient.prompt()
    .system("Explain only based on the provided technical documentation.")
    .user("How does dependency injection work in Spring?")
    .call()
    .content();
```

In this example, calling `.system(...)` and `.user(...)` only builds the request content. The model is invoked when the chain reaches `.call()`.

The client may already have `defaultSystem(...)`. Request-level system instructions should add task-specific requirements and must be controlled by the backend. Never take raw user-submitted text and pass it directly as a system instruction; doing so can alter the application's trust boundary.

### Passing Parameterized User Messages

When user content contains variables, use the lambda overload to declare the template and parameters:

```java
String answer = supportChatClient.prompt()
    .user(user -> user.text("""
        Explain the topic {topic} for beginners.
        Limit the answer to {maxPoints} points.
        """)
        .param("topic", topic)
        .param("maxPoints", maxPoints))
    .call()
    .content();
```

The keys in `.param(...)` must match the placeholders in the template text. Validate values before rendering, especially length, data type, and `null` values. User data remains untrusted input; passing variables does not automatically sanitize content or prevent prompt injection.

## 5. Using messages() with an Existing List of Messages

When the application has already prepared the messages, you can pass them into the request using `messages(...)`:

```java
import java.util.List;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.SystemMessage;
import org.springframework.ai.chat.messages.UserMessage;

List<Message> messages = List.of(
    new SystemMessage("You are a Java assistant. Reply in English."),
    new UserMessage("What is a Bean in Spring?"),
    new AssistantMessage("A Bean is an object managed by the Spring IoC container."),
    new UserMessage("So what does singleton scope mean?")
);

String answer = supportChatClient.prompt()
    .messages(messages)
    .call()
    .content();
```

`messages(...)` is useful when sending conversation history, or when a separate layer has already converted stored data into `Message` objects. Preserve the exchange order and only load history from conversations that the current user is authorized to access.

Do not both pass the entire list via `messages(...)` and re-add the same question via `.user(...)` unless intentional. Duplicating the message can cause the model to receive the same question multiple times or misunderstand the conversation structure.

## 6. Configuring Per-Request Options

`options(...)` lets you pass chat options applied to the current request. Options may include model, temperature, or token limits, depending on the abstraction and provider.

Example illustrating OpenAI integration:

```java
import org.springframework.ai.openai.OpenAiChatOptions;

String answer = supportChatClient.prompt()
    .user("Summarize the benefits of dependency injection in three points.")
    .options(OpenAiChatOptions.builder()
        .temperature(0.2)
        .build())
    .call()
    .content();
```

`OpenAiChatOptions` is the options type for the OpenAI provider. If you use another provider, use its corresponding options type and check which parameters the model supports. Per-request options may override or merge with defaults according to the version and provider's rules; do not assume all parameters are handled identically.

Do not let end users arbitrarily control the model, token limit, or cost-related parameters unless the feature explicitly allows it. Define an allowlist on the backend and set appropriate limits for each task type.

## 7. Request Extensions

In addition to messages and options, the request spec can accept extensions depending on the Spring AI version:

- **Advisors:** add behavior around the invocation process, such as managing conversation state or integrating data retrieval.
- **Tools/tool callbacks:** declare tools that the model can propose calling during processing.
- **Tool context:** pass context used when handling tool calls.

These components extend how a request is processed, but they do not replace data validation and authorization. For example, if using a document-retrieval advisor, the backend still needs to filter results by tenant and user permissions. If using tools, the backend must validate arguments and execution permissions before calling services with side effects.

The exact APIs for advisors and tools vary across versions and integrations. Use the overloads supported by the installed provider/starter and keep authorization logic in the application layer.

## 8. Execution Phase: call() and stream()

Once the request has all messages and options, the application selects one of two primary execution modes:

| Method | How It Works | Use Case |
|---|---|---|
| `call()` | Executes the call and provides a response spec to read the complete result. | Q&A APIs, classification, content generation that requires post-processing after completion. |
| `stream()` | Receives incremental results as a reactive stream while the model generates content. | Interfaces that need to display content early or process chunks individually. |

### Synchronous Invocation with call()

```java
String answer = supportChatClient.prompt()
    .user("Explain the difference between @Component and @Service.")
    .call()
    .content();
```

`call()` marks the point where the request is executed synchronously in the API. Earlier methods only configure the request; the result is read from the response spec after `call()`.

### Streaming with stream()

```java
import reactor.core.publisher.Flux;

Flux<String> answerChunks = supportChatClient.prompt()
    .user("Explain dependency injection with a practical example.")
    .stream()
    .content();
```

`stream().content()` returns a stream of content parts. The application can forward each chunk to the UI or a subscriber. A chunk may be an incomplete text fragment; only when the stream completes normally can the accumulated content be treated as a finished result.

Do not execute transactions, send emails, or mutate business data based solely on the first chunk. If structured output is needed, collect the stream appropriately, verify that the stream completed, parse the full content, and then validate the schema and business rules.

## 9. Result Reading Phase After call()

After `call()`, the response spec provides different ways to read the result. Choose the reading method based on what the service needs to use.

### Getting Text Content with content()

```java
String answer = supportChatClient.prompt()
    .user("What is the role of the Spring IoC container?")
    .call()
    .content();
```

`content()` is suitable when the application only needs the text of the default chat result. If you need metadata, finish reason, or token usage, do not keep only the string.

### Getting ChatResponse with chatResponse()

```java
import org.springframework.ai.chat.model.ChatResponse;

ChatResponse response = supportChatClient.prompt()
    .user("What is the role of the Spring IoC container?")
    .call()
    .chatResponse();

String answer = response.getResult().getOutput().getText();
```

`chatResponse()` grants access to Spring AI's response structure. The application can inspect the generation, output message, and metadata if provided by the provider. Handle cases where no result exists or the output is not text.

### Converting the Result to a Data Type with entity()

For tasks requiring structured data, you can request converting the output to a Java type:

```java
record ProductSummary(String name, String category, String summary) {}

ProductSummary summary = supportChatClient.prompt()
    .user("Summarize the following product into the appropriate fields: " + productText)
    .call()
    .entity(ProductSummary.class);
```

`entity(...)` maps the result to the desired data type via the configured structured output/converter mechanism. Successful mapping does not guarantee valid values. The application must still check required fields, lengths, value ranges, and cross-check against source data before use.

## 10. Organizing ChatClient in a Spring Boot Service

A service should receive `ChatClient` through constructor injection and centralize request creation logic in business methods:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Service;

@Service
public class KnowledgeAssistantService {

    private final ChatClient chatClient;

    public KnowledgeAssistantService(
            @Qualifier("supportChatClient") ChatClient supportChatClient) {
        this.chatClient = supportChatClient;
    }

    public String answer(String question, String context) {
        return chatClient.prompt()
            .user(user -> user.text("""
                Use only the following context to answer the question.
                If there is not enough evidence, clearly state that there is insufficient information.

                Context:
                {context}

                Question:
                {question}
                """)
                .param("context", context)
                .param("question", question))
            .call()
            .content();
    }
}
```

This example focuses on using the fluent API; in an application with multiple clients of the same type, place `@Qualifier` on the constructor parameter to select the right bean. `context` must be retrieved and permission-filtered before being passed into the method. Do not let the controller assemble system prompts itself or arbitrarily choose providers.

If the service needs to return metadata to the upper layer, change the return type to `ChatResponse` or an application-defined DTO. Keep the abstraction at an appropriate level so the controller does not have to understand provider details.

## 11. Error Handling at the Model Invocation Boundary

A `call()` invocation may throw errors due to timeouts, networking, rate limits, credentials, quota, invalid models, or provider request rejections. With streaming, errors can occur after the stream has already emitted several chunks.

A service needs to clearly define how to handle them:

- **Configuration/authentication errors:** log operational errors with secrets masked and return an appropriate status; do not retry continuously.
- **Transient errors:** consider bounded retries with backoff and jitter if the operation is safe to retry.
- **Rate limit/quota:** respect provider limits, and enforce per-user and system-wide rate controls.
- **Timeout or stream cancellation:** release resources and report an incomplete status.
- **Invalid output:** pass through a validator, request a bounded regeneration, or return an insufficient-information status.

Do not retry indefinitely. A retry can generate different content and incur additional cost. With streams, do not treat already-received content as a successful answer if the stream terminates with an error.

## 12. Common Mistakes When Using the Fluent API

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Model is never called | The request stopped at `prompt()` without calling `call()` or `stream()`. | End the chain with the appropriate execution method. |
| Client uses the wrong model | The `ChatClient` bean was created from a different `ChatModel` or the wrong bean was injected. | Use explicit bean names and `@Qualifier`. |
| Prompt contains unreplaced variables | Placeholder name does not match `.param(...)` or parameter is missing. | Cross-check the template and validate the parameter map. |
| Question appears twice | Both `.messages(...)` and a duplicate `.user(...)` were added. | Designate a single place responsible for adding the current question. |
| Unable to read metadata | Only `.content()` was called and the response spec was discarded. | Use `.chatResponse()` when metadata or generation details are needed. |
| Structured output has invalid data | Type conversion succeeded, but field values are invalid. | Add validators and business rule checks. |
| Stream is cut off mid-way | Provider, network, or client canceled the subscription. | Handle onError/cancel and persist results only after the stream completes. |

## 13. Checklist for Building Requests with ChatClient

- [ ] `ChatClient` is created from the right `ChatModel` and default configuration.
- [ ] `prompt()` starts a new request for the right task.
- [ ] System instructions are managed by the application; user messages contain user data.
- [ ] Placeholders and parameters are validated before calling.
- [ ] Message history is in the right order and belongs to the right conversation.
- [ ] Options are compatible with the model/provider and within operational limits.
- [ ] Advisors/tools are granted only necessary permissions and the backend validates every action.
- [ ] `call()` or `stream()` is chosen according to UI and business requirements.
- [ ] `content()`, `chatResponse()`, or `entity(...)` is used based on the required data.
- [ ] Output is validated before storing, displaying, or performing actions.
- [ ] Timeouts, rate limits, provider errors, and canceled streams are handled.

The `ChatClient` fluent API expresses an AI invocation in a readable sequence: configuring the client, building the request, choosing execution, and reading the response. When each phase is clearly separated, a Spring Boot application can organize code consistently, control input data, and handle model outputs intentionally.
