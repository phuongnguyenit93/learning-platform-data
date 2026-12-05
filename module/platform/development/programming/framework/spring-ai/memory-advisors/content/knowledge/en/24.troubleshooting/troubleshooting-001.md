# Model Forgets Information Even Though the Application Has a Memory Advisor Attached

## 1. Symptoms and Objectives

A Java learning assistant uses `ChatClient` and `MessageChatMemoryAdvisor`. The learner sends two turns:

~~~text
Turn 1: "I only have 35 minutes each evening to study Java."
Turn 2: "How many minutes should I spend studying tomorrow?"
Assistant: "You can study for about an hour each evening."
~~~

The user says the model “forgets” even though the code has a Memory Advisor attached. However, there are at least four completely different root causes: **not writing**, **not reading**, **not injecting history into the prompt**, or **the model has the history but still answers incorrectly**.

This lesson belongs to the **Troubleshooting** chapter of the **SPRING_AI_MEMORY_ADVISORS** module. Its scope covers `ChatMemory`, `ChatMemoryRepository`, `ChatClient` Advisors, context windows, semantic memory via Vector Store, privacy, cost, and consistency.

After this lesson, you will be able to:

1. Verify that the Memory Advisor is on the **exact ChatClient serving the request**.
2. Trace `conversationId` from the API to the Advisor and repository.
3. Distinguish evicted messages from unsaved ones, as well as missing data from backend failures.
4. Inspect what the model actually receives instead of only looking at the UI or repository.
5. Understand streaming cancellation, tool loops, context budgets, semantic retrieval, and multi-instance cases.
6. Implement diagnostic probes without exposing raw prompts, PII, or secrets.
7. Write tests with synthetic markers and runbooks to isolate bugs reliably.

> **Version note:** The main examples use Spring AI 1.x/2.1.x with `ChatMemory` and `MessageChatMemoryAdvisor`. Starting in **2.1.0**, the ChatMemory API, repositories, and MessageChatMemoryAdvisor are marked *deprecated*, with migration guidance toward **Session Memory**. `VectorStoreChatMemoryAdvisor` is not deprecated. Always verify the exact version when checking Advisor or repository behavior.

## 2. Chat Memory vs. Chat History

Fundamentally, LLMs **do not automatically remember previous model calls**. The application must send the required context again on each new call.

| Concept | Function | Diagnostic implication |
|---|---|---|
| `ChatMemory` | Selects messages still useful for the current prompt | May intentionally evict old facts |
| `ChatMemoryRepository` | Saves/reads messages by conversation ID | May use RAM, JDBC, or another backend |
| Chat history/transcript | UI history or full conversation log | Messages visible in the UI **do not mean** the LLM sees them |
| `MessageChatMemoryAdvisor` | Loads memory and adds typed messages to `ChatClient`; updates memory | Only applies to requests going through the Advisor |
| `VectorStoreChatMemoryAdvisor` | Retrieves memory by similarity and injects it into system context | Does not guarantee every fact is always retrieved |
| Knowledge RAG | Retrieves documents from a `VectorStore` | Not the user's conversation history |
| Session Memory 2.1+ | Event log and context view | Old events may exist in the log but **not in the active view** |

**Rule:** do not conclude “memory is broken” just because the model fails to repeat a detail shown in the UI.

## 3. Four Layers That Cause Forgetting

~~~mermaid
flowchart TD
    U["User request"] --> API["API + authorization"]
    API --> CLIENT["ChatClient has Advisor?"]
    CLIENT --> MEMORY["ChatMemory.get(conversationId)"]
    MEMORY --> REPO[("ChatMemoryRepository")]
    REPO --> WINDOW["Window / turn boundary"]
    WINDOW --> PROMPT["Prompt after Advisor"]
    PROMPT --> MODEL["ChatModel"]
    MODEL --> RESPONSE["Assistant response"]
    RESPONSE --> SAVE["Memory update/commit"]
    SAVE --> REPO
~~~

| Layer | Symptom | What to verify |
|---|---|---|
| **Write** | Turn A does not exist in memory after the response | Did the Advisor write it, or was there an error/timeout/cancel? |
| **Read** | Turn A is in the store, turn B gets an empty history | Different ID, different repository, or different partition? |
| **Prompt assembly** | Memory reads correctly, but the model prompt lacks A | Advisor order, different Client, transformer dropping messages? |
| **Model inference** | Prompt contains A, yet the model still answers wrong | Conflicting instructions, stale data, overly long prompt, model? |

The most effective isolation technique is using a **non-sensitive marker** in a test environment:

~~~text
Turn A: "The synthetic lesson code is COURSE_LIMIT_35_MIN."
Turn B: "Repeat the exact lesson code I just provided."
~~~

After turn A, inspect memory; before turn B, inspect the payload the model receives. Never use real emails, identification numbers, or credentials for debugging.

## 4. Short Decision Tree Before Changing Code

~~~mermaid
flowchart TD
    START["Model answers old fact incorrectly"] --> A{"Does memory.get(id) contain the fact?"}
    A -->|No| B{"Are ID, repository, write status correct?"}
    B -->|No| FIX1["Fix scope/commit/backend"]
    B -->|Yes| EVICT["Check eviction, clear, TTL, cancel"]
    A -->|Yes| C{"Does request B go through the Advisor?"}
    C -->|No| FIX2["Fix ChatClient/Advisor wiring"]
    C -->|Yes| D{"Does model prompt contain the fact?"}
    D -->|No| FIX3["Check order and prompt mutation"]
    D -->|Yes| F{"Is the fact accurate and still valid?"}
    F -->|No| FIX4["Handle summary/conflicting sources"]
    F -->|Yes| FIX5["Evaluate model and instructions"]
~~~

If a repository read/write error occurs, **never turn the exception into an “empty history”**; that is an outage, not a fresh conversation.

## 5. Verifying the Right ChatClient Has the Advisor Attached

