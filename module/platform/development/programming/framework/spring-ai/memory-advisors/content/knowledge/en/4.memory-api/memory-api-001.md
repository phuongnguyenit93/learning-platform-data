# ChatMemory Contract and Responsibility for Managing Retained Messages

## 1. What Problem Does ChatMemory Solve?

In a Spring AI application, a model call does not automatically carry messages from previous calls. If a learner says “I am using Java 17” and then asks “Give me an example for my version”, the application must **select, store, and re-provide** the appropriate information so the model understands what “my version” means.

`ChatMemory` is the programming contract for managing **the portion of conversation messages retained as context for subsequent interactions**. It belongs to the **SPRING_AI_MEMORY_ADVISORS** module, where we learn how to combine `ChatMemory`, `ChatMemoryRepository`, and Advisors with `ChatClient`; control the context window, store and retrieve messages, integrate semantic memory with a Vector Store, while considering privacy, cost, and consistency.

This topic in the **Memory API** chapter focuses on the **contract** of `ChatMemory` and its responsibility for retained messages. Other mechanisms such as repositories, Advisors, and Vector Stores are explained to clarify responsibility boundaries, not to replace the core focus of this lesson.

### Objectives

After this lesson, you will be able to:

1. Read and use the three primary operations of `ChatMemory`: `add`, `get`, and `clear`.
2. Explain accurately what “retained messages” means and why `get` does not mean retrieving the **entire** history.
3. Distinguish the **memory policy** from the **storage mechanism** of `ChatMemoryRepository` and **how context is injected into the prompt** by an Advisor.
4. Use `MessageWindowChatMemory` to observe messages being added, evicted from the window, and cleared.
5. Design applications safely when handling multiple users, multiple conversations, or concurrent requests.
6. Identify when a separate history store, Session Memory, or Vector Store retrieval is needed.

## 2. The ChatMemory Contract: Three Core Operations

In Spring AI versions that use the Chat Memory API, the core contract can be represented by the following method signatures (omitting version-specific details):

```java
public interface ChatMemory {

    void add(String conversationId, List<Message> messages);

    List<Message> get(String conversationId);

    void clear(String conversationId);
}
```

`Message` is the message type in Spring AI, including types such as `UserMessage`, `AssistantMessage`, and `SystemMessage`. `conversationId` identifies the **conversation** being operated on. This ID is an application-managed string, **not** a turn sequence number, and it does not prove ownership by itself.

| Method | Caller Intent | Expected Outcome |
| --- | --- | --- |
| `add(id, messages)` | Add one or more messages to the memory of conversation `id`. | Memory applies the implementation's **retention policy** before or during storage; there is no guarantee that all older messages remain forever. |
| `get(id)` | Retrieve the messages **currently managed and retained** for `id`. | Returns the retained context at the time of reading, **not by default** a complete historical record. |
| `clear(id)` | Delete the memory of conversation `id` from that memory's store. | Subsequent `get` calls will no longer return the deleted messages in this memory; this does not mean deleting every copy in history, logs, or Vector Stores. |

### 2.1. `add` Appends Messages to Memory, Not a Promise of Permanent Storage

Example:

```java
memory.add(conversationId, List.of(
        new UserMessage("I am learning Java 17."),
        new AssistantMessage("I will use examples compatible with Java 17.")
));
```

Calling `add` typically makes the two new messages part of the memory for `conversationId`. However, if the implementation maintains a window of at most N messages, adding new data may cause older messages to be evicted. For another implementation, the retention rule might be time-to-live (TTL), summarization, message-type filtering, or a custom application strategy.

**The contract does not mean an “append-only audit log”.** If the product requires proving an exact sentence was said in the past, you must design a history store with appropriate write and retention rules.

### 2.2. `get` Reads Retained Context, Does Not Trigger an LLM Call

```java
List<Message> retained = memory.get(conversationId);
```

`get` operates on memory; it **does not** send a prompt to the model and does not automatically add a new user message. The returned list can be empty if the conversation is new, was cleared via `clear`, has not yet been written, or if an in-memory repository was restarted. Applications typically pass this result to an Advisor to inject it into the prompt.

When testing, **inspect the messages** with `get` to verify storage state instead of guessing from the model's answer alone. The model might answer correctly by chance even without memory, or answer incorrectly even when the information is present in context.

