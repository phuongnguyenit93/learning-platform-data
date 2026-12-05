# Trimming History Without Separating Call and Result Pairs

When a model uses tools, conversation history does not consist solely of text questions and answers. A single turn may contain a `UserMessage`, `AssistantMessage` instances carrying tool calls, `ToolResponseMessage` instances carrying matching results, and multiple model/tool rounds before the final answer. If history is sliced arbitrarily by message count, the application might retain a tool invocation request while dropping its result, or retain a result without the call that produced it. Some providers reject such a message sequence; even when the request is accepted, the model no longer has enough context to interpret the result.

In Spring AI 2.1.0, the safe unit for trimming history is a **turn**: one `UserMessage` together with all subsequent assistant replies, tool calls, and tool results up until the next `UserMessage`. `MessageWindowChatMemory` already supported eviction along turn boundaries; Session Memory extends this principle into an event log and boundary-aware compaction. For applications using tool calling, prefer Session Memory because the `ChatMemory` API and legacy repositories are deprecated, and several legacy repositories do not persist tool calls/results.

## A tool call and its result form a protocol pair

When the model requests a tool, the assistant message contains one or more tool calls. Each call has an ID, name, and arguments. The application executes the callback and returns the result in a `ToolResponseMessage` linked to the corresponding call ID. The model must see both the request and the result to follow the protocol properly.

A simple turn might look like this:

```text
UserMessage
  "Check order ORD-2048"

AssistantMessage
  tool call: lookupOrder
  id: call-91
  arguments: {"orderId":"ORD-2048"}

ToolResponseMessage
  tool call id: call-91
  result: {"status":"PROCESSING"}

AssistantMessage
  "Order ORD-2048 is being processed."
```

If the model requests multiple tools in the same round, the assistant message can contain multiple tool calls and the tool response message contains the corresponding results:

```text
AssistantMessage
  call-1: getInventory({"sku":"SKU-2048"})
  call-2: getTaxRate({"postalCode":"700000"})

ToolResponseMessage
  call-1 -> {"available":true}
  call-2 -> {"rate":0.08}

AssistantMessage
  "In stock, and the applicable tax rate is 8%."
```

A turn can have multiple such rounds. For example, the model calls `lookupOrder`, reads the result, and then calls `checkAddressEligibility` before answering. All of those rounds still belong to the same turn because no new `UserMessage` has arrived.

Rules to uphold:

- Never keep a `ToolResponseMessage` while dropping the `AssistantMessage` containing its corresponding tool call.
- Never keep an assistant tool call while dropping that call's result.
- For a batch of multiple tool calls, retain results for every call ID in the batch.
- Preserve message order and the ID/name link of each tool result.
- When trimming history, prefer keeping or removing whole turns; never cut mid-tool-calling round.

## Why can slicing by message count corrupt history?

Suppose the history has the following messages:

```text
U1  User: "Look up the order"
A1  Assistant: tool call lookupOrder
T1  Tool: lookupOrder result
A2  Assistant: tool call checkShipment
T2  Tool: checkShipment result
A3  Assistant: final answer
U2  User: "What about the other order?"
A4  Assistant: new answer
```

If you take strictly the last 4 messages using `subList(...)`, the history could begin at `T2` or `A3`. In that case, the model sees a tool result without the tool invocation request or original question. Conversely, if a window ends right after `A2`, the assistant requested `checkShipment` without `T2` answering it. That is an incomplete history.

```mermaid
flowchart TD
    U[UserMessage: question] --> A1[AssistantMessage: tool call 1]
    A1 --> T1[ToolResponseMessage: result 1]
    T1 --> A2[AssistantMessage: tool call 2]
    A2 --> T2[ToolResponseMessage: result 2]
    T2 --> A3[AssistantMessage: final answer]
    A3 --> N[Next UserMessage]
    N --> V[New turn]
    style U fill:#e8f2ff,stroke:#3973ac,color:#172b4d
    style A1 fill:#fff3d6,stroke:#b98522,color:#3d2b08
    style T1 fill:#e8f7ed,stroke:#398455,color:#173b27
    style A2 fill:#fff3d6,stroke:#b98522,color:#3d2b08
    style T2 fill:#e8f7ed,stroke:#398455,color:#173b27
    style A3 fill:#e8f2ff,stroke:#3973ac,color:#172b4d
```