### 5.1. Basic Configuration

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
class MemoryChatConfig {

    @Bean
    ChatMemory chatMemory(ChatMemoryRepository repository) {
        return MessageWindowChatMemory.builder()
            .chatMemoryRepository(repository)
            .maxMessages(20)
            .build();
    }

    @Bean
    ChatClient memoryChatClient(ChatModel model, ChatMemory memory) {
        return ChatClient.builder(model)
            .defaultAdvisors(
                MessageChatMemoryAdvisor.builder(memory).build()
            )
            .build();
    }
}
~~~

This example creates a client with memory; it **does not prove** the controller is injecting the right bean. If there are multiple ChatClients, use `@Qualifier`:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Service;

@Service
class LessonChatService {
    private final ChatClient client;

    LessonChatService(
            @Qualifier("memoryChatClient") ChatClient client) {
        this.client = client;
    }
}
~~~

Check every endpoint: some places use `chatClient.prompt()`, while others call `chatModel.call(...)` directly. **ChatModel does not automatically run Advisors attached to another ChatClient**.

### 5.2. Mistake: Creating a New Memory per Request

~~~java
// WRONG if executed again inside each HTTP handler:
ChatMemory temporary = MessageWindowChatMemory.builder().build();
ChatClient perRequest = ChatClient.builder(model)
    .defaultAdvisors(
        MessageChatMemoryAdvisor.builder(temporary).build()
    )
    .build();
~~~

Two HTTP requests create two separate in-memory repositories. They share the same `conversationId` but do not share the same data. Choose a shared memory/repository bean or a persistent backend.

If using Spring Boot auto-configuration, verify which bean is actually selected rather than relying on the starter name. `ChatClient.Builder` may be auto-configured, but that **does not mean every built ChatClient has a Memory Advisor attached**.

## 6. Verifying Conversation ID — The Most Common Mistake

Spring AI requires an explicit ID parameter for Memory Advisors; starting in **1.0.8** there is no default conversation ID. A missing value may throw `IllegalArgumentException`, whereas a **different ID on each turn** is still valid and starts a new memory scope on every turn.

~~~java
import org.springframework.ai.chat.memory.ChatMemory;

String conversationId = "student-17:java-lesson-003";

String answerA = chatClient.prompt()
    .user("My synthetic lesson code is COURSE_LIMIT_35_MIN.")
    .advisors(a -> a.param(
        ChatMemory.CONVERSATION_ID, conversationId))
    .call()
    .content();

String answerB = chatClient.prompt()
    .user("Repeat the lesson code I just mentioned.")
    .advisors(a -> a.param(
        ChatMemory.CONVERSATION_ID, conversationId))
    .call()
    .content();
~~~

In Spring AI 2.1, `MemoryAdvisor.CONVERSATION_ID` can be used for the same context key.

**Do not confuse Advisor context with prompt template variables:**

~~~java
// WRONG: "id" is only substituted into the user string, not used to select memory scope.
chatClient.prompt()
    .user(u -> u.text("Conversation: {id}")
        .param("id", conversationId))
    .call()
    .content();
~~~

If you only pass the template variable `id`, the Memory Advisor still lacks `ChatMemory.CONVERSATION_ID`.

| Cause | Result | Fix |
|---|---|---|
| `UUID.randomUUID()` per request | Two turns write to two IDs | Create ID when opening conversation, reuse it |
| Using `requestId` instead of `conversationId` | Each request becomes a separate conversation | Distinguish attempt/request from conversation |
| Generating a new ID on every page refresh | Cannot read prior history | Manage ID in valid application state |
| Different canonical IDs across pods | Different partition/namespace | Normalize consistently on the server |
| Changing tenant/user when building key | ID points to a different store | Bind ID to owner, verify scope |
| One shared `default` ID for everyone | Mixes conversations, data leak risk | Partition by user and conversation |
| Using someone else's ID without authorization | History leakage | Block before the Memory Advisor |

Conversation ID is a **lookup key**, not proof of access permission. The API layer must authenticate the actor and check owner/tenant before allowing history reads.

## 7. Verifying the Repository and Environment Configuration

`MessageWindowChatMemory` uses `ChatMemoryRepository` to store data. Spring AI can auto-configure `InMemoryChatMemoryRepository` when no other repository exists, so “works fine locally then forgets after deploy” is a signal to check the backend.

| Repository | After restart | Across multiple JVMs/pods | Things to check |
|---|---|---|---|
| In-memory | Data lost | Not automatically shared | Creating new RAM beans? Different pod? |
| JDBC | Preserved if committed | Can share a DB | Datasource, schema, transaction |
| Redis/NoSQL | Depends on TTL and config | Depends on cluster/namespace | Key prefix, TTL, serialization |
| Session Memory | Follows repository/session store | Depends on implementation | Session ID, event log, active view |
| Vector Store semantic memory | Follows index and policy | Depends on collection | Embedding, filter, similarity, consistency |

Quick questions:

1. Do `ChatClient` and the diagnostics code actually use **the same ChatMemory/repository bean**?
2. Do `test/dev/prod` profiles use different connections?
3. Are there multiple `DataSource`s or different schemas?
4. Does restarting an instance wipe the data?
5. Does the load balancer route request B to another pod with its own RAM?
6. Is there a TTL, a history cleanup scheduler, a `clear(id)` call, or a DELETE running concurrently?
7. Did you switch from traditional ChatMemory to Session Memory without migrating existing data?

**Spring AI 2.1 stores ChatMemory and Session Memory in separate tables**: simply switching the Advisor to Session Memory does not automatically make history from the old ChatMemory table appear in an active session.

## 8. Comparing Memory View vs. Repository — Don't Look at the UI

In tests or an **authorized** diagnostics endpoint, read data through the `ChatMemory` attached to the Advisor and its corresponding repository:

~~~java
import java.util.List;
import org.springframework.ai.chat.messages.Message;

