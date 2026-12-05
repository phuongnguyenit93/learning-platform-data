# Messages Duplicated Due to Simultaneous Manual and Automatic Writes

## 1. Lesson Objectives and Incident Symptoms

In a Spring Boot chatbot, the development team wants to **persist conversations** so users can ask follow-up questions on the next turn. The service explicitly calls `chatMemory.add(conversationId, ...)` thinking it must save history manually; meanwhile, `ChatClient` is already configured with `MessageChatMemoryAdvisor` to **read and write** history automatically. Result: one question can appear twice and one answer can appear twice when reading memory back.

For example, the user sends only once:

```text
USER: I want to learn ChatMemory with Java examples.
ASSISTANT: We will start with MessageWindowChatMemory.
```

Yet the readback snapshot may look like:

```text
USER: I want to learn ChatMemory with Java examples.           # manual write
USER: I want to learn ChatMemory with Java examples.           # advisor write
ASSISTANT: We will start with MessageWindowChatMemory.         # advisor write
ASSISTANT: We will start with MessageWindowChatMemory.         # manual write
```

Within the **SPRING_AI_MEMORY_ADVISORS** module, **Troubleshooting** chapter, this lesson focuses on **“Messages duplicated due to simultaneous manual and automatic writes”**. This is not necessarily an LLM, database, or `MessageWindowChatMemory` bug: it commonly happens when **two components both believe they own persisting a turn**.

After this lesson, you will be able to:

1. Distinguish **duplication in the memory store**, **duplication in the prompt**, and **duplication from a request executing multiple times**.
2. Understand the responsibilities of `MessageChatMemoryAdvisor`, `ChatMemory.add`, `ChatMemoryRepository.saveAll`, and `MessageWindowChatMemory`.
3. Reproduce the bug with JUnit and a fake `ChatModel`, without guessing from stochastic LLM replies.
4. Fix it with the **single write-owner per turn** rule: either use the advisor, or orchestrate all history manually.
5. Spot other duplication sources: two memory advisors, manually loading history via `.messages(...)`, tool loops, streaming retries, and HTTP retries.
6. Check window limits, multi-user isolation, permissions, token cost, and contention on the same `conversationId`.
7. Follow a remediation process for already duplicated data without accidentally deleting real messages.
8. Shift your mindset to **Session Memory 2.1.0+** without repeating the manual-append + advisor-append mistake.

**Version scope:** The main examples use `ChatMemory`, `ChatMemoryRepository`, and `MessageChatMemoryAdvisor` from Spring AI **1.1.x/2.0.x**. Starting in Spring AI **2.1.0**, these older Chat Memory APIs are marked *deprecated*, scheduled for removal in **3.0.0**; the recommended path for new projects is **Session Memory**. `VectorStoreChatMemoryAdvisor` is a separate advisor and is not deprecated; it can put similar text into context without meaning a `ChatMemoryRepository` was written twice.

## 2. Locate Where Duplication Occurs Before Fixing

Never look only at two identical lines in the UI and immediately wipe the database. The same symptom has multiple causes:

| Symptom | What to check? | Common cause |
| --- | --- | --- |
| Repository has `USER, USER, ASSISTANT, ASSISTANT` | `chatMemory.get(id)` and `repository.findByConversationId(id)` | Manually adding user before call and assistant after call while advisor also writes |
| Repository has `USER, USER, ASSISTANT` | Store readback after one turn | Service calls `add(user)` beforehand, advisor calls `add(user, finalAssistant)` |
| Repository has `USER, ASSISTANT, ASSISTANT` | Store readback after call | Advisor already wrote, service calls `add(assistant)` again |
| Repository has only `USER, ASSISTANT`, yet prompt contains history twice | Capture `Prompt` sent to `ChatModel` | `.messages(memory.get(id))` **and** memory advisor both load history |
| Two complete `USER, ASSISTANT` turns repeated | Request ID, model call count, HTTP/queue logs | User double-click, HTTP retry, two subscriptions, or one request processed twice |
| Two semantically similar passages in prompt while repository is clean | Separate typed history from retrieved text | Memory advisor + vector memory/RAG inject the same fact into context |
| Tool messages or rounds look duplicated | Advisor chain order and tool history | ToolCallingAdvisor and in-loop memory both build history when misconfigured |
| Memory misses older messages rather than duplicating | `maxMessages`, repository snapshot, and concurrency | Window eviction or lost update; investigate separately |

**Observe in order:** (1) did the request execute once, (2) what does the final repository hold, (3) what is inside each model round's prompt, and (4) what does the client/UI render. Each layer can produce duplication independently.

### Three Data Layers to Compare Side by Side

```mermaid
flowchart TD
    H["HTTP request / requestId"] --> C["ChatClient"]
    C --> A["MessageChatMemoryAdvisor"]
    A --> R[("ChatMemoryRepository: snapshot")]
    A --> P["Prompt sent to ChatModel"]
    P --> M["ChatModel response"]
    M --> A
    C --> UI["UI renders response"]
    R --> D["Readback for verification"]
    P --> O["Probe prompt roles/content in tests"]
    H --> Q["Trace retries / execution count"]
```

If **only the UI duplicates** while repository/prompt are clean, inspect frontend double-appending; if the **prompt duplicates** while the repository does not, fix prompt assembly; if the **repository already holds two copies**, pinpoint which component wrote them.

## 3. Responsibilities of Each Spring AI API

