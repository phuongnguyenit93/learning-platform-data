# Limiting Persisted Results When the Model Errors or Returns Empty Content

> **Chapter:** MessageChatMemoryAdvisor  
> **Module:** SPRING_AI_MEMORY_ADVISORS  
> **Scope:** Context management with `ChatMemory`, `ChatMemoryRepository`, and Advisors attached to `ChatClient`; emphasis on message windows, privacy, cost, `VectorStore` semantic memory, and consistency.  
> **Hands-on API branch:** Spring AI **2.0.x** with Java 17+. Spring AI 2.1.x marked legacy chat memory APIs as deprecated; see the end of this lesson.

## 1. A Question Does Not Always Have an Answer

In the normal case, a conversation turn is saved as two messages with clear roles:

```text
USER:      "What is MessageChatMemoryAdvisor used for?"
ASSISTANT: "It loads and updates conversation history."
```

Yet a model request can **time out**, hit rate limits, return HTTP 500, get policy-filtered, drop mid-stream, or return a result with no useful content. If every `ChatClient` call is treated as a completed turn, the memory store can end up with a **USER lacking a corresponding ASSISTANT**, or an `AssistantMessage` with blank text.

Consequences can include:

- The next turn sees an unanswered question and the model misreads the conversation state.
- `MessageWindowChatMemory` loses slots to a failed question, evicting older turns.
- Some model providers reject messages with invalid structure or blank content.
- Retries repeating the same question lengthen memory, increasing tokens and cost.
- The application reports success to the user even though persistence failed or the answer was empty.

**Lesson objective:** determine precisely what `MessageChatMemoryAdvisor` saves at each step; choose an appropriate memory-writing policy, check for errors and empty responses; and control retries, streaming, privacy, and concurrent writes.

## 2. Lifecycle of MessageChatMemoryAdvisor in Spring AI 2.0.x

`MessageChatMemoryAdvisor` retrieves the conversation ID from the Advisor context parameter `ChatMemory.CONVERSATION_ID`. There is no default ID:

```java
String answer = chatClient.prompt()
        .user("Which topic did I study last time?")
        .advisors(a -> a.param(
                ChatMemory.CONVERSATION_ID, conversationId))
        .call()
        .content();
```

Two parts of the Advisor must be distinguished:

1. **`before()`:** reads the conversation's memory, merges it into the prompt, and **writes the current USER to `ChatMemory` before calling the model**.
2. **`after()`:** when the Advisor chain returns a `ChatClientResponse` normally, extracts outputs from `ChatResponse.getResults()` and adds them to `ChatMemory`.

```mermaid
sequenceDiagram
    participant Service as Application service
    participant Advisor as MessageChatMemoryAdvisor
    participant Memory as ChatMemory
    participant Model as ChatModel
    Service->>Advisor: Request + conversationId
    Advisor->>Memory: get(conversationId)
    Memory-->>Advisor: current message window
    Advisor->>Memory: add(USER)
    Advisor->>Model: Prompt with history + USER
    alt Model returns response
        Model-->>Advisor: ChatResponse
        Advisor->>Memory: add(ASSISTANT outputs)
        Advisor-->>Service: ChatClientResponse
    else Model throws exception
        Model--xAdvisor: Exception
        Advisor--xService: Propagate error
        Note over Memory: USER may already be saved
    end
```

**Core point:** saving USER and saving ASSISTANT **do not form a single business transaction**. Model-step failures occur *after* `before()` has already written USER, so never assume memory rolls back automatically.

### 2.1. Pseudocode of Both Steps

This is a **simplified description of the processing flow**, not verbatim source code or an API to copy:

```java
// before()
String id = getConversationId(request.context());
List<Message> old = chatMemory.get(id);
ChatClientRequest enriched = mergePromptWithHistory(request, old);
Message user = enriched.prompt().getLastUserOrToolResponseMessage();
chatMemory.add(id, user); // Before model
return enriched;

// after()
List<Message> assistantOutputs = List.of();
if (response.chatResponse() != null) {
    assistantOutputs = response.chatResponse().getResults().stream()
            .map(g -> (Message) g.getOutput())
            .toList();
}
chatMemory.add(getConversationId(response.context()), assistantOutputs);
return response;
```

