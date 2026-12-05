# Tool Message Persistence Capabilities of Each Repository

A conversation turn involving tool calling does not consist solely of the user's question and the model's answer. The history also contains an `AssistantMessage` holding tool-call requests and a `ToolResponseMessage` holding execution results. If a memory advisor persists the full tool-calling turn, the repository must serialize and restore both message types while preserving their order and linking IDs.

Not every Spring AI `ChatMemoryRepository` provides full support. In Spring AI 2.1.0, `InMemoryChatMemoryRepository`, `RedisChatMemoryRepository`, and `Neo4jChatMemoryRepository` support the message set with tool calls; `JdbcChatMemoryRepository`, `CassandraChatMemoryRepository`, and `MongoChatMemoryRepository` silently discard assistant messages containing tool calls as well as `ToolResponseMessage` instances on save. If a memory advisor sits inside the tool loop, choosing the wrong repository can silently lose half of the history without throwing an obvious error.

Spring AI 2.1.0 marked `ChatMemory`, `ChatMemoryRepository`, and `MessageChatMemoryAdvisor` as deprecated in favor of Session Memory. Session Memory stores conversation events as an event log, and the JDBC session repository fully supports all message types, including tool calls and tool results. This is the recommended direction for new applications that need durable persistence of tool-calling history.

After this lesson, you will be able to:

- Identify the messages that make up a tool-calling turn.
- Distinguish repositories that persist full tool messages from repositories that filter them out.
- Understand why `MessageChatMemoryAdvisor` placement inside or outside the tool loop determines whether the repository needs to support tool messages.
- Verify repository round-trip capabilities using `saveAll` and `findByConversationId`.
- Choose Session Memory and the JDBC session repository in Spring AI 2.1.0.
- Avoid separating a tool call from its tool response when limiting the conversation window.

## 1. Which messages make up a tool-calling turn?

When a model decides to call a tool, it produces an `AssistantMessage` containing a list of tool calls. The application executes each callback and records the results as a `ToolResponseMessage`. The model receives this updated history and can either answer or request another tool.

Example of the model calling `lookup_order`:

```mermaid
sequenceDiagram
    participant U as User
    participant M as Model
    participant A as Application / ToolCallingAdvisor
    participant T as ToolCallback
    participant R as Memory Repository

    U->>A: Look up order ORD-42
    A->>M: UserMessage + tool definitions
    M-->>A: AssistantMessage with tool call call-1
    A->>T: lookup_order(ORD-42)
    T-->>A: Order result
    A->>R: Save AssistantMessage(tool call)
    A->>R: Save ToolResponseMessage(call-1)
    A->>M: History including user, tool call, and tool response
    M-->>A: Final AssistantMessage reply
    A->>R: Save final reply
    A-->>U: Order is in transit
```

A complete turn can contain:

| Order | Message | Important content |
| ---: | --- | --- |
| 1 | `UserMessage` | The user's question or request. |
| 2 | `AssistantMessage` | Tool call ID, tool name, arguments; multiple tool calls may appear in one message. |
| 3 | `ToolResponseMessage` | Results corresponding to each tool call, typically carrying the same ID and tool name. |
| 4 | `AssistantMessage` | The reply after the model reads the tool results. |

If the model continues calling tools, additional pairs of assistant tool calls and tool responses appear before the final answer. Consequently, a repository that only persists user and assistant text is insufficient to reconstruct a complete tool-calling turn.

## 2. Why must both tool calls and tool responses be preserved?

An `AssistantMessage` containing tool calls records what the model requested. Each tool call has an ID, name, and arguments. `ToolResponseMessage` records the execution results and must match the corresponding tool calls.

Example of what an assistant message might contain:

```json
{
  "role": "assistant",
  "tool_calls": [
    {
      "id": "call-1",
      "name": "lookup_order",
      "arguments": "{\"orderId\":\"ORD-42\"}"
    }
  ]
}
```

The corresponding result message:

```json
{
  "role": "tool",
  "tool_call_id": "call-1",
  "name": "lookup_order",
  "content": "{\"status\":\"SHIPPED\",\"trackingCode\":\"VN123\"}"
}
```

