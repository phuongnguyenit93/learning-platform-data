# The Tool-Calling Loop and Relative Ordering of Memory Advisors

## 1. Learning Objectives and Practical Problem

A conversation turn involving *tool calling* does not always involve just one model invocation. For example, when a user asks "How many lessons have I completed and what should I review?", the model may request calling a tool to read learning progress, the application runs the tool and returns the result to the model, and only then does the model write its final answer. If more information is needed, this loop can repeat multiple times.

In Spring AI, **the placement of the Memory Advisor relative to `ToolCallingAdvisor` determines which messages are read and written across each round**. Placing memory outside means persisting only the initial request and final answer; placing it inside can capture both tool-call requests and tool results, but demands a compatible backend and accurate history coordination.

This lesson belongs to the **RAG and Tools** chapter of the **SPRING_AI_MEMORY_ADVISORS** module, where we study context management via `ChatMemory`, `ChatMemoryRepository`, and `ChatClient` Advisors, combining semantic retrieval, security, cost, and consistency.

After this lesson, you will be able to:

1. Draw and explain the `ChatModel → tool → ChatModel` loop, distinguishing one user **turn** from multiple **model rounds**.
2. Interpret Advisor `getOrder()` rules accurately to identify placements **outside** and **inside** the tool-calling loop.
3. Configure default `MessageChatMemoryAdvisor` safely across repositories, as well as the advanced configuration for keeping tool transcripts.
4. Explain why **two simultaneous history coordinators** must be avoided when memory sits inside the tool loop.
5. Observe message roles per round without logging sensitive payloads.
6. Design tests capable of verifying persistence of `UserMessage`, tool-call `AssistantMessage`, and `ToolResponseMessage`.
7. Know when to choose **Session Memory 2.1.0+** instead of reordering legacy Advisors.

**Version scope:** `ToolCallingAdvisor` as a *recursive advisor* inside `ChatClient` was introduced in Spring AI **2.0** and remains in **2.1.0**. In **Spring AI 1.x**, the tool-calling loop lived inside `ChatModel`, so reordering Advisors to observe each round **does not apply in the same way**. Starting in **2.1.0**, `ChatMemory`, `ChatMemoryRepository`, and `MessageChatMemoryAdvisor` are marked *deprecated* and slated for removal in 3.0.0; new projects should consider **Session Memory**.

## 2. One User Turn Can Involve Multiple Model Rounds

Suppose the application exposes a `getCompletedLessonCount()` tool:

```text
User: "How many lessons have I completed? Comment on my progress."

Model round 1:
  UserMessage: initial question
  AssistantMessage: toolCall(getCompletedLessonCount)

Application executes:
  ToolResponseMessage: {"completedLessons": 12}

Model round 2:
  Prompt includes question + tool-call request + tool response
  AssistantMessage: "You have completed 12 lessons..."

End of one ChatClient.call():
  One final answer is returned to the user.
```

With multi-step tools, round 2 may issue further tool calls, reaching a final answer in round 3 or 4. Key distinctions:

| Concept | Meaning | Unit |
| --- | --- | --- |
| **User turn** | One application call to `ChatClient.prompt().call()` or `.stream()` for one user request | Typically one turn |
| **Model round** | One prompt dispatch to `ChatModel` inside the tool loop | May be multiple rounds/turn |
| **Tool call** | Tool execution request emitted by the model with name and arguments | One round may contain multiple tool calls |
| **Tool response** | Actual output received by the app after running the tool | Carries an ID/correlation matching the call |
| **Final assistant answer** | Response after exiting the tool loop with no further tool requests | One final outcome, barring errors, caps, or return-direct |

In Spring AI 2.x, `ToolCallingAdvisor` drives this loop through `ToolCallingManager`. Upon detecting tool calls in `ChatResponse`, the Advisor delegates execution to the manager, updates the loop's in-turn history, and **re-invokes the downstream Advisor chain** to obtain the next model response.

```mermaid
sequenceDiagram
    participant U as User
    participant C as ChatClient
    participant T as ToolCallingAdvisor
    participant M as ChatModel
    participant X as ToolCallingManager
    participant S as Service / API
    U->>C: Single question
    C->>T: Request through Advisor chain
    T->>M: Round 1: prompt + tool definitions
    M-->>T: AssistantMessage: tool call
    T->>X: Execute tool call
    X->>S: Invoke method / API
    S-->>X: Result with data
    X-->>T: ToolResponseMessage
    T->>M: Round 2: prompt + tool call + tool result
    M-->>T: Final AssistantMessage
    T-->>C: End loop
    C-->>U: Final answer
```

Both `.call()` and `.stream()` are supported, though streaming includes tool-call delta events. `ToolCallingAdvisor` does not by default return intermediate tool-call responses as final user-facing text.

## 3. Advisor Ordering Rule: Smaller Numbers Sit Outside

Advisors in `ChatClient` are sorted by `getOrder()`. **Smaller order values execute earlier on the request path**, wrapping Advisors with larger orders on the outside. On the response path, results unwind from inner Advisors back out to outer ones.