A returned `List<Message>` should be treated as a **logical snapshot of memory at read time**. Do not mutate the list directly expecting the repository to update automatically; when you want to change retained content, use intentional APIs or design an appropriate business mechanism.

### 2.3. `clear` Resets the Memory of a Conversation

```java
memory.clear(conversationId);
List<Message> afterClear = memory.get(conversationId);
System.out.println(afterClear.isEmpty());
```

In a simple example, the snippet above prints `true`. That only proves the memory being read **no longer contains old messages** for this ID. If the application also saves records in a history database, stores embeddings in a Vector Store, or writes data to logs, `clear` **does not automatically delete** those locations.

Do not call `clear` arbitrarily during normal Q&A turns: if you clear right after turn one, turn two will have no prior context. Only call it when the user starts a new conversation, requests memory deletion, or a product policy decides to end/reset the context.

### 2.4. What the Contract Does Not Promise

From these three methods alone, we **cannot infer** that:

- Every message that ever arrived at the application is saved.
- Data survives after the process shuts down.
- Concurrent `add` calls from multiple threads on the same ID are handled atomically and in order.
- Context is token-bounded or guaranteed to fit within the model's context window.
- Information is automatically authorized per user/tenant.
- A `get` call always returns the same result under concurrent writes/deletes.
- `Message` instances from every tool-calling round are present; this depends on how the Advisor and version handle them.

These properties must be designed and verified against the **implementation, repository, Advisor, and business application**.

## 3. Responsibility Boundaries Across Components

`ChatMemory` sits between the context policy and the storage layer; it does not call the LLM directly. The following diagram illustrates a common flow:

```mermaid
flowchart TD
    USER["User sends a question"] --> CLIENT["ChatClient"]
    CLIENT --> ADV["MessageChatMemoryAdvisor"]
    ADV -->|"get(conversationId)"| MEMORY["ChatMemory"]
    MEMORY <-->|"read / write retained messages"| REPO[("ChatMemoryRepository")]
    MEMORY -->|"selected messages"| ADV
    ADV --> PROMPT["Prompt with recent history"]
    PROMPT --> MODEL["ChatModel / LLM"]
    MODEL --> ADV
    ADV -->|"add(conversationId, ...)"| MEMORY
    ADV --> CLIENT
    CLIENT --> USER

    USER -. "business event" .-> HISTORY[("Separate chat history store (if needed)")]
```

| Component | Responsibility | Should Not Be Assigned |
| --- | --- | --- |
| `ChatMemory` | Provides the `add/get/clear` API and applies the policy for managing retained messages. | Calling the model, authenticating users, or managing a full business audit log. |
| `MessageWindowChatMemory` | A `ChatMemory` implementation that keeps a window of recent messages. | Guaranteeing permanent retention or a strict token limit. |
| `ChatMemoryRepository` | Saves, reads, and deletes message state requested by memory. | Deciding that all historical messages must persist forever. |
| `MessageChatMemoryAdvisor` | Connects `ChatClient` with memory before/after calls to inject context into the prompt and save supported interactions. | Acting as an authorization mechanism or a complete audit log. |
| `ChatClient` / `ChatModel` | Builds requests and invokes the model. | Remembering across requests on its own without a memory/session mechanism. |
| Business chat history store | Records events accurately per product rules, supporting search, history export, and auditing. | Deciding whether the entire history should be sent in the prompt. |

A distinction that is especially easy to confuse:

> **Having persistence does not mean having complete history.** A `JdbcChatMemoryRepository` can durably store **the currently retained message state** across restarts, yet `MessageWindowChatMemory` can still evict older messages when the limit is exceeded.

Therefore, if you need to “review all 500 turns”, do not rely on `chatMemory.get(id)` as a guarantee of complete data. For that requirement, the application needs a separate history store, or you should evaluate a Session Memory architecture against the product's retention and export criteria.

## 4. What Does “Retained Messages” Mean?

Suppose a conversation has the following messages:

| Message | Summary Content |
| --- | --- |
| U1 | User: “I use Java 17.” |
| A1 | Assistant responds about Java 17. |
| U2 | User asks about Spring Boot. |
| A2 | Assistant responds about Spring Boot. |
| U3 | User asks about `ChatClient`. |
| A3 | Assistant explains `ChatClient`. |

