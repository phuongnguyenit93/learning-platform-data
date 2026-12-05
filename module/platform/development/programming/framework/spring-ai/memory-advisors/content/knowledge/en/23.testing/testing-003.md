# Testing Message Ordering and Turn-Boundary Splitting

## 1. Why can't you just count messages?

A Spring AI learning assistant uses `ChatMemory` to store history and `ChatClient` to call a Chat Model. After several turns, you see that the repository still has five messages. That **does not prove** the model will receive a valid conversation:

- An `AssistantMessage` might appear **before** the `UserMessage` question it answers.
- A `ToolResponseMessage` might remain after the message containing the tool call was trimmed away.
- One model call sequence may span **multiple rounds** while still belonging to **one user turn**.
- A filter that keeps only `ASSISTANT` and `TOOL` can cause the view to begin mid-turn.
- Two concurrent requests with the same `conversationId` can interleave saved messages.
- A compaction can shrink the active view while the full session event log retains the historical sequence.

Therefore, the most important tests do not ask “how many messages remain?”—they ask:

1. **Is the order right?** Messages are stored and placed into the prompt in the logical order of the events that occurred.
2. **Are turn boundaries intact?** Context trimming never leaves a half-turn with tool calls missing results or vice versa.
3. **Are roles right?** `USER`, `ASSISTANT`, `TOOL`, and `SYSTEM` are never accidentally swapped.
4. **Do messages belong to the right conversation?** Data from different principals or tenants is never mixed.
5. **Which data layer is under test?** Raw repository, memory window, Session active view, or final prompt.

This lesson belongs to the **Testing** chapter of the **SPRING_AI_MEMORY_ADVISORS** module. The overall module covers managing context with `ChatMemory`, `ChatMemoryRepository`, and `ChatClient` Advisors; storing/retrieving messages, bounding windows, combining semantic memory from a Vector Store, and maintaining privacy, cost control, and consistency. The focus of this lesson is **verifying the structure and ordering of history** before relying on LLM answers.

### Learning outcomes

After studying this lesson, you can:

- Define *turn*, *model round*, and *message* as used in Spring AI 2.1.
- Write unit tests for `MessageWindowChatMemory` ensuring eviction **does not cut mid-turn**.
- Write integration-style tests for `SessionService` and `EventFilter.lastN` verifying the window **expands back to the start of the turn**.
- Validate tool call/result pairs by **ID, role, and order**, including multi-tool responses.
- Capture `Prompt.getInstructions()` to test what actually goes into the Chat Model.
- Distinguish full log, active view, summary, synthetic events, and message filters.
- Catch bugs caused by streaming, tool loops, retries, concurrent writes, wrong IDs, and repositories that drop certain message types.

## 2. Message, round, and turn contracts

### 2.1. The smallest unit: `Message`

Common types in Spring AI:

| Java Type | `MessageType` | Role |
| --- | --- | --- |
| `SystemMessage` | `SYSTEM` | Application instruction; not counted as a user turn |
| `UserMessage` | `USER` | Starts a new turn |
| `AssistantMessage` | `ASSISTANT` | Model response; may carry **tool calls** |
| `ToolResponseMessage` | `TOOL` | Tool result linked to a preceding assistant call |

In Spring AI 2.1, `Message` also supports **content parts** for text, media, reasoning, and tool calls/results. This lesson illustrates with text and tool calls; in production, **do not** collapse every message to `getText()` and assume multimodal data was preserved.

### 2.2. Where does a turn start?

In Session Memory 2.1, a *turn* starts at a `UserMessage` and includes **all subsequent messages up to the next `UserMessage`**. For example:

```text
TURN 1
  USER: "What is ChatMemory?"
  ASSISTANT: "An abstraction for maintaining context."

TURN 2
  USER: "Find the lesson explaining Advisors and answer."
  ASSISTANT(tool_call id=call-7, name=searchCourse)
  TOOL(result for call-7): "Found documentation..."
  ASSISTANT: "Here is the explanation..."

TURN 3
  USER: "Give another example."
  ASSISTANT: "Here is another example..."
```

**TURN 2 has four messages yet is only one turn.** The model was invoked multiple times; those are **model rounds**, not multiple new user turns.

### 2.3. Why do turn boundaries matter with tool calling?

Suppose the application trims away `ASSISTANT(tool_call id=call-7)` while keeping `TOOL(result call-7)`. The provider may reject the prompt because a tool result has no matching call.

The symmetric failure: keeping the tool call while dropping its result. The provider may complain about an unanswered call. With a *paused tool confirmation* in the event log, a tool call without a result yet **can be valid state at the storage layer**, yet **that does not mean you should send that incomplete sequence verbatim to the model** in a subsequent prompt.

### 2.4. An integrity diagram

```mermaid
flowchart LR
    U1["USER U1"] --> A1["ASSISTANT A1"]
    A1 --> U2["USER U2"]
    U2 --> TC["ASSISTANT tool_call call-7"]
    TC --> TR["TOOL result call-7"]
    TR --> AF["ASSISTANT final"]
    AF --> U3["USER U3"]
    U3 --> A3["ASSISTANT A3"]
```

When selecting a recent window, a valid **cut point** is before `USER U2` or before `USER U3`, not before `TOOL result call-7`. A proper test suite must explicitly verify this cut point.

## 3. Defining invariants to test

A test suite can state invariants such as:

| Code | Invariant | How to verify |
| --- | --- | --- |
| O1 | Messages in a single read are returned **oldest → newest** | Compare role/text/event ID in sequence |
| O2 | When conversation messages remain, the start (excluding system/preamble) begins with `USER` | Inspect the appropriate first element |
| O3 | Never cut a turn into a trailing fragment and treat it as a full turn | Seed multi-message turns, apply window/compaction |
| O4 | `ToolResponse` answers the exact tool call ID and tool name | Verify `ToolCall.id` and `ToolResponse.id` |
| O5 | No tool result appears before its corresponding assistant tool call | Scan the list sequentially |
| O6 | A model round is not counted as a new user turn | Count user turn starts rather than model calls |
| O7 | `SYSTEM` follows its dedicated policy | Test system pinning/replacement without adding to turn count |
| O8 | Different IDs never cross-retrieve messages | Call API for A/B and compare |
| O9 | Full session log loses no events due to compaction | Compare before/after compaction |
| O10 | Prompt actually sent to the model has valid ordering | Capture `Prompt` on a fake Chat Model |
| O11 | Retries and concurrent writes never drop/duplicate events outside contract | Test idempotency IDs, version/CAS, or turn serialization |
| O12 | Streaming error/cancel is never treated as a completed turn | Distinguish `onComplete`, `onError`, `cancel` |

**Do not cram every invariant into one giant assertion.** When a test fails, you need to know whether it is an ordering bug, wrong role, split turn, missing result, authorization leak, or missing persistence.

### 3.1. Scope of invariants

Distinguish between:

- **Raw event log:** may contain in-flight turns, tool calls awaiting approval, compaction boundaries, and app events; not every turn must be finished.
- **Memory window:** contains only messages within the retention policy; older turns may be absent.
- **Session active view:** holds effective messages for prompt building; may include a **synthetic summary turn**.
- **Prompt sent to model:** must be valid per provider rules and access policy; Session read guard may strip incomplete tool exchanges.
- **UI transcript:** may hold streaming chunks; not yet a final assistant message.

