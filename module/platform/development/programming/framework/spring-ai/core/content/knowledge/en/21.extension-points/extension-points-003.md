# Conversation Memory and the Limits of Stateless ChatClient

`ChatClient` is a convenient API for building and sending requests to a chat model, yet a `ChatClient` instance itself does not remember user questions and answers across calls. Each request only has the context that the application places into the prompt or injects via advisors. For multi-turn conversations, the application must store history, identify the right conversation, and load the required messages into the next request.

Spring AI provides the `ChatMemory` abstraction along with components such as `MessageWindowChatMemory`, `ChatMemoryRepository`, and `MessageChatMemoryAdvisor` to organize conversation history. They help manage messages and inject history into `ChatClient` calls; they do not replace business state, authorization, user session management, or application storage policies.

## 1. Why Does ChatClient Not Remember Conversations Automatically?

A `ChatClient` invocation builds a request from the current messages, options, and advisors. Once the request finishes, the client does not automatically attach the answer to a shared conversation for the next call. If the next turn only sends a new question, the model has no basis to know what references like "that", "the previous example", or "continue from earlier" refer to.

Example of two independent requests:

```java
String first = chatClient.prompt()
        .user("What is an interface in Java?")
        .call()
        .content();

String second = chatClient.prompt()
        .user("Give me a practical example of it.")
        .call()
        .content();
```

The second request does not automatically receive the first question and answer. Reusing the same `chatClient` variable does not turn it into conversation memory. To preserve context, the application must pass history explicitly or configure a memory/advisor mechanism.

This is a beneficial property for scalability: the client can be reused across many requests without mixing histories from different users. Conversation state must be identified and stored intentionally at the application layer.

## 2. Distinguishing ChatClient, ChatModel, ChatMemory, and Business State

Each component has distinct responsibilities:

| Component | Responsibility | Automatically Saves History Across Calls? |
|---|---|---|
| `ChatModel` | Sends `Prompt` to the model and receives `ChatResponse` | No |
| `ChatClient` | Fluent API to build prompts, options, advisors, and call the model | No, unless a memory mechanism is configured |
| `ChatMemory` | Reads, adds, and clears messages by conversation ID | Yes, depending on the configured repository |
| `ChatMemoryRepository` | Stores/reads messages for each conversation | Yes, depending on the implementation |
| `MessageChatMemoryAdvisor` | Injects history from `ChatMemory` into the request and updates memory via the advisor flow | Uses the provided memory |
| Application database/domain service | Stores users, sessions, permissions, order state, workflows, and business data | Yes, per application design |

`ChatMemory` only solves the conversation history portion that needs to be sent back to the model. It is not a general-purpose database for storing shopping carts, access permissions, payment state, approval outcomes, or arbitrary business facts. Those data must be stored and checked by dedicated business services/repositories.

## 3. Lifecycle of a Memory-Enabled Conversation Turn

A multi-turn request typically follows these steps:

1. The client sends `conversationId` along with the new message.
2. The backend authenticates the user and verifies they have permission to access that conversation.
3. The application retrieves the corresponding history from the memory repository.
4. An advisor or service places the history along with the new message into the prompt.
5. `ChatClient` calls the chat model.
6. After receiving a valid response, history is updated according to the memory strategy.
7. The application returns the result and required metadata to the client.

```mermaid
sequenceDiagram
    participant U as User
    participant API as Spring Boot API
    participant Auth as Authorization
    participant Mem as ChatMemory
    participant AI as ChatClient / ChatModel
    U->>API: conversationId + message
    API->>Auth: Verify conversation permission
    Auth-->>API: Allowed
    API->>Mem: get(conversationId)
    Mem-->>API: Relevant history
    API->>AI: Prompt + history + new message
    AI-->>API: Assistant response
    API->>Mem: add(user message, assistant message)
    API-->>U: Answer
```

