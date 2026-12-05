# Maintaining Message History Across Model Call Iterations

Language models do not automatically remember prior requests. Each time an application calls the model, it must resend the messages needed for the model to understand where the conversation stands. This is especially important when tool calling spans multiple iterations: the model requests a tool call, the application executes it, sends the result back to the model, and the model may request additional tools before producing a final answer.

In Spring AI, distinguish between two history scopes:

- **History within a single tool-calling turn:** preserves the initial request, assistant tool-call requests, and tool results across model invocations within the same turn. `ToolCallingAdvisor` manages this part when using `ChatClient`.
- **History across user turns:** stores completed conversation turns so subsequent requests can understand prior context. In Spring AI 2.1, Session Memory is the recommended way to do this and persist full tool messages.

If you keep only the user's question and the final answer, the model can still answer the next question in casual chat, but it loses the trace of which tools were called and what results were returned. When a multi-step workflow needs to continue, re-check results, or recover a session after an error, the application must maintain the exact message sequence.

## 1. Why Must the Full Message Sequence Be Preserved?

Suppose a user asks: "Check order ORD-100, and if it has been delivered, tell me the delivery time." A single turn might unfold as follows:

1. The user sends the question.
2. The assistant returns an `AssistantMessage` containing a `getOrderStatus` tool call request and arguments.
3. The application executes the tool and builds a `ToolResponseMessage` containing the result correlated to that tool call.
4. The application sends the entire updated history back to the model.
5. The model may invoke another tool `getDeliveryTime`; the application executes it and appends the result to history.
6. Once no tool calls remain, the assistant generates the final answer.

Message sequence diagram:

```mermaid
sequenceDiagram
    participant U as User
    participant A as Spring AI Application
    participant M as Model
    participant T as Tool / Business Service

    U->>A: UserMessage: check ORD-100
    A->>M: [UserMessage]
    M-->>A: AssistantMessage(tool call: getOrderStatus)
    A->>T: Execute getOrderStatus
    T-->>A: ToolResponseMessage(status=SHIPPED)
    A->>M: [UserMessage, Assistant tool call, ToolResponse]
    M-->>A: AssistantMessage(tool call: getDeliveryTime)
    A->>T: Execute getDeliveryTime
    T-->>A: ToolResponseMessage(deliveredAt=...)
    A->>M: History appended with tool call and result
    M-->>A: AssistantMessage(final answer)
    A-->>U: Order was delivered at ...
```

Each model call iteration must receive the relevant preceding messages. If you send only `ToolResponseMessage` without the `AssistantMessage` containing the tool call, the model does not know which request that result answers. If you keep the tool call without its matching result, many providers reject the prompt due to an invalid conversation sequence.

## 2. Distinguishing a Conversation Turn from a Model Call Iteration

These two concepts are not the same:

- **Conversation turn:** begins with a `UserMessage` and ends when the assistant completes its response to that request. One turn may involve multiple model call iterations and multiple tool executions.
- **Model call iteration (round):** a single prompt sent to the model and the single response returned. That response may contain the final answer or requests to call one or more tools.

Example of a turn with three iterations:

| Iteration | Model receives | Model returns | Application performs |
| --- | --- | --- | --- |
| 1 | UserMessage | AssistantMessage with tool call `lookupOrder` | Calls the order service |
| 2 | History + ToolResponse of `lookupOrder` | AssistantMessage with tool call `lookupShipment` | Calls the shipping service |
| 3 | History + ToolResponse of `lookupShipment` | AssistantMessage with final answer | Returns the result to the user |

Do not construct a fresh list containing only the current iteration's messages. The application must append responses and tool results to history before sending the next request.

## 3. Message Types Involved in Tool Calling

Spring AI represents conversations using `Message` objects rather than a concatenated text string.

| Message type | Role |
| --- | --- |
| `SystemMessage` | Instructions or rules for the model |
| `UserMessage` | Content sent by the user; starts a conversation turn |
| `AssistantMessage` | Assistant output; may be a text answer or contain a list of tool calls |
| `ToolResponseMessage` | Results returned by the application for each tool call |

An `AssistantMessage` with tool calls carries the tool name, arguments, and ID of each invocation. A `ToolResponseMessage` must hold results matched to the exact tool call ID. If the assistant requests multiple tools in one response, every result must be paired with its corresponding ID.

Conceptual example:

```text
UserMessage
  "Check order ORD-100"

AssistantMessage
  toolCall(id="call-1", name="lookupOrder", arguments={"orderId":"ORD-100"})

ToolResponseMessage
  response(toolCallId="call-1", name="lookupOrder", response={"status":"SHIPPED"})

AssistantMessage
  "Order ORD-100 has been shipped."
```

Exact field names and construction details depend on the Spring AI version's API. When using `ToolCallingManager`, let the framework build `ToolResponseMessage` and update history instead of manually assembling JSON strings.

## 4. Using ChatClient: ToolCallingAdvisor Maintains History in the Automatic Loop

With `ChatClient`, Spring AI automatically registers `ToolCallingAdvisor` in `DefaultChatClient`. This advisor manages the tool-calling lifecycle:

1. Sends the prompt and tool definitions to the model.
2. Receives the response from the model.
3. If the response contains tool calls, delegates to `ToolCallingManager` to resolve and execute callbacks.
4. Appends tool results to the conversation history.
5. Sends the updated history to the model.
6. Repeats until the model responds without requesting tools.

Example:

```java
@Service
public class OrderAssistant {

    private final ChatClient chatClient;
    private final OrderTools orderTools;

    public OrderAssistant(
            ChatClient.Builder chatClientBuilder,
            OrderTools orderTools) {
        this.chatClient = chatClientBuilder.build();
        this.orderTools = orderTools;
    }

    public String answer(String question) {
        return chatClient.prompt()
                .user(question)
                .tools(orderTools)
                .call()
                .content();
    }
}
```

When `.call()` runs, `ToolCallingAdvisor` orchestrates the call iterations automatically. The application does not need to build a `Message` list per iteration within this turn. The advisor's internal history holds the tool calls and tool responses required for the model to continue.

That does not mean the history is persisted durably for when the user returns later. To retain conversation across multiple `ChatClient` invocations, add a memory/session advisor or a dedicated history persistence mechanism.

## 5. Spring AI 2.1: Using Session Memory to Persist Both Tool Calls and Tool Results

Starting in Spring AI 2.1.0, the `ChatMemory` API, its repositories, and `MessageChatMemoryAdvisor` are deprecated in favor of Session Memory. Session Memory stores the conversation as an append-only event log, then reconstructs the history view needed for the prompt. It supports persisting both assistant tool-call messages and `ToolResponseMessage`.

Session Memory pairs two collaborating advisors:

- `SessionMemoryAdvisor` runs inside the tool-calling loop. On each model invocation, it loads relevant history, saves the user message or tool results, and then saves the assistant response. Assistant responses containing tool calls are always retained.
- `SessionTurnAdvisor` runs outside the tool-calling loop. It manages a `ChatClient` turn, handles cases where the loop finishes without another model round (such as `returnDirect` or exceeding tool call limits), and triggers compaction when needed.

### Setting Up Session Memory with JDBC

For Spring Boot applications using JDBC, add the starter:

```xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-model-session-jdbc</artifactId>
</dependency>
```

When a `DataSource` is present, Spring Boot creates `JdbcSessionRepository` and `SessionService`. With PostgreSQL or MySQL in development, schema initialization can be enabled via configuration:

```properties
spring.ai.session.repository.jdbc.initialize-schema=always
```

In production, manage schema changes through the application's migration workflow and configure appropriate database permissions.

### Attaching SessionAdvisors to ChatClient

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.session.SessionService;
import org.springframework.ai.session.advisor.SessionAdvisors;
import org.springframework.ai.session.compaction.TurnCountTrigger;
import org.springframework.ai.session.compaction.WindowCompactionStrategy;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class AssistantConfiguration {

    @Bean
    ChatClient chatClient(
            ChatModel chatModel,
            SessionService sessionService) {

        return ChatClient.builder(chatModel)
                .defaultAdvisors(SessionAdvisors.builder(sessionService)
                        .compaction(
                                new TurnCountTrigger(20),
                                WindowCompactionStrategy.builder().lastTurns(10).build())
                        .build())
                .build();
    }
}
```

Each request must supply a session ID:

```java
String answer = chatClient.prompt()
        .user(question)
        .advisors(SessionAdvisors.session(sessionId))
        .tools(orderTools)
        .call()
        .content();
