# Initializing MessageChatMemoryAdvisor from ChatMemory

## 1. Lesson Objectives

A user asks an AI assistant: “I study Java for 35 minutes every evening.” A few turns later, they ask: “Please organize the lesson according to the time I mentioned.” If the model only receives the new question, it will not know the **35 minutes** figure. In Spring AI, an application can manage conversation history through `ChatMemory` and integrate memory into `ChatClient` calls using **`MessageChatMemoryAdvisor`**.

This lesson belongs to the **MessageChatMemoryAdvisor** chapter of the **SPRING_AI_MEMORY_ADVISORS** module, focusing on **initializing `MessageChatMemoryAdvisor` from `ChatMemory`**, then attaching the Advisor to `ChatClient` to read and store messages per conversation.

After this lesson, you will be able to:

- Distinguish the roles of `ChatMemory`, `ChatMemoryRepository`, `MessageChatMemoryAdvisor`, `ChatClient`, and `conversationId`.
- Create `MessageWindowChatMemory` with a repository and a `maxMessages` limit.
- Create the Advisor using the exact call `MessageChatMemoryAdvisor.builder(chatMemory).build()`.
- Register the Advisor in `ChatClient` and use the same conversation ID across multiple turns.
- Read back the history with `chatMemory.get(conversationId)` to verify the result.
- Understand the limitations regarding privacy, cost, concurrency, persistent storage, and semantic retrieval with a Vector Store.

> **Version note:** The examples use Spring AI 1.x's traditional Chat Memory APIs, which are still available in Spring AI 2.1.0. Starting in **2.1.0**, `ChatMemory`, `MessageChatMemoryAdvisor`, and related repositories are marked **deprecated**, with removal planned for **3.0.0**. For new applications on the 2.1+ line, the documentation recommends **Session Memory**; the end of this lesson introduces how they relate.

## 2. Where Does MessageChatMemoryAdvisor Fit?

`ChatMemory` manages the list of messages by `conversationId`, while `ChatMemoryRepository` performs the storage operations. `MessageChatMemoryAdvisor` connects that memory to the request execution pipeline of `ChatClient`.

~~~mermaid
sequenceDiagram
    actor U as User
    participant C as ChatClient
    participant A as MessageChatMemoryAdvisor
    participant M as ChatMemory
    participant R as ChatMemoryRepository
    participant L as Chat Model
    U->>C: Question + conversationId
    C->>A: Request with advisor context
    A->>M: get(conversationId)
    M->>R: Fetch stored messages
    R-->>M: List Message
    M-->>A: History to include in prompt
    A->>L: Old messages + new question
    L-->>A: Answer
    A->>M: Update messages for new turn
    M->>R: Save memory state
    A-->>C: Response
    C-->>U: Display answer
~~~

This diagram is a **conceptual** description. Model invocation details, save timing, streaming steps, and tool calling may vary depending on the version and configuration.

| Component | Main Role | Example |
|---|---|---|
| `ChatClient` | API for sending prompts and receiving results from the model | `ChatClient.builder(chatModel)` |
| `MessageChatMemoryAdvisor` | Fetches past messages, appends them to the request, and updates memory | `MessageChatMemoryAdvisor.builder(chatMemory).build()` |
| `ChatMemory` | Strategy for adding, reading, and clearing history per conversation | `MessageWindowChatMemory` |
| `ChatMemoryRepository` | Stores and retrieves message lists in a storage backend | `InMemoryChatMemoryRepository`, `JdbcChatMemoryRepository` |
| `conversationId` | Logical key distinguishing conversation threads | `"student-17:conversation-001"` |
| `ChatModel` | Generates responses from the `Message` objects actually received | Model configured by the application |

**An Advisor is not a database.** **A Repository does not automatically attach history to prompts.** `MessageChatMemoryAdvisor` uses `ChatMemory` to inject the appropriate history into the `ChatClient` flow, typically as `Message` objects that preserve their user/assistant/system roles.

### Why Does the Builder Accept ChatMemory Instead of Repository?

`ChatMemoryRepository` only provides capabilities to store and read messages. `ChatMemory` decides how to append, retrieve, window-trim, or clear conversation data. The Advisor needs this behavior, so its constructor/builder takes **`ChatMemory`**, not `ChatMemoryRepository`.

