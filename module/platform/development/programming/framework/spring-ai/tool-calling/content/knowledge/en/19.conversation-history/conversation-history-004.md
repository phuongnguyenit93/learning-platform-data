# Avoiding Duplicate History When Multiple Components Manage It

In a Spring AI application, conversation history may be managed by `ChatMemory`, memory advisors, the tool-calling loop, session memory, or the application's own orchestration code. If multiple components read, inject, and persist the same history without clear boundaries, the model can receive a message multiple times, tool calls can be duplicated in the prompt, or the repository can save two identical copies of user/assistant messages.

The core principle is to establish **one owner of history per scope**. Whichever component manages the tool-calling loop transcript, the other components should only handle history belonging to their own scope. When using a memory advisor, do not simultaneously inject the same history manually into the prompt or manually re-append messages that the advisor already saved.

## Distinguishing conversation history, memory, and repository

These terms are often used closely together, but they have distinct responsibilities:

| Component | Responsibility | Decides what the prompt contains? |
| --- | --- | --- |
| Conversation history | Ordered sequence of messages: user, assistant, tool calls, and tool responses | Acts as input data that can be used to build the prompt. |
| `ChatMemory` | Selects and manages the portion of history retained for the conversation | Yes, by retrieving and filtering messages. |
| `ChatMemoryRepository` | Stores and retrieves messages by conversation ID | No; the repository mainly handles persistence. |
| Memory advisor | Reads memory, injects messages into the request, and saves results after calling the model | Yes; the advisor decides when history is loaded and saved. |
| `ToolCallingAdvisor` | Orchestrates model/tool-call rounds and maintains intermediate transcript inside the loop | Yes; by default it keeps the history of iterations. |
| Session memory | Stores events per session and builds a turn-aware history view | Yes; the session advisor injects the appropriate view into each model call. |
| Application orchestration code | May manually load, assemble, and save messages | Yes, if the application actively manages prompts and persistence. |

A repository is not a second memory advisor. A repository can serve as the backend for a `ChatMemory`; what you must avoid is letting an advisor persist messages while also manually calling the memory/repository API to append the exact same messages again.

## Identifying where each message is managed

A tool-calling loop can produce intermediate messages:

1. `UserMessage` containing the initial request.
2. `AssistantMessage` containing tool-call requests from the model.
3. `ToolResponseMessage` containing results from callbacks.
4. Another `AssistantMessage` that may request additional tools.
5. Finally, an `AssistantMessage` containing the complete answer.

When the model calls multiple tools, this sequence can repeat multiple times before the final answer. Components outside the loop typically only see the initial input request and the final result; components inside the loop can see every tool call and tool response.

```mermaid
flowchart TD
    U[UserMessage] --> A1[Assistant tool-call request]
    A1 --> T1[ToolResponseMessage]
    T1 --> A2[Assistant tool-call request]
    A2 --> T2[ToolResponseMessage]
    T2 --> F[Assistant final answer]
    subgraph Loop[Tool calling loop]
      A1
      T1
      A2
      T2
    end
    subgraph Outer[Memory advisor outside loop]
      U
      F
    end
```

If the memory advisor is outside the loop, it does not store intermediate tool transcripts. If the memory advisor is inside the loop, it can store both tool-call requests and tool responses. Both approaches are valid; issues arise when two components try to own the exact same message sequence.

## Spring AI 1.x: tool loop lives inside ChatModel

In Spring AI 1.x, the tool execution loop lives inside `ChatModel` via `ToolCallingManager`. The `ChatClient` advisor chain wraps a single model call that already encompasses the entire tool execution loop. As a result, `MessageChatMemoryAdvisor` only sees the request before the loop begins and the final response after the loop completes.

This is why the default 1.x memory advisor does not persist intermediate tool-call requests and tool responses. If an application uses `MessageChatMemoryAdvisor`, let the advisor handle reading and writing user/assistant history; do not manually re-append those same two messages after `.call()`.

If you need to save the full tool transcript in 1.x, the application must switch to user-controlled tool execution or build custom orchestration to observe each result. In that case, pick a single place to record messages: either the memory advisor or manual orchestration code. Do not enable both for the same conversation.

## Spring AI 2.0: two ways to place memory around ToolCallingAdvisor

Starting in Spring AI 2.0, `ToolCallingAdvisor` manages the tool-calling loop inside the advisor chain. By default, this advisor keeps full history inside the loop: user messages, assistant tool-call requests, tool responses, and subsequent model replies.