```

A session is created on first use if it does not already exist. There is no default session: the application must pass an ID on every call to avoid mixing different users' histories into the same conversation.

In multi-user applications, generate or look up `sessionId` server-side based on authenticated identity and verify ownership before every read/write. Never use a shared ID across users and never allow callers to access a session merely by guessing an ID.

`SessionAdvisors.builder(sessionService)` configures the default advisor order: the turn advisor sits outside the loop, and the memory advisor sits inside the loop. Thus, each model call iteration sees the updated history and the log records both tool calls and tool results.

### Limiting History Size and Turn-Based Compaction

Session Memory supports compaction to trim the history sent to the model as conversations grow. For example, trigger compaction when the view exceeds 20 turns and retain the most recent 10 turns:

```java
SessionAdvisors.builder(sessionService)
        .compaction(
                new TurnCountTrigger(20),
                WindowCompactionStrategy.builder().lastTurns(10).build())
        .build();
```

Compaction operates on turn boundaries, so it never splits a tool call from its result. The underlying log remains intact; compaction creates a boundary defining which slice of the log serves as the prompt view.

## 6. Why You Shouldn't Rely Only on the Default MessageChatMemoryAdvisor

In earlier versions and compatibility mode, `MessageChatMemoryAdvisor` can still be used to store context. However, the advisor's position relative to `ToolCallingAdvisor` determines whether memory sees tool messages.

By default, `MessageChatMemoryAdvisor` sits outside the loop:

- Loads history once before the tool-calling loop begins.
- Saves the final user message and final assistant message after the loop finishes.
- Does not see intermediate assistant tool-call requests and tool response messages.

This is a safe default for repositories that only store user/assistant messages. If you need a complete tool transcript, the memory advisor must run inside the loop and the repository must support all message types.

Legacy configuration example placing `MessageChatMemoryAdvisor` inside the loop:

```java
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.client.advisor.api.BaseAdvisor;

var memoryAdvisor = MessageChatMemoryAdvisor.builder(chatMemory)
        .order(BaseAdvisor.HIGHEST_PRECEDENCE + 400)
        .build();

var chatClient = ChatClient.builder(chatModel)
        .defaultAdvisors(memoryAdvisor)
        .build();
```

By default, `ToolCallingAdvisor` has order `BaseAdvisor.HIGHEST_PRECEDENCE + 300`; a higher order places the memory advisor inside the loop. With an auto-registered `ToolCallingAdvisor` from `DefaultChatClient`, Spring AI detects the inner `MemoryAdvisor` and automatically disables internal conversation history to prevent duplicate recording. When constructing `ToolCallingAdvisor` manually, call `.disableInternalConversationHistory()` on the builder if an inner memory advisor already manages history.

This is a compatibility path for existing code. For Spring AI 2.1.0 and later, prefer Session Memory since `ChatMemory` and `MessageChatMemoryAdvisor` are deprecated.

### Verifying Repository Persistence Support

Not every repository supports tool messages. For example, `JdbcChatMemoryRepository` filters out `AssistantMessage` instances containing tool calls and `ToolResponseMessage` when saving; this filtering happens silently. If using JDBC with tool calling, use Session Memory with the JDBC session repository to store all message types completely.

`InMemoryChatMemoryRepository`, `RedisChatMemoryRepository`, and `Neo4jChatMemoryRepository` are listed by Spring AI as supporting full tool messages since version 2.0. Still, in Spring AI 2.1.0, Session Memory remains the recommended direction.

## 7. Controlling the Loop Manually with ChatModel

When calling `ChatModel` directly, the application receives the raw response. From Spring AI 2.x onward, `ChatModel` does not execute tool calls automatically; the application must use `ToolCallingManager`, update the prompt with `ToolExecutionResult.conversationHistory()`, and call the model again.

Blocking loop example:

```java
import java.util.ArrayList;
import java.util.List;

import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.prompt.Prompt;
import org.springframework.ai.model.tool.ToolCallingChatOptions;
import org.springframework.ai.tool.ToolCallback;
import org.springframework.ai.tool.execution.ToolCallingManager;
import org.springframework.ai.tool.execution.ToolExecutionResult;