| Component | What does it actually do? | Consequence when misused |
| --- | --- | --- |
| `ChatMemory.add(id, messages)` | Explicitly appends messages to memory per policy | Manually duplicates messages the advisor intends to write itself |
| `ChatMemory.get(id)` | Reads messages currently in memory | Passing it manually to `ChatClient` alongside an advisor loads history twice |
| `MessageWindowChatMemory` | Uses repository, manages window, preserves system and turn boundaries on trim | `maxMessages` is **not** a deduplication mechanism |
| `ChatMemoryRepository.saveAll(id, messages)` | **Replaces** snapshot list by ID, not an append-only event log | Calling directly incorrectly can lose history or re-introduce stale snapshot copies |
| `MessageChatMemoryAdvisor` | Loads history by conversation ID into prompt and writes user/final assistant after turn | No need to also call `add(user)` / `add(assistant)` manually for that turn |
| `ToolCallingAdvisor` (2.0+) | Coordinates model rounds and tool results of **one turn** | Do not confuse internal tool-loop history with persisted data |
| `VectorStoreChatMemoryAdvisor` | Searches/stores memories by similarity in Vector Store, injects text into system context | Can make prompts semantically repetitive even without duplicate stored messages |
| `SessionAdvisors` (2.1+) | Manages session event log, active view, and turn lifecycle | Do not manually `appendMessage` the same message the advisor just wrote |

Spring AI docs confirm that attaching `MessageChatMemoryAdvisor` to `ChatClient` lets the **advisor manage memory automatically** per conversation ID. With `ToolCallingAdvisor` defaulting to `HIGHEST_PRECEDENCE + 300` and the Memory Advisor at `+200`, memory sits **outside the tool loop**, typically saving **one user message and one final assistant message** per successful turn.

**Note:** The word `add` in the API does not mean SQL `INSERT INTO`. `MessageWindowChatMemory.add` may read a snapshot, apply windowing, and call repository `saveAll`. So “two adds” does not always double database row counts in every backend, yet the **logical message list can contain duplicates**.

## 4. Timeline: One Turn Written Twice

Suppose `conversationId = "lab-dup-001"`, repository is initially empty, and `maxMessages(40)` is large enough to avoid eviction.

```mermaid
sequenceDiagram
    participant S as Service (manual write)
    participant C as ChatClient
    participant A as MessageChatMemoryAdvisor
    participant R as ChatMemory / Repository
    participant L as ChatModel
    S->>R: add(id, [UserMessage(U1)])
    Note right of R: Memory = [U1 manual]
    S->>C: prompt.user(U1).call()
    C->>A: Request + conversationId
    A->>R: get(id)
    R-->>A: [U1 manual]
    A->>L: Prompt = U1 manual + current U1
    L-->>A: AssistantMessage(A1)
    A->>R: add(id, [U1, A1])
    Note right of R: Memory = [U1 manual, U1 auto, A1 auto]
    A-->>C: A1
    C-->>S: A1
    S->>R: add(id, [AssistantMessage(A1)])
    Note right of R: Memory = [U1, U1, A1, A1]
```

In this example there is **no second HTTP request** and ChatModel generates a reply **only once**. The duplication comes from **unclear write ownership between service and advisor**.

Pattern recognition:

```text
Only user written manually before ChatClient:
  [U(manual), U(advisor), A(advisor)]

Only assistant written manually after ChatClient:
  [U(advisor), A(advisor), A(manual)]

Both user and assistant written manually:
  [U(manual), U(advisor), A(advisor), A(manual)]

No manual writes; advisor only:
  [U(advisor), A(advisor)]
```

This is the **pattern for a successful turn without tools, eviction, errors, or other memory-writing advisors**. When the window is small, the same bug can be **masked** by turn-boundary eviction; never rely on seeing only two messages in the window as proof the pipeline is clean.

## 5. Reproducing the Bug in Java: Common Anti-Pattern

### 5.1. Spring Boot Configuration With Memory Advisor

```java
package com.example.memorydiagnostics;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ChatMemoryConfiguration {

    @Bean
    ChatMemory chatMemory(ChatMemoryRepository repository) {
        return MessageWindowChatMemory.builder()
                .chatMemoryRepository(repository)
                .maxMessages(40)
                .build();
    }

    @Bean
    ChatClient chatClient(ChatClient.Builder builder, ChatMemory memory) {
        return builder
                .defaultSystem("You are a Spring AI learning assistant.")
                .defaultAdvisors(
                        MessageChatMemoryAdvisor.builder(memory).build())
                .build();
    }
}
```

`ChatMemoryRepository` is a bean configured via the appropriate starter (e.g., InMemory for labs or JDBC for production). If the project already auto-configures `ChatMemory`/repository, inspect bean selection to avoid unintentionally instantiating two instances. `maxMessages(40)` here merely keeps the duplication pattern visible during diagnostics—**not a default production setting**.

### 5.2. Faulty Service: Manual and Automatic Writes on the Same Turn

```java
package com.example.memorydiagnostics;

import java.util.List;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.stereotype.Service;

@Service
public class DuplicatingChatService {

    private final ChatClient client;
    private final ChatMemory memory;

    public DuplicatingChatService(ChatClient client, ChatMemory memory) {
        this.client = client;
        this.memory = memory;
    }

    public String ask(String authorizedConversationId, String input) {
        // WRONG: advisor will automatically add the current turn's UserMessage.
        memory.add(authorizedConversationId,
                List.of(new UserMessage(input)));

        String answer = client.prompt()
                .user(input)
                .advisors(a -> a.param(
                        ChatMemory.CONVERSATION_ID,
                        authorizedConversationId))
                .call()
                .content();

        // WRONG: advisor already saved the final AssistantMessage.
        memory.add(authorizedConversationId,
                List.of(new AssistantMessage(answer)));

        return answer;
    }
}
```

**Both `memory.add(...)` calls are the mistake**, not `ChatClient.prompt().user(input)`. When using `MessageChatMemoryAdvisor`, `.user(input)` remains how you pass the current question to the model. What is redundant is **adding that exact same question and reply into the same memory again**.

