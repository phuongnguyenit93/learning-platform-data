# ChatClient

## Initializing Requests with prompt and Adding system, user, and messages

`ChatClient` is Spring AI's fluent API for creating a conversation request and sending it to a `ChatModel`. A request can contain system instructions (`system`), user content (`user`), or an ordered list of conversation messages (`messages`). Choosing the right initialization approach helps the application keep the role of each content part clear, reuse conversation history in a controlled way, and read results at the required level of detail.

The basic flow has three steps: create the request, add conversation content, and choose the execution mode. `.call()` performs a synchronous call; afterwards, `.content()` conveniently extracts the text or `.chatResponse()` returns the full response object.

```mermaid
flowchart TD
    A[Application service] --> B[chatClient.prompt]
    B --> C[Add system instructions]
    C --> D[Add user request]
    D --> E{History or multiple messages?}
    E -->|Yes| F[Append ordered messages list]
    E -->|No| G[Simple request]
    F --> H[call]
    G --> H
    H --> I[Model / provider]
    I --> J[ChatResponse]
    J --> K[content or chatResponse]
```

### 1. Initializing ChatClient in Spring Boot

When a provider starter and Spring AI configuration are valid, auto-configuration usually supplies `ChatModel` along with `ChatClient.Builder`. The application can create a `ChatClient` bean to inject into services:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class AiClientConfiguration {

    @Bean
    ChatClient chatClient(ChatClient.Builder builder) {
        return builder.build();
    }
}
```

`ChatClient.Builder` is configured from the default model provided by the provider integration. If the application has multiple providers or multiple models, create corresponding clients, name the beans explicitly, and inject them with `@Qualifier`. Do not rely on a default bean when multiple `ChatModel` beans of the same type exist.

Another direct way to create a client is `ChatClient.create(chatModel)` when you already have a specific `ChatModel`. This is useful in manual configuration or when building a client for a chosen model. In a Spring application, constructor injection and bean configuration typically make lifecycle management, configuration, and testing easier.

### 2. Creating a Simple Request with a User Message

For tasks that only need to send a question, you can initialize a request and add a user message:

```java
String answer = chatClient.prompt()
    .user("What is Spring AI ChatClient used for?")
    .call()
    .content();
```

Each part means the following:

- `prompt()` creates a new request spec for the call.
- `user(...)` adds content supplied by the user.
- `call()` sends the request synchronously to the model.
- `content()` extracts the output text conveniently when only the answer is needed.

This is a concise pattern for a single question. In a real application, the user message content usually comes from a DTO that has already been validated, length-limited, and authorized at the controller/application service layer.

### 3. Adding System Instructions

A system message contains instructions controlled by the application, such as role, response style, task scope, and how to handle missing data. A user message contains the specific request for that call.

```java
String answer = chatClient.prompt()
    .system("""
        You are a technical assistant for Spring beginners.
        Reply in English, explaining step by step.
        If information is insufficient to conclude, state the limitation clearly.
        """)
    .user("Explain dependency injection with a Java example.")
    .call()
    .content();
```

System instructions are typically more stable across requests and should be defined in configuration or services. User content varies per user and must be treated as untrusted data. Never put API keys, secrets, or sensitive authorization rules into prompts expecting the model to protect them; access permissions must be enforced in server-side code.

You can use a lambda to construct a system message from a parameterized template:

```java
String answer = chatClient.prompt()
    .system(system -> system.text("""
        You are an assistant for the {department} department.
        Only answer within the scope of {topic}.
        """)
        .param("department", department)
        .param("topic", allowedTopic))
    .user(question)
    .call()
    .content();
```

System template variables must be validated before rendering. Values such as `department` and `allowedTopic` should come from trusted application configuration, not verbatim from the request if they determine the assistant's scope or role.

### 4. Passing User Messages with Templates and Parameters

When content is dynamic, the `.user(...)` lambda lets you define a template and bind parameters via `.param(...)`:

```java
String answer = chatClient.prompt()
    .system("You are a customer support assistant. Do not guess order statuses.")
    .user(user -> user.text("""
        Customer: {customerName}
        Question: {question}
        Order ID: {orderId}
        """)
        .param("customerName", customerName)
        .param("question", question)
        .param("orderId", orderId))
    .call()
    .content();
