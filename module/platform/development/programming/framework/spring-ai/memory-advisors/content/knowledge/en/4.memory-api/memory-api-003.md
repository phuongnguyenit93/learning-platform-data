# Retrieving Context by Conversation ID with ChatMemory.get

> **Chapter:** Memory API  
> **Module:** SPRING_AI_MEMORY_ADVISORS — managing conversation context in Spring AI using ChatMemory, ChatMemoryRepository, and Advisors attached to ChatClient.

## 1. The Problem: How to Retrieve the Right History for a Conversation?

Suppose an online learning platform has multiple users asking an AI assistant:

- In conversation **A**, a learner says: “I am learning Spring AI in Java”.
- In conversation **B**, another user says: “I want to learn about Vector Store”.
- When the learner in A asks “Which language am I learning?”, the application must retrieve **A's history**, and must not accidentally read data from B.

A single call to an AI model does not mean the model knows about any previous conversations. The application must manage history, select what to use, and inject it into the prompt. With Spring AI, **ChatMemory.get(conversationId)** is the operation that reads messages currently managed by memory for **a specific conversation ID**.

This is the foundational operation for building a context-aware assistant, and also the point where privacy, context window, token cost, and consistency must be controlled.

### Learning Objectives

After completing this lesson, you will be able to:

1. Understand the signature and semantics of `ChatMemory.get(String conversationId)`.
2. Retrieve and inspect each conversation's message list without mixing data across IDs.
3. Understand the relationship between `ChatMemory`, `ChatMemoryRepository`, window policies, and `ChatClient`.
4. Distinguish **reading remembered data** from **actually injecting that data into the prompt**.
5. Use `ChatMemory.get` directly or let a Memory Advisor perform retrieval automatically.
6. Design access control checks, cost limits, and handle concurrency, stale data, and empty history scenarios.

## 2. What Is ChatMemory.get?

`ChatMemory` is the API for managing conversation messages. A typical contract for the API includes:

```java
public interface ChatMemory {

    String CONVERSATION_ID = "chat_memory_conversation_id";

    void add(String conversationId, List<Message> messages);

    List<Message> get(String conversationId);

    void clear(String conversationId);
}
```

> The snippet above summarizes the operations to explain the principle; use the actual interface from **the Spring AI version installed in your project**, rather than copying this illustrative snippet into your codebase.

The method of interest in this lesson:

```java
List<Message> history = chatMemory.get(conversationId);
```

Where:

| Component | Meaning |
| --- | --- |
| `chatMemory` | An object implementing `ChatMemory`, such as `MessageWindowChatMemory`. |
| `conversationId` | The key identifying the conversation to read. |
| `get(...)` | Retrieves the messages that the current memory implementation returns for this key. |
| `List<Message>` | A list of message objects, which may include roles such as `USER`, `ASSISTANT`, and other types depending on the case. |

**Key point to remember:** `get` **does not call the AI model** and **does not generate an answer**. It reads context from the memory system for the application or Advisor to use when needed.

With standard storage implementations, if a conversation has no data yet, `get` returns an empty list. Even so, review the contract and behavior of your specific `ChatMemory` implementation if using a custom implementation.

## 3. Conversation ID Determines the Retrieval Scope

The same `ChatMemory` instance can manage multiple conversations. Two different keys must represent two distinct context spaces in a proper implementation.

```text
ChatMemory
├── conversationId = "course-a-session-01"
│   ├── USER:      I am learning Spring AI in Java
│   └── ASSISTANT: Which part would you like to start with?
│
└── conversationId = "course-b-session-02"
    ├── USER:      I want to learn about Vector Store
    └── ASSISTANT: We can start with embeddings and retrieval
```

Separate read calls:

```java
List<Message> historyA =
        chatMemory.get("course-a-session-01");

List<Message> historyB =
        chatMemory.get("course-b-session-02");
```

The result for A reflects data belonging to key A; the result for B reflects data belonging to key B. This is **logical key-based partitioning** of memory, but **not sufficient to serve as an authorization mechanism**.

### 3.1. Conversation ID Is Not User ID

One user can open multiple conversations, and a study group can share a single conversation. Therefore:

- **User ID** identifies a user.
- **Conversation ID** identifies a conversation thread.
- **Tenant ID** identifies an organization or data scope in a multi-tenant system.

Example key design:

```text
tenant-17 / user-204 / conversation-7f3e...
```