`authorizedConversationId` must be an internal ID verified by the server for ownership, not a user-chosen string treated as proof of permission. Duplication and cross-tenant leakage are **two separate bugs**; fixing duplication does not automatically fix missing authorization.

## 6. Deterministic JUnit: Observing Both Stored Data and Prompt

Instead of calling a real model and asking “Do you see two identical sentences?”, use a Mockito `ChatModel` returning a fixed reply. Then tests can count model calls, inspect `Prompt` contents, and check the message list in memory.

### 6.1. Fixture: Client With Advisor Without Needing an API Key

```java
package com.example.memorydiagnostics;

import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

import java.util.List;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.model.Generation;
import org.springframework.ai.chat.prompt.Prompt;

final class MemoryTestFixture {

    final ChatMemoryRepository repository;
    final ChatMemory memory;
    final ChatModel model;
    final ChatClient client;

    MemoryTestFixture() {
        repository = new InMemoryChatMemoryRepository();
        memory = MessageWindowChatMemory.builder()
                .chatMemoryRepository(repository)
                .maxMessages(40)
                .build();

        model = mock(ChatModel.class);
        when(model.call(any(Prompt.class)))
                .thenReturn(ChatResponse.builder()
                        .generations(List.of(new Generation(
                                new AssistantMessage("Fixed answer"))))
                        .build());

        client = ChatClient.builder(model)
                .defaultAdvisors(
                        MessageChatMemoryAdvisor.builder(memory).build())
                .build();
    }
}
```

This is a **test fixture, not a production bean**. Requires JUnit 5 and Mockito in test dependencies. Each test creates a fresh fixture so histories do not bleed between cases.

### 6.2. Proving the Anti-Pattern Creates Two UserMessages and Two AssistantMessages

```java
package com.example.memorydiagnostics;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;

import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.MessageType;
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.ai.chat.prompt.Prompt;

class DuplicateMemoryDiagnosisTest {

    @Test
    void manualAndAdvisorWritesDuplicateOneTurn() {
        var fixture = new MemoryTestFixture();
        String id = "dup-case-1";
        String question = "I want to learn ChatMemory.";

        fixture.memory.add(id,
                List.of(new UserMessage(question)));

        String answer = fixture.client.prompt()
                .user(question)
                .advisors(a -> a.param(
                        ChatMemory.CONVERSATION_ID, id))
                .call()
                .content();

        fixture.memory.add(id,
                List.of(new AssistantMessage(answer)));

        List<Message> saved = fixture.memory.get(id);
        assertEquals(List.of(
                MessageType.USER,
                MessageType.USER,
                MessageType.ASSISTANT,
                MessageType.ASSISTANT),
                saved.stream().map(Message::getMessageType).toList());

        assertEquals(question, saved.get(0).getText());
        assertEquals(question, saved.get(1).getText());
        assertEquals(answer, saved.get(2).getText());
        assertEquals(answer, saved.get(3).getText());

        // Only one model call, because the bug is two memory write paths.
        verify(fixture.model, times(1)).call(any(Prompt.class));
    }
}
```

This is a **negative test demonstrating the bug**, not desired behavior. It uses `maxMessages(40)` so eviction does not mask the symptom. After fixing, you can remove the negative test from the regression gate or keep it as an intentional anti-pattern test; tests for the real system must assert **zero duplication**.

### 6.3. Positive Test: One Writer, Two Messages per Turn

```java
@Test
void advisorAsSoleWriterStoresExactlyOneTurn() {
    var fixture = new MemoryTestFixture();
    String id = "single-writer-case";

    fixture.client.prompt()
            .user("Hello")
            .advisors(a -> a.param(
                    ChatMemory.CONVERSATION_ID, id))
            .call()
            .content();

    List<Message> saved = fixture.memory.get(id);
    assertEquals(List.of(MessageType.USER, MessageType.ASSISTANT),
            saved.stream().map(Message::getMessageType).toList());
    assertEquals("Hello", saved.get(0).getText());
    assertEquals("Fixed answer", saved.get(1).getText());
    verify(fixture.model, times(1)).call(any(Prompt.class));
}
```

**Add this method to `DuplicateMemoryDiagnosisTest`** with the imports from section 6.2; it is not a standalone Java file. In production, a single turn can involve multi-round tool calling or `returnDirect`; do not hard-assert message count `=2` for every scenario across all versions.

### 6.4. Observing the Prompt Received by the Model

Proving that writing the user message manually before the call also sends the **current user message twice in the very first prompt**:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.atLeastOnce;
import static org.mockito.Mockito.verify;

import org.mockito.ArgumentCaptor;
import org.springframework.ai.chat.prompt.Prompt;

ArgumentCaptor<Prompt> captor = ArgumentCaptor.forClass(Prompt.class);
verify(fixture.model, atLeastOnce()).call(captor.capture());

Prompt actual = captor.getAllValues().get(0);
long occurrences = actual.getInstructions().stream()
        .filter(message -> question.equals(message.getText()))
        .count();

assertEquals(2, occurrences);
```

This is an **assertion block placed at the end of test 6.2**, reusing the existing `fixture` and `question` variables. The message is sent **once as history** (added by the service) and **once as the current user message** (via `.user(question)`); no model provider bug is involved.

## 7. Preferred Fix: The Advisor Owns Writing

With the legacy Spring AI Chat Memory API, the cleanest and most consistent approach is letting `MessageChatMemoryAdvisor` manage **reading and writing**.

```java
package com.example.memorydiagnostics;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.stereotype.Service;

@Service
public class AdvisorManagedChatService {

    private final ChatClient client;

