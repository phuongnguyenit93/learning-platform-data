# Distinguishing Internal Loop History from Multi-Turn Memory

When a model invokes multiple tools within a single request, Spring AI must retain the exchanged messages in order to send tool results back to the model in the next round. That is the **internal history of the tool-calling loop**. When the user sends a new request after the previous turn has finished, the application needs to reload the conversation context. That is **multi-turn memory**.

Both mechanisms work with messages, but they have different scopes and responsibilities:

- `ToolCallingAdvisor` retains the history needed to complete a single call turn, including the tool calls and tool responses within that turn.
- Session Memory stores conversation events across multiple turns, restores the appropriate history for the next request, and manages context compaction.

`ToolExecutionResult.conversationHistory()` is data for continuing the current loop. By itself, it is not a persistent store and does not make the subsequent request automatically remember the previous conversation.

## 1. Distinguishing round, turn, and session

Three concepts help identify the scope at which messages are retained:

| Concept | Meaning | Example |
| --- | --- | --- |
| Model round | A single cycle of sending a prompt to the model and receiving a response | The model requests calling `lookup_order` |
| Turn | A user message and all activity up until the next user message | The question, tool calls, tool results, and final answer |
| Session | The identity of a continuous conversation across multiple turns | A user's order support conversation |

A single turn can consist of multiple model rounds. For example:

1. The user asks for the order total.
2. The model requests calling `lookup_order`.
3. The application executes the tool and returns the result.
4. The model requests calling `calculate_total`.
5. The application executes the tool and returns the result.
6. The model synthesizes the final answer.

All six steps belong to a single turn, even though the model was called multiple times. When the user asks a follow-up question in a later turn, session memory provides the context from previous turns.

~~~mermaid
flowchart TD
    S[Session: conversation] --> T1[Turn 1: first question]
    T1 --> R1[Round 1: model requests tool A]
    R1 --> X1[Tool A runs and returns result]
    X1 --> R2[Round 2: model requests tool B]
    R2 --> X2[Tool B runs and returns result]
    X2 --> R3[Round 3: model gives final answer]
    R3 --> T2[Turn 2: user asks a follow-up]
    T2 --> M[Session memory loads active view]
    M --> R4[First round of turn 2]
~~~

## 2. Internal history of ToolCallingAdvisor

In Spring AI 2.x, `ChatClient` automatically registers `ToolCallingAdvisor` to orchestrate the tool-calling loop. When the model's response contains tool calls, the advisor delegates the calls to `ToolCallingManager`, receives the results, appends the tool responses to the conversation history, and sends the updated history back to the model.

The default flow:

1. Send the prompt along with tool definitions to the model.
2. Receive `ChatResponse`.
3. If the response has tool calls, execute the corresponding callbacks.
4. Append the assistant message containing the tool calls and the tool responses to the loop's history.
5. Send the updated history back to the model.
6. Repeat until the model returns a response with no more tool calls.

This history ensures the model sees what has already happened in the current turn. If the model just called `lookup_order`, it needs to see the tool result of `lookup_order` before deciding whether to call another tool or answer.

### ToolExecutionResult.conversationHistory()

When calling `ToolCallingManager` manually, the execution result is represented by `ToolExecutionResult`:

~~~java
ToolExecutionResult execution =
    toolCallingManager.executeToolCalls(prompt, chatResponse);

List<Message> history = execution.conversationHistory();

// Use the updated history to build the prompt for the next model round.
Prompt nextPrompt = new Prompt(history, chatOptions);
ChatResponse nextResponse = chatModel.call(nextPrompt);
~~~

`conversationHistory()` returns the list of messages exchanged in the conversation passed into the execution, including the tool results. The application uses this list to continue the same loop. If the application calls `ChatModel` directly and discards this list, the model in the next round may no longer see the tool call or tool result that just occurred.

`ToolCallingAdvisor` maintains internal history for the current loop by default. Once the loop ends, the internal history does not automatically become long-term memory. A new `ChatClient` request does not automatically have the previous request's history unless the application configures memory/session.

## 3. What does multi-turn memory solve?

LLMs do not maintain state across requests on their own. Once a turn finishes, the next request needs a component that:

- Identifies which session the conversation belongs to.
- Reads the stored history.
- Selects the portion of history that fits within the context window.
- Injects that portion into the new prompt.
- Records the user message, assistant reply, and tool messages that need to be kept.
- Manages long histories using a window or compaction.

In Spring AI 2.1.0, **Session Memory** is the recommended mechanism for this. A session maintains an append-only event log; the advisors read the active view of the log to construct the prompt and record messages produced during the turn.

`ChatMemory`, `MessageWindowChatMemory`, `ChatMemoryRepository`, and `MessageChatMemoryAdvisor` have been deprecated since Spring AI 2.1.0 and are scheduled for removal in 3.0.0 in favor of Session Memory. Legacy projects may still encounter these APIs; a later section explains how they work and how they differ.

## 4. SessionAdvisors in ChatClient

`SessionAdvisors` combines two advisors with different scopes:

| Advisor | Position | Responsibility |
| --- | --- | --- |
| `SessionMemoryAdvisor` | Inside the tool-calling loop, runs on each model round | Reads the active view, adds context to the prompt, and records the round's messages |
| `SessionTurnAdvisor` | Outside the tool-calling loop, runs once per `ChatClient` call | Manages the turn, handles results when the loop ends without another model round, and runs compaction |

The default order of the two advisors is `HIGHEST_PRECEDENCE + 1000` and `HIGHEST_PRECEDENCE + 200`, respectively. `ToolCallingAdvisor` defaults to `HIGHEST_PRECEDENCE + 300`. Thus, the memory advisor runs inside the loop, while the turn advisor wraps around the entire loop.

### Configuring Session Memory

With Spring Boot and JDBC, add the starter:

~~~xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-model-session-jdbc</artifactId>
</dependency>
~~~

When a `DataSource` is present, auto-configuration creates `JdbcSessionRepository` and `SessionService`. You can configure `ChatClient` as follows:

~~~java
@Bean
ChatClient chatClient(
        ChatModel chatModel,
        SessionService sessionService) {

    return ChatClient.builder(chatModel)
        .defaultAdvisors(
            SessionAdvisors.builder(sessionService)
                .compaction(
                    new TurnCountTrigger(20),
                    WindowCompactionStrategy.builder()
                        .lastTurns(10)
                        .build()
                )
                .build()
        )
        .build();
}
~~~

Each request must explicitly specify the session:

~~~java
String answer = chatClient.prompt()
    .user("What is the status of my order ORD-100?")
    .advisors(SessionAdvisors.session(sessionId))
    .call()
    .content();
~~~

A session that does not yet exist is created on first use. There is no default session. Requiring an ID to be passed helps prevent accidentally mixing multiple users' histories into the same conversation.

### What happens in each round?

`SessionMemoryAdvisor` performs the following steps:

1. Retrieves the session ID from the advisor context.
2. Reads the session's active view.
3. Merges missing history into the current prompt, avoiding duplicating messages already carried by the tool loop.
4. Records the trailing user message or tool results of the request.
5. After the model's response, records the assistant message. Assistant messages with tool calls are always saved to preserve the conversation structure.

`SessionTurnAdvisor` runs once around the `ChatClient` call. After the loop finishes, it records tool results for cases where the loop does not invoke the model again—such as a tool with `returnDirect` or a turn stopped due to a tool-call limit—and then runs compaction if the trigger threshold has been reached.

Because `SessionMemoryAdvisor` sits inside the loop, `DefaultChatClient` automatically disables `ToolCallingAdvisor`'s internal conversation history to avoid recording the same message twice. If you manually create `ToolCallingAdvisor` and `SessionMemoryAdvisor`, you must call `disableInternalConversationHistory()` on the tool advisor's builder.

## 5. How is a turn stored in a session?

A turn can contain multiple messages:

~~~text
USER
  "What is the total amount of order ORD-100?"

ASSISTANT
  tool call: lookup_order(orderId="ORD-100")

TOOL
  lookup_order -> {subtotal: 1000000, discount: 100000}

ASSISTANT
  tool call: calculate_total(subtotal=1000000, discount=100000)

TOOL
  calculate_total -> {total: 900000}

ASSISTANT
  "The order total is 900,000 VND."
~~~

These messages belong to the same turn. When the user asks a follow-up question:

~~~text
USER
  "What if an additional 50,000 VND voucher is applied?"