If a repository saves the tool response while dropping the assistant tool call, or saves the tool call while dropping the tool response, the history can become invalid when sent back to the model provider. The model also loses track of which tool was called, with which arguments, and which result was received.

In Spring AI, `AssistantMessage.ToolCall` carries `id`, `type`, `name`, and `arguments`. `ToolResponseMessage.ToolResponse` carries `id`, `name`, and `responseData`. In Spring AI 2.1's message parts API, tool calls and tool results are also represented as `ToolCallPart` and `ToolResultPart` in an ordered list of parts. Repositories must preserve these structures rather than merely recording `getText()`.

## 3. Support matrix of each ChatMemoryRepository

According to Spring AI 2.1.0 documentation, the tool-message persistence capabilities of built-in repositories are as follows:

| Repository | Persists assistant tool calls | Persists `ToolResponseMessage` | Notes |
| --- | --- | --- | --- |
| `InMemoryChatMemoryRepository` | Yes | Yes | Full support; data lives in process memory and is lost when the application restarts. |
| `RedisChatMemoryRepository` | Yes | Yes | Stores messages as JSON on Redis Stack; supports TTL and advanced queries; deprecated as of 2.1.0. |
| `Neo4jChatMemoryRepository` | Yes | Yes | Stores tool calls and tool responses as dedicated nodes/relationships in the graph; deprecated alongside the ChatMemory API as of 2.1.0. |
| `JdbcChatMemoryRepository` | No | No | Messages containing tool calls and `ToolResponseMessage` instances are silently filtered out on save. |
| `CassandraChatMemoryRepository` | No | No | Messages containing tool calls and `ToolResponseMessage` instances are silently filtered out on save. |
| `MongoChatMemoryRepository` | No | No | Messages containing tool calls and `ToolResponseMessage` instances are silently filtered out on save. |
| `CosmosDBChatMemoryRepository` | Unconfirmed | Unconfirmed | External module maintained by the Azure Cosmos DB team; must be verified for the exact module version. |

“Not supported” here does not mean the repository cannot persist any conversations at all. Those repositories still persist ordinary messages. The limitation applies specifically to messages representing tool invocation requests and tool results.

Additional note: the entire `ChatMemory` API and the repositories listed above are deprecated as of Spring AI 2.1.0 and scheduled for removal in 3.0.0. Redis and Neo4j still support tool messages in the current version, but you should factor in a migration plan to Session Memory when choosing a long-term architecture.

## 4. InMemoryChatMemoryRepository

`InMemoryChatMemoryRepository` uses a `ConcurrentHashMap` to store messages by conversation ID. It is a simple repository for experiments, demos, or applications that do not need to retain conversations after the process stops.

This repository fully supports tool-call message sets, making it suitable when placing `MessageChatMemoryAdvisor` inside the tool loop.

```java
ChatMemoryRepository repository = new InMemoryChatMemoryRepository();

ChatMemory chatMemory = MessageWindowChatMemory.builder()
        .chatMemoryRepository(repository)
        .maxMessages(30)
        .build();
```

Its main limitation is that data exists only inside a single application instance. If running multiple instances, each instance has its own memory space; a subsequent request may not find history saved on another instance. Use this repository to test flows and round-trip behavior, not as a durable production conversation store.

## 5. RedisChatMemoryRepository

`RedisChatMemoryRepository` stores messages as JSON documents using Redis Stack, RedisJSON, and the Redis Query Engine. The repository fully supports tool-call messages, orders messages chronologically, and supports configurable TTLs. `AdvancedRedisChatMemoryRepository` also supports searching by content, message type, time range, and metadata.

```java
RedisChatMemoryRepository repository = RedisChatMemoryRepository.builder()
        .jedisClient(redisClient)
        .indexName("chat-memory-index")
        .keyPrefix("chat-memory:")
        .timeToLive(Duration.ofDays(7))
        .build();

ChatMemory chatMemory = MessageWindowChatMemory.builder()
        .chatMemoryRepository(repository)
        .maxMessages(40)
        .build();
```

Redis is well-suited for fast reads, TTLs, and advanced queries, though it requires Redis Stack with Redis Query Engine and RedisJSON. In Spring AI 2.1.0, `RedisChatMemoryRepository` and its auto-configuration are deprecated and will be removed in 3.0.0; Session Memory does not yet provide a Redis session store in this release. If you choose Redis for tool messages, plan ahead for migration or implementing a custom `SessionRepository` using the new SPI.