    public AdvisorManagedChatService(ChatClient client) {
        this.client = client;
    }

    public String ask(String authorizedConversationId, String question) {
        return client.prompt()
                .user(question)
                .advisors(a -> a.param(
                        ChatMemory.CONVERSATION_ID,
                        authorizedConversationId))
                .call()
                .content();
    }
}
```

Simply call:

```text
ChatClient.prompt().user(...).advisors(conversationId).call()
```

Never call `chatMemory.add(id, new UserMessage(...))` before the request or `chatMemory.add(id, new AssistantMessage(...))` after the response for the same turn.

**When is reading `ChatMemory.get(id)` valid?** For a “View saved history” screen, an authorized debug view, or integration test assertions. Reading alone **does not** append messages; however, if you then pass that entire history into a ChatClient that **already has a memory advisor**, you will cause **prompt duplication**.

**When does manual `ChatMemory.add` still make sense?** Seeding legacy data, backfilling from a trusted source, offline processing, or inserting a message genuinely **distinct** from any turn written by the advisor. Those special operations need strict contracts: never run concurrently with an active turn on the same ID, never re-add a message already saved by the advisor, preserve provenance, and test thoroughly.

### No Need for Two Places Saving “Just in Case”

Common anti-pattern:

```java
String answer = client.prompt()
        .user(question)
        .advisors(a -> a.param(ChatMemory.CONVERSATION_ID, id))
        .call().content();

memory.add(id, List.of(new AssistantMessage(answer))); // WRONG
```

The last line **does not make data “safer”**; it inserts a duplicate assistant message into the window. If worried about backend write failures, **monitor commit errors, use controlled retries/idempotency**, and inspect the repository rather than writing blindly a second time.

## 8. Alternative: Service Manages Memory Manually, Omit the Advisor

Some applications require exact control over when messages are read, written, or skipped. In that case, choose **manual orchestration** and **do not register `MessageChatMemoryAdvisor`** on the ChatClient used by that flow.

```java
package com.example.memorydiagnostics;

import java.util.List;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.UserMessage;

public final class ManualMemoryChatService {

    private final ChatClient clientWithoutMemoryAdvisor;
    private final ChatMemory memory;

    public ManualMemoryChatService(
            ChatClient clientWithoutMemoryAdvisor,
            ChatMemory memory) {
        this.clientWithoutMemoryAdvisor = clientWithoutMemoryAdvisor;
        this.memory = memory;
    }

    public String ask(String id, String question) {
        // id has already been verified for ownership on the server.
        List<Message> history = memory.get(id);

        String answer = clientWithoutMemoryAdvisor.prompt()
                .messages(history)
                .user(question)
                .call()
                .content();

        // Single place persisting the completed turn.
        memory.add(id, List.of(
                new UserMessage(question),
                new AssistantMessage(answer)));

        return answer;
    }
}
```

Configure a separate client **without a memory advisor**:

```java
ChatClient manualClient = ChatClient.builder(chatModel)
        .defaultSystem("You are a study assistant.")
        .build();
```

Do not alternate between `manualClient` and an advisor-backed client on the same conversation without synchronization: the two paths can construct different histories and overwrite each other.

**Trade-off:** In the manual approach, you own system messages, tool loops, error handling, streaming, security, idempotency, and ensuring **writes occur only after the turn completes**. When the LLM call fails, execution never reaches `memory.add`; if a tool already executed side effects, business data may still have changed. Therefore, **making the advisor the sole writer** is the more maintainable default unless you have special requirements.

### Comparing the Two Options

| Criterion | Advisor-managed | Manual service |
| --- | --- | --- |
| Loading history into prompt | `MessageChatMemoryAdvisor` | `memory.get` + `.messages(history)` |
| Writing user/assistant | Handled by advisor | Service calls `memory.add` once |
| Detecting write failures | Via advisor path, repository, and observability | Service must explicitly manage timing/transactions |
| Streaming | Advisor manages the corresponding stream path | Service must assemble chunks and handle complete/cancel |
| Tool calling | Follows advisor order and memory policy | Service must decide how to persist tool transcript |
| Duplication risk when combining both | **Yes** | **Yes** if advisor remains enabled |

The two approaches are **mutually exclusive for a given turn**. Never add an “extra save” after an advisor call just to feel confident data was persisted.

## 9. Another Bug: Loading History Manually While Advisor Also Loads It

You can have **zero manual writes** and still get duplicated messages in the prompt:

```java
List<Message> history = chatMemory.get(conversationId);

String answer = chatClientWithMemoryAdvisor.prompt()
        .messages(history) // WRONG: the advisor will also load history.
        .user("Repeat the previous point.")
        .advisors(a -> a.param(
                ChatMemory.CONVERSATION_ID, conversationId))
        .call()
        .content();
```

In this scenario:

- The repository may still hold only one user and one assistant message per turn.
- The prompt sent to the model **contains the service-supplied history plus the advisor-inserted history**, depending on advisor order.
- The LLM may repeat ideas, burn extra tokens, or treat it as two independent confirmations.
- Inspecting `chatMemory.get(id)` alone after the call may **show no sign of duplication**.

**Fix:** When `MessageChatMemoryAdvisor` is attached, pass only the **new question** via `.user(...)`. If you want to pass `.messages(history)` yourself, use a client **without a memory advisor** and handle writing yourself.

Test this prompt-only bug by capturing `Prompt` via Mockito, counting **occurrences of a marker** across `Message`s received by ChatModel, and comparing against the count in `chatMemory.get(id)`. A mismatch pinpoints the bug layer immediately.

## 10. Inspecting the Advisor Chain: Two Components Writing Together

Beyond manual + advisor writes, check for a Memory Advisor attached twice, for example:

```java
var advisor = MessageChatMemoryAdvisor.builder(memory).build();