`ToolCallingAdvisor.DEFAULT_ORDER` defaults to `Ordered.HIGHEST_PRECEDENCE + 300`. `MessageChatMemoryAdvisor` defaults to `Ordered.HIGHEST_PRECEDENCE + 200`, so memory sits **outside** the tool-calling loop.

| Placement | Memory advisor | ToolCallingAdvisor | How is history managed? |
| --- | --- | --- | --- |
| Outside the loop (default) | Order lower than `+300`, typically `+200` | Keeps internal history | Memory loads once and saves user/final assistant; the tool advisor retains intermediate messages. |
| Inside the loop | Order higher than `+300`, e.g., `+400` | Internal history disabled | Memory advisor manages history at each iteration, including tool calls and tool responses. |

Do not simultaneously enable `ToolCallingAdvisor`'s internal history and place a memory advisor inside the loop. When both are active, both components inject the transcript into subsequent model turns, which can create duplicate messages or bloat the prompt.

## Approach 1: keep memory outside the loop

This is the simplest and safest option for most applications. The memory advisor loads history once before the tool loop starts and saves the user message and final assistant response once the loop ends. `ToolCallingAdvisor` handles intermediate transcripts within the current request.

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class ChatClientConfiguration {

    @Bean
    ChatClient chatClient(ChatModel chatModel, ChatMemory chatMemory) {
        var memoryAdvisor = MessageChatMemoryAdvisor.builder(chatMemory)
                // Default +200: outside ToolCallingAdvisor (+300).
                .build();

        return ChatClient.builder(chatModel)
                .defaultAdvisors(memoryAdvisor)
                .build();
    }
}
```

Each request must pass the conversation ID so memory knows which history to read and write:

```java
import org.springframework.ai.chat.memory.ChatMemory;

String answer = chatClient.prompt()
        .user("Check the status of order ORD-1001.")
        .tools(orderTools)
        .advisors(a -> a.param(ChatMemory.CONVERSATION_ID, conversationId))
        .call()
        .content();
```

In this configuration:

- The memory advisor loads saved history before starting the tool-calling loop.
- `ToolCallingAdvisor` keeps tool-call requests and tool responses internal to the loop.
- When the loop completes, the memory advisor saves the user message and final assistant response.
- The repository does not need to store intermediate tool messages.

Do not also call `chatMemory.add(conversationId, ...)` in your controller/service for the same user message and final assistant message. If you do, the next call may load two identical copies.

## Approach 2: move memory inside the loop

Only choose this approach when the application genuinely needs to persist full tool transcripts so later requests can review which tools were called and their step-by-step results. Place the memory advisor after `ToolCallingAdvisor`—meaning an order higher than `+300`, such as `+400`.

When memory is inside the loop, `ToolCallingAdvisor`'s internal conversation history must be disabled so that only the memory advisor manages history between iterations.

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.client.advisor.ToolCallingAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.core.Ordered;

var toolCallingAdvisor = ToolCallingAdvisor.builder()
        .advisorOrder(Ordered.HIGHEST_PRECEDENCE + 300)
        .disableInternalConversationHistory()
        .build();

var memoryAdvisor = MessageChatMemoryAdvisor.builder(chatMemory)
        .order(Ordered.HIGHEST_PRECEDENCE + 400)
        .build();

ChatClient chatClient = ChatClient.builder(chatModel)
        .defaultAdvisors(toolCallingAdvisor, memoryAdvisor)
        .build();
```

Requests must still pass the proper conversation ID:

```java
String answer = chatClient.prompt()
        .user("Find delayed orders and check inventory.")
        .tools(orderTools, inventoryTools)
        .advisors(a -> a.param(ChatMemory.CONVERSATION_ID, conversationId))
        .call()
        .content();
```

When the memory advisor runs inside the loop:

- It is invoked on every model iteration.
- Tool-call requests and tool responses can be stored in memory.
- Subsequent turns read the updated transcript from memory.
- `ToolCallingAdvisor` passes only the system message and the latest tool response down the advisor chain; the memory advisor loads prior history from the repository. Thus, no duplicate internal history is sent along.

### When must you call disableInternalConversationHistory()?

If you construct `ToolCallingAdvisor` manually as shown above, call `.disableInternalConversationHistory()` explicitly. If you let `ChatClient` auto-register `ToolCallingAdvisor`, `DefaultChatClient` detects a `MemoryAdvisor` inside the loop and disables internal history automatically.