With a window keeping only the **4 most recent messages**, after adding all 6 messages, memory typically retains **U2, A2, U3, A3** (assuming all are regular user/assistant pairs, with no system/tool messages, and the implementation applies the window as described).

“U1 was once sent to the model” is a fact about **activity history**, whereas “U1 is still in memory” can be **false**. If the user later asks “Which Java version am I using?”, `get` no longer provides U1 for the Advisor to pass to the model.

### 4.1. Message Window and Context Window Are Different

The two types of windows have different meanings:

- **Message window** (`maxMessages`): a **count of messages** retained by the memory implementation.
- **Model context window**: the **token** limit per inference call. The prompt also contains system instructions, the current question, RAG data, tool results, and the tokens reserved for output.

For example, a single message containing a long code snippet can consume thousands of tokens; 10 such messages can still be too large. Merely increasing or decreasing `maxMessages` does not give you an accurate token budget.

### 4.2. SystemMessage and Turn Boundaries

`MessageWindowChatMemory` has specific rules for `SystemMessage` and window-based selection/eviction; in some Spring AI versions, system messages are prioritized and truncation follows turn boundaries. Therefore, **do not write tests assuming that every scenario must contain exactly N messages when configuring `maxMessages(N)`**.

When designing:

1. Identify your exact Spring AI version and concrete implementation.
2. Inspect which message types `get(id)` returns after each `add`.
3. Avoid repeatedly writing system instructions containing secrets into memory.
4. Calculate actual tokens before calling the model if you must guarantee staying within limits.

## 5. Hands-On Practice with the add/get/clear Contract

The example below uses the Spring AI API family featuring `ChatMemory` and `MessageWindowChatMemory`. Newer versions may prefer Session Memory; compatibility notes are covered in section 11.

### 5.1. Creating In-Memory Storage and Repository

We choose `InMemoryChatMemoryRepository` to experiment without a database:

```java
import java.util.List;
import java.util.UUID;

import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.memory.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.UserMessage;

public class ChatMemoryContractDemo {

    public static void main(String[] args) {
        ChatMemory memory = MessageWindowChatMemory.builder()
                .chatMemoryRepository(new InMemoryChatMemoryRepository())
                .maxMessages(4)
                .build();

        String conversationId = "lesson-" + UUID.randomUUID();

        // Turn 1: two messages
        memory.add(conversationId, List.of(
                new UserMessage("I am learning Java 17."),
                new AssistantMessage("I will use Java 17 examples.")
        ));
        printMemory(memory, conversationId, "After turn 1");

        // Turn 2: add two more messages
        memory.add(conversationId, List.of(
                new UserMessage("Explain what ChatClient is."),
                new AssistantMessage("ChatClient helps build model calls.")
        ));
        printMemory(memory, conversationId, "After turn 2");

        // Turn 3: exceeds maxMessages(4) limit
        memory.add(conversationId, List.of(
                new UserMessage("What methods does ChatMemory have?"),
                new AssistantMessage("It has add, get, and clear.")
        ));
        printMemory(memory, conversationId, "After turn 3");

        // Clear memory for this conversation
        memory.clear(conversationId);
        System.out.println("Empty after clear: "
                + memory.get(conversationId).isEmpty());
    }

    private static void printMemory(
            ChatMemory memory, String conversationId, String label) {

        List<Message> retained = memory.get(conversationId);
        System.out.printf("%s (%d messages):%n", label, retained.size());
        for (Message message : retained) {
            System.out.printf("  %s: %s%n",
                    message.getMessageType(), message.getText());
        }
    }
}
```

This example **does not call an LLM** and requires no API key. We directly add message objects to separate the behavior of the memory contract from the model's response quality.

### 5.2. Analyzing Expected Results

In a scenario with only three user/assistant pairs and a limit of four messages:

| Point in Time | Data Remaining in Memory | Meaning |
| --- | --- | --- |
| After turn 1 | U1, A1 | Has not exceeded the limit. |
| After turn 2 | U1, A1, U2, A2 | Exactly four messages. |
| After turn 3 | U2, A2, U3, A3 | The oldest pair is no longer in the window. |
| After `clear` | Empty | The conversation no longer has messages in this memory. |