When using an advisor, some memory read and update steps are handled automatically by the advisor. Nevertheless, the backend must still validate the conversation ID and access permissions before calling `ChatClient`.

## 4. ChatMemory and ChatMemoryRepository

`ChatMemory` is the abstraction for working with messages by conversation ID. Typical basic operations include:

- `get(conversationId)`: retrieve stored messages for the conversation.
- `add(conversationId, messages)`: append one or more messages to history.
- `clear(conversationId)`: delete the conversation's history.

`ChatMemoryRepository` is the underlying storage abstraction. Depending on the Spring AI version, the repository provides operations to find, save, and delete messages by conversation ID. Implementations can store data in process memory, JDBC, or another supported storage system.

Do not conflate these two abstractions: `ChatMemory` defines how the application interacts with history, whereas the repository determines where history is stored and what lifecycle it survives.

## 5. Configuring MessageWindowChatMemory

`MessageWindowChatMemory` is an implementation that manages a bounded window of messages. When history grows beyond the configured limit, older messages can be evicted from the window according to the implementation's policy to keep the context sent to the model bounded.

Example configuring in-memory storage:

```java
@Configuration
class ChatMemoryConfiguration {

    @Bean
    ChatMemory chatMemory() {
        return MessageWindowChatMemory.builder()
                .chatMemoryRepository(new InMemoryChatMemoryRepository())
                .maxMessages(20)
                .build();
    }
}
```

Using `InMemoryChatMemoryRepository` suits demos or simple tests. Data in process memory is lost on application restart and is not shared across instances. `maxMessages(20)` limits the count of messages, not turn pairs or tokens. Check how the version in use handles system messages and window truncation.

A message-count window bounds history length, but it does not guarantee the prompt always fits inside the context window: a single message can still be very large. The application needs additional length limits, context selection, or token estimation when that constraint matters.

## 6. Using MessageChatMemoryAdvisor with ChatClient

`MessageChatMemoryAdvisor` connects `ChatMemory` to `ChatClient` calls. The advisor loads history by conversation ID, adds relevant messages to the prompt, and updates memory as part of the execution flow.

Configuration example:

```java
@Configuration
class ChatClientConfiguration {

    @Bean
    ChatClient conversationChatClient(
            ChatClient.Builder builder,
            ChatMemory chatMemory) {
        return builder
                .defaultAdvisors(
                        MessageChatMemoryAdvisor.builder(chatMemory).build())
                .build();
    }
}
```

When calling, pass the conversation ID via an advisor parameter:

```java
String answer = conversationChatClient.prompt()
        .user("Explain further with an example.")
        .advisors(advisor -> advisor.param(
                ChatMemory.CONVERSATION_ID, conversationId))
        .call()
        .content();
```

Verify exact class names, builders, and parameter passing against your project's Spring AI version. `ChatMemory.CONVERSATION_ID` is the standard key used by the advisor to determine which history to read/write. If the conversation ID is not passed properly, the advisor may fall back to a default value or fail to locate the intended history depending on configuration.

### 6.1. Never Share a Fixed Conversation ID Across Everyone

If every request uses the same ID, messages from different users get mixed into the same history. The conversation ID must correspond to an actual conversation and be bound to the user/tenant by the backend. Never accept an ID sent by the client and assume it proves ownership.

### 6.2. Advisors Do Not Replace Authorization

The advisor focuses on handling prompts and memory. It does not verify on its own whether the caller is allowed to read the conversation. Check permissions before calling the client; if needed, use a service facade so every request passes through that check.

## 7. Managing Conversation IDs Safely

A conversation ID is a history identifier, not a credential. Even a hard-to-guess ID does not replace authorization.

The backend should:

- Generate conversation IDs or validate that supplied IDs are valid.
- Persist relationships between conversations, users, and tenants.
- Enforce authorization on every request, even if the user previously accessed the conversation.
- Prevent reading histories belonging to other tenants.
- Limit conversation counts and retention lifetimes per policy.
- Avoid putting sensitive IDs into logs or metric labels unnecessarily.

