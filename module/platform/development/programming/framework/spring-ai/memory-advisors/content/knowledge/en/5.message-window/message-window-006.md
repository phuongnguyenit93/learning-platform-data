# Conversation Turn Boundaries and Behavioral Differences Across Versions

When building a chatbot with Spring AI, `MessageWindowChatMemory.maxMessages` helps control how much history enters `ChatClient`. However, **keeping an exact number of recent messages does not guarantee keeping intact conversation turns**: the system might retain only the assistant's reply without the user question that triggered it. With tool-calling flows, the risk is even higher when a single turn contains multiple intermediate messages.

This lesson belongs to the **Message Window** chapter of the **SPRING_AI_MEMORY_ADVISORS** module. The focus is understanding *turn boundaries*, the history eviction algorithm of `MessageWindowChatMemory`, differences across Spring AI 1.x, 2.0, and 2.1, and how to test when using `ChatMemory`, `ChatMemoryRepository`, and memory `Advisors`. These principles also help when choosing semantic memory with `VectorStore`, controlling costs, maintaining consistency, and protecting privacy.

> **Important Version Milestones:** Spring AI **2.0.0-RC1** (announced June 6, 2026) added the mechanism to snap the cut point forward to a `UserMessage` boundary. Spring AI **2.1.0** (released November 20, 2026) still supports the legacy APIs but marked `ChatMemory`, `MessageWindowChatMemory`, `ChatMemoryRepository`, and `MessageChatMemoryAdvisor` as *deprecated*, slated for removal in 3.0.0; new projects are recommended to use **Session Memory**. When deploying or upgrading, verify against your exact dependency version.

## 1. Distinguishing Messages, Turns, and Sessions

Three concepts are often casually grouped together as “a chat turn” yet carry distinct meanings:

| Concept | Meaning | Example |
| --- | --- | --- |
| **Message** | A single message unit with a role and content; in Spring AI, a `Message` object. | `UserMessage`, `AssistantMessage`, `SystemMessage`, `ToolResponseMessage`. |
| **Turn** | A sequence starting from a `UserMessage`, including related assistant messages, tool calls, and tool results, ending right before the next `UserMessage`. | Ask weather → assistant calls tool → tool returns data → assistant replies. |
| **Conversation/session** | A space holding multiple turns bound to the same conversation identifier and owner. | User A has independent conversations `chat-1` and `chat-2`. |

Under the boundary definition used by `MessageWindowChatMemory` in Spring AI 2.0+, **`UserMessage` marks the start of a new turn**. This boundary is determined by message type rather than elapsed wait time or punctuation at the end of an answer.

Notation used in this lesson:

- `S`: system message, containing trusted instructions from the application.
- `U1`, `U2`: user messages of turn 1, turn 2.
- `A1`, `A2`: assistant messages.
- `T1`: tool response; `A1-call`: assistant message requesting a tool call.

Example of a conversation without tools:

```text
Conversation C
Turn 1           Turn 2           Turn 3
[U1, A1]         [U2, A2]         [U3, A3]
^ boundary       ^ boundary       ^ boundary
```

Example of a turn with two tool-interaction rounds:

```text
Turn 1
[U1, A1-call, T1, A1-call-2, T2, A1-final]
 ^
 only one UserMessage opens the entire turn
```

Do not assume a turn always has exactly two messages. The number of tool calls, streaming, multi-part responses, or mid-turn errors can alter the message count significantly.

**Note:** in the default mode of `MessageChatMemoryAdvisor`, intermediate tool messages may not be persisted to `ChatMemory`. In that case, the transcript actually seen by memory usually consists only of `UserMessage` and the final `AssistantMessage`. The applicability of examples containing `T1` depends on how advisors are arranged and the repository's message format capabilities.

## 2. Why Slicing by Message Count Easily Breaks Context

Suppose memory contains four messages:

```text
[U1, A1, U2, A2]
```

If `maxMessages = 3` and you merely pick the last three messages, the result is:

```text
[A1, U2, A2]    <- starts with turn 1's reply
```

In terms of count, memory obeyed the three-message limit. Semantically, `A1` has lost the question `U1` that explains why it was generated. In a later turn, the model may misinterpret the old assistant statement as a standalone assertion, or see tool return data without knowing why the tool was called.