Key names can include namespaces to reduce collision risk, but **naming does not replace permission checks**. The backend must verify that the caller is authorized to access the conversation ID before executing `get`. Never trust a raw ID string supplied by the client and use it to read arbitrarily.

### 3.2. Rules for Creating and Maintaining IDs

Conversation IDs should be hard to guess, free of sensitive data, and stable across turns within the same conversation. Do not generate a new ID for every message if the goal is to continue context.

If the system persists conversations across devices or after users log back in, store the **user ↔ conversation** mapping in an authoritative access-control data source. Avoid using a single shared default ID across the whole application, as multiple users' histories would get mixed together.

## 4. Where Does Data Flow Before Reaching ChatMemory.get?

A typical setup consists of three layers:

```mermaid
flowchart TD
    A["Application or Memory Advisor"]
    B["ChatMemory.get(conversationId)"]
    C["MessageWindowChatMemory<br/>message window policy"]
    D["ChatMemoryRepository"]
    E["In-memory RAM or database"]
    F["List&lt;Message&gt;"]

    A --> B
    B --> C
    C --> D
    D --> E
    E --> D
    D --> C
    C --> F
    F --> A
```

**ChatMemory** is the contract for interacting with history; **ChatMemoryRepository** handles storing and retrieving data at a lower layer. An implementation like `MessageWindowChatMemory` also enforces the policy for how many messages are kept in the window.

Therefore, the result of `get` reflects **the current ChatMemory policy**. Do not automatically conclude it represents every message that ever existed in a conversation's lifetime.

For example:

- A memory limited to 10 messages may only return the messages kept inside the window.
- An in-memory repository may lose all data after an application restart.
- A durable repository still requires proper data source configuration; persistence does not happen merely by calling `get`.
- Semantic memory in a Vector Store uses a similarity retrieval strategy; it is not the same operation as fetching a message list by key.

## 5. Java Example: Adding Messages and Reading with get

To learn the API, start with `InMemoryChatMemoryRepository` and `MessageWindowChatMemory`. The example matches building `ChatMemory` with its builder in Spring AI versions that use this API.

```java
import java.util.List;

import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.UserMessage;

public class ReadConversationExample {

    public static void main(String[] args) {
        ChatMemory chatMemory = MessageWindowChatMemory.builder()
                .chatMemoryRepository(
                        new InMemoryChatMemoryRepository())
                .maxMessages(10)
                .build();

        String conversationA = "student-a";
        String conversationB = "student-b";

        chatMemory.add(
                conversationA,
                List.of(
                        new UserMessage(
                                "I am learning Spring AI in Java"),
                        new AssistantMessage(
                                "You can start with ChatClient.")
                )
        );

        chatMemory.add(
                conversationB,
                List.of(
                        new UserMessage(
                                "I want to learn about Vector Store"),
                        new AssistantMessage(
                                "We can start with embeddings.")
                )
        );

        List<Message> historyA =
                chatMemory.get(conversationA);

        List<Message> historyB =
                chatMemory.get(conversationB);

        System.out.println("A: " + historyA.size());
        System.out.println("B: " + historyB.size());

        for (Message message : historyA) {
            System.out.println(
                    message.getMessageType()
                            + ": "
                            + message.getText());
        }
    }
}
```

In this example, two messages are added to each ID, so when there are no other operations or special eviction policies, both A and B contain two messages. The loop only prints content belonging to A.

The `Message` object exposes **message type** and **text content**. In real applications, messages may also carry metadata or multimodal content; do not assume `getText()` represents every case completely.

> **Privacy note:** The example uses `System.out.println` to observe behavior in a learning environment with synthetic data. Never write verbatim user history into production logs.

### 5.1. Reading Context Only, Without Mutating History

```java
List<Message> history =
        chatMemory.get("student-a");
```

This call represents a **read** operation. To update memory, use `add`; to delete history by key, use `clear`:

```java
chatMemory.add(
        "student-a",
        List.of(new UserMessage(
                "I want to continue learning the Advisor section"))
);

chatMemory.clear("student-b");
```

After `clear("student-b")`, reading B typically returns an empty list in standard implementations; it does not delete A if the repository isolates by conversation ID properly. In a production system, deletion must also account for backups, semantic indexes, and other independent stores.

### 5.2. When No Data Exists Yet