List<Message> contextView = chatMemory.get(conversationId);
List<Message> stored =
    repository.findByConversationId(conversationId);

// Only use counts and roles for production telemetry.
int viewCount = contextView.size();
int storedCount = stored.size();
~~~

Do not expose public diagnostic endpoints that call `findConversationIds()` or read memory for arbitrary client-supplied IDs.

| View | Repository | Investigation direction |
|---|---|---|
| Has marker A | Has marker A | Save path works; inspect request B |
| Missing A | Missing A | Write failure, wrong ID, eviction, clear, TTL |
| Missing A | Has marker A | View/filter/window, different backend/instance, cache |
| Has marker A | Missing A | Reading wrong repository, snapshot, timing |
| Throws exception | Unknown | Outage, schema, auth, serialization; do not treat as EMPTY |

**ChatMemory is not a full transcript.** With `MessageWindowChatMemory`, evicting old messages can overwrite the stored state in the repository. Do not assume increasing `maxMessages` later will recover already evicted data.

### 8.1. Utility Measuring Only Roles and Counts

~~~java
import java.util.List;

import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.messages.Message;

public final class MemoryStatsProbe {

    public record Stats(int total, long user, long assistant) {}

    public static Stats inspect(ChatMemory memory, String authorizedId) {
        List<Message> messages = memory.get(authorizedId);

        long users = messages.stream()
            .filter(m -> m.getMessageType().name().equals("USER"))
            .count();

        long assistants = messages.stream()
            .filter(m -> m.getMessageType().name().equals("ASSISTANT"))
            .count();

        return new Stats(messages.size(), users, assistants);
    }

    private MemoryStatsProbe() {}
}
~~~

`authorizedId` is only meaningful when **the caller has already been authorized by the server**. The utility does not authorize on its own; it should not print message text or use raw IDs as metric labels.

## 9. MessageWindowChatMemory and Turn-Boundary Eviction

`MessageWindowChatMemory` keeps up to **20 messages** by default, configurable via `maxMessages(int)`. A **message** is not the same as a **turn**; a turn with tool calling can consist of multiple messages.

In Spring AI 2.1, when eviction is needed, the window retains `SystemMessage` and trims **whole turns** so a tool response is never separated from its tool call. Because of this, `maxMessages=5` may end up keeping only **4 messages**.

~~~text
maxMessages = 5

Turn 1: User Q1, Assistant A1
Turn 2: User Q2, Assistant A2
Turn 3: User Q3, Assistant A3

If taking literally the last 5 messages: A1, Q2, A2, Q3, A3
-> Starts with Assistant A1 missing its question.

Turn-boundary eviction:
-> Keeps Q2, A2, Q3, A3 (4 messages).
~~~

When the window is smaller than a turn with many tool messages, all non-system messages can be dropped to preserve boundaries. Therefore, a `maxMessages` setting that seems “enough for 8 messages” does not guarantee keeping 4 intact turns.

**Diagnosis:** add turns with synthetic data and inspect `chatMemory.get(id)` after each turn. If the older turn's marker is dropped according to policy, this is a **configured limit**, not DB corruption.

### 9.1. Adjusting to Avoid Forgetting Key Facts

- Increase `maxMessages` selectively if the token budget allows.
- Summarize goals, decisions, constraints, and exceptions; preserve provenance/version.
- Use a Vector Store to retrieve older facts semantically, with proper scope filters.
- With Spring AI 2.1+, consider Session Memory with separate event log and context view.

Do not keep unbounded history in the prompt: it raises cost, introduces conflicting information, and risks exceeding the context limit.

## 10. Memory Has the Data, Yet the Model Still Doesn't See It

If `chatMemory.get(id)` contains the marker but the answer is still wrong, check prompt assembly:

1. Did the request go through the **right `ChatClient`** with the Memory Advisor attached?
2. Did any custom Advisor build a new `Prompt` and forget to copy history?
3. Did `getOrder()` cause Advisors that retrieve or modify the prompt to run in an unexpected order?
4. Did oversized RAG or tool outputs drown out older facts?
5. Does the model/provider support the message types sent by the Advisor?
6. Is manual logic constructing a prompt solely from the current user message?
7. Is a token limit or compaction trimming facts before calling the model?

### 10.1. Advisor Order

Spring AI executes requests in ascending `getOrder()` order; lower numbers run **earlier on the request path**, and later on the response path. Two Advisors with the same order have no guaranteed relative ordering. A custom Advisor might unintentionally strip the history inserted by the Memory Advisor.

Inspect the actual payload **at a fake ChatModel boundary** in tests rather than turning on raw prompt logging for real users.

### 10.2. Two Different Param Namespaces

~~~java
chatClient.prompt()
    .user(u -> u.text("Explain {topic}")
        .param("topic", "ChatMemory"))
    .advisors(a -> a.param(
        ChatMemory.CONVERSATION_ID, conversationId))
    .call()
    .content();
~~~

`.user(...param("topic"))` populates the **prompt template**. `.advisors(a -> a.param(...))` is the **Advisor context**. Confusing the two fails to provide the right conversation ID to memory.

### 10.3. Token Budget

~~~text
input request =
    system instructions
  + current UserMessage
  + history from ChatMemory
  + RAG documents
  + tool definitions / tool outputs
  + provider overhead
~~~

The model also needs room for output. `maxMessages` caps message count, **not token count**; RAG `topK` caps Document count, **not token count**. When prompts grow too large, analyze actual sizes and trimming order; never drop safety instructions just to make room.

## 11. Streaming: Seeing Chunks Does Not Mean Memory Was Written

With streaming, `ChatClient.stream().content()` returns a `Flux<String>`. A publisher executes only when subscribed; a stream cancelled mid-flight may not go through the same final assistant update path as a completed `call()`.

~~~java
import reactor.core.publisher.Flux;

Flux<String> chunks = chatClient.prompt()
    .user("Remember synthetic lesson code COURSE_LIMIT_35_MIN.")
    .advisors(a -> a.param(
        ChatMemory.CONVERSATION_ID, conversationId))
    .stream()
    .content();