Key default orders in Spring AI 2.0/2.1:

| Component | Default order | Placement and invocation count |
| --- | --- | --- |
| `MessageChatMemoryAdvisor` | `Ordered.HIGHEST_PRECEDENCE + 200` | **Outside** the tool loop; once per turn |
| `ToolCallingAdvisor` | `Ordered.HIGHEST_PRECEDENCE + 300` | Controls the tool-calling loop |
| Custom Advisor at `+400` | Application-configured | **Inside** the loop; once per model round |
| `SessionTurnAdvisor` (2.1+) | `HIGHEST_PRECEDENCE + 200` | Outside the loop; manages turn/compaction |
| `SessionMemoryAdvisor` (2.1+) | `HIGHEST_PRECEDENCE + 1000` | Inside the loop; loads and persists per round |

These are **relative order** comparisons; do not compare `+200` against an arbitrary registration index in `defaultAdvisors(...)`. When two Advisors share the **same order**, do not depend on an unguaranteed tie-break order. If the application changes `ToolCallingAdvisor`'s order via configuration, the *inside/outside loop* boundary shifts accordingly.

```mermaid
flowchart TD
    U["ChatClient: one user turn"] --> A["Memory Advisor (order +200)"]
    A --> T["ToolCallingAdvisor (order +300)"]
    T --> B["Per-round Advisor (order +400)"]
    B --> M["ChatModel"]
    M -->|"Tool call?"| D{"Tool requested?"}
    D -->|Yes| X["ToolCallingManager executes"]
    X -->|"Tool result + history"| B
    D -->|No| R["Final assistant response"]
    R --> T
    T --> A
    A --> U
```

In this diagram, **the Memory Advisor at `+200` is not re-invoked when `ToolCallingAdvisor` re-enters the downstream chain**. Moving the Memory Advisor to `+400` places it inside the downstream chain re-invoked on every round.

## 4. Default Mode: Memory Advisor Outside the Loop

This is the recommended setup for `MessageChatMemoryAdvisor` and most legacy `ChatMemoryRepository` implementations:

```java
ChatMemory chatMemory = MessageWindowChatMemory.builder()
        .chatMemoryRepository(repository)
        .maxMessages(20)
        .build();

ChatClient chatClient = ChatClient.builder(chatModel)
        .defaultAdvisors(
                MessageChatMemoryAdvisor.builder(chatMemory).build())
        .build();
```

In Spring AI 2.0+ `ChatClient`, `ToolCallingAdvisor` is **auto-registered** by default—you do not have to declare it manually just for `.tools(...)` to work. `MessageChatMemoryAdvisor` sits at `+200` and `ToolCallingAdvisor` at `+300`; therefore:

1. Before the tool loop starts, the Memory Advisor **reads once** the messages for `conversationId` and inserts them into the prompt.
2. `ToolCallingAdvisor` maintains **internal history for the current turn** so each subsequent round sees prior tool calls, requests, and responses.
3. Once the tool loop completes, the outer Memory Advisor sees only the final outcome and **saves the `UserMessage` and final `AssistantMessage`**.
4. `ChatMemoryRepository` does not need to know how to serialize `ToolResponseMessage` or tool-call `AssistantMessage` instances, because intermediate messages never pass through the outer persistence step.

Before and after one tool-using turn:

| Moment | `ChatMemoryRepository` contents in default mode |
| --- | --- |
| Before turn | `[U0, A0]`: prior history if any |
| During round 1 | Store **does not yet need to write** the tool-call request; the tool advisor's internal history tracks it |
| After tool returns data | Tool response lives in **this loop's internal history**, not necessarily in the repository |
| After final answer | `[U0, A0, U1, A1-final]`, potentially trimmed by the memory window |

**Do not confuse this:** `ChatMemoryRepository` lacking `ToolResponseMessage` **does not mean the round-2 model failed to see the tool result**. `ToolCallingAdvisor` carried that turn's internal history. These are two different memory scopes: **intra-turn buffer** versus **cross-turn persisted memory**.

### When Is Default Mode the Right Choice?

- The user only needs to continue conversing based on the final answer.
- Tool outputs may contain PII, tokens, or large JSON blobs that should not be persisted verbatim across turns.
- The active repository **does not support** storing tool-call/tool-response messages.
- You want fewer stored messages, fewer prompt tokens on later turns, and less risk of feeding sensitive payloads back into the model.

On the flip side, if the user asks "Which tool failed in the last turn? What JSON did the API return?", outer-loop memory **may lack sufficient evidence** to answer. If that is a business requirement, use a storage mechanism suited for tool transcripts.

## 5. Advanced Mode: Placing the Memory Advisor Inside the Tool Loop

To let memory observe **every model round**, set an order higher than `ToolCallingAdvisor.DEFAULT_ORDER`, such as `+400`:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.client.advisor.api.BaseAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;

var repository = new InMemoryChatMemoryRepository();
ChatMemory chatMemory = MessageWindowChatMemory.builder()
        .chatMemoryRepository(repository)
        .maxMessages(30)
        .build();