~~~

Session memory reads the active view, which includes the previous turns still in scope, so the model understands which order "an additional voucher" refers to. The tool loop of the new turn again has its own history for the rounds of the new turn.

The session event log can also contain application-defined business events. Only events of type `MESSAGE` participate in prompt construction and compaction; other progress or status events remain in the log without automatically becoming conversation content.

## 6. Managing session IDs and access control

The session ID is the history partition key. Anyone who can specify or read an ID can affect the conversation associated with that ID. Generate or resolve the ID on the server from the authenticated identity:

~~~java
String sessionId = conversationRegistry.requireOwnedSession(
    authenticatedPrincipal,
    requestedConversationId
);

String answer = chatClient.prompt()
    .user(question)
    .advisors(SessionAdvisors.session(sessionId))
    .call()
    .content();
~~~

`conversationRegistry` is the application component that verifies ownership. Do not take tenant ID, user ID, or access permissions from the prompt or from model-generated tool arguments.

Principles to follow:

- Give each user and each independent conversation its own session ID.
- Verify session ownership before reading, writing, listing, or deleting.
- Do not use a fixed ID like `default` for all requests.
- Do not treat hard-to-guess session IDs as an authorization mechanism.
- Set retention periods and deletion workflows according to the application's data policy.

A session has metadata for storing attributes such as the principal, agent name, or agent version. Metadata helps look up and manage sessions; it does not replace authorization checks in endpoints or services.

## 7. Event log, active view, and compaction

Session Memory does not merely store a flat list of messages. It stores `SessionEvent` entries in append order:

- `MESSAGE`: a Spring AI message such as `UserMessage`, `AssistantMessage`, or `ToolResponseMessage`.
- `COMPACTION`: a boundary defining the active view after the history has been compacted.
- Custom events: progress or status data written by the application, which do not enter the prompt unless converted into messages.

There are two different ways to read:

~~~java
// Messages in the active view that the model is allowed to see.
List<Message> promptHistory =
    sessionService.getActiveMessages(sessionId);

// The full event log, including events hidden from the active view by compaction.
List<SessionEvent> auditLog =
    sessionService.getEvents(sessionId, EventFilter.all());
~~~

`EventFilter.active()` reads the active view. `EventFilter.all()` reads the entire log. Compaction does not delete or modify old events; it appends a boundary to determine which portion of the history is still included in the prompt. This lets you preserve an audit history in the log while only passing a shorter window to the model.

### Windows must preserve complete turns

History should not be sliced between an assistant tool call and its tool result. A provider may reject a prompt if an assistant message containing a tool call is not followed by the corresponding tool responses.

Session event filtering expands a `lastN` window back to the start of the turn if the cut point falls mid-turn. As a result, the window never starts with an orphaned tool result missing its tool call or an assistant reply missing its opening question.

Example:

~~~text
Log:
  U1 A1 U2 A2[tool call] T2[result] A2-final

Request lastN(2):
  T2[result] A2-final

Active view after expansion:
  U2 A2[tool call] T2[result] A2-final
~~~

### Compaction by turn or token count

The configuration example used above:

~~~java
.compaction(
    new TurnCountTrigger(20),
    WindowCompactionStrategy.builder()
        .lastTurns(10)
        .build()
)
~~~

This means when the active view reaches the threshold of 20 turns, the strategy retains the 10 most recent turns. You can use `TokenCountTrigger` and `tokenBudget(...)` if you want to limit by estimated token count instead of turn count.

When a summarizer is configured, older turns are summarized into a summary turn. The summary is added to the active view via a compaction boundary; the original log remains intact. The latest turn is always preserved in full, even if that turn alone exceeds the window, so that an active tool loop is never truncated.

## 8. EventFilter and MessageFilter

The two filters take effect at different times:

| Filter | Timing | Meaning |
| --- | --- | --- |
| `EventFilter` | When reading the session | Selects which events are included in the active prompt view |
| `MessageFilter` | When writing messages | Decides whether a new message should be persisted |

Example of loading a smaller window for a single request:

~~~java
String answer = chatClient.prompt()
    .user("Briefly summarize the conversation.")
    .advisors(a -> a
        .param(
            SessionMemoryAdvisor.SESSION_ID_CONTEXT_KEY,
            sessionId
        )
        .param(
            SessionMemoryAdvisor.EVENT_FILTER_CONTEXT_KEY,
            EventFilter.lastN(5)
        ))
    .call()
    .content();