Only enforce “every tool call has a result” on **completed turns or prompts that must be closed**, not on every raw event log snapshot in `AWAITING_APPROVAL` state.

## 4. Spring AI 2.1: `MessageWindowChatMemory` cuts at turn boundaries

`MessageWindowChatMemory` is the implementation of the legacy `ChatMemory` API. It retains up to `maxMessages` messages (default 20) and, when exceeded, **evicts whole old turns** instead of cutting at an exact message count if that point falls mid-turn.

Per Spring AI 2.1's contract:

1. Start from the repository's existing messages plus incoming messages.
2. Handle `SystemMessage` separately: **keep system**, and if a new system message arrives, replace older ones per policy.
3. If total exceeds `maxMessages`, compute the raw removal index by message count.
4. If the cut lands on `ASSISTANT` or `TOOL`, **advance the cut forward to the next `UserMessage`**.
5. Remove all non-system messages before the cut point.

**Consequence:** `maxMessages` is an **upper bound**, not a guaranteed count of retained messages. If a single turn is longer than the window itself, all non-system messages of that turn may be evicted.

### 4.1. Example with a 5-message window

Initial:

```text
S  U1 A1 U2 A2       (5 messages)
```

Append `U3 A3`:

```text
S  U1 A1 U2 A2 U3 A3       (7 messages)
         ^ raw cut lands on U2
```

Result:

```text
S  U2 A2 U3 A3              (5 messages)
```

There are two valid cut points in the example: before `U2` and before `U3`. Since the raw cut already lands on `U2`, the algorithm keeps the last two turns. `SYSTEM` does not become a user turn.

### 4.2. Case where the cut point falls mid-turn

Assume no system message:

```text
U1 A1  U2 A2[tool_call] T2[tool_result] A2-final  U3 A3
             ^ raw cut point (maxMessages=5)
```

With `maxMessages=5`, the 8-message sequence must drop at least 3. The raw cut index lands at the fourth position (`A2[tool_call]`), **not a turn start**. The algorithm advances to `U3` and drops everything before it.

Correct result:

```text
U3 A3
```

Do not expect “keep exactly 5 messages,” because mechanically taking the last five would begin midway through turn 2.

### 4.3. Window smaller than a single turn

If `maxMessages=3` while one turn has `U2 + A(tool call) + T(result) + A(final)` = 4 messages, the entire turn may be evicted. This is **contracted behavior**, not a random repository loss.

If your application frequently runs long tool-calling turns, size the window for a typical turn or move to Session Memory with suitable active-view/compaction settings.

## 5. JUnit 5: testing exact ordering and window eviction

Examples use **JUnit 5** and Spring AI 2.1; no live LLM or real database is required. `InMemoryChatMemoryRepository` fits deterministic unit tests with small histories.

### 5.1. Testing both roles and content

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.memory.repository.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.MessageType;
import org.springframework.ai.chat.messages.SystemMessage;
import org.springframework.ai.chat.messages.UserMessage;

class MessageWindowTurnBoundaryTest {

    @Test
    void evictsOldestWholeTurnAndPreservesOrder() {
        ChatMemory memory = MessageWindowChatMemory.builder()
            .chatMemoryRepository(new InMemoryChatMemoryRepository())
            .maxMessages(5)
            .build();

        String id = "unit-order-1";

        memory.add(id, List.of(
            new SystemMessage("You are a Java learning assistant."),
            new UserMessage("U1"),
            new AssistantMessage("A1"),
            new UserMessage("U2"),
            new AssistantMessage("A2")
        ));

        memory.add(id, List.of(
            new UserMessage("U3"),
            new AssistantMessage("A3")
        ));

        List<Message> actual = memory.get(id);

        assertEquals(List.of(
            MessageType.SYSTEM,
            MessageType.USER, MessageType.ASSISTANT,
            MessageType.USER, MessageType.ASSISTANT
        ), actual.stream().map(Message::getMessageType).toList());

        assertEquals(List.of(
            "You are a Java learning assistant.", "U2", "A2", "U3", "A3"
        ), actual.stream().map(Message::getText).toList());

        assertFalse(actual.stream().anyMatch(
            message -> "U1".equals(message.getText())));
    }
}
```

**Why is this test stronger than `assertEquals(5, actual.size())`?** Because an implementation could keep five messages yet return `[A1,U2,A2,U3,A3]`, breaking the turn boundary and losing turn 1's question. Checking the **exact list** catches that bug.

### 5.2. Limitations of in-memory tests

The test above proves `MessageWindowChatMemory` eviction rules in a single process. It **does not prove**:

- JDBC saves and reloads the exact order across restarts.
- Concurrent threads writing to the same ID avoid lost updates.
- Multimodal tool calls/results are supported by a specific repository.
- `MessageChatMemoryAdvisor` actually injects that history into the prompt.
- Data does not leak across tenants.

Those concerns require dedicated tests at their respective layers.

## 6. Java: constructing a turn with matching tool call and tool result IDs

In Spring AI 2.1, tool calls live on `AssistantMessage`, and tool results live on `ToolResponseMessage`. The two sides are linked by **tool-call ID**, not merely by name or text content.

```java
import java.util.List;

import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.ToolResponseMessage;

AssistantMessage calls = AssistantMessage.builder()
    .toolCalls(List.of(
        new AssistantMessage.ToolCall(
            "call-7", "function", "searchCourse",
            "{\"query\":\"Spring AI Memory\"}")
    ))
    .build();

ToolResponseMessage results = ToolResponseMessage.builder()
    .responses(List.of(
        new ToolResponseMessage.ToolResponse(
            "call-7", "searchCourse", "Found two lessons")
    ))
    .build();
```

The snippet above uses `AssistantMessage.ToolCall` and `ToolResponseMessage.ToolResponse`. In Spring AI 2.1, `ToolResponseMessage.getResults()` also provides `ToolResultPart` entries supporting non-text content; `getResponses()` is a compatibility view for text results.

### 6.1. A valid tool pair does not always mean a single `TOOL` entry

An assistant response can contain **two tool calls**. The results may live in one `ToolResponseMessage` containing two response items, or across multiple messages/parts depending on the provider contract. For example:

```text
USER: compare two documents
ASSISTANT tool_calls:
    call-a -> searchCourse("memory")
    call-b -> searchCourse("session")
TOOL:
    (call-a, searchCourse, "Document A")
    (call-b, searchCourse, "Document B")