If you have a repository, build a `ChatMemory` from that repository before building the Advisor.

## 3. Preparing the ChatMemory Object

### 3.1. In-Memory Repository for Learning Examples

`InMemoryChatMemoryRepository` is suitable for understanding the concepts because it requires no database configuration:

~~~java
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.memory.repository.InMemoryChatMemoryRepository;

ChatMemory chatMemory = MessageWindowChatMemory.builder()
    .chatMemoryRepository(new InMemoryChatMemoryRepository())
    .maxMessages(12)
    .build();
~~~

Meaning:

- `InMemoryChatMemoryRepository` holds messages in the RAM of the current process.
- `MessageWindowChatMemory` implements a windowing policy.
- `maxMessages(12)` sets a limit of **12 messages**, not 12 Q&A turns or 12 tokens.
- `ChatMemory` is the interface used by the Advisor, allowing the application to swap in another memory strategy when needed.

If no repository is passed to the builder, `MessageWindowChatMemory.builder().build()` uses the corresponding default repository configuration. In multi-instance applications or when persistence is required, explicitly choose a repository instead of relying on RAM.

### 3.2. Creating a Persistent Repository

The application can replace the RAM repository with another implementation such as JDBC, MongoDB, or Redis depending on the Spring AI version and installed starters.

Example when Spring Boot already provides a `ChatMemoryRepository` bean:

~~~java
ChatMemory chatMemory = MessageWindowChatMemory.builder()
    .chatMemoryRepository(repository)
    .maxMessages(12)
    .build();
~~~

Here `repository` is a variable injected by Spring, not created by `MessageChatMemoryAdvisor` itself. As a result, **the same Advisor initialization pattern** works across multiple storage backends.

However, persistent storage does not guarantee keeping the entire transcript. If `MessageWindowChatMemory` evicts older messages, the repository may only retain the portion of history managed by this policy.

## 4. Initializing MessageChatMemoryAdvisor with the Builder

The core call of this lesson:

~~~java
MessageChatMemoryAdvisor advisor =
    MessageChatMemoryAdvisor.builder(chatMemory).build();
~~~

Full snippet wiring the components together:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.memory.repository.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.model.ChatModel;

// This code sits inside a method that receives ChatModel chatModel.
ChatMemory chatMemory = MessageWindowChatMemory.builder()
    .chatMemoryRepository(new InMemoryChatMemoryRepository())
    .maxMessages(12)
    .build();

MessageChatMemoryAdvisor advisor =
    MessageChatMemoryAdvisor.builder(chatMemory).build();

ChatClient chatClient = ChatClient.builder(chatModel)
    .defaultAdvisors(advisor)
    .build();
~~~

Order of operations:

1. Choose a storage backend and create `ChatMemory`.
2. Pass the created `ChatMemory` object into `MessageChatMemoryAdvisor.builder(...)`.
3. Call `build()` to obtain the Advisor object.
4. Attach the Advisor to `ChatClient` via `defaultAdvisors(...)`.
5. Pass the conversation ID when executing each request.

You can also write it concisely:

~~~java
ChatClient chatClient = ChatClient.builder(chatModel)
    .defaultAdvisors(
        MessageChatMemoryAdvisor.builder(chatMemory).build()
    )
    .build();
~~~

**There is no need to manually concatenate history into the user prompt** once the Advisor is configured and the right conversation ID is used. If the application still has manual memory handling, check it to avoid duplicating messages.

### 4.1. When Is the Advisor Created?

Typically, the Advisor is a shared configuration on `ChatClient`, while **the conversation ID changes per request**. You should not create a new in-memory `ChatMemory` on every request if you want subsequent requests to see data saved by earlier requests.

If there are multiple `ChatClient` instances with different configurations, ensure that calls requiring conversation continuity go through the **right** `ChatClient` that has the Advisor attached.

## 5. Configuring as a Bean in Spring Boot

Spring Boot supports dependency injection to reuse the same repository and `ChatMemory`:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class MemoryConfiguration {

    @Bean
    ChatMemory chatMemory(ChatMemoryRepository repository) {
        return MessageWindowChatMemory.builder()
            .chatMemoryRepository(repository)
            .maxMessages(12)
            .build();
    }

    @Bean
    ChatClient memoryChatClient(ChatModel chatModel, ChatMemory chatMemory) {
        return ChatClient.builder(chatModel)
            .defaultAdvisors(
                MessageChatMemoryAdvisor.builder(chatMemory).build()
            )
            .build();
    }
}
~~~

