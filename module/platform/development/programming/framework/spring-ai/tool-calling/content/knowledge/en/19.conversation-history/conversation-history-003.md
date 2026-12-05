# Impact of ChatMemory Advisor Placement on Persisted Messages

In Spring AI, `MessageChatMemoryAdvisor` both reads history before calling the model and persists messages after the model responds. When an application enables tool calling, a single chat turn can involve multiple rounds: the assistant requests a tool call, the tool returns a result, and the model receives the result and either requests another tool or produces the final answer. The placement of the memory advisor relative to `ToolCallingAdvisor` determines whether the advisor sees all of those intermediate rounds or only the initial request and final answer.

In Spring AI 2.x's default configuration, `MessageChatMemoryAdvisor` sits **outside** the tool loop. It saves the last user message and the final assistant message; the intermediate assistant tool-call requests and `ToolResponseMessage` instances are not written to `ChatMemory`. If you place the advisor **inside** the loop, it runs on each round and can persist the full tool transcript, provided the repository supports these message types and `ToolCallingAdvisor`'s internal history is handled properly to avoid duplicate writes.

## 1. A tool-calling turn contains multiple messages

Suppose a user asks for an order status. The model calls `findOrder`, receives the result, then calls `findShipment`, and finally synthesizes an answer. The complete history within that single turn may include:

1. `UserMessage`: the initial question.
2. `AssistantMessage`: the request to call `findOrder`.
3. `ToolResponseMessage`: the result of `findOrder`.
4. `AssistantMessage`: the request to call `findShipment`.
5. `ToolResponseMessage`: the result of `findShipment`.
6. `AssistantMessage`: the final answer.

These intermediate messages are essential when the model needs to continue a multi-step turn. However, not every memory advisor persists them. You must distinguish between **internal tool-loop history** and **messages written to `ChatMemoryRepository`**: the tool loop can retain the full transcript needed to finish the current request while memory only stores the final user/assistant pair for future requests.

```mermaid
sequenceDiagram
    actor U as User
    participant M as ChatMemory
    participant A as MessageChatMemoryAdvisor
    participant L as ToolCallingAdvisor
    participant AI as ChatModel
    participant T as Tool

    U->>A: UserMessage
    A->>M: Read history
    A->>M: Save UserMessage
    A->>L: Request + history
    loop Each tool round
        L->>AI: Current prompt
        AI-->>L: Assistant tool call or final
        opt Has tool call
            L->>T: Execute tool
            T-->>L: ToolResponseMessage
        end
    end
    L-->>A: Final response
    A->>M: Save final AssistantMessage
    A-->>U: Answer
```

The diagram above illustrates the memory advisor outside the loop, which is the default placement in Spring AI 2.x. When placing the advisor inside the loop, memory read/write operations occur on every round rather than once around the entire turn.

## 2. Advisor order determines chain placement

`ChatClient` executes advisors according to their `getOrder()` value, not the order in which you pass them to `defaultAdvisors(...)` or `.advisors(...)`. A lower order value runs earlier on the request path toward the model and later on the response path back to the caller. The chain behaves like a stack.

In Spring AI 2.x, the relevant default values are:

| Advisor | Default Order | Role |
| --- | --- | --- |
| `MessageChatMemoryAdvisor` | `Ordered.HIGHEST_PRECEDENCE + 200` | Reads/writes `ChatMemory` |
| `ToolCallingAdvisor` | `Ordered.HIGHEST_PRECEDENCE + 300` | Orchestrates the tool-calling loop |

Because `+200` is lower than `+300`, the memory advisor wraps around the tool loop. It is invoked once before the first round and once after the final round finishes. To make the memory advisor run inside the loop, set its order higher than `ToolCallingAdvisor`'s order—for example, `HIGHEST_PRECEDENCE + 400`.