ASSISTANT: conclusion
```

A validator that only checks “1 assistant tool-call message and 1 tool result message” will miss cases where one of the **two call IDs** lacks a result.

### 6.2. Invariants specific to a **completed turn**

For a finalized turn, you can require:

- `UserMessage` leads; any `SystemMessage` is handled in a separate preamble.
- When `AssistantMessage` contains tool calls, every call ID must be distinguishable or identified per the corresponding provider/confirmation protocol.
- Returned tool results must match the **exact set of call IDs and tool names**.
- No tool result precedes its assistant call.
- Only after call/result pairs are closed does a final assistant or next model step appear.
- No new `UserMessage` is inserted into a turn that still has pending results.
- `returnDirect` cases may end with a **tool result as the final output** without a final assistant message; the validator must allow this per contract.

**Do not use a completed-turn validator to reject a paused tool call awaiting approval in the raw session log.** For that state, test the `AWAITING_APPROVAL` workflow and resume policy; prompts for the model must pass through a valid read guard.

## 7. Test helper: detecting orphaned or out-of-order tool results

Below is a **custom assertion helper for completed textual turns**; it is not a built-in Spring AI validator. It uses `getToolCalls()` and `getResponses()` to check standard text messages.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.ToolResponseMessage;
import org.springframework.ai.chat.messages.UserMessage;

final class TurnAssertions {

    private TurnAssertions() {}

    static void assertCompletedToolTurn(List<Message> turn) {
        assertFalse(turn.isEmpty(), "Turn must contain messages");
        assertInstanceOf(UserMessage.class, turn.get(0));

        Map<String, String> pending = new LinkedHashMap<>();

        for (int index = 1; index < turn.size(); index++) {
            Message message = turn.get(index);

            if (message instanceof UserMessage) {
                fail("A new UserMessage starts a different turn");
            }

            if (message instanceof AssistantMessage assistant) {
                assertTrue(pending.isEmpty(),
                    "Assistant continued before required tool results");

                for (AssistantMessage.ToolCall call
                        : assistant.getToolCalls()) {
                    assertNotNull(call.id(), "Missing tool call id");
                    assertFalse(call.id().isBlank());
                    assertFalse(pending.containsKey(call.id()),
                        "Duplicate tool call id in open batch");

                    pending.put(call.id(), call.name());
                }
            }
            else if (message instanceof ToolResponseMessage tool) {
                for (ToolResponseMessage.ToolResponse result
                        : tool.getResponses()) {
                    String expectedName = pending.remove(result.id());
                    assertNotNull(expectedName,
                        "Orphan or duplicated tool result: " + result.id());
                    assertEquals(expectedName, result.name(),
                        "Tool name differs from the call");
                }
            }
        }

        assertTrue(pending.isEmpty(),
            "Completed turn has unanswered tool calls: " + pending);
    }
}
```

This is a **simple structural check for text-only completed turns**. It does not prove business correctness of tool outputs, nor does it fully handle provider-specific blank/duplicate tool-call IDs or multimodal payloads. For complex data, handle `ToolResultPart` and fallback keys `#0`, `#1` per `ToolCallDecisions.toolCallKeys(...)` according to the contract.

### 7.1. Two test cases demonstrating failure detection

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.ToolResponseMessage;
import org.springframework.ai.chat.messages.UserMessage;

class ToolTurnIntegrityTest {

    @Test
    void completeToolExchangePasses() {
        AssistantMessage call = AssistantMessage.builder()
            .toolCalls(List.of(new AssistantMessage.ToolCall(
                "call-7", "function", "searchCourse", "{}")))
            .build();

        ToolResponseMessage result = ToolResponseMessage.builder()
            .responses(List.of(new ToolResponseMessage.ToolResponse(
                "call-7", "searchCourse", "Found")))
            .build();

        assertDoesNotThrow(() -> TurnAssertions.assertCompletedToolTurn(
            List.of(
                new UserMessage("Find docs"),
                call,
                result,
                new AssistantMessage("Found the docs.")
            )));
    }

    @Test
    void orphanResultFails() {
        ToolResponseMessage result = ToolResponseMessage.builder()
            .responses(List.of(new ToolResponseMessage.ToolResponse(
                "unknown-call", "searchCourse", "Found")))
            .build();

        assertThrows(AssertionError.class,
            () -> TurnAssertions.assertCompletedToolTurn(
                List.of(
                    new UserMessage("Find docs"),
                    result,
                    new AssistantMessage("Found.")
                )));
    }
}
```

If the test helper calls JUnit's `fail(...)`, it throws `AssertionFailedError` (a subclass of `AssertionError`). That is why `assertThrows(AssertionError.class, ...)` is broad enough for the example; for stricter failure reporting, use `assertThrows(AssertionFailedError.class, ...)`.

### 7.2. When must this helper NOT be used?

Do not apply it to:
- A full event log still holding **tool calls awaiting confirmation**;
- An actively streaming turn;
- History already filtered to exclude `TOOL` or `ASSISTANT`;
- Multimodal tool results without inspecting `getResults()`;
- Server-side prompts using provider-managed conversation state instead of app-owned messages.

First define whether the **dataset under test** is “completed turns must be valid” or “the log records every state, including transient ones.”

## 8. Testing a window cut mid-tool-turn: drop the whole turn, never orphan a tool result

Using the data from section 4.2:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.memory.repository.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.ai.chat.messages.ToolResponseMessage;

class LongToolTurnEvictionTest {

    @Test
    void evictsTheEntireToolTurnWhenCutFallsInsideIt() {
        var memory = MessageWindowChatMemory.builder()
            .chatMemoryRepository(new InMemoryChatMemoryRepository())
            .maxMessages(5)
            .build();

        AssistantMessage toolCall = AssistantMessage.builder()
            .toolCalls(List.of(new AssistantMessage.ToolCall(
                "call-7", "function", "searchCourse", "{}")))
            .build();

        ToolResponseMessage toolResult = ToolResponseMessage.builder()
            .responses(List.of(new ToolResponseMessage.ToolResponse(
                "call-7", "searchCourse", "Found")))
            .build();

        String id = "unit-tool-window";

        memory.add(id, List.of(
            new UserMessage("U1"), new AssistantMessage("A1"),
            new UserMessage("U2"), toolCall, toolResult,
            new AssistantMessage("A2-final"),
            new UserMessage("U3"), new AssistantMessage("A3")
        ));

        List<Message> kept = memory.get(id);

        assertEquals(List.of("U3", "A3"),
            kept.stream().map(Message::getText).toList());

        assertEquals(2, kept.size()); // < maxMessages is valid.
    }
}
```

**Note:** this example uses `InMemoryChatMemoryRepository` so it can store and read back `ToolResponseMessage`. Legacy `JdbcChatMemoryRepository` in Spring AI 2.1 **does not support persisting tool-call/tool-response messages** and may silently filter them out, so this test **cannot** use the exact same expectation on JDBC Chat Memory. For JDBC with tool calls, prefer **Session Memory**.

## 9. Testing `ChatClient`: capture the actual `Prompt` sent to the model

A properly windowed store does not guarantee the Advisor injects messages properly into the model. Integration-style tests should use a **fake Chat Model** and capture `Prompt` after `MessageChatMemoryAdvisor` executes.

### 9.1. Two normal turns in the same conversation