Example check before calling the model:

```java
Conversation conversation = conversationRepository
        .findByIdAndOwnerId(conversationId, currentUserId)
        .orElseThrow(() -> new AccessDeniedException("No permission to access conversation"));

String answer = conversationChatClient.prompt()
        .user(message)
        .advisors(a -> a.param(ChatMemory.CONVERSATION_ID, conversation.getId()))
        .call()
        .content();
```

`Conversation`, `conversationRepository`, and `currentUserId` are application-defined components. The example shows that the ID passed to memory must come from a conversation verified by the backend.

## 8. In-Memory vs. Persistent Memory

Repository choice directly affects durability and scalability:

| Storage Type | Pros | Limitations |
|---|---|---|
| In-memory repository | Easy to configure, fits demos/unit tests | Lost when the process stops; not shared across instances |
| JDBC/database | Durable, queryable, and backed up with the system | Requires schema, migrations, indexes, and transaction management |
| Custom repository | Integrates with existing storage or custom policies | Must handle ordering, concurrency, retention, and recovery yourself |

In multi-instance environments, heap-stored memory on one instance can cause the next request hitting another instance to miss history. Use a shared repository or consistent session routing if your architecture requires it. Do not rely on sticky sessions as your sole durability mechanism.

When using a JDBC repository, configure the datasource, schema, and migrations according to your starter/version guide. Do not assume table or column names remain identical across versions. Persist only necessary messages; large media should reside in object storage with controlled references stored in messages.

## 9. Managing History Explicitly Instead of Using an Advisor

You can use `ChatMemory` directly if you need step-by-step control:

```java
String send(String conversationId, String text) {
    List<Message> history = chatMemory.get(conversationId);

    List<Message> promptMessages = new ArrayList<>(history);
    UserMessage userMessage = new UserMessage(text);
    promptMessages.add(userMessage);

    ChatResponse response = chatModel.call(new Prompt(promptMessages));
    AssistantMessage assistantMessage = response.getResult().getOutput();

    chatMemory.add(conversationId, List.of(userMessage, assistantMessage));
    return assistantMessage.getText();
}
```

This example omits validation, authorization, system instructions, missing-response handling, and transactions. In a real application, include server-managed system messages and update memory only after receiving a valid response. If the model call fails, do not record a fake assistant message or mark the turn as complete.

Explicit management fits when you need to:

- Select specific messages instead of putting the entire history into the prompt.
- Combine summaries, retrieved data, and the most recent history.
- Record per-turn status or separate audit trails.
- Apply different retention policies per message type.
- Control the exact moment history is committed.

An advisor fits when you want to integrate memory into `ChatClient` with less boilerplate. Both approaches can coexist in an application, but a single flow should have one clear source of history so duplicate messages are not appended twice.

## 10. Limitations of a Conversation Window

A memory window bounds the number of messages kept in the prompt, but it has limitations:

- References to older decisions or facts can disappear once messages are evicted.
- A single very long message can still push the prompt past the context window.
- Splitting dependent messages can break meaning.
- Tool calls and tool responses may need to be kept as pairs or complete sequences.
- Old content may contain outdated or no longer accurate information.

Do not increase `maxMessages` indefinitely to solve lost context. Large windows raise token usage, latency, and cost while introducing irrelevant text into the prompt. Pick limits tailored to the task and evaluate using representative conversations.

## 11. Combining a Recent Window with Summaries

For long conversations, you can summarize older turns while keeping a handful of the most recent messages verbatim. The prompt for a new turn may consist of:

1. Current system instructions.
2. A generated summary of older history.
3. A few of the most recent messages.
4. Retrieved data relevant to the current question.
5. The new user message.

A summary is model-transformed data and can omit or misinterpret details. Store summaries alongside the source message range, creation timestamp, and prompt version. For critical facts, retain provenance or references to authoritative business records instead of trusting summaries alone.