ChatClient client = ChatClient.builder(chatModel)
        .defaultAdvisors(advisor)
        .build();

// Potentially unintended re-registration of the same responsibility per request:
client.prompt()
        .user(question)
        .advisors(advisor)
        .advisors(a -> a.param(
                ChatMemory.CONVERSATION_ID, conversationId))
        .call()
        .content();
```

Some versions/chain builders may reject or deduplicate identical advisor instances, so **never assume the snippet above always saves two turns**. What to diagnose: count the **exact number of Memory Advisor instances executing** and the number of `memory.add`/repository `saveAll` calls.

Specifically verify:

- Does `defaultAdvisors(MessageChatMemoryAdvisor...)` exist while a request also calls `.advisors(new MessageChatMemoryAdvisor...)`?
- Does a custom advisor bean call `memory.add` inside `adviseCall`/`adviseStream` alongside the built-in advisor?
- Do both `MessageChatMemoryAdvisor` and `SessionAdvisors` write to two stores for the **same turn** during an uncontrolled dual-write migration?
- Do `VectorStoreChatMemoryAdvisor` and typed memory both inject the same utterance, creating **semantic repetition in the prompt** even across separate stores?
- Does a route/controller invoke the same service twice for one HTTP request?

**Never blindly delete advisors** before knowing what each does. `QuestionAnswerAdvisor` retrieves RAG documents; it is not a default `ChatMemoryRepository` writer. Classify every advisor as **reader**, **writer**, **transformer**, or **tool loop coordinator**.

## 11. Tool Loop: Do Not Mistake Ephemeral History for Persisted History

In Spring AI 2.0+, `ToolCallingAdvisor` defaults to order `HIGHEST_PRECEDENCE + 300`; `MessageChatMemoryAdvisor` defaults to `+200`, sitting **outside** the tool loop. One turn:

```text
USER: "Tell me how many lessons I have completed."
ASSISTANT: ToolCall(getProgress)
TOOL: {"completed":12}
ASSISTANT: "You have completed 12 lessons."
```

With memory outside the loop, `ToolCallingAdvisor` maintains tool-call history **within the current turn** so the next round receives the tool response, while memory stores only the **initial user and final assistant messages**. So if round 2's prompt shows user/tool-result messages, **do not conclude the repository duplicated writes**.

If you need to persist tool transcripts across turns and move the Memory Advisor inside the loop via order `+400`, account for **two places managing history**:

- The in-loop Memory Advisor loads and writes messages for each model round.
- `ToolCallingAdvisor` by default also maintains internal history when memory sits outside.

Spring AI 2.1.0 auto-detects a memory advisor **inside** the loop when `ToolCallingAdvisor` is auto-registered and disables internal history accordingly. If you **construct `ToolCallingAdvisor` manually**, call `.disableInternalConversationHistory()` in this setup to avoid duplicating prompt history:

```java
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.client.advisor.ToolCallingAdvisor;
import org.springframework.core.Ordered;

var toolLoop = ToolCallingAdvisor.builder()
        .disableInternalConversationHistory()
        .build();

var innerMemory = MessageChatMemoryAdvisor.builder(chatMemory)
        .order(Ordered.HIGHEST_PRECEDENCE + 400)
        .build();

ChatClient client = ChatClient.builder(chatModel)
        .defaultAdvisors(toolLoop, innerMemory)
        .build();
```

This is an **alternative configuration** to auto-registered ToolCallingAdvisor; never add a **second** custom tool advisor to the same chain. When keeping `ToolResponseMessage`s, the older repository must support those types. Legacy `JdbcChatMemoryRepository` may filter out tool-call/response messages, so tool-transcript replay tests must run against the real backend; if full durable JDBC persistence is required, use Session Memory.

**To diagnose this lesson's bug, never “fix” by changing advisor order without tests.** Storage duplication from manual `memory.add` must be fixed at **write ownership**, whereas prompt duplication inside a tool loop must be fixed in **per-round history assembly**.

## 12. Streaming, Retries, and Multiple Executions

`ChatClient.prompt().stream().content()` returns a `Flux`. Certain reactive patterns can cause **one business call to execute multiple times**:

```java
Flux<String> stream = chatClient.prompt()
        .user(question)
        .advisors(a -> a.param(
                ChatMemory.CONVERSATION_ID, id))
        .stream()
        .content();

