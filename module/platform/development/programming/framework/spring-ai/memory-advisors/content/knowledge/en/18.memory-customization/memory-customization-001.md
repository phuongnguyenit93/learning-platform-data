# Building a Custom Retention Policy ChatMemory in Spring AI

## 1. The Problem: “Remember Three Turns” Differs from “Remember Six Messages”

A Spring AI learning assistant application uses `MessageWindowChatMemory` with a limit of six messages. The user asks:

```text
Turn 1
User:      I am designing a chatbot to assist with course registration.
Assistant: You should define a conversationId for each conversation.

Turn 2
User:      Can I use JDBC to store the history?
Assistant: You can choose a JDBC repository if the version supports it.

Turn 3
User:      Look up the class list for me.
Assistant: [calls class lookup tool]
Tool:      [returns three matching classes]
Assistant: Here are the classes with available seats.

Turn 4
User:      Repeat the initial recommendation.
```

When a turn includes additional tool calls or tool results, the message count no longer stays in a fixed ratio to the number of turns. **Keeping six messages** does not necessarily equal **keeping the three most recent turns**. A development team may want a custom policy: keep at most three turns based on `UserMessage` boundaries, preserve all messages belonging to each turn, and keep only the latest `SystemMessage`.

Another scenario: a chatbot needs to **store the full transcript for auditing** while only **sending a few recent turns to the model**. If a policy overwrites the repository to evict old turns, the system can lose the original record as well, rather than merely reducing the outgoing context.

This is the content of the **Memory Customization** chapter, lesson **“Building a Custom Retention Policy ChatMemory”**, of the **SPRING_AI_MEMORY_ADVISORS** module. The module explores context management with `ChatMemory`, `ChatMemoryRepository`, Memory Advisors attached to `ChatClient`, context window limits, combining semantic retrieval from a Vector Store, and controlling privacy, cost, and consistency.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish the responsibilities of `ChatMemory`, `ChatMemoryRepository`, and a full transcript store.
2. Decide when to use `MessageWindowChatMemory` and when a custom message retention policy is needed.
3. Write a `ChatMemory` implementation using the `add`, `get`, and `clear` APIs with explicit binding to `conversationId`.
4. Build a policy that **retains the N most recent turns** instead of truncating to exactly N messages, preserving order and roles.
5. Handle `SystemMessage`, messages without an opening user turn, tool calls, and incomplete turns separately.
6. Integrate custom memory with `MessageChatMemoryAdvisor` and `ChatClient` without recording history twice.
7. Test security, concurrent requests, overly small windows, restarts, write failures, and deletion policies.
8. Understand the Spring AI 2.1 API lifecycle impact and plan migration to Session Memory when appropriate.

## 2. ChatMemory Is Not ChatMemoryRepository

Spring AI intentionally separates **retention policy** from **storage mechanism**:

| Component | Primary Responsibility | Example |
| --- | --- | --- |
| `ChatClient` | Builds model calls and passes requests through the Advisor chain | `.prompt().user(...).call()` |
| `MessageChatMemoryAdvisor` | Connects memory to ChatClient requests/responses | Loads history, records turns per Advisor logic |
| **`ChatMemory`** | Defines how messages are accepted, read, cleared, and retained per conversation | Message window, turn window, or custom rule |
| **`ChatMemoryRepository`** | Stores and retrieves message state by conversation ID | In-memory, JDBC, Redis, MongoDB, other backends |
| Transcript archive | Stores full records for audit/business recovery | Separate append-only log with retention |
| Vector Store | Searches relevant information by embedding | Semantic long-term memory |

```mermaid
flowchart TD
    U[User request] --> C[ChatClient]
    C --> A[MessageChatMemoryAdvisor]
    A --> M[Custom ChatMemory]
    M --> P[Custom message retention policy]
    P --> R[ChatMemoryRepository]
    R <--> DB[(Data store)]
    A --> L[ChatModel]
    L --> A
    A --> C
    C --> U
    A -. "Separate pipeline if needed" .-> H[(Transcript archive)]
    A -. "Separate semantic retrieval" .-> V[(Vector Store)]
```

A persistent `ChatMemoryRepository` **does not automatically keep the entire history** if `ChatMemory` calls `saveAll` to replace the state with a short window. Conversely, even a very clever `ChatMemory` policy cannot make an in-memory repository survive a JVM restart.

## 3. Spring AI's ChatMemory Contract

In the legacy `ChatMemory` API, the core operations have the following form:

```java
public interface ChatMemory {

    void add(String conversationId, List<Message> messages);

    List<Message> get(String conversationId);

    void clear(String conversationId);
}
```

The snippet above **illustrates the core method signatures** without copying every method/default field of the interface. The constant `ChatMemory.CONVERSATION_ID` is used to pass the conversation ID to the Advisor in the corresponding API lines.

Business semantics:

- `add(id, messages)`: accepts new messages for the given conversation, applies the policy, and persists the state.
- `get(id)`: returns the messages currently held in memory for that conversation.
- `clear(id)`: deletes the memory state of the conversation within the implementation's scope.

A custom implementation can use `ChatMemoryRepository`:

```java
List<Message> stored =
        repository.findByConversationId(conversationId);

repository.saveAll(conversationId, selectedMessages);

repository.deleteByConversationId(conversationId);
```

**Note on `saveAll`:** this operation **replaces the saved list for the conversation**; it is not an append-only log that automatically preserves all prior messages. This replacement behavior is especially important when designing eviction and handling concurrent writes.

## 4. Before Building Your Own: What Is Built In?

`MessageWindowChatMemory` is the commonly used built-in implementation, defaulting to 20 messages in the Spring AI documentation. It can be configured as:

```java
ChatMemory memory = MessageWindowChatMemory.builder()
        .chatMemoryRepository(repository)
        .maxMessages(10)
        .build();
```

Current documentation describes **preserving `SystemMessage`** and, when eviction is required, evicting at **turn boundaries** rather than leaving partial mid-turn tool calls. Exact details may vary across version lines; always verify against the version in use.