Do not carry every old detail into the summary if it is unnecessary for the current task. Apply the same security and retention policies to summaries as to raw history.

## 12. ChatMemory Is Not Long-Term Memory of Truth

Conversation history records what was said, not proof that the content is true. Users can provide wrong information; models can answer incorrectly; tools can return stale results. Memory stores those messages if policy permits, but storing them does not make them verified facts.

For business facts such as account balance, order status, access permissions, or appointments, read from the authoritative source system whenever needed. Never rely on an old assistant message to determine current state.

You can separate sources as follows:

| Data Type | Recommended Source |
|---|---|
| Previous questions and answers | ChatMemory/conversation store |
| Authenticated user name | Identity/authentication service |
| Resource access permissions | Authorization service/database |
| Order status | Order service/database |
| Reference documents | Access-controlled search/RAG repository |
| Long-term preferences or profile | Profile store governed by consent and policy |

## 13. Prompt Injection and Untrusted Data in Memory

Historical messages may contain user-supplied instructions, document text, or tool outputs. When re-injected into prompts, they remain untrusted data. Never treat all of memory as system instructions.

Required safeguards:

- Keep system messages under backend control.
- Prevent clients from injecting `SystemMessage` or spoofing assistant/tool messages.
- Separate user content, retrieved data, and tool outputs.
- Restrict tool permissions and schemas at the application layer.
- Never let memory determine access permissions.
- Summarize history in a way that preserves provenance and marks unverified claims.
- Filter or remove old messages that no longer comply with policy.

A malicious instruction in history does not become more trustworthy merely because it was saved from an earlier turn. When reloading memory, the application must still maintain the boundary between instructions and data.

## 14. Handling Concurrency and Message Ordering

Two requests on the same conversation may read the same history snapshot, call the model concurrently, and write results in different orders. When that happens, the second request's reply ignores the first request's content or history becomes interleaved.

For each conversation, consider:

- Serializing turns via a lock or queue keyed by conversation ID.
- Using versioning/optimistic locking to detect history changes.
- Assigning sequence numbers to messages and persisting in deterministic order.
- Using idempotency keys to handle client retries.
- Committing a turn only once success or failure is determined.

Do not lock the entire application if serialization is only needed within a single conversation. Different conversations can still execute in parallel.

## 15. Error Handling and Safe Memory Updates

A conversation turn can fail during authorization, repository reads, model calls, or message persistence. Distinguish the cases:

| Failure | Handling |
|---|---|
| No conversation permission | Reject; do not read memory or call the model |
| Repository read failure | Abort request or apply policy-approved fallback; never silently use another conversation's history |
| Provider timeout/rate limit | Retry with bounds if appropriate; do not write a fake assistant message |
| Response missing generation | Mark turn as failed; do not append blank content as a successful answer |
| Repository write failure | Record incomplete state and apply a recovery strategy |
| Client retries request | Use idempotency to avoid duplicate writes or unnecessary model calls |

If the model answered but the database write failed, the client might retry and trigger a second generation. Design turn/job states or an appropriate idempotency mechanism to avoid duplicating costs and messages.

## 16. Deletion, Retention, and Memory Privacy

Conversations can contain personal data, business details, or secrets accidentally sent by users. Clearly define:

- History retention period and expiration conditions.
- Who can read, edit, or delete a conversation.
- How memory is deleted in the repository and related data in other storage systems.
- How backups, replicas, summaries, and audit logs are handled.
- How data is masked in logs/traces.
- Storage rules by tenant and environment.

`chatMemory.clear(conversationId)` deletes messages through the memory API, but the application must also clean up conversation records, summaries, media, caches, replicas, and audit trails per policy. Do not equate clearing memory with erasing all user data across the system.

Never store API keys, access tokens, or credentials in conversation history. If a secret is detected in input, mask it before saving and advise the user to rotate the compromised secret.