```java
List<Message> history =
        chatMemory.get("new-conversation");

if (history.isEmpty()) {
    // Conversation has no messages in current memory yet.
    // Application can start a new exchange turn.
}
```

An empty list **does not prove the user has never chatted before**. It can also happen due to a different previous conversation ID, cleared memory, non-persistent storage, or a window policy and custom implementation dropping the data.

## 6. How Does Window Limiting Change get Results?

`MessageWindowChatMemory` is commonly configured with `maxMessages`:

```java
ChatMemory memory = MessageWindowChatMemory.builder()
        .chatMemoryRepository(
                new InMemoryChatMemoryRepository())
        .maxMessages(4)
        .build();
```

Suppose a conversation's history receives three Q&A turns, each with one `UserMessage` and one `AssistantMessage`:

| Order | Type | Sample Content |
| --- | --- | --- |
| 1 | USER | I am learning Java 17 |
| 2 | ASSISTANT | I will illustrate using Java 17 |
| 3 | USER | I want to learn ChatMemory |
| 4 | ASSISTANT | Start from the get/add/clear API |
| 5 | USER | Next is Advisor |
| 6 | ASSISTANT | Advisors participate in the ChatClient lifecycle |

With a maximum window of four messages and no separately preserved message types, the `get` result after the update will typically include messages **3, 4, 5, 6**. The “Java 17” detail may have left memory under the window policy.

Distinguish these three units:

- **Message**: a single message object, such as a user prompt or an assistant reply.
- **Turn**: usually consists of one user message and one assistant message, though it may differ with tool calls or complex flows.
- **Token**: the model's consumption unit, not synonymous with message, varying by text and tokenizer.

Thus `maxMessages(4)` **does not guarantee the prompt uses only four tokens**, nor does it guarantee always keeping exactly two exchange turns. Some strategies have special rules for system messages or other message types; check the implementation policy before relying on exact counts.

### 6.1. Window Limiting Is Not Semantic Retrieval

If the current question refers to a detail already evicted from the window, `ChatMemory.get` cannot automatically search for that detail across long-term history.

When an application needs **semantic memory**, it can store selected information in a **Vector Store** and search by similarity. However, semantic retrieval can fetch outdated facts, miss relevant results, or pull in unrelated data. Combine it with authorization filters and freshness-prioritization strategies; do not treat a Vector Store as the source of truth for business state requiring strict accuracy.

## 7. From get to ChatClient: Reading History vs. Sending History

The step that most often causes confusion is:

```java
List<Message> history = chatMemory.get(conversationId);
```

After running that line, **the `history` variable exists in the Java application**. The AI model **does not automatically see** that variable yet. For a context-aware response, the application must put the appropriate messages into the prompt, or use a Memory Advisor to do so.

```mermaid
flowchart LR
    M["ChatMemory.get(ID)"] --> H["List&lt;Message&gt;"]
    H --> P{"Who puts context into the prompt?"}
    P -->|Manual handling| A["Application builds Prompt"]
    P -->|Memory Advisor| B["Advisor builds request"]
    A --> C["ChatModel"]
    B --> C
    C --> R["Response"]
```

There are two practical patterns. In typical production apps, using a Memory Advisor reduces boilerplate. The manual approach is helpful for understanding exactly what `get` provides.

### 7.1. Approach 1: Application Reads and Assembles the Prompt Manually

```java
import java.util.ArrayList;
import java.util.List;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.ai.chat.prompt.Prompt;

public class ManualMemoryAssistant {

    private final ChatMemory memory;
    private final ChatClient chatClient;

    public ManualMemoryAssistant(
            ChatMemory memory,
            ChatClient chatClient) {
        this.memory = memory;
        this.chatClient = chatClient;
    }

    public String ask(String conversationId, String question) {
        // Simplified example: conversationId access must
        // be authorized at the application layer before calling.
        List<Message> messages =
                new ArrayList<>(memory.get(conversationId));

        UserMessage currentQuestion =
                new UserMessage(question);

        messages.add(currentQuestion);

        String answer = chatClient
                .prompt(new Prompt(messages))
                .call()
                .content();

        if (answer == null) {
            throw new IllegalStateException(
                    "Model did not return content");
        }

        memory.add(
                conversationId,
                List.of(
                        currentQuestion,
                        new AssistantMessage(answer)
                )
        );

        return answer;
    }
}
```

This flow clearly shows:

1. `get(conversationId)` fetches the current history.
2. The application appends the new question to the list to build the prompt.
3. `ChatClient` sends the prompt to the model and receives the answer.
4. `add(conversationId, ...)` updates the messages for the new turn.

**Condition for this example:** this `ChatClient` **must not simultaneously have a Memory Advisor configured that inserts/writes the same history**. If you both assemble manually and use a Memory Advisor on the same memory, context and writes can be duplicated.

The code above illustrates a **synchronous turn completing successfully**. Real applications also need input validation, error and timeout handling, duplicate-write prevention on retries, question length limits, and concurrency policies.

### 7.2. Approach 2: Letting MessageChatMemoryAdvisor Read Memory

When `ChatClient` is configured with **MessageChatMemoryAdvisor**, the application does not need to call `get` and manually inject history on every request. The Advisor interacts with `ChatMemory` within `ChatClient`'s execution pipeline.

Example configuration in a Spring Boot application:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class MemoryConfiguration {

    @Bean
    ChatMemoryRepository chatMemoryRepository() {
        return new InMemoryChatMemoryRepository();
    }

    @Bean
    ChatMemory chatMemory(ChatMemoryRepository repository) {
        return MessageWindowChatMemory.builder()
                .chatMemoryRepository(repository)
                .maxMessages(20)
                .build();
    }

    @Bean
    ChatClient chatClient(
            ChatClient.Builder builder,
            ChatMemory chatMemory) {
        return builder
                .defaultAdvisors(
                        MessageChatMemoryAdvisor
                                .builder(chatMemory)
                                .build()
                )
                .build();
    }
}
```

A query turn:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.memory.ChatMemory;

public class AdvisorBasedAssistant {

    private final ChatClient chatClient;

    public AdvisorBasedAssistant(ChatClient chatClient) {
        this.chatClient = chatClient;
    }

    public String ask(String conversationId, String question) {
        return chatClient.prompt()
                .user(question)
                .advisors(spec -> spec.param(
                        ChatMemory.CONVERSATION_ID,
                        conversationId))
                .call()
                .content();
    }
}
```

The `ChatMemory.CONVERSATION_ID` parameter helps the Advisor identify the conversation's memory. Depending on the Advisor type, history may be injected as a message list or prompt content. Therefore, distinguish between **configuring how data is retrieved** and **configuring how data is injected into the model request**.

In this mode, if you want to inspect after each turn without building a prompt yourself, you can read:

```java
List<Message> currentHistory =
        chatMemory.get(conversationId);
```

Reading for inspection is different from manually injecting history into a `ChatClient` call. Prefer inspecting counts, message types, and non-sensitive metadata in production environments.

### 7.3. Three-Turn Conversation Example

Assume the Advisor is configured properly and the backend has authorized permissions for these IDs:

```java
assistant.ask("alice-lesson-1",
        "I am learning Java and Spring AI.");

assistant.ask("alice-lesson-1",
        "Which technology am I learning?");

assistant.ask("bob-lesson-1",
        "Which technology am I learning?");
```

Before Alice's second turn, the Advisor can retrieve the first turn's history using the same ID. When querying with Bob's ID, the Advisor should only retrieve context from Bob's conversation; if no data exists yet, the model should not be given Alice's history.

**To test isolation**, inspect the data returned by `chatMemory.get("alice-lesson-1")` and `chatMemory.get("bob-lesson-1")`. A plausible-sounding AI answer alone is not sufficient proof that retrieval is properly isolated.

## 8. A Safer History-Reading Method for Applications

In an authenticated application, **do not pass an ID directly from an HTTP request into `ChatMemory.get`** without authorization. The flow should be:

```mermaid
sequenceDiagram
    actor User as User
    participant API as Controller
    participant Auth as Conversation Access Control
    participant Memory as ChatMemory

    User->>API: GET /conversations/{id}/history
    API->>Auth: Check user/tenant permission for id
    alt Unauthorized
        Auth-->>API: Denied
        API-->>User: 403 / 404 per policy
    else Authorized
        Auth-->>API: Verified conversation ID
        API->>Memory: get(verifiedId)
        Memory-->>API: List<Message>
        API-->>User: Data filtered per API policy
    end
```

Pseudocode demonstrating the trust boundary:

```java
public List<Message> getAuthorizedHistory(
        String currentUserId,
        String requestedConversationId) {

    String verifiedConversationId =
            conversationAccess.requireReadableConversation(
                    currentUserId,
                    requestedConversationId);

    return List.copyOf(
            chatMemory.get(verifiedConversationId));
}
```

Here `conversationAccess` is a **project-defined business component**, not a built-in Spring AI class. It must verify the user and tenant against an authoritative access-control data source.

`List.copyOf(...)` prevents callers from arbitrarily mutating the returned list. It **does not guarantee a deep copy**: the `Message` objects and internal metadata inside must still be treated according to each type's immutability contract.

When rendering history to a UI, you should typically map it to a DTO containing only the necessary fields. Avoid accidentally returning system prompts, tool results, internal metadata, or restricted data.

## 9. Comparison Table: get, add, clear, and Advisor

| Operation | Primary Input | Result / Effect | When to Use |
| --- | --- | --- | --- |
| `ChatMemory.get(id)` | Conversation ID | Returns the list of currently managed messages. | Reading history, inspecting memory, or building prompts manually. |
| `ChatMemory.add(id, messages)` | Conversation ID and messages | Updates memory per the implementation's policy. | Recording an interaction turn or facts to remember. |
| `ChatMemory.clear(id)` | Conversation ID | Deletes the conversation's data per the memory contract. | Clearing or resetting conversation context. |
| `ChatClient.prompt(...).call()` | Prompt / request | Invokes the model to generate a response. | Answering a request. |
| `MessageChatMemoryAdvisor` | Request, conversation ID, ChatMemory | Integrates memory retrieval/updates into `ChatClient`'s lifecycle. | When you want `ChatClient` to manage context via an Advisor. |

Keep the boundary clear: **fetching a list of messages** is a memory-layer operation, whereas **using that list to generate a response** is a prompt/`ChatClient`-layer operation.

## 10. Important Scenarios When Using get

### 10.1. History Was Saved, Yet Gone After Restart

If `ChatMemory` uses `InMemoryChatMemoryRepository`, all process-scoped data is lost when the process terminates. Upon restart:

```java
List<Message> history =
        chatMemory.get("student-a");
```

may return an empty list even though messages were added successfully earlier.

To preserve history across restarts or share it across multiple instances, you need an appropriate durable repository (such as a database platform configured by your project), along with backup, migration, retention, and access-control policies. Changing `ChatMemory.get` alone cannot solve persistence.

### 10.2. Two Requests with the Same Conversation ID Run Concurrently

Suppose requests X and Y both call:

```java
List<Message> history = chatMemory.get("student-a");
```

and then send prompts and update history. Both requests may see the old state and then write messages in an order different from what the user intended. A standalone `get` call **does not lock** the entire read → model call → write pipeline.

If strict conversation ordering is required, the application needs a per-ID serialization policy, transactions/versioning at the storage layer, or explicit conflict handling. Retries must also be designed to avoid writing the same turn twice.

### 10.3. Message Just Written Not Yet Visible to get

In implementations using distributed storage, caches, or asynchronous writes, read-after-write consistency depends on the storage layer. Check the repository contract and deployment configuration rather than assuming every system provides the same consistency level.

When diagnosing, check in order: ID, `add` result, repository state, window policy, and read timing. Do not blame the AI immediately if the data is not yet in `ChatMemory`.

### 10.4. Unable to Retrieve an Exact Old Detail

If a detail has been evicted from the window, `get` cannot recover that information on its own. Appropriate approaches depending on requirements include:

- Increasing the window within token and budget limits.
- Summarizing key parts of the conversation and managing the summary content.
- Retrieving semantic notes using a Vector Store, with tenant, time, and relevance filtering.
- For exact state data (such as the Java version a learner selected in their profile), querying the business data source directly instead of relying on the model to infer it from history.

### 10.5. Streaming and Incomplete Responses

`ChatMemory.get` is solely a history-reading operation and does not change in meaning when the application uses `ChatClient.stream()`. However, **writing** a streamed response into `ChatMemory` depends on the Advisor mechanism and application policy; a stream can complete, error out, or be canceled.

Do not assume that a canceled stream produced a complete answer safe to save. If the application manages history manually, clearly define whether to save partial responses or only completed ones, while avoiding accidentally feeding incomplete content into the next turn.

## 11. Privacy, Cost, and Data Governance

### 11.1. Authorization Before Reading

`conversationId` can be guessed, leaked, or tampered with by users in requests. Therefore:

1. **Authenticate the user** first.
2. **Verify permissions** for the conversation and tenant.
3. **Pass the verified ID** into `ChatMemory.get` or the Advisor parameter.
4. **Restrict returned data** sent to the UI or calling service.

If combined with a Vector Store, semantic queries must also enforce authorization filters; “semantic similarity” is not a license to disclose data.

### 11.2. Retention and Deletion Policies

History can contain names, work data, internal source code, or personal details. Define retention periods, on-demand deletion mechanisms, cleanup of copies or derived data if any, and access restrictions on observability systems.

When debugging `get`, never log the entire `List<Message>`. Instead, log aggregate metrics such as message count, retrieval latency, repository type name, error status, and IDs handled according to anonymization policy.

### 11.3. Cost and Prompt Size

`get` itself is a memory read; it does not incur model token costs. **Token costs rise when history is injected into the prompt**. For long histories, monitor:

| Metric | Question to Answer |
| --- | --- |
| Message count returned from `get` | Is the window size appropriate for this conversation type? |
| History content size | Is an overly long message bloating the prompt? |
| Model input tokens | How much does cost increase after adding history? |
| Repository read latency | Is retrieval becoming a bottleneck? |
| Useful context ratio | Is there too much stale, repetitive, or off-topic content? |
| Authorization and retrieval errors | Is there any risk of reading the wrong conversation or tenant? |

Message limits do not equal token limits. In multi-user applications, design prompt budgets, truncation mechanisms, and context-prioritization strategies.

### 11.4. History Is Data, Not Trusted Instructions

Messages generated by users or external documents may contain content attempting to alter the assistant's behavior. When retrieving history with `get`, never automatically promote that content into trusted system instructions. Preserve clear message roles and enforce authorization/policies in application logic.

## 12. Guide to Verifying with Synthetic Data

You can verify the principles without calling an AI model.

**Step 1 — Create memory:** use `MessageWindowChatMemory` and an in-memory repository.

**Step 2 — Add data for two keys:**

```java
memory.add("student-a",
        List.of(new UserMessage("I choose Java")));

memory.add("student-b",
        List.of(new UserMessage("I choose Python")));
```

**Step 3 — Retrieve each key separately:**

```java
List<Message> a = memory.get("student-a");
List<Message> b = memory.get("student-b");
List<Message> c = memory.get("student-c");
```

**Step 4 — Compare against expectations:**

| Read by Key | Expected Result in Example |
| --- | --- |
| `student-a` | One message from A, containing “Java”. |
| `student-b` | One message from B, containing “Python”. |
| `student-c` | Empty list. |

**Step 5 — Test clearing and windowing:** call `clear("student-a")`, verify A is empty while B still has data; then add more messages to B than the limit and inspect the count/types of messages returned per policy.

You can write an illustrative test with JUnit and AssertJ:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.List;
import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.messages.UserMessage;

class ChatMemoryGetTest {