```java
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.*;

import java.util.List;

import org.junit.jupiter.api.Test;
import org.mockito.ArgumentCaptor;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.memory.repository.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.MessageType;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.model.Generation;
import org.springframework.ai.chat.prompt.Prompt;

class ChatClientPromptOrderTest {

    @Test
    void secondPromptHasPreviousTurnBeforeCurrentUser() {
        ChatModel model = mock(ChatModel.class);

        when(model.call(any(Prompt.class)))
            .thenReturn(
                new ChatResponse(List.of(
                    new Generation(new AssistantMessage("A1")))),
                new ChatResponse(List.of(
                    new Generation(new AssistantMessage("A2"))))
            );

        ChatMemory memory = MessageWindowChatMemory.builder()
            .chatMemoryRepository(new InMemoryChatMemoryRepository())
            .maxMessages(10)
            .build();

        ChatClient client = ChatClient.builder(model)
            .defaultAdvisors(
                MessageChatMemoryAdvisor.builder(memory).build())
            .build();

        String id = "unit-chatclient-order";

        client.prompt()
            .user("U1")
            .advisors(a -> a.param(ChatMemory.CONVERSATION_ID, id))
            .call()
            .content();

        client.prompt()
            .user("U2")
            .advisors(a -> a.param(ChatMemory.CONVERSATION_ID, id))
            .call()
            .content();

        ArgumentCaptor<Prompt> prompts =
            ArgumentCaptor.forClass(Prompt.class);

        verify(model, times(2)).call(prompts.capture());

        List<Message> second =
            prompts.getAllValues().get(1).getInstructions();

        assertEquals(List.of(
            MessageType.USER, MessageType.ASSISTANT, MessageType.USER
        ), second.stream().map(Message::getMessageType).toList());

        assertEquals(List.of("U1", "A1", "U2"),
            second.stream().map(Message::getText).toList());
    }
}
```

This test checks **exact ordering of model input**, not merely whether a model “seems to remember” earlier content. Never use a live LLM for ordering tests because an LLM can guess answers without memory.

### 9.2. Two independent conversations

After adding turns to A, ask the same question under ID B. B's prompt **must not** contain A's U1/A1. Test with data sharing similar keywords but different facts (“A is learning Java 21”, “B is learning Python”) to catch cross-talk.

When using principals/tenants with a real database, also test B attempting to supply A's ID: the backend must **deny access before reaching the Memory Advisor**. `conversationId` is merely a lookup key, **not an authorization mechanism**.

## 10. Session Memory 2.1: event log and windows that **expand** back to turn start

`ChatMemory`, `ChatMemoryRepository`, and `MessageChatMemoryAdvisor` are marked **deprecated as of Spring AI 2.1.0**, slated for removal in 3.0. For new applications, use **Session Memory** via `SessionService` and `SessionAdvisors`.

Session Memory has two layers:

- **Full event log:** append-only, holding message events, compaction boundaries, and application events.
- **Active view:** a projection over the log used to assemble prompts; compaction/windowing **never deletes source events**.

### 10.1. Different semantics of `EventFilter.lastN`

In Session Memory 2.1:

> `EventFilter.lastN(n)` selects **at least the last n matching events** and **expands backward to the start of the turn** if the start falls inside a turn.

Consequently, **n is a lower bound**, not an upper bound. This deliberately contrasts with `MessageWindowChatMemory.maxMessages(n)`, which **shifts the cut point forward** and can retain fewer than n messages.

| API | Boundary adjustment direction | Example |
| --- | --- | --- |
| `MessageWindowChatMemory.maxMessages(5)` | **Trims forward** to the next `USER` | 8 messages may shrink to 2 |
| `EventFilter.lastN(2)` | **Expands backward in history** to the turn-opening `USER` | Last 2 events may return 4 events |
| `WindowCompactionStrategy.lastTurns(k)` | Keeps k **complete turns** | Never splits between tool call and result |
| `getActiveMessages(id)` | Reads active view per compaction/filters | May include synthetic summary |

### 10.2. Example of an `EventFilter.lastN(2)` window

```text
FULL LOG:
  U1 A1   U2 A2(tool-call) T2(tool-result) A2-final

If taking only the last 2 events:
  T2 A2-final                  <-- WRONG: missing tool call

Actual Session EventFilter.lastN(2):
  U2 A2(tool-call) T2 A2-final <-- RIGHT: preserves the whole turn
```

This is a **mandatory test case** when an application uses a memory window inside a tool loop. If a custom adapter runs SQL `LIMIT 2` and returns only the last two rows verbatim, that adapter **violates Session Memory's turn-aware contract**.

## 11. JUnit 5: testing `EventFilter.lastN` with SessionService

In tests, `DefaultSessionService` and `InMemorySessionRepository` let you create sessions and events with no model or database. Imports belong to `org.springframework.ai.session`.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.MessageType;
import org.springframework.ai.chat.messages.ToolResponseMessage;
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.ai.session.CreateSessionRequest;
import org.springframework.ai.session.DefaultSessionService;
import org.springframework.ai.session.EventFilter;
import org.springframework.ai.session.InMemorySessionRepository;
import org.springframework.ai.session.SessionService;

class SessionTurnBoundaryTest {

    @Test
    void lastTwoEventsExpandBackToStartOfToolTurn() {
        SessionService sessions = DefaultSessionService.builder()
            .sessionRepository(
                InMemorySessionRepository.builder().build())
            .build();

        String id = "unit-session-window";
        sessions.create(CreateSessionRequest.builder().id(id).build());

        var call = AssistantMessage.builder()
            .toolCalls(List.of(new AssistantMessage.ToolCall(
                "call-7", "function", "searchCourse", "{}")))
            .build();

        var result = ToolResponseMessage.builder()
            .responses(List.of(new ToolResponseMessage.ToolResponse(
                "call-7", "searchCourse", "Found")))
            .build();

        sessions.appendMessage(id, new UserMessage("U1"));
        sessions.appendMessage(id, new AssistantMessage("A1"));
        sessions.appendMessage(id, new UserMessage("U2"));
        sessions.appendMessage(id, call);
        sessions.appendMessage(id, result);
        sessions.appendMessage(id, new AssistantMessage("A2-final"));

        var recentEvents = sessions.getEvents(id, EventFilter.lastN(2));

        assertEquals(4, recentEvents.size());
        assertEquals(List.of(
            MessageType.USER,
            MessageType.ASSISTANT,
            MessageType.TOOL,
            MessageType.ASSISTANT
        ), recentEvents.stream()
            .map(event -> event.getMessage().getMessageType())
            .toList());

        assertEquals("U2", recentEvents.get(0).getMessage().getText());
        assertEquals("A2-final",
            recentEvents.get(3).getMessage().getText());

        assertEquals(6, sessions.getMessages(id).size());
    }
}
```

The test expectation is very specific: **request 2 events, receive 4 events**, because expansion must reach `U2`. The filter does not delete `U1`/`A1` from the full log.

### 11.1. When can `lastN` NOT expand?

Spring AI documentation lists exceptions:
- There is no user/turn-start before the cut point (preamble events);
- You configured `messageTypes` excluding `USER` before applying the window;
- The window exceeds the entire history.

Therefore, if you configure a filter **keeping only `TOOL` and `ASSISTANT`**, you strip away the anchor needed to locate turn boundaries. Do not treat `lastN` as a silver bullet that repairs broken filters.

### 11.2. Read filters vs. write filters

- `EventFilter`: determines **which events are read** from the log or active view.
- `MessageFilter`: determines **which messages are saved** by `SessionMemoryAdvisor` on supported paths.
- Read guard: blocks **invalid tool-call/result pairs** from entering the prompt after reading.

Configuring `messageTypes` without `TOOL` can drop tool results from the prompt even when the log has them all. Test **full log**, **filter output**, and **prompt after read guard** separately to pinpoint the cause.

## 12. Compaction: never split turns and never delete source events

When Session Memory needs to shrink context, `WindowCompactionStrategy` can keep the last k turns. Compaction writes a **`COMPACTION` boundary event**; if a summarizer is enabled, it may also record a **synthetic summary turn**.

### 12.1. Comparing the three views

```text
FULL LOG:
  U1 A1 U2 A2 U3 A3 COMPACTION
   └── older events remain in the log