With `MessageWindowChatMemory`, `add(id, List.of())` adds no new assistant message, yet may still read and re-save the snapshot. **Important distinction:** if a generation actually contains `AssistantMessage("")`, the Advisor can insert that empty message into memory because `after()` has no `getText().isBlank()` filter.

## 3. Behavior Table: Model Errors, Missing Responses, and Blank Text

Assume the conversation ID is valid and `before()` successfully wrote USER:

| Case | Does `after()` Run? | Possible State Left in Memory | Policy to Consider |
| --- | --- | --- | --- |
| Model returns valid assistant text | Yes | USER and ASSISTANT | Recognize turn as successful |
| Model throws exception in `ChatModel.call` | Typically no | USER without assistant | Mark `FAILED`, consider retry |
| HTTP 429, 5xx, or timeout throwing exception | Typically no | USER without assistant | Backoff, idempotency, cost caps |
| `ChatClientResponse` wrapper has `chatResponse() == null` | Yes if chain returns wrapper normally | Appends empty output list | Mark `NO_RESPONSE` |
| `ChatResponse.getResults()` is empty | Yes if chain returns response | No new assistant | Do not report “answered” |
| `AssistantMessage` exists but `getText()` is blank | Yes if no other error | **May persist blank assistant** | Validate by payload type |
| Multiple generations, one blank output | Yes | May persist multiple outputs, including blank | Govern accepted candidates |
| Assistant is a tool call or non-text media | Depends on tool flow | Payload may be meaningful despite blank text | Do not discard solely by text |
| Stream errors or client cancels | Do not assume a complete `after()` | USER may be saved, ASSISTANT depends on stream progress | Track cancel/error/complete |
| Missing conversation ID at start of `before()` | No | Normally USER not added yet | Pass ID on every request |

These three cases are **not identical**:

- **No `ChatResponse`**: no chat result returned by the chain at all.
- **Response present but `getResults()` empty**: no generation to convert into an assistant message.
- **Generation present but assistant text blank**: the `AssistantMessage` object still exists and may have been persisted.

Therefore, `.call().content()` returning `null` or an empty string **does not prove** the repository lacks an assistant message. To know for sure, inspect `ChatResponse` and the actual contents of `ChatMemoryRepository`.

## 4. Failures Can Occur Before or After the Model Runs

| Failure Point | Example | Possible Resulting State |
| --- | --- | --- |
| `getConversationId` | Missing/null parameter | Rejected before saving USER |
| `chatMemory.get` | DB/Redis unavailable | USER not written; model not called |
| `chatMemory.add(id, USER)` | Repository write failure | Model likely not called; DB commit uncertain on network error |
| `ChatModel.call` | Timeout, provider error | USER already written if `before` completed |
| `chatMemory.add(id, ASSISTANT)` | Repository fails in `after` | Model generated response, yet saving answer failed |
| HTTP connection to client drops | Slow response delivery, network loss | Model and memory may have completed even though client saw an error |

**An error at the HTTP client does not mean the model did not run**, because the failure can happen *after* the provider processed and billed the request. When retrying, use a per-turn idempotency key separate from the conversation ID.

## 5. ChatClient with Default Advisor: What Is Guaranteed?