In this example, Spring provides the configured `ChatModel` and `ChatMemoryRepository`. The `ChatMemory` bean uses that repository; `ChatClient` always receives that same `ChatMemory` bean.

Some Spring AI configurations auto-create a default `ChatMemory` bean. If you declare your own bean, check the auto-configuration conditions and handle cases with multiple beans of the same type using `@Qualifier` or explicit configuration. Avoid registering multiple repositories without choosing which one is used for conversations.

### 5.1. Choosing a Persistent Repository Without Changing the Advisor

~~~text
                         ChatClient
                             |
                   MessageChatMemoryAdvisor
                             |
                   MessageWindowChatMemory
                             |
                  ChatMemoryRepository
                     /            \
                InMemory          JDBC / NoSQL
                (demo)            (persistent)
~~~

To switch from RAM to JDBC, you configure the appropriate repository bean and `DataSource`; the line `MessageChatMemoryAdvisor.builder(chatMemory).build()` remains unchanged.

### 5.2. Do Not Confuse Bean Lifecycle with Conversation Lifecycle

A single `ChatClient` bean can serve many conversation IDs. It does not need to be recreated for each user. Conversely, each conversation needs its **own ID** to avoid fetching the wrong history.

## 6. Passing the Conversation ID in the Right Place

Spring AI uses the key `ChatMemory.CONVERSATION_ID` in the Advisor context to identify which conversation to read/write.

~~~java
String conversationId = "student-17:conversation-001";

// Turn 1
String answer1 = chatClient.prompt()
    .user("My name is Lan and I study 35 minutes every evening.")
    .advisors(a -> a.param(ChatMemory.CONVERSATION_ID, conversationId))
    .call()
    .content();

// Turn 2, reusing the same conversation ID
String answer2 = chatClient.prompt()
    .user("How many minutes do I study every evening?")
    .advisors(a -> a.param(ChatMemory.CONVERSATION_ID, conversationId))
    .call()
    .content();
~~~

**Turn 1:** The Advisor uses the conversation ID to read existing history (which may be empty), includes the question in the model call, and updates memory once a result returns.

**Turn 2:** The Advisor reads back the history for the same ID, allowing the model to answer based on the **35 minutes** fact.

The model's answer can still be wrong due to context limits, evicted content, or reasoning limitations. Inspect the actual stored messages when evaluating memory behavior.

### 6.1. Advisor Parameters Differ from Prompt Template Variables

Correct:

~~~java
.advisors(a -> a.param(ChatMemory.CONVERSATION_ID, conversationId))
~~~

Not equivalent to:

~~~java
.user(u -> u
    .text("My conversation is {conversationId}.")
    .param("conversationId", conversationId))
~~~

The second snippet renders `{conversationId}` into text sent to the model; it **does not pass the conversation ID into the Advisor context**. The Memory Advisor does not extract IDs from sentence text.

In current Spring AI versions, omitting the conversation ID in the Advisor context causes an `IllegalArgumentException`; there is no default ID. Some older versions had builder methods to set an ID, so check release notes when upgrading. In multi-user examples, the safe and explicit approach is to supply the ID **on each request**.

### 6.2. Independent Conversation IDs

| Request | ID Used | Expectation |
|---|---|---|
| Turn 1 | A | Writes fact into A |
| Turn 2 | A | Receives the history retained for A |
| Turn 3 | B | Does not automatically retrieve A's history |
| Another user calls ID A | A without permission | Rejected at the application layer before reading |

**An ID is not an authentication mechanism.** Never trust an arbitrary ID sent by a client unless the server has verified that it belongs to the corresponding user/tenant.

## 7. Inspecting Memory After Calling the Advisor

To distinguish whether the model truly had history or merely guessed right, read the `Message` list from the same `ChatMemory` bean passed to the Advisor:

~~~java
import java.util.List;
import org.springframework.ai.chat.messages.Message;

List<Message> messages = chatMemory.get(conversationId);

System.out.println("Number of messages remaining in memory: " + messages.size());
for (Message message : messages) {
    System.out.println(message.getMessageType());
}
~~~