**Turn-boundary eviction** changes the rule: if the cut point falls inside a turn, instead of leaving that turn's tail behind, advance the cut point forward to the next `UserMessage`.

```text
Input:
[U1, A1, U2, A2]
      ^ raw cut point to keep 3 messages

New cut point:
[U1, A1 | U2, A2]
          ^
          UserMessage starting a complete turn

Remaining memory:
[U2, A2]        <- 2 messages, no "orphaned" reply
```

Thus **`maxMessages` is an upper bound on expected count, not a guarantee of always keeping exactly `N` messages**. When adjustment to a boundary is needed, the result may hold fewer than `N` messages to preserve conversational coherence.

This does not mean the system creates a summary for the dropped portion. `MessageWindowChatMemory` only selects retained history; **it does not auto-summarize, does not store the full transcript, and does not automatically move old messages to a Vector Store**.

## 3. MessageWindowChatMemory Mechanics in 2.0+

`MessageWindowChatMemory` is a `ChatMemory` implementation storing a recent window via `ChatMemoryRepository`. The default window size is **20 messages**, changeable via `maxMessages(int)`. Before applying the cut point, the implementation merges existing stored history with the newly added messages.

Condensed operation flow:

```mermaid
flowchart TD
    A["add(conversationId, messages)"] --> B["Read history from ChatMemoryRepository"]
    B --> C["Append new messages; handle SystemMessage"]
    C --> D{"Message count > maxMessages?"}
    D -- "No" --> H["Save processed list"]
    D -- "Yes" --> E["List non-SystemMessage messages"]
    E --> F["Calculate raw cut point by count"]
    F --> G["Advance cut point to next USER"]
    G --> I["Remove old part before cut point; keep SystemMessage"]
    I --> H
    H --> J["ChatMemoryRepository.saveAll"]
```

To understand why the result can be shorter than `maxMessages`, we can trace the algorithm conceptually:

1. Fetch history for `conversationId` using `ChatMemoryRepository.findByConversationId`.
2. If a *new* `SystemMessage` is introduced, remove old system messages before merging; other messages keep their order.
3. Append new messages to the end. If total messages do not exceed `maxMessages`, save immediately.
4. If exceeding the limit, collect the **positions of messages that are not `SystemMessage`**.
5. Calculate initial messages to drop as `totalMessages - maxMessages`. This gives the raw cut-point index within the non-system messages.
6. If the message at the cut point is an `AssistantMessage` or `ToolResponseMessage`, shift the cut point right until the next `UserMessage`.
7. Drop non-system messages before the new cut point; retain all `SystemMessage` entries, then call `saveAll`.

**Important condition:** this cut-point search **runs only when memory exceeds the limit**. If an application directly inserts a malformed history starting with an assistant or tool message while still under the limit, the implementation does not automatically repair that turn structure. Therefore, feeding messages with valid roles and order remains the application's responsibility.

### Special Role of SystemMessage

`SystemMessage` is not treated as an ordinary message eligible for trimming. According to the implementation:

- When a new system message replaces an old configuration, prior system messages are removed before saving.
- When exceeding the limit, system messages are prioritized for retention while other messages are evicted.
- With unusual data where many system messages are added at once, keeping all system messages can cause total elements to exceed `maxMessages`. Do not treat the message limit as a hard quota across every content type.

Only trusted application code may create or replace `SystemMessage`. Never promote a user-entered string or RAG-retrieved document into a system instruction just to “prevent it from being trimmed”.

## 4. Examples Comparing Window Trimming Results

The table below shows **expected algorithmic observations** in typical cases, not outputs generated by an LLM:

| History Before Trimming | `maxMessages` | Raw Message Cut (Legacy Style) | Turn-Boundary Cut (2.0+) |
| --- | ---: | --- | --- |
| `[U1,A1,U2,A2]` | 3 | `[A1,U2,A2]` | `[U2,A2]` |
| `[U1,A1,U2,A2,U3,A3]` | 4 | `[U2,A2,U3,A3]` | `[U2,A2,U3,A3]` |
| `[S,U1,A1,U2,A2]` | 4 | `[S,A1,U2,A2]` | `[S,U2,A2]` |
| `[U1,A1-call,T1,A1-final,U2,A2]` | 4 | `[T1,A1-final,U2,A2]` | `[U2,A2]` |
| `[U1,A1-call,T1,A1-final]` | 3 | `[A1-call,T1,A1-final]` | `[]` |