```mermaid
flowchart TD
    subgraph OUT["Memory advisor outside tool loop — default"]
        A1["Memory before: read history + save user"] --> B1["ToolCallingAdvisor: model/tool rounds"]
        B1 --> C1["Memory after: save final assistant"]
    end
    subgraph IN["Memory advisor inside tool loop"]
        A2["ToolCallingAdvisor starts loop"] --> B2["Memory before: read history + save new message"]
        B2 --> C2["ChatModel returns assistant/tool call"]
        C2 --> D2["Memory after: save assistant response"]
        D2 --> E2["Tool runs, result becomes message for next round"]
        E2 --> B2
    end
```

Do not infer placement from how this is written:

```java
ChatClient.builder(chatModel)
        .defaultAdvisors(memoryAdvisor, anotherAdvisor)
        .build();
```

The framework sorts by `getOrder()`. If two advisors share the same order, the execution order can be indeterminate. Use explicit order values and verify the actual chain whenever advisors depend on one another.

## 3. Default placement: Memory advisor outside the loop

In Spring AI 2.x, `MessageChatMemoryAdvisor` has a default order of `HIGHEST_PRECEDENCE + 200`, which is lower than `ToolCallingAdvisor` (`+300`). The memory advisor:

- Reads history once before the tool loop starts.
- Adds history to the current turn's prompt.
- Saves the request's user message.
- Waits for the tool loop to finish.
- Saves the final assistant message once the model finishes answering.

It does not see assistant tool-call requests or tool responses from intermediate rounds. Those messages are still retained by `ToolCallingAdvisor` in its internal conversation history so the model can continue using them within that same turn.

Default configuration example:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;

ChatMemory chatMemory = /* application's repository and memory policy */;

ChatClient chatClient = ChatClient.builder(chatModel)
        .defaultAdvisors(
                MessageChatMemoryAdvisor.builder(chatMemory).build())
        .build();

String answer = chatClient.prompt()
        .user("Check order ORD-42 and delivery status.")
        .tools(orderTools)
        .advisors(a -> a.param(ChatMemory.CONVERSATION_ID, conversationId))
        .call()
        .content();
```

The persisted data takes this conceptual shape:

| Step | Message | Saved to ChatMemory outside loop? |
| --- | --- | --- |
| 1 | User asks about order status | Yes |
| 2 | Assistant requests `findOrder` | No |
| 3 | Tool returns `findOrder` result | No |
| 4 | Assistant requests `findShipment` | No |
| 5 | Tool returns `findShipment` result | No |
| 6 | Assistant returns final answer | Yes |

This is a safe option for repositories that only support standard `UserMessage` and `AssistantMessage`. It also keeps memory leaner by avoiding persisting all the technical tool-loop exchanges.

## 4. What happens to the tool transcript when the advisor is outside?

`ToolCallingAdvisor` maintains its own conversation history while running the loop. When the model returns tool calls, the manager executes the tools, appends tool responses to the history, and sends the updated history to the next model call. Consequently, the model can still use prior tool results within the same request.

However, when the chat turn finishes, the outer `MessageChatMemoryAdvisor` only receives the final response. On the next request, it loads history from the repository and the model only sees the initial question and final answer—not the details of which tools were called or each individual tool result.

This works well when the final answer already summarizes enough information to continue the conversation. For example, if the model answers “Order ORD-42 is in transit and expected to arrive on Nov 28”, the next turn can continue from that conclusion.

Placing the advisor outside the loop may not be suitable when:

- Subsequent turns need to know exactly which tool was called and with what arguments.
- The model needs to re-inspect previous tool results rather than relying on the final summary.
- The workflow needs to resume from a paused tool round or pending confirmation.
- The application wants to use the tool transcript for verification or analytics.

`ChatMemory` is designed to store information needed for model context, not a complete audit store. If you need to store every event for auditing, use a dedicated event log or conversation history store.

## 5. Placing the Memory advisor inside the tool loop

To persist the full tool transcript, place the memory advisor after `ToolCallingAdvisor` in the advisor chain by assigning an order greater than `+300`. Then, each time the tool loop re-invokes the inner portion of the chain, the memory advisor runs again:

1. Before each model round, the memory advisor loads existing history and appends the new messages for that round.
2. After each model response, the memory advisor saves the assistant message; if it is a tool-call request, the assistant message containing tool calls is also saved.
3. On the next round, the latest tool response is added to memory.
4. After the final round, the final assistant message is saved.

Example:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.core.Ordered;

MessageChatMemoryAdvisor memoryInsideLoop =
        MessageChatMemoryAdvisor.builder(chatMemory)
                .order(Ordered.HIGHEST_PRECEDENCE + 400)
                .build();

ChatClient chatClient = ChatClient.builder(chatModel)
        .defaultAdvisors(memoryInsideLoop)
        .build();

String answer = chatClient.prompt()
        .user("Check order ORD-42 and delivery status.")
        .tools(orderTools)
        .advisors(a -> a.param(ChatMemory.CONVERSATION_ID, conversationId))
        .call()
        .content();
```