A typical Spring Boot configuration:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class MemoryAdvisorConfiguration {

    @Bean
    ChatMemory chatMemory(ChatMemoryRepository repository) {
        return MessageWindowChatMemory.builder()
                .chatMemoryRepository(repository)
                .maxMessages(20)
                .build();
    }

    @Bean
    ChatClient chatClient(ChatClient.Builder builder, ChatMemory memory) {
        return builder.defaultAdvisors(
                MessageChatMemoryAdvisor.builder(memory).build())
                .build();
    }
}
```

With this client, you can validate text before sending it to the UI:

```java
try {
    String text = chatClient.prompt()
            .user("Please explain Memory Advisor.")
            .advisors(a -> a.param(
                    ChatMemory.CONVERSATION_ID, conversationId))
            .call()
            .content();

    if (text == null || text.isBlank()) {
        // Response lacks sufficient text to display as an answer.
        // Does NOT mean memory skipped writing USER/ASSISTANT.
        System.out.println("No text answer available.");
    }
}
catch (RuntimeException error) {
    // Do not log prompts or personal data when recording errors.
    System.out.println("Request did not complete.");
}
```

Checking `text.isBlank()` **after `.call().content()` does not prevent** writes the Advisor already performed. Thus this pattern suits **controlling UI display**, not enforcing a “commit only after a valid answer” policy.

## 6. Choose a Memory-Writing Policy Before Writing Error Handling

| Policy | When the Model Errors | Strengths | Limitations |
| --- | --- | --- | --- |
| **Keep sent USER** | USER may remain in active memory | Assistant knows what the user tried asking | May lack assistant reply and cause early eviction |
| **Commit completed turns only** | Neither USER nor ASSISTANT added | Memory retains successful turns | Must manage write flow and concurrency manually |
| **Store turn status separately** | `FAILED` or `EMPTY` event in audit store | Tracks retries and explains errors to UI | Not prompt memory; requires retention/authorization |
| **Return business error without saving as assistant speech** | UI shows error code and retry button | Prevents model from treating infra errors as replies | Must decide whether to keep USER in memory |

Separate **active memory** from **full chat history/event log**. The event log can store `requestId`, statuses `PENDING / SUCCEEDED / FAILED / EMPTY / CANCELLED`, and timestamps per policy, while `ChatMemory` holds only messages approved for context.

Never save errors like “HTTP 503” as an `AssistantMessage` as if the model said it. And never wipe the entire history just because a single request failed.

## 7. Example: Commit the USER/ASSISTANT Pair Only After Valid Text Arrives

For **text-only chat without tool calls**, if business requirements forbid adding failed turns to memory, you can call `ChatModel` directly and manually save both messages **after** the response passes validation. **Do not attach `MessageChatMemoryAdvisor` to this flow**, because the Advisor would write USER before the model runs.

```java
package com.example.memory;

import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.model.Generation;
import org.springframework.ai.chat.prompt.Prompt;

public final class SuccessfulTurnService {

    private final ChatModel chatModel;
    private final ChatMemory memory;

    public SuccessfulTurnService(ChatModel chatModel, ChatMemory memory) {
        this.chatModel = Objects.requireNonNull(chatModel);
        this.memory = Objects.requireNonNull(memory);
    }

    public String ask(String conversationId, String question) {
        if (conversationId == null || conversationId.isBlank()) {
            throw new IllegalArgumentException("Conversation ID required");
        }
        if (question == null || question.isBlank()) {
            throw new IllegalArgumentException("Question must not be blank");
        }

        List<Message> prompt = new ArrayList<>(memory.get(conversationId));
        UserMessage user = new UserMessage(question);
        prompt.add(user);

        // Exception from model -> memory.add is not called in this method.
        ChatResponse response = chatModel.call(new Prompt(prompt));
        Generation first = response == null ? null : response.getResult();
        AssistantMessage assistant =
                first == null ? null : first.getOutput();

        // Accept only a single TEXT answer with no tool calls or media.
        if (assistant == null
                || assistant.getText() == null
                || assistant.getText().isBlank()
                || assistant.hasToolCalls()
                || !assistant.getMedia().isEmpty()) {
            throw new IllegalStateException(
                    "No complete text response to persist");
        }

        memory.add(conversationId, List.of(user, assistant));
        return assistant.getText();
    }
}
```

**Limitations of this example:**

1. If the model throws an exception or returns a response lacking valid text, the method never calls `memory.add` for the new turn.
2. Both messages are passed in **one logical call** `memory.add(id, List.of(user, assistant))`, avoiding the pattern of writing USER first and ASSISTANT later.
3. This does **not** create an atomic transaction across concurrent requests. `MessageWindowChatMemory` still performs read–merge–trim–save; two concurrent requests for the same ID can suffer lost updates.
4. This code handles **text-only** answers; it intentionally rejects outputs with tool calls or media because those require workflows/repositories supporting structured payloads.
5. Moving from `ChatClient` to `ChatModel` directly loses automatic client Advisors, tool loops, RAG, prompt options, and streaming; to use them, you must rebuild an appropriate pipeline.

In production apps, verify the conversation ID belongs to the authenticated tenant/user before `memory.get`. Configure `maxMessages` large enough to keep essential turns while monitoring provider token usage and costs.

### Why Shouldn't You Roll Back with clear()?

The following code is **wrong**:

```java
try {
    chatClient.prompt().user(question)
            .advisors(a -> a.param(
                    ChatMemory.CONVERSATION_ID, conversationId))
            .call().content();
}
catch (RuntimeException ex) {
    memory.clear(conversationId);  // WRONG: wipes all previous turns!
}
```

`clear(id)` deletes memory for the entire conversation, not a single turn. Moreover, `before()` adding USER may already have triggered `MessageWindowChatMemory` to evict older turns; deleting the trailing USER **does not restore** evicted history. If business logic requires exact rollback, you need event versioning, transactions/locking, and controlled restoration. Never overwrite the repository with an old snapshot if another request could have written newer data.

## 8. Empty Data: Inspect by Type, Not Just getText()

A `ChatResponse` can lack generations, and an `AssistantMessage` can have blank text yet contain tool calls or media. Example inspecting text-level conditions:

```java
// Assumes chatModel and prompt were created in the app/test.
ChatResponse response = chatModel.call(prompt);