In a simple conversation, you typically see `UserMessage` and `AssistantMessage` entries ordered from oldest to newest. Actual counts and types depend on the processing flow, system messages, tool calling, and the window eviction policy.

You can test the read/write logic of `ChatMemory` on its own without calling a model:

~~~java
import java.util.List;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.memory.repository.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.UserMessage;

ChatMemory memory = MessageWindowChatMemory.builder()
    .chatMemoryRepository(new InMemoryChatMemoryRepository())
    .maxMessages(10)
    .build();

String id = "memory-check-001";

memory.add(id, List.of(
    new UserMessage("The study code is Q7M-42."),
    new AssistantMessage("I have noted Q7M-42.")
));

List<Message> saved = memory.get(id);
System.out.println(saved.size()); // 2 if no other operations occurred

memory.clear(id);
System.out.println(memory.get(id).isEmpty()); // true
~~~

This standalone example proves `ChatMemory` works; to test `MessageChatMemoryAdvisor`, you must invoke a `ChatClient` **with the Advisor attached** and then read from that same `ChatMemory` to verify changes.

In production environments, avoid logging the full contents of `getText()` because conversations may contain sensitive data.

## 8. The maxMessages Window Limit

`MessageWindowChatMemory` is commonly used to avoid sending excessively long histories:

~~~java
ChatMemory memory = MessageWindowChatMemory.builder()
    .chatMemoryRepository(repository)
    .maxMessages(20)
    .build();
~~~

Important clarifications:

- `maxMessages(20)` limits the number of `Message` objects in the windowed memory, not 20 turns or 20 tokens.
- A single turn can contain multiple messages, especially in tool-calling flows.
- In Spring AI 2.1.0, documentation states that `SystemMessage` is preserved with priority and eviction occurs along **complete turn boundaries** when trimming the window; the number of retained messages may be lower than the limit. Exact behavior should be verified against the library version you run.
- A very long message still counts as a single object, so `maxMessages` does not guarantee that total tokens stay under the model's limit.
- When older messages are evicted, the model cannot rely on that information unless the application provides a supplementary mechanism.

For information that must be kept long term, you can combine summaries, structured data stores, or a **Vector Store** for semantic retrieval. `MessageChatMemoryAdvisor` does not generate embeddings or run vector searches on its own.

### 8.1. Distinguishing Chat Memory from a Full Conversation Transcript

`ChatMemory` focuses on the data needed for the current context, not on guaranteeing permanent transcript archival. If the application needs to store full sessions for UI display, customer support, or auditing, design a dedicated history store with proper access controls and retention/deletion policies.

## 9. MessageChatMemoryAdvisor Compared to Other Mechanisms

| Approach | How Information Is Added to the Request | Purpose |
|---|---|---|
| **MessageChatMemoryAdvisor** | Injects `Message` objects from `ChatMemory` into the prompt | Maintains recent conversation flow per conversation ID |
| **VectorStoreChatMemoryAdvisor** | Retrieves relevant data from a Vector Store and appends it to system text | Recalls distant facts from history or a semantic store |
| Using `ChatMemory` directly with `ChatModel` | Application code manually reads/writes and constructs `Prompt` | Manual control without using `ChatClient` Advisors |
| **Session Memory** | Builds context from an event log stored per session | Recommended architecture for new applications on Spring AI 2.1+ |

When using `MessageChatMemoryAdvisor`, past messages retain their user/assistant/system roles as `Message` objects. This differs from flattening the entire history into a single string inside the system prompt.

### 9.1. Storing Tool Calls and Intermediate Messages

In Spring AI 1.x, intermediate steps of tool calling are not stored as a complete event transcript by a standard Memory Advisor. In Spring AI 2.x, the position of the Memory Advisor relative to `ToolCallingAdvisor` affects which messages the Advisor sees; the default is suited for saving the user question and the final response.

Do not assume every repository fully serializes `ToolResponseMessage` or `AssistantMessage` containing tool calls. If the application requires an accurate tool execution history, verify the repository's capabilities and consider Session Memory.

## 10. Common Pitfalls