Because the memory advisor is at `+400`, it comes after `ToolCallingAdvisor` at `+300` and runs inside the loop. `DefaultChatClient` detects a `MemoryAdvisor` inside the loop and automatically disables the auto-registered tool advisor's internal conversation history. That way memory manages the transcript across rounds without duplicate writes from two history mechanisms.

When constructing `ToolCallingAdvisor` manually, disable internal history explicitly:

```java
ToolCallingAdvisor toolCallingAdvisor = ToolCallingAdvisor.builder()
        .disableInternalConversationHistory()
        .build();

MessageChatMemoryAdvisor memoryInsideLoop =
        MessageChatMemoryAdvisor.builder(chatMemory)
                .order(Ordered.HIGHEST_PRECEDENCE + 400)
                .build();

ChatClient chatClient = ChatClient.builder(chatModel)
        .defaultAdvisors(toolCallingAdvisor, memoryInsideLoop)
        .build();
```

`disableInternalConversationHistory()` is equivalent to `conversationHistoryEnabled(false)`. This setting tells the tool advisor that a memory advisor inside the loop is responsible for loading and saving history. If you construct a tool advisor manually and forget this step, history may be duplicated or fed into the chain in unintended ways.

## 6. Comparing stored data between the two placements

Suppose a turn invokes two tools sequentially:

```text
User: Check order ORD-42 and delivery status.
Assistant: tool call findOrder({orderId: "ORD-42"})
Tool: {status: "PACKED", shipmentId: "SHP-9"}
Assistant: tool call findShipment({shipmentId: "SHP-9"})
Tool: {status: "IN_TRANSIT", eta: "2026-11-28"}
Assistant: Order ORD-42 is in transit and expected to arrive on Nov 28.
```

Result in the repository:

| Message | Memory outside loop | Memory inside loop |
| --- | --- | --- |
| User question | Saved | Saved |
| Assistant tool call `findOrder` | Not saved | Saved |
| Tool response from `findOrder` | Not saved | Saved |
| Assistant tool call `findShipment` | Not saved | Saved |
| Tool response from `findShipment` | Not saved | Saved |
| Assistant final answer | Saved | Saved |

With memory inside the loop, intermediate messages become part of the context loaded for future requests, subject to window limits and repository capacity. The model can see which tools it already tried, what results it received, and why it reached its conclusion.

## 7. Which message types must the repository support?

This is the most critical requirement when placing `MessageChatMemoryAdvisor` inside the loop. A tool transcript does not consist solely of user and assistant text. It can contain:

- `AssistantMessage` containing tool-call requests.
- `ToolResponseMessage` containing tool results.
- `AssistantMessage` containing the final answer.

The repository must accurately serialize and deserialize these message types. If a repository only supports standard user/assistant messages, saving tool calls or tool responses may fail, lose data, or produce an invalid history for the provider.

According to Spring AI documentation, the built-in repositories listed as supporting the full message set for running a memory advisor inside the loop are:

| Repository | Usable inside loop with tool messages? |
| --- | --- |
| `InMemoryChatMemoryRepository` | Yes |
| `RedisChatMemoryRepository` | Yes |
| `Neo4jChatMemoryRepository` | Yes |
| Other repositories | Verify specific support before use |

In particular, if you are using a JDBC-backed `ChatMemoryRepository`, do not assume it can persist tool messages. For JDBC and the need to persist complete tool transcripts, Session Memory is the direction recommended by Spring AI.

## 8. When is memory outside the loop appropriate?

Choose the default placement outside the loop when the final answer alone is enough for the model to sustain the conversation and you want the repository to store only standard user/assistant messages.

Benefits:

- Compatible with any `ChatMemoryRepository` supported for standard messages.
- Reduces memory footprint and history token usage on subsequent turns.
- Avoids storing detailed tool arguments and results when unnecessary.
- Keeps conversational memory separate from tool execution logs.

Good example: an FAQ assistant that calls a tool to check opening hours or weather and then returns a short summary. Later turns usually only need that previous conclusion, not the raw JSON from every tool.

## 9. When is memory inside the loop appropriate?

Choose memory inside the loop when subsequent turns need to see the tool transcript or continue reasoning from specific tool results.

Common scenarios:

- An agent performs multi-step lookups and needs to avoid re-invoking tools it already tried.
- A workflow needs to review raw tool data before taking the next action.
- A flow involves pauses/confirmations between tool steps.
- The model needs to cross-check results from multiple tools to spot inconsistencies.

In return, the repository must support tool messages, memory grows faster, and internal history must be managed properly. Do not place the advisor inside the loop merely to “store more”; clearly identify which messages need to survive into future turns.

## 10. Advisor placement also affects other advisors

`ToolCallingAdvisor` is a recursive advisor: it re-invokes the inner portion of the advisor chain for each tool round. Therefore, an advisor placed before it runs once for the entire request; an advisor placed after it runs again on every model/tool round.

For example, `SimpleLoggerAdvisor` with order `0` sits inside the loop by default and logs every model request/response. If you configure a logging advisor with a lower order than `ToolCallingAdvisor`, it may only observe the initial request and final response. The same applies to other advisors such as retrieval, prompt augmentation, or policy checks.

| Placement | Behavior | Example impact |
| --- | --- | --- |
| Order lower than ToolCallingAdvisor | Outside the loop, runs once | Loads memory once, saves final result |
| Order higher than ToolCallingAdvisor | Inside the loop, runs each round | Loads memory and records every tool round |
| Equal order | Indeterminate order | Do not rely on execution order |

When combining multiple advisors, map out their order values and explicitly determine which advisors must see intermediate tool messages. Do not rely solely on registration order in the builder.

## 11. Differences across Spring AI versions

The meaning of ChatMemory advisor placement shifts with each version's tool-calling architecture:

| Version | Where is the tool loop? | Impact on ChatMemory |
| --- | --- | --- |
| Spring AI 1.0.x | Inside `ChatModel` | `MessageChatMemoryAdvisor` at `ChatClient` cannot step into internal rounds; only saves user and final assistant |
| Spring AI 2.0.x | `ToolCallingAdvisor` in `ChatClient` advisor chain | Order decides whether memory is outside or inside the loop |
| Spring AI 2.1.0 | `MessageChatMemoryAdvisor` ordering mechanism still exists, but this API is deprecated | Consider migrating to Session Memory |

In Spring AI 2.0, the tool loop became part of the advisor chain. The default order of the ChatMemory advisor changed from `HIGHEST_PRECEDENCE + 1000` to `+200`, placing it outside `ToolCallingAdvisor` at `+300`. If upgrading from an earlier version, re-verify your order configuration instead of assuming memory sits where it used to.