boolean missingResponse = response == null;
boolean emptyResults = response != null
        && (response.getResults() == null
            || response.getResults().isEmpty());
boolean blankFirstOutput = response != null
        && response.getResult() != null
        && response.getResult().getOutput() != null
        && (response.getResult().getOutput().getText() == null
            || response.getResult().getOutput().getText().isBlank());
```

| Output | Could It Be Meaningful? | Action |
| --- | --- | --- |
| `AssistantMessage("Hello")` | Yes | Treat as a valid candidate text response |
| `AssistantMessage("")` with no other payload | Typically no | Do not treat as an answered turn |
| Blank assistant text but has `toolCalls` | Yes, it is a tool-calling step | Wait for tool result/final answer; do not save as text answer |
| Audio/image response without text | Possibly | Use a media-aware schema; do not filter blindly |
| Response with content-filtered finish reason | Not a successful reply | Handle per provider and application policy |
| Multiple generations | Possibly | Define clearly which candidate the UI and memory accept |

`MessageChatMemoryAdvisor.after()` converts **the generations in `getResults()`** into messages, not necessarily only the single candidate displayed by `.content()`. When a provider returns multiple results, test specifically for one blank output alongside one text output. Some traditional repositories filter out tool messages; stripping tool payloads can leave subsequent history invalid.

## 9. Streaming: Completion, Errors, Cancellation, and Incomplete Chunks

When using `chatClient.prompt().stream()`, the Advisor runs `before()` on the reactive path and passes the result stream through `ChatClientMessageAggregator` to build an aggregated response and call `after()`. Distinguish:

- **Subscribe:** stream begins processing; USER may be added to memory before the first token arrives.
- **Complete:** stream completes normally; the aggregator can combine chunks and invoke `after()`.
- **Error:** stream terminates with an exception; do not assume a complete response reached `after()`.
- **Cancel:** client/user cancels the subscription; do not assume the assistant message was saved completely.
- **Partial response:** receiving some text chunks does not mean a valid final answer exists or was written to the repository.

```mermaid
flowchart TD
    START["Subscribe stream"] --> BEFORE["Advisor.before()<br/>writes USER"]
    BEFORE --> DECIDE{"Terminal signal?"}
    DECIDE -->|Complete| AGG["Aggregator<br/>aggregated response if available"]
    AGG --> AFTER["Advisor.after()<br/>may persist ASSISTANT"]
    DECIDE -->|Error| FAILED["Record FAILED<br/>in service"]
    DECIDE -->|Cancel| CANCEL["Record CANCELLED<br/>in service"]
    FAILED -.-> LEFT["USER may remain in memory"]
    CANCEL -.-> LEFT
```

**Observation-only** example without altering memory persistence policy:

```java
import java.util.concurrent.atomic.AtomicReference;
import reactor.core.publisher.Flux;
import reactor.core.publisher.SignalType;

// Create a dedicated variable per request/stream; never use a global field.
AtomicReference<SignalType> termination = new AtomicReference<>();

Flux<String> chunks = chatClient.prompt()
        .user(question)
        .advisors(a -> a.param(
                ChatMemory.CONVERSATION_ID, conversationId))
        .stream()
        .content()
        .doFinally(termination::set);