| Symptom | Possible Cause | How to Check |
|---|---|---|
| Turn two "forgets" turn one | `ChatClient` has no Advisor attached or call went through another `ChatClient` | Check `defaultAdvisors(...)` and the bean being used |
| Missing conversation ID | `.advisors(a -> a.param(...))` not called on the current turn | Pass the `ChatMemory.CONVERSATION_ID` key on every request |
| Cannot initialize Advisor | Passed `ChatMemoryRepository` instead of `ChatMemory` | Use `MessageWindowChatMemory.builder().chatMemoryRepository(...).build()` first |
| History A leaks into B | Shared hardcoded ID or missing authorization | Generate distinct IDs and enforce ownership on the server |
| History lost after restart | RAM-based storage | Use a persistent repository if required by the business logic |
| Old facts are gone | Exceeded the message window | Check `maxMessages`, add summarization or retrieval |
| Memory has data but model does not see it | Advisor did not run, wrong ID, or context processed unexpectedly | Inspect the `Message` objects injected into the prompt and check the chain |
| Creating a new Advisor and RAM repository per request | Requests use independent stores | Manage the same repository/`ChatMemory` as shared beans |
| Old and new info conflict | No fact-update policy | Track effective timestamps and authoritative sources |
| Token cost increases | Long history and many retrieved documents | Measure actual tokens, latency, and quality; tune the strategy |

To verify memory capability, use an arbitrary fact such as code `Q7M-42`, then read `chatMemory.get(id)` directly after each turn. A correctly guessed answer is not sufficient proof that history was stored and injected into the prompt properly.

## 11. Advisor Chain and Advanced Configuration Options

The basic builder is sufficient for most practical exercises:

~~~java
MessageChatMemoryAdvisor advisor =
    MessageChatMemoryAdvisor.builder(chatMemory).build();
~~~

Some versions provide an `order(int)` option to adjust Advisor processing order. A `ChatClient` can simultaneously contain a memory Advisor, a RAG Advisor, and an observability Advisor. Execution order can determine whether RAG retrieves based on the original question or the history-augmented question, and affects how tool-calling steps are saved.

~~~text
ChatClient
  |-- MessageChatMemoryAdvisor
  |-- Retrieval Advisor
  |-- Observability Advisor
  +-- Chat Model
~~~

There is no need to change the order just to initialize `MessageChatMemoryAdvisor`. If you adjust `order`, test behavior on both the request and response paths, especially with streaming or tool calling.

## 12. Privacy, Cost, and Consistency

### 12.1. Isolating Data by User and Conversation

`conversationId` must be controlled on the server side. Upon receiving a request, the application authenticates the user, verifies they have permission for the chosen ID, and only then passes the ID into the Advisor context. Unpredictable IDs only reduce guessing risk; they do not replace authorization checks.

### 12.2. Storage and Data Deletion

`ChatMemoryRepository` may contain names, emails, or business content. Establish retention/deletion policies, restrict access to the data store, and limit content logging. If caches, summaries, or a Vector Store are also used, deleting messages from `ChatMemoryRepository` does not automatically delete copies elsewhere.

### 12.3. Concurrent Requests Writing to the Same Conversation

Two concurrent requests updating the same conversation ID can result in unexpected message ordering or lost updates, depending on the repository and write strategy. Identify the application's consistency requirements and apply appropriate synchronization or transactions.

### 12.4. Controlling Tokens and Latency

The Advisor improves context-aware responses, but adding more messages to prompts can increase costs. `maxMessages` is a limit on message count; you still need to monitor tokens, latency, answer accuracy, and the number of messages actually sent.

## 13. Hands-On Exercises

### Exercise A — Build a Complete ChatMemory and Advisor

Create an in-memory repository, create `MessageWindowChatMemory` with `maxMessages(12)`, then initialize `MessageChatMemoryAdvisor.builder(chatMemory).build()`. Attach the Advisor to `ChatClient` and execute two turns using the same ID: turn 1 contains the “35 minutes” fact, and turn 2 asks about the duration.

**Pass criteria:** `ChatClient` successfully invokes the model; the fact appears in the managed message list; no manual history concatenation is needed in each prompt call.

### Exercise B — Separate Conversation IDs

Create two distinct IDs, and pass study code `Q7M-42` only into ID A. Ask about that code in ID B. Read `chatMemory.get(A)` and `chatMemory.get(B)` to compare.

**Pass criteria:** no history cross-contamination between A and B; understand how a single repository can hold multiple conversations.

### Exercise C — Test Misconfigurations