~~~

Creating the `chunks` variable itself **proves neither** that the model processed the request nor that the Advisor saved it. In WebFlux, the framework subscribes when writing the HTTP response; if the client closes the tab or drops the connection, upstream may receive `cancel`.

### 11.1. Three Different Outcomes

| Case | Reactor | Possible impact on memory |
|---|---|---|
| Stream completes | `onComplete` | Advisor can finish saving user/assistant per implementation |
| Provider errors after a few chunks | `onError` | User may be saved while final assistant is not |
| User clicks Stop / network drops | `cancel` or I/O error depending on layer | No guarantee complete assistant was committed |

These behaviors **depend on version and Advisor placement**, so read the repository after each scenario in tests. Never assume history was updated just because text appeared in the UI.

~~~java
Flux<String> observed = chatClient.prompt()
    .user(question)
    .advisors(a -> a.param(
        ChatMemory.CONVERSATION_ID, conversationId))
    .stream()
    .content()
    .doOnError(error -> countModelStreamError())
    .doOnCancel(() -> countUserCancellation())
    .doFinally(signal -> recordTerminalSignal(signal));
~~~

`countModelStreamError`, `countUserCancellation`, and `recordTerminalSignal` are application metrics functions. Do not log raw chunks, prompts, or exception messages; do not block inside callbacks.

### 11.2. Anti-Patterns That Cause “Forgetting”

~~~java
// WRONG: returning Flux without anyone subscribing, then assuming memory was written.
Flux<String> flux = chatClient.prompt().user(question)
    .advisors(a -> a.param(ChatMemory.CONVERSATION_ID, id))
    .stream().content();

// WRONG: subscribing to log, then returning the same Flux for WebFlux to subscribe again.
flux.subscribe(System.out::println);
return flux;
~~~

Subscribing twice can cause the model/Advisor to run two independent turns, duplicating or corrupting data. For HTTP streaming, simply **return the publisher** and let the framework manage subscription. When logging is needed, use hooks that do not record content.

**Diagnostic tip:** replay the same two turns using `.call().content()` in a test. If non-streaming remembers properly while streaming forgets, investigate cancellation/finish reason, the HTTP adapter, and Advisor commit timing before rushing to replace the repository.

## 12. Tool Calling: Memory Advisor Does Not Save Every Intermediate Step

A commonly misunderstood bug:

~~~text
User: "Run the build status check tool."
Tool returns: "BUILD_STATUS=SUCCESS".
Final assistant: "The build succeeded."

Next turn User: "What detailed error code did the tool print?"
Assistant: "I do not have that information."
~~~

In Spring AI 2.1, `ToolCallingAdvisor` defaults to order `HIGHEST_PRECEDENCE + 300`; `MessageChatMemoryAdvisor` defaults to `HIGHEST_PRECEDENCE + 200`, meaning it sits **outside the tool loop**. The Memory Advisor saves only the initial user message and final assistant message; it **does not store intermediate tool calls/responses**.

Consequently, follow-up questions about raw tool JSON/logs may go unanswered even when memory works as designed. This is a **design boundary**, not evidence that the repository is dropping everything.

### 12.1. When You Need to Keep the Tool Transcript

Options:

1. Design the final assistant response to include a **summary of tool facts that actually need to be retained**, with clear source and status.
2. Persist the tool transcript in a separate event/audit store, then retrieve it with authorization when needed.
3. Use **Session Memory** for an event log and an active context view that supports tool messages.
4. If placing a Memory Advisor **inside the tool loop** in Spring AI 2.x, understand which message types the repository supports, Advisor ordering, and ToolCallingAdvisor's internal history.

**JDBC note:** Spring AI 2.1 documentation notes that `JdbcChatMemoryRepository` does not support tool-call messages; `AssistantMessage`s with tool calls and `ToolResponseMessage`s are filtered out on save, so they will not appear on read. These intermediate messages **cannot be salvaged merely by increasing `maxMessages`**.

Placing memory inside the tool loop at the wrong position can duplicate history or corrupt the prompt. In Spring AI 2.1, the auto-registered ToolCallingAdvisor handles internal history when it detects a Memory Advisor inside the loop; if configuring the tool Advisor manually, check `disableInternalConversationHistory()` for your exact API.

## 13. Semantic Memory: VectorStoreChatMemoryAdvisor Is Not Equivalent to Sequential History

`MessageChatMemoryAdvisor` relies on a sequential message window by ID and order. By contrast, `VectorStoreChatMemoryAdvisor` retrieves messages **by semantic similarity** and inserts results into system context. It does not guarantee the model always sees every detail previously spoken.

For example, suppose a learner previously said:

~~~text
Old turn: "On Friday evenings I only have 10 minutes; other evenings 35 minutes."
New turn: "Plan tomorrow evening."
~~~

If similarity search does not select the chunk containing the Friday exception, the model may output a 35-minute plan. This differs from a write failure in `MessageChatMemoryAdvisor`.

### 13.1. Vector Memory Diagnostic Checklist

| Question | How to check |
|---|---|
| Was the old turn **indexed**? | Check ingestion/write status and source ID in a test environment |
| Is the EmbeddingModel working properly? | Check errors/quota, embedding model, and dimension |
| Does the search use the right conversation/tenant filter? | Inspect the server-generated metadata filter |
| Is `topK` too small? | Test different K values, compare precision/recall |
| Has the recent content finished indexing? | Evaluate index lag / eventual consistency |
| Are there many duplicate or semantically close but irrelevant chunks? | Dedupe, rerank, attach provenance |
| Was old content deleted or expired by TTL? | Check retention and delete paths |
| Is a different Vector Store used upon deploy? | Compare collection/index, profile, embedding configuration |

