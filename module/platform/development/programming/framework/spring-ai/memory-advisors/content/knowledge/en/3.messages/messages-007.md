# Storage and Recovery Capabilities for Each Message Type by Repository

## 1. Objectives and Scope

In a Spring AI application, calling `ChatClient` successfully is not enough to build a multi-turn conversation. The application must also **save the right messages**, **restore the exact types and order of messages**, and inject them back into the appropriate prompt. If a repository only keeps final text while losing tool-call requests, media data, or metadata, subsequent responses may lack context even though repository queries still return results.

After this lesson, you will be able to:

- Distinguish `SystemMessage`, `UserMessage`, `AssistantMessage`, and `ToolResponseMessage` along with their specific accompanying data.
- Understand the path of a message through `ChatMemory`, `MessageWindowChatMemory`, and `ChatMemoryRepository`.
- Practice saving and reading messages back, identifying what data is trimmed by the window and what is dropped by the repository.
- Compare tool-message storage capabilities across InMemory, JDBC, Cassandra, MongoDB, Redis, and Neo4j.
- Design *round-trip* verification tests when switching backends and avoid data leakage across `conversationId`s.

**Version note:** The examples below illustrate the `ChatMemory` model in Spring AI 1.1.x/2.0.x and can still be used to understand the legacy API in 2.1.0. Starting in **Spring AI 2.1.0**, `ChatMemory`, `ChatMemoryRepository`, and `MessageChatMemoryAdvisor` are marked *deprecated* in favor of **Session Memory**, slated for removal in 3.0.0. Statements regarding backend support are cross-checked against Spring AI 2.1.0 documentation; your application's specific dependency version must be confirmed separately.

## 2. What Does a "Message" Consist Of?

In Spring AI, `Message` provides `getMessageType()`, `getText()`, and `getMetadata()`. Content is differentiated by **role** (`MessageType`), while multimodal or tool-calling messages may contain data components beyond a text string.

| Message Type | Origin / Responsibility | What Must Be Preserved on Recovery |
| --- | --- | --- |
| `SystemMessage` (`SYSTEM`) | Rules and guiding context created by the application | Exact role, active instructions; never mix into user content. |
| `UserMessage` (`USER`) | Questions or requests from the user | Text, metadata, and media references/payloads if present. |
| `AssistantMessage` (`ASSISTANT`) | Model's response | Text, metadata, and tool-call list if the model requested tools. A message still carries role `ASSISTANT` even when containing tool calls. |
| `ToolResponseMessage` (`TOOL`) | Results returned after the application executes tools | Link between tool call and tool response, tool name, result content, order within the turn. |

Example of a tool-using turn:

```text
SYSTEM     You help look up order statuses.
USER       Where is order #A102?
ASSISTANT  [tool call: getOrderStatus("A102"), id=call-01]
TOOL       [call-01 -> "In transit, expected tomorrow"]
ASSISTANT  Order #A102 is currently in transit ...
```

If recovery omits `TOOL` or loses `call-01`, the model no longer has the complete action sequence. Conversely, if the application only wants to store questions and final answers to continue general chat, tool transcripts might not be needed. This is a design decision, and cannot be inferred merely from having "memory enabled."

### Do Not Equate Text with the Entire Message

- **Metadata:** May contain timestamps, business tags, or provider information. Not every repository preserves all keys/values across serialization.
- **Media:** A `UserMessage` can attach images, audio, or documents. Successfully reading back `getText()` does not prove media was persisted, nor that media links remain accessible.
- **Tool calls and message parts:** In newer APIs, a message also has a list of `MessagePart`s such as `TextPart`, `ToolCallPart`, `ToolResultPart`, and `MediaPart`. When testing, verify structured data, part order, and call relationships.
- **Role:** Never convert every message into `new UserMessage(message.getText())` during recovery: doing so erases the distinction between system instructions, tool results, and assistant utterances.

## 3. Save and Recovery Flow of `ChatMemory`