public List<Message> runToolLoop(
        ChatModel chatModel,
        ToolCallingManager toolCallingManager,
        ToolCallback[] tools,
        String question) {

    var chatOptions = ToolCallingChatOptions.builder()
            .toolCallbacks(tools)
            .build();

    List<Message> history = new ArrayList<>();
    history.add(new UserMessage(question));

    Prompt prompt = new Prompt(history, chatOptions);
    ChatResponse response = chatModel.call(prompt);

    while (response.hasToolCalls()) {
        ToolExecutionResult result =
                toolCallingManager.executeToolCalls(prompt, response);

        // History includes the prior prompt, assistant tool-call request, and tool responses.
        history = new ArrayList<>(result.conversationHistory());

        if (result.returnDirect()) {
            return history;
        }

        prompt = new Prompt(history, chatOptions);
        response = chatModel.call(prompt);
    }

    // Save the final assistant response into the application-managed transcript.
    history.add(response.getResult().getOutput());
    return history;
}
```

This snippet focuses on preserving history within a single turn. The application needs to initialize `ToolCallingManager` and callbacks per its own configuration. To persist across multiple requests, write the new messages to Session Memory or the application's conversation store. When writing manually, append only the new messages after each iteration; do not rewrite the entire history repeatedly or you will create duplicates.

Two key rules to uphold:

1. `result.conversationHistory()` is the complete history already appended with the assistant tool call and tool responses. Use it to build the next prompt.
2. When `result.returnDirect()` is `true`, the tool requested returning its result directly. Do not call the model for another iteration as in the normal flow.

Do not build the next prompt solely from the new question and the latest tool result. Doing so drops prior tool calls, prior results, and system instructions.

## 8. Preserving Integrity of Tool-Call Messages

Providers generally require every assistant message containing tool calls to be followed by matching tool responses. Therefore, when saving and restoring history, ensure:

- Every tool call has a unique ID within the scope of the response.
- Every executed tool call has a result tagged with that exact ID.
- If an assistant message requests multiple tools, keep results for all tool calls before sending the next history to the model.
- Do not strip `ToolResponseMessage` while keeping the assistant tool-call message.
- Do not include a tool response in the prompt without the preceding matching assistant tool call.

Session Memory includes integrity safeguards: the window expands to the start of the turn so it does not slice between a tool call and its result; a read guard strips incomplete tool message pairs from the prompt and logs a warning. If a prior turn ended with an unanswered tool call, the session advisor may synthesize a result `"No result was recorded for this tool call."` on the next turn. This message only states that the log recorded no result; it does not assert the tool failed to run, because side effects may already have occurred before the error happened.

In a self-managed flow, the application must handle mid-flight tool failures itself. Never let an unanswered assistant tool-call request reach the next prompt. Either convert the error into a safe contract-compliant tool result or stop the turn and recover through a well-defined workflow.

## 9. History in Streaming

When using `.stream()`, some models deliver tool-call arguments across multiple deltas. A delta is only part of a tool call, is usually not complete JSON yet, and must not be treated as a finished message.

The application should let Spring AI aggregate chunks into a complete response before checking `hasToolCalls()` and executing tools. Never store individual deltas as standalone `AssistantMessage` entries. In a manual streaming loop, `MessageAggregator` or `ChatClientMessageAggregator` assembles an iteration's chunks before deciding to invoke tools.

If you only need to display progress, you can read partial `ToolCallPart` entries to update the UI. Use only complete tool calls for execution and conversation history.

## 10. Limiting History Size and Token Cost

Storing full history does not mean sending the entire log from beginning to end in every prompt. Model context windows are finite; longer histories increase token usage, latency, and cost.

Common strategies:

| Strategy | How it works | Considerations |
| --- | --- | --- |
| Sliding window | Includes only the most recent turns in the prompt | Cut along turn boundaries, never between a tool call and its result |
| Compaction | Summarizes older turns while keeping the most recent ones | Retains business-critical facts without mutating the raw log |
| Event filtering | Selects groups of events to include in the prompt | Never filter out only one half of a tool call/result pair |
| Token limit | Enforces a token budget instead of counting messages alone | A single large tool response can consume more tokens than many short chat turns |

`MessageWindowChatMemory` defaults to a 20-message window and preserves `SystemMessage`. When evicting history, it drops complete turns. Session Memory supports `EventFilter`, turn-based windows, and compaction. Keep the tool results needed for the model to understand current state, while storing large payloads in business systems and passing only IDs or summaries into the conversation.

## 11. Errors, Retries, and Concurrent Calls

Message history can fall out of sync with true system state if a tool causes a side effect and the application fails before recording the tool response. In that situation, a retry could produce duplicate side effects.

Principles to apply:

- Use idempotency keys for write operations like creating orders, sending notifications, or processing payments.
- Record tool execution state in the business layer; do not infer "never ran" merely because the transcript lacks a result.
- Distinguish validation, authorization, business, and infrastructure errors. Never leak stack traces or secrets into tool responses.
- Cap iteration counts and per-tool calls within a turn to prevent runaway loops.
- When a tool requires confirmation, hold the pending state and resume the exact tool call after a decision; never fabricate a successful tool response.
- Serialize requests for the same session. Two concurrent turns on the same session can interleave messages and corrupt conversation ordering.

Session Memory 2.1 writes to an append-only log and performs version checks on batch writes. Even so, the application must ensure only one turn runs per session at a time. Across multiple instances, apply application-level locking or coordination keyed by session ID.

## 12. Testing History Maintenance

Test both the message sequence and the behavior of the memory/session advisor rather than verifying only the final answer text.

| Scenario | What to verify |
| --- | --- |
| Single tool call | Assistant tool call is followed by a ToolResponseMessage with the same ID |
| Multiple tool iterations | Later iteration history contains all preceding iterations in full |
| Multiple tools in one response | All tool calls have corresponding results |
| Follow-up turn | Session loads the exact history for the current conversation ID |
| User isolation | Different users/tenants cannot read each other's sessions |
| Compaction/window | Never splits between an assistant tool call and its tool response |
| `returnDirect` | Tool result is persisted even without another model round |
| Tool error | Unanswered tool calls never leak into the next prompt |
| Retry | Does not cause duplicate side effects when the previous call's result was unrecorded |
| Concurrent calls | Two requests on the same session are serialized |
| Streaming | Partial tool-call deltas are not persisted or executed as complete messages |

A manual-loop test can assert that history grows after each execution:

```java
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.ToolResponseMessage;