| Requirement | Can `MessageWindowChatMemory` be used? | Is a custom policy needed? |
| --- | --- | --- |
| Keep up to approximately N messages | Yes, using `maxMessages` | Usually no |
| Preserve turn boundaries when evicting messages | Documented in current versions | Should not be rewritten just for existing features |
| Keep **exactly N turns** regardless of messages per turn | `maxMessages` does not directly express turn count | May need a custom policy |
| Keep messages no older than 24 hours | Not part of the `maxMessages` contract | Requires an appropriate time/TTL policy |
| Retain based on actual model token budget | `maxMessages` does not enforce token limits | Requires a tokenizer and additional policy |
| Keep full transcript while sending only selected parts | Window memory should not be treated as an archive | Requires separating raw storage and prompt-time view |
| Need full tool calls persisted for audit | Depends on Advisor/repository/version | May require Session Memory or an event store |
| Enforce per-tenant authorization | Not the responsibility of `maxMessages` | Mandatory authorization checks at the application layer |

**First question before coding:** are you actually missing a **new policy**, or simply not configuring the built-in capabilities of your Spring AI version?

## 5. Designing a Sample Policy: Retain the Three Most Recent Turns

This lesson builds an application-defined class `RecentTurnsChatMemory`. It uses `ChatMemoryRepository` for state storage while replacing the message selection logic of `MessageWindowChatMemory`.

### Sample Policy Contract

1. Each **turn** starts with a `UserMessage`.
2. Every **non-`SystemMessage`** from that `UserMessage` up to before the next `UserMessage` belongs to the same turn.
3. Retain the **N most recent turns**, regardless of whether each turn has two or more messages.
4. Keep at most one `SystemMessage`, which is the **most recently appearing system message** in the update sequence; place it at the beginning of the returned memory.
5. Preserve message order within each turn, and do not convert tool responses into user messages.
6. If a non-system message appears before the first `UserMessage`, **reject the invalid input** instead of silently fabricating a dummy turn.
7. `add` applies the policy and writes the new state via `repository.saveAll`.
8. `get` only reads the persisted data; `clear` deletes the specified conversation ID.

This is a **policy chosen for learning**, not a universal rule set for every application. It lacks token limits, TTL, multi-instance synchronization, and full tool-call chain validation.

### Why Choose Turns as the Unit?

```text
Turn 1:
  U1, A1

Turn 2:
  U2, AssistantToolCall, ToolResponse, A2

Turn 3:
  U3, A3

Turn 4:
  U4, A4

N = 3

Retained memory after trimming:
  U2, AssistantToolCall, ToolResponse, A2,
  U3, A3,
  U4, A4
```

Turn 2 contains four messages, yet they remain together. This aligns better with the requirement to **retain a number of turns**, rather than cutting off at a fixed total message count.

## 6. Defining Turn Boundaries Clearly

In this example, a turn is anchored by `UserMessage`. This is a straightforward definition for sequential chat:

```text
[U1, A1, U2, A2, U3, A3]
 ^       ^       ^
 start   start   start
```

With tool calling:

```text
[U1, Assistant(tool call), ToolResponse, Assistant(final),
 U2, Assistant(final)]
 ^                                            ^
 start                                        start
```

However, real-world scenarios require handling additional edge cases:

- **In-progress turn:** `UserMessage` has been saved, but `AssistantMessage` has not arrived because the model is still streaming or timed out.
- **Tool call without a tool result:** storing/replaying an unpaired sequence may cause the provider to reject the prompt.
- **Assistant-only message:** an update containing only an assistant message may be valid if memory already has an opening user message; it is invalid when the conversation has no user message yet.
- **SystemMessage mid-history:** the sample policy promotes the latest system message to the front; this is an **explicit rule**, not the original position of the system message.
- **Legacy/migration data:** an existing repository might contain messages violating the invariant; inspect or migrate data before enabling the new policy.

**Distinguish “preserving turn boundaries” from “guaranteeing a turn is complete.”** A `UserMessage`-based policy keeps existing messages of a turn together, but cannot tell on its own whether a tool call is still awaiting a result or whether the provider finished cleanly.

## 7. Java Implementation: RecentTurnsChatMemory

The following example illustrates an **application-defined class** using the `ChatMemory` and `ChatMemoryRepository` APIs of the corresponding legacy Spring AI line. Do not mistake it for a built-in class.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.repository.ChatMemoryRepository;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.SystemMessage;
import org.springframework.ai.chat.messages.UserMessage;

public final class RecentTurnsChatMemory implements ChatMemory {

    private final ChatMemoryRepository repository;
    private final int maxTurns;

    public RecentTurnsChatMemory(
            ChatMemoryRepository repository,
            int maxTurns) {

        this.repository = Objects.requireNonNull(repository, "repository");
        if (maxTurns < 1) {
            throw new IllegalArgumentException("maxTurns must be positive");
        }
        this.maxTurns = maxTurns;
    }

    @Override
    public void add(String conversationId, List<Message> messages) {
        requireConversationId(conversationId);
        Objects.requireNonNull(messages, "messages");

        if (messages.isEmpty()) {
            return;
        }

        List<Message> combined = new ArrayList<>(
                repository.findByConversationId(conversationId));

        for (Message message : messages) {
            combined.add(Objects.requireNonNull(
                    message, "messages must not contain null"));
        }

        List<Message> retained = retainRecentTurns(combined);
        repository.saveAll(conversationId, retained);
    }

    @Override
    public List<Message> get(String conversationId) {
        requireConversationId(conversationId);

        // Return an independent snapshot so callers cannot mutate the repository list.
        return List.copyOf(
                repository.findByConversationId(conversationId));
    }

    @Override
    public void clear(String conversationId) {
        requireConversationId(conversationId);
        repository.deleteByConversationId(conversationId);
    }