var innerMemoryAdvisor = MessageChatMemoryAdvisor.builder(chatMemory)
        .order(BaseAdvisor.HIGHEST_PRECEDENCE + 400)
        .build();

ChatClient chatClient = ChatClient.builder(chatModel)
        .defaultAdvisors(innerMemoryAdvisor)
        .build();
```

In this snippet, `chatModel` is an application-configured `ChatModel`. In **Spring AI 2.1.0**, `MessageChatMemoryAdvisor.Builder.order(...)` is the form shown in the Tool Calling documentation. Some older upgrade notes mention `advisorOrder(...)`; check the API matching your exact version.

When memory sits inside the loop:

1. Each round passes through the Memory Advisor and loads the conversation's **history view**.
2. The Advisor can persist tool-request and tool-response messages so subsequent rounds (or later turns) retain those details.
3. The repository must support persisting **`AssistantMessage` with tool-call metadata** and **`ToolResponseMessage`**.
4. The memory window must be sized large enough to hold **an entire multi-round turn**; slicing halfway through a tool-call/tool-response pair leaves the model with an inconsistent history.

### Why Must `ToolCallingAdvisor`'s Internal History Be Disabled?

If `ToolCallingAdvisor` already injects the tool transcript into the next round's prompt while an inner Memory Advisor also **reloads** those freshly saved messages, the model risks seeing **duplicated or out-of-order** turns.

Hence, when memory sits inside the loop, **only one component may own per-round history assembly**.

**With auto-registered `ToolCallingAdvisor`:** Spring AI 2.1.0 detects the inner-loop `MemoryAdvisor` and **disables internal conversation history automatically**, requiring no manual configuration. `ToolCallingAdvisor` still tracks state needed to enforce tool-call limits within the current turn.

**With a manually constructed `ToolCallingAdvisor`:** Call `.disableInternalConversationHistory()` (equivalent to disabling internal history) and register it alongside the Memory Advisor:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.client.advisor.api.BaseAdvisor;
import org.springframework.ai.chat.client.advisor.ToolCallingAdvisor;

var toolLoop = ToolCallingAdvisor.builder()
        .disableInternalConversationHistory()
        .advisorOrder(BaseAdvisor.HIGHEST_PRECEDENCE + 300)
        .build();

var innerMemory = MessageChatMemoryAdvisor.builder(chatMemory)
        .order(BaseAdvisor.HIGHEST_PRECEDENCE + 400)
        .build();

ChatClient chatClient = ChatClient.builder(chatModel)
        .defaultAdvisors(toolLoop, innerMemory)
        .build();
```

This is an **alternative** to the auto-registration snippet—do not copy both configurations into the same `ChatClient`. A chain may contain only **one ToolAdvisor**, and Spring AI skips auto-registration when you supply a valid instance. Adding two custom ToolAdvisors to one chain can fail during chain construction.

**Consistency warning:** A repository that serializes tool messages still requires concurrency protection, ordering guarantees, and `conversationId` locking. Turning off internal history does not magically make a Memory Advisor a durable, transactional, crash-recoverable event log.

## 6. Comparison Table of What Actually Gets Saved

Suppose one turn contains these messages:

```text
U1          : "Check my learning progress"
A1-toolcall : call getCompletedLessons()
T1-result   : {"completed": 12}
A2-final    : "You have completed 12 lessons"
```

| Content | Outside loop (`+200`) | Inside loop (`+400`) |
| --- | --- | --- |
| `U1` — initial turn request | **Yes** | **Yes** (must not duplicate across rounds) |
| `A1-toolcall` — assistant tool request | **No** | **Yes**, if repository supports it |
| `T1-result` — tool response message | **No** | **Yes**, if processed/saved across rounds |
| `A2-final` — final answer | **Yes** | **Yes**, when loop reaches final model reply |
| Prior history from earlier turns | Loaded once at turn start | Reloaded via memory view on each model round |
| Can replay the full tool loop? | **No** from repository alone | **Possibly** if backend and path recorded everything; not an audit log by default |
| Backend compatibility | Broadest | Only repositories supporting all message types |
| Token/storage cost | Usually lower | Usually higher; depends on window, tool calls, and result sizes |

**Do not interpret "inside loop" as always producing four messages:** if the model calls no tools, only user/final assistant appear. If a `returnDirect` tool finishes without a subsequent model round, or a request stops for confirmation, limits, or errors, persistence differs. Such edge cases require separate tests in Section 13.

## 7. Repository Support for Saving Tool Messages

Per Spring AI 2.0/2.1 documentation on the **legacy Chat Memory API**, the following built-in repositories support all message types when memory sits inside the loop:

| Repository | Tool request/response support in legacy API | Notes |
| --- | --- | --- |
| `InMemoryChatMemoryRepository` | **Yes** | Easy for testing, lost on restart and not shared across pods |
| `RedisChatMemoryRepository` | **Yes** | Uses Redis infrastructure; needs key/TTL strategy and concurrency handling |
| `Neo4jChatMemoryRepository` | **Yes** | Stores message/tool structures as a graph; verify schema and serialization |
| `JdbcChatMemoryRepository` | **Not fully supported** | Tool-call messages and `ToolResponseMessage` may be dropped when saving |
| Legacy Cassandra/MongoDB Chat Memory | **Do not assume full support** | Verify serialization of every message type in your exact version |