In Spring AI versions supporting `VectorStoreChatMemoryAdvisor.TOP_K`, you can configure the result limit per request. However, a **larger K** does not guarantee selecting the right fact and can bloat prompt tokens. For mandatory facts, evaluate retrieval accuracy and decide whether recent memory or summaries should accompany it.

### 13.2. Do Not Confuse with QuestionAnswerAdvisor

`QuestionAnswerAdvisor` and `RetrievalAugmentationAdvisor` are RAG mechanisms for searching **knowledge documents**. If “Remember the study schedule I told you last week” is not in RAG documents, raising RAG's `topK` **will not** find chat history. Determine whether you intend to read message memory or knowledge documents.

**Data existing in the Vector Store does not mean a request retrieved it.** Inspect the retrieval pipeline, context augmentation, and authorization filters before blaming the model.

## 14. Session Memory 2.1+: Event Log May Be Complete While View Still Misses Details

Spring AI 2.1+ introduces `SessionAdvisors`, consisting of two Advisors:

- `SessionTurnAdvisor` operates per **ChatClient turn**, outside the tool loop; responsible for turn lifecycle and compaction.
- `SessionMemoryAdvisor` operates per **model round**, inside the tool loop; fetches the active view and saves relevant events.

Official-style configuration:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.session.advisor.SessionAdvisors;

// sessionService is a bean configured for Session Memory 2.1+.
ChatClient client = ChatClient.builder(chatModel)
    .defaultAdvisors(
        SessionAdvisors.builder(sessionService).build()
    )
    .build();

String answer = client.prompt()
    .user("Explain Session Memory.")
    .advisors(SessionAdvisors.session(sessionId))
    .call()
    .content();
~~~

**Note:** `SessionAdvisors` belongs to the `spring-ai-session-advisor` module in package `org.springframework.ai.session.advisor` in Spring AI 2.1.0. Do not assume `ChatMemory.get(id)` can inspect a Session Memory repository.

### 14.1. What to Check When Upgrading

1. Did you migrate from `MessageChatMemoryAdvisor` to the **complete Session Advisors pair**?
2. Does every request attach **`SessionAdvisors.session(sessionId)`** or the corresponding context key?
3. Does `SessionRepository` use the right datasource/schema?
4. Are older events still in the event log but excluded from the **active view** by `EventFilter.lastN`/compaction?
5. Is there a custom filter admitting only certain roles/message types into the active view?
6. Did compaction/summarization omit important exceptions or figures?
7. Is old data still sitting in `SPRING_AI_CHAT_MEMORY` without being migrated to Session Memory?

### 14.2. Distinguishing Events from Active View

~~~text
Session Event Log (more complete):
  Turn 1: study 35 minutes every evening
  Turn 2: Friday only 10 minutes
  Turn 3: ask about Java generics
  ...
  Turn 25: ask about study schedule

Active Prompt View (after window/compaction):
  Summary: "Study 35 minutes every evening"
  Turn 23...
  Turn 24...
  Turn 25...
~~~

If the summary drops the **Friday 10 minutes** exception, the model can answer wrongly even though the log is intact. This is a **compaction/view quality issue**, distinct from a repository failing to save.

**Do not claim Session Memory automatically guarantees the model remembers every detail accurately.** Event log and view are two separate layers; evaluate summaries, provenance, versioning, and token budgets.

## 15. Concurrent Requests and Lost Updates

Two HTTP requests with the same conversation ID can run concurrently:

~~~mermaid
sequenceDiagram
    participant A as Request A
    participant R as Repository
    participant B as Request B
    A->>R: Read history H0
    R-->>A: H0
    B->>R: Read history H0
    R-->>B: H0
    A->>A: Call model, produce A1
    B->>B: Call model, produce B1
    A->>R: saveAll(H0+A1)
    B->>R: saveAll(H0+B1)
    Note over R: Later writer can overwrite A1
~~~

In the traditional API, `ChatMemoryRepository.saveAll(id, messages)` **replaces the message list**, rather than performing an append with an expectedVersion. Having a transactional repository or thread-safe map does not by itself solve the **read → model → write** cycle across two requests.

### 15.1. Diagnosis

- Fact A **was present right after turn A**, then vanished after B finished?
- Are two requests with the same ID active in attempt logs?
- Did two pods read/write the same history snapshot?
- Is there an unconditional retry around the entire `ChatClient.call()`?
- Did a DELETE or `clear(id)` request run while generation was in progress?

### 15.2. Remediation

- Serialize **the entire turn per conversation ID**.
- On a single JVM, a per-ID lock may suffice; across multiple instances, use queues, durable ownership/leases, and appropriate fencing.
- Do not acquire a `ReentrantLock` and `unlock` on a different Reactor thread; streaming needs an async permit/queue held until complete/error/cancel.
- Use attempt IDs, idempotency keys, and backend versioning/CAS where available.
- With Session Memory, `SessionRepository.appendEvents(..., expectedVersion)` detects event version conflicts, though serialization is still needed if turn B must **see** A before the model answers.

**Do not blindly retry the whole turn on commit conflict:** the model and tools may already have caused side effects, cost, and a different answer. Inspect state first before deciding to regenerate or reject.

## 16. User Deletion, TTL, or Retention Causing Memory to “Forget”

Cases unrelated to an Advisor bug:

- The backend configures a TTL (e.g., Redis/Cassandra) and messages expired.
- A scheduler purged old conversations.
- The user switched accounts/tenants and no longer has access to the conversation.
- `chatMemory.clear(id)` was called on session close, even though the product expected continuation the next day.
- The UI created a new conversation while still displaying old transcripts from frontend cache.
- A DELETE operation completed, yet the client kept sending the old conversation ID.
- Outbox/Vector Store was purged by a separate retention policy out of sync with ChatMemory.

**Never disable authorization checks or restore deleted data to “fix forgetting”.** Once data has expired or been legitimately deleted, the assistant must reflect that context is gone; start a new conversation when permitted.

### 16.1. Race Between DELETE and Streaming