```mermaid
flowchart TD
  A["New Message + conversationId"] --> B["ChatMemory.add(id, messages)"]
  B --> C["ChatMemoryRepository.findByConversationId(id)"]
  C --> D["MessageWindowChatMemory applies windowing"]
  D --> E["ChatMemoryRepository.saveAll(id, updated list)"]
  E --> F["Store: RAM / SQL / NoSQL / Redis / Neo4j"]
  F --> G["ChatMemory.get(id)"]
  G --> H["Restored list of Messages"]
  H --> I["MessageChatMemoryAdvisor -> ChatClient / ChatModel"]
```

Responsibilities differ across layers:

1. **`ChatMemory` is the context policy.** `MessageWindowChatMemory` decides how many messages to keep and which types are evicted from the window.
2. **`ChatMemoryRepository` is the storage layer.** The backend decides serialization, durability, retrieval order, and which message types can actually be persisted.
3. **Advisors decide which messages are sent to memory.** A repository supporting tool messages still will not persist them if the advisor never sees them.

Core operations:

```java
chatMemory.add(conversationId, message);           // single message
chatMemory.add(conversationId, listOfMessages);    // multiple messages
List<Message> context = chatMemory.get(conversationId);
chatMemory.clear(conversationId);

List<Message> raw = repository.findByConversationId(conversationId);
repository.saveAll(conversationId, raw);           // overwrites the entire snapshot
repository.deleteByConversationId(conversationId);
```

**Note:** `ChatMemoryRepository.saveAll(id, messages)` has save/replace semantics for the entire active list of a conversation, not an `INSERT` command appending one new message. When calling `MessageWindowChatMemory.add`, Spring AI typically reads the current list, computes the window, and invokes `saveAll` with the processed result. Calling `repository.saveAll` directly to append a message by passing only the new message will wipe out earlier messages.

### `MessageWindowChatMemory` and the System Message Exception

With `maxMessages(6)`, suppose one system message and three turns (each with one user and one assistant message) are saved—7 messages total. When trimming the window, Spring AI preserves `SystemMessage` and prioritizes evicting **entire old turns** so the remaining history starts at a `UserMessage`. As a result, fewer than 6 messages may remain; do not interpret 6 messages as 6 turns or 6 Q&A pairs.

If a new `SystemMessage` differing from the previous one is added, `MessageWindowChatMemory` evicts earlier system messages to adopt the new instruction. System messages are protected from regular window eviction; they do not become permanent historical system-prompt records.

In applications using `ChatClient.defaultSystem(...)`, system instructions are normally constructed into the prompt at the client layer. Do not automatically conclude every system prompt is written into `ChatMemory` by the advisor; to verify this, inspect `chatMemory.get(id)` directly.

## 4. Hands-On: Saving and Reading Back with Exact Roles

The plain Java example below uses `InMemoryChatMemoryRepository` and requires no API keys or model calls. Use the Spring AI dependency branch providing the `ChatMemory` classes shown in this lesson.

```java
import java.util.List;

import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.SystemMessage;
import org.springframework.ai.chat.messages.UserMessage;

public class MessageRestoreDemo {

    public static void main(String[] args) {
        ChatMemoryRepository repository = new InMemoryChatMemoryRepository();
        ChatMemory memory = MessageWindowChatMemory.builder()
                .chatMemoryRepository(repository)
                .maxMessages(6)
                .build();

        String conversationId = "user-01:course-07";
        String anotherConversation = "user-02:course-07";

        memory.add(conversationId, List.of(
                new SystemMessage("Explain Java in English."),
                new UserMessage("I am learning Spring AI."),
                new AssistantMessage("I will use Spring AI examples.")
        ));

        // Restore preserving exact order and exact roles.
        printMemory("First run", memory.get(conversationId));

        memory.add(conversationId, List.of(
                new UserMessage("What is ChatMemory used for?"),
                new AssistantMessage("It manages conversational context.")
        ));

        // Add a third turn to exceed the 6-message limit.
        memory.add(conversationId, List.of(
                new UserMessage("What about the repository?"),
                new AssistantMessage("The repository stores and reads messages.")
        ));
        printMemory("After window trimming", memory.get(conversationId));

        System.out.println("Messages in repository: "
                + repository.findByConversationId(conversationId).size());
        System.out.println("Other conversation initially empty: "
                + memory.get(anotherConversation).isEmpty());

        memory.clear(conversationId);
        System.out.println("After clear: " + memory.get(conversationId).size());
    }

    private static void printMemory(String label, List<Message> messages) {
        System.out.println("=== " + label + " ===");
        for (Message message : messages) {
            System.out.println(message.getMessageType()
                    + " | " + message.getText());
        }
    }
}
```