The turn boundary sits at the next `UserMessage`. Messages from `U1` through `A3` must be treated as a single unit when trimming history.

## Turn is the eviction unit in Spring AI

Spring AI defines a turn as one `UserMessage` plus all subsequent messages up to the next `UserMessage`: assistant replies, tool calls, and tool results. A `ChatClient` call with multiple tool-calling rounds is still a single turn; each model call inside the loop is a round.

With `MessageWindowChatMemory`, the default window is 20 messages. When message count exceeds `maxMessages`, Spring AI evicts older turns. If the raw cut point lands on an assistant message or tool response mid-turn, the cut point advances to the next `UserMessage` so the remaining window starts at a complete turn. `SystemMessage` is kept separately.

For example, given the history:

```text
U1 A1 U2 A2[tool call] T2[result] A2' U3 A3
```

If the raw window lands on `T2`, the cut advances to `U3`. The entire turn `U2 ... A2'` is evicted; `T2` is never left behind alone. `maxMessages` is therefore an upper bound, not always the exact message count after eviction.

Another note: if a single turn has many tool calls and exceeds `maxMessages`, `MessageWindowChatMemory` may have to evict all non-system conversation messages until a new `UserMessage` is added. Size the window large enough for a typical tool-heavy turn.

Legacy configuration example:

```java
ChatMemory chatMemory = MessageWindowChatMemory.builder()
        .maxMessages(30)
        .build();
```

`MessageWindowChatMemory` preserves turn boundaries, but you must evaluate both the advisor and the repository before using it for tool calling. Turn-based eviction alone cannot restore tool-call/result messages if the storage layer discarded them earlier.

## Warnings about ChatMemory and legacy repositories

In Spring AI 2.1.0, `ChatMemory`, `ChatMemoryRepository`, `MessageChatMemoryAdvisor`, and their corresponding auto-configurations are deprecated and scheduled for removal in 3.0.0. Spring AI recommends Session Memory.

Beyond deprecation, several legacy repositories do not support tool-call messages. The 2.1.0 documentation explicitly notes:

| Legacy repository | Behavior with tool calls/results |
|---|---|
| `JdbcChatMemoryRepository` | Filters out `AssistantMessage` with tool calls and `ToolResponseMessage` on save |
| `CassandraChatMemoryRepository` | Filters out tool-call and tool-response messages |
| `MongoChatMemoryRepository` | Filters out tool-call and tool-response messages |

For JDBC, Cassandra, and Mongo, this filtering is explicitly documented in Spring AI 2.1.0. You cannot rely on `MessageWindowChatMemory` to preserve tool call/result pairs if the repository does not persist those messages in the first place. If the application requires complete tool-calling history, migrate to Session Memory with the JDBC session repository or a `SessionRepository` that fulfills the full message persistence contract.

When migrating, legacy ChatMemory tables and the session store are two separate stores. `JdbcSessionRepository` does not automatically read data from `SPRING_AI_CHAT_MEMORY`; if you need to retain old conversations, write a dedicated migration and verify that the legacy source contains assistant tool-call messages and tool responses before migrating.

`MessageChatMemoryAdvisor` runs outside `ToolCallingAdvisor` by default. It loads history before the tool loop begins and saves only the last user message and final assistant answer after the loop finishes. It does not see intermediate assistant tool-call requests or tool responses. If you need to save all intermediate messages with a self-managed tool loop, the application must manage the entire history manually; in Spring AI 2.1.0, Session Memory is the recommended integrated approach.

## Session Memory stores history as an event log