~~~text
T1: Assistant is streaming.
T2: User deletes the conversation.
T3: Repository deletes the data.
T4: Old stream completes, Advisor calls saveAll on the conversation ID again.
~~~

This can cause deleted history to **reappear**. Track `DELETING/DELETED` states and fence stale writers; the DELETE API must coordinate with per-conversation-ID serialization. Never put memory deletion into `doFinally` after every successful request.

## 17. Privacy and Observability Boundaries

Diagnosing “forgetting” requires metrics, not necessarily viewing real chat content. The following logs are dangerous:

~~~java
// DO NOT DO THIS in production:
log.info("chat history={}", chatMemory.get(id));
log.info("prompt={}", request);
log.debug("assistant response={}", response);
~~~

Better:

~~~text
operation=memory.read
result=success
message_count=8
role_user_count=4
role_assistant_count=4
window_limit=20
instance_group=chat-service
trace_id=<opaque id>
~~~

Do not use raw `conversationId` as a metric label; it creates high cardinality and leaks identifiers. Do not log exception messages or stack traces containing payloads before redaction.

Per Spring AI Observability documentation, logging **prompt/completion content is off by default**. A few properties to verify:

~~~yaml
spring:
  ai:
    chat:
      client:
        observations:
          log-prompt: false
          log-completion: false
      observations:
        log-prompt: false
        log-completion: false
~~~

Setting these to false does not automatically disable HTTP access logs, gateway/APM capture, custom Advisor logging, or tool result logs. When you must inspect actual content, use **synthetic canary data in an isolated test environment** rather than enabling raw production prompts.

### 17.1. Diagnostics Must Enforce Authorization Too

A debug endpoint exposing `GET /conversation/{id}/memory` creates a vulnerability if it skips owner/tenant verification. In multi-user products, grant authorized engineers only the metadata they need, with auditing, time limits, and no open endpoint to read arbitrary conversation IDs.

## 18. 10-Minute Verification Runbook in Order

Follow this order for an incident unrelated to deletion/retention permissions:

| Step | Check | If it fails |
|---:|---|---|
| 1 | Verify actor owns ID; ID matches between A and B | Fix ID lifecycle/permissions |
| 2 | Confirm endpoint B uses the right ChatClient bean | Fix `@Qualifier`, wiring, remove stray ChatModel path |
| 3 | Confirm ChatClient has `MessageChatMemoryAdvisor` | Add the right Advisor in the builder |
| 4 | Inspect the actual repository backend | Fix RAM vs. JDBC/profile/schema/pod |
| 5 | After turn A, safely read `ChatMemory.get(id)` | Investigate write, cancel, eviction, clear |
| 6 | Before turn B, read the same ID from the same backend | Investigate ID change, TTL, persistence, wrong instance |
| 7 | Compare `maxMessages` and the turn position of the fact | Widen window or add summary/semantic retrieval |
| 8 | Use a fake model/trace test to inspect the real prompt | Check Advisor order, prompt mutation, tokens |
| 9 | If using tools/vector/session, check that mechanism | Tool transcript, similarity, active view/compaction |
| 10 | Test two turns on one ID and concurrent turns | Add regression tests, metrics, ownership |

**When the repository is unavailable**, report the retrieval failure clearly rather than “fixing” it by returning an empty history. **When data was deleted on request**, do not restore it just to test.

### 18.1. Symptoms That Isolate the Layer Immediately

- “Lost after restart” → in-memory/default repository or migration.
- “Lost only on one pod” → instance-local store / mismatched config.
- “Lost after 10–20 messages” → `maxMessages`/turn-boundary eviction.
- “Lost only when stream is Stopped” → cancellation/commit path.
- “Lost only tool JSON data” → default memory outside tool loop or repository filter.
- “Data is in store but model doesn't see it” → wrong ChatClient, order, or prompt view.
- “Forgotten only on indirect questions” → vector similarity/topK/filter.
- “Lost on 2 concurrent requests” → lost update / sequencing.
- “Empty memory right after 2.1 upgrade” → ChatMemory not migrated to Session Memory.
- “UI shows history but model doesn't know it” → transcript differs from active memory.

## 19. JUnit: Verifying Window and Conversation Isolation Without a Real Model

Start at `ChatMemory` to separate storage/window bugs from the model:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.memory.repository.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.UserMessage;

class ChatMemoryRegressionTest {

    @Test
    void sameConversationCanReadPreviousTurn() {
        ChatMemory memory = MessageWindowChatMemory.builder()
            .chatMemoryRepository(new InMemoryChatMemoryRepository())
            .maxMessages(8)
            .build();

        String id = "course-test-001";

        memory.add(id, List.of(
            new UserMessage("COURSE_LIMIT_35_MIN"),
            new AssistantMessage("Code received.")
        ));

        List<Message> messages = memory.get(id);

        assertEquals(2, messages.size());
        assertEquals("COURSE_LIMIT_35_MIN",
            messages.get(0).getText());
    }

    @Test
    void differentConversationDoesNotShareMemory() {
        ChatMemory memory = MessageWindowChatMemory.builder()
            .chatMemoryRepository(new InMemoryChatMemoryRepository())
            .maxMessages(8)
            .build();

        memory.add("course-A", new UserMessage("ONLY_A"));

        assertTrue(memory.get("course-B").isEmpty());
    }

    @Test
    void removesOldWholeTurnWhenWindowExceeded() {
        ChatMemory memory = MessageWindowChatMemory.builder()
            .chatMemoryRepository(new InMemoryChatMemoryRepository())
            .maxMessages(5)
            .build();

        String id = "course-window";

        memory.add(id, List.of(
            new UserMessage("Q1"),
            new AssistantMessage("A1"),
            new UserMessage("Q2"),
            new AssistantMessage("A2"),
            new UserMessage("Q3"),
            new AssistantMessage("A3")
        ));

        List<Message> kept = memory.get(id);

        // With Spring AI 2.1 turn-boundary behavior:
        assertEquals(4, kept.size());
        assertEquals("Q2", kept.get(0).getText());
    }
}
~~~