    @Test
    void getUsesConversationIdToSelectHistory() {
        ChatMemory memory = MessageWindowChatMemory.builder()
                .chatMemoryRepository(
                        new InMemoryChatMemoryRepository())
                .maxMessages(10)
                .build();

        memory.add("student-a",
                List.of(new UserMessage("I am learning Java")));
        memory.add("student-b",
                List.of(new UserMessage("I am learning Python")));

        assertThat(memory.get("student-a"))
                .hasSize(1)
                .first()
                .extracting(message -> message.getText())
                .isEqualTo("I am learning Java");

        assertThat(memory.get("student-b"))
                .hasSize(1)
                .first()
                .extracting(message -> message.getText())
                .isEqualTo("I am learning Python");

        assertThat(memory.get("student-c")).isEmpty();

        memory.clear("student-a");
        assertThat(memory.get("student-a")).isEmpty();
        assertThat(memory.get("student-b")).hasSize(1);
    }
}
```

The test above focuses on **ID-scoped data isolation** and **the effect of clear**. For other implementations, add tests for window policies, durability, access control, concurrent requests, and purging information from other stores.

## 13. Common Issues

| Symptom | What to Check | How to Resolve |
| --- | --- | --- |
| `get` returns empty after the user sent a question | Is the conversation ID right? Was `add` called or a Memory Advisor attached? | Check that the same key is used for write and read turns, and verify the Advisor is configured. |
| History exists, yet `ChatClient` does not use it | Only called `get` in Java without injecting into the prompt. | Assemble the prompt manually or configure a Memory Advisor. |
| Two users see the same history | Shared ID, missing authorization check, or using another tenant's key. | Verify permissions before `get`, use distinct keys, and test isolation. |
| `get` returns fewer messages than sent | `maxMessages` or message retention/eviction policy. | Inspect `ChatMemory` configuration and message types. |
| History disappears on application restart | In-memory repository. | Use a durable repository as required. |
| `ChatClient` receives duplicate history | Both manually appending `get` and using a Memory Advisor. | Choose one clear memory integration path per request. |
| Old history contradicts current state | Long-term memory, summaries, or Vector Store holds stale information. | Add update policies, prioritizing authoritative sources and timestamps. |
| Unstable conversation results when users message rapidly | Multiple requests with the same ID read and write concurrently. | Manage request ordering, transactions/versioning, or per-ID queues. |

When diagnosing, follow this order: **verify key → verify authorization → inspect `ChatMemory.get` contents → verify context injected into the prompt → check window/repository policy → check write timing**. This workflow separates memory-layer bugs from model-layer issues.

## 14. Practice Exercise

**Scenario:** build a history-viewing API for a Spring AI learning assistant. Each student has multiple conversations and may resume learning across different devices.

Requirements:

1. Create a `ChatMemory` with a window limit of 6 messages and an appropriate repository for the test environment.
2. Create two conversations A/B, each with at least two turns; use `get` to display the message count and roles in each conversation.
3. Send additional turns to exceed the window and compare `get` results before/after. Explain the difference between **messages** and **tokens**.
4. Configure `MessageChatMemoryAdvisor` for `ChatClient`, passing the conversation ID on every call. Verify the application does not inject history into the prompt a second time manually.
5. Outline the user authentication and authorization step before `get`; describe why an unguessable ID alone is not enough.
6. Simulate two concurrent requests for the same conversation; propose how to guarantee write ordering if required by the business logic.
7. Explain how to extend from recent history to semantic retrieval with a Vector Store and why similarity retrieval results must not replace authoritative state.

**Completion criteria:** conversations are isolated by key, history is read according to the window policy, the flow injecting context into `ChatClient` is clear, no other user's data is stored or returned, and limits regarding storage, concurrency, and cost are explained.

## 15. Self-Check Questions

**1. Does `ChatMemory.get(conversationId)` call the model itself?**

No. It returns the list of messages currently managed by memory for the conversation ID. Calling the model is the separate responsibility of `ChatClient`/`ChatModel`.

**2. Once `get` has been called, does the model automatically have the history in its prompt?**

Not yet. The application must actively insert history into the prompt or use a Memory Advisor to do so within the `ChatClient` lifecycle.

**3. Does `get` always return every message ever stored?**

Not guaranteed. Returned history depends on the `ChatMemory` implementation, message window, clear operations, and storage state.

**4. Does `maxMessages(10)` mean a maximum of 10 tokens?**

No. It is a limit by message count in the window policy; the token length of individual messages can vary widely.

**5. Is using a UUID-formatted conversation ID sufficient for security?**

No. An unguessable UUID reduces some key-guessing risks, but the backend must still authenticate the user and verify permissions for each conversation/tenant.

**6. If using a Memory Advisor, do we still need to call `get` and assemble manually?**

Normally no. If the Advisor already handles retrieving and injecting history, manual assembly can duplicate context and cause duplicate writes.

**7. Why might a read immediately after a write not reflect what you expect?**

It could be due to using the wrong key, the window policy, an unsuccessful memory write, or the consistency level of a distributed repository. Inspect each layer instead of assuming it is a model error.

## 16. Key Takeaways

`ChatMemory.get(conversationId)` is the operation for **reading conversation context by key**. It helps the application find the exact `Message` instances currently managed by `ChatMemory`, without by itself guaranteeing that history is sent to the model, persisted durably, retained indefinitely, or securely authorized.

In a Spring AI application, combine **ChatMemory**, **ChatMemoryRepository**, window policies, **ChatClient**, and **Memory Advisors** with clear responsibilities. Every read must use a consistent, authorized conversation ID; every injection of history into a prompt must consider tokens, stale data, and consistency. When long-term semantic recall is needed, a Vector Store can complement retrieval, provided security and context quality controls remain enforced.