Session Memory stores conversations as an append-only event log. Each message is stored in a `SessionEvent` of type `MESSAGE`, carrying an ID, session ID, timestamp, metadata, and message content. Written events are never edited or moved. When context needs to be trimmed, Spring AI appends a `COMPACTION` event defining a new view instead of deleting old history.

Key message types:

| Message | Role | How compaction handles it |
|---|---|---|
| `UserMessage` | Opens a turn | Kept or evicted together with the turn |
| `AssistantMessage` | Reply or message containing tool calls | Kept or evicted together with tool results in the turn |
| `ToolResponseMessage` | Result of a tool call | Kept or evicted together with the assistant tool call in the turn |
| `SystemMessage` | Application configuration/instructions | Opt-in persistence; latest system message is pinned at the top of the view, excluded from summaries |
| Synthetic `UserMessage` | Shadow prompt opening a summary turn | Used together with the synthetic assistant summary |
| Synthetic `AssistantMessage` | Summary content of older turns | Kept in the view or replaced by a newer summary |

A turn in a session looks like this:

```text
Turn 1: [USER] [ASSISTANT final]
Turn 2: [USER] [ASSISTANT tool call] [TOOL result] [ASSISTANT tool call] [TOOL result] [ASSISTANT final]
Turn 3: [USER] [ASSISTANT final]
```

Session Memory treats Turn 2 as an atomic unit. Compaction cannot retain only Turn 2's tool results or only its tool calls.

## Configuring Session Memory with ChatClient

For Spring Boot applications using JDBC, add the session starter:

```xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-model-session-jdbc</artifactId>
</dependency>
```

The starter configures `JdbcSessionRepository` and `SessionService` when a suitable `DataSource` is present. The JDBC session repository stores ordered `MessagePart` elements, including tool calls, tool results, media, and supported reasoning metadata. Built-in supported databases include PostgreSQL, MySQL, MariaDB, Microsoft SQL Server, and H2.

When using PostgreSQL/MySQL in development, you can enable schema initialization:

```yaml
spring:
  ai:
    session:
      repository:
        jdbc:
          initialize-schema: always
```

For production, manage the schema with Flyway/Liquibase or your project's migration tool and set `initialize-schema: never` after the schema has been created.

Register both session advisors via `SessionAdvisors`. `SessionMemoryAdvisor` runs inside the tool-calling loop to save each round; `SessionTurnAdvisor` runs outside the loop to finalize the turn and run compaction after `ChatClient` returns the result:

```java
@Configuration
class AssistantConfiguration {

    @Bean
    ChatClient assistantChatClient(
            ChatModel chatModel,
            SessionService sessionService) {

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
}
```

Each request must provide a session ID:

```java
String answer = chatClient.prompt()
        .user("Check order ORD-2048 and delivery status")
        .tools(orderTools, shipmentTools)
        .advisors(SessionAdvisors.session(sessionId))
        .call()
        .content();
```

Session IDs must be generated or resolved on the server per user and conversation. Never use one shared session ID across all users; otherwise, histories can mix across users. `SessionAdvisors.session(sessionId)` sets the session context for the request. If the session ID is omitted, the advisor fails with an error rather than silently falling back to a shared default session.

The application should also serialize writes on the same session. Two concurrent requests on the same session can interleave messages and break turn boundaries; the session repository supports optimistic concurrency for compaction batches, yet that does not automatically turn concurrent `ChatClient` calls into a serialized conversation.

`SessionAdvisors` creates both advisors with the proper default orders. Do not register only `SessionTurnAdvisor` if you need messages saved; this advisor does not persist conversation messages on its own. Likewise, do not register only `SessionMemoryAdvisor` if you need compaction and handling of tool-loop results that terminate via `returnDirect`; those require both advisors.

## How does SessionMemoryAdvisor keep tool calls and tool results?

On each model call inside the tool-calling loop, `SessionMemoryAdvisor`:

1. Reads the session's active view and builds the prompt alongside the current request.
2. Saves the request's trailing `UserMessage` according to `MessageFilter`, or saves the previous round's tool results.
3. After the model replies, saves the assistant reply according to `MessageFilter`; assistant messages with tool calls are always saved.
4. On the next round, constructs the prompt from the active view plus any portion of history the request does not yet carry.

By placing the memory advisor inside the tool loop, the session can save the chain of assistant tool-call messages and tool response messages rather than only the final answer. `ToolCallingAdvisor` is not a place for long-term history storage; Session Memory manages history at the advisor layer.

`SessionTurnAdvisor` handles the outer boundary around the loop:

- Creates the session if this is the first use.
- Finalizes tool results when a loop finishes without another model round—for example, a tool with `returnDirect = true` or exceeding the tool-call limit.
- Runs compaction after the `ChatClient` call completes.
- If a prior turn left a tool call without a result, resolves that state on the next call so the prompt does not contain an open, dangling tool call.

If a prior turn failed after an assistant tool call was saved, the application cannot conclude with certainty that the tool never ran. The session advisor uses the message `No result was recorded for this tool call.` to describe the log state accurately; it does not claim that side effects did not happen. For write operations, services still need idempotency and state checks before retrying.

## EventFilter trims history along turn boundaries

`EventFilter` is a read-side filter. It decides which events appear in the prompt; filtered events remain in the log. You can retrieve the active view or a recent window:

```java
List<Message> activeHistory = sessionService.getActiveMessages(sessionId);

List<SessionEvent> recentEvents = sessionService.getEvents(
        sessionId,
        EventFilter.lastN(20));
```

`EventFilter.lastN(n)` is an event-count window, where `n` is a minimum threshold. If the oldest event in the window falls mid-turn, the filter expands backward to the `UserMessage` that opened that turn. Consequently, the result never starts with an orphaned tool result missing its tool call or an assistant reply missing its original question.

You can configure a detailed filter:

```java
EventFilter filter = EventFilter.builder()
        .activeView(true)
        .eventTypes(Set.of(EventType.MESSAGE))
        .lastN(50)
        .build();
```

Note: expanding backward to the turn start requires seeing `UserMessage`. If `messageTypes(...)` excludes `USER` from the result set, the filter cannot find turn boundaries and returns the raw window. Therefore, do not filter out user messages when the goal is to preserve complete conversation history.

`SessionMemoryAdvisor` always restricts reads to the active view so turns already covered by compaction do not reappear in the prompt. You can limit a single request without changing the advisor-wide configuration:

```java
String answer = chatClient.prompt()
        .user("Briefly summarize recent content")
        .advisors(a -> a
                .param(SessionMemoryAdvisor.SESSION_ID_CONTEXT_KEY, sessionId)
                .param(SessionMemoryAdvisor.EVENT_FILTER_CONTEXT_KEY,
                        EventFilter.lastN(5)))
        .call()
        .content();
```

This is a read-side window for the current request. It does not delete events from the session and does not alter the long-term compaction policy.

## Compaction reduces history without splitting turns

Compaction involves two independent decisions:

- `CompactionTrigger`: when history needs to be compacted.
- `CompactionStrategy`: which portion is kept in the active view and which portion is replaced by a summary.

Spring AI provides common triggers:

```java
CompactionTrigger byTurns = new TurnCountTrigger(20);

CompactionTrigger byTokens = TokenCountTrigger.builder()
        .threshold(4000)
        .build();

CompactionTrigger either = CompositeCompactionTrigger.anyOf(
        byTurns,
        byTokens);
```

`TokenCountTrigger` estimates the tokens of content to be sent to the model, including the latest system message, summary, and conversation. By default it uses a JTokkit-based `TokenCountEstimator`; you can pass another estimator if the application needs to match the exact tokenizer of the model in use.

Window strategies:

```java
WindowCompactionStrategy lastEvents = WindowCompactionStrategy.builder()
        .lastEvents(30)
        .build();

WindowCompactionStrategy lastTurns = WindowCompactionStrategy.builder()
        .lastTurns(10)
        .build();

WindowCompactionStrategy tokenBudget = WindowCompactionStrategy.builder()
        .tokenBudget(4000)
        .build();
```

| Window | Unit | When suitable |
|---|---|---|
| `lastEvents(n)` | Most recent events | Want a predictable bound; the cut point is still adjusted to avoid splitting turns |
| `lastTurns(n)` | Number of most recent turns | Conversations have varying turn lengths, especially with many tool calls |
| `tokenBudget(n)` | Estimated tokens | Want to control context size by token budget |

With any window, compaction moves the cut point to the start of the next turn if the raw cut point lands mid-turn. The newest turn is always kept intact, even if that turn itself exceeds the window. This prevents compaction from deleting a tool call awaiting a result or dropping results from an ongoing turn.

Important consequence: `tokenBudget(4000)` does not strictly guarantee the prompt stays below 4,000 tokens if the newest turn alone exceeds the budget. Never solve this by cutting between a tool call and its tool result. Reduce tool output size directly in the callback, paginate or limit record counts, return only necessary fields, or create a domain summary before placing results into the conversation.

## Summarizing older turns with ChatModelSummarizer

With a window alone, older turns are covered out of the active view while remaining intact in the log. If you need to preserve key points so the model keeps understanding context, add `ChatModelSummarizer`. The summarizer receives the covered turns, the previous summary, and part of the retained turns to maintain continuity. It returns a summary turn consisting of a synthetic `UserMessage` (shadow prompt) and a synthetic `AssistantMessage` (summary content).

```java
WindowCompactionStrategy strategy = WindowCompactionStrategy.builder()
        .lastTurns(10)
        .summarizer(ChatModelSummarizer.builder(chatModel)
                .overlapSize(2)
                .build())
        .build();
```

`overlapSize(2)` specifies how many of the earliest retained events are passed into the summarizer to maintain continuity; the default is 2. The previous summary is also passed into the next summarization run, so summaries form a rolling summary chain.

Compaction only summarizes older covered turns. It never summarizes or cuts half of a tool-call pair inside the newest turn. Older tool calls and tool results are condensed together with their whole turns; the summary records business outcomes, decisions, resource IDs, and state worth remembering. A summary should never fabricate a new assistant tool call or invent a nonexistent tool response.

If the summarizer returns an empty list, a model error, or an empty response, compaction does not write a new boundary and the active view remains unchanged. Thus, a failed summarization attempt never loses active history.

Example enabling compaction every 20 turns, retaining the newest 10 turns and summarizing older ones:

```java
ChatClient chatClient = ChatClient.builder(chatModel)
        .defaultAdvisors(SessionAdvisors.builder(sessionService)
                .compaction(
                        new TurnCountTrigger(20),
                        WindowCompactionStrategy.builder()
                                .lastTurns(10)
                                .summarizer(ChatModelSummarizer.builder(chatModel)
                                        .overlapSize(2)
                                        .build())
                                .build())
                .build())
        .build();
```

You can enable `asyncCompaction(true)` so the advisor runs compaction on a scheduler after returning the answer. With this mode enabled, summarization model call latency does not add to the current response latency; compaction remains best-effort and errors are logged.

## Event log and active view serve different purposes

Session Memory does not delete old turns during compaction. It appends a `COMPACTION` boundary event referencing the IDs of:

- The latest system message and pinned preamble events.
- The summary turn replacing covered turns.
- The retained recent turns.

When reading `EventFilter.active()`, Spring AI builds the active view starting from the latest boundary and appending events added after that boundary. When reading `EventFilter.all()`, the application still sees the entire event log, including covered turns. Therefore:

```java
// Messages actually used as context for the model.
List<SessionEvent> active = sessionService.getEvents(
        sessionId, EventFilter.active());

// Full log for auditing or investigation.
List<SessionEvent> auditLog = sessionService.getEvents(
        sessionId, EventFilter.all());
```