ACTIVE VIEW after compaction keeping lastTurns(1):
  U3 A3

ACTIVE VIEW with summarizer, for example:
  USummary(synthetic) ASummary(synthetic) U3 A3
```

`USummary` is a **shadow user prompt** opening the summary turn, and `ASummary` is the assistant summary; they must not be counted as **two real user turns** when measuring business turn counts.

### 12.2. Testing compaction without a summarizer

```java
import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.ai.session.CreateSessionRequest;
import org.springframework.ai.session.DefaultSessionService;
import org.springframework.ai.session.InMemorySessionRepository;
import org.springframework.ai.session.SessionService;
import org.springframework.ai.session.compaction.TurnCountTrigger;
import org.springframework.ai.session.compaction.WindowCompactionStrategy;

class SessionCompactionBoundaryTest {

    @Test
    void compactionKeepsWholeTurnAndFullLog() {
        SessionService sessions = DefaultSessionService.builder()
            .sessionRepository(
                InMemorySessionRepository.builder().build())
            .build();

        String id = "unit-compaction";
        sessions.create(CreateSessionRequest.builder().id(id).build());

        for (int n = 1; n <= 3; n++) {
            sessions.appendMessage(id, new UserMessage("U" + n));
            sessions.appendMessage(id, new AssistantMessage("A" + n));
        }

        var result = sessions.compact(
            id,
            new TurnCountTrigger(2),
            WindowCompactionStrategy.builder().lastTurns(1).build()
        );

        assertFalse(result.isUnchanged());

        // getMessages reads message events across the full log, losing no history.
        assertEquals(6, sessions.getMessages(id).size());

        // Active view keeps only the final turn.
        var active = sessions.getActiveMessages(id);
        assertEquals(2, active.size());
        assertEquals("U3", active.get(0).getText());
        assertEquals("A3", active.get(1).getText());
    }
}
```

This example shows **window-only compaction** without calling a Chat Model to generate a summary. When using `ChatModelSummarizer`, the active view may contain a synthetic summary alongside retained turns; tests must check their **roles and provenance** instead of asserting `active.size()==2`.

### 12.3. Why not test by timestamp?

`SessionEvent` has a timestamp, yet **the order of the event log is append order**. `JdbcSessionRepository` uses an increasing `seq` within a session. A summary generated at compaction time may be placed ahead of recent turns in the active view across the boundary, even though it was written **after** those recent events.

Therefore:
- Test log order by **position/seq/event ID**, without re-sorting by `timestamp`.
- Test active view order via the projected list.
- Do not assume “the event with the newest timestamp is always the last message in the prompt.”

### 12.4. With a summarizer and synthetic events

Write tests using a fake `ChatModelSummarizer` (or test model) to verify:
1. Full log still retains all covered messages.
2. Active view holds a summary turn with synthetic `USER` + synthetic `ASSISTANT` per contract.
3. `EventFilter.excludeSynthetic(true)` hides them when reading for a specific purpose.
4. `CompactionRequest.currentTurnCount()` does not count synthetic users toward real turn count.
5. Subsequent compaction does not mistakenly insert a new summary into the middle of a tool exchange.

**Do not blindly apply `excludeSynthetic(true)` when assembling prompts**: you could drop the only representation of many compacted turns.

## 13. Read guard and unanswered tool calls

In Session Memory 2.1, `SessionMemoryAdvisor` inspects history so invalid tool sequences are not sent:

- An `AssistantMessage` with tool calls that lacks **all immediate matching tool results** will not be included verbatim in the prompt.
- A `ToolResponseMessage` that does not answer a preceding tool call is also stripped from the prompt.
- The Advisor logs warnings when detected, such as when a `messageTypes` filter removes `TOOL` or a tool loop fails mid-execution.

This **does not delete** messages from the event log. Separate assertions for “events saved” from assertions for “messages actually received by the model.”

### 13.1. Turn awaiting confirmation

```text
LOG:
  USER: "Book appointment"
  ASSISTANT(tool-call call-17, requiresConfirmation)
  [no TOOL RESULT yet]
```

This is a **valid pause** if the workflow is waiting for approval. However, a prompt sent to the model must never arbitrarily append a new user turn directly after an unanswered tool call.

According to Spring AI 2.1, if a prior turn left unanswered tool calls and the user submits a **new turn** instead of resuming, `SessionTurnAdvisor` may record a neutral `UNANSWERED_TOOL_RESULT` for the old calls. It **does not prove the tool never ran**, only that the log lacks a result; if a tool caused a side effect and failed before recording its result, business reconciliation is needed.

### 13.2. Read guard test matrix

| Stored data | Expected prompt | What to investigate |
| --- | --- | --- |
| Assistant tool-call + complete results | Keep pair in exact order | Check IDs/names |
| Assistant tool-call missing 1 of 2 results | Do not include incomplete pair as valid history | Were results filtered? Did tool fail? |
| Tool result with no prior call | Strip orphaned item | Was a result replayed erroneously? |
| `AWAITING_APPROVAL` pause | Do not run tool prior to approval | Backend persists paused state |
| User sends new request bypassing pause | Close pending calls per turn advisor rules | Prevent late resume producing duplicate results |
| One call ID has two tool results | Do not treat as validly completed | Duplicate delivery/race |
| Turn with `returnDirect` | Record result per session turn advisor path | Final assistant round not required |

### 13.3. Protecting tool calls goes beyond ordering

A `ToolResponseMessage` placed in the right position **does not prove the tool executed successfully**. The tool may have returned an error message or unauthorized data. Check `ToolResultPart`, business events/status, and read permissions. Never use tool text or a summary as proof that payment, data deletion, or privilege grants succeeded.

## 14. Integrating `SessionAdvisors`: inspecting prompts per model round

`SessionAdvisors` wires two Advisors:

| Advisor | Default order | Role |
| --- | --- | --- |
| `SessionTurnAdvisor` | Outside `ToolCallingAdvisor` | One `ChatClient.call()` = one turn; handles completion/compaction |
| `SessionMemoryAdvisor` | Inside tool loop | Reads active view, writes user/tool results and assistant reply **per model round** |

A Spring AI 2.1 configuration:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.session.EventFilter;
import org.springframework.ai.session.SessionService;
import org.springframework.ai.session.advisor.SessionAdvisors;

ChatClient client = ChatClient.builder(chatModel)
    .defaultAdvisors(
        SessionAdvisors.builder(sessionService)
            .memory(m -> m.eventFilter(EventFilter.lastN(50)))
            .build()
    )
    .build();

String reply = client.prompt()
    .user("Find documentation on Session Memory.")
    .tools(new CourseSearchTools(knowledgeService))
    .advisors(SessionAdvisors.session(verifiedSessionId))
    .call()
    .content();
```