    private List<Message> retainRecentTurns(List<Message> source) {
        SystemMessage latestSystem = null;
        List<Message> chronological = new ArrayList<>();

        // Keep the latest system instruction without altering roles of other messages.
        for (Message message : source) {
            if (message instanceof SystemMessage system) {
                latestSystem = system;
            }
            else {
                chronological.add(message);
            }
        }

        if (chronological.isEmpty()) {
            return latestSystem == null
                    ? List.of()
                    : List.of(latestSystem);
        }

        // Messages not belonging to a turn: reject rather than normalizing silently.
        if (!(chronological.get(0) instanceof UserMessage)) {
            throw new IllegalArgumentException(
                    "Non-system history must start with UserMessage");
        }

        // Scan backward to find the UserMessage starting the maxTurns-th recent turn.
        int turnsSeen = 0;
        int fromIndex = 0;

        for (int i = chronological.size() - 1; i >= 0; i--) {
            if (chronological.get(i) instanceof UserMessage) {
                turnsSeen++;
                if (turnsSeen == maxTurns) {
                    fromIndex = i;
                    break;
                }
            }
        }

        List<Message> retained = new ArrayList<>();
        if (latestSystem != null) {
            retained.add(latestSystem);
        }
        retained.addAll(chronological.subList(
                fromIndex, chronological.size()));

        return List.copyOf(retained);
    }

    private static void requireConversationId(String conversationId) {
        if (conversationId == null || conversationId.isBlank()) {
            throw new IllegalArgumentException(
                    "conversationId must not be blank");
        }
    }
}
```

### 7.1. Decisions Encoded in the Class

| Logic | Meaning |
| --- | --- |
| `maxTurns < 1` | Disallows configuring a meaningless window |
| `findByConversationId` | Loads currently stored memory state, not a full transcript |
| `combined.addAll` in input order | Preserves sequence of new messages within each turn |
| `SystemMessage latestSystem` | Selects the latest system message in input order |
| Check first message is `UserMessage` | Prevents non-system history from starting with an orphaned assistant/tool message |
| Backward scan for the Nth `UserMessage` | Retains at most N turns based on user boundaries |
| `List.copyOf` | Returns a list that callers cannot directly mutate |
| `saveAll` | Replaces stored state with the policy-filtered list |
| `clear` | Deletes the state of a conversation from the repository |

No operation automatically generates embeddings or writes to a Vector Store. This is purely a **ChatMemory** implementation, not semantic memory.

### 7.2. Why Not Call `saveAll` inside `get`?

`get` typically runs before every model call. If `get` silently trimmed and wrote back to the repository, a read operation could trigger hidden mutations, introducing races and latency. This pattern applies the policy **when adding messages**, while `get` returns the exact stored state.

Trade-off: if the repository holds legacy data from an older implementation that violates the policy, an initial `get` might return more than the configured turns. Before switching production to the new policy, run a controlled migration/normalization process rather than expecting `get` to repair old data.

### 7.3. Important Warning: This Class Does Not Solve Concurrency

The `findByConversationId → saveAll` sequence is a **read–modify–write** cycle. Two concurrent requests can read the same history and overwrite each other. Having a complete example of the N-turn retention algorithm **does not mean** the implementation is safe across multiple replicas.

For strict concurrent update requirements, add per-conversation-ID locking/queuing or versioning/optimistic concurrency at the repository layer. Details are analyzed in a dedicated section below.

## 8. Walking Through a Four-Turn Example

Assume `maxTurns=3` and an initially empty repository.

### Step 1: add U1, A1

```text
Input add:
  U1, A1

Stored:
  U1, A1

Turns:
  [U1, A1]
```

### Step 2: add U2 and processing results

```text
Input add:
  U2, Assistant(tool call), ToolResponse, A2

Stored:
  U1, A1,
  U2, Assistant(tool call), ToolResponse, A2

Turns:
  [U1, A1]
  [U2, Assistant(tool call), ToolResponse, A2]
```

### Step 3: add U3, A3

```text
Stored:
  U1, A1,
  U2, Assistant(tool call), ToolResponse, A2,
  U3, A3

Turns = 3
```

### Step 4: add U4, A4

```text
Before retention:
  U1, A1,
  U2, Assistant(tool call), ToolResponse, A2,
  U3, A3,
  U4, A4

After retention:
  U2, Assistant(tool call), ToolResponse, A2,
  U3, A3,
  U4, A4

Turns = 3
```

All of Turn 1 is evicted. Turn 2 retains all of its messages together rather than cutting off an `AssistantMessage` or tool result due to length.

**Important:** the tool-call example only illustrates boundaries. Some legacy repositories **do not fully persist** `ToolResponseMessage` and tool calls. In real testing, choose a repository that supports them or use an appropriate Session Memory; a turn-retention algorithm **does not add serializer capabilities** to the backend.

## 9. Latest SystemMessage and Source of Truth

The sample policy keeps the last `SystemMessage` if present:

```text
add [System("Policy V1"), U1, A1]
  -> Stored:
     System("Policy V1"), U1, A1

add [System("Policy V2"), U2, A2]
  -> Stored:
     System("Policy V2"), U1, A1, U2, A2