**The last test depends on version:** if using an older Spring AI with a different eviction policy, verify the implementation. Still, it is a useful regression test to avoid confusing `maxMessages` with turn count.

### 19.1. Integration Testing ChatClient + Advisor

Add a **fake ChatModel** supporting `call()` in the test environment (no API key needed), configure ChatClient with the Memory Advisor and the same repository:

1. Turn 1 sends `COURSE_LIMIT_35_MIN`, fake model returns any reply.
2. Verify `chatMemory.get(id)` contains the new messages.
3. Turn 2 uses the **same ID**.
4. Fake model records **indices, roles, and synthetic markers** in the received `Prompt` so the test asserts history is present.
5. Try changing the ID: the marker must not appear.
6. Try removing the Advisor: the marker must not be sent to the model automatically.
7. Try a small `maxMessages`: old markers are evicted according to policy.
8. Try provider error/stream cancel: inspect the repository according to the real lifecycle.

**Do not only assert that the model echoes the marker**, because real models are stochastic. Assert the actual payload reaching the model first, then evaluate phrasing quality.

## 20. JUnit: Proving Lost Updates and Wrong IDs in the Application

A race bug can be reproduced without a real model using a fake repository that stores snapshots:

~~~text
1. Stored history = H0.
2. Worker A reads H0; Worker B also reads H0.
3. A prepares H0 + A.
4. B prepares H0 + B.
5. A saveAll(H0 + A).
6. B saveAll(H0 + B).
7. Final repository only has H0 + B.
~~~

To fix this, serialize the **read → process → write** cycle per conversation ID, not just the lock around `saveAll`. Across multiple JVMs, local `synchronized` or `ReentrantLock` is insufficient.

Recommended regression tests:

| Test | Evidence to verify |
|---|---|
| Same ID, same repository | Turn B reads A's data after commit |
| Different ID | No cross-scope memory leakage |
| Same ID, different JVM | Persistent backend truly shares data |
| Parallel turns | No lost updates or unexpected reordering |
| Retry after timeout | Model/tools not unintentionally called twice |
| DELETE during stream | No messages written back after delete |
| Large raw tool output | Default Advisor does not duplicate tool JSON into memory |
| Session compaction | Key exceptions/figures remain in active view |
| Vector recall | Right tenant, source, similarity, and topK |
| Memory storage failure | Reports error, does not treat as “new conversation” |

## 21. Memory Is Complete, Yet the Model Reasons Incorrectly

Only once you prove the data **is already in the model prompt** should you focus on model behavior:

### 21.1. Old Data Contradicts Newer Facts

~~~text
Turn 1: "I study 30 minutes each evening."
Turn 5: "Starting next week, I'll study 45 minutes."
Turn 6: "How long do I study?"
~~~

If the prompt contains both values without indicating “which week is current”, the model may pick the wrong one. Handle this with summaries/metadata carrying **effective timestamps** and rules when the user updates facts.

### 21.2. Ambiguous Reference in Question

“Is that still the same?” can refer to multiple entities. Do not treat every clarifying question from the model as forgetting. When an important detail is ambiguous, asking the user may be better than guessing.

### 21.3. History Has Too Much Noisy Content

If RAG or a tool returns 100 KB of logs and many similar documents, short facts in history are easily buried. Use token limits, source filtering, deduplication, and short verified summaries rather than just raising `maxMessages`.

### 21.4. Model/Provider Does Not Support All Roles or Context

`MessageChatMemoryAdvisor` passes history as typed messages. Some models/providers have specific constraints on roles, tool messages, or length. If a model does not support a format, check the adapter and request errors; do not convert sensitive data into system prompt text or strip role boundaries.

**There is no guarantee an LLM will always extract every detail it saw.** Production designs should keep a structured source of truth for critical decisions instead of forcing the model to recall accurately from long history.

## 22. Cause → Evidence → Fix Matrix

| Symptom | Confirming evidence | Fix direction |
|---|---|---|
| Every question acts like a new chat | Different ID or new repo per request | Keep stable ID, fix bean lifecycle |
| Lost after restart | In-memory repo, no persistent records | Pick JDBC/session store, check config |
| Lost after multi-pod deploy | Pods use separate maps | Use shared backend with proper tenant isolation |
| Data in repo but missing from prompt | Different Client, order, or prompt mutation | Trace exact ChatClient path / fake model |
| Old facts lost after several turns | Small `maxMessages` or compaction | Window/summarization/semantic memory |
| New turn misremembers after tool calling | Tool results not saved in default memory | Summarize tools in final reply or session events |
| Lost only when streaming | Cancel, error, missing finish/commit | Test streaming lifecycle |
| Forgotten only on concurrent turns | `saveAll` lost update | Serialize per conversation, version control |
| Vector Store has data but no recall | filter/topK/similarity/index lag | Test retrieval and permissions |
| Empty memory after 2.1 upgrade | ChatMemory and Session use different stores | Migrate data, update API properly |
| Memory has marker but LLM doesn't mention it | Model reasoning or context overload | Prompt/evaluation and structured data |
| One user “remembers” another user's facts | Shared ID or missing authorization | Isolate tenants and enforce access control |
| Answer visible in UI but storage is empty | UI transcript out of sync with memory | Distinguish UI store from commit status |
| Backend timeout makes history look “empty” | Exception caught and `List.of()` returned | Classify UNAVAILABLE, fail safely |

## 23. Hands-On Exercises

### Exercise A — Find the Conversation ID Bug

Create a demo endpoint using `UUID.randomUUID()` per request, then replace it with an ID created once per conversation. Send two turns with a synthetic marker and compare memory views.

**Pass criteria:** pinpoint where the new ID was generated and explain why both turns returned HTTP success without sharing history.

### Exercise B — Window Eviction