When run on a version with turn-based truncation rules, the example still illustrates the core behavior: **memory is allowed to drop older messages to maintain the context window**. For `SystemMessage` or tool messages, observe the actual output directly and read the corresponding implementation policy.

### 5.3. `get` Must Not Be Used to Mutate Memory

The following snippet is easy to misunderstand:

```java
List<Message> messages = memory.get(conversationId);
messages.clear(); // Not the way to clear a conversation's memory!
```

Whether the `List` allows modification or not, mutating the collection returned by `get` **is not a contract call** to update the repository. To clear memory, use `memory.clear(conversationId)`. To write messages, use `memory.add(conversationId, messages)` according to the implementation's rules.

Do not directly mutate returned message objects/lists in application code and expect the repository to reflect those changes.

## 6. From Raw ChatMemory to ChatClient + Advisor

In a real application, users send messages to `ChatClient` rather than calling `ChatMemory.add` manually on every request. The Advisor handles the integration:

1. Receives the request's `conversationId`.
2. Calls `chatMemory.get(conversationId)` to fetch retained messages.
3. Injects the appropriate messages into the prompt.
4. After receiving the response, updates memory according to the Advisor's rules.

### 6.1. Sample Configuration with Spring Boot

The following example assumes the project already has a `ChatModel` provided by the model provider's starter:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ChatMemoryConfiguration {

    @Bean
    ChatMemory chatMemory() {
        return MessageWindowChatMemory.builder()
                .chatMemoryRepository(new InMemoryChatMemoryRepository())
                .maxMessages(20)
                .build();
    }

    @Bean
    ChatClient chatClient(ChatModel model, ChatMemory memory) {
        return ChatClient.builder(model)
                .defaultAdvisors(
                        MessageChatMemoryAdvisor.builder(memory).build()
                )
                .build();
    }
}
```

### 6.2. Passing the Conversation ID on Each Call

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.memory.ChatMemory;

public class LearningAssistant {

    private final ChatClient chatClient;

    public LearningAssistant(ChatClient chatClient) {
        this.chatClient = chatClient;
    }

    public String ask(String authorizedConversationId, String question) {
        return chatClient.prompt()
                .user(question)
                .advisors(a -> a.param(
                        ChatMemory.CONVERSATION_ID,
                        authorizedConversationId))
                .call()
                .content();
    }
}
```

`ChatMemory.CONVERSATION_ID` is the key in the **Advisor context**. `authorizedConversationId` is a value already authorized by the business layer. Each request must pass the ID explicitly; do not assume reusing the same `ChatClient` creates safe shared state.

Two-turn example:

```java
String id = "conversation-" + java.util.UUID.randomUUID();

String first = assistant.ask(id, "I am learning Java 17.");
String second = assistant.ask(id, "Which Java version am I learning?");

System.out.println(first);
System.out.println(second);
```

The model **can** answer “Java 17” in turn two thanks to the context injected by the Advisor. To verify whether memory actually recorded the messages, call `chatMemory.get(id)` and inspect the stored data.

**Avoid duplicate writes:** when using `MessageChatMemoryAdvisor` to manage messages automatically, do not also call `memory.add` with the user/assistant messages for that same turn in your service unless you intentionally design and control the writes. Two write paths can create duplicates, exceed the window prematurely, or corrupt ordering.

### 6.3. Swapping the Repository Does Not Change the Contract's Goal

If you want memory to survive restarts, you can replace the in-memory repository with `JdbcChatMemoryRepository` or another durable option supported in your version. The rest of the application still interacts with `ChatMemory` via `add/get/clear`; Spring AI handles the underlying repository operations.

However:

- A durable repository only stores **the state that memory chooses to retain**.
- `maxMessages(20)` still allows older messages to be evicted.
- Storing data in a database does not provide automatic authorization.
- Switching repositories does not automatically migrate messages already stored in the old repository.

## 7. The Contract Is Not a Full History Log

A product typically has **two independent needs**:

1. **Context for answering:** keep enough information so the current question makes sense, while limiting cost and tokens.
2. **History for lookup:** record the exact events that occurred, with ordering, timestamps, ownership, searchability, and retention rules.

If you need full history storage, design an independent business data store or choose an appropriate session mechanism. Example `conversation_message` table:

| Field | Purpose |
| --- | --- |
| `message_id` | Identifies a record and prevents duplicate writes on retry. |
| `tenant_id`, `user_id` | Authorizes the owner. |
| `conversation_id` | Groups messages into the right conversation. |
| `sequence_number` | Preserves a stable order across messages. |
| `role`, `content` | Message role and content. |
| `created_at`, `status` | Timestamp and processing status. |

In an HTTP service, you can write the new message to the history store, call the model, and then write the response. However, when timeouts, retries, or incomplete streaming occur, the application must persist status and deduplicate to avoid missing or out-of-order history. Writes to the business store and `ChatMemoryRepository` **are not in a single transaction by default**.

For example, a user might ask to “Export all messages from last month.” In that case, query the **history** store rather than relying on `get` from the memory window. If a specific past snippet needs to be included in the prompt, the application selects the relevant portion and sends it to the model, still subject to context window limits.

## 8. Retention Policies: Choices and Trade-offs

| Strategy | When Appropriate | Trade-offs to Note |
| --- | --- | --- |
| Keep N recent messages | Short conversations, supporting follow-up questions | Older information may be evicted; N does not map directly to tokens. |
| Keep until TTL expires | Temporary support sessions, minimizing retention | Expiration can drop context that is still needed. |
| Summarize older turns | Long conversations, reducing token usage | Summaries may omit details and are not verbatim evidence. |
| Store full history separately | History export, exact lookup, auditing | Increases storage volume; requires authorization and data policies. |
| Semantic retrieval with Vector Store | Finding past preferences or events by meaning | Risk of retrieving wrong, outdated, or missing relevant content. |

**Vector Store does not change the `ChatMemory` contract.** It is a component that retrieves relevant information using embeddings. In Spring AI, Advisors such as `VectorStoreChatMemoryAdvisor` can support semantic memory; however, you must ensure user/tenant filtering, fact freshness, deletion rights, and protection against untrusted retrieved content.

A scenario:

- Day 1: “I am using Java 17.”
- Day 10: “I switched to Java 21.”
- Day 20: “Write an example for the Java version I am using.”

If the system only fetches a chunk with high similarity, it might pick the outdated Java 17 chunk. A long-term memory policy should include **timestamps**, rules for superseding old values, and data provenance; `add/get/clear` alone does not solve this business conflict problem.

## 9. Privacy, Identity, and Deployment Safety

### 9.1. Conversation ID Is Not an Authentication Mechanism

A dangerous example is sharing `conversationId = "default"` across all requests. Turns from multiple users could then access the same memory. A hard-to-guess UUID reduces the chance of guessing an ID, but **does not replace** access control checks.

Required practices:

- Generate and manage conversation IDs on the server side.
- Map `conversationId` to `userId`/`tenantId`.
- Check read, write, and delete permissions before `get/add/clear` or before requests using an Advisor.
- Filter accurately by tenant/user during Vector Store retrieval.
- Control sensitive data across memory, history, traces, logs, and backups.

### 9.2. `clear` and Data Deletion Requests

A user request to “Forget this conversation” may carry a broader business meaning than calling `memory.clear(id)`. Determine whether you must delete **chat memory**, **chat history**, **vector embeddings**, **caches**, **logs**, or backups under the applicable policy. Deletion design must prevent subsequent retrievals from accidentally re-injecting facts the user asked to remove back into the prompt.

### 9.3. Concurrent Writes and Lost Updates

Suppose two requests A and B share the same `conversationId`, both read the old state, and both write new messages. Depending on the implementation and repository, the update may follow a read–modify–save cycle, leading to unexpected ordering or lost data from one request.

Do not treat the three methods of `ChatMemory` as a guarantee of **thread-safety and transactionality** in every situation. For applications with concurrent requests on the same conversation, consider serializing work per conversation, repository-backed transactions/synchronization, and testing retries, streaming, or tool calling in practice.

## 10. Test Behavior Instead of Checking Only LLM Answers

A reliable memory test suite should also observe message state:

| Test | How to Execute | What to Verify |
| --- | --- | --- |
| New conversation | `get(newId)` | No prior messages exist. |
| Add messages | `add(id, List.of(user, assistant))` | `get(id)` reflects retained data according to policy. |
| Conversation isolation | `add(idA, ...)`, then `get(idB)` | No data leaks from A to B. |
| Exceed window | Add more turns than `maxMessages` | Older messages are handled according to policy. |
| Clear memory | `clear(idA)` | `get(idA)` is empty; `idB` remains independent. |
| Restart | Use RAM and a durable repository in turn | Compare state-retention behavior per repository. |
| Two requests, same ID | Send concurrent requests | Check ordering, duplicate messages, and lost updates. |

**Note:** this is an observation matrix, not a guarantee that every implementation produces the exact same output. Tests should run against the exact Spring AI version and repository being deployed.

### Exercise A — Window Limit

Use the `ChatMemoryContractDemo` program; change `maxMessages(4)` to `maxMessages(2)` and then `maxMessages(6)`. After each `add` turn, print the messages from `get`. Explain why the output changes even though `conversationId` stays the same.

### Exercise B — Independence Between Two Conversations

Create `conversationA` and `conversationB`. Add a message about Java 17 to A and about Java 21 to B. Use `get` to confirm the data does not mix. Call `clear(conversationA)` and prove B still retains its data.

### Exercise C — Memory and History

Design a storage diagram that both retains four recent messages for the LLM and allows the user to download all 100 turns. Clearly name which store is responsible for **context** and which for **history**; describe how data is deleted when requested by the user.

### Exercise D — Cost Drivers

Assume each message is very long. Compare the number of retained messages against the actual prompt token count. Propose input length limits, a summarization policy, retrieval selection criteria, and per-request token tracking.

### Exercise E — Advisor Flow

Attach `MessageChatMemoryAdvisor` to `ChatClient` and run two turns with the same ID. Inspect `get(id)` after each turn. Then change the ID for turn two. Explain why verification must rely on memory state and identifiers, not solely on the model's incidental answers.

## 11. Spring AI Version Notes

The `ChatMemory`, `ChatMemoryRepository`, `MessageWindowChatMemory`, and `MessageChatMemoryAdvisor` APIs are the core focus when learning message management in Spring AI projects that use Chat Memory. Starting with **Spring AI 2.1.0**, the documentation marks some older Chat Memory APIs as *deprecated*, while introducing **Session Memory** with `SessionService`, `SessionRepository`, and `SessionAdvisors` as the new architectural direction.

Session Memory focuses on the conversation **event log** and building a **view** to pass into the prompt; this helps more clearly separate recorded event data from the set of messages selected as context. If you are building a new system or upgrading, read the documentation for your **exact version** before copying imports or choosing dependencies.

Conceptually, the principles from this lesson still apply:

- **One storage location** is not automatically **a complete history**.
- **Retained memory** is not automatically received by the model without an Advisor or prompt-injection mechanism.
- **A conversation ID** does not replace data ownership authorization.
- **Retention rules, token cost, and data deletion** must be explicitly defined in the application.

## 12. Key Takeaways

1. `ChatMemory` provides the **`add`, `get`, `clear`** operation contract keyed by `conversationId`.
2. Its primary responsibility is managing **messages retained as context**; the contract does not promise keeping every turn forever.
3. `MessageWindowChatMemory` applies a message-count window policy; `ChatMemoryRepository` persists the data currently managed by memory; an Advisor injects data into `ChatClient` calls.
4. `get` returns the current memory state, not proof of full history; `clear` removes the corresponding memory without automatically deleting copies in other systems.
5. Real-world applications must also control access permissions, concurrency, token budgets, retention periods, and data retrieved from Vector Stores.

### References

- [Spring AI Reference — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): `ChatMemory`, `MessageWindowChatMemory`, repositories, and retention policies.
- [Spring AI Reference — Advisors API](https://docs.spring.io/spring-ai/reference/api/advisors.html): role of Advisors when building prompts and saving memory.
- [Spring AI Reference — ChatClient API](https://docs.spring.io/spring-ai/reference/api/chatclient.html): configuring `ChatClient`, Advisors, and request parameters.
- [Spring AI Reference — Session Memory](https://docs.spring.io/spring-ai/reference/api/session.html): new session architecture and alternatives to older memory APIs.
- [Spring AI Reference — Upgrade Notes](https://docs.spring.io/spring-ai/reference/upgrade-notes.html): comparing changes across versions.