```

This allows a new application policy to supersede an older one in memory. However, three limitations must be understood:

1. Only **application-controlled system instructions** should become a `SystemMessage`; user text or RAG documents must never be “promoted” to the system role.
2. When `ChatClient.defaultSystem(...)` already configures a system instruction, do not assume the Advisor will also save that content into `ChatMemoryRepository`. The prompt layer and storage layer are distinct.
3. The policy places a single `SystemMessage` at the front of memory; if an application relies on multiple system messages with specific precedence, a “latest only” rule may **not be suitable**.

For most applications, system instructions can be managed centrally in client configuration instead of being stored repeatedly in user history. This decision must follow security policies and the Advisor version in use.

## 10. Validating Messages Without an Opening User Turn

Example:

```java
memory.add("thread-blank", List.of(
        new AssistantMessage("Hello from the assistant")
));
```

On an empty conversation, the example throws `IllegalArgumentException` because non-system history does not start with a `UserMessage`. This is a **fail-fast** decision to avoid contextless history with no grouping anchor.

However, if the conversation already has a `UserMessage`:

```java
memory.add("thread-42", List.of(
        new UserMessage("Explain memory.")
));
memory.add("thread-42", List.of(
        new AssistantMessage("Memory manages context.")
));
```

then both messages become part of one turn sharing the same starting point. This is common when a pipeline records the user message first and the assistant message afterward.

### Special Case: Tool-Call Result After Failure

If a tool-call message was saved without its tool result, a turn-based policy might retain an **incomplete sequence**. Passing that raw history to the provider on the next call can fail, because providers often require assistant tool calls to be paired with tool results.

To handle this strictly, you can:

- Commit only a **completed turn** once the model/tool loop finishes.
- Record `IN_PROGRESS`/`FAILED` status events in a separate store and expose only valid parts to the prompt.
- Run a validation step matching tool call IDs ↔ tool results, stripping invalid fragments before calling the model.
- Move to a Session Memory mechanism with event logging and turn handling via official APIs when appropriate.

Never assume that seeing a `UserMessage` guarantees every subsequent tool sequence is complete.

## 11. Integrating with Spring AI ChatClient and MessageChatMemoryAdvisor

Once you have a custom `ChatMemory`, wiring it into `ChatClient` resembles using a built-in memory:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.repository.ChatMemoryRepository;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class CustomMemoryConfiguration {

    @Bean
    ChatMemory recentTurnsMemory(ChatMemoryRepository repository) {
        return new RecentTurnsChatMemory(repository, 3);
    }

    @Bean
    ChatClient chatClient(
            ChatClient.Builder builder,
            ChatMemory recentTurnsMemory) {

        return builder
                .defaultSystem("""
                        You are a Java and Spring AI study assistant.
                        Respond in English, without disclosing secrets.
                        """)
                .defaultAdvisors(
                        MessageChatMemoryAdvisor.builder(
                                recentTurnsMemory).build()
                )
                .build();
    }
}
```

This assumes the project provides a `ChatClient.Builder` from chat model auto-configuration and **exactly one** `ChatMemoryRepository` bean to use. A custom `@Bean` may coexist or conflict with Spring AI's auto-configured memory bean depending on version; verify dependency injection so the client actually receives your **custom memory**.

### Calling with a Specific Conversation ID

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.memory.ChatMemory;

class StudyAssistant {

    private final ChatClient chatClient;

    StudyAssistant(ChatClient chatClient) {
        this.chatClient = chatClient;
    }

    String answer(String authorizedConversationId, String question) {
        if (authorizedConversationId == null
                || authorizedConversationId.isBlank()) {
            throw new IllegalArgumentException("Missing conversationId");
        }

        return chatClient.prompt()
                .user(question)
                .advisors(spec -> spec.param(
                        ChatMemory.CONVERSATION_ID,
                        authorizedConversationId
                ))
                .call()
                .content();
    }
}
```

`ChatMemory.CONVERSATION_ID` is the Advisor context key in the corresponding API. It **does not verify conversation ownership**. The service/controller layer must verify that the caller is authorized to access that ID before invoking the Memory Advisor.

### Do Not Record Messages Twice

If `MessageChatMemoryAdvisor` already manages `add` for the current turn, the controller must not manually call `chatMemory.add(id, new UserMessage(question))` before invoking `ChatClient` and then let the Advisor process the same question again. Doing so can duplicate messages, skew turn counts, or persist results at unexpected times.

## 12. Unit Testing: Turn-Based Policy

A test suite should use **test-only conversation IDs** and a test repository; never delete real data.

### 12.1. Testing Exact N-Turn Retention

```java
import java.util.List;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.repository.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.UserMessage;

class RecentTurnsMemoryProbe {

    void retainsTwoRecentTurns() {
        ChatMemory memory = new RecentTurnsChatMemory(
                new InMemoryChatMemoryRepository(), 2);
        String id = "probe-two-turns";

        memory.add(id, List.of(
                new UserMessage("U1"),
                new AssistantMessage("A1")
        ));

        memory.add(id, List.of(
                new UserMessage("U2"),
                new AssistantMessage("A2")
        ));

        memory.add(id, List.of(
                new UserMessage("U3"),
                new AssistantMessage("A3")
        ));

        List<Message> stored = memory.get(id);

        if (stored.size() != 4
                || !stored.get(0).getText().equals("U2")
                || !stored.get(1).getText().equals("A2")
                || !stored.get(2).getText().equals("U3")
                || !stored.get(3).getText().equals("A3")) {
            throw new AssertionError("Wrong turn retention");
        }
    }
}
```

This test exercises the policy directly without needing a `ChatModel` or API key. It does not prove every repository serializes messages identically, especially tool messages or media.

### 12.2. Testing a Multi-Message Turn

Create data consisting of U1,A1; U2,Assistant tool call,ToolResponse,A2; U3,A3. Configure `maxTurns=2`. Expect **all of turn U2** and turn U3 to be retained, assuming the backend supports round-tripping those message types. Do not assert on count alone: verify **roles**, **order**, **tool call IDs**, and content after reading back.

For pure policy tests, extra `AssistantMessage` instances can simulate varying message counts if the test repository does not yet support `ToolResponseMessage`:

```text
Input:
  U1, A1,
  U2, A2-part-1, A2-part-2, A2-final,
  U3, A3

maxTurns = 2

Expected:
  U2, A2-part-1, A2-part-2, A2-final,
  U3, A3
```

### 12.3. Testing SystemMessage Replacement

```java
import java.util.List;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.repository.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.messages.SystemMessage;
import org.springframework.ai.chat.messages.UserMessage;

class SystemPolicyProbe {