Create `MessageWindowChatMemory` with `maxMessages(5)`, add three turns `Q1/A1, Q2/A2, Q3/A3`. Read `get(id)`, and record the message count and evicted facts.

**Pass criteria:** do not confuse `maxMessages` with `maxTurns`; explain turn boundaries.

### Exercise C — RAM vs. Persistent

Run a test with `InMemoryChatMemoryRepository` and instantiate a new memory to simulate a restart. Compare with a persistent JDBC repository test configured in an isolated environment.

**Pass criteria:** understand storage scope and never assume persistence across two JVMs just because they share a conversation ID.

### Exercise D — Tool Calling

Have a mock tool return `BUILD_STATUS=SUCCESS` along with a long log. After the tool loop, read message memory and verify whether the raw tool response was stored. Then try Session Memory in a supported environment.

**Pass criteria:** distinguish “assistant returns summary” from “storing the full tool transcript”, avoiding dumping huge JSON unconditionally into memory.

### Exercise E — Streaming Cancel

Use a fake streaming model to emit two chunks and then cancel/error. Inspect memory after the stream stops and compare against a successful `call()`.

**Pass criteria:** never assume the assistant message committed just because a stream emitted a few chunks.

### Exercise F — Vector Semantic Recall

Index synthetic messages containing the exception “Friday 10 minutes”, then query using two different phrasings. Observe filters, `topK`, and result provenance; ensure no other tenant's data enters results.

**Pass criteria:** demonstrate that similarity retrieval can miss a document even when it exists.

### Exercise G — PII-Free Diagnostics

Design a dashboard containing only safe request trace IDs, message counts, role counts, store type, latency, errors, eviction, and last commit status. Use a synthetic canary in a test environment to inspect prompts.

**Pass criteria:** isolate the failing layer from the dashboard without exposing raw prompts/responses in production.

### Self-Check Questions

1. Why don't LLMs remember previous model calls if the application doesn't resend context?
2. What is the difference between ChatMemory, ChatMemoryRepository, and a transcript?
3. Why does having a `ChatMemory` bean not prove an endpoint ran the Memory Advisor?
4. Where must `ChatMemory.CONVERSATION_ID` be passed?
5. Why doesn't a `{id}` template variable replace the Advisor context param?
6. Why does an in-memory repository forget after a restart or pod change?
7. Does `maxMessages(20)` mean 20 messages or 20 turns?
8. Why can turn-boundary eviction leave fewer messages than max?
9. When should you use summaries/semantic memory instead of only increasing the window?
10. Does the default Memory Advisor save detailed tool-call responses?
11. Does the traditional JDBC repository support all tool messages?
12. Why does creating a `Flux` not prove memory was written?
13. What happens if a source error occurs after a few chunks?
14. How does `VectorStoreChatMemoryAdvisor` differ from a RAG Advisor?
15. Why might an indexed Document fail to appear in recall?
16. Can a session event log contain a fact that is absent from the active view?
17. When two requests with the same ID run concurrently, how does a lost update happen?
18. Why shouldn't raw prompt logging be enabled in production for debugging?
19. If the model received the marker yet answered wrong, what is the next check?
20. Which data stores must be reviewed when a user deletes a conversation?

## 24. Summary

When a model **forgets information despite having a Memory Advisor attached**, trace the chain in order:

**ChatClient called → Advisor executed → correct conversation ID → repository/active view has data → prompt actually contains history → model reasons accurately.**

Fix based on evidence, not guesswork. Common bugs include using the wrong ID, creating a fresh RAM memory per request, deploying multiple pods without a shared repository, `maxMessages` evicting older facts, streams cancelling before commit, or assuming tool results and RAG documents are automatically saved into chat memory.

In Spring AI 2.1, `MessageChatMemoryAdvisor` defaults to saving only the user and final assistant messages outside the tool loop; `VectorStoreChatMemoryAdvisor` recalls memories by similarity; Session Memory separates the event log from the active context view. **Each mechanism has its own distinct reason why a fact might not appear on the next turn**, so you must inspect the right layer.

If history enters the prompt yet the model still answers wrongly, evaluate conflicting facts, context budget, compaction, and model quality. Also maintain user/tenant authorization, protect log data, ensure commit/concurrency safety, and never unlawfully restore deleted data.

### References

- [Spring AI 2.1 — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): `ChatMemory`, `MessageWindowChatMemory`, conversation IDs, repositories, turn-boundary eviction, and the Session Memory roadmap.
- [Spring AI 2.1 — ChatClient API](https://docs.spring.io/spring-ai/reference/api/chatclient.html): `ChatClient`, prompt templates, Advisor context, and streaming.
- [Spring AI 2.1 — Advisors API](https://docs.spring.io/spring-ai/reference/api/advisors.html): order, `MessageChatMemoryAdvisor`, and `VectorStoreChatMemoryAdvisor`.
- [Spring AI 2.1 — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html): Memory Advisor placement relative to ToolCallingAdvisor and storing intermediate tool messages.
- [Spring AI 2.1 — Session Memory Integration](https://docs.spring.io/spring-ai/reference/api/session/chat-client.html): `SessionAdvisors`, session ID, active view, compaction, and the tool loop.
- [Spring AI 2.1 — Session Memory](https://docs.spring.io/spring-ai/reference/api/session.html): event log, repository, and context view.
- [Spring AI 2.1 — Observability](https://docs.spring.io/spring-ai/reference/observability/index.html): metrics, tracing, prompt/completion logging off by default.
- [Spring AI 2.1 — Vector Databases](https://docs.spring.io/spring-ai/reference/api/vectordbs.html): queries, metadata filters, and indexing.
- [Spring AI — Upgrade Notes](https://docs.spring.io/spring-ai/reference/upgrade-notes.html): explicit conversation ID requirement and API changes across versions.
- [Project Reactor — Flux](https://projectreactor.io/docs/core/release/api/reactor/core/publisher/Flux.html): subscription, error, cancel, and streaming lifecycle.