```

Templates keep the prompt structure stable while passing request-specific values separately. Before calling, the application must verify required variables are not null or blank, enforce length limits, and authorize access to view the order. `.param(...)` only supplies values to the template; it does not replace Bean Validation or business checks.

If a value is optional, decide clearly how to represent it: omit that section from the prompt or pass a predefined message indicating missing data. Do not use a placeholder value like `DELIVERED` as a default for an unretrieved order status.

### 5. Using Multiple Messages to Represent a Conversation

When sending conversation history or multiple content parts with different roles, use `.messages(...)`. Each message carries a role:

| Message Type | Role in Request |
| --- | --- |
| `SystemMessage` | Instructions set by the application |
| `UserMessage` | Questions or data provided by the user |
| `AssistantMessage` | Previous assistant responses in the history |
| `ToolResponseMessage` | Tool execution results fed back into the conversation |

Example of a multi-turn conversation:

```java
import java.util.List;

import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.SystemMessage;
import org.springframework.ai.chat.messages.UserMessage;

List<Message> conversation = List.of(
    new SystemMessage("You are a Java assistant. Reply concisely in English."),
    new UserMessage("What is an interface in Java?"),
    new AssistantMessage("An interface defines a contract that a class can implement."),
    new UserMessage("Give me an example with a default method.")
);

String answer = chatClient.prompt()
    .messages(conversation)
    .call()
    .content();
```

The list is passed in conversation order: instructions, previous question, previous answer, and current question. The assistant message in this example is existing history, not a new instruction. When saving and reloading conversations, tie history to the right user/session, limit turn counts, and discard data that is no longer relevant.

Do not append a new `SystemMessage` on every turn without understanding how the application builds the message list. Keep one consistent system instruction in the appropriate position and avoid creating conflicting instructions.

### 6. Distinguishing messages from system() and user()

`system(...)` and `user(...)` are convenient when a request only needs one instruction and one question. `.messages(...)` fits when the application needs to provide an entire sequence of messages itself, especially conversation history.

| Initialization Pattern | When to Use | Notes |
| --- | --- | --- |
| `.prompt().user(...)` | Simple question | No per-request system instruction unless defaults are configured |
| `.prompt().system(...).user(...)` | Single call with clear role and question | Fits most chat endpoints |
| `.prompt().messages(list)` | Multi-turn conversation or mixed message types | The application is responsible for preparing the right order and history |
| `.prompt(promptObject)` | A `Prompt` was already built in another layer | Allows reusing low-level prompt construction logic |

Do not mix multiple ways of adding messages arbitrarily. If you use both `.messages(...)` and `.system(...)`/`.user(...)`, inspect the actual order and content of the generated prompt according to the API of your version. A request should have a clear structure and avoid duplicating questions or instructions.

### 7. Reusing a Pre-Built Prompt

When another layer has already built a `Prompt`, `ChatClient` can accept that prompt directly:

```java
Prompt prompt = new Prompt(List.of(
    new SystemMessage("You are a technical assistant."),
    new UserMessage("Compare List and Set in Java.")
));

String answer = chatClient.prompt(prompt)
    .call()
    .content();
```

This is useful when prompts are created by a dedicated component such as a prompt factory, orchestration layer, or retrieval layer. It separates message preparation logic from request execution logic.

A `Prompt` can contain model options alongside the message list. When reusing a prompt, verify that its options are compatible with the model used by `ChatClient`. If the application switches providers, some provider-specific options may be incompatible or interpreted differently.

### 8. Choosing content or ChatResponse

After `.call()`, you can choose how to retrieve the result based on your needs:

```java
// When only the answer text is needed.
String content = chatClient.prompt()
    .system("Reply in English.")
    .user("What is ChatClient?")
    .call()
    .content();

// When the full response and metadata are needed.
ChatResponse response = chatClient.prompt()
    .system("Reply in English.")
    .user("What is ChatClient?")
    .call()
    .chatResponse();