    void keepsLatestSystemMessage() {
        ChatMemory memory = new RecentTurnsChatMemory(
                new InMemoryChatMemoryRepository(), 2);
        String id = "probe-system";

        memory.add(id, List.of(
                new SystemMessage("Policy version 1"),
                new UserMessage("First question")
        ));
        memory.add(id, List.of(
                new SystemMessage("Policy version 2"),
                new UserMessage("Next question")
        ));

        var stored = memory.get(id);
        if (!(stored.get(0) instanceof SystemMessage)
                || !stored.get(0).getText().equals("Policy version 2")) {
            throw new AssertionError("System policy not updated");
        }
    }
}
```

This test only checks **the rule we chose**; it does not imply every application should store system instructions inside memory.

## 13. Essential Invariant Test Suite

A custom policy must be tested against simple inputs **and** edge cases:

| Scenario | Expected Behavior |
| --- | --- |
| `maxTurns=0` or negative | Reject configuration |
| Blank/`null` `conversationId` | Reject, do not write to a default key |
| `messages=null` or contains null element | Reject input |
| `messages=[]` | Leave state unchanged |
| New conversation | Record starting from the first valid turn |
| System-only update | Keep latest SystemMessage |
| Assistant-only on empty conversation | Reject input lacking an opening user turn |
| Assistant-only after a UserMessage | Append to the currently open turn |
| Fewer than N turns | Keep all existing turns |
| Exactly N turns | Do not evict outside policy |
| N+1 turns | Evict the entire oldest turn |
| Turn with multiple AssistantMessages/tool data | Do not split mid-turn; requires backend message type support |
| Two different conversation IDs | Do not mix histories |
| Call `get` and attempt to mutate returned list | Does not mutate repository list via external reference |
| `clear` one ID | Other IDs remain unaffected |
| Restart with persistent repository | Preserves memory state after restart per retention |
| DB returns write error | Do not report false save success |
| Two concurrent requests for same ID | Detect lost update or ensure serialization |
| Cancelled streaming | Clear policy on partial vs. completed turns |
| Spoofed system instruction from user | Never promote UserMessage to SystemMessage |

**Key point:** unit tests on `retainRecentTurns` verify the algorithm, but an **integration test with ChatClient and a real repository** is required to prove the Advisor loads/writes turns in the expected order.

## 14. Three-Layer Testing for the ChatClient and Repository Path

You should test across three layers:

1. **Policy test:** call `memory.add/get/clear` directly with known inputs.
2. **Repository round-trip test:** use the real backend, save, and read back all supported message types.
3. **Prompt integration test:** use a test/stub `ChatModel` to inspect the actual messages sent to the model after `MessageChatMemoryAdvisor`.

Example verification assertion:

```text
Before request:
  memory(thread-A) = [U1, A1, U2, A2, U3, A3]

Send U4:
  Expected prompt contains policy-retained history + U4 exactly once.
  Does not contain messages from thread-B.
  User/assistant roles remain intact.
  Contains no orphaned tool-response.

After successful response A4:
  memory(thread-A) = [U2, A2, U3, A3, U4, A4]
  if policy maxTurns=3 and there are no extra messages.
```

Note: exact Advisor write behavior depends on version, response type, and `.call()`/`.stream()` path. Do not infer behavior with certainty from diagrams without testing against the actual implementation.

### Why Not Just Ask the Model “Do You Remember?”

The model may guess the answer even when history is missing. Conversely, a wrong answer might stem from model capability rather than the policy. **Inspecting the actual `Message` list sent** is far more reliable than a single natural-language question.

## 15. Preventing Concurrent Overwrites: An Issue Outside the Trimming Algorithm

Suppose two requests A and B target the same conversation ID:

```text
A: findByConversationId -> H
B: findByConversationId -> H

A: retain(H + A) -> HA
B: retain(H + B) -> HB

A: saveAll(id, HA)
B: saveAll(id, HB)

Final stored state: HB
=> Turn A may be lost.
```

`ChatMemoryRepository.saveAll` does not make the **read → model call → compute new state → write** sequence atomic. Even if individual `saveAll` calls are transactional, the application can still suffer **lost updates** because the earlier read is stale.

### Mitigation Approaches

| Requirement Level | Approach |
| --- | --- |
| Single user does not send overlapping turns | UI blocks next submission until the current turn finishes |
| Single JVM and low traffic | Per-conversation-ID lock/queue in service; test thoroughly |
| Multiple instances | Distributed queue/actor, distributed lock, or ID-partitioned protocol |
| Need conflict detection | Versioning/optimistic concurrency via custom repository |
| Need full audit trail | Append-only event log/Session Memory separate from materialized view |
| HTTP retries exist | `requestId`/idempotency key separate from `conversationId` |

`RecentTurnsChatMemory` in section 7 **includes none of these mechanisms**. Never claim thread safety merely because `InMemoryChatMemoryRepository` uses `ConcurrentHashMap`: a thread-safe map does not turn **two consecutive read and write calls** into an atomic transaction.

### Streaming Two Responses Simultaneously

If A is still streaming when B starts, B can read history without A. When A and B finish out of order, memory no longer reflects the question order the user saw. Sequencing policy must be defined at the **conversation level** rather than expecting an “N most recent turns” policy to reorder them automatically.

## 16. Lifecycle Failures: Model Timeout, Cancellation, and Empty Responses

A question–answer turn does not always complete cleanly in two steps:

```mermaid
flowchart TD
    A[Receive UserMessage] --> B[Check authorization]
    B --> C[Read history from ChatMemory]
    C --> D[ChatModel]
    D --> E{Turn completed?}
    E -->|Yes| F[Commit retention policy]
    E -->|Timeout/error| G[Mark failed turn per policy]
    E -->|Stream cancelled| H[Do not treat partial as completed turn]
    F --> I[ChatMemoryRepository.saveAll]
    G --> J[(Audit/turn-state store if needed)]
    H --> J