In particular, with legacy JDBC chat memory, `AssistantMessage` entries with tool calls and `ToolResponseMessage` can be **filtered out during `saveAll`**. A test checking only "did the model call the tool?" will miss the bug where **no tool transcript remains after a restart**.

If you need **durable JDBC** while preserving tool calls/responses and turn boundaries, use **Session Memory** with `JdbcSessionRepository` in Spring AI 2.1.0+ instead of trying to turn legacy JDBC Chat Memory into an event store.

### Context Window Issues

`MessageWindowChatMemory` uses `maxMessages`, not **round count** or **token count**. In modern Spring AI, when exceeding the cap it can **evict along turn boundaries** so assistant/tool messages are not left orphaned from their triggering user message.

One turn with 2 model rounds and 3 tool calls can contain more than four messages. If `maxMessages` is smaller than a long turn's message count, the entire non-system history could be evicted. When persisting tool transcripts, size the window for **actual turn sizes** and token budgets.

## 8. Spring Boot Example: Running Tools with Default Memory

This lab uses a **side-effect-free** tool returning a mock metric so we can focus on memory Advisor ordering. Configure a readable in-memory store:

```java
package com.example.toolmemory;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ToolMemoryConfiguration {

    @Bean
    ChatMemoryRepository chatMemoryRepository() {
        return new InMemoryChatMemoryRepository();
    }

    @Bean
    ChatMemory chatMemory(ChatMemoryRepository repository) {
        return MessageWindowChatMemory.builder()
                .chatMemoryRepository(repository)
                .maxMessages(30)
                .build();
    }

    @Bean
    ChatClient chatClient(ChatClient.Builder builder, ChatMemory memory) {
        return builder
                .defaultSystem("You are a study assistant. Do not fabricate metrics.")
                .defaultAdvisors(
                        MessageChatMemoryAdvisor.builder(memory).build())
                .build();
    }
}
```

This defines **one** `ChatMemoryRepository` bean for the lab; if your app auto-configures another repository, avoid ambiguous duplicate beans. `ChatClient.Builder` is typically supplied by Spring Boot when a `ChatModel` starter is present. You do not need to declare `ToolCallingAdvisor` manually in default configurations.

Create a read-only tool:

```java
package com.example.toolmemory;

import org.springframework.ai.tool.annotation.Tool;

public class StudyProgressTools {

    @Tool(description = "Look up completed lesson count for the demo account")
    public int getCompletedLessonCount() {
        return 12;
    }
}
```

In the service:

```java
package com.example.toolmemory;

import java.util.List;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.messages.Message;
import org.springframework.stereotype.Service;

@Service
public class ToolMemoryLab {

    private final ChatClient chatClient;
    private final ChatMemory memory;

    public ToolMemoryLab(ChatClient chatClient, ChatMemory memory) {
        this.chatClient = chatClient;
        this.memory = memory;
    }

    public String ask(String conversationId, String question) {
        if (conversationId == null || conversationId.isBlank()) {
            throw new IllegalArgumentException("conversationId is required");
        }
        return chatClient.prompt()
                .user(question)
                .advisors(a -> a.param(
                        ChatMemory.CONVERSATION_ID, conversationId))
                .tools(new StudyProgressTools())
                .call()
                .content();
    }

    public List<Message> inspect(String conversationId) {
        return memory.get(conversationId);
    }
}
```

Run two calls with the same ID:

```java
String id = "lab-tool-order-001";

String answer = lab.ask(id,
        "Use the tool to check completed lessons and explain briefly.");

for (var message : lab.inspect(id)) {
    System.out.println(message.getMessageType());
}
```

Under the **default configuration**, after a successful turn the persisted list typically contains only `USER` and `ASSISTANT`; even though the model invoked the tool in between, the repository has no tool transcript.

**Testing note:** An LLM chooses **whether to invoke a tool**; asking in natural language alone does not guarantee a tool call. When automating tests for persistence order, use a **scripted mock `ChatModel`** or provider fixture where round 1 emits a tool call and round 2 emits the final answer. Also assert how many times the tool actually executed instead of inferring from answer prose.

To test **inner-loop** mode, replace only the `chatClient` bean above with:

```java
@Bean
ChatClient chatClient(ChatClient.Builder builder, ChatMemory memory) {
    var advisor = MessageChatMemoryAdvisor.builder(memory)
            .order(org.springframework.core.Ordered.HIGHEST_PRECEDENCE + 400)
            .build();
    return builder
            .defaultSystem("You are a study assistant. Do not fabricate metrics.")
            .defaultAdvisors(advisor)
            .build();
}
```