```

`content()` fits simple cases that only need text. `chatResponse()` returns `ChatResponse` so the application can read generations, metadata, token usage, or finish information depending on the provider. If multiple generations or tool calls are possible, inspect the response structure rather than assuming the content is always a single complete string.

Do not log entire prompts and responses by default. Log only necessary operational metadata such as correlation ID, provider/model, duration, status, and token usage when available; protect personal data and sensitive business content.

### 9. Managing Conversation History Safely

A multi-message request helps the model understand context, but long histories increase token cost and may include stale data. Applications should:

1. Store history keyed by user identity and conversation/session.
2. Verify permissions before loading history.
3. Retrieve only the turns needed for the current question.
4. Limit the number of messages and total prompt size.
5. Preserve exact message roles when reconstructing the conversation.
6. Never treat past assistant messages as verified truth; re-check critical facts against authoritative sources.

If the application uses Spring AI memory/advisors to automatically append history, clearly understand which advisor runs and which messages get added to the request. Avoid both manually passing the full history via `.messages(...)` and enabling a memory mechanism that automatically appends the same history, as that can cause duplication or exceed the context window.

### 10. Common Mistakes When Building Requests

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Model does not follow system instructions as expected | System message is missing, duplicated, or conflicting | Inspect the message list and client default configuration |
| Question appears twice | Both `.messages(...)` and `.user(...)` supplied the user question | Pick a single request-building path and inspect the final prompt |
| Answer misses prior context | Missing assistant/user messages in history or wrong order | Reconstruct all turns in conversation order |
| Content is truncated or prompt is too large | History and reference data exceed the context limit | Bound history length and trim context per policy |
| Template variables are not substituted | Placeholder name mismatch or missing `.param(...)` | Verify the variable contract before calling |
| Injection or data leakage via prompt | External content placed as instructions or retrieved without authorization | Separate roles, filter data, and enforce permissions on the server |
| Unable to read metadata | Used `.content()` when the full response was needed | Use `.chatResponse()` and check provider-supported metadata |

### 11. Complete Service Example

The following example combines system instructions, a user template, and constructor injection. The DTO must be validated before calling the service:

```java
public record QuestionRequest(String question, String audience) {}

@Service
public class LearningAssistant {

    private final ChatClient chatClient;

    public LearningAssistant(ChatClient chatClient) {
        this.chatClient = chatClient;
    }

    public String answer(QuestionRequest request) {
        return chatClient.prompt()
            .system("""
                You are a Java teaching assistant.
                Explain accurately with short examples.
                If unsure, clearly state the limitation.
                """)
            .user(user -> user.text("""
                Target audience: {audience}
                Question: {question}
                Explain at a level appropriate for the learner.
                """)
                .param("audience", request.audience())
                .param("question", request.question()))
            .call()
            .content();
    }
}
```

The service coordinates the request; the controller binds and validates HTTP input. If `audience` is optional, normalize it or apply a default in the application service before passing it into the template. Do not leave required variables null or blank.

### 12. Pre-Call Checklist for ChatClient

- [ ] `ChatClient` is created from the appropriate builder or model.
- [ ] System instructions clearly describe the application's role and boundaries.
- [ ] User messages contain only the request and data required for this call.
- [ ] If `.messages(...)` is used, the list has the correct order and roles.
- [ ] Conversation history is authorized, bounded, and data-filtered.
- [ ] Template variables are validated and normalized.
- [ ] No secrets or unauthorized data are placed into the prompt.
- [ ] `.content()` or `.chatResponse()` is chosen based on processing needs.
- [ ] Provider errors, timeouts, and empty responses are handled.

### Summary

Initialize a request with `chatClient.prompt()`, add application instructions via `.system(...)`, add the question via `.user(...)`, or pass a full conversation list with `.messages(...)`. Use lambda templates and `.param(...)` when binding variables; use `prompt(Prompt)` when another layer has already built the prompt object. After `.call()`, choose `.content()` for plain text or `.chatResponse()` when metadata and response structure are needed. Always maintain proper message roles, ordering, history authorization, and data validation before sending requests to the model.