```

This is an **illustrative application policy diagram**. The default `MessageChatMemoryAdvisor` may write user/assistant messages at different points; enforcing “commit completed turns only” requires verifying the Advisor API or coordinating writes from a single owner.

Three decisions must be made:

- **UserMessage saved, but model fails:** keep the question as an incomplete turn, or record it only in an audit store?
- **AssistantMessage receives only a partial stream:** include that fragment in the next history, and if so, with what status?
- **Model returns a tool call without a tool result:** is it safe to send that incomplete history snippet on the next request?

If business requirements demand tracking full turn states and events, an event store or Session Memory typically expresses the lifecycle more cleanly than an overwritten message list.

## 17. Distinguishing Repository Eviction from Prompt-Time Trimming

These are two different architectures.

### A. Policy Mutating State on `add`

```text
New messages
   -> ChatMemory.add(id, new)
   -> Load current repository state
   -> Retain last 3 turns
   -> saveAll(id, selected)

Repository keeps only selected turns.
```

Pros: compact repository; subsequent `get` calls are fast with small payloads.

Trade-off: evicted messages **no longer exist in the memory repository**. If this is the sole data store, they are gone within that storage scope.

### B. Full Transcript Store + Prompt-Time View

```text
New messages
   -> append to TranscriptStore (source of truth)
   -> read transcript when making a model request
   -> select last 3 turns (prompt-time view)
   -> send selected messages to model

Full transcript remains in archive.
```

Pros: stronger audit/recovery; supports building multiple views (recent, summary, semantic).

Trade-off: you must manage the transcript, permissions, costs, retention, and view versioning yourself. Avoid introducing a second `ChatMemory` that both evicts and writes full history, causing duplicates or races.

**Rule:** the requirement “do not send old messages to the model” **does not mean** “it is acceptable to delete old messages from the primary database.”

## 18. When Should You Customize by Time?

Another policy might retain only turns from the last 24 hours. However, the `ChatMemory` API only accepts `Message`; creation timestamps are not a uniform business property guaranteed across all messages/repositories/versions.

To implement this properly, you need:

1. Application-managed timestamps with a shared clock or standard rule.
2. Clear TTL scope: per **turn**, per **message**, or per **conversation**.
3. Synchronization of expiration checks across read/write paths, clock skew, and time zones.
4. Preservation of paired tool-call/result messages that belong together.
5. Separation between asynchronous database TTL cleanup and context selection policy.
6. Verification of deletion from caches, summaries, backups, and Vector Stores if regulations require it.

Do not assume `get` always returns complete timestamp metadata across every repository. If strict time-based retention is required, build a dedicated schema/adapter rather than forcing all `ChatMemoryRepository` backends to honor an unguaranteed contract.

## 19. When Should You Customize by Token Budget?

Retaining three turns does not guarantee the prompt fits the context window:

```text
Turn A: User 20 tokens, Assistant 50 tokens
Turn B: User 800 tokens, Assistant 2,000 tokens
Turn C: User with 5 long documents, Assistant 1,000 tokens
```

A model with a specific limit may lack room for all three turns, especially when system instructions, tool definitions, and RAG also consume tokens.

A token policy should:

- Use a tokenizer/estimator suited to the provider/model.
- Reserve headroom for output and message/tool/media overhead.
- Never strip mandatory security instructions.
- Keep co-dependent message groups intact when required by the provider.
- Prioritize the current question and authorized context snippets.
- Re-evaluate the budget after large tool outputs.
- Account for estimator margin of error and measure actual usage.

Do not invent a name like `TokenBudgetChatMemory` and present it as a built-in API without verifying Javadoc. In many applications, **token budgeting belongs at the prompt-assembly step** without altering the underlying transcript.

## 20. Combining Custom ChatMemory with Semantic Memory

A `RecentTurnsChatMemory` only remembers a recent turn window. When a user asks “Which database did I decide to use three weeks ago?”, that fact may lie outside the window.

A design can supplement it with **Semantic Memory**:

```mermaid
flowchart LR
    Q[User question] --> AUTH[Authorization]
    AUTH --> SHORT[RecentTurnsChatMemory]
    AUTH --> RET[Vector Store retrieval]
    SHORT --> COMPOSE[Prompt composer]
    RET --> FILTER[Metadata ACL + relevance]
    FILTER --> COMPOSE
    COMPOSE --> MODEL[ChatModel]
    MODEL --> OUT[Response]
    OUT --> SHORT
    OUT -. "If permitted and worth remembering" .-> VECTOR[(Semantic memory)]
