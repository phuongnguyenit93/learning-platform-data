# Adding One or More Messages with ChatMemory.add

In the **Memory API** section of the **SPRING_AI_MEMORY_ADVISORS** module, the foundational operation for building conversation memory is putting messages into the memory store via `ChatMemory.add`. This is essential to understand before configuring `MessageChatMemoryAdvisor` for `ChatClient`, swapping `ChatMemoryRepository` for JDBC, bounding the context window, or integrating semantic retrieval through `VectorStore`.

**Learning objectives:** properly use both `add` overloads for single or multiple messages; understand how `conversationId` partitions conversations, how `MessageWindowChatMemory` handles new messages, and how to read them back with `get`; and distinguish manual writes from Advisor-managed writes.

> **Version scope:** examples focus on `ChatMemory` in Spring AI 1.x and 2.x versions that still retain this API. Starting in **Spring AI 2.1.0**, `ChatMemory`, `ChatMemoryRepository`, and `MessageChatMemoryAdvisor` are marked deprecated and scheduled for removal in 3.0.0 in favor of **Session Memory**. The final section shows the conceptual migration path; for new projects, check your version and the corresponding Session Memory guide.

## 1. What Problem Does ChatMemory.add Solve?

A language model typically does not retain history across independent requests. The application must manage messages such as “I am learning Spring AI”, “Explain in Java”, and prior replies to send appropriate context on the next call.

`ChatMemory` defines three core operations:

| API | Effect |
| --- | --- |
| `add(conversationId, message)` | Appends **one** `Message` to the specified conversation. |
| `add(conversationId, messages)` | Appends a **list** `List<Message>` to that conversation. |
| `get(conversationId)` | Returns the messages currently stored in memory for that ID. |
| `clear(conversationId)` | Clears the memory associated with that conversation. |

The two `add` overloads have the following Java signatures:

```java
// ChatMemory interface description, simplified to focus on add.
void add(String conversationId, List<Message> messages);

default void add(String conversationId, Message message) {
    // Default API converts the single-message case into a list.
    add(conversationId, List.of(message));
}
```

Each `Message` is an object representing a role and content in the conversation, such as `UserMessage` (user), `AssistantMessage` (assistant), or `SystemMessage` (system instruction).

**Input distinction:** `add` does not accept a plain string like `add(id, "Hello")`. You must construct the appropriate `Message` object, such as `new UserMessage("Hello")`. The method returns `void`; to inspect state after adding, call `get` or check the repository.

### Conversation ID Is the Data Isolation Key

The `conversationId` parameter is **required** in every `add` call. Two calls with the same ID share the same memory; two different IDs are two independent datasets for lookup.

```text
conversationId = "user-42:chat-1"  ->  [User, Assistant, User, ...]
conversationId = "user-42:chat-2"  ->  [User, Assistant, ...]
conversationId = "user-99:chat-1"  ->  [User, Assistant, ...]
```

The ID naming above is illustrative only. In a real application, the server must bind the conversation to an authenticated account and **verify ownership** before allowing additions, reads, or deletions. Never share a fixed ID like `default` across all users, and never treat a client-supplied ID as proof of authorization.

## 2. Setting Up Memory for the Examples

`ChatMemory` is an abstraction; a concrete implementation is needed. `MessageWindowChatMemory` provides windowed memory, using a `ChatMemoryRepository` to read and write retained messages.

The following example uses an in-memory repository and up to eight messages for learning purposes:

```java
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.memory.repository.InMemoryChatMemoryRepository;

ChatMemory memory = MessageWindowChatMemory.builder()
        .chatMemoryRepository(new InMemoryChatMemoryRepository())
        .maxMessages(8)
        .build();

String conversationId = "user-42:chat-spring-ai";
```

`InMemoryChatMemoryRepository` lets you experiment with the API without a database or model access key. Data in this repository only lives inside the process; restarting the application will not automatically restore history. When moving to JDBC or a durable backend, `ChatMemory.add` calls can remain the same, but you must configure the repository, schema, access control, and concurrency handling appropriately.

`maxMessages(8)` means the window strategy limits the **number of message objects**, not eight Q&A turns and not eight tokens. How older messages are evicted depends on the implementation. In `MessageWindowChatMemory`, system messages are preserved preferentially and window trimming can align to conversation turn boundaries.

## 3. Adding One Message with add(conversationId, Message)

This is the simplest way to record a user question or an existing answer:

```java
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.ai.chat.messages.AssistantMessage;

memory.add(
        conversationId,
        new UserMessage("I am learning how to manage memory with Spring AI.")
);

memory.add(
        conversationId,
        new AssistantMessage("Which operation example would you like to see?")
);
```

After the two calls, memory for that ID holds two messages in the order they were added. We can inspect them:

```java
import java.util.List;
import org.springframework.ai.chat.messages.Message;

List<Message> saved = memory.get(conversationId);

System.out.println(saved.size());                    // 2
System.out.println(saved.get(0).getMessageType());   // USER
System.out.println(saved.get(1).getMessageType());   // ASSISTANT
```

Here `memory.get` reads the content currently stored in memory. It **does not** call the AI model, does not generate an answer, and does not automatically create embeddings. `ChatMemory.add` only handles placing message objects into the memory store according to the implementation's policy.

Use the single-message overload when only one new conversation event occurs and the application controls manual writes. When a `UserMessage` arrives before the model responds, you can add the user's message first, and add the `AssistantMessage` once a valid output is received.

## 4. Adding Multiple Messages with add(conversationId, List<Message>)

When restoring a conversation snippet, loading test data, or inserting a known sequence of messages into memory, pass `List<Message>` in chronological order:

```java
import java.util.List;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.ai.chat.messages.AssistantMessage;

List<Message> importedMessages = List.of(
        new UserMessage("I want to learn ChatMemory.add."),
        new AssistantMessage("We will start with adding a single message."),
        new UserMessage("What about adding an entire list?"),
        new AssistantMessage("Pass List<Message> to the second overload.")
);

memory.add(conversationId, importedMessages);
```

Unlike the single-message overload, this call passes the entire list into a single operation. **It does not guarantee an atomic transaction across every repository.** Safety on write failures, retries, or concurrent requests depends on the implementation and underlying storage layer.

A concise initialization that remains explicit about the generic type:

```java
memory.add(conversationId, List.<Message>of(
        new UserMessage("First question"),
        new AssistantMessage("First response")
));
```

Keep in mind:

- **Order in `List<Message>` matters.** If a response is recorded before its corresponding question, the context returned to the LLM can become invalid.
- **There is no default deduplication.** If the application calls `add` twice with the same content, duplicate messages may appear in memory; handle retry/idempotency at the application layer when needed.
- **The list can exceed the window.** `MessageWindowChatMemory` recalculates the retained set; older messages may no longer appear in `get` after adding.
- **Do not pass `null`.** With the default implementation above, an empty conversation ID, a `null` list, or a `null` element are rejected; `List.of` also rejects `null` elements automatically.

### Complete Java Example: Both Overloads

The following snippet runs independently of any AI provider (assuming the project has the Spring AI dependency containing the imported classes):

```java
import java.util.List;

import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.UserMessage;

public class MemoryAddDemo {

    public static void main(String[] args) {
        ChatMemory memory = MessageWindowChatMemory.builder()
                .maxMessages(10)
                .build();

        String conversationId = "learner-42:exercise-1";

        // Overload 1: add a single message.
        memory.add(conversationId, new UserMessage("I am learning Spring AI."));

        // Overload 2: add a list of messages in order.
        List<Message> nextMessages = List.of(
                new AssistantMessage("Try calling ChatMemory.add."),
                new UserMessage("How do I read back the added content?"),
                new AssistantMessage("Call get(conversationId).")
        );
        memory.add(conversationId, nextMessages);

        List<Message> result = memory.get(conversationId);
        System.out.println("Message count: " + result.size()); // 4
        result.forEach(m -> System.out.println(m.getMessageType()));
    }
}
```

The role output in this case:

```text
Message count: 4
USER
ASSISTANT
USER
ASSISTANT
```

`MessageWindowChatMemory.builder()` defaults to an in-memory repository, so the example requires no database setup. Re-running the program starts with a fresh memory store. With `maxMessages(10)`, none of the four messages in this example are evicted.

## 5. How Does ChatMemory.add Coordinate with ChatMemoryRepository?

In Spring AI, `ChatMemory` defines the API and message-selection policy. `ChatMemoryRepository` is the abstraction responsible for **storing and retrieving messages**; applications typically call `ChatMemory.add` rather than manipulating the repository directly so that the window policy is enforced.