Compaction is not a data deletion mechanism or retention policy. Sessions have TTLs and can be cleaned up via `deleteExpiredSessions(...)`; if history must be kept for auditing, define retention, access permissions, and deletion workflows separately.

## Manually trimming history when orchestrating ChatModel directly

If an application writes its own tool loop using `ChatModel`, `ToolExecutionResult.conversationHistory()` returns the prompt history, assistant tool-call requests, and tool results. When managing the message list manually, group messages into turns before slicing. The helper below assumes `conversation` contains only conversational messages, with the system prompt supplied separately in request configuration:

```java
static List<Message> keepLastCompleteTurns(
        List<Message> conversation,
        int maxMessages) {

    if (maxMessages < 1) {
        throw new IllegalArgumentException("maxMessages must be greater than 0.");
    }

    if (conversation.size() <= maxMessages) {
        return List.copyOf(conversation);
    }

    int rawCut = conversation.size() - maxMessages;
    int start = -1;

    // If a new turn starts after the cut point, start at that turn.
    for (int i = rawCut; i < conversation.size(); i++) {
        if (conversation.get(i) instanceof UserMessage) {
            start = i;
            break;
        }
    }

    // If the cut point falls inside the newest turn, keep the entire newest turn.
    if (start < 0) {
        for (int i = rawCut - 1; i >= 0; i--) {
            if (conversation.get(i) instanceof UserMessage) {
                start = i;
                break;
            }
        }
    }

    if (start < 0) {
        start = 0;
    }

    return List.copyOf(conversation.subList(start, conversation.size()));
}
```

This helper illustrates finding `UserMessage` boundaries, not replacing Session Memory. In a real application, keep system/developer instructions in proper prompt order, handle summaries and special messages, and validate tool call/result IDs before sending the prompt. Never apply `subList()` directly on a message list without first identifying turn boundaries.

If a single turn is too long, the helper keeps that whole turn rather than slicing it halfway. Trim tool results at the source, set round/tool-call limits, or summarize business data before storing. If you need a full recoverable history, store a separate event log and generate only a trimmed active view for the model.

## Testing to prove there are no orphaned tool calls or results

Test both message persistence and prompt construction after trimming. Important test cases:

| Test case | What to verify |
|---|---|
| One successful tool call | Assistant tool-call message and tool response are both in history |
| One assistant message with multiple tool calls | All call IDs have matching results and none are partially dropped |
| Multiple rounds in one turn | Tool calls/results from every round are retained up to the next `UserMessage` |
| Cut point lands on assistant tool call | Entire older turn is evicted or entire newest turn is retained; no standalone call remains |
| Cut point lands on tool response | Never keeps result without assistant call; provider never receives an orphan result |
| Single turn exceeds `maxMessages` | `MessageWindowChatMemory` retains or evicts the whole turn along boundaries |
| Newest turn exceeds token budget | Compaction retains the whole turn; tool output must be bounded at the source |
| `EventFilter.lastN(n)` lands mid-turn | Window expands backward to the opening `UserMessage` of the turn |
| Filter excludes `UserMessage` | Test confirms boundary expansion no longer applies; avoid this config when turn safety is needed |
| Compaction with summarizer | Summary replaces older turns with a summary turn; retained turns remain intact |
| Summarizer fails or returns empty | Active view stays unchanged and no history is lost |
| `returnDirect = true` | `SessionTurnAdvisor` saves the tool result even without another model round |
| JDBC session repository | `AssistantMessage` with tool calls and `ToolResponseMessage` round-trip intact |
| Legacy ChatMemory repository | Verify whether the repository persists tool messages; never assume every repository supports them |
| Session ID across multiple users | Different users' histories are never mixed |

A test can construct a history:

```text
U1 A1(tool call) T1(result) A2(final)
U2 A3(tool call) T2(result) A4(final)
```