`CourseSearchTools` and `knowledgeService` are application components. `verifiedSessionId` must belong to the current principal. In tests, a fake Chat Model returns one tool-call response followed by a final response. Capture both `Prompt` instances:
- **Round 1:** contains the user question for the turn.
- **Round 2:** contains history up to that point plus the tool call/result by role, without duplicate copies of earlier messages.
- **Next turn:** active history includes the final assistant reply from the previous turn.
- **Session log:** contains the data needed for reconstruction, including tool messages per contract.

Do not count model invocations to count turns; one turn can make multiple model calls. `EventFilter.lastN(50)` preserves turn boundaries, yet only **reads** data; it does not cap how many events are actually stored in the repository.

### 14.1. When can a test fail even though the system is right?

If you write:

```java
assertEquals(2, sessionService.getMessages(id).size());
```

for a turn with tool calls, the test may fail because one turn has `USER`, `ASSISTANT(tool call)`, `TOOL`, and `ASSISTANT(final)` — four messages, not counting additional tool rounds. Verify **turn structure** instead of asserting “every turn is always 2 messages.”

If you call `getMessages(id)` after compaction expecting only the active view, the test will also fail: `getMessages` returns the **full message log**. Use `getActiveMessages` to inspect the context the model receives.

## 15. Streaming: turn boundaries finalize only upon valid completion

`ChatClient.prompt().stream()` returns a `Flux`. Chunks may arrive in sequence:

```text
subscribe
  onNext("I ")
  onNext("am ")
  onNext("learning Java.")
  onComplete
```

There are two distinct things:
1. Order of **chunks** within one model response.
2. Order of **messages written to memory/session** once the reply is aggregated.

Never write each chunk as its own `AssistantMessage` and treat it as multiple assistant turns. When `MessageChatMemoryAdvisor` saves streaming output, it aggregates the final response; the user message may already have been written before the model finishes. If the stream errors or cancels, do not assume a final assistant message was saved.

### 15.1. Testing happy-path streaming

```java
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.*;

import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.memory.repository.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.MessageType;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.model.Generation;
import org.springframework.ai.chat.prompt.Prompt;

import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

class StreamingMemoryOrderTest {

    @Test
    void completedStreamPersistsOneAssistantInCorrectOrder() {
        ChatModel model = mock(ChatModel.class);
        when(model.stream(any(Prompt.class)))
            .thenReturn(Flux.just(
                new ChatResponse(List.of(
                    new Generation(new AssistantMessage("I am ")))),
                new ChatResponse(List.of(
                    new Generation(new AssistantMessage("learning Java."))))
            ));

        ChatMemory memory = MessageWindowChatMemory.builder()
            .chatMemoryRepository(new InMemoryChatMemoryRepository())
            .maxMessages(10)
            .build();

        ChatClient client = ChatClient.builder(model)
            .defaultAdvisors(
                MessageChatMemoryAdvisor.builder(memory).build())
            .build();

        String id = "stream-complete";

        StepVerifier.create(client.prompt()
                .user("What are you learning?")
                .advisors(a -> a.param(ChatMemory.CONVERSATION_ID, id))
                .stream()
                .content()
                .collectList())
            .assertNext(parts ->
                assertEquals("I am learning Java.", String.join("", parts)))
            .verifyComplete();

        List<Message> stored = memory.get(id);

        assertEquals(List.of(MessageType.USER, MessageType.ASSISTANT),
            stored.stream().map(Message::getMessageType).toList());
        assertEquals("I am learning Java.", stored.get(1).getText());
    }
}
```

This test produces **two chunks yet only one assistant message** after normal stream completion. It does not rely merely on UI text; it reads back memory.

### 15.2. Error/cancel is not a completed turn

Add two control tests:

- `Flux.concat(Flux.just(firstChunk), Flux.error(...))`: provider fails mid-stream; never record a partial assistant as a completed answer.
- `StepVerifier.create(stream).expectNextCount(2).thenCancel().verify()`: subscriber cancels; never treat `doFinally(CANCEL)` as `onComplete`.

A `take(2)` can complete downstream while **canceling upstream**, so when inspecting state be explicit about which signal path you are observing. When an app must persist partial transcripts for the UI, mark them `INCOMPLETE` separately rather than inserting them into memory as normal final assistant replies.

## 16. JDBC and ordering: verify against a real store, do not sort by timestamp

`JdbcChatMemoryRepository` in Spring AI 2.1 stores `sequence_id` to read messages **oldest → newest**; `timestamp` in metadata is for display or analytics. When two messages share the same timestamp, ordering is still determined by the repository's sequence/index, not by sorting manually on `createdAt`.

### 16.1. What should integration tests verify?

1. Set up a dedicated test database with schema/dialect matching your Spring AI version.
2. Write 2–3 turns via `ChatMemory`; read back with a different repository instance pointing to the **same database**.
3. Assert exact role and text order.
4. Restart the context or open a new connection and read back to confirm persistence.
5. Add a new `SystemMessage` and verify the policy keeps the new system and drops the old one per config.
6. If you need tool transcripts with JDBC, **do not assume legacy JDBC Chat Memory retains tool messages**; use Session Memory's `JdbcSessionRepository`.
7. Read using a different conversation ID; the repository must return only the requested ID.
8. Verify owner/tenant authorization **before** letting the caller access any ID.

### 16.2. Do not use timestamp in place of event order

```sql
-- Illustration for inspecting stored message order:
-- exact schema/column names depend on dialect and Spring AI version.
SELECT *
FROM SPRING_AI_CHAT_MEMORY
WHERE conversation_id = :conversation_id
ORDER BY sequence_id ASC;
```

This SQL is **illustrative for inspection**, not an instruction to alter Spring AI-managed tables. Use `ChatMemory.get(...)`/`SessionService.getEvents(...)` in application tests first; query SQL directly only when diagnosing persistence/dialect issues.

With Session JDBC, `SessionEvent` records are read in **insertion/`seq` order**, not timestamp order; compaction boundaries can intentionally re-project the active view. Do not blindly assert “log order == active view order” after compaction.

## 17. Concurrent writes: test *logical turn* ordering, not just commit order

Two requests A and B with the same `conversationId` can run concurrently:

```text
Thread A                       Thread B
--------                       --------
read [U1,A1]                   read [U1,A1]
append U2                      append U3
call model A ...               call model B ...
saveAll [U1,A1,U2,A2]          saveAll [U1,A1,U3,A3]
         \                     /
          \--- last writer wins --> risk of losing a turn
```

`ChatMemoryRepository.saveAll` means **replace the list** for that conversation ID. The transaction of each individual save **does not prevent lost updates** when two requests read the same stale state.

### 17.1. Concurrency tests should synchronize at a barrier