The “Legacy Style” column illustrates **evicting strictly by message count without turn-boundary alignment**, which risks keeping the tail of a turn. The 2.0+ column shows the `MessageWindowChatMemory` algorithm snapping to a `USER` boundary per newer docs and source code. For histories containing tool messages, whether they are actually persisted depends on Advisor/repository configuration.

### Empty Result When One Turn Is Too Long

The last row of the table is noteworthy. A single turn has four messages while the limit is only three. The raw cut point lands on `A1-call`; from there to the end there is no new `UserMessage`. The algorithm advances to the end of the non-system list and drops all of it.

As a result, **memory may retain only system messages or become empty**, even right after adding a valid turn. This consequence is explicitly warned about in Spring AI documentation when the window is smaller than the size of a tool-calling turn. Choose `maxMessages` large enough to fit at least one representative turn; for tool-heavy workflows, provide a larger budget or use Session Memory with an appropriate compaction policy.

### When Do Both Algorithms Produce the Same Result?

If the raw cut point **already lands on a `UserMessage`**, no further advancement is needed. For example, six messages `[U1,A1,U2,A2,U3,A3]` with a limit of four yields `[U2,A2,U3,A3]` under both approaches. Therefore, a test suite using only even-numbered Q&A pairs can **miss** the version difference.

## 5. Java Demo Testing Boundaries with Two add Overloads

The example below calls no LLM and requires no API key: we explicitly feed `Message` objects into `MessageWindowChatMemory`, then read back the result with `get`.

```java
import java.util.List;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.UserMessage;

public class TurnBoundaryDemo {

    public static void main(String[] args) {
        ChatMemory memory = MessageWindowChatMemory.builder()
                .maxMessages(3)
                .build(); // Uses default in-memory repository.

        String id = "learner-42:turn-boundary";

        // Single add with List<Message> to load two complete turns.
        memory.add(id, List.<Message>of(
                new UserMessage("U1: I want to learn about ChatMemory."),
                new AssistantMessage("A1: ChatMemory stores conversation context."),
                new UserMessage("U2: What does maxMessages mean?"),
                new AssistantMessage("A2: It limits the window by message count.")
        ));

        List<Message> saved = memory.get(id);

        System.out.println("Message count: " + saved.size());
        for (Message message : saved) {
            System.out.println(message.getMessageType());
        }

        // With an implementation having turn-boundary eviction (2.0+):
        // Message count: 2
        // USER
        // ASSISTANT
        //
        // With older count-only trimming, you may see:
        // Message count: 3
        // ASSISTANT
        // USER
        // ASSISTANT
    }
}
```

Note: the results above apply only to the **corresponding implementation and version**; exact details cannot be inferred if a project writes its own `ChatMemory` or uses a custom policy or repository. Version 2.1 may emit deprecation compiler warnings, yet the API continues functioning per its contract until removed.

You can improve observability by logging exact **message roles and IDs** during testing. In production, avoid logging verbatim conversation contents.

### Additional Demo: Keeping SystemMessage and the Latest Turn

```java
import org.springframework.ai.chat.messages.SystemMessage;

ChatMemory memory = MessageWindowChatMemory.builder()
        .maxMessages(4)
        .build();

String id = "learner-42:system-example";

memory.add(id, List.<Message>of(
        new SystemMessage("Always respond in English."),
        new UserMessage("U1: Explain memory."),
        new AssistantMessage("A1: This is conversation memory."),
        new UserMessage("U2: What is a context window?"),
        new AssistantMessage("A2: It limits recent history.")
));

List<Message> saved = memory.get(id);
// With 2.0+: [SYSTEM, USER(U2), ASSISTANT(A2)]
// Even though maxMessages = 4, only 3 messages are kept to avoid splitting U1/A1.
```

The second snippet is an illustration meant to live inside a method, using the types imported in the example above plus `SystemMessage`. It shows that the system message is preserved and that the message limit may not be completely filled. Do not place access keys, tokens, or personal information into system instructions or test messages.