// CAUTION: each subscription can trigger an independent execution.
stream.subscribe(part -> render(part));
stream.subscribe(part -> audit(part)); // Not a safe way to audit.
```

A publisher may be **cold**, so two subscriptions can trigger **two model calls and two memory writes**, depending on how operators and the framework build and share the stream. Even with zero manual `memory.add` calls, the repository can end up with two user/final assistant pairs due to **two executions of the same request**.

Never slap `retry()` blindly around a stream/tool call with side effects. When the network drops around an uncertain commit point, retrying can re-invoke the model or tool and write again.

Remediation:

1. **One subscription truly owns the turn**. If UI and telemetry both need the data, observe via `doOnNext`/`doOnError`/`doFinally` in the **same pipeline**, or share the publisher with explicit lifecycle design.
2. **Request ID / idempotency key** at the API layer. If the client resends the same request, return the committed result or in-progress status instead of running a second turn.
3. Distinguish `onComplete`, `onError`, and `cancel`. The UI receiving chunks **does not mean** the complete assistant message persisted.
4. Never manually save each token/chunk as an `AssistantMessage` while an advisor already manages persistence. That creates multiple partial assistant entries and duplicates the final one.
5. For tools with side effects, pass the idempotency key down to the backend tool and check execution state before retrying.

### A Useful Measurement

Track three counters in the lab:

```text
httpRequestsReceived     = 1
chatModelCalls            = 1
memoryWrites / saveAll    = ?
```

If HTTP=1, model=1, yet multiple writes occur for one turn, suspect a double-writer. If HTTP=1 yet model=2, inspect the tool loop or reactive resubscription. If HTTP=2 with the same `requestId`, investigate client retries or queue redelivery. **`saveAll` count is not message count**: a single save writes a whole multi-message snapshot.

## 13. Concurrency, Idempotency, and `conversationId`

Two concurrent requests sharing a `conversationId` can cause distinct issues:

- **Duplicated turn:** The exact same request is resent with the same content without idempotency.
- **Lost update:** Two valid requests both read snapshot `S0` and overwrite each other via `saveAll`. Not “duplication”, though it can confuse diagnostic traces.
- **Stale prompt:** The second request starts before the first commits, missing the just-spoken turn.
- **Mixed conversation:** Sharing a `"default"` ID across users, risking cross-tenant exposure.

Legacy `MessageWindowChatMemory` performs read–modify–write; `InMemoryChatMemoryRepository` uses `ConcurrentHashMap`, which **does not make the entire read–merge–save sequence an atomic transaction**.

When fixing a double-writer, also ensure:

1. **Server-generated conversation keys** mapped from verified tenant/owner/publicConversationId.
2. **Per-conversation single-flight / queueing** when a turn must observe the previous turn completely.
3. **Per-requestId idempotency** for retryable requests (HTTP, queues, tools).
4. Tracking `PENDING → RUNNING → COMMITTED` or equivalent states, distinguishing client delivery from memory commit.
5. Versioning/CAS or distributed conflict control across multiple pods; an in-JVM `synchronized` block does not guard other pods.

Never “fix” duplication by stripping similar-looking messages on every read. A user may intentionally ask the exact same question twice; text-based deduplication can erase **real turns** and scramble conversation flow.

## 14. Session Memory 2.1.0+: Still Avoid Manual Append

Spring AI 2.1.0 Session Memory maintains an **append-only event log** and builds an **active view** for the prompt. The two advisors in `SessionAdvisors` manage turn steps:

- `SessionTurnAdvisor` runs **outside** the tool loop, handling session lifecycle, special termination paths, and compaction.
- `SessionMemoryAdvisor` runs **inside** the tool loop, loading the active view and recording relevant user/tool/assistant messages.

Default usage:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.session.SessionService;
import org.springframework.ai.session.advisor.SessionAdvisors;

ChatClient client = ChatClient.builder(chatModel)
        .defaultAdvisors(
                SessionAdvisors.builder(sessionService).build())
        .build();

String response = client.prompt()
        .user(question)
        .advisors(SessionAdvisors.session(authorizedSessionId))
        .call()
        .content();
```

**Do not manually append that same message to `SessionService` right before/after calling `SessionAdvisors`**, such as calling `sessionService.appendMessage(sessionId, new UserMessage(question))` and then `client.prompt().user(question)`. The session advisor manages that turn's request itself; doing both can produce two events for one user message. This is the **exact same double-writer bug**, merely backed by **event append** rather than a `saveAll` snapshot.

Per Spring AI 2.1.0 docs, `SessionMemoryAdvisor` tracks request/reply event IDs and avoids overlapping history inside the tool loop. Context keys `REQUEST_EVENT_ID_CONTEXT_KEY` and `RESPONSE_EVENT_IDS_CONTEXT_KEY` help diagnose persisted events. Still, never assume two events with identical text are necessarily duplicates: inspect **request ID, turn ID, message type, timestamp, tool-call correlation, and creator source**.

### When Is Manual Writing Valid in Session Memory?

`SessionService.appendMessage` makes sense when you are **manually orchestrating a session flow without SessionAdvisors** or recording an authorized out-of-band event from a separate source. It is not a default “extra save step” for ChatClient turns already using `SessionAdvisors`.

Comparison:

| API | Automatic write path | What not to do when advisor is enabled |
| --- | --- | --- |
| Legacy Chat Memory | `MessageChatMemoryAdvisor` → `ChatMemory.add` → repository snapshot | `ChatMemory.add` the same user/final assistant again |
| New Session Memory | `SessionAdvisors` → `SessionService` → event log | `SessionService.appendMessage` the same turn's messages again |

**Migrating to Session Memory does not automatically clean up already duplicated data** in the legacy repository. Migration must identify duplicate provenance and preserve all message/tool types, never deleting via naive text equality.

## 15. Diagnostics Without Exposing Sensitive Information

To inspect counts and roles, you can read memory **after verifying ownership**:

```java
import java.util.List;

import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.messages.Message;

public List<String> rolesOnly(ChatMemory memory, String authorizedId) {
    return memory.get(authorizedId).stream()
            .map(m -> m.getMessageType().name())
            .toList();
}
```

This is an **illustrative method in a debug/service class**, not a standalone Java file. Never expose this debug helper on an unauthenticated public endpoint.

When tracing a specific turn, record:

| Field | Meaning | Security rule |
| --- | --- | --- |
| `requestId` | Idempotency key of incoming turn | Secret-free value; check permissions before viewing |
| `conversationKeyHash` | Correlates keys across logs | Hash/HMAC or tokenized; never use raw key as metric label |
| `writerComponent` | `service-manual`, `memory-advisor`, `session-advisor` | Bounded enum |
| `operation` | read/add/save/append/delete | Never log raw SQL/responses |
| `messageType` | USER/ASSISTANT/TOOL/SYSTEM | No text content needed |
| `messageCountBefore/After` | Detects extra adds or eviction | Compare against `maxMessages` |
| `modelRoundCount` | Distinguishes tool loops from double HTTP calls | Omit prompts/raw tool arguments |
| `commitState` | Whether write committed | Separates DB errors from model errors |