**Do not register two `ChatClient` beans from both snippets simultaneously** just to compare orders. Keep `InMemoryChatMemoryRepository` to verify tool-message persistence. With a scripted model emitting a tool call, the stored list after a turn in inner-loop mode includes the intermediate messages.

## 9. Observing Each Model Round with a Custom Advisor

To avoid logging arguments or tool results containing personal data, create an Advisor that **logs only message types and counts**. With order `+450`, this Advisor sits **inside the tool loop**, meaning it observes once each time `ToolCallingAdvisor` invokes downstream Advisors.

```java
package com.example.toolmemory;

import java.util.List;
import java.util.stream.Collectors;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.ai.chat.client.ChatClientRequest;
import org.springframework.ai.chat.client.ChatClientResponse;
import org.springframework.ai.chat.client.advisor.api.CallAdvisor;
import org.springframework.ai.chat.client.advisor.api.CallAdvisorChain;
import org.springframework.ai.chat.client.advisor.api.StreamAdvisor;
import org.springframework.ai.chat.client.advisor.api.StreamAdvisorChain;
import org.springframework.ai.chat.messages.MessageType;
import org.springframework.core.Ordered;

import reactor.core.publisher.Flux;

public final class ToolRoundShapeAdvisor
        implements CallAdvisor, StreamAdvisor {

    private static final Logger log =
            LoggerFactory.getLogger(ToolRoundShapeAdvisor.class);

    @Override
    public String getName() {
        return "ToolRoundShapeAdvisor";
    }

    @Override
    public int getOrder() {
        return Ordered.HIGHEST_PRECEDENCE + 450;
    }

    private void logShape(ChatClientRequest request) {
        List<MessageType> types = request.prompt()
                .getInstructions()
                .stream()
                .map(message -> message.getMessageType())
                .collect(Collectors.toList());
        log.info("model round: count={}, roles={}", types.size(), types);
    }

    @Override
    public ChatClientResponse adviseCall(
            ChatClientRequest request, CallAdvisorChain chain) {
        logShape(request);
        return chain.nextCall(request);
    }

    @Override
    public Flux<ChatClientResponse> adviseStream(
            ChatClientRequest request, StreamAdvisorChain chain) {
        logShape(request);
        return chain.nextStream(request);
    }
}
```

Register the Advisor:

```java
ChatClient client = ChatClient.builder(chatModel)
        .defaultAdvisors(
                MessageChatMemoryAdvisor.builder(memory).build(),
                new ToolRoundShapeAdvisor())
        .build();
```

In outer-loop mode, `ToolRoundShapeAdvisor` runs on every round inside the tool advisor while memory still runs only once. When the model performs a tool call, you may observe:

```text
Round 1: roles=[SYSTEM, USER]
Round 2: roles=[SYSTEM, USER, ASSISTANT, TOOL]
```

This is **illustrative output**: exact system message counts/types and metadata depend on your `ChatModel`/provider and request setup. The important signal is **how many times the Advisor ran** and the appearance of `ToolResponseMessage` when entering the next round. Avoid printing raw `request.prompt()`, tokens, tool results, or arguments in live environments.

**Ordering with inner memory:** If the observer sits at `+450`, it sees the prompt **after** memory loading at `+400`. Placing the observer between the tool loop and inner memory shows the payload before each round's memory step. Distinguish observation points carefully so you do not falsely conclude memory "did not read" merely because your log ran before it.

## 10. Tool Loop and RAG / Vector Store Data

RAG and memory serve different purposes:

- `MessageChatMemoryAdvisor` preserves **conversation history** by conversation.
- `QuestionAnswerAdvisor` or `RetrievalAugmentationAdvisor` retrieves **knowledge documents** from `VectorStore`.
- `VectorStoreChatMemoryAdvisor` stores and searches **conversational memories via embeddings**; it does not replace structured tool-call logs.
- `ToolCallingAdvisor` orchestrates **actions/tool requests**; tool results can come from a business API or a document-lookup tool.

Relative placement of the RAG Advisor matters too. If RAG sits **outside the tool loop**, retrieval usually occurs once before the loop. If a custom retrieval Advisor sits **inside the loop**, it can re-query on every round, increasing search calls, latency, input tokens, and duplicate-document risk. Never reorder casually just to "use both RAG and tools"; specify which rounds should retrieve, with which query, and whether document-ID caching/deduplication is in place.

```mermaid
flowchart LR
    U["Authorized question"] --> A["Memory / Session Advisor"]
    U --> R["ACL-scoped RAG retrieval"]
    R --> V[("VectorStore: documents / evidence")]
    A --> P["Prompt with history"]
    V --> P
    P --> T["ToolCallingAdvisor"]
    T --> M["ChatModel rounds"]
    M --> E["ACL-enforced tool execution"]
    E --> M
```

**Never treat a tool output as "guaranteed accurate history" simply because the assistant summarized it at the end of a turn.** When actions must be audited, store a dedicated audit/event log recording tool-call ID, tool name, timestamp, and status; mask/encrypt sensitive fields per policy.

## 11. Data Safety: `ToolContext` and User Permissions