Starting in Spring AI 2.1.0, `MessageChatMemoryAdvisor` and the `ChatMemory` API are deprecated in favor of Session Memory and scheduled for removal in 3.0.0. The `MessageChatMemoryAdvisor` examples in this lesson are useful for understanding and maintaining existing applications; for new applications, consider Session Memory.

## 12. Session Memory: the new direction for tool transcripts

Session Memory stores conversations as an append-only event log and constructs prompts from a view over that log. It understands turns, keeps tool calls and tool results within the same turn, and supports compaction along turn boundaries so a tool call is never separated from its corresponding result.

`SessionAdvisors` creates two advisors with default placements:

| Advisor | Default Order | Role |
| --- | --- | --- |
| `SessionTurnAdvisor` | `HIGHEST_PRECEDENCE + 200` | Wraps the entire `ChatClient` call, handles turns and compaction |
| `ToolCallingAdvisor` | `HIGHEST_PRECEDENCE + 300` | Orchestrates the tool loop |
| `SessionMemoryAdvisor` | `HIGHEST_PRECEDENCE + 1000` | Loads/saves messages at each model round inside the loop |

Configuration example:

```java
ChatClient chatClient = ChatClient.builder(chatModel)
        .defaultAdvisors(
                SessionAdvisors.builder(sessionService)
                        .build())
        .build();

String answer = chatClient.prompt()
        .user("Check order ORD-42 and delivery status.")
        .tools(orderTools)
        .advisors(SessionAdvisors.session(sessionId))
        .call()
        .content();
```

`SessionMemoryAdvisor` runs each round, saving the user message or tool result and the model reply; assistant replies with tool calls are also saved. `SessionTurnAdvisor` runs once for the entire turn, handling tool results if the loop ends without another model round—such as `returnDirect` or hitting the tool-call limit—and then running compaction if triggered.

Session Memory also preserves tool transcript integrity: if history is filtered such that an assistant tool call no longer has its matching tool response, the advisor can drop the incomplete portion from the prompt. The history window expands back to the start of the turn so tool calls are never split from their results.

## 13. Testing advisor placement

Do not verify only the final answer. Verify the exact messages persisted in the repository.

| Scenario | Memory outside loop | Memory inside loop |
| --- | --- | --- |
| Request without tool calls | User + final assistant | User + final assistant |
| Single tool call | User + final assistant | User + assistant tool call + tool result + final assistant |
| Multiple tool rounds | User + final assistant | All assistant tool calls/tool results per round + final |
| Tool execution error | Follows final response of the loop | Can save tool-call request and tool error/result per processor |
| Repository does not support `ToolResponseMessage` | Can still work | Not suitable |
| `returnDirect` | Check the actual response received by the outer advisor; do not assume it resembles a model-generated final assistant message | Tool loop may end before the next model round; test separately, whereas `SessionTurnAdvisor` in Session Memory has a mechanism to persist direct tool results |

Example verification of the message list after a turn with one tool call:

```java
List<Message> messages = chatMemory.get(conversationId);

assertThat(messages)
        .anyMatch(UserMessage.class::isInstance);
assertThat(messages)
        .anyMatch(message -> message instanceof AssistantMessage assistant
                && !assistant.getToolCalls().isEmpty());
assertThat(messages)
        .anyMatch(ToolResponseMessage.class::isInstance);
assertThat(messages)
        .anyMatch(message -> message instanceof AssistantMessage assistant
                && assistant.getToolCalls().isEmpty());
```

This is a conceptual check; in real tests, distinguish assistant tool-call messages from final assistant messages using specific content or metadata rather than relying solely on `getToolCalls().isEmpty()` if the provider uses other message part types.

### Recommended test matrix