import static org.assertj.core.api.Assertions.assertThat;

assertThat(result.conversationHistory())
        .anyMatch(message -> message instanceof AssistantMessage assistant
                && assistant.hasToolCalls());

assertThat(result.conversationHistory())
        .anyMatch(message -> message instanceof ToolResponseMessage);
```

In an integration test with Session Memory, run a request that triggers a tool call, then invoke the same `sessionId` with a follow-up question referencing the prior result. Verify that the model receives the required tool transcript. Also inspect `sessionService.getActiveMessages(sessionId)` to confirm messages are stored in order.

## 13. Choosing the Right Mechanism

| Need | Approach |
| --- | --- |
| Automatically retain history between tool iterations in one `.call()` | Use `ChatClient` and the default `ToolCallingAdvisor` |
| Persist tool calls/results across multiple user turns in Spring AI 2.1 | Use `SessionAdvisors` with Session Memory |
| Legacy project already using `ChatMemory` | Verify advisor order and repository tool-message support; plan migration to Session Memory |
| Need manual control over each iteration, approvals, or stop conditions | Use `ChatModel` with `ToolCallingManager`, keeping `ToolExecutionResult.conversationHistory()` |
| Need full audit retention, search, and custom retention periods | Use Session Memory or a dedicated business history store per requirements |

The key is keeping the message sequence intact in the right order and preserving the relationship between tool calls and tool responses. `ToolCallingAdvisor` handles internal history for the automatic loop; Session Memory maintains structured history across turns; and when driving `ChatModel` directly, the application must pass `conversationHistory()` as input to the next iteration. Designing these three layers cleanly lets the model continue its work based on prior results without losing context or producing an invalid transcript.

## References

- [Spring AI 2.1 — Tool Calling Loop](https://docs.spring.io/spring-ai/reference/api/tools.html)
- [Spring AI 2.1 — Memory and the Tool Loop](https://docs.spring.io/spring-ai/reference/api/tools.html#_memory_and_the_tool_loop)
- [Spring AI 2.1 — Session Memory](https://docs.spring.io/spring-ai/reference/api/session.html)
- [Spring AI 2.1 — Session ChatClient Integration](https://docs.spring.io/spring-ai/reference/api/session/chat-client.html)
- [Spring AI 2.1 — ChatModel Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools/chatmodel-tool-calling.html)
- [Spring AI 2.1 — Chat Memory and Migration to Session Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html)