Do not try to reproduce races with `Thread.sleep(50)` hoping they overlap. Use `CountDownLatch` or a barrier inside a fake repository/service:

```text
1. Repository holds [U1, A1].
2. Thread A reads snapshot, pauses at barrier.
3. Thread B reads same snapshot, pauses at barrier.
4. Release both; each thread adds a turn.
5. Check how many turns were saved; if one is missing, that is a lost update.
6. Enable per-conversation queue/CAS/fencing.
7. Repeat and prove both turns survive in an acceptable order.
```

This is a **test proving the need for coordination**, not a test claiming `MessageWindowChatMemory` includes cross-pod locking out of the box. If business logic requires linear conversations, enforce **one active turn/session at a time**, queue by ID, or use compare-and-swap event versions.

### 17.2. Session Memory also requires serialized turns

`SessionRepository` provides optimistic concurrency for appending events, yet Session Memory **does not automatically know whether a tool call is still running or abandoned**. A new turn might observe an open tool call and treat it as an abandoned pause. Spring AI recommends **one `ChatClient` call at a time per session**.

- Test that two turns on the same session are queued and never interleave messages.
- Test optimistic append with `getEventVersion`/`appendEvents(expectedVersion)` to detect stale writers.
- Test an abandoned tool call and how `SessionTurnAdvisor` closes it when a new turn arrives.
- Test that a pending confirmation cannot be resumed after a new turn already finalized a replacement outcome.
- Never hold a JDBC transaction open while waiting on an LLM or tool call.

## 18. Regression suite and fault-detection techniques

### 18.1. Mandatory matrix

| Scenario | Input/setup | Expected |
| --- | --- | --- |
| Two simple turns | `U1,A1,U2,A2` | Exact order preserved |
| Window exact fit | `maxMessages=4`, four messages | No eviction |
| Cut right at `USER` | `maxMessages=5` with system | Drops exact old turn |
| Cut mid-`ASSISTANT` | Multi-message turn | Advances to next user, never keeps half-turn |
| Single turn longer than window | 4 messages, `maxMessages=3` | May evict entire non-system turn |
| Replace system | Add new system | Old system replaced per policy |
| Valid tool call/result | Call ID `call-7` and response `call-7` | No orphans, exact roles |
| Tool result wrong ID | Call `call-7`, result `call-8` | Validator catches mismatch |
| Tool result precedes call | TOOL before ASSISTANT call | Validator catches order error |
| Two tool calls, missing one result | `call-a`, `call-b`; only a answered | Do not treat as valid completed turn |
| Session `lastN(2)` | Trailing 4-message tool turn | Expands back to `USER`, returns 4 events |
| Filter hiding USER | Filter keeping only ASSISTANT/TOOL | Do not assume automatic expansion to user |
| Compaction 3→1 turn | Keep `lastTurns(1)` | Full log intact, active view keeps whole turn |
| Synthetic summary | Summarizer enabled | Distinguish synthetic turn from real turns |
| Prompt via Advisor | Fake Chat Model captures prompts | History precedes new user, no duplicates |
| Two-round tool loop | Model→tool→model | Still only one user turn |
| Unanswered tool call | Tool call missing result in log | Read guard omits invalid prompt |
| Confirmation pause | Pending approval | Do not auto-run tool or resume wrongly |
| Streaming complete | Two chunks | One final assistant in right order |
| Streaming cancel | Cancel before terminal | Do not record fake final |
| Legacy JDBC | Write tool messages | Know repository may filter them |
| Session JDBC | Write tool messages | Persists call/result with exact seq |
| Two requests same ID | Barrier concurrent writes | No lost/inverted turns after coordination |
| Two principals | A/B IDs | No cross-tenant memory leakage |
| Delete during stream | Mark DELETING, fence writers | No turn resurrection after delete |
| Vector Store retrieval | Distant memory matched by semantics | Do not confuse “high similarity” with chronological order |

### 18.2. Property-based testing

Beyond a few fixed fixtures, generate many valid turn sequences:

```text
Turn = USER
       + 0..k times [ASSISTANT(tool_calls) + TOOL(results)]
       + 0..1 times ASSISTANT(final)

Conversation = Turn1 + Turn2 + ... + TurnN
WindowSize = 1..M
```

For each sequence and window size:
1. Run the real Spring AI window or an independent reference model.
2. Verify remaining non-system messages **begin at a turn start**.
3. Verify the order of remaining messages is a **suffix of intact turns**, never scrambled.
4. For Session filters, verify the result **never cuts mid-turn** when a turn-start is included in the filtered set.
5. Verify tool call/result preservation for completed turns without creating orphans.
6. When compaction triggers, verify the full log keeps all source events and the active view is valid.

This describes a **testing strategy**; you can use jqwik or QuickTheories in Java applications. Never write a property stating “the window always has exactly N messages”—that violates turn-boundary eviction.

### 18.3. Metamorphic tests

Several relations easy to verify without a live LLM:
- Appending a **new complete turn** must never invert the order of remaining turns.
- Increasing `maxMessages` must never drop an additional valid turn when the same history is processed in one pass (note differences if running incremental eviction from already-trimmed states).
- Changing `conversationId` with identical content must yield independent histories.
- Disabling compaction must not alter the order of the persisted **raw append log**.
- Swapping provider/model stubs must not affect message role/ID comparisons on a fixed fixture.
- Enabling logging/metrics Advisors must not create extra messages or subscribe to streams a second time.

**Do not run property tests against a live LLM** when testing structural invariants: non-determinism, cost, and latency make failures hard to reproduce.

## 19. Common testing mistakes

### Mistake 1 — Using only `assertEquals(N, memory.get(id).size())`

Having the right count does not prove order, and can even contradict turn-boundary eviction. **Fix:** verify role + text + ID in order and check turn starts.

### Mistake 2 — Equating maxMessages with turn count

A single turn can contain many messages, especially with tool calling. **Fix:** count turn-opening `UserMessage` entries instead of dividing `messages.size()/2`.

### Mistake 3 — Assuming `Session EventFilter.lastN(n)` must return exactly n

It can **return more than n** when expanding backward to the start of a turn. **Fix:** test the lower bound and turn completeness.

### Mistake 4 — Assuming legacy window always keeps the last n messages

If the cut lands mid-turn, the window advances to the next user; fewer than n may remain. **Fix:** test whole-turn eviction.

### Mistake 5 — Using `getMessages` to inspect the active view

`SessionService.getMessages` reads the full message log; `getActiveMessages` reads the active view. **Fix:** choose the right API and assert separately.

### Mistake 6 — Sorting events by timestamp

Timestamps can tie, and compaction builds views by boundary. **Fix:** preserve insertion/sequence order.

### Mistake 7 — Reading `ToolResponseMessage.getText()` and assuming all content parts are intact

With media/multimodal data, text does not cover all content. **Fix:** inspect `getResults()` and `getParts()` whenever media is used.

### Mistake 8 — Requiring every paused tool call in the raw log to have a result

A pause awaiting approval can be valid. **Fix:** check workflow state and the prompt's read guard.

### Mistake 9 — Using legacy JDBC to test tool message persistence