## 6. Differences Across Spring AI Versions

You must distinguish **trimming algorithm changes**, **how tool-calling loops interact with Advisors**, and **API changes**. They did not all happen at the same time.

| Version Line | Window Trimming | Tool-Calling Flow and Advisor | API Status |
| --- | --- | --- | --- |
| **1.0.x, 1.1.x** | `maxMessages` limit, preserves `SystemMessage`; older trimming may leave behind the tail of a turn. | Tool-calling loop handled mainly by each `ChatModel`; memory Advisor typically sees only user turns and final replies. | `ChatMemory` is the primary API. |
| **2.0.0-RC1 and 2.0 GA line** | Has **turn-boundary snapping**: if cut point hits non-USER, advances to the next USER. | `ToolCallingAdvisor` brings tool-calling loop into the Advisor chain; Advisor order decides whether intermediate tool messages are stored. | Still uses `ChatMemory`/`MessageChatMemoryAdvisor`. |
| **2.1.0** | Turn-boundary trimming continues operating inside legacy `MessageWindowChatMemory`. | Legacy memory Advisor still usable, though docs introduce `SessionAdvisors` to manage complete turns/events. | `ChatMemory`, repositories, and `MessageChatMemoryAdvisor` **deprecated**, slated for removal in **3.0.0**; **Session Memory** recommended for new builds. |