```mermaid
flowchart LR
    A["add(conversationId, Message/List)"] --> B["MessageWindowChatMemory"]
    B --> C["Read existing messages"]
    C --> D["Merge new messages and apply window"]
    D --> E["ChatMemoryRepository.saveAll"]
    E --> F[("RAM / JDBC / other store")]
    F --> G["get(conversationId)"]
```

Technical note: in `MessageWindowChatMemory`, when `add` is called, the implementation **reads** currently stored messages, **computes** the post-addition message set, and then calls `saveAll` on the repository. This is why window-bounded memory can drop messages outside the retained context even when the backing store is a durable database.

Responsibility table:

| Component | Responsibility | Does Not Do Automatically |
| --- | --- | --- |
| `ChatMemory.add` | Accepts messages by conversation ID, applies the implementation contract | Does not call an LLM or evaluate fact meaning. |
| `MessageWindowChatMemory` | Maintains the context window, trims older messages per policy | Does not guarantee keeping all turns permanently. |
| `ChatMemoryRepository` | Reads/writes the messages `ChatMemory` asks to save | Does not select messages via semantic search by default. |
| `VectorStore` | Stores documents/embeddings and runs similarity search if configured | Not the default backend of `ChatMemory.add`. |

**Chat memory is different from an audit log or chat history.** If you need to store full conversation transcripts for auditing or displaying history, design a separate business history store with clear access controls and retention policies. Do not assume `get` always returns the entire conversation from the beginning.

## 6. How Does the Context Window Affect add?

With `MessageWindowChatMemory`, adding new messages can cause older messages to be evicted from the memory list. As a simplified illustration, suppose the window keeps at most four messages and the history has two complete turns:

```text
Before adding:
[U1, A1, U2, A2]                        (4 messages)

Add a new turn:
add(id, [U3, A3])

After window policy:
[U2, A2, U3, A3]                        (4 messages)
```

This illustration has no `SystemMessage`. In the real implementation:

- `SystemMessage` is handled specially and prioritized when trimming the window; if a new system message is added, older system messages may be replaced.
- Depending on the version, the trimming algorithm may align backward/forward to a `UserMessage` boundary to avoid returning a standalone answer without its original prompt. Thus, with an odd limit or special message structures, the retained result may differ from pure index-based `List` slicing.
- `maxMessages` limits **message objects**, not token size. A very long message can still push the prompt over the model's limit even when the message count is small.

Therefore, verify with `get` after important scenarios. For larger systems, you also need input token limits, history summarization, or session compaction strategies depending on the Spring AI version.

## 7. Manual Add vs. Automatic Recording by MessageChatMemoryAdvisor?

The two common ways to use `ChatMemory` serve different purposes.

### 7.1. Manual Writes When Controlling ChatModel

When using `ChatModel` directly, the application can add the question, fetch history for the prompt, invoke the model, and then add the response:

```java
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.prompt.Prompt;
import org.springframework.ai.chat.messages.UserMessage;

String conversationId = "user-42:session-1";

UserMessage userMessage = new UserMessage("Please explain ChatMemory.add.");

memory.add(conversationId, userMessage);

ChatResponse response = chatModel.call(
        new Prompt(memory.get(conversationId))
);

if (response.getResult() != null
        && response.getResult().getOutput() != null) {
    memory.add(conversationId, response.getResult().getOutput());
}
```

This snippet **assumes** a `chatModel` bean and `memory` variable have already been initialized as shown earlier. In a real application, you must specify how model call errors are handled: whether to keep the `UserMessage` if the call fails, whether retries are allowed, and how to avoid duplicate writes.

This approach is useful when you want explicit visibility into the data flow, use `ChatModel` directly, import content, or actively control write timing.

### 7.2. Automatic Recording via Advisor When Using ChatClient

`MessageChatMemoryAdvisor` combined with `ChatClient` automatically fetches messages before calling the model and updates memory during the request lifecycle, according to how the Advisor is implemented in your version.

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;

// chatModel and memory are created via application configuration.
ChatClient client = ChatClient.builder(chatModel)
        .defaultAdvisors(
                MessageChatMemoryAdvisor.builder(memory).build()
        )
        .build();

String conversationId = "user-42:session-2";

// Preload two previous messages once before continuing the conversation.
memory.add(conversationId, List.of(
        new UserMessage("I want an example in Java."),
        new AssistantMessage("Sure, we will use Java.")
));

// The next turn is handled automatically by the Advisor.
String answer = client.prompt()
        .user("Give me an example of ChatMemory.add.")
        .advisors(a -> a.param(ChatMemory.CONVERSATION_ID, conversationId))
        .call()
        .content();