## 6. Neo4jChatMemoryRepository

`Neo4jChatMemoryRepository` stores messages as nodes and relationships in Neo4j. A useful feature for tool calling is that the repository defines dedicated labels for tool calls and tool responses alongside message and metadata nodes:

| Default label | Purpose |
| --- | --- |
| `Session` | Node representing the conversation. |
| `Message` | Node holding the message. |
| `ToolCall` | Node storing tool-call requests inside an assistant message. |
| `ToolResponse` | Node storing tool results. |
| `Metadata` | Node holding message metadata. |
| `Media` | Node storing media associated with a message. |

The repository returns messages ordered by ascending message index. It supports tool-call messages, so it can be used with a memory advisor inside the tool loop. However, the `ChatMemory` API and the Neo4j repository were deprecated starting in 2.1.0 in favor of Session Memory. If a new application needs graph storage, consider implementing an appropriate `SessionRepository` rather than building on an API slated for removal.

## 7. JDBC, Cassandra, and MongoDB: tool messages are silently filtered

These three repositories can still store ordinary text conversations, but they cannot persist tool-call requests and tool responses in the built-in `ChatMemory` API.

| Repository | How ordinary messages are stored | Behavior with tool messages |
| --- | --- | --- |
| `JdbcChatMemoryRepository` | Relational table with `sequence_id` for ordering and `timestamp` for creation time. | Drops `AssistantMessage` with tool calls and `ToolResponseMessage` on save. |
| `CassandraChatMemoryRepository` | Time-series table supporting TTL and timestamp ordering. | Drops `AssistantMessage` with tool calls and `ToolResponseMessage` on save. |
| `MongoChatMemoryRepository` | Document collection ordered by timestamp, with optional TTL index configuration. | Drops `AssistantMessage` with tool calls and `ToolResponseMessage` on save. |

The danger is that the filtering happens silently. The save operation does not necessarily throw an exception to warn that the transcript was truncated. On read, the application only sees the remaining user messages and assistant text; the tool-invocation steps have vanished.

For example, suppose a turn originally had:

```text
UserMessage: Look up order ORD-42
AssistantMessage: call lookup_order(call-1, ORD-42)
ToolResponseMessage: call-1 -> SHIPPED
AssistantMessage: Order is in transit
```

After saving with a repository that does not support tool messages, the history may only contain:

```text
UserMessage: Look up order ORD-42
AssistantMessage: Order is in transit
```

The user can still read the final answer, but the system cannot reconstruct how that answer was produced. When the model needs to continue based on earlier tool calls, this history also lacks sufficient facts.

## 8. Whether the repository must support tool messages depends on memory advisor placement

Not every request using tool calling requires `ChatMemoryRepository` to persist tool messages. In Spring AI 2.1.0, `MessageChatMemoryAdvisor` sits outside `ToolCallingAdvisor` by default:

- `MessageChatMemoryAdvisor` has order `HIGHEST_PRECEDENCE + 200`.
- `ToolCallingAdvisor` has default order `HIGHEST_PRECEDENCE + 300`.
- The memory advisor loads history once before the tool loop and persists only the final user message and final assistant response after the loop completes.
- It never sees assistant tool calls or `ToolResponseMessage` instances from inner iterations.

Because of this, the safe default works with every `ChatMemoryRepository`, including JDBC, Cassandra, and MongoDB. Inside the tool loop, `ToolCallingAdvisor` retains the complete history for subsequent model calls itself.

```mermaid
flowchart TD
    A[ChatClient request] --> B[MessageChatMemoryAdvisor outside loop]
    B --> C[Load prior history + user message]
    C --> D[ToolCallingAdvisor]
    D --> E[Model call]
    E --> F{Tool call present?}
    F -->|Yes| G[Execute tool and add ToolResponseMessage]
    G --> E
    F -->|No| H[Assistant final response]
    H --> I[Memory advisor saves user + final assistant]
```

This is why an application can use `JdbcChatMemoryRepository` with tool calling and still work normally under the default configuration. The repository only needs to save the final conversation slice sent to it by the advisor.

## 9. When is the repository required to persist tool messages?