A custom memory advisor that does not extend `BaseChatMemoryAdvisor` must implement the `MemoryAdvisor` marker interface for `DefaultChatClient` to recognize it properly. If a custom advisor only implements `CallAdvisor` without declaring the marker, auto-registration may not know that the advisor manages history; in that case, configure `ToolCallingAdvisor` manually and disable internal history.

Do not register a second `ToolCallingAdvisor` if `ChatClient` already auto-registers one. `ToolCallingAdvisor` owns the tool-calling loop; the chain should only have one `ToolAdvisor`.

## Repository must support tool messages if memory is inside the loop

Not every `ChatMemoryRepository` can persist the full set of tool-calling messages. The repository must serialize and restore:

- `AssistantMessage` containing tool-call content.
- `ToolResponseMessage` containing callback results.
- Message ordering between assistant tool calls and tool responses.

If a repository only supports plain user/assistant text, moving memory inside the loop can lose tool transcripts or fail to rebuild a valid prompt. Spring AI 2.0.2 documentation cites `InMemoryChatMemoryRepository` as an example repository capable of persisting tool-call messages. Other implementations may also support it, so verify serialization and restoration of `AssistantMessage` with tool calls alongside `ToolResponseMessage` before moving memory inside the loop.

With memory outside the loop, this limitation does not apply because the repository only receives the user message and final assistant response. This is a major reason to keep the default configuration unless persisting tool transcripts is required.

## Avoid writing the same message from both memory advisor and application code

A common source of duplication is a controller/service that both calls a `ChatClient` configured with a memory advisor and manually adds messages to `ChatMemory`:

```java
import org.springframework.ai.chat.memory.ChatMemory;

// Do not do both for the same conversation:
String answer = chatClient.prompt()
        .user(userText)
        .advisors(a -> a.param(ChatMemory.CONVERSATION_ID, conversationId))
        .call()
        .content();

// MessageChatMemoryAdvisor already manages user/final assistant messages.
chatMemory.add(conversationId, List.of(
        new UserMessage(userText),
        new AssistantMessage(answer)));
```

The snippet above re-appends two messages that the advisor already managed. Choose one of the two models:

**Advisor-managed memory:** the application passes only the conversation ID and the new turn's content; the advisor loads and saves automatically.

**Application-managed memory:** do not register a memory advisor for that request; the application loads history, builds the prompt, and appends results exactly once after completion.

Never mix both models within the same request.

## Avoid passing history manually alongside a memory advisor

Another case occurs when application code fetches history from the repository and passes it via `.messages(...)`, while the memory advisor also loads the same conversation ID:

```java
import org.springframework.ai.chat.memory.ChatMemory;

// Avoid re-passing history already loaded automatically by the memory advisor.
chatClient.prompt()
        .messages(chatMemory.get(conversationId))
        .user(userText)
        .advisors(a -> a.param(ChatMemory.CONVERSATION_ID, conversationId))
        .call();
```

When both sources inject history, the prompt can contain old messages twice. When using a memory advisor, pass only the new message for the current turn. When building the entire prompt manually from history, omit the memory advisor from that request.

Similarly, do not add a memory advisor to `defaultAdvisors(...)` and then add the same advisor again via `.advisors(...)` on individual requests. Check both `ChatClient`'s default advisors and request-level advisors.

## Use only one memory advisor for the same history

`MessageChatMemoryAdvisor` and `PromptChatMemoryAdvisor` inject data into the prompt differently, yet if both read and write the same conversation ID and the same message set, they can duplicate content or persist twice. `VectorStoreChatMemoryAdvisor` may also re-inject content already supplied by another memory advisor.

Before combining multiple advisors, clearly define their roles:

- One advisor manages message-based conversation history.
- Another advisor only retrieves relevant knowledge (RAG) or semantic memory without re-appending the entire transcript.
- If multiple memory sources are genuinely needed, define separate scopes and data sources—for example, one source for conversational turns and another for long-term knowledge.

Do not use two advisors as two copies of the same conversation log. If one advisor is read-only and does not write, verify that explicitly in its implementation and test how many times messages appear in the prompt.

## Spring AI 2.1: prefer Session Memory

Starting in Spring AI 2.1.0, `ChatMemory`, its corresponding repositories, and `MessageChatMemoryAdvisor` were deprecated in favor of Session Memory. Session Memory stores conversations as an append-only event log and constructs a turn-based view to feed into the prompt. This fits tool calling better because tool requests, tool results, and the final answer can all be stored as part of the same turn.

`SessionAdvisors` coordinates two advisors with distinct responsibilities:

| Advisor | Placement | Responsibility |
| --- | --- | --- |
| `SessionTurnAdvisor` | Outside the tool loop, default order `HIGHEST_PRECEDENCE + 200` | Manages a `ChatClient` call as a single turn, handling turn completion and compaction. |
| `ToolCallingAdvisor` | Loop boundary, default order `HIGHEST_PRECEDENCE + 300` | Executes tool calls and orchestrates model iterations. |
| `SessionMemoryAdvisor` | Inside the tool loop, default order `HIGHEST_PRECEDENCE + 1000` | Reads the session view and saves messages for each model round, including tool requests and tool results. |

The two session advisors are not duplicates writing the same message set. `SessionMemoryAdvisor` manages messages per round; `SessionTurnAdvisor` manages call boundaries and compaction, including results from loops that terminate without another model round such as `returnDirect`.

### Registering SessionAdvisors once

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.session.SessionService;
import org.springframework.ai.session.advisor.SessionAdvisors;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class SessionChatClientConfiguration {

    @Bean
    ChatClient chatClient(ChatModel chatModel, SessionService sessionService) {
        return ChatClient.builder(chatModel)
                .defaultAdvisors(SessionAdvisors.builder(sessionService).build())
                .build();
    }
}
```

Each request passes the session ID:

```java
String answer = chatClient.prompt()
        .user("Look up order ORD-1001 and check delivery status.")
        .tools(orderTools, deliveryTools)
        .advisors(SessionAdvisors.session(sessionId))
        .call()
        .content();
```

With this setup, do not add `MessageChatMemoryAdvisor` for the same session, do not manually call `sessionService.appendMessage(...)` to re-record messages already saved by `SessionMemoryAdvisor`, and do not manually pass the entire session history via `.messages(...)`. `SessionAdvisors` is already the single integration point between sessions and `ChatClient`.

`SessionMemoryAdvisor` is a memory advisor inside the loop; `ChatClient` recognizes it and disables `ToolCallingAdvisor`'s internal history so the session becomes the single owner of history. If constructing individual session advisors manually, preserve their proper marker interfaces and order values.

### Session IDs must be consistent

A session ID is the key identifying a conversation. If the memory advisor uses `conversation-A` while manual code appends to `conversation-B`, history splits in two. If unrelated users share one ID, data can leak across conversations.

- Generate or verify the session ID in the application layer.
- Pass the same ID on every request belonging to the same conversation.
- Do not use a single global default ID for all users.
- Do not switch IDs between advisors within the same request.
- Check session access permissions before loading or writing history.

Session Memory requires a session ID on every request; omitting the ID fails rather than falling back to a shared session. This protects data boundaries between conversations.

## Do not use ToolContext as a store for conversation history

`ToolContext` is meant for internal application-provided data during tool execution, such as `tenantId`, `userId`, or `requestId`. It is not a memory store and should not hold the entire conversation history.

In recent versions, the mechanism that automatically injected tool-call history into `ToolContext` was removed. History belongs to the advisor/session layer. Tools should receive business inputs plus the execution context they need, without managing the conversation transcript themselves.

If a callback needs to know the result of an earlier step, pass the necessary data explicitly via valid arguments or application-created context, or let the model read history via advisors. Do not copy the entire transcript into `ToolContext` while also supplying that transcript through a memory advisor.

## How to manage history manually without a memory advisor

An application can manage transcripts manually, provided it owns the entire workflow:

1. Load history for the right conversation ID.
2. Append the user's new message exactly once.
3. Pass the history into the prompt.
4. Collect tool-call requests and tool responses if the application drives the tool-calling loop manually.
5. Append the final assistant response exactly once.
6. Persist the transcript in the proper order and along turn boundaries.

Do not register a memory advisor for the same request if your code already performs these steps. If you use `ChatClient` to run the tool loop automatically without a memory advisor, clarify where final messages are fetched and saved; if you need to persist individual tool messages, use an orchestration loop that can observe each iteration.

## Testing to detect duplicated history

Do not check only the final answer. Inspect the exact messages actually sent to the model and how many times the repository receives write calls.

| Scenario | What to verify |
| --- | --- |
| Memory outside loop | History is read once; repository saves user message and final assistant message only once. |
| Memory inside loop | Advisor runs every iteration; `ToolCallingAdvisor` internal history is disabled; each tool call/result appears exactly once. |
| Memory advisor + manual `chatMemory.add()` | Test must detect that user/final assistant messages were written twice. |
| Memory advisor + `.messages(history)` | Test must detect that the prompt contains old messages twice. |
| Two memory advisors with the same conversation ID | Verify they do not both append a message or duplicate content in the prompt. |
| Same instance registered as both default advisor and request advisor | Verify the advisor is not executed twice. |
| `SessionAdvisors` | `SessionMemoryAdvisor` saves each round; `SessionTurnAdvisor` handles turns; no duplicate manual appends. |
| Multi-round tool calls | Tool requests and tool responses maintain proper order without drops or duplicates. |
| `returnDirect` | Verify tool results are persisted properly per memory type and version. |
| Two different session IDs | No message from one session appears in the other session's prompt. |

You can use spies or mocks for `ChatMemory`, `ChatMemoryRepository`, `SessionService`, and the model to count calls to `get`, `add`, and `appendMessage` and inspect message lists on every model call.

Example verifying that a user message is written only once:

```java
verify(chatMemory, times(1)).add(
        eq(conversationId),
        argThat(messages -> messages.stream()
                .filter(UserMessage.class::isInstance)
                .count() == 1));