// Once subscribed and the stream finishes, termination can be:
// ON_COMPLETE, ON_ERROR, or CANCEL.
```

`doFinally` runs on complete, error, or cancel, yet **does not make USER and ASSISTANT an atomic write**. Never manually save each chunk as a new `AssistantMessage`: that creates many fragmented messages, bloats the window abnormally, and can break tool-call ordering.

When streaming responses must be committed only upon “complete valid content received,” the application needs a bounded buffer, completion tracking, content validation, and **single-write commit**. Implement this via controlled event processing or an appropriate Session Memory architecture; avoid relying solely on `doFinally` to undo memory written during `before()`.

## 10. Retries and Idempotency: One Question Can Appear Twice

Consider a request with `requestId=R1`:

```text
R1: USER saved -> provider timeout -> API returns error
R2: same content retried -> USER saved again -> model returns ASSISTANT
```

Without a retry policy, memory can become:

```text
USER: "What am I studying?"
USER: "What am I studying?"
ASSISTANT: "You are studying Spring AI."
```

This is not necessarily an ordering bug in the repository: the retry attempts themselves were recorded as separate USER messages. Repeated questions increase tokens, occupy window space, and can lead the model to interpret repetition as emphasis.

**Recommended anti-duplication design:**

1. Use `conversationId` to **partition conversations**; use `requestId` or `turnId` to **identify one logical question submission**. Both IDs serve different purposes.
2. Maintain a dedicated status table keyed by `(tenantId, conversationId, requestId)` with states such as `PENDING`, `SUCCEEDED`, `FAILED`, `EMPTY`, `CANCELLED`.
3. Define a policy for retries with the same idempotency key: return the existing result or resume the failed turn without recording a duplicate turn.
4. Cap retry attempts, apply backoff for transient errors, and enforce timeouts and per-provider circuit breakers.
5. Guard against late arrivals: a response from an older request must not overwrite content from a newer turn.

Do not use the raw question text as the sole idempotency key: a user may intentionally ask the same question again after context changes. Never use a single `conversationId` as the key across *all* retries of a conversation.

## 11. The Memory Window Can Evict Turns Even When the Model Fails

Suppose `MessageWindowChatMemory` has `maxMessages=5` and initial memory:

```text
SYSTEM | U1 A1 | U2 A2
```

In `before()`, new USER `U3` is written; the total becomes 6 messages. The algorithm preserves `SystemMessage` and trims along turn boundaries, so memory can become:

```text
SYSTEM | U2 A2 | U3
```

If the model times out, **`U3` remains in memory without `A3`**, while `U1`/`A1` have already been evicted. Consequently:

- A failed question can still cause loss of older context.
- Deleting `U3` alone does not restore `U1`/`A1` if the repository does not retain full history.
- Increasing `maxMessages` does not guarantee absolute safety: one long message still consumes many tokens.
- A JDBC/NoSQL repository helps memory survive restarts, yet does not turn the window into full chat history or recover evicted turns.

### Concurrent Requests Amplify the Risk

When two requests with the same `conversationId` run concurrently, both can read the same snapshot and call `saveAll` with differently updated lists:

```text
Request A: read -> add(U3) -> call slow model -> add(A3)
Request B: read -> add(U4) -> call fast model -> add(A4)
```

Results can break logical order or lose updates depending on repository and write timing. `ConcurrentHashMap` does not make the entire read–modify–write cycle atomic, and transactional databases still require proper locking/versioning.

When strong consistency is mandatory, serialize by conversation ID at the service/queue layer or use optimistic locking, transactional event logs, and idempotent retries. Never assume `ChatClient` being thread-safe means memory updates are automatically serialized.

## 12. Tool Calling and Semantic Memory: Not Only Text

In Spring AI 2.0.x, `MessageChatMemoryAdvisor` defaults to order **`Ordered.HIGHEST_PRECEDENCE + 200`**, sitting outside `ToolCallingAdvisor` (default **`HIGHEST_PRECEDENCE + 300`**). It typically sees only the user question and the **final answer** of the tool-calling loop, without saving all intermediate `ASSISTANT(tool_call)` and `TOOL(tool_result)` messages.

A tool-call message may **have blank text** while still carrying `toolCallId`, tool name, and JSON arguments. If the full workflow must be saved or replayed, never use “blank text” as a criterion to discard every message; choose repositories and APIs that support structured payloads. Some traditional `ChatMemoryRepository` implementations filter out tool messages.

When combining with `VectorStoreChatMemoryAdvisor`:

- Vector retrieval selects memories by semantic similarity, **not** guaranteed conversation chronology.
- Evicting failed messages from windowed memory **does not** automatically delete their embeddings from the vector index.
- Do not automatically index failed questions, secrets, blank outputs, or unauthorized data into a Vector Store just to “remember longer.”
- To honor deletion requests, synchronize retention and ACLs across the memory repository, full history, vector store, audit logs, and backups.

## 13. Observing Failures Without Logging Private Data

When investigating, prioritize **metadata** over verbatim prompts and answers:

| Field | Purpose |
| --- | --- |
| `requestId`, internal or hashed `conversationId` | Correlate events for the exact turn |
| Model status `SUCCEEDED/FAILED/FILTERED/TIMEOUT` | Separate provider errors from blank content |
| Number of `generations` and text length | Detect missing or blank responses |
| Message counts by role before/after | Detect unpaired USER or eviction |
| Stream termination `COMPLETE/ERROR/CANCEL` | Know whether the response finished |
| Memory write status and repository latency | Separate model success from persistence failure |
| Retry count, model calls, input/output tokens | Track cost even when clients time out |

Do not log raw `ChatResponse` payloads, assistant tool arguments, or full contexts in production unless governed by explicit data policies and access controls. Error records need TTL/retention, authorization, and deletion workflows; conversation IDs should never expose emails, phone numbers, or API keys.

## 14. Predictable Failure-Path Testing

### 14.1. Essential Test Matrix

| Test Case | Setup | What to Verify |
| --- | --- | --- |
| Success | Model returns text | USER and ASSISTANT saved in right order |
| Model throws exception | Fake `ChatModel` throws error | Default Advisor may already have saved USER |
| Response wrapper without `ChatResponse` | `chatResponse() == null` | No new ASSISTANT if `after()` still runs |
| No generations | `getResults()` is empty list | No new assistant output |
| Blank-text generation | `AssistantMessage("")` | Blank record may enter memory |
| Multiple generations | Results include text and blank output | Verify how all outputs are handled |
| Missing conversation ID | Omit Advisor parameter | `IllegalArgumentException` before saving |
| Repository fails in `before()` | Writing USER fails | Model not called or commit state uncertain |
| Repository fails in `after()` | Model succeeds but saving ASSISTANT fails | Client is not told memory persisted safely |
| Stream complete | All chunks arrive | Aggregator and memory hold expected final answer |
| Stream cancel/error | Cancelled before completion | Do not assume a complete ASSISTANT exists |
| Timeout then retry | Same idempotency key | No duplicate USER/ASSISTANT per policy |
| Nearly full window | New USER then model error | Check whether older turn was evicted |
| Two requests same ID | Concurrent calls | No lost updates after safeguards are applied |

### 14.2. JUnit 5: Service That Commits Only on Success

The following test verifies **the custom `SuccessfulTurnService` from Section 7**, not the default Advisor:

```java
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.*;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.prompt.Prompt;