If you place `MessageChatMemoryAdvisor` inside the tool loop, the advisor executes on every iteration. It saves assistant tool calls and tool responses so the next model turn can read the full transcript.

Example placing the memory advisor at order `+400`, inside `ToolCallingAdvisor`:

```java
ChatMemoryAdvisor memoryAdvisor = MessageChatMemoryAdvisor.builder(chatMemory)
        .advisorOrder(Ordered.HIGHEST_PRECEDENCE + 400)
        .build();

ChatClient chatClient = ChatClient.builder(chatModel)
        .defaultAdvisors(memoryAdvisor)
        .build();
```

In that setup, the repository must fully support messages with tool calls. Using the built-in JDBC, Cassandra, or MongoDB `ChatMemoryRepository` will lose the tool transcript because those messages are silently filtered out.

When a memory advisor sits inside the loop, `ToolCallingAdvisor` must not simultaneously maintain and append its own separate history. `DefaultChatClient` detects a `MemoryAdvisor` inside the loop and disables internal conversation history automatically. If constructing `ToolCallingAdvisor` manually with its builder, call `.disableInternalConversationHistory()` to avoid two components managing history at the same time.

Do not change the advisor order just to “save more messages.” Only place memory inside the loop when the application genuinely needs to persist every iteration, and make sure to choose a repository that supports tool messages.

## 10. ChatMemoryRepository only stores; MessageWindowChatMemory decides how much to keep

`ChatMemoryRepository` is responsible for saving and reading lists of `Message` objects. The `ChatMemory` layer, such as `MessageWindowChatMemory`, decides which messages are kept or evicted.

`MessageWindowChatMemory` keeps a default window of 20 messages. When the limit is exceeded, it evicts along turn boundaries: a turn begins at a `UserMessage` and includes all assistant replies, tool calls, and tool responses up until the next `UserMessage`. This avoids keeping a tool call without its matching result or a result without its preceding tool call.

`maxMessages` is an upper bound, not always an exact message count. If a tool-calling turn is longer than the window, preserving turn boundaries may cause multiple older messages to be evicted at once. Set the window large enough to hold at least one representative turn of your application.

## 11. Testing the repository with a round-trip test

Do not merely verify that `saveAll(...)` does not throw an exception. Persist a message sequence containing tool calls, read it back with `findByConversationId(...)`, and verify:

- Message count and ordering are unchanged.
- The assistant message still contains its tool calls.
- IDs, tool names, and arguments are preserved.
- The tool response still contains the matching ID, tool name, and response data.
- Metadata and other message parts are not lost.

Example test using `ChatMemoryRepository`:

```java
@Test
void preservesToolCallAndToolResponseMessages() {
    String conversationId = "conversation-42";

    AssistantMessage.ToolCall toolCall = new AssistantMessage.ToolCall(
            "call-1",
            "function",
            "lookup_order",
            """{"orderId":"ORD-42"}""");

    ToolResponseMessage.ToolResponse toolResponse =
            new ToolResponseMessage.ToolResponse(
                    "call-1",
                    "lookup_order",
                    """{"status":"SHIPPED"}""");

    List<Message> messages = List.of(
            new UserMessage("Look up order ORD-42"),
            AssistantMessage.builder()
                    .toolCalls(List.of(toolCall))
                    .build(),
            ToolResponseMessage.builder()
                    .responses(List.of(toolResponse))
                    .build(),
            new AssistantMessage("Order is in transit."));

    repository.saveAll(conversationId, messages);

    List<Message> restored = repository.findByConversationId(conversationId);

    assertThat(restored).hasSize(4);
    assertThat(restored.get(0)).isInstanceOf(UserMessage.class);
    assertThat(restored.get(1)).isInstanceOf(AssistantMessage.class);
    assertThat(((AssistantMessage) restored.get(1)).getToolCalls())
            .containsExactly(toolCall);
    assertThat(restored.get(2)).isInstanceOf(ToolResponseMessage.class);
    assertThat(((ToolResponseMessage) restored.get(2)).getResponses())
            .containsExactly(toolResponse);
    assertThat(restored.get(3).getText()).isEqualTo("Order is in transit.");
}
```