Legacy JDBC repositories may filter those messages out. **Fix:** use `JdbcSessionRepository` when persisting tool flows.

### Mistake 10 — Testing Chat Model behavior via natural-language answers

The model may guess correctly even when the prompt lacks history. **Fix:** capture `Prompt.getInstructions()` and check structure.

### Mistake 11 — Using `Thread.sleep` to trigger races

Non-deterministic and prone to flaky CI. **Fix:** barrier/latch/fake repository with deterministic scheduling.

### Mistake 12 — Testing only one conversation ID on a single thread

Misses cross-tenant leaks and lost updates. **Fix:** test multiple IDs, multiple principals, and concurrency.

### Mistake 13 — Treating streaming `onNext` as a final assistant

Chunks are parts of a response, not completed turns. **Fix:** test normal completion and memory readback.

### Mistake 14 — Skipping authorization checks before memory retrieval

`conversationId` is an identifier, not permission. **Fix:** service validates owner/tenant before invoking Advisors; test `FORBIDDEN` explicitly.

## 20. Hands-on exercises

### Exercise A — Identify the valid cut point

Given the sequence:

```text
S U1 A1 U2 A(tool-a) T(a) A2-final U3 A3
```

With `MessageWindowChatMemory.maxMessages(5)`, determine which messages remain and explain why `ToolResponseMessage` cannot be the first message of the window. Then apply `EventFilter.lastN(2)` to the **equivalent full Session log, excluding S from the test events**. Explain why the two APIs can yield different outputs while both obeying their contracts.

### Exercise B — Build a validator supporting multiple tool calls

Extend `TurnAssertions` to support:
- Two tool calls in a single assistant reply;
- Duplicate tool IDs and provider positional fallback keys;
- `ToolResultPart` with multimodal content;
- A tool result reporting an error while still having a valid ID;
- A turn ending via `returnDirect` with no final assistant message.

**Pass criteria:** never miss a result or confuse “has a result” with “tool succeeded.”

### Exercise C — Session 2.1 and compaction

Create 10 turns, one of which has two tool rounds. Test `EventFilter.lastN(3)`, compaction keeping `lastTurns(2)`, full log, and active view. Enable a fake summarizer returning a deterministic summary, verify the synthetic summary turn, and confirm real user turn count does not increase.

**Pass criteria:** no source events lost and no split tool calls/results.

### Exercise D — Prompt ordering through ChatClient

Use a Mockito Chat Model with `MessageChatMemoryAdvisor` and two conversation IDs. After two turns on A and one turn on B, capture all three `Prompt` instances and verify roles/texts for each ID.

**Pass criteria:** prompt A2 includes A1 before the new user input; prompt B contains nothing from A.

### Exercise E — JDBC and concurrency

Use Testcontainers PostgreSQL for `JdbcSessionRepository`. Create a session and run turns through a service enforcing **one active turn**. Send two HTTP requests nearly simultaneously; check event order, event count, and zero orphaned results. Disable serialization in an isolated test environment to observe how the race occurs.

**Pass criteria:** state survives restarts and follows session sequence rules rather than timestamps.

### Exercise F — Streaming completion, error, and cancellation

Have a fake Chat Model emit chunks successfully, fail mid-stream, and be cancelled by the subscriber. Read back memory after each branch; distinguish accepted `UserMessage`, partial assistant, and final assistant.

**Pass criteria:** never save each chunk as a turn, and never turn a cancellation into a completion.

### Self-check

**1. Which message starts a turn?** Typically a `UserMessage`, extending up to right before the next `UserMessage`.

**2. Does every turn always have two messages?** No; tool calls/results and multiple rounds make a turn span many messages.

**3. Does `MessageWindowChatMemory.maxMessages(5)` always return five messages?** No; whole-turn eviction can yield a shorter list.

**4. Can `EventFilter.lastN(2)` return four events?** Yes; it expands backward to the turn start if the cut falls mid-turn.

**5. Why shouldn't you delete the tool-call message while keeping the tool result?** Because providers require valid tool-call/result pairs; an orphaned result can cause the prompt to be rejected.

**6. Why does `getMessages` differ from `getActiveMessages`?** One reads the full message log, while the other reads the active view after compaction.

**7. Should Session events be sorted by `Instant`?** No; append/`seq` order is the contract for reading the log.

**8. Is legacy JDBC Chat Memory suitable for storing full tool transcripts?** No; many tool messages are filtered out. Use Session JDBC when full tool flows must be persisted.

**9. Is an unanswered tool call in the raw log always a bug?** No; it can be a valid pause state, though prompts must go through a read guard or pending-call closure flow.

**10. Does retrieving memory A with ID A prove the caller is authorized to read it?** No. Principal/tenant/owner checks must happen on the backend.

## 21. References

- [Spring AI 2.1 — Chat Memory, turn-boundary eviction, and MessageWindowChatMemory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html)
- [Spring AI 2.1 — Session Memory: append-only log and active view](https://docs.spring.io/spring-ai/reference/api/session.html)
- [Spring AI 2.1 — Session Concepts: turn, synthetic summary, and event ordering](https://docs.spring.io/spring-ai/reference/api/session/concepts.html)
- [Spring AI 2.1 — Event Filtering and `EventFilter.lastN`](https://docs.spring.io/spring-ai/reference/api/session/event-filter.html)
- [Spring AI 2.1 — Session ChatClient Integration, read guard, and tool loop](https://docs.spring.io/spring-ai/reference/api/session/chat-client.html)
- [Spring AI 2.1 — Session Compaction and WindowCompactionStrategy](https://docs.spring.io/spring-ai/reference/api/session/compaction.html)
- [Spring AI 2.1 — ChatClient and MessageChatMemoryAdvisor](https://docs.spring.io/spring-ai/reference/api/chatclient.html)
- [Spring AI 2.1 — Tool Calling and advisor order](https://docs.spring.io/spring-ai/reference/api/tools.html)
- [Spring AI 2.1 — `AssistantMessage.Builder` Javadoc](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/messages/AssistantMessage.Builder.html)
- [Spring AI 2.1 — `ToolResponseMessage` Javadoc](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/messages/ToolResponseMessage.html)
- [Spring AI 2.1 — `EventFilter` Javadoc](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/session/EventFilter.html)
- [Spring AI 2.1 — `SessionService` Javadoc](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/session/SessionService.html)
- [Spring AI 2.1 — `ChatMemoryRepository` Javadoc](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/memory/ChatMemoryRepository.html)
- [Project Reactor — StepVerifier](https://projectreactor.io/docs/core/release/reference/testing.html)
- [JUnit 5 — Assertions](https://junit.org/junit5/docs/current/user-guide/)

> **Remember:** Testing memory is not just counting messages. With **`MessageWindowChatMemory`**, the cut point shifts **forward** to keep turns intact, so the window may be shorter than `maxMessages`. With **Session Memory `EventFilter.lastN`**, the start expands **backward to the start of the turn**, so the result may be longer than `n`. Always verify **event ordering, roles, tool-call/result pairs, turn boundaries, and the actual prompt sent to the model**; while keeping the full log distinct from the active view, enforcing tenant isolation, and never turning partial streaming chunks into a final assistant message.