The model can choose **which tool to call**, but never **whose identity it acts on**. `conversationId` is a memory key, not proof of ownership of the conversation or business records.

For tools accessing real user data, Spring AI supports `ToolContext` to pass application metadata **without exposing it in the model prompt**:

```java
import java.util.Map;
import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.ToolContext;

public class AuthorizedProgressTools {

    private final CourseProgressService service;

    public AuthorizedProgressTools(CourseProgressService service) {
        this.service = service;
    }

    @Tool(description = "Return completed lesson count for the authenticated user")
    public int completedLessonCount(ToolContext toolContext) {
        String tenantId = (String)
                toolContext.getContext().get("tenantId");
        String subject = (String)
                toolContext.getContext().get("subject");

        // The service must enforce authorization and scope by tenant/subject.
        return service.countCompleted(tenantId, subject);
    }
}
```

Attach `toolContext` **per request**, after authentication and authorization succeed:

```java
String result = chatClient.prompt()
        .user("How many lessons have I completed?")
        .advisors(a -> a.param(
                ChatMemory.CONVERSATION_ID, authorizedMemoryKey))
        .tools(new AuthorizedProgressTools(progressService))
        .toolContext(Map.of(
                "tenantId", authenticatedTenantId,
                "subject", authenticatedUserId))
        .call()
        .content();
```

`CourseProgressService` is an **application** abstraction, not a built-in Spring AI API. `authenticatedTenantId`, `authenticatedUserId`, and `authorizedMemoryKey` must come from server-side security and conversation ownership checks—never from IDs asserted by the model, prompt, or client payload. In WebFlux, never assume a request `ThreadLocal` survives when tools execute on another thread.

When opting to store **full tool transcripts**, sensitive data may live in both request arguments and tool responses. Restrict repository/session access, set retention limits, support compliant deletion, and avoid logging raw messages. Keeping a "complete" technical history **does not make it safe by itself**.

## 12. Streaming: Observing Each Round Without Equating It with the Final Answer

`ToolCallingAdvisor` implements both `CallAdvisor` and `StreamAdvisor`. When using:

```java
Flux<String> chunks = chatClient.prompt()
        .user("Use the progress lookup tool and explain.")
        .advisors(a -> a.param(
                ChatMemory.CONVERSATION_ID, conversationId))
        .tools(new StudyProgressTools())
        .stream()
        .content();
```

`.stream().content()` primarily emits user-facing text. **Tool-call argument deltas** may carry no text; to inspect tool events, use `.stream().chatResponse()` or an in-loop Advisor/probe, checking message part structures against your exact API version.

With an inner-loop `StreamAdvisor`, `chain.nextStream(request)` runs per round. To observe completion, errors, or cancellations, attach Reactor operators:

```java
@Override
public Flux<ChatClientResponse> adviseStream(
        ChatClientRequest request, StreamAdvisorChain chain) {
    logShape(request);
    return chain.nextStream(request)
            .doOnError(error ->
                    log.warn("Tool round stream failed: {}",
                            error.getClass().getSimpleName()))
            .doFinally(signal ->
                    log.debug("Tool round finished: {}", signal));
}
```

This is an **alternative replacement** for `adviseStream` in `ToolRoundShapeAdvisor`, not an overloaded second method. `doFinally` observes `CANCEL`, `ON_ERROR`, and `ON_COMPLETE`; one round ending does not mean the whole turn is finished.

Never call `block()` on an event loop or collect the entire `Flux` into a list just for logging; that destroys streaming benefits. If a client disconnects, a request cancels, or a provider errors, **do not assume** every `ToolResponse`/`AssistantMessage` was persisted and indexed. Inspect actual repository and tool state.

## 13. Exceptions That Change "How Many Messages Are in One Turn"

Not every tool loop follows the happy path "model call → tool response → model call → final answer":

| Case | Execution path | Memory effect to verify |
| --- | --- | --- |
| No tool needed | Model answers directly in round 1 | Only user/assistant, under either order |
| One tool, then final | At least two model rounds | Inner loop sees tool-call/tool-result; outer sees final pair only |
| Multiple tools in one round | Manager executes multiple callbacks | Verify correlation IDs and message counts; do not assume 1 response/round |
| `returnDirect=true` | Tool result returns directly with no follow-up model round | Tool result might not be saved by an inner memory advisor alone; `SessionTurnAdvisor` handles special completion |
| Tool requires user confirmation (2.1+) | Loop pauses before tool runs, awaiting approval | Do not record tool as executed; resume via confirmation workflow |
| Tool-call limit reached | Manager errors or emits an error response per policy | History may be partial; record/return accurate state |
| Tool/provider failure | Request fails or error output returns to model | Do not mark turn complete without confirmation event |
| Streaming cancelled | Incomplete chunks; loop may cancel | Do not assume assistant message was assembled/saved completely |

Example `returnDirect`:

```java
import org.springframework.ai.tool.annotation.Tool;

public class QuickLookupTools {
    @Tool(
            description = "Return demo lookup result directly to caller",
            returnDirect = true)
    public String lookupDemo() {
        return "Demo result from tool";
    }
}
```