~~~

`EventFilter` only hides events from that read; the events remain in the log. If `MessageFilter` rejects a message, the message is not persisted.

Tool calls and tool results are always persisted by `SessionMemoryAdvisor`, because persisting only half of the pair would create an invalid history. If an `EventFilter` excludes a tool response while keeping the assistant tool call, the advisor detects the incomplete pair and drops that pair from the prompt. When the model needs to see the tool transcript, keep the `TOOL` message type in the active view as well.

## 9. Handling returnDirect and early-terminating tool loops

When a tool has `returnDirect = true`, `ToolCallingAdvisor` may terminate the loop without calling the model again. In that case, `SessionMemoryAdvisor` alone cannot record the final tool result into the session because it runs on each model round; there is no subsequent round for it to observe.

That is why you should configure both `SessionMemoryAdvisor` and `SessionTurnAdvisor` via `SessionAdvisors`. `SessionTurnAdvisor` sees the final result of the entire `ChatClient` call and records the tool result from an early-terminating loop. It also handles results when the tool-call limit is exceeded.

This matters when the next turn needs to know what data the previous tool returned. With loop history alone, the direct result only serves the current caller and does not automatically appear in the session of the next request.

## 10. Using the legacy ChatMemory API in existing projects

In earlier versions, applications commonly used `ChatMemory`, `MessageWindowChatMemory`, and `MessageChatMemoryAdvisor`. These APIs have been deprecated since Spring AI 2.1.0 in favor of Session Memory.

If you are maintaining a legacy application, the position of `MessageChatMemoryAdvisor` relative to `ToolCallingAdvisor` determines which messages get saved:

| Position | Behavior |
| --- | --- |
| Outside the loop, default order `HIGHEST_PRECEDENCE + 200` | Reads history once before the loop; writes user message and final assistant reply after the loop; does not see intermediate tool calls/results |
| Inside the loop, order higher than `ToolCallingAdvisor` (e.g., `+400`) | Runs on every model round; can save tool calls/results for use in later turns |

Example of the legacy advisor outside the loop:

~~~java
ChatClient client = ChatClient.builder(chatModel)
    .defaultAdvisors(
        MessageChatMemoryAdvisor.builder(chatMemory).build()
    )
    .build();
~~~

This behavior is safe for repositories that only store user/assistant messages, though the tool transcript is not retained in memory.

If you place the legacy advisor inside the loop, the repository must be able to serialize `ToolResponseMessage` and assistant tool-call messages. In that case, `ToolCallingAdvisor`'s internal history must be disabled to avoid duplicate writes. `DefaultChatClient` automatically detects a memory advisor inside the loop and disables internal history; if you construct `ToolCallingAdvisor` manually, call `disableInternalConversationHistory()` on its builder.

Legacy repositories that fully support tool messages include `InMemoryChatMemoryRepository`, `RedisChatMemoryRepository`, and `Neo4jChatMemoryRepository`. Do not assume every repository can persist tool calls and tool results. For JDBC persistence and full tool history, Session Memory with `JdbcSessionRepository` is the appropriate choice.

For new projects on Spring AI 2.1.0, prefer Session Memory. It stores tool messages as events, preserves whole turns, and provides compaction suitable for long conversations.

## 11. When orchestrating manually with ChatModel

`SessionAdvisors` is the integration for `ChatClient`. If you call `ChatModel` and `ToolCallingManager` directly, the application must combine the two history scopes itself:

1. Read the session's active view at the start of a new turn.
2. Add the current `UserMessage` to the prompt.
3. Keep `ToolExecutionResult.conversationHistory()` as internal history to call the model in the next round.
4. Record the new messages produced during the turn into the session exactly once: the assistant tool-call message, the tool response, and the final assistant message.
5. In the next turn, reload the active view from the session rather than relying on a list variable held in process memory.

Example of the internal orchestration part:

~~~java
List<Message> history =
    new ArrayList<>(sessionService.getActiveMessages(sessionId));

history.add(new UserMessage(question));
Prompt prompt = new Prompt(history, chatOptions);
ChatResponse response = chatModel.call(prompt);