Imports and `repository` initialization are omitted. Run this test against each repository implementation the application intends to use. With the built-in JDBC, Cassandra, or MongoDB `ChatMemoryRepository`, the size assertion and both tool-message assertions will fail because those messages are filtered out. Do not remove the assertions to make the test pass; choose a repository that matches how the advisor is placed.

## 12. Considerations when implementing ChatMemoryRepository yourself

The `ChatMemoryRepository` interface provides `saveAll(conversationId, messages)`, `findByConversationId(conversationId)`, `findConversationIds()`, and `deleteByConversationId(conversationId)`. `saveAll` replaces the entire message list for the given conversation ID; do not interpret it as appending a single new message.

If writing a custom repository, ensure that you:

1. Serialize every `Message` type the application uses, not just `UserMessage` and assistant text.
2. Preserve `AssistantMessage` instances with tool calls, including ID, name, type, arguments, and order.
3. Preserve `ToolResponseMessage` instances, including linking ID, tool name, response data, and error/result parts if present.
4. Preserve message order and the order of parts within each message.
5. Retain metadata and provider-specific payloads required to replay messages with the model provider.
6. Return messages in oldest-to-newest order for building prompts.
7. Partition data by a trustworthy conversation ID unique to the proper user and conversation.
8. Test round-trip persistence for single tool calls, multiple tool calls in one assistant message, and multiple tool-calling rounds.

In Spring AI 2.1, `AssistantMessage` and `UserMessage` carry ordered `MessagePart` elements. For messages with tool calls or tool results, persisting only text drops crucial parts. When writing custom serialization, use polymorphism appropriate for message parts or an equivalent format that restores accurately.

## 13. Session Memory: the new choice in Spring AI 2.1.0

Starting in Spring AI 2.1.0, Session Memory replaces the legacy `ChatMemory` approach. Rather than storing a flat message list per conversation ID, Session Memory stores an append-only event log with IDs and timestamps. It builds prompts from a view of the log and supports compaction along turn boundaries.

`JdbcSessionRepository` stores messages as ordered Spring AI `MessagePart` elements along with metadata. The documentation confirms that tool calls, tool results, media, and provider-signed reasoning are preserved across round-trips. This is a crucial difference from `JdbcChatMemoryRepository`, which does not support tool-call messages.

To use Session Memory with JDBC, add the starter:

```xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-model-session-jdbc</artifactId>
</dependency>
```

This starter configures `JdbcSessionRepository` and `SessionService` when the application has a `DataSource`. Built-in supported databases include PostgreSQL, MySQL, MariaDB, Microsoft SQL Server, and H2.

## 14. Using SessionAdvisors to persist both the tool loop and direct-return results

In Session Memory, `SessionAdvisors` combines two advisors with distinct responsibilities:

| Advisor | Placement | Responsibility |
| --- | --- | --- |
| `SessionMemoryAdvisor` | Inside the tool loop, runs on every model call | Reads history, saves user/tool messages, assistant tool calls, and model replies. |
| `SessionTurnAdvisor` | Outside the tool loop, runs on every `ChatClient` call | Manages turn boundaries, saves results when the loop ends without another model round (e.g., `returnDirect`), runs compaction. |

If you register only `SessionMemoryAdvisor`, normal tool-loop history is saved, but results from a `returnDirect` tool are not recorded at the end of the turn. If you register only `SessionTurnAdvisor`, it does not save conversational messages. Therefore, use `SessionAdvisors` to configure both in typical applications.

```java
@Bean
ChatClient chatClient(ChatModel chatModel, SessionService sessionService) {
    return ChatClient.builder(chatModel)
            .defaultAdvisors(SessionAdvisors.builder(sessionService)
                    .compaction(
                            new TurnCountTrigger(20),
                            WindowCompactionStrategy.builder().lastTurns(10).build())
                    .build())
            .build();
}
```

Each request must supply a session ID:

```java
String answer = chatClient.prompt()
        .user("Look up order ORD-42 and report delivery status")
        .advisors(SessionAdvisors.session(sessionId))
        .call()
        .content();
```

Session IDs must be generated and verified server-side, tied to the right user and conversation. Never share a single session ID across all users, as all of their histories would mix into the same session.