Observations to check:

1. After the first save, the restored list follows `SYSTEM -> USER -> ASSISTANT` order, with matching content and roles.
2. After the third turn, the system message and recent turns remain; the oldest `USER/ASSISTANT` pair is evicted together.
3. `repository.findByConversationId(id)` reflects the currently stored window snapshot, not necessarily every sentence the user ever spoke.
4. The unwritten `anotherConversation` is empty. After `clear(id)`, that conversation becomes empty as well.
5. When recreating `InMemoryChatMemoryRepository` or restarting the process, old data is gone.

Test the **snapshot replacement** semantics directly on a dedicated ID separate from IDs managed by `ChatMemory`:

```java
String demoId = "replace-only";
repository.saveAll(demoId, List.of(
        new UserMessage("Message A"),
        new AssistantMessage("Response A")
));

repository.saveAll(demoId, List.of(
        new UserMessage("Message B")
));

// Only one USER message remains: "Message B".
List<Message> now = repository.findByConversationId(demoId);
```

**Do not use `saveAll` to manually build per-message memory** unless you fully handle existing history, ordering, turn boundaries, and concurrent write races. Read–modify–write flows also require coordination when multiple requests update the same `conversationId`.

## 5. Comparison Matrix by Repository

**Save and readback** capability must be evaluated per *message type*, not just by database name. The table below describes documented support in Spring AI 2.0/2.1 for built-in `ChatMemoryRepository` implementations:

| Repository | Text `SYSTEM`, `USER`, `ASSISTANT` | Tool calls in `ASSISTANT` and `TOOL` | Recovery Notes |
| --- | --- | --- | --- |
| `InMemoryChatMemoryRepository` | Yes | **Yes** | Keeps objects in RAM, lost on restart; useful as a baseline. |
| `JdbcChatMemoryRepository` | Yes | **No** | Assistant messages containing tool calls and `ToolResponseMessage` are **silently filtered on write**. Ordered via `sequence_id`, creation timestamp via `CONVERSATION_TS` metadata. |
| `CassandraChatMemoryRepository` | Yes | **No** | Tool messages are silently filtered; time-ordered retrieval, configurable TTL. |
| `MongoChatMemoryRepository` | Yes | **No** | Tool messages are silently filtered; time-ordered data, supports TTL. |
| `RedisChatMemoryRepository` | Yes | **Yes** | Uses Redis Stack with RedisJSON and Query Engine; supports TTL and extended lookups by type/content/metadata. |
| `Neo4jChatMemoryRepository` | Yes | **Yes** | Stored as nodes/relationships; data model includes nodes for tool calls, tool responses, metadata, and media. |

**Interpreting the table:** "Yes" for tool messages reflects documented ability to model and store those message classes—it **does not guarantee** that every auxiliary field, media form, or provider-specific datum round-trips intact. For any backend, run dedicated tests with your application's real payloads. "No" means data loss must be treated as **possible without an exception**, which is especially dangerous if you only verify request success counts.

Notes to keep in mind:

- **JDBC:** If building a chronological history UI, `JdbcChatMemoryRepository.CONVERSATION_TS` is metadata of type `Instant`. The `sequence_id` column preserves message ordering per conversation. When upgrading schemas from older versions, verify migrations.
- **Cassandra:** Features time-series storage and TTL, but does not automatically turn `ChatMemory.get()` into a full history query. Design separately for auditing or full-text search requirements.
- **MongoDB:** Documents support TTL configuration in seconds; consider the possibility of individual messages expiring and long conversations restoring partially.
- **Redis:** Requires proper persistence configuration and TTL settings to survive restarts. `findByType` or `findByMetadata` are Redis-specific extended APIs, not standard `ChatMemoryRepository` methods.
- **Neo4j:** Capable of modeling relationships among messages and tool/media parts; changing serializers or labels requires verifying backward compatibility with previously written data.
- **Multimodal data:** Do not equate "backend supports `UserMessage`" with guaranteeing every image/audio file recovers byte-for-byte. Store large objects in dedicated media storage, enforce access control, and keep safe references where business rules allow.