while (response.hasToolCalls()) {
    ToolExecutionResult result =
        toolCallingManager.executeToolCalls(prompt, response);

    // This is the history for the next round of the same turn.
    history = new ArrayList<>(result.conversationHistory());
    prompt = new Prompt(history, chatOptions);
    response = chatModel.call(prompt);
}
~~~

This snippet illustrates the loop; the orchestrator must also record the new messages into `SessionService` as they occur. Do not re-write the entire `history` on every iteration. Make sure to preserve the assistant tool-call message and corresponding `ToolResponseMessage` pair, then record the final assistant message when the model finishes. If `returnDirect` terminates the loop, the application must also persist the directly returned tool result.

At the API level, `SessionService.appendMessage(sessionId, message)` appends a single message to the event log. When orchestrating manually, call it exactly once for each new message: the user message, the assistant message with tool calls, the tool response, and the final assistant message. Do not re-append messages that were already present in the active view before the turn began.

`ToolCallingManager` is not aware of session IDs, does not automatically load history from a repository, and does not automatically persist messages for the next turn. Those responsibilities belong to the application's orchestration layer when not using `ChatClient` with `SessionAdvisors`.

## 12. ToolContext is not conversation memory

`ToolContext` passes application data for a single tool invocation, such as tenant ID, user ID, or request metadata. It is not a store for conversation history and is not automatically visible to the model.

| Data | Appropriate place |
| --- | --- |
| Questions and answers from previous turns | Session Memory |
| Assistant tool calls and tool results of the current round | Tool loop history, and Session Memory if needed across turns |
| Authenticated tenant ID, user ID | `ToolContext` or application-constructed security context |
| Permission to invoke a tool | Authorization/service layer |
| Long-term facts to remember such as preferences or profiles | Business store or appropriate memory/retrieval store |

Do not stuff the entire conversation history into `ToolContext` expecting the tool to infer previous turns on its own. A tool receives its own parameters and explicitly passed application context; building the prompt history belongs to the advisor/orchestrator.

## 13. Persistence and multi-instance deployment

`InMemorySessionRepository` is suitable for tests and demos. Data is lost when the process restarts and is not shared across instances.

`JdbcSessionRepository` stores session metadata and the event log in a relational database. Spring AI 2.1.0 supports PostgreSQL, MySQL, MariaDB, Microsoft SQL Server, and H2. You can use the `spring-ai-starter-model-session-jdbc` starter so Spring Boot configures `SessionService` and the repository.

With multiple application instances:

- Use a shared repository instead of an in-memory store.
- Generate stable session IDs and verify ownership on every instance.
- Use TTLs and cleanup jobs for expired sessions according to retention requirements.
- Do not hold a single shared history in a field of a singleton `ChatClient` or service.
- If auditing is needed, read the full event log; if prompting is needed, read the active view.

The session log provides append idempotency by event ID and supports optimistic concurrency for batch appends and compaction. Even so, two turns should not run concurrently on the same session. Session memory requires the application to serialize calls per session; if two calls for the same session run in parallel, messages can interleave and corrupt the conversation order.

## 14. Testing the difference between the two history types

Design tests by scope:

| Test case | What to verify |
| --- | --- |
| One turn with two tool rounds | The second model round receives the assistant tool call and tool result from the previous round |
| End of turn | Internal loop history is not treated as automatic persistence |
| New turn with the same session ID | The prompt receives the active history from the previous turn |
| New turn with a different session ID | No messages from the other session appear |
| Two concurrent users | Session IDs and histories are not mixed |
| `returnDirect` tool | The final tool result is recorded in the session by `SessionTurnAdvisor` |
| Tool-call limit terminates the loop | Partial results and limit information are saved properly according to the session advisor |
| Compaction | The active view preserves whole turns and does not split a tool call from its tool response |
| Event filter excludes tool messages | The advisor does not send incomplete tool message pairs to the model |
| Manual ChatModel loop | The application records each new message exactly once and reloads the session on the next turn |
| Repository restart | The JDBC repository can still read the session and active view |
| Two concurrent requests on the same session | The application queues or rejects the second request per policy |