The source for the enhancement milestone is the official [Spring AI 2.0.0-RC1 announcement (June 6, 2026)](https://spring.io/blog/2026/06/06/spring-ai-2-0-0-RC1-available-now/). It describes advancing the new cut point to the nearest trailing `USER` to avoid splitting a turn. The [Chat Memory 1.0](https://docs.spring.io/spring-ai/reference/1.0/api/chat-memory.html) and [2.0](https://docs.spring.io/spring-ai/reference/2.0/api/chat-memory.html) documentation helps compare how features are specified across releases.

**Do not assume a version from examples on the internet:** a project may use a different patch release, pin an older dependency, or use a custom memory implementation. When updating production, confirm the exact artifact/version in the build and run behavioral tests against that exact dependency. If on the 1.x line, do not take 2.x behavior for granted.

### Message Window vs. Turn Window

A common mistake when migrating versions is assuming `maxMessages(10)` means “store 10 conversation turns”. It means **10 message objects**, merely adjusted not to open mid-way through a trimmed turn; it is not `maxTurns(10)`.

With 10 simple turns (2 messages each), a 10-message limit typically keeps around 5 turns. With 10 turns invoking multiple tools, even fewer turns may survive. If you specifically want “keep N turns”, use an explicitly turn-oriented policy, such as `WindowCompactionStrategy.lastTurns` in Session Memory.

## 7. Memory Advisor and ToolCallingAdvisor in Spring AI 2.0+

**Turn boundaries in a transcript do not mean the repository actually holds the full transcript.** To know whether the trimming algorithm encounters `ToolResponseMessage`, check where `MessageChatMemoryAdvisor` sits in the Advisor chain.

In Spring AI 2.0+, `ToolCallingAdvisor` orchestrates tool invocations. Under the default setup:

1. `MessageChatMemoryAdvisor` wraps outside the tool-calling loop.
2. It reads history before the loop starts.
3. It saves the user message and final answer after the loop finishes.
4. It does **not** see intermediate tool call / tool result messages.

Thus memory typically has a structure close to `[U1,A1,U2,A2,...]`. This choice maintains compatibility with many `ChatMemoryRepository` implementations that do not yet support serializing tool messages.

If you explicitly place the memory Advisor **inside** the tool-calling loop, it can observe a sequence like:

```text
U1  -> Assistant(tool call) -> ToolResponse(T1) -> Assistant(final)
```

In that setup, turn-boundary trimming prevents keeping `T1` after `U1` has been dropped. However, two additional conditions are required: the repository must support tool message types, and `ToolCallingAdvisor`'s intermediate history persistence must be coordinated to avoid duplicate writes.

### Advisor Configuration Illustration

Example using the legacy Spring AI 2.0/2.1 API, assuming `chatModel` and `chatMemory` exist:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;

ChatClient client = ChatClient.builder(chatModel)
        .defaultAdvisors(
                MessageChatMemoryAdvisor.builder(chatMemory).build())
        .build();

String conversationId = "user-42:conversation-7";
String answer = client.prompt()
        .user("Explain conversation turn boundaries.")
        .advisors(a -> a.param(ChatMemory.CONVERSATION_ID, conversationId))
        .call()
        .content();
```

This is the **default ordering with memory outside the tool loop**. To record intermediate tool rounds, you must reorder Advisors and verify repository compatibility according to the [Tool Calling documentation for your exact Spring AI branch](https://docs.spring.io/spring-ai/reference/api/tools.html). In Spring AI 2.1, `MemoryAdvisor.CONVERSATION_ID` is introduced as a new key replacing the old constant name (compatible context value).

**Do not arbitrarily reorder Advisors just to “record more”.** Some repositories, especially older JDBC schemas, do not fully support `ToolResponseMessage`. When you want a session to store the full tool chain while keeping a compact prompt window, Session Memory is the approach guided by the 2.1 documentation.

## 8. Session Memory 2.1: How Are Turns and Windows Managed?

Spring AI 2.1 introduces **Session Memory** as the replacement design for the chat memory API. Instead of a repository storing only an active message list, a session stores an **append-only event log**. When building a prompt, the application selects an *active view* of the log; when it grows too large, a *compaction* policy condenses the view without deleting original events from the log.

```mermaid
flowchart TD
    U["ChatClient + SessionAdvisors"] --> S["SessionService"]
    S --> E[("Append-only session event log")]
    E --> V["Active view for current turn"]
    V --> P["Prompt sent to LLM"]
    V --> T{"Exceeds compaction threshold?"}
    T -- "No" --> N["Keep current view"]
    T -- "Yes" --> C["Compaction along turn boundaries"]
    C --> B["Record boundary event, create new view"]
    B --> E
```

Core differences:

| ChatMemory Window | Session Memory |
| --- | --- |
| `ChatMemoryRepository` stores the message list retained by the window; evicted messages may be lost from this store. | `SessionRepository` holds the event log; compaction writes a boundary defining the active view without modifying/deleting the underlying log. |
| `maxMessages(N)` is a message limit that snaps cut points on overflow. | Can window by event, **turn count**, or estimated token budget via filters/compaction. |
| Tool messages depend on Advisor ordering and serialization capabilities of the repository. | `SessionAdvisors` are designed to coordinate with tool calling and record events across rounds in a turn. |
| Retaining full history requires a separate store. | Event log preserves historical source; still requires appropriate retention, authorization, backup, and deletion policies. |

Spring AI 2.1 session-oriented integration pattern (assuming the application has configured `ChatModel` and `SessionService`):

```java
@Bean
ChatClient chatClient(ChatModel chatModel, SessionService sessionService) {
    return ChatClient.builder(chatModel)
            .defaultAdvisors(
                    SessionAdvisors.builder(sessionService)
                            .compaction(
                                    new TurnCountTrigger(20),
                                    WindowCompactionStrategy.builder()
                                            .lastTurns(10)
                                            .build())
                            .build())
            .build();
}

// When calling inside an authenticated request handler method:
String answer = chatClient.prompt()
        .user("Summarize the decision from the previous turn.")
        .advisors(SessionAdvisors.session(sessionId))
        .call()
        .content();
```

Class names in this example—`SessionService`, `SessionAdvisors`, `TurnCountTrigger`, and `WindowCompactionStrategy`—belong to the Session Memory 2.1 API group; declare the matching session advisor/starter dependencies and imports for your project version. The snippet illustrates **configuration principles**, not a complete application class with every import and bean.

Here, `TurnCountTrigger(20)` is the trigger condition for compaction based on turn count in the active view; `lastTurns(10)` is the strategy that keeps the **10 most recent turns**, rather than 10 messages. Thresholds and turn counts must be chosen based on prompt size, tool loop counts, and model limits.

An important upgrade note: the JDBC store for Chat Memory and the JDBC store for Session Memory **do not share the same history table**. Existing data in `SPRING_AI_CHAT_MEMORY` will not automatically appear in new sessions; a migration plan is needed if you want to continue conversations from before the upgrade.

## 9. Trade-Offs: Turn Preservation, Cost, and Prompt Length

Keeping turn boundaries intact improves conversational flow, yet it is not free. Balance across the following dimensions:

**Loss of detail:** if a single turn is longer than the window, the entire non-system part of that turn may be evicted. For chatbots backing tool-heavy agents, setting `maxMessages` too low can make the model immediately “forget” the step it just took. Increase `maxMessages` or switch to Session Memory with turn-based windows, token limits, and summarization.

**Token consumption:** very long messages or large tool result chains can exceed the model budget even when message count stays under `maxMessages`. Limiting by message count is only one piece of cost control; measure tokens, latency, query pricing, and actual context size.

**Data durability:** overflowing the window in `MessageWindowChatMemory` updates the list persisted by the repository. Having JDBC does not mean all older messages remain in memory. If full audit logs are required, maintain an independent history store or an appropriate session strategy.

**Semantic memory:** `VectorStore` can retrieve facts across sessions, but is not automatically updated by `MessageWindowChatMemory`. If you want to preserve “important decisions” after older turns leave the window, design a pipeline for validating/distilling facts, storage permissions, updates or deletions, and user/tenant-filtered retrieval.

**Consistency:** `MessageWindowChatMemory.add` typically performs a read-list → append → trim → write-back cycle. Two concurrent requests for the same `conversationId` risk racing and losing updates if the backend lacks coordination. In multi-node applications, enforce per-conversation ordering or an appropriate transaction/versioning mechanism.

**Privacy:** memory and event logs can contain personal information. Conversation IDs must belong to an authenticated user; retrieve data only for its owner, and configure retention, storage encryption, deletion, and trace/log sanitization. Data retrieved from RAG and tool results must never be elevated into system instructions.

## 10. Lab Exercise: Detecting Behavioral Changes Across Versions

Run a lab **without an API key** using `InMemoryChatMemoryRepository` and `MessageWindowChatMemory`. Execute it on the two versions you want to compare, using consistent dependencies in the build each time. If you only have Spring AI 2.1, you can still observe the newer algorithm.

### Case A: Boundary with an Odd Message Count

1. Create memory with `maxMessages(3)`.
2. Add `[U1,A1,U2,A2]` in one `add` call, then read `get(id)`.
3. Record count and roles: a version with turn-boundary snapping expects `[U2,A2]`, whereas count-only trimming produces `[A1,U2,A2]`.
4. Explain why `A1` without `U1` represents an incomplete turn fragment.

### Case B: Exact-Fit Window

1. Initialize a fresh memory with `maxMessages(4)`.
2. Add `[U1,A1,U2,A2,U3,A3]`.
3. Expected output under both approaches: `[U2,A2,U3,A3]`.
4. Explain why testing only this case fails to detect the boundary-snapping algorithm.

### Case C: SystemMessage and Long Turns

1. Run `[S,U1,A1,U2,A2]` with `maxMessages(4)`, observing that system is preserved and the older turn can be evicted whole.
2. Construct the conceptual sequence `[U1,A1-call,T1,A1-final]` with `maxMessages(3)`; predict the case where **zero non-system messages remain**.
3. If testing real tool calling, confirm Advisor ordering and repository support for storing tool messages first. Do not conclude “tools are not recorded” from a single empty `get`.

### Case D: Upgrading from ChatMemory to Session Memory

1. Create a test session with `SessionService` under Spring AI 2.1.
2. Configure `SessionAdvisors` and compaction: trigger above 20 turns, retain 10 turns.
3. Generate multiple turns, verifying the active view still starts on a valid boundary while older events remain in the log.
4. Check repository, access permissions, and session deletion; do not assume sessions read directly from `ChatMemoryRepository` tables.

### Observation Criteria

| Criterion | How to Measure |
| --- | --- |
| Boundary correctness | The first non-system message after **trimming** is `USER` (or no messages remain). |
| Count correctness | Total retained messages may be **less than `maxMessages`** due to rounding to turn start. |
| Data isolation | No cross-conversation leakage between two users/tenants. |
| Tool flow accuracy | Know whether the Advisor stores only final `User`/`Assistant` or the entire tool chain. |
| Cost fit | Monitor prompt tokens, latency, context usage, and quotas. |
| Safe upgrades | Pin/record versions, predict evicted data beforehand, and re-verify after changing dependencies. |

## 11. Common Issues and Troubleshooting

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| `get` returns fewer than `maxMessages` | Snapped to `USER` boundary rather than keeping an old turn's tail. | Inspect input message sequence, raw cut position, and `maxMessages`. |
| Memory becomes empty right after a tool-heavy turn | A single turn has more messages than the limit, with no trailing `USER`. | Raise the limit appropriately or use Session Memory/turn compaction. |
| Old assistant message disappears after version upgrade | Newer version evicts whole turns instead of splitting mid-turn. | Compare dependencies and Lab A results; confirm it is not a repository bug. |
| Tool messages missing from memory | Default Advisor sits outside ToolCallingAdvisor; or repository lacks tool-message support. | Check Advisor ordering and store serialization capabilities. |
| Prompt too long despite few messages in memory | One huge message/tool result with no separate token cap. | Enforce a token budget, truncate/filter tool output, and measure usage. |
| New chat reads someone else's memory | Shared or unauthenticated `conversationId`. | Derive ID by owner and enforce authorization before every operation. |
| Data gone from JDBC after trimming | `ChatMemory` overwrote with the retained window; JDBC holds only that window. | Use a full history store or Session Memory as required. |
| Empty history after switching to Session Memory | Chat Memory and Session Memory use different schemas/stores. | Design explicit import/migration if old data must be preserved. |
| Lost turns when two concurrent requests fire | Uncoordinated read–modify–write. | Enforce sequential processing or concurrency control per conversation. |

## 12. Self-Check Questions

1. Are turn boundaries determined by `UserMessage` or by fixed `UserMessage`–`AssistantMessage` pairs?
2. Why can `maxMessages(3)` return only two messages after adding four messages?
3. If the window overflows and there is no `UserMessage` after the raw cut point, what happens?
4. Why is a `SystemMessage` usually retained even after older turns are evicted?
5. Which release announced *turn-boundary snapping* for `MessageWindowChatMemory`?
6. Why can a `maxMessages(4)` test with three Q&A pairs produce identical results under both algorithms?
7. When `MessageChatMemoryAdvisor` sits outside the tool loop, which messages does it usually save?
8. How does Session Memory differ from a windowed `ChatMemoryRepository` regarding the lifecycle of data removed from the prompt?
9. If you need to keep 10 **turns** instead of 10 **messages**, what kind of configuration should you choose?
10. Can `VectorStore` be used as an automatic backup for every message evicted by the window? Why or why not?

## References and Version Checks

- [Spring AI 2.0.0-RC1 release notes (June 6, 2026)](https://spring.io/blog/2026/06/06/spring-ai-2-0-0-RC1-available-now/): milestone introducing *turn-boundary snapping*, tool calling, and Advisor changes.
- [Spring AI 1.0 — Chat Memory](https://docs.spring.io/spring-ai/reference/1.0/api/chat-memory.html): 1.x branch documentation for `MessageWindowChatMemory`, window limits, and repositories.
- [Spring AI 2.0 — Chat Memory](https://docs.spring.io/spring-ai/reference/2.0/api/chat-memory.html): official specification of turn-boundary cut points.
- [Spring AI 2.1 — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): window algorithm, `SystemMessage` handling, and deprecation notice.
- [Spring AI — MessageWindowChatMemory.java](https://github.com/spring-projects/spring-ai/blob/main/spring-ai-model/src/main/java/org/springframework/ai/chat/memory/MessageWindowChatMemory.java): reference for current implementation; switch to the exact Git tag when verifying a specific release.
- [Spring AI — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html): ordering of `MessageChatMemoryAdvisor` with `ToolCallingAdvisor` and tool message persistence.
- [Spring AI 2.1 — Session Memory](https://docs.spring.io/spring-ai/reference/api/session.html): event log, active view, turns, and compaction.
- [Spring AI — Upgrade Notes (2.1)](https://docs.spring.io/spring-ai/reference/upgrade-notes.html): notes on migrating to Session Memory, migration guide links, and related changes.