```

With memory inside the loop, check that the second iteration's prompt contains exactly one copy of the first iteration's tool-call request and tool response. With memory outside the loop, verify that the repository does not receive intermediate tool transcripts while `ToolCallingAdvisor` still sends them to the model within the same request.

## Common issues

| Symptom | Possible cause | Fix |
| --- | --- | --- |
| Model sees the old question twice | Using a memory advisor while also passing full history via `.messages(...)` | Use only a single source to load history. |
| User/final assistant messages appear twice in repository | Memory advisor and controller both call write APIs | Let either the advisor or manual code own persistence. |
| Tool responses repeat across iterations | Memory is inside the loop while `ToolCallingAdvisor` still keeps internal history | Disable internal conversation history or rely on auto-registration detecting `MemoryAdvisor`. |
| Tool transcript is not persisted | Memory advisor sits outside the loop | Move memory inside the loop if the repository supports tool messages. |
| Repository fails when saving tool responses | Repository does not support tool-call `AssistantMessage` or `ToolResponseMessage` | Use a fully compatible repository or keep memory outside the loop. |
| Single request runs two tool-calling loops | Manually added `ToolCallingAdvisor` while auto-registration is also active | Let only one `ToolAdvisor` own the loop. |
| Session has duplicate messages | Using `SessionAdvisors` while also manually appending the same events/messages | Let session advisors manage messages unless appending separate custom events outside their scope. |
| Two users' histories get mixed | Shared conversation/session ID | Generate separate IDs and enforce access checks. |
| Tool tries to read history from `ToolContext` | Confusing execution context with memory | Read history in the advisor/session layer; pass only required application context to tools. |

## Process for choosing a single history owner

1. Identify the Spring AI version and where its tool-calling loop resides.
2. Choose memory outside the loop if you only need to save user messages and final answers.
3. Move memory inside the loop only when persisting tool transcripts is needed and the repository supports those message types.
4. If memory is inside the loop, disable `ToolCallingAdvisor`'s internal history when constructing it manually; with auto-registration, ensure the memory advisor is recognized via the `MemoryAdvisor` marker.
5. Never use a memory advisor while also manually loading/appending the same conversation history.
6. Use one consistent conversation/session ID across all components.
7. On Spring AI 2.1+, prefer `SessionAdvisors` over the deprecated `ChatMemory` API.
8. Test read/write counts, message occurrences in prompts, and isolation between sessions.

Avoiding duplicated history is not about arbitrarily deleting messages. It is about clearly assigning who is responsible for loading history, keeping the transcript inside the tool-calling loop, and saving final results. When each scope has a single owner, the model receives messages in the right order, the repository stores no duplicates, and tool calls can continue across multiple iterations without bloating the conversation.

## References

- [Spring AI 2.0 Reference — Tool Calling and Conversation History](https://docs.spring.io/spring-ai/reference/2.0/api/tools.html)
- [Spring AI 2.0 Reference — Chat Memory](https://docs.spring.io/spring-ai/reference/2.0/api/chat-memory.html)
- [Spring AI 2.0 Upgrade Notes — Memory Advisor Order](https://docs.spring.io/spring-ai/reference/2.0/upgrade-notes.html)
- [Spring AI 2.1 Reference — Session Memory](https://docs.spring.io/spring-ai/reference/api/session.html)
- [Spring AI 2.1 Reference — Session ChatClient Integration](https://docs.spring.io/spring-ai/reference/api/session/chat-client.html)
- [Spring AI 2.1 Reference — Advisors API](https://docs.spring.io/spring-ai/reference/api/advisors.html)