Mock `ChatModel` to return responses with fixed tool calls, use a fake `ToolCallback` to produce deterministic tool results, and inspect the message history sent into each round. For Session Memory, inspect both `getEvents(sessionId, EventFilter.all())` and `getActiveMessages(sessionId)` to observe the difference between the raw log and the prompt view.

## 15. Common design mistakes

| Symptom | Cause | Fix |
| --- | --- | --- |
| Model forgets tool result in the next round | `ToolExecutionResult.conversationHistory()` was not passed into the next prompt | Continue the loop using the history returned by the manager |
| Model forgets previous turn | Only internal tool loop is used; session memory is not configured | Use `SessionAdvisors` or load/save the session manually |
| Tool results are duplicated in the prompt | Internal loop history is enabled while a memory advisor inside the loop also records the same messages | Use `SessionAdvisors` or disable internal history when a memory advisor is inside the loop |
| Tool result missing in the next turn | Only `SessionMemoryAdvisor` is used, and the tool loop ended via `returnDirect` | Register `SessionTurnAdvisor` as well via `SessionAdvisors` |
| Provider rejects prompt history | An assistant tool call has no corresponding tool response | Keep tool call/result pairs intact; do not cut mid-turn |
| Users' histories get mixed | A fixed session ID is used or ownership is not checked | Create separate sessions per user and conversation |
| History disappears after redeployment | Only `InMemorySessionRepository` is used | Use a durable repository such as JDBC |
| Token count grows continuously | No event filter/window or compaction is configured | Configure a turn window or token budget |
| Messages interleave between two requests | Two turns are allowed to run concurrently on the same session | Serialize requests per session ID |
| Manual loop has duplicate messages | The entire history is persisted on every iteration | Only append newly produced messages once |

## Hands-on exercise

Build an order support assistant with two turns:

**Turn 1:** The user asks for the status and total amount of order `ORD-100`. The model calls `lookup_order`, then calls `calculate_total`, and then replies.

**Turn 2:** The user asks "If a 50,000 VND voucher is applied, what is the new total?". The model must understand that the question refers to the order just looked up.

Implement the following:

1. Use `ToolCallingAdvisor` to keep tool calls and tool results across the rounds of turn 1.
2. Use `SessionAdvisors` to save turn 1 into the session.
3. Send turn 2 with the same session ID and verify that the active history is loaded into the prompt.
4. Send another request with a separate session ID and verify that no data for `ORD-100` is visible.
5. Add a tool with `returnDirect = true`; verify that the tool result is still saved after the loop ends early.
6. Enable turn-count compaction and verify that the active view does not cut between a tool call and its tool result.
7. Send two concurrent requests on the same session; design a serialization mechanism and test the ordering.

After completing the exercise, explain why `ToolExecutionResult.conversationHistory()` does not replace Session Memory, and why a tool result needs to be persisted in the session if later turns depend on it.

## Key takeaways

Internal tool-loop history serves the model rounds within a single turn: it retains assistant tool calls and tool responses so the model can continue in the right sequence. Multi-turn memory serves the entire conversation: it persists turns, restores the active view, manages session IDs, and compacts history when needed. In Spring AI 2.1.0, use `SessionAdvisors` to combine `SessionMemoryAdvisor` inside the loop with `SessionTurnAdvisor` outside the loop. When orchestrating manually with `ChatModel`, the application must load, append, and persist new messages to the session itself.

## References

- [Spring AI 2.1.0 — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html)
- [Spring AI 2.1.0 — Session Memory](https://docs.spring.io/spring-ai/reference/api/session.html)
- [Spring AI 2.1.0 — ChatClient Integration](https://docs.spring.io/spring-ai/reference/api/session/chat-client.html)
- [Spring AI 2.1.0 — Session Concepts](https://docs.spring.io/spring-ai/reference/api/session/concepts.html)
- [Spring AI 2.1.0 — Event Filtering](https://docs.spring.io/spring-ai/reference/api/session/event-filter.html)
- [Spring AI 2.1.0 — Compaction](https://docs.spring.io/spring-ai/reference/api/session/compaction.html)
- [Spring AI 2.1.0 — JDBC Repository](https://docs.spring.io/spring-ai/reference/api/session/jdbc.html)
- [Spring AI 2.1.0 — Upgrading to 2.1.0](https://docs.spring.io/spring-ai/reference/upgrade-notes.html)