Omit the `ChatMemory.CONVERSATION_ID` parameter on a request and observe the Advisor error. Next, try passing the ID via a `{conversationId}` template variable in the user message and explain why the Advisor still lacks the context key.

**Pass criteria:** identify the exact API required to pass the ID and describe the difference between the Advisor context and a prompt template.

### Exercise D — Persistence and Windowing

Replace the in-memory repository with a properly configured JDBC repository, restart the service, and reuse the same ID to read back history. Then set a small `maxMessages` limit, run multiple turns, and inspect older facts.

**Pass criteria:** distinguish persistence across restarts from the scope of history actually provided to the model.

### Self-Check Questions

1. What is the argument to `MessageChatMemoryAdvisor.builder(...)`? Why isn't a repository passed directly?
2. What happens when `ChatClient` has an Advisor attached, but no conversation ID is provided?
3. Why must the same ID be used across turns of a conversation?
4. Does `maxMessages(12)` mean keeping 12 turns or 12 tokens?
5. What changes when replacing `InMemoryChatMemoryRepository` with `JdbcChatMemoryRepository`?
6. Does `MessageChatMemoryAdvisor` automatically perform semantic retrieval through a Vector Store?
7. Why shouldn't `ChatMemory` be used as a full transcript archive for auditing?
8. For Spring AI 2.1.0 and later, why should Session Memory be considered?

## 14. Migration Path to Session Memory

According to Spring AI 2.1.0 documentation, `ChatMemory`, `ChatMemoryRepository`, and `MessageChatMemoryAdvisor` are deprecated and slated for removal in 3.0.0. **Session Memory** organizes conversation data as an append-only event log, while prompt construction takes an appropriate view of that log. This architecture decouples history storage from context windowing.

Mapping table:

| Traditional Chat Memory | Session Memory |
|---|---|
| `MessageChatMemoryAdvisor.builder(chatMemory)` | `SessionAdvisors.builder(sessionService)` |
| `ChatMemory.CONVERSATION_ID` | `MemoryAdvisor.CONVERSATION_ID` or `SessionAdvisors.session(id)` |
| `MessageWindowChatMemory.maxMessages` | Window on Advisor, `EventFilter.lastN`, or compaction |
| `chatMemory.get/add/clear` | `sessionService.getActiveMessages/appendMessage/delete` |
| `ChatMemoryRepository` | `SessionRepository` |

Guidance example:

~~~java
// In a project configured with sessionService using Session Memory.
ChatClient client = ChatClient.builder(chatModel)
    .defaultAdvisors(
        SessionAdvisors.builder(sessionService).build()
    )
    .build();

client.prompt()
    .user("Hello")
    .advisors(SessionAdvisors.session(conversationId))
    .call()
    .content();
~~~

This snippet illustrates the **new API line**; you need the appropriate version of the Session Memory dependency and a configured session service. Legacy chat memory stores do not automatically share tables or data with the new `SessionRepository`, so migrating an application with existing history requires a migration plan.

## 15. Summary

To create `MessageChatMemoryAdvisor`, first build a `ChatMemory`, typically using `MessageWindowChatMemory` paired with a `ChatMemoryRepository`. Then use **`MessageChatMemoryAdvisor.builder(chatMemory).build()`** and register the Advisor on `ChatClient` via `defaultAdvisors(...)`.

On each call, the application passes **`ChatMemory.CONVERSATION_ID`** into the Advisor context so the Advisor retrieves the right messages and updates memory. In production deployments, enforce ID-based authorization, choose an appropriate repository, and manage window limits, tokens, concurrency, and fact consistency. Long-term semantic memory requires a separate strategy, such as a Vector Store.

### References

- [Spring AI Reference — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): configuring `ChatMemory`, `MessageChatMemoryAdvisor`, conversation ID, and Session Memory.
- [Spring AI Reference — Chat Client](https://docs.spring.io/spring-ai/reference/api/chatclient.html): attaching Advisors to `ChatClient` and executing requests.
- [Spring AI Reference — Advisors](https://docs.spring.io/spring-ai/reference/api/advisors.html): execution ordering and built-in Advisors.
- [Spring AI Reference — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html): interaction between Memory Advisors and the tool-calling loop.
- [Spring AI Reference — Upgrade Notes](https://docs.spring.io/spring-ai/reference/upgrade-notes.html): behavior and API changes across upgrades.