Then apply `EventFilter.lastN(...)` or compaction with a window intentionally landing between `A3` and `T2`. A valid result must keep the entire turn `U2 ... A4` or evict that entire turn if a newer turn exists; it must never leave only `A3` or `T2`. Integration tests with JDBC should write and read back both `AssistantMessage` containing tool calls and `ToolResponseMessage`, then assert call IDs, tool names, arguments, and result content.

## Implementation checklist

1. Treat a turn as a `UserMessage` plus all assistant replies, tool calls, and tool results up until the next user message.
2. Keep each assistant tool-call message together with all tool responses carrying matching call IDs.
3. Do not rely on `maxMessages` or `subList()` without aligning to turn boundaries.
4. Verify whether the repository actually persists `AssistantMessage` with tool calls and `ToolResponseMessage`.
5. In Spring AI 2.1.0, prefer Session Memory because the legacy `ChatMemory` API is deprecated.
6. Use both `SessionMemoryAdvisor` and `SessionTurnAdvisor` via `SessionAdvisors` when you need history, compaction, and `returnDirect` handling.
7. Use `EventFilter.lastN(...)` or `WindowCompactionStrategy.lastTurns(...)` to slice by turn.
8. Do not filter out `UserMessage` if `EventFilter` needs to expand windows back to the turn start.
9. Use `TokenCountTrigger`/`tokenBudget` for context budgets, keeping in mind the newest turn is always preserved in full.
10. Use `ChatModelSummarizer` to replace older turns with a summary turn; never fabricate fake tool calls/results in summaries.
11. Shrink oversized tool results directly at the callback via pagination, field selection, or output summaries.
12. Keep session IDs isolated per user/conversation and test saving/loading complete tool-call pairs.

## Conclusion

Safely trimming history requires respecting the tool-calling protocol structure. An `AssistantMessage` containing tool calls and its corresponding `ToolResponseMessage` must never be separated; both belong inside a turn beginning with a `UserMessage`. `MessageWindowChatMemory` supports turn-based eviction, but it is deprecated alongside several legacy repositories that do not persist tool messages. In Spring AI 2.1.0, Session Memory is the better fit: storing an append-only event log, building active views with `EventFilter`, and compacting at turn boundaries with `WindowCompactionStrategy`. When summarization is needed, condense older turns into a summary turn while preserving the newest turn intact, even if it exceeds the budget. If managing history manually, slice along `UserMessage` boundaries and test to ensure orphaned tool calls or tool results are never sent to the model.

## References

- [Spring AI 2.1.0 — Session Memory](https://docs.spring.io/spring-ai/reference/api/session.html) — session event log, active view, and turn-aware compaction.
- [Spring AI 2.1.0 — Session Concepts](https://docs.spring.io/spring-ai/reference/api/session/concepts.html) — turn definition and how `AssistantMessage`/`ToolResponseMessage` are compacted together.
- [Spring AI 2.1.0 — Event Filtering](https://docs.spring.io/spring-ai/reference/api/session/event-filter.html) — `EventFilter.lastN`, expanding windows to the turn start, and caveats when filtering message types.
- [Spring AI 2.1.0 — Compaction](https://docs.spring.io/spring-ai/reference/api/session/compaction.html) — triggers, `WindowCompactionStrategy`, token budget, summarizer, and compaction boundary.
- [Spring AI 2.1.0 — ChatClient Integration](https://docs.spring.io/spring-ai/reference/api/session/chat-client.html) — roles of `SessionMemoryAdvisor` and `SessionTurnAdvisor` in the tool-calling loop.
- [Spring AI 2.1.0 — JDBC Session Repository](https://docs.spring.io/spring-ai/reference/api/session/jdbc.html) — storing message parts, tool calls/results, active view, and optimistic concurrency.
- [Spring AI 2.1.0 — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html) — `MessageWindowChatMemory`, legacy repository limitations, and migration guidance toward Session Memory.