```

**Avoid duplicate writes:** if an Advisor already manages memory, do not manually call `memory.add(conversationId, new UserMessage(...))` for **the exact request being sent** and also let the Advisor write that same utterance. The same question could appear twice. The example above only uses `add` to **preload data from prior turns**, then lets the Advisor record the new turn.

`ChatMemory.CONVERSATION_ID` is a key in the Advisor context, not an authentication mechanism; the application must still verify ownership of the conversation ID. In Spring AI 2.1, `MemoryAdvisor.CONVERSATION_ID` is the replacement key documented with the same context value.

### Quick Selection Table

| Scenario | Recommended Approach |
| --- | --- |
| Calling `ChatModel` directly, building `Prompt` manually | Manual `add` + `get` before the call + `add` after the response. |
| Calling `ChatClient` with a memory Advisor | Let the Advisor orchestrate reading/writing the current turn. |
| Preloading a sample conversation | `add(id, List<Message>)` before the user starts a new turn. |
| Restoring from a trusted history source | Convert data into `Message` instances with correct roles; consider window limits and avoid duplicate writes. |
| Finding preferences across multiple conversations | Build a dedicated long-term memory mechanism, potentially using `VectorStore`. |

## 8. Valid Inputs, Ordering, and Error Handling

The following operations commonly cause errors or unexpected behavior:

| Scenario | Symptom | Resolution |
| --- | --- | --- |
| `conversationId` is `null`, empty, or whitespace-only | `IllegalArgumentException` in `ChatMemory`/`MessageWindowChatMemory` per input validation | Provide a valid ID and validate permissions on the server. |
| `Message` is `null` | Rejected in the single-message overload | Construct a valid `UserMessage`/`AssistantMessage` before calling. |
| `List<Message>` is `null` or contains a null element | Rejected in `MessageWindowChatMemory` | Validate the import source and strip malformed entries per application rules. |
| Calling `add` with `List<String>` | Type mismatch, fails to compile | Convert strings into objects implementing `Message`. |
| Saving the same request twice | Conversation contains duplicate data | Pick one write path: manual or Advisor; handle idempotency on retry. |
| `get` returns fewer messages than added | Window evicted older content | Check `maxMessages` and window rules; if full history is needed, build a separate store. |
| Restart loses data | Using `InMemoryChatMemoryRepository` | Choose a durable repository and verify schema/connectivity. |
| Multiple requests write concurrently to the same ID | Risk of overwriting or misordering in read-modify-write | Serialize writes per conversation, use locks/transactions/optimistic versioning if supported by the backend. |
| Two users share the same ID | Conversation data may leak or mix | Partition IDs and enforce tenant/user authorization checks. |

### Consistency Issues When Adding Multiple Messages

`List<Message>` in a single `add` is **an input to the memory update algorithm**. Do not assume every store writes the entire list as an indivisible transaction. With multiple application nodes modifying the same conversation, two threads can both read the old version, then overwrite each other's results and lose part of the update.

When true concurrency exists, consider:

- A per-conversation sequential processor or queue.
- A repository supporting data versioning, optimistic locking, or appropriate transactions.
- Retries tagged with a turn ID to prevent duplicate appends.
- A separate append-only history store when every event must be traceable.

## 9. Privacy, Cost, and Context Safety

`ChatMemory.add` may look like an ordinary storage call, but the content written is usually fed back into prompts on subsequent turns. Therefore, writing the wrong data can inflate costs or leak sensitive information.

**Privacy:** never store API keys, access tokens, passwords, or sensitive data unnecessarily. Bind memory storage to an owner, retention period, and deletion capability. Authentication/authorization must execute before calling `add` or `get`; the conversation ID is only an identifier.

**Cost and tokens:** larger message windows increase prompt tokens and model call latency. Smaller windows reduce cost but lose older context sooner. `maxMessages` is **not** equivalent to a token limit; if requests are long, also constrain content size.

**Prompt injection:** never allow arbitrary user-supplied data to become a `SystemMessage`. System instructions must be controlled by trusted application code. When importing external transcripts, validate roles, formats, and content; treat stored messages as data that could carry untrusted directives.

**Vector Store:** `ChatMemory.add` **does not automatically generate embeddings** and does not automatically write to `VectorStore`. Semantic memory, RAG, or cross-session preference retrieval requires a separate pipeline/Advisor to extract and query relevant content, while applying authorization filters before injecting results into the prompt.

**Consistency:** stale information can become wrong. If storing user preferences or long-term facts, implement update, expiration, and deletion mechanisms separate from a pure conversation window.

## 10. Hands-On Lab: Try Each Overload and Observe the Window

Create a test program with `MessageWindowChatMemory.builder().maxMessages(4).build()` and two conversation IDs, such as `student-a:lab-1` and `student-b:lab-1`.

1. Use the `add(id, Message)` overload to add `U1` and `A1` for student A; call `get(id)` and record the count, roles, and order.
2. Use the `add(id, List<Message>)` overload to add `U2`, `A2` to ID A. Verify the history contains four messages in the right order.
3. Add the pair `U3`, `A3`; observe how the window rule trims older messages. Explain why `get` no longer contains the full transcript.
4. Read `get` for student B: it should initially be empty; add a `UserMessage` for B and verify it does not affect A's memory.
5. Try adding a controlled `SystemMessage` in a new conversation and inspect the system message preservation/replacement rule of `MessageWindowChatMemory`.
6. Replace the in-memory repository with a durable repository when an appropriate test environment is available; test restarting and reading back, then test behavior when two requests add messages to the same ID.
7. Connect `ChatClient` via `MessageChatMemoryAdvisor` and compare the result with the manual write flow. Ensure each current turn is written only once.

To keep the lab safe, use synthetic messages, avoid real personal data, and never dump full memory contents into production logs. You can verify counts and roles instead of printing verbatim messages.

### Self-Check Questions

- Why are `add(conversationId, Message)` and `add(conversationId, List<Message>)` not two ways of calling the AI?
- When `get` returns only four messages even though you added ten messages, what should you check?
- If the same conversation turn is written through both a `ChatClient` memory Advisor and manual `add` calls, what bug can occur?
- Why does a durable database not guarantee that `ChatMemory` contains the entire conversation history?
- If two users pass the same `conversationId`, what must the backend design do to isolate their data?
- When moving to Session Memory, what is the difference between recording a conversation event and selecting history to put into a prompt?

## 11. Migrating from ChatMemory to Session Memory

Starting with Spring AI **2.1.0**, the `ChatMemory` API group has been marked deprecated and is scheduled for removal in 3.0.0. Spring AI documentation now recommends **Session Memory** for new implementations: a session stores events in an append-only model, while windows/prompts are built from a *view* of the session. This clarifies the distinction between **recording events** and **selecting context**.

Conceptual mapping:

| Chat Memory API in This Lesson | Session Memory Direction |
| --- | --- |
| `chatMemory.add(id, message)` | Use `SessionService.appendMessage` with a session created or retrieved via `findOrCreate`. |
| `chatMemory.add(id, List<Message>)` | Pass each message/turn sequentially into the session via the appropriate API; verify behavior for your version. |
| `chatMemory.get(id)` | `sessionService.getActiveMessages(id)` if active messages are needed. |
| `chatMemory.clear(id)` | `sessionService.delete(id)` per session deletion policy. |
| `MessageChatMemoryAdvisor` | The `SessionAdvisors` family for `ChatClient`. |
| `MessageWindowChatMemory.maxMessages` | Select a window with a filter such as `EventFilter.lastN` or use compaction in session memory. |

Do not mechanically swap `add` for another call while ignoring ID authorization, retention/deletion policies, concurrent request handling, and a clear definition of “full history” versus “active context”.

## References

- [Spring AI — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): the two `add` overloads, `ChatMemoryRepository`, `MessageWindowChatMemory`, and lifecycle.
- [Spring AI — ChatClient](https://docs.spring.io/spring-ai/reference/api/chatclient.html): using `MessageChatMemoryAdvisor` with a conversation ID.
- [Spring AI — Session Memory](https://docs.spring.io/spring-ai/reference/api/session.html): replacement architecture for new projects.
- [Spring AI — ChatMemory.java (source code)](https://github.com/spring-projects/spring-ai/blob/main/spring-ai-model/src/main/java/org/springframework/ai/chat/memory/ChatMemory.java): `add`, `get`, and `clear` signatures.
- [Spring AI — MessageWindowChatMemory.java (source code)](https://github.com/spring-projects/spring-ai/blob/main/spring-ai-model/src/main/java/org/springframework/ai/chat/memory/MessageWindowChatMemory.java): reading, adding, applying the window, and writing through the repository.