### How Does a Repository Differ from `VectorStoreChatMemoryAdvisor`?

`VectorStoreChatMemoryAdvisor` uses a vector store to search for conversation segments relevant by **semantics**. It is not a drop-in replacement for `ChatMemoryRepository` guaranteed to restore every message type and exact order. Use memory/repositories or Session Memory to preserve conversation structure; a vector store supplements recall for details beyond the active window.

For example, when a user asks "Which response style did I prefer last time?", a vector store can locate relevant utterances from months earlier. However, a vector search result cannot automatically reconstruct the `ASSISTANT(tool call) -> TOOL -> ASSISTANT` sequence needed to replay a tool-calling turn.

## 6. Why Can a Repository Supporting Tool Messages Still Fail to Save Them?

`MessageChatMemoryAdvisor` sits in `ChatClient`'s advisor chain. In Spring AI 2.0/2.1, the memory advisor's default order sits **outside** the tool loop (`ToolCallingAdvisor`): it only observes the initial user question and the final assistant answer after the entire tool loop finishes. Consequently, memory saves the final Q&A pair without seeing intermediate `ToolResponseMessage`s—even when the backend is Redis or Neo4j.

```mermaid
flowchart LR
  A["USER: ask order status"] --> B["Memory advisor (default)"]
  B --> C["Tool loop"]
  C --> D["ASSISTANT calls tool"]
  D --> E["TOOL returns data"]
  E --> F["ASSISTANT final answer"]
  F --> B
  B --> G["Only USER + final ASSISTANT saved"]
```

If an application on the 2.0.x branch needs to save the full tool transcript to `ChatMemoryRepository`, the memory advisor can be configured **inside** the loop, with an order greater than `ToolCallingAdvisor.DEFAULT_ORDER` and a backend that truly supports tool messages. Illustrative placement example:

```java
// Example for the Spring AI 2.0.x branch with a backend supporting tool messages.
var memoryAdvisor = MessageChatMemoryAdvisor.builder(chatMemory)
        .order(BaseAdvisor.HIGHEST_PRECEDENCE + 400)
        .build();

ChatClient client = ChatClient.builder(chatModel)
        .defaultAdvisors(memoryAdvisor)
        .build();

String result = client.prompt()
        .user("Where is order A102?")
        .advisors(a -> a.param(ChatMemory.CONVERSATION_ID, conversationId))
        .call()
        .content();
```

With `ChatClient`'s auto-registered `ToolCallingAdvisor`, Spring AI 2.0 includes mechanisms to avoid duplicating internal history when a memory advisor sits inside the loop. If constructing `ToolCallingAdvisor` manually, review `disableInternalConversationHistory()` in the documentation. Do not apply this example directly to the 1.x branch because its tool-loop mechanism differs.

For new projects on Spring AI 2.1.0+, prefer **Session Memory**: it manages per-session event logs, can persist complete tool transcripts via a JDBC session repository, and builds dedicated context windows over that data. This is the better choice when full tool-workflow recovery is required.

## 7. Round-Trip Verification Procedure When Switching Repositories

To answer "which message types can be saved?" with evidence, run the same test dataset on every backend under consideration:

| Test Case | Written Data | Expectation After Readback |
| --- | --- | --- |
| Roles | One `SystemMessage`, one `UserMessage`, one `AssistantMessage` | Exact roles, text, and order preserved; check system policy when passing through windowing. |
| Tool transcript | Assistant with tool call, matching `ToolResponseMessage`, final assistant | Tool call ID, tool name, arguments/results, and order stay consistent; on legacy JDBC/Cassandra/Mongo, document silent filtering. |
| Metadata | Messages with business metadata and varied data types | Verify keys, values, and data types are reconstructed. |
| Media | User message containing image/audio references or payloads | Content and references remain valid after readback; never assume text alone suffices. |
| Window | Exceeding `maxMessages`, multiple turns and system message | Keeps system message; does not start on an orphaned assistant/tool after turn trimming. |
| Isolation & deletion | Two independent conversation IDs, delete one ID | No cross-contamination between IDs; only deleted ID disappears. |
| Durability | Write data, shut down and restart app/store | Only persistence-configured backends retain data; verify lifetime per TTL. |

Tests must run at **two points**:

1. Call `repository.saveAll(id, messages)` directly followed by `findByConversationId(id)` to observe the backend's serialization limits independently of advisors.
2. Send requests via `ChatClient` with `MessageChatMemoryAdvisor` and inspect `chatMemory.get(id)` to observe what the advisor and window actually persist.

If step 1 saves a `ToolResponseMessage` but step 2 lacks it, the cause is likely **advisor ordering**. If step 1 fails to restore it too, the limitation lies in **repository capability** or serialization rules. If a message previously existed but disappeared after a new turn, inspect **window/TTL** before concluding the store lost data.

When checking complex messages, compare meaningful attributes (`messageType`, text, metadata, tool calls, media, order) rather than raw JSON strings or `toString()`. Auto-generated metadata like timestamps can vary by backend; decide up front which fields must remain identical and which can be normalized.

## 8. Implementation Choices: Privacy, Cost, and Consistency

**Per-conversation authorization:** `conversationId` is a query key, not an access credential. Generate or verify IDs against the user/tenant on the server side. When deleting, reading, or listing conversations, operate only on conversations the caller is authorized to access.

**Sensitive data:** Metadata, media, and tool results can contain tokens, PII, or business secrets. Filter data before writing, restrict read permissions, encrypt as required, enforce retention/TTL, and implement deletion workflows covering backups when policy demands. Do not log full transcripts in production by default.

**Cost:** Durable stores increase I/O and storage costs; resending too many messages to the model also raises tokens/latency. `maxMessages` counts messages, not token budgets. Tool calls, media, and metadata can make actual costs diverge widely from message count.

**Consistency:** `ChatMemory.add`'s read–modify–write pattern risks losing turns when two requests update one conversation concurrently. For systems with parallel requests, serialize per conversation, use transactional locks, or apply conflict-controlled writes suited to your backend. Test retries, timeouts, and duplicate writes as well.

**Memory differs from full history:** `MessageWindowChatMemory` intentionally evicts older turns; `ChatMemoryRepository` serves active context. If the application needs complete history for business recovery, incident investigation, or auditing, design a dedicated event/chat history store or use an appropriate Session Memory mechanism. Avoid using `ChatMemory.get(id)` as proof that every conversation event was retained.

## 9. Hands-On Criteria to Meet

An implementation meets requirements when you can demonstrate with readback data that: (1) every message retains its exact role; (2) per-conversation ordering never changes; (3) the system distinguishes data evicted by windowing from data unsupported by the repository; (4) tool messages are only expected with compatible backends and advisor placement; (5) distinct conversations never see each other's data; and (6) restarts, TTLs, `clear`, and concurrent writes behave predictably.

**Extension exercise:** Run the same dataset from Section 7 to compare InMemory and a durable backend, creating a result table of *writable / readable / lost fields / lost on restart*. Then add a tool-calling turn and explain why results can change when changing advisor order.

## References

- [Spring AI — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): memory window, conversation ID, repositories, and tool-message limitations.
- [Spring AI — Chat Model API](https://docs.spring.io/spring-ai/reference/api/chatmodel.html): `Message`, `MessageType`, metadata, media, and message parts.
- [Spring AI — Tool Calling: Memory and the Tool Loop](https://docs.spring.io/spring-ai/reference/api/tools.html#_memory_and_the_tool_loop): advisors inside/outside the loop, repository compatibility.
- [Spring AI — Session Memory](https://docs.spring.io/spring-ai/reference/api/session.html): session architecture and the path replacing `ChatMemory` from Spring AI 2.1.0.