Never put real `conversationId`s, chat content, JWTs, tool responses, embeddings, or customer data into high-cardinality metrics/tables. In an authorized debug environment, use **synthetic markers** instead of real user data to verify repetition counts.

### Quick Deduction Formula

For **one turn with no tools and no eviction**:

```text
expectedStoredMessages = 2   // 1 USER + 1 ASSISTANT

observedStoredMessages = 4
httpRequestCount = 1
modelRoundCount = 1
manualUserWriteCount = 1
manualAssistantWriteCount = 1
advisorWriterEnabled = true

=> Strong double-writer suspicion.
```

In a conversation that already has history, you cannot always divide **total `messageCount ÷ 2`** to infer turn count: system messages, tool calls, eviction, and single-message turns all break that assumption.

## 16. Cleaning Up Duplicated Data Without Losing Real Messages

Once the bug has run in production, **fixing code is step one**, and old history will not heal automatically. Delete duplicate messages carefully:

1. **Stop new duplicates:** Remove manual writes or extra advisors; deploy with observability confirming one writer per request.
2. **Freeze the blast radius:** Identify affected conversation IDs, time ranges, advisor configs, and request IDs. Operate only on authorized data.
3. **Controlled backup and snapshot export:** `ChatMemoryRepository` holds current message lists; full transcripts may not survive window eviction. If event/audit logs exist, use them as the authoritative cross-check.
4. **Classify duplicates:** Identical text can represent two legitimate turns; mark duplicates only with matching `requestId/turnId/writer` or strong double-writer evidence.
5. **Never delete by raw text:** Removing one of two `USER` entries can break turn boundaries; for tool transcripts, matching tool calls/responses must stay intact.
6. **Dry-run on a copy:** Run the remediation algorithm on test/copied data, checking roles, order, IDs, tool correlation, and follow-up turns.
7. **Execute with versioning/serialization:** In legacy Chat Memory, `saveAll` replaces the snapshot; cleaning concurrently with new requests can overwrite real turns.
8. **Read back and reconcile:** Check before/after counts, intentional turn counts, cross-user/tenant isolation, and other windows.
9. **Monitor post-remediation:** Double-written turns must drop to 0; latency, LLM costs, and error rates must not spike.

An algorithm **not to use**:

```java
// WRONG: deletes legitimate turns that happen to share wording.
List<Message> uniqueByText = messages.stream()
        .distinct()
        .toList();
```

Moreover, `distinct()` relies on object `equals()`; it does not guarantee messages with differing metadata are preserved or dropped properly per business rules. Deduplication requires **event identifiers** and structural awareness, not arbitrary rules across all messages.

## 17. Regression Matrix: Testing the Exact Bug and Lookalikes

| ID | Scenario | Setup | Pass criteria |
| --- | --- | --- | --- |
| D01 | Memory advisor only | Single user request with fake model | One USER + one ASSISTANT stored |
| D02 | Manual user write before advisor | Isolated negative test fixture | Detects two USERs; prompt contains user twice |
| D03 | Manual assistant write after advisor | Isolated negative test | Detects two ASSISTANTs |
| D04 | Manual user + assistant writes | JUnit from section 6 | `USER, USER, ASSISTANT, ASSISTANT` with one model call |
| D05 | `memory.get` then `.messages(history)` + advisor | Capture model prompt | Prompt repeats while repository does not |
| D06 | Manual memory only, client without advisor | Service calls `ChatMemory.get/add` | Turn recorded exactly once |
| D07 | Two advisors managing memory | Inspect effective chain and repository save count | Detects or blocks duplicate writer |
| D08 | Typed memory + VectorStoreChatMemoryAdvisor | Capture prompt + vector documents | Distinguishes context overlap from storage duplication |
| D09 | Default tool loop | Scripted 2-round model | Repository stores per outer-loop policy |
| D10 | Memory inside tool loop | Order `+400`, supporting repository | Does not duplicate history across tool rounds |
| D11 | Two stream subscriptions | Capture model calls/commits | Does not create 2 unintended turns |
| D12 | HTTP retry with same request ID | Fake API/queue | Idempotency: does not write the same turn twice |
| D13 | Two valid concurrent requests on one conversation | Barrier/queue test | No silent lost updates; conflict or serialized |
| D14 | Two users sharing public ID | API ownership check | Zero cross-conversation reads/writes |
| D15 | Window eviction | Small `maxMessages` in dedicated test | Trims whole turns; eviction never hides bugs |
| D16 | JDBC Chat Memory + tools | Readback after tool call | Honors message type limits; assumes no full tool transcript |
| D17 | Session Memory | SessionAdvisors vs manual append | One turn message produces no unintended twin events |
| D18 | Restart / multi-pod | Persistent shared backend | Failover never turns one request into a second turn |
| D19 | Delete/cleanup | Copied data, remediation test | Preserves valid turns and other tenants' data |
| D20 | Metrics/traces | Request ID, writer source | Zero raw PII logs, zero high-cardinality labels |

Run D01–D06 **on every commit**. Run D07–D12 whenever changing the advisor chain, model/provider, or streaming pipeline. Run D13–D20 against matching backends and environments before release. Never call a real model just to prove a **deterministic** write-ordering bug.

## 18. Troubleshooting Runbook in a Live Application

When a ticket reports “I asked once, yet history shows two identical entries”:

1. **Verify identity:** Gather the request ID and server-authorized memory key; avoid asking users for secrets or raw transcripts.
2. **Check the UI layer:** Did a client callback append the response twice? How many times was the HTTP request sent on the network?
3. **Read memory with authorization:** Check roles, message counts, and event/request markers in an authorized environment without logging raw content.
4. **Capture prompts in test/staging:** If the repository is clean yet prompts are doubled, look for `.messages(memory.get(...))`, two advisors, or duplicate retrieval context.
5. **Hunt for two writers:** Search all call sites of `ChatMemory.add`, `ChatMemoryRepository.saveAll`, `SessionService.appendMessage`, `defaultAdvisors`, and per-request `advisors`.
6. **Inspect the tool loop:** Is memory outside or inside `ToolCallingAdvisor`? Is the tool loop keeping internal history while memory also keeps it?
7. **Check streaming/retries:** Are there a second subscriber, a `retry` operator, HTTP retries, queue redeliveries, or side-effecting tools?
8. **Check windowing:** Did eviction hide duplicates? Or could a lost update cause missing messages instead?
9. **Apply minimal fix:** Enforce one writer per turn, verified scoped IDs, concurrency control, and idempotency.
10. **Regress before cleaning data:** Run relevant D01–D20 checks; back up and clean only with event-identity evidence.
11. **Monitor post-fix:** Track duplicate-turn rates, writes per request, prompt token cost, exception rates, and UI behavior.

### Do Not Mistake Two Identical Questions for a Technical Bug

```text
Turn 1: USER "Hello"
        ASSISTANT "Hi there"
Turn 2: USER "Hello"
        ASSISTANT "Hi there"
```

These may be **two genuine turns** sent by the user, or the same request processed twice. Text alone cannot tell; you need `requestId`, ordering, timestamps, writer source, and event history. Likewise, an assistant can legitimately repeat identical wording across two distinct turns.

## 19. Hands-On Exercises

### Exercise 1 — From Four Messages Down to Two

Run `DuplicatingChatService` and `DuplicateMemoryDiagnosisTest` with `InMemoryChatMemoryRepository`. Record the roles after one turn. Remove both `memory.add(...)` calls, run the positive test, and verify one user/final assistant and one model call.

### Exercise 2 — Duplicated Prompt Without a Duplicated Store

Create two turns so memory already holds `USER, ASSISTANT`. On the next turn, call `chatClient.prompt().messages(memory.get(id)).user(...)` on a client with the advisor. Capture `Prompt` with Mockito and count old markers. Fix by passing only `.user(...)`; verify the repository stayed unmodified before testing.

### Exercise 3 — Pick One Ownership Strategy

Build two `ChatClient`s: client A with `MessageChatMemoryAdvisor` and client B without any memory advisor. A passes only question/ID, while B manually loads and writes the whole turn. Write a contract test confirming both yield the same message sequence **individually**, yet never mix both on one request.

### Exercise 4 — Duplicate From Retry

Simulate an HTTP timeout after the server already wrote memory successfully. The client retries with the same `requestId`. Design an idempotency table or request registry so the second request does not create a second turn. Compare retrying an entire request vs. retrying a version-checked DB write.

### Exercise 5 — Tool Loop and Session Memory

Create a read-only mock tool returning `completedLessons=12`. Compare memory outside the tool loop, inside the tool loop, and `SessionAdvisors`. Verify model round counts and which messages are **actually persisted**, without mistaking tool rounds for a double HTTP call.

### Exercise 6 — Remediation Without Losing Real Data

Given a transcript with two `USER` entries sharing text but having different `requestId`s, and another transcript with two entries from the **same `requestId`** caused by a double-writer, propose criteria to distinguish them before deleting duplicates. Write a report covering backup, authorization checks, blast-radius limits, and rollback—never using text-based `distinct()`.

## 20. Conclusion and References

**Duplicated messages from simultaneous manual and automatic writes are a write-ownership bug.** `MessageChatMemoryAdvisor` already loads and saves the user and final assistant messages for `ChatClient`; if the service also calls `ChatMemory.add` for the same turn, history becomes `USER, USER, ASSISTANT, ASSISTANT`. The preferred fix is **one writer per turn**, verified via repository readback and prompt capture rather than guessing from final answers. In addition, prompt duplication, duplicate advisors, tool loops, reactive resubscription, and HTTP retries are separate diagnostic branches to keep distinct.

When upgrading to Spring AI 2.1.0+, **`SessionAdvisors` also manage the event log automatically**, so never manually append the same turn's request/reply. Both APIs still require conversation authorization, idempotency, protection of sensitive data, and concurrency control.

References:

- [Spring AI — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): `ChatMemory`, `MessageWindowChatMemory`, `ChatMemoryRepository`, how `MessageChatMemoryAdvisor` manages history automatically, and deprecation notes.
- [Spring AI — ChatClient API](https://docs.spring.io/spring-ai/reference/api/chatclient.html): `ChatClient`, advisors, `.messages(...)`, `.user(...)`, streaming, and request context.
- [Spring AI — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html): Memory Advisor order, `ToolCallingAdvisor`, and history mechanics in the tool loop.
- [Spring AI — ToolCallingAdvisor](https://docs.spring.io/spring-ai/reference/api/tools/tool-calling-advisor.html): `disableInternalConversationHistory()`, recursive rounds, and auto-registration.
- [Spring AI — Session Memory](https://docs.spring.io/spring-ai/reference/api/session.html): event log, active view, session repository.
- [Spring AI — Session ChatClient Integration](https://docs.spring.io/spring-ai/reference/api/session/chat-client.html): `SessionAdvisors`, request/reply event IDs, tool rounds, and single writer per session turn.
- [Spring AI — Upgrade Notes](https://docs.spring.io/spring-ai/reference/upgrade-notes.html): memory/tool ordering and migrating from legacy Chat Memory.