## 17. Testing ChatMemory and Stateless ChatClient

Cover the following test groups:

1. **Stateless behavior:** two independent calls without memory do not share messages automatically.
2. **Memory retrieval:** different conversation IDs return distinct histories.
3. **Advisor integration:** `MessageChatMemoryAdvisor` injects the right history and updates messages after responses.
4. **Window policy:** retained messages stay within bounds and preserve order.
5. **Persistence:** history survives service restarts or requests routed to another instance when using a durable repository.
6. **Authorization:** users/tenants cannot access conversations outside their permissions.
7. **Concurrency:** concurrent requests do not corrupt ordering or overwrite messages.
8. **Failure paths:** provider or repository errors do not produce bogus completed turns.
9. **Retention/deletion:** clear/expire removes the exact scope of data specified by policy.

Unit tests can use an in-memory repository or a fake `ChatMemory` without calling a live provider. Integration tests verify durable repositories, advisors, and model/provider behavior separately. For non-deterministic model outputs, assert prompt structure, history propagation, and content criteria rather than exact full-string matches.

## 18. Observing and Operating Conversations

Useful operational signals to observe:

- Internal conversation IDs anonymized or hashed when needed.
- Number of messages loaded and number of messages evicted from the window.
- Repository type, memory window size, and prompt version.
- Model/provider, latency, and token usage when available.
- Counts of succeeded, failed, retried, and canceled turns.
- Version conflicts or duplicate request rates.
- Rate of conversations expired/deleted per policy.

Avoid logging full message contents in production unless necessary. Never use unique conversation IDs as high-cardinality metric labels. When investigating content, use traces with strict access controls and explicit retention.

## 19. Hands-On Exercise: Conversation-Scoped Java Assistant

Build an API allowing users to ask follow-up questions about Java:

1. Create a `Conversation` entity/domain linked to an owner or tenant.
2. Configure `ChatMemory` using `MessageWindowChatMemory` with an appropriate repository.
3. Create a `ChatClient` with `MessageChatMemoryAdvisor`.
4. Have the API accept `conversationId` and a new message; verify authorization before calling the client.
5. Pass `ChatMemory.CONVERSATION_ID` to the advisor.
6. Send the first question: "What is an interface in Java?".
7. Send the second question: "Give me an example of it." and verify the model receives the prior context.
8. Send a request with a different conversation ID and verify histories do not mix.
9. Exceed `maxMessages`, inspect the window, and evaluate the impact of losing older context.
10. Test deleting the conversation, restarting the service, and sending two concurrent requests.

The exercise is complete when `ChatClient` remains safely reusable, histories are isolated per conversation ID, authorization is enforced in the backend, memory is bounded, and data is persisted/deleted according to policy.

## 20. Self-Assessment Checklist

- [ ] I understand that `ChatClient` does not retain conversation state across calls on its own.
- [ ] I can distinguish `ChatClient`, `ChatModel`, `ChatMemory`, and business state.
- [ ] I know the roles of `ChatMemoryRepository` and `MessageWindowChatMemory`.
- [ ] I can configure `MessageChatMemoryAdvisor` and pass the conversation ID.
- [ ] I never share a single conversation ID across multiple users.
- [ ] I enforce authorization before reading or writing memory.
- [ ] I choose an appropriate repository for single-instance or multi-instance environments.
- [ ] I understand that a message-count window limit is not a token limit.
- [ ] I know when summaries or explicit history management are needed.
- [ ] I do not treat memory as a source of truth for business data.
- [ ] I account for prompt injection, concurrency, error handling, and retention in memory.
- [ ] I have tests covering stateless behavior, advisors, persistence, access control, and deletion.

Upon completing this checklist, learners can explain why `ChatClient` is stateless, integrate `ChatMemory` properly, manage conversation-scoped history, and keep control over conversation data at the application layer.