Session Memory retains tool calls and tool results in the event log. `EventFilter` controls which events enter the prompt; `MessageFilter` controls which messages are persisted. Tool calls and tool results are persisted regardless of `MessageFilter`, because persisting only half of a pair creates prompts that providers cannot process. If you want to hide tool traffic from prompts, filter on the read side and ensure an assistant tool call without its result never appears alone.

## 15. Do not confuse memory with a complete audit record

`ChatMemory` is designed to keep the conversational portion needed for the model to retain context. It is not the best solution for storing a complete audit history or every business event.

If you need to know who requested a tool, which tool was called, what arguments were sent, who approved it, and what result the service returned, design a separate audit log or event store tailored to business requirements. Do not assume every message is kept forever just because a repository supports tool messages.

With Session Memory, the event log is append-only and compaction creates a new view boundary without modifying or deleting the original log. Even so, retention, read permissions, encryption, on-demand deletion, and redaction remain the responsibility of the application and its storage policy.

## 16. Checklist for choosing a repository

Before selecting a repository for tool calling, answer:

1. Is the memory advisor outside or inside `ToolCallingAdvisor`?
2. If inside, can the repository persist both `AssistantMessage` with tool calls and `ToolResponseMessage`?
3. Does the repository preserve linking IDs, arguments, response data, and message order?
4. Does the application need persistence across restarts and history sharing across multiple instances?
5. Are TTLs, advanced queries, or graph traversal required?
6. Is the chosen repository/API still supported or deprecated in your Spring AI version?
7. Is there a round-trip test verifying that tool calls and tool responses remain intact?
8. Are conversation/session IDs isolated per user?
9. Is the history window large enough to hold a complete tool-calling turn?
10. If JDBC persistence is needed on Spring AI 2.1.0, have you considered JDBC Session Memory?

## Key points to remember

- A tool-calling turn contains an assistant tool-call message and a tool-response message; both must be kept in the right order with matching IDs.
- `InMemoryChatMemoryRepository`, `RedisChatMemoryRepository`, and `Neo4jChatMemoryRepository` fully support tool messages in the `ChatMemory` API.
- `JdbcChatMemoryRepository`, `CassandraChatMemoryRepository`, and `MongoChatMemoryRepository` silently filter out tool-call assistant messages and `ToolResponseMessage` instances on save.
- `MessageChatMemoryAdvisor` sits outside the tool loop by default, so it only persists the last user message and final assistant response; this default configuration works with every repository.
- If placing the memory advisor inside the tool loop, the repository must support all tool messages. Do not use the built-in JDBC/Cassandra/Mongo `ChatMemoryRepository` for this setup.
- The `ChatMemory` API and its repositories are deprecated as of Spring AI 2.1.0 and scheduled for removal in 3.0.0.
- Session Memory is the replacement; `JdbcSessionRepository` stores ordered message parts including tool calls and tool results.
- Use `SessionAdvisors` to combine `SessionMemoryAdvisor` and `SessionTurnAdvisor`, including handling `returnDirect`.
- Verify with round-trip tests; do not just check that saving does not throw an exception.

## References

- [Spring AI 2.1.0 Reference — Chat Memory and Repositories](https://docs.spring.io/spring-ai/reference/2.1/api/chat-memory.html)
- [Spring AI 2.1.0 Reference — Tool Calling: Memory and the Tool Loop](https://docs.spring.io/spring-ai/reference/2.1/api/tools.html)
- [Spring AI 2.1.0 Reference — Session Memory](https://docs.spring.io/spring-ai/reference/2.1/api/session.html)
- [Spring AI 2.1.0 Reference — ChatClient Integration for Session Memory](https://docs.spring.io/spring-ai/reference/2.1/api/session/chat-client.html)
- [Spring AI 2.1.0 Reference — JDBC Session Repository](https://docs.spring.io/spring-ai/reference/2.1/api/session/jdbc.html)
- [Spring AI API — ChatMemoryRepository](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/memory/ChatMemoryRepository.html)
- [Spring AI API — ToolResponseMessage](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/messages/ToolResponseMessage.html)

The repository capabilities and examples in this lesson are based on Spring AI 2.1.0. For external repositories such as Cosmos DB or custom implementations, verify message part support with a round-trip test on your exact version rather than inferring it from their ability to store text conversations.