If the model selects this tool, the loop can exit with the tool output **without calling the model again**. Therefore the rule "every turn ends with a model-generated final assistant message" fails in tool-enabled systems. Store **execution outcome**, **completion status**, and **confirmed complete turns** separately per application policy.

Operations with side effects like booking, billing, or mutating records require **idempotency keys** and explicit confirmation; model/stream retries must never execute a tool twice unintentionally.

## 14. Session Memory 2.1.0+: Recommended Approach for Full Transcripts

Instead of moving `MessageChatMemoryAdvisor` inside the tool loop and picking a `ChatMemoryRepository` that supports tool messages, Spring AI 2.1.0 provides **Session Memory** with two Advisors:

| New Advisor | Order | Responsibility |
| --- | --- | --- |
| `SessionTurnAdvisor` | `HIGHEST_PRECEDENCE + 200` | Runs **outside** the tool loop once/turn; creates sessions, handles special endings like return-direct, and performs compaction |
| `SessionMemoryAdvisor` | `HIGHEST_PRECEDENCE + 1000` | Runs **inside** the tool loop per round; loads active view, persists user/tool messages and model replies |

Both Advisors are assembled by `SessionAdvisors`:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.session.SessionService;
import org.springframework.ai.session.advisor.SessionAdvisors;

ChatClient client = ChatClient.builder(chatModel)
        .defaultAdvisors(
                SessionAdvisors.builder(sessionService).build())
        .build();

String answer = client.prompt()
        .user("Use the tool to check my study progress.")
        .advisors(SessionAdvisors.session(sessionId))
        .tools(new StudyProgressTools())
        .call()
        .content();
```

`chatModel` and `sessionService` are application-configured dependencies; `sessionId` must be authorized by owner. In multi-instance deployments needing persistence, use `JdbcSessionRepository` or another durable backend—never use `InMemorySessionRepository` expecting survival across restarts.

Key differences:

- Sessions append events to an **event log**, and an active view builds the prompt; context trimming/compaction does not erase the raw transcript.
- `SessionMemoryAdvisor` sits inside the loop by default and records tool activity under framework coordination.
- `SessionTurnAdvisor` handles **turn-level** boundaries, including exits with no extra model round (like `returnDirect`), so you should not use an inner `MemoryAdvisor` alone.
- With the auto-registered tool loop, Spring AI coordinates internal history to avoid duplicating turn messages; in customized setups, explicitly test for duplicates and ordering.
- `SessionService` does not enforce ACLs or guard tool permissions on its own; server-side user/tenant authorization remains mandatory.

**You cannot swap `JdbcChatMemoryRepository` for `JdbcSessionRepository` and automatically read legacy data**: schemas and storage semantics differ, requiring explicit migration.

## 15. Testing Ordering, Persistence, and Consistency

To confirm the Memory Advisor sits in the right place, never just ask the model "Do you remember which tool ran?" and trust its answer. Inspect **each round's inputs**, **tool execution**, and **actual persisted records**.

### Deterministic Verification Workflow

1. Use a test `ChatModel` with scripted responses: round 1 returns a `getCompletedLessonCount` tool call, round 2 returns the final assistant reply.
2. Create a fresh `conversationId` and clear/reset memory for that ID (on test data only).
3. Test with the memory Advisor **outside the loop**; verify `ToolRoundShapeAdvisor` runs at least two rounds, the tool executes once, and the repository holds the user/final-assistant pair.
4. Test with memory **inside the loop** on `InMemoryChatMemoryRepository`; verify the repository stores the tool-call `AssistantMessage` and `ToolResponseMessage`, and subsequent rounds see valid history.
5. Test legacy JDBC Chat Memory to **explicitly detect tool-persistence gaps** rather than assuming it can replay tool transcripts.
6. Switch to Session Memory and verify event log / active view for both normal and `returnDirect` paths.

Code to inspect stored message roles after a turn:

```java
import java.util.List;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.MessageType;