class SuccessfulTurnServiceTest {

    @Test
    void failureDoesNotCommitUserMessage() {
        ChatMemory memory = MessageWindowChatMemory.builder()
                .chatMemoryRepository(new InMemoryChatMemoryRepository())
                .maxMessages(10).build();
        ChatModel model = mock(ChatModel.class);
        when(model.call(any(Prompt.class)))
                .thenThrow(new IllegalStateException("Provider unavailable"));

        var service = new SuccessfulTurnService(model, memory);
        String conversationId = "test:thread-1";

        assertThrows(IllegalStateException.class,
                () -> service.ask(conversationId, "What am I studying?"));
        assertTrue(memory.get(conversationId).isEmpty());
    }
}
```

To prove the **default Advisor** saves USER before the model errors, create a `ChatClient` with a fake `ChatModel` throwing an exception and a `MessageChatMemoryAdvisor` backed by in-memory memory. After the call throws, read `memory.get(conversationId)`: on the API branch and failure path described, USER may already be present. Do not use a custom service test to infer default Advisor behavior.

Add separate integration tests for JDBC/NoSQL repositories across restarts, blank text handling, multiple generations, tool calling, and Reactor `Flux` cancellation. Asserting only `.content()` strings is not enough; assert **the actual message list by role and order** in memory.

## 15. Applied Exercise

**Scenario:** A Spring AI teaching assistant has `MessageWindowChatMemory.maxMessages(6)`. Memory before the request:

```text
SYSTEM:    Reply in English.
USER:      I am learning ChatClient.
ASSISTANT: ChatClient manages calls to the model.
USER:      What is an Advisor?
ASSISTANT: An Advisor wraps request/response processing.
```

A student asks: “Does `MessageChatMemoryAdvisor` save anything when the model errors?”. The `before()` step writes the USER message, then the provider times out.

1. After the error, assuming `before()` finished and no concurrent requests ran, how many messages are in the window? What role is the last message?
2. Why can't you conclude “if a request errors, the repository never changes”?
3. If the window had already been full, describe how an older turn could get evicted solely because of a failed request's USER message.
4. Explain the difference between `chatResponse() == null`, `getResults().isEmpty()`, and an `AssistantMessage("")`.
5. Design a `requestId` separate from `conversationId` to prevent duplicate writes when users retry.
6. Looking at `SuccessfulTurnService`, list which `ChatClient`/Advisor capabilities would need to be rebuilt if the app used tool calls, RAG, and streaming.
7. Propose log fields that aid diagnostics without exposing learner data; explain how to delete data across memory, event logs, and Vector Store.

**Answer check for Question 1:** there were 5 messages initially. If adding one USER succeeds, the total is **6 messages**, the last message has role `USER`, and there is no new ASSISTANT. This holds when there is no repository error, no concurrent requests, and no custom rollback mechanism. These assumptions must be stated clearly in the conclusion.

## 16. Official Sources and Version Notes

This lesson uses the `ChatMemory`/`MessageChatMemoryAdvisor` API of Spring AI **2.0.x**. Starting in **2.1.0**, `ChatMemory`, traditional repositories, and `MessageChatMemoryAdvisor` are marked **deprecated**, with **Session Memory** as the replacement direction. Session stores structured events and separates stored events from the view used to build prompts; however, the application still must design commit rules, error handling, retries, and retention. Do not assume the new architecture solves all business edge cases automatically.

Reference sources:

- [Spring AI 2.0 — Chat Memory and MessageChatMemoryAdvisor](https://docs.spring.io/spring-ai/reference/2.0/api/chat-memory.html)
- [Spring AI 2.0 — ChatClient and Advisor context](https://docs.spring.io/spring-ai/reference/2.0/api/chatclient.html)
- [Spring AI 2.0 — Advisors API](https://docs.spring.io/spring-ai/reference/2.0/api/advisors.html)
- [Spring AI — MessageChatMemoryAdvisor.java source (before, after, stream)](https://github.com/spring-projects/spring-ai/blob/main/spring-ai-client-chat/src/main/java/org/springframework/ai/chat/client/advisor/MessageChatMemoryAdvisor.java)
- [Spring AI — MessageWindowChatMemory.java source (add, process, eviction)](https://github.com/spring-projects/spring-ai/blob/main/spring-ai-model/src/main/java/org/springframework/ai/chat/memory/MessageWindowChatMemory.java)
- [Spring AI — Tool Calling, memory outside the tool-calling loop](https://docs.spring.io/spring-ai/reference/api/tools.html)
- [Spring AI — Upgrade Notes: deprecated chat memory and Session Memory](https://docs.spring.io/spring-ai/reference/upgrade-notes.html)
- [Spring AI — Current Chat Memory and migration guide](https://docs.spring.io/spring-ai/reference/api/chat-memory.html)

**Conclusion:** `MessageChatMemoryAdvisor` automatically loads and persists memory, yet **does not provide a transaction across the full USER–ASSISTANT turn**. USER can be saved before the model fails; empty responses take several forms with different impacts. To restrict what results get saved, an application needs response acceptance rules, per-turn commit/idempotency logic, targeted error-path tests, and clear data policies—not merely checking whether `.content()` is empty.