```

However, distinguish carefully:

- `ChatMemoryRepository` stores **ordered messages** by conversation ID.
- Vector Store stores **documents/embeddings** for semantic relevance lookup.
- Metadata and filters must bind to tenant/user/conversation or authorized scope.
- Vector results are **reference data**, not automatically trusted `SystemMessage`s.
- Clearing a conversation from `ChatMemory` **does not automatically delete** generated vectors or summaries.

A semantic memory ingestion pipeline should select memorable facts with provenance, timestamps, and update status. Do not embed every message and assume the system always remembers accurately.

## 21. Privacy: conversationId Is Not Access Control

Even when a custom `ChatMemory` keeps only three turns, a user who knows another user's `conversationId` can still read their history if the backend omits authorization checks.

### Minimum Safeguards

1. Authenticate the user/tenant before calling `ChatClient`.
2. Verify user access to the conversation ID at the **service/API layer** before the Memory Advisor reads the repository.
3. Never use `"default"` or a bare user ID when a user has multiple conversations.
4. Avoid logging raw history, prompts, responses, or access tokens unnecessarily.
5. Enforce least-privilege database access, TLS, encryption, and appropriate retention.
6. Never place user/RAG text into `SystemMessage` merely to “pin” it longer.
7. Ensure `clear(id)` is called only after verifying deletion permissions.
8. Track all copies: transcript archives, summaries, vector indexes, caches, and backups.

**An eviction policy reduces retained data, but by itself it does not prove compliance with personal data deletion requirements.**

## 22. Controlling Cost and Performance

A custom policy can shrink stored data or prompts, yet still carry overhead.

| Item | Why It Matters |
| --- | --- |
| Frequency of `findByConversationId` | Every `add` may need to read current state |
| Frequency of `saveAll` | Full-list replacement can increase I/O on large histories |
| Turn size | Three long turns can outweigh 20 short messages |
| Repository latency | Adds directly to turn processing time |
| Streaming scheduler | Blocking JDBC calls must be offloaded if on a reactive path |
| Concurrent requests | Lost updates/overwrites can corrupt history |
| Actual input tokens | Model billing does not depend on stored message count |
| Storage retention | Are trimmed messages actually permitted to be deleted? |
| Backups and replicated data | Evicting from one repository does not purge all copies |

In WebFlux applications, if `ChatMemoryRepository` uses a synchronous driver, **never call `get/add` directly on the event loop**. Use an appropriate scheduler in built-in Advisors, or wrap blocking calls in `Mono.fromCallable(...).subscribeOn(Schedulers.boundedElastic())` for custom pipelines. Offloading threads does not solve race conditions or commit semantics.

## 23. Changing Policies on a Live System

Suppose a team running `MessageWindowChatMemory(maxMessages=20)` wants to migrate to `RecentTurnsChatMemory(maxTurns=3)`.

Plan the migration carefully:

1. **Record versions:** Spring AI BOM, active repository, and supported message types.
2. **Redefine the storage unit:** message count → turn count, and how turn starts are detected.
3. **Audit existing data:** are there messages missing roles/user openers or split mid-tool-loop?
4. **Choose a transition strategy:** one-time normalization, new key/version namespace, or controlled parallel rollout.
5. **Back up per compliance:** before running a policy that evicts old messages, check retention/backup obligations.
6. **Verify compatibility:** old and new memory may emit different histories; test against real model prompts.
7. **Monitor rollout:** serialization error rate, ordering, missing messages, turn count/prompt length, and latency.
8. **Rollback plan:** know which data the old policy can reuse and which evicted data cannot self-recover.
9. **Avoid arbitrary dual-writes:** two policies calling `saveAll` on the same conversation can overwrite each other's state.

A migration may require **switching keys or using a temporary store** when the new policy must not overwrite legacy system data before verification.

## 24. Spring AI API Lifecycle: ChatMemory and Session Memory

Spring AI 2.1 documentation marks `ChatMemory`, `ChatMemoryRepository`, and `MessageChatMemoryAdvisor` as **deprecated as of 2.1.0**, slated for removal in 3.0 in favor of **Session Memory**.

Factor this into design decisions:

| Situation | Consideration |
| --- | --- |
| Project running Spring AI 1.x/2.0 with `ChatMemory` | A custom implementation under the current contract may make sense |
| Project on 2.1 needing a quick fix to a legacy policy | Can continue temporarily, but plan migration |
| New design requiring full transcript and separate prompt window | Evaluate **Session Memory** and event-log views/filters/compaction |
| Mandatory persistence of full tool calls and tool results | Prefer session/repository mechanisms documented to support them |
| Preparing to upgrade to 3.0 | Do not assume legacy ChatMemory APIs remain; verify official releases |
| Existing custom ChatMemory with complex rules | Determine equivalent representations via session event views/filters/compaction |

Session Memory documentation describes an **append-only event log** and **history views**. Windowing or compaction can shape what enters the prompt **without necessarily deleting source events**. This is a major architectural shift compared to `saveAll` overwriting legacy memory state.

Do not treat migration as “renaming classes.” Re-evaluate turn retention, tool-call storage, authorization, storage backends, retention, concurrency, and failure replay.

## 25. Pre-Production Design Checklist

| Question | Answer Must Be Clear |
| --- | --- |
| What does the policy retain by? | Messages, turns, time, tokens, or a combination |
| When does trimming occur? | On `add`, on `get`, or during prompt assembly |
| Is the repository source of truth or a view? | Whether a transcript archive exists |
| What is the unit of eviction? | Does it break tool call/response pairs or incomplete turns? |
| Where do system instructions live? | ChatClient configuration or stored inside memory |
| Where is access control checked? | Before the repository is read or written |
| How strong is consistency? | Concurrent requests/replicas, versioning, idempotency |
| How are model/streaming errors handled? | Partials, retries, commit rules, and status events |
| What gets deleted when a conversation is cleared? | Memory, archive, vectors, logs, summaries within scope |
| Have costs been measured? | Tokens, repository latency, I/O, storage |
| Has the Spring AI version been verified? | APIs, constructors, Advisors, lifecycle, deprecation |
| What is the migration plan? | Changing policies/APIs without unintended data loss |

There is no single optimal policy. A study assistant needs a few recent turns; a transactional chatbot requires tool auditing; a sensitive-data system needs short retention and verifiable deletion; a long-term assistant may also need summaries and semantic memory.

## 26. Integration Lab Exercise

### Step 1 — Implement the Policy

Create `RecentTurnsChatMemory` as shown in section 7 with `maxTurns=3`. Use `InMemoryChatMemoryRepository` in tests, then try a persistent repository supported by your version.

### Step 2 — Test Four Turns

Save U1/A1, U2/A2, U3/A3, U4/A4 sequentially. Verify that after the final turn only U2/A2, U3/A3, U4/A4 remain, with correct roles and chronology.

### Step 3 — Test a Multi-Message Turn

Simulate U2/A2-1/A2-2/A2-final. Verify `AssistantMessage` items of the same turn are not split individually. If your backend supports tool messages, add a tool call/result to verify serialization/round-trip.

### Step 4 — Test Latest SystemMessage

Write `SystemMessage("Policy V1")`, then add `SystemMessage("Policy V2")`; confirm only V2 remains per policy. Verify `UserMessage` inputs cannot spoof `SystemMessage` solely via text content.

### Step 5 — Integrate ChatClient

Attach `MessageChatMemoryAdvisor.builder(customMemory).build()`. Pass `ChatMemory.CONVERSATION_ID` from an authorized ID. Verify the model request contains exactly the selected history, without duplicating the new question or leaking messages from other conversations.

### Step 6 — Simulate Failures

Trigger a repository failure on `saveAll`, a mid-turn model error, and a stream cancellation. Verify the policy has documented behavior for each case; never mark a turn completed if persistence is not guaranteed.

### Step 7 — Test Concurrency

Send two turns for the same conversation ID nearly simultaneously. Reproduce/measure read–modify–write lost updates; then add serialization or versioning/optimistic concurrency at the appropriate layer and re-test.

### Step 8 — Evaluate Long-Term Data

Send more than 20 turns and verify out-of-policy turns are no longer in `ChatMemory`. If business requirements demand a full transcript, design a separate append-only store and verify deletion permissions across every storage tier.

### Step 9 — Evaluate Tokens

Test three turns with vastly different token counts; verify `maxTurns=3` does not guarantee fitting the context window. Add a budget policy at prompt construction if needed.

### Step 10 — Plan API Upgrade

Check your actual Spring AI version and prototype expressing “last three turns” with Session Memory views/filters in a supported release; do not change technologies based solely on API names in this lesson.

## 27. Common Errors and Diagnostics

| Symptom | Likely Cause | How to Check |
| --- | --- | --- |
| Chatbot still remembers more than N turns | `get` returns unnormalized legacy data, or wrong `ChatMemory` bean is wired | Inspect DI, source data, migration |
| Only half a turn remains | Policy trims by message instead of turn, or backend drops tool messages | Check boundaries and serializer |
| Current question appears twice | Both manual `memory.add` and Memory Advisor are active | Keep a single history write owner |
| Old system instruction still applies | Policy retains multiple SystemMessages or client has a different defaultSystem | Compare memory against actual prompt |
| Assistant appears before User | Invalid data or incorrect repository ordering | Probe `findByConversationId` and roles |
| History lost after restart | In-memory repository | Choose a persistent backend if required |
| Two requests overwrite each other | Competing `findByConversationId` then `saveAll` | Per-conversation lock/queue/versioning |
| User sees another user's history | Unscoped/unauthorized conversation ID | Check owner/tenant before Advisor |
| Tool call causes provider error | Incomplete tool call/result pair or unsupported backend | Test round-trip and tool integrity |
| Exceeds tokens despite only N turns | Very long single turn, large RAG/tools | Enforce token budget on final prompt |
| Memory cleared but vectors remain | Separate semantic/archive stores | Scoped deletion across every copy |
| Import errors after Spring AI upgrade | Legacy ChatMemory APIs changed/deprecated | BOM, Javadoc, Session migration |
| Policy change loses old data | `saveAll` evicted without an archive | Backup/migration/rollback before rollout |

## 28. Self-Assessment Questions

1. How do `ChatMemory` and `ChatMemoryRepository` differ in responsibility?
2. Why does `maxMessages(10)` not equate to keeping exactly five turns?
3. In the sample policy, which message type begins a turn?
4. Why should all messages of a tool turn be kept together?
5. Does a turn-based policy automatically guarantee that a tool call received its tool result?
6. If an `AssistantMessage` arrives for an empty conversation, what will the example implementation do?
7. How does `saveAll` differ from an append-only log?
8. Why does `get` in the example avoid trimming and rewriting the repository?
9. If the full transcript must be preserved intact, should a small window overwrite the primary store?
10. When a client continues after a restart, what else is required besides the correct `conversationId`?
11. How does the sample policy retain `SystemMessage`?
12. How can you verify roles and ordering rather than just asking the model a question?
13. Why can two concurrent calls lose a turn even when the repository uses `ConcurrentHashMap`?
14. Does a turn-count memory policy automatically bound total tokens sent to the model?
15. Why does preserving user/assistant history not automatically enforce multi-tenant authorization?
16. When a model stream is cancelled, can the received text be treated as a complete `AssistantMessage`?
17. When using `MessageChatMemoryAdvisor`, why should you not manually save the same `UserMessage`?
18. When a user requests deletion, which stores besides `ChatMemory` might require cleanup?
19. In Spring AI 2.1, what is the lifecycle status of legacy `ChatMemory` APIs?
20. How do Session Memory's event log and views differ from `saveAll` overwriting memory state?

## 29. Conclusion

**Building a custom `ChatMemory` means defining an explicit message retention and eviction policy per `conversationId`**, not merely swapping repository storage. A sound implementation protects **roles**, **ordering**, **turn boundaries**, **trusted system data**, **access control**, and **write/delete lifecycles**.

The `RecentTurnsChatMemory` example demonstrates retaining the N most recent turns by detecting turn-opening `UserMessage`s, keeping the latest `SystemMessage`, and persisting trimmed state via `ChatMemoryRepository.saveAll`. It is well suited for understanding API boundaries and testing policies, but **not yet a complete production solution** when dealing with complex tools, streaming, concurrent requests, full audit requirements, or strict token budgets.

For new designs on Spring AI 2.1 and later, also evaluate **Session Memory** and the append-only event log/view model per official documentation. Whichever approach you choose, answer the core question: **Where does the source of truth live, which subset goes to the model, and does dropping a message delete a record you needed to keep?**

## Official References

- [Spring AI – Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): `ChatMemory` contract, `MessageWindowChatMemory`, repositories, and distinguishing memory vs. history.
- [Spring AI – Chat Client API](https://docs.spring.io/spring-ai/reference/api/chatclient.html): `MessageChatMemoryAdvisor` and attaching it to `ChatClient`.
- [Spring AI Javadoc – MessageWindowChatMemory](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/memory/MessageWindowChatMemory.html): `add/get/clear`, `maxMessages`, and `SystemMessage` handling.
- [Spring AI – Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html): Memory Advisor inside/outside the tool loop and backend support for tool messages.
- [Spring AI – Migrating to Session Memory](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/upgrading/session-memory.html): old–new API relationship, event logs, and views.
- [Spring AI – Upgrade Notes](https://docs.spring.io/spring-ai/reference/upgrade-notes.html): deprecation status and version impacts.

*The implementation examples belong to Spring AI's legacy ChatMemory API. Before production use, verify your exact version and run integration tests against your repository, Advisor, chat model, tool messages, and application security policy. Technical Content QA is performed as a separate step in the workflow.*