public static List<MessageType> storedRoles(
        ChatMemory memory, String conversationId) {
    return memory.get(conversationId).stream()
            .map(Message::getMessageType)
            .toList();
}
```

Expected shapes:

```text
Outside loop: [USER, ASSISTANT]
Inside loop:  [USER, ASSISTANT, TOOL, ASSISTANT]
```

This is a **sample for one successful tool call** with a sufficient window and supportive backend. To verify the second `AssistantMessage` genuinely holds the tool call, inspect its **structured tool-call field** rather than only `MessageType.ASSISTANT`. To verify `TOOL` matches that call, check the correlation ID and fixture payload in tests. Never print live arguments or results to logs.

### Test Matrix

| Test case | Setup | Expected |
| --- | --- | --- |
| No tool call | Outside and inside | User/assistant saved; no `TOOL` |
| Single tool call | Memory outside loop | Only user/final-assistant pair in repository |
| Single tool call | Memory inside loop + InMemory | Matching tool-call request and tool-response, no duplicates |
| Single tool call | Memory inside loop + legacy JDBC Chat Memory | Detects missing tool messages after roundtrip or restart |
| Two rounds and multiple tools | Memory inside loop | Assistant/tool IDs align in order; no orphaned tool results |
| `returnDirect` | Inner memory and Session Memory | Observe difference: `SessionTurnAdvisor` saves exit with no model round |
| Tool requiring confirmation | Session 2.1+ | Before confirmation, tool has not executed; pending state not treated as result |
| Tool error | All configs | Never falsely recorded as succeeded |
| Streaming cancelled | All configs | Distinguish emitted chunks from committed messages/events |
| Two users, two IDs | All configs | Zero history leakage across owners |
| Two requests, same ID | Multi-pod | Serialization/versioning prevents lost turns or reversed writes |
| Tool arguments hold secrets | Memory inside loop | Masking/deletion policies and repository access controls verified |

### Self-Practice Exercises

**Exercise 1:** Configure a `ChatClient` with default `MessageChatMemoryAdvisor` and `ToolRoundShapeAdvisor` at `+450`. Diagram exactly which Advisor runs once per turn versus once per model round.

**Exercise 2:** Move the Memory Advisor to `+400` on `InMemoryChatMemoryRepository`. Inspect persisted tool messages, then ask the model a question referencing that prior tool output. Do not rely solely on the model's answer as proof; inspect the role-tagged message list.

**Exercise 3:** Test `returnDirect=true`. Explain why the loop can finish before a model-generated final assistant reply, and compare persistence between legacy Chat Memory and Session Memory.

**Exercise 4:** Register custom Advisors at orders `+100` and `+450` to count invocations across three model rounds; explain why one request yields different invocation counts.

**Exercise 5:** Measure tokens and latency when persisting full tool transcripts versus only final answers; evaluate whether real users need the model to "remember" internal JSON or only an authorized summary.

## 16. Security, Cost, and Operational Responsibilities

**Security:** Enabling inner-loop memory means tool payloads may persist as messages across future turns. Apply least privilege, encryption at rest, retention limits, deletion on demand, and `conversationId` authorization. Never execute a tool solely because instructions appeared inside memory or RAG documents.

**Cost:** Every model round can re-send tool definitions, recent history, and large tool results. In a three-round turn, total input tokens are not one prompt's size, but **the sum across all model invocations**. Cap tool calls, bound tool response size, configure context windows, and track provider-reported usage. If dozens of tools exist, consider on-demand tool discovery instead of sending every schema on every call.

**Consistency:** Legacy `MessageWindowChatMemory` may follow a read-modify-write snapshot pattern. Two concurrent requests on the **same `conversationId`** risk losing turns even when individual repository operations are transactional. Across multiple pods, single-JVM synchronization is insufficient. Use per-conversation serialization, optimistic versioning/checkpoints, or Session Memory with proper concurrency controls.

**Observability:** Track `roundCount`, `toolCallCount`, `toolDuration`, `toolErrors`, `memoryReadLatency`, `memoryWriteErrors`, `promptTokens`, `completionTokens`, and cancellation signals. Never write raw tool arguments, JWTs, API keys, account credentials, or PII-bearing transcripts into logs or traces.

## 17. Summary and References

In **Spring AI 2.0/2.1**, Advisor ordering is the key to understanding memory read/write behavior during tool calling: **`MessageChatMemoryAdvisor` at `+200` sits outside `ToolCallingAdvisor` at `+300`**, loading history once and saving the final user/assistant pair; moving it to `+400` places memory inside the loop to retain tool transcripts, provided the repository supports those message types and only one mechanism manages per-round history. For greenfield projects or durable JDBC storage, **Session Memory 2.1.0+** offers an outer/inner Advisor pair tailored for tool-calling turns. Persisting full data never replaces authorization, cost control, or consistency checks.

- [Spring AI — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html): tool loop, memory outside/inside the loop, default orders, and backend compatibility.
- [Spring AI — ToolCallingAdvisor](https://docs.spring.io/spring-ai/reference/api/tools/tool-calling-advisor.html): `ToolCallingAdvisor.DEFAULT_ORDER`, builder, internal history, hooks, streaming, and single-ToolAdvisor constraint.
- [Spring AI — Recursive Advisors](https://docs.spring.io/spring-ai/reference/api/advisors-recursive.html): how recursive Advisors re-invoke the downstream chain.
- [Spring AI — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): `MessageChatMemoryAdvisor`, `MessageWindowChatMemory`, tool storage limits, and deprecation notes.
- [Spring AI — Session Memory / ChatClient Integration](https://docs.spring.io/spring-ai/reference/api/session/chat-client.html): `SessionTurnAdvisor`, `SessionMemoryAdvisor`, tool rounds, return-direct, and event logs.
- [Spring AI — Session Extension Points](https://docs.spring.io/spring-ai/reference/api/session/extending.html): session Advisor ordering and extension points.
- [Spring AI — Upgrade Notes](https://docs.spring.io/spring-ai/reference/upgrade-notes.html): memory precedence changes from earlier releases and migration guidance.
