# Building Explicit Conversation History with a List of Messages

## Lesson Objectives

After this lesson, you will be able to:

- Build an ordered list of `Message` objects to represent the complete context of a chat turn.
- Combine a system message, user/assistant history, and the current question into a `Prompt`.
- Update history after receiving a response from `ChatModel`.
- Persist, load, and bound conversation history by conversation ID and user.
- Avoid sending duplicate messages, mixing data across conversations, or exceeding context window limits.

## Why Build History Explicitly?

A chat model typically processes only the messages sent in the current request. If a user asks “What is an interface?” and follows up with “Give an example with Payment”, the model needs to see the previous question and previous answer to understand what topic “Payment” continues.

The application can construct the context itself using a `List<Message>` and pass that list into a `Prompt`. This approach is called explicit history management: application code decides which messages are kept, in what order, when they are persisted, and what subset is sent to the model on the next turn.

Spring AI provides the `Message` abstraction, concrete message types, and `Prompt`. The framework standardizes the data sent to the model; the application remains responsible for conversation management, persistence, authorization, context bounding, and concurrency handling.

## Structure of a Conversation History

A simple history typically consists of messages in order:

```text
system: You are a Java assistant. Answer in English.
user: What is an interface in Java?
assistant: An interface defines a contract that a class can implement.
user: Give an example with Payment.
assistant: You can define a Payment interface with a pay() method...
```

In Spring AI, the commonly used types are:

| Type | Content |
|---|---|
| `SystemMessage` | Background instructions configured by the application. |
| `UserMessage` | User questions or input data. |
| `AssistantMessage` | Assistant responses from previous turns. |
| `ToolResponseMessage` | Results returned from tools in a tool calling flow. |

These types implement the `Message` abstraction. The message list must preserve exact conversation order. An assistant reply must follow the user message it answers; a tool response must follow its corresponding assistant tool call according to the provider's protocol.

## Creating a `Prompt` from a `List<Message>`

Simple example with history constructed in code:

```java
import java.util.ArrayList;
import java.util.List;

import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.SystemMessage;
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.ai.chat.prompt.Prompt;

List<Message> messages = new ArrayList<>();
messages.add(new SystemMessage(
    "You are a Java assistant. Answer in English and give a short example."
));
messages.add(new UserMessage("What is an interface in Java?"));
messages.add(new AssistantMessage(
    "An interface defines a contract that a class can implement."
));
messages.add(new UserMessage("Give an example with Payment."));

Prompt prompt = new Prompt(messages);
ChatResponse response = chatModel.call(prompt);
String answer = response.getResult().getOutput().getText();
```

`Prompt` accepts a `List<Message>`, and `ChatModel.call(...)` sends the prompt to the configured model. The text output is extracted from the `ChatResponse` result. The imports and constructors above belong to the Spring AI API; verify the corresponding packages if your project uses a different release.

In this example, the list contains a system message, one completed user/assistant turn, and the latest question. The model has enough context to answer seamlessly.

## Updating History After Each Turn

A successful conversation turn typically has four steps:

1. Load the stored history for the conversation and verify the user has access permission.
2. Build the outbound message list: system message, selected history, and the current user message.
3. Call the model and receive the assistant response.
4. Append the new user message and assistant message to history, then persist them.

Flow diagram:

```mermaid
sequenceDiagram
    participant U as User
    participant S as Chat Service
    participant R as Conversation Repository
    participant M as ChatModel
    U->>S: Send new question
    S->>R: Load conversation history
    R-->>S: Stored messages
    S->>S: Assemble system + history + new user
    S->>M: call(Prompt)
    M-->>S: ChatResponse
    S->>S: Extract assistant message
    S->>R: Save new user + new assistant
    S-->>U: Return answer
```

This ordering avoids persisting an answer that does not yet exist. If the model call fails, the application must decide whether to record the user message with an error status for investigation; it must never insert a fake assistant message as if the model had answered successfully.

## Example Service for Explicit History Management

First, define a repository abstraction. The example describes only the required contract; the implementation can use JPA, JDBC, Redis, or another suitable store.

```java
public interface ConversationRepository {

    List<Message> loadMessages(String conversationId, String userId);

    void appendMessages(
        String conversationId,
        String userId,
        List<Message> newMessages
    );
}
```

Service using `ChatModel` to build a prompt from history:

```java
@Service
public class ConversationService {

    private final ChatModel chatModel;
    private final ConversationRepository repository;

    public ConversationService(
        ChatModel chatModel,
        ConversationRepository repository
    ) {
        this.chatModel = chatModel;
        this.repository = repository;
    }

    public String ask(
        String conversationId,
        String authenticatedUserId,
        String question
    ) {
        List<Message> history = repository.loadMessages(
            conversationId,
            authenticatedUserId
        );

        List<Message> promptMessages = new ArrayList<>();
        promptMessages.add(new SystemMessage(
            "You are a Java assistant. Answer in English, clearly and with examples."
        ));
        promptMessages.addAll(history);
        promptMessages.add(new UserMessage(question));

        ChatResponse response = chatModel.call(new Prompt(promptMessages));
        String answer = response.getResult().getOutput().getText();

        repository.appendMessages(
            conversationId,
            authenticatedUserId,
            List.of(new UserMessage(question), new AssistantMessage(answer))
        );

        return answer;
    }
}
```

Common imports needed in the example: `java.util.ArrayList`, `java.util.List`, `org.springframework.ai.chat.model.ChatModel`, `org.springframework.ai.chat.messages.Message`, `SystemMessage`, `UserMessage`, `AssistantMessage`, `org.springframework.ai.chat.prompt.Prompt`, and `org.springframework.ai.chat.model.ChatResponse`.

This is a skeleton to illustrate the flow. In a real application, you must check that the conversation exists, verify ownership, validate question length, handle provider errors, and ensure the append operation is consistent. `authenticatedUserId` must come from the server's security context, never trusting an arbitrary user ID supplied in the request body.

## Omit the System Message from Persisted History When Unnecessary

A clean organizational pattern is to store only the user and assistant turns while injecting the system message from configuration when building the prompt. That way, the repository stores only conversation content, and the application can update background instructions by prompt version without rewriting all historical records.

For example:

```java
List<Message> promptMessages = new ArrayList<>();
promptMessages.add(systemMessageForCurrentVersion());
promptMessages.addAll(conversationHistory);
promptMessages.add(new UserMessage(question));
```

If business requirements demand reproducing an exact historical request, you can additionally store the prompt version or system message version as metadata. Avoid storing default system messages in multiple places and accidentally sending duplicates or mixing different versions.

## Persisting History as Durable Data

An in-memory `List<Message>` exists only for the lifetime of the current process. If you want users to reopen conversations after an application restart or across different instances, history must be persisted to a data store.

A simple relational schema might include:

| Field | Meaning |
|---|---|
| `conversation_id` | Conversation identifier. |
| `user_id` | Owner or tenant permitted to access it. |
| `sequence_no` | Message order within the conversation. |
| `role` | Message role, e.g., `USER`, `ASSISTANT`, `TOOL`. |
| `content` | Text content or normalized payload. |
| `metadata` | Necessary metadata, such as tool call ID or media type. |
| `created_at` | Timestamp when the message was created. |

When reading, query by `conversation_id` and order ascending by `sequence_no`. Never rely on physical storage order or timestamps that might collide to reconstruct history.

For multimodal messages, you do not have to store raw binary data in the `content` column. You can store an object storage reference along with MIME type, checksum, and metadata, then verify access permissions before loading media into the prompt. Avoid storing unrestricted public URLs or unvalidated references.

## Selecting Which Portion of History to Send

Not every stored message needs to be sent on every request. The total token count across the system message, history, retrieved data, and new question must fit within the model/provider limit while leaving headroom for output.

A simple policy is to retain the last N turns. However, trim by complete turn pairs rather than taking an arbitrary N messages. If you keep an assistant message without its preceding user message, the context can become confusing.

Example of selecting recent messages by user/assistant pairs:

```java
List<Message> selectRecentTurns(List<Message> history, int maxMessages) {
    if (history.size() <= maxMessages) {
        return List.copyOf(history);
    }

    int start = history.size() - maxMessages;
    if (start % 2 != 0) {
        start++;
    }
    return List.copyOf(history.subList(start, history.size()));
}
```

This snippet is only an illustration for simple histories made of user/assistant pairs and assumes `maxMessages` is chosen appropriately. Do not use it directly for histories containing tool calls, media, system/developer messages, or incomplete messages, because a single turn can span multiple related messages. In a real application, store turn boundaries (turn IDs) or event structures to select complete turns intact.

Other common strategies:

- **Token-based limits:** estimate tokens per message and keep only what fits the context budget.
- **Summarization:** convert older conversation segments into a structured summary retaining key facts and provenance.
- **Retrieval:** store facts or long conversations externally and retrieve parts relevant to the current question.
- **Hybrid policy:** keep a few recent turns plus a summary and bounded retrieval results.

Counting characters is not equivalent to counting tokens. Vietnamese, source code, and multimodal content can consume tokens very differently. Use a tokenizer or estimator suited to your model or apply conservative limits, and handle cases where the provider rejects requests for exceeding context length.

## Handling Tool Messages in History

When a conversation involves tool calling, history contains more than user/assistant pairs. A logical sequence might look like:

```text
user: Where is order A102?
assistant: tool call findOrderStatus(orderId="A102")
tool: {"orderId":"A102","status":"IN_TRANSIT"}
assistant: Order A102 is currently in transit.
```

In the next request, if tool context must be retained, keep the assistant tool call together with its corresponding tool response and required identifiers. Do not turn a tool call into an `AssistantMessage` containing only free-form prose and expect the provider to recognize it as a tool invocation. Actual tool call structures are represented by dedicated metadata/objects per the Spring AI API and provider protocol.

When persisting tool messages, record which tool ran, what result was returned, and the linking identifier. Never allow clients to submit arbitrary tool results and treat them as server-verified outputs.

## Concurrency and Conversation Consistency

Two requests can arrive for the same conversation nearly simultaneously. If both load the same older history and then write their results sequentially, the later write may overwrite the earlier turn or produce an ordering that does not reflect reality.

Ways to handle this:

- Use optimistic locking with a conversation version; if the version changed, reload history and reprocess per policy.
- Use transactions and monotonically increasing sequence numbers to guarantee append order.
- Lock per conversation during processing if business rules require strict serialization; configure lock timeouts.
- Attach a request ID / idempotency key to prevent duplicate saves on client retries.
- Define explicitly whether a conversation permits multiple concurrent turns.

Do not hold a database transaction open while waiting on the model if provider latency is high. You can load a snapshot along with its version, call the model outside the transaction, and then append using an optimistic check. If the version has changed, the application must decide whether to retry, return a conflict, or ask the client to resubmit.

## Security When Loading and Saving History

Conversation history can contain personal data, internal information, and tool outputs. Apply these rules:

- Verify conversation ownership on every load or append; a conversation ID is not authentication proof.
- Partition data by user/tenant across queries, caches, and object storage.
- Validate message roles and provenance when reading persisted data; never trust client-submitted content as verified history.
- Configure retention periods, deletion policies, and appropriate access controls.
- Mask or strip sensitive details before sending messages to the provider.
- Never store API keys, secrets, or credentials inside conversation content.
- Avoid logging full history; use IDs and sanitized metadata for incident investigation.

A system message can guide how the model handles data, but it does not replace access control. The application must ensure only data the current user is authorized to see ever enters the prompt.

## Testing History Management

Key tests include:

1. **Message order:** system message is in the right position; history preserves order; current user message is at the end of the prompt.
2. **Turn updates:** after the model responds successfully, exactly one user message and one assistant message are persisted.
3. **Provider failures:** when the model errors, no fake assistant response is saved; verify the policy for recording failed requests.
4. **Conversation isolation:** user A cannot load or append to user B's history.
5. **Context bounds:** long histories are trimmed by complete turns or summarized according to policy.
6. **Tool flow:** assistant tool calls and tool responses preserve their relationship, order, and metadata.
7. **Concurrency:** two requests on the same conversation do not drop messages or corrupt ordering.
8. **Recovery:** after an application restart, history is read back in the exact order from the repository.

Unit tests can mock `ChatModel` and `ConversationRepository` to verify prompts and appended messages. Database integration tests verify sequence numbers, transactions, and optimistic locking. You do not need to call a real model for every test; reserve provider integration tests for a dedicated profile.

## Key Takeaways

- Explicit history is a `List<Message>` built, ordered, and passed into a `Prompt` by the application.
- Each successful turn typically appends one `UserMessage` and one `AssistantMessage` to history.
- You can inject the system message from configuration when assembling the prompt and persist only the conversation turns needed.
- Durable history storage requires a conversation ID, owner, message sequence, and enough metadata to reconstruct tool/media flows.
- Select history by turns and token budget; never slice arbitrarily in a way that breaks user/assistant or tool call/result pairs.
- Enforce access checks, handle concurrent requests, and test recovery before using history in production.