- [ ] Advisor order is sorted by `getOrder()`, not registration order.
- [ ] With default order, the repository receives only the user message and final assistant response.
- [ ] With order `+400`, the repository receives assistant tool-call messages and tool responses for each round.
- [ ] `ToolCallingAdvisor` auto-registration detects a memory advisor inside the loop.
- [ ] When constructing `ToolCallingAdvisor` manually, internal history is disabled.
- [ ] A repository inside the loop serializes/deserializes `ToolResponseMessage` and tool-call requests properly.
- [ ] `conversationId` is passed on every request and conversations are not mixed.
- [ ] Multi-round tool loops still supply complete history to the model on subsequent rounds.
- [ ] Streaming responses are aggregated before memory persists the complete response.
- [ ] `returnDirect`, tool-call limits, and mid-loop errors are tested separately.

## 14. Common configuration mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Assuming `defaultAdvisors(memory, tool)` determines execution order | Actual order differs from expectations | Set and verify `getOrder()` |
| Assuming default memory saves the tool transcript | Next turn lacks intermediate tool messages | Place advisor inside the loop or use Session Memory |
| Placing memory inside the loop with a repository that lacks tool message support | Read/write failures or invalid history | Use a compatible repository or Session Memory |
| Constructing `ToolCallingAdvisor` manually without disabling internal history | History may be duplicated or fed into the chain twice | Call `.disableInternalConversationHistory()` |
| Using `ChatMemory` as a complete audit log | Intermediate messages are dropped or truncated by window limits | Use a dedicated event log/history store |
| Omitting `conversationId` | Advisor throws `IllegalArgumentException` | Pass conversation ID on every request |
| Upgrading 1.x to 2.x without reviewing order | Memory position shifts relative to tool advisor | Check default orders for the exact version |
| Using `MessageChatMemoryAdvisor` for new 2.1+ projects without checking deprecation | Introduces dependency on an API slated for removal | Consider Session Memory |

## 15. Placement selection checklist

- [ ] Identify which Spring AI version is running.
- [ ] Identify whether the tool loop lives in `ChatModel` or `ToolCallingAdvisor`.
- [ ] Determine whether later turns need assistant tool-call and tool-response messages or only the final answer.
- [ ] If only user/final assistant messages are needed, keep `MessageChatMemoryAdvisor` outside the loop at its default order.
- [ ] If tool transcripts are needed, place the memory advisor after `ToolCallingAdvisor` with an order greater than `+300`.
- [ ] When memory is inside the loop, verify the repository supports all tool message types.
- [ ] When creating `ToolCallingAdvisor` manually, disable internal conversation history.
- [ ] Verify the message window does not drop necessary conversation context.
- [ ] Pass the conversation ID on every request.
- [ ] If using Spring AI 2.1+, evaluate Session Memory instead of the deprecated `ChatMemory` API.
- [ ] Use a dedicated history/audit store if complete, long-term retention is required.

## References

- [Spring AI 2.1 — Tool Calling: Memory and the Tool Loop](https://docs.spring.io/spring-ai/reference/api/tools.html)
- [Spring AI 2.1 — ToolCallingAdvisor](https://docs.spring.io/spring-ai/reference/api/tools/tool-calling-advisor.html)
- [Spring AI 2.1 — ChatClient API and Advisor Configuration](https://docs.spring.io/spring-ai/reference/api/chatclient.html)
- [Spring AI 1.0 — Chat Memory](https://docs.spring.io/spring-ai/reference/1.0/api/chat-memory.html)
- [Spring AI 2.1 — Session Memory](https://docs.spring.io/spring-ai/reference/api/session.html)
- [Spring AI 2.1 — Session Memory in ChatClient](https://docs.spring.io/spring-ai/reference/api/session/chat-client.html)
- [Spring AI 2.1 — Upgrade Notes](https://docs.spring.io/spring-ai/reference/upgrade-notes.html)

The placement of `MessageChatMemoryAdvisor` determines whether memory saves only the final user/assistant pair or the entire chain of tool calls and tool results. Choose placement based on the context needed by subsequent turns, verify the repository's message persistence capabilities, and avoid letting two history mechanisms write the same transcript. In Spring AI 2.1.0, Session Memory is the better replacement when you need to persist tool transcripts per round and manage conversations by turn.
