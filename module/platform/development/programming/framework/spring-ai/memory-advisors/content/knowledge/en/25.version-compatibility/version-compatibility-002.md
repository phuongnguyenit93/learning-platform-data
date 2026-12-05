# Recognizing Examples Using RequestResponseAdvisor and Legacy Advisor APIs

## 1. Scenario: Copied Example No Longer Compiles?

You are building a Spring AI learning assistant using `ChatClient`, `ChatMemory`, `ChatMemoryRepository`, and Advisors to preserve conversation context. A blog post or forum answer shows:

~~~java
// LEGACY CODE SIGN: do not use directly in Spring AI 1.0 GA/2.x.
import org.springframework.ai.chat.client.RequestResponseAdvisor;

public class MyMemoryAdvisor implements RequestResponseAdvisor {
    // adviseRequest(...), adviseResponse(...) ...
}
~~~

When you add it to your project, the IDE reports `Cannot resolve symbol RequestResponseAdvisor`. You rename it to `CallAdvisor`, yet the code still fails to compile because `adviseRequest(...)`, `aroundCall(...)`, and `AdvisedRequest` are no longer the current signatures either.

This is a **Spring AI Advisors version compatibility** issue, not necessarily a Maven, Gradle, or ChatModel mistake. Spring AI went through major changes during the **1.0 milestones**, especially in the before/after interceptor model, around chain, request/response objects, and context.

This lesson belongs to the **Version Compatibility** chapter in the **SPRING_AI_MEMORY_ADVISORS** module. Its goal is to **recognize examples using `RequestResponseAdvisor` and legacy Advisor APIs**, then pick the right migration path to integrate conversation memory, Vector Store retrieval, privacy controls, cost management, and consistent state.

After this lesson, you will be able to:

1. Recognize `RequestResponseAdvisor`, `RequestAdvisor`, `ResponseAdvisor`, and `*AroundAdvisor` names in legacy source code.
2. Distinguish the **1.0 M2 → M3/M4/M5 → 1.0.0 GA → 1.1/2.1** stages without mixing code from two versions.
3. Map `AdvisedRequest`/`AdvisedResponse` accurately to `ChatClientRequest`/`ChatClientResponse`.
4. Migrate `aroundCall`/`aroundStream` to `adviseCall`/`adviseStream`, and `nextAroundCall`/`nextAroundStream` to `nextCall`/`nextStream`.
5. Use `BaseAdvisor` when logic is mainly `before`/`after`.
6. Preserve streaming semantics, Advisor ordering, context, and retry behavior instead of merely renaming classes.
7. Diagnose why a Memory Advisor is not invoked or why conversation IDs break after migration.
8. Write tests without a real LLM to verify chain execution, roles, context, and invocation counts.
9. Separate **Advisor API** migration from **ChatMemory-to-Session Memory** migration in Spring AI 2.1.

> **Scope:** Spring AI evolves rapidly; this is a guide for identifying and migrating code **for specific versions**, not a claim that every legacy snippet upgrades automatically. Current Java examples follow interfaces documented in **Spring AI 2.1.0** (the API direction introduced in 1.0.0 GA). For production use, verify against the Javadoc/BOM of the **exact version installed**.

## 2. Check Imports and Method Names Before Editing

A short snippet can reveal the "age" of an API in just a few lines:

| Clue in Code | Meaning | Verification Direction |
|---|---|---|
| `org.springframework.ai.chat.client.RequestResponseAdvisor` | Compatibility interface in Javadoc 1.0.0-M4/M5, deprecated | Do not use on GA/2.x; refer to `CallAdvisor`/`StreamAdvisor` examples |
| `RequestAdvisor` and `ResponseAdvisor` | Separate before/after types from 1.0 M2 | Migrate to around API or GA API depending on goal |
| `StreamResponseMode` | Legacy `ResponseAdvisor` design | Do not try to re-import a removed class |
| `CallAroundAdvisor`/`StreamAroundAdvisor` | Milestone-era around API | Migrate to `CallAdvisor`/`StreamAdvisor` |
| `CallAroundAdvisorChain`/`StreamAroundAdvisorChain` | Milestone-era chain | Migrate to `CallAdvisorChain`/`StreamAdvisorChain` |
| `aroundCall(...)`/`aroundStream(...)` | Legacy model-wrapping signatures | Migrate to `adviseCall(...)`/`adviseStream(...)` |
| `nextAroundCall(...)`/`nextAroundStream(...)` | Legacy chain continuation | Migrate to `nextCall(...)`/`nextStream(...)` |
| `AdvisedRequest`/`AdvisedResponse` | Milestone-era DTOs | Migrate to `ChatClientRequest`/`ChatClientResponse` |
| `adviseRequest(..., Map<String,Object>)` | `RequestResponseAdvisor` compatibility callback | Migrate to `BaseAdvisor.before(...)` or around-chain code |
| `adviseResponse(ChatResponse, Map)` | Legacy response callback | Use `BaseAdvisor.after(...)` or handle `ChatClientResponse` |
| `.context("app.key", value)` on request builder | Current context update style | Verify it does not overwrite prompt template variables |
| `.defaultAdvisors(...)` | Registration method still used in the new API | **Do not assume** the Advisor inside is already migrated |

**Do not rely on a single keyword** like `before` or `Advisor`. The same term can appear across multiple eras with different imports, parameter types, return types, and chain continuation calls.

## 3. Timeline of the Advisors API

| Era | Notable Design | How to Read Examples |
|---|---|---|
| **1.0 M2** | Separate `RequestAdvisor` and `ResponseAdvisor`, separate `Map` context; `StreamResponseMode` | Very old docs; do not copy signatures directly to GA |
| **1.0 M3** | `CallAroundAdvisor` and `StreamAroundAdvisor` replace the earlier API; context moves into `AdvisedRequest`/`AdvisedResponse` | Identify `around*` chains and `Advised*` DTOs |
| **1.0 M4/M5** | `RequestResponseAdvisor` still appears in Javadoc with `@Deprecated`, extending both around advisors | This is a **compatibility interface**, not the recommended API |
| **1.0.0 GA** | `CallAdvisor`, `StreamAdvisor`; `CallAdvisorChain`, `StreamAdvisorChain`; `ChatClientRequest`, `ChatClientResponse` | The modern API direction for custom Advisors |
| **1.1.x** | Built-in Advisors ecosystem continues using the GA API | Pick Javadoc matching patch version; watch memory and builders |
| **2.0–2.1** | Core advisor API remains `CallAdvisor`/`StreamAdvisor`; separate changes in tool calling, memory/session, and model messages | Do not assume upgrading Advisors automatically upgrades storage |
| **2.1.0** | Traditional `ChatMemory` and `MessageChatMemoryAdvisor` marked deprecated in favor of **Session Memory** | This is a **separate migration track**, not `RequestResponseAdvisor` renamed to Session Advisor |

**Historical detail to remember:** Spring AI docs state that `RequestAdvisor`/`ResponseAdvisor` were replaced starting in M3, yet M4/M5 Javadoc **still contains** `RequestResponseAdvisor` marked deprecated. There is no contradiction: the compatibility interface remained in milestone artifacts while the **recommended API for new code** had already changed. Compiling an M5 example on M5 **does not mean** it compiles on 1.0 GA.

### 3.1. Do Not Guess Version from Publication Year

A blog post published in 2025 might still use `1.0.0-M5` or an old snapshot. Instead of checking the date, inspect:

- Full import paths.
- Exact BOM/dependency versions.
- Method signatures and callback parameter types.
- Which milestone/release the Javadoc belongs to.
- Whether sample code carries `@Deprecated` annotations.
- Whether the chain method is `nextCall` or `nextAroundCall`.

## 4. Anatomy of RequestResponseAdvisor in M4/M5 Javadoc

Official Javadoc of **Spring AI 1.0.0-M4/M5** shows:

~~~java
// Historical signature illustration for recognizing legacy code,
// NOT Java code for Spring AI 2.1.
package org.springframework.ai.chat.client;

@Deprecated
public interface RequestResponseAdvisor
        extends CallAroundAdvisor, StreamAroundAdvisor {

    // Deprecated callbacks:
    AdvisedRequest adviseRequest(
        AdvisedRequest request, Map<String, Object> adviseContext);

    ChatResponse adviseResponse(
        ChatResponse response, Map<String, Object> adviseContext);

    Flux<ChatResponse> adviseResponse(
        Flux<ChatResponse> response, Map<String, Object> adviseContext);

    // Inherits/provides legacy around behavior:
    AdvisedResponse aroundCall(
        AdvisedRequest request, CallAroundAdvisorChain chain);

    Flux<AdvisedResponse> aroundStream(
        AdvisedRequest request, StreamAroundAdvisorChain chain);
}
~~~

This is an **illustrative signature summary from Javadoc**, omitting `default` modifiers, imports, and implementation bodies to aid **recognition** rather than compilation. Key markers to look for are `adviseRequest`/`adviseResponse` with a `Map` context, `AdvisedRequest`, `AdvisedResponse`, and `around*`.

Many old articles implemented `adviseRequest` to mutate the prompt string and `adviseResponse` to log or attach metadata. In the current API, applications choose:

- **`BaseAdvisor`:** relatively straightforward `before(ChatClientRequest, AdvisorChain)` and `after(ChatClientResponse, AdvisorChain)` logic.
- **`CallAdvisor`:** actively wraps `nextCall`, giving full control over the non-streaming path.
- **`StreamAdvisor`:** actively forwards `Flux<ChatClientResponse>`, observing errors/cancellations and individual chunks.
- **Both `CallAdvisor` and `StreamAdvisor`:** if endpoints use both `.call()` and `.stream()`.

Do not convert a legacy callback handling `ChatResponse` into one handling only `String`; doing so easily drops metadata, tool messages, or finish reasons.

## 5. Comparing Legacy and Current APIs

| Legacy Component | Spring AI 1.0 GA/2.1 | Migration Notes |
|---|---|---|
| `RequestResponseAdvisor` | `CallAdvisor` and/or `StreamAdvisor` | No one-to-one replacement of the same name |
| `RequestAdvisor` + `ResponseAdvisor` | `BaseAdvisor` or Advisor with chain | Clean separation of synchronous/streaming |
| `CallAroundAdvisor` | `CallAdvisor` | Renamed methods and changed DTO types |
| `StreamAroundAdvisor` | `StreamAdvisor` | Preserves `Flux` instead of buffering responses |
| `CallAroundAdvisorChain` | `CallAdvisorChain` | Continues via `nextCall(request)` |
| `StreamAroundAdvisorChain` | `StreamAdvisorChain` | Continues via `nextStream(request)` |
| `aroundCall(AdvisedRequest, ...)` | `adviseCall(ChatClientRequest, ...)` | Returns `ChatClientResponse` |
| `aroundStream(AdvisedRequest, ...)` | `adviseStream(ChatClientRequest, ...)` | Returns `Flux<ChatClientResponse>` |
| `AdvisedRequest` | `ChatClientRequest` | Holds built `Prompt` and `context` |
| `AdvisedResponse` | `ChatClientResponse` | Holds `ChatResponse` and `context` |
| `adviseRequest(..., Map)` | `BaseAdvisor.before(...)` or before `next*` | No separate Map parameter |
| `adviseResponse(...)` | `BaseAdvisor.after(...)` or after `next*` | For streams, account for finish/error/cancel |
| `StreamResponseMode` | No one-to-one equivalent | Redesign the streaming pipeline |
| Milestone `AdvisedRequest.updateContext(...)` | `ChatClientRequest.mutate().context(...).build()` | Use the version-appropriate builder API |
| `ChatResponse` at advisor boundary | `ChatClientResponse` | Access `chatResponse()` when needed; may be null |

**Look-alike warning:** `ChatClientResponse` is **not synonymous** with `ChatResponse`. `ChatResponse` is the model response object, whereas `ChatClientResponse` also carries the Advisor context. Constructing a `ChatClientResponse` while dropping `chatResponse` can break streaming or chaining.

## 6. Current API: CallAdvisor and StreamAdvisor

Two core interfaces in package `org.springframework.ai.chat.client.advisor.api`:

~~~java
// Abbreviated API contract per Spring AI 2.1.
public interface CallAdvisor extends Advisor {
    ChatClientResponse adviseCall(
        ChatClientRequest request,
        CallAdvisorChain chain);
}

public interface StreamAdvisor extends Advisor {
    Flux<ChatClientResponse> adviseStream(
        ChatClientRequest request,
        StreamAdvisorChain chain);
}

// To proceed to the next Advisor:
ChatClientResponse next = callChain.nextCall(request);
Flux<ChatClientResponse> chunks = streamChain.nextStream(request);
~~~

A new custom Advisor must execute **exactly one chain continuation** along its target path (unless business logic intentionally short-circuits or performs controlled retries):

- For `.call()`: `adviseCall` processes the full response.
- For `.stream()`: `adviseStream` processes a publisher, preserving order, terminal signals, and backpressure.
- `getName()` is used for identification and observability.
- `getOrder()` determines chain ordering; **lower values run earlier on the request** and later on the response path.

### 6.1. A Small, Safe Pass-Through Template

~~~java
import org.springframework.ai.chat.client.ChatClientRequest;
import org.springframework.ai.chat.client.ChatClientResponse;
import org.springframework.ai.chat.client.advisor.api.CallAdvisor;
import org.springframework.ai.chat.client.advisor.api.CallAdvisorChain;
import org.springframework.ai.chat.client.advisor.api.StreamAdvisor;
import org.springframework.ai.chat.client.advisor.api.StreamAdvisorChain;
import org.springframework.core.Ordered;

import reactor.core.publisher.Flux;

public final class TransparentAdvisor implements CallAdvisor, StreamAdvisor {

    @Override
    public String getName() {
        return "TransparentAdvisor";
    }

    @Override
    public int getOrder() {
        return Ordered.HIGHEST_PRECEDENCE + 100;
    }

    @Override
    public ChatClientResponse adviseCall(
            ChatClientRequest request, CallAdvisorChain chain) {
        return chain.nextCall(request);
    }

    @Override
    public Flux<ChatClientResponse> adviseStream(
            ChatClientRequest request, StreamAdvisorChain chain) {
        return chain.nextStream(request);
    }
}
~~~

Nothing here logs raw prompts, truncates messages, touches repositories, or buffers Flux. It is a clean starting point when migrating legacy code: **prove the chain works first, then port pieces of legacy logic one by one**.

### 6.2. Why You Cannot Just Rename `implements`

If you change:

~~~text
implements RequestResponseAdvisor
    ->
implements CallAdvisor
~~~

while keeping `adviseRequest(...)` or `aroundCall(...)`, the compiler finds no implementation of `adviseCall(ChatClientRequest, CallAdvisorChain)`. You must update **method signatures**, **DTO types**, **chain continuation calls**, **context handling**, **streaming behavior**, and **tests**.

## 7. Migrating Before/After Logic with BaseAdvisor

When a legacy Advisor mainly "reads/modifies the request before the model and reads the response after the model," `BaseAdvisor` in current Spring AI reduces boilerplate for both `call()` and `stream()`.

~~~java
import org.springframework.ai.chat.client.ChatClientRequest;
import org.springframework.ai.chat.client.ChatClientResponse;
import org.springframework.ai.chat.client.advisor.api.AdvisorChain;
import org.springframework.ai.chat.client.advisor.api.BaseAdvisor;

public final class AuditTagAdvisor implements BaseAdvisor {

    @Override
    public String getName() {
        return "AuditTagAdvisor";
    }

    @Override
    public int getOrder() {
        return 100;
    }

    @Override
    public ChatClientRequest before(
            ChatClientRequest request, AdvisorChain chain) {

        // Add metadata to Advisor context, NOT to the prompt.
        return request.mutate()
            .context("app.audit.tag", "memory-lesson")
            .build();
    }

    @Override
    public ChatClientResponse after(
            ChatClientResponse response, AdvisorChain chain) {

        // Pass-through only in this example; do not log content.
        return response;
    }
}
~~~

**This example uses the current `BaseAdvisor`, not the legacy `RequestResponseAdvisor`.** `before(...)` updates the request via `mutate()`, keeping the existing `Prompt` and context keys intact. When you need to edit the Prompt, use `ChatClientRequest`'s builder and replace `Prompt` intentionally; never rebuild it solely from `user text` and accidentally drop history/system/tool messages.

### 7.1. BaseAdvisor.after in Streaming Differs from Legacy Per-Chunk Callbacks

Per Spring AI 2.1, `BaseAdvisor` runs `before` logic on an appropriate scheduler and runs `after` for responses that have a finish reason (typically the final chunk). If a stream errors or is cancelled before a finish reason arrives, **`after` is not guaranteed to run**.

If legacy `adviseResponse(Flux<ChatResponse>, ...)` code:

- Logs or computes **per chunk** → use `StreamAdvisor` with Reactor `doOnNext`.
- Records error/cancel metrics → use `doOnError`/`doOnCancel`/`doFinally`.
- Observes the complete response → consider `ChatClientMessageAggregator` with a callback, checking RAM cost and error paths.
- Requires "always write memory at end of stream" → define an explicit policy for `complete/error/cancel`, rather than porting straight to `BaseAdvisor.after` assuming all paths execute it.

`BaseAdvisor` is convenient, but **it is not a drop-in automatic replacement for every semantic of RequestResponseAdvisor**.

## 8. Migrating aroundCall and aroundStream Directly

In the milestone API, an around-style Advisor might contain:

~~~java
// PSEUDOCODE USING OLD M3/M4/M5 NAMES; DOES NOT COMPILE ON GA.
AdvisedResponse aroundCall(
    AdvisedRequest request, CallAroundAdvisorChain chain) {
    return chain.nextAroundCall(request);
}

Flux<AdvisedResponse> aroundStream(
    AdvisedRequest request, StreamAroundAdvisorChain chain) {
    return chain.nextAroundStream(request);
}
~~~

In GA/2.1 API, replace with:

~~~java
@Override
public ChatClientResponse adviseCall(
        ChatClientRequest request, CallAdvisorChain chain) {
    return chain.nextCall(request);
}

@Override
public Flux<ChatClientResponse> adviseStream(
        ChatClientRequest request, StreamAdvisorChain chain) {
    return chain.nextStream(request);
}
~~~

Do not just copy the method bodies: in the new model, `ChatClientRequest.prompt()` accesses the constructed `Prompt`; `ChatClientRequest.context()` carries Advisor data; `ChatClientResponse.chatResponse()` may be null; and the new methods have completely different names.

**Crucial:** if migrated code calls the next chain and returns `Flux<ChatResponse>` from the new `adviseStream`, the return type will mismatch and context/metadata may be lost. Always forward `Flux<ChatClientResponse>`.

## 9. Migrating Advisor Context Without Overwriting Conversation ID

Across older APIs:

- 1.0 M2: a `Map<String,Object>` context was passed separately, sometimes treated as a mutable map.
- From M3 onward: context lived inside `AdvisedRequest`/`AdvisedResponse`, with update helpers creating a new map.
- GA/2.1: `ChatClientRequest.context()` and `ChatClientResponse.context()`; update requests via `request.mutate().context(key,value).build()`.

Current example when attaching a non-sensitive tag:

~~~java
ChatClientRequest enriched = request.mutate()
    .context("app.migration.source", "legacy-advisor")
    .build();

return chain.nextCall(enriched);
~~~

**Caution:** `request.context()` is not a global shared map and not a place for long-term memory storage. Per-conversation data belongs in a repository/session store, not in a mutable field on a singleton Advisor.

### 9.1. Prompt Template Variables Are a Different Namespace

~~~java
String result = chatClient.prompt()
    .user(u -> u.text("Explain {topic}")
        .param("topic", "ChatMemory"))
    .advisors(a -> a.param(
        ChatMemory.CONVERSATION_ID, conversationId))
    .call()
    .content();
~~~

`.user(...param("topic"...))` populates text template placeholders. `.advisors(a -> a.param(...))` passes **Advisor context** used by the Memory Advisor to identify the conversation. Migration must never mix up these two mechanisms.

### 9.2. Do Not Replace the Map and Drop Existing Keys

If you construct a brand-new `ChatClientRequest` containing only `Map.of("app.audit.tag", value)`, you can wipe out `ChatMemory.CONVERSATION_ID`, security markers, RAG filters, or state passed by other Advisors.

Prefer `request.mutate()` to update a single key. For sensitive data, never store raw user prompts or authorization tokens in Advisor context just for debugging.

## 10. Why Advisor Order Still Matters After Migration

~~~mermaid
sequenceDiagram
    participant C as ChatClient
    participant A as Advisor A (low order)
    participant M as Memory Advisor
    participant B as Advisor B (high order)
    participant L as ChatModel
    C->>A: ChatClientRequest
    A->>M: nextCall(request)
    M->>B: nextCall(with memory context)
    B->>L: Prompt
    L-->>B: ChatClientResponse
    B-->>M: Response
    M-->>A: Response
    A-->>C: Response
~~~

Spring AI sorts the chain by `getOrder()`: **lower values process the request earlier**, and process the response later. If two Advisors share the same order, their relative ordering is not guaranteed.

For example, if a legacy logging Advisor previously ran "after Memory Advisor" but receives a new order of `0` during migration, it may end up running **before memory is loaded**; logs or policies based on message count will produce different results.

Explicitly document "Advisor A must run before or after Advisor B" and test with a fake chain. Do not rely solely on argument order inside `defaultAdvisors(...)` to break ties when `getOrder()` is identical.

### 10.1. ToolCallingAdvisor Has an Internal Loop

In Spring AI 2.1, `ToolCallingAdvisor` is auto-registered with a default order near `HIGHEST_PRECEDENCE + 300` when tool calling is enabled. `MessageChatMemoryAdvisor` defaults to `HIGHEST_PRECEDENCE + 200`, meaning **outside the tool loop**.

A custom Advisor placed inside the tool loop may run multiple rounds for a single user turn. During migration, changing `order` can alter **metrics counts, Vector Store queries, or memory writes**. Do not arbitrarily shift the Memory Advisor's order to "keep every tool result" without checking whether the repository supports those message types.

## 11. Streaming: Upgrading Interfaces Without Breaking the Stream

A common anti-pattern appears when developers "port legacy response logic to the new API" by collecting the entire flux:

~~~java
// WRONG: downstream must wait for the model to finish before receiving the first chunk.
@Override
public Flux<ChatClientResponse> adviseStream(
        ChatClientRequest request, StreamAdvisorChain chain) {

    return chain.nextStream(request)
        .collectList()
        .flatMapMany(Flux::fromIterable);
}
~~~

It **still returns a Flux**, yet destroys the streaming experience.

Observation pattern without altering the response:

~~~java
@Override
public Flux<ChatClientResponse> adviseStream(
        ChatClientRequest request, StreamAdvisorChain chain) {

    return chain.nextStream(request)
        .doOnNext(chunk -> incrementChunkCounter())
        .doOnError(error -> recordErrorCategory(error))
        .doOnCancel(() -> recordCancelled())
        .doFinally(signal -> recordTerminalSignal(signal));
}
~~~

`incrementChunkCounter`, `recordErrorCategory`, `recordCancelled`, and `recordTerminalSignal` are **application-defined** telemetry callbacks, not Spring AI APIs. They must be lightweight, non-blocking, and avoid logging chat content.

### 11.1. Why Not Subscribe Manually?

~~~java
// WRONG: runs the publisher once to log and returns it for WebFlux to subscribe again.
Flux<ChatClientResponse> flux = chain.nextStream(request);
flux.subscribe(response -> logRawResponse(response));
return flux;
~~~

Two subscriptions can trigger **two model calls**, two tool executions, or two memory writes. Instead, **return the publisher** and use `doOnNext` or Reactor hooks to observe within the single subscription.

### 11.2. Error, Complete, and Cancel Differ

| Signal | Meaning | What to Preserve When Migrating |
|---|---|---|
| `onNext` | Another chunk of the response arrived | Do not reorder or drop chunks |
| `onComplete` | Publisher completed normally | Do not confuse with upstream cancellation caused by `take(n)` |
| `onError` | Provider/Advisor failed | Do not swallow errors into a fake completion |
| `cancel` | Downstream no longer wants more items | Do not treat as a model error or roll back unrelated side effects |

An `onErrorResume(ex -> Flux.empty())` can trick downstream into thinking the reply finished cleanly even though the model failed mid-stream. A `retry` wrapping all of `ChatClient.stream()` can re-invoke models/tools and write duplicate memory. When porting legacy code, **preserve the business contract**, not just make the Java compiler green.

## 12. Integrating New Advisors with Traditional ChatMemory

Migrating the Advisor interface does not mean rewriting history persistence from scratch. Example configuration combining `MessageChatMemoryAdvisor` with a modern custom Advisor:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class MemoryClientConfiguration {

    @Bean
    ChatMemory chatMemory(ChatMemoryRepository repository) {
        return MessageWindowChatMemory.builder()
            .chatMemoryRepository(repository)
            .maxMessages(12)
            .build();
    }

    @Bean
    ChatClient memoryClient(ChatModel model, ChatMemory chatMemory) {
        return ChatClient.builder(model)
            .defaultAdvisors(
                new TransparentAdvisor(),
                MessageChatMemoryAdvisor.builder(chatMemory).build()
            )
            .build();
    }
}
~~~

This configuration illustrates the **traditional ChatMemory** API, appropriate for projects on versions that still support it. In Spring AI **2.1.0**, `ChatMemory`, its repositories, and `MessageChatMemoryAdvisor` are deprecated; new projects should evaluate Session Memory.

Notes:

- `TransparentAdvisor` in Section 6 only forwards calls; it does not add, modify, or delete memory.
- `MessageWindowChatMemory.maxMessages(12)` caps at **12 messages**, not 12 turns or 12,000 tokens.
- `ChatMemoryRepository` must be the backend actually wired into this `ChatClient`. A declared repository bean that is not injected properly has no effect.
- Calling `ChatModel.call(Prompt)` directly bypasses Advisors configured on `ChatClient`.
- With multiple `ChatClient` beans, use explicit qualifiers/wiring so you do not accidentally invoke a client without memory.

### 12.1. Passing Conversation ID in Advisor Context

~~~java
import org.springframework.ai.chat.memory.ChatMemory;

String conversationId = "course:chat-017";

String answer = memoryClient.prompt()
    .user("My fake lesson marker is LESSON_MARKER_42.")
    .advisors(a -> a.param(
        ChatMemory.CONVERSATION_ID, conversationId))
    .call()
    .content();
~~~

`ChatMemory.CONVERSATION_ID` and `MemoryAdvisor.CONVERSATION_ID` share the same key value in 2.1 releases. `.advisors(a -> a.param(...))` is not a prompt template variable. Use an ID stable across turns and verify ownership/tenant permissions **before** the Memory Advisor reads history.

## 13. Do Not Confuse Advisor API Migration with Memory Storage Migration

~~~mermaid
flowchart LR
    A["Milestone API:<br/>RequestResponseAdvisor + AdvisedRequest"]
    A --> B["GA/2.x Advisors:<br/>CallAdvisor + StreamAdvisor"]
    C["ChatMemory + MessageChatMemoryAdvisor"] --> D["2.1 Session Memory:<br/>SessionAdvisors + SessionRepository"]
    B --> APP["Application ChatClient"]
    D --> APP
~~~

These are **two independent tasks**:

1. **Changing the Advisor API**: interfaces, methods, DTOs, chain calls, context, and Reactor behavior.
2. **Changing the memory mechanism**: moving from traditional message-storing `ChatMemoryRepository` to `SessionRepository` with event logs and context views, plus data migration.

A Spring AI 1.1 project can update custom Advisors to the GA API while continuing to use `MessageChatMemoryAdvisor`. Conversely, a Spring AI 2.1 project adopting Session Memory still fails to compile if custom code calls M5's `RequestResponseAdvisor`.

### 13.1. Session Memory Example on Spring AI 2.1

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.session.advisor.SessionAdvisors;

// chatModel and sessionService are preconfigured by the application.
ChatClient client = ChatClient.builder(chatModel)
    .defaultAdvisors(
        SessionAdvisors.builder(sessionService).build()
    )
    .build();

String answer = client.prompt()
    .user("Explain Session Memory.")
    .advisors(SessionAdvisors.session(sessionId))
    .call()
    .content();
~~~

`SessionAdvisors` in 2.1 builds `SessionMemoryAdvisor` and `SessionTurnAdvisor` with distinct responsibilities inside/outside the tool loop. This configuration requires the `spring-ai-session-advisor` module and a compatible `SessionRepository` backend; **do not** copy it into a 1.0-M5 project.

**Important:** Traditional ChatMemory and Session Memory use different storage models. Swapping beans or Advisor classes alone **does not** convert old conversation records into session event logs; you need a migration plan, authorization checks, retention, validation, and rollback.

## 14. Built-in Memory Advisor Changes Often Seen Alongside Legacy Code

An example can break **even without using RequestResponseAdvisor** because it relies on built-in APIs that changed.

| Clue | Impact | Migration Direction |
|---|---|---|
| `PromptChatMemoryAdvisor` | Removed along the Spring AI upgrade path | Use `MessageChatMemoryAdvisor` where supported or Session Memory on 2.1 |
| `MessageChatMemoryAdvisor` | Deprecated in 2.1, slated for removal in 3.0 | For new 2.1+ projects, prefer Session Memory |
| `ChatMemory.DEFAULT_CONVERSATION_ID` | Default constant removed | Pass explicit conversation ID on each request |
| `BaseChatMemoryAdvisor.getConversationId(context, defaultId)` | Old signature changed | Use version-specific `getConversationId(context)` |
| `MessageWindowChatMemory` | Windowing and eviction by message/turn | Test what remains in the view |
| `ChatMemoryRepository.saveAll(...)` | Overwrites the message list per ID | Do not treat as safe multi-request atomic append |
| `VectorStoreChatMemoryAdvisor` | Semantic memory via similarity, **not** sequential history | Verify `topK`, tenant filter, and embedding/index |
| `SessionAdvisors` | Feature of Session Memory 2.1+ | Use the right module and session configuration |

### 14.1. PromptChatMemoryAdvisor Was Not Merely Renamed

Legacy example:

~~~java
// Legacy: no longer a current built-in Advisor.
PromptChatMemoryAdvisor.builder(chatMemory).build();
~~~

A replacement within the ChatMemory family:

~~~java
MessageChatMemoryAdvisor.builder(chatMemory).build();
~~~

The two approaches **do not necessarily produce identical prompts**. Prompt-style advisors injected history into system prompt text; `MessageChatMemoryAdvisor` uses role-typed messages. Models/providers lacking support for certain roles or tool messages may behave differently. Test the emitted prompt and actual responses after migrating.

## 15. BOM and Version Alignment: Solving a Different Problem from API Fixes

Even after custom Advisors are rewritten correctly, mixed dependency versions can still cause:

- `ClassNotFoundException` or `NoSuchMethodError` at runtime.
- A symbol existing in Javadoc yet missing from the resolved JAR.
- Incompatible Spring Boot starter and Spring AI API modules.
- A RAG/vector/session extension pulled from a different release.
- A removed class brought back by forcing an old milestone artifact onto the new classpath, triggering API conflicts.

Systematic steps:

1. Pick the **target Spring AI version** per project policy.
2. Verify **resolved dependencies**, not just versions typed in build files.
3. Cross-check Javadoc for the exact version and package.
4. Align Spring AI artifacts via the BOM.
5. Ensure the Spring Boot/Java baseline is compatible with that version.
6. Do not arbitrarily force an M5 JAR into a GA/2.1 app just to keep `RequestResponseAdvisor`.

Maven dependency management example (intentional placeholder):

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.ai</groupId>
            <artifactId>spring-ai-bom</artifactId>
            <version>YOUR_SPRING_AI_VERSION</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
~~~

**The BOM does not rewrite source code.** For APIs with changed signatures, you must still update classes/methods and test.

### 15.1. Choosing the Right Extension Module

Some components are not automatically pulled in by core:

- `QuestionAnswerAdvisor` uses the vector store advisor module.
- `RetrievalAugmentationAdvisor` uses the RAG module.
- `SessionAdvisors` belongs to the session advisor module in 2.1.
- `Reactor Test` and `Mockito` are test-scoped dependencies when needed.

"Cannot find `QuestionAnswerAdvisor`" differs from "cannot find `RequestResponseAdvisor`": the former may be a missing module; the latter is a **milestone API replaced** in GA/2.x targets.

## 16. Modifying Prompts Without Losing ChatMemory History

In legacy code, `AdvisedRequest` represented prompts differently. In the current API, `ChatClientRequest.prompt()` holds the constructed `Prompt`. When modifying the Prompt, preserve:

- Existing `SystemMessage`/`UserMessage`/`AssistantMessage` entries.
- History just loaded by the Memory Advisor.
- Tool messages, media, and version-specific metadata.
- `ChatOptions` and Advisor context.
- Tenant/conversation keys so downstream Advisors do not misread them.

Example `BaseAdvisor` that appends instructions to the user message **without rebuilding the Prompt from scratch**:

~~~java
import org.springframework.ai.chat.client.ChatClientRequest;
import org.springframework.ai.chat.client.ChatClientResponse;
import org.springframework.ai.chat.client.advisor.api.AdvisorChain;
import org.springframework.ai.chat.client.advisor.api.BaseAdvisor;

public final class LearningHintAdvisor implements BaseAdvisor {

    @Override
    public String getName() {
        return "LearningHintAdvisor";
    }

    @Override
    public int getOrder() {
        return 150;
    }

    @Override
    public ChatClientRequest before(
            ChatClientRequest request, AdvisorChain chain) {

        var augmented = request.prompt().augmentUserMessage(
            "Answer clearly, explaining the Java example."
        );

        return request.mutate()
            .prompt(augmented)
            .build();
    }

    @Override
    public ChatClientResponse after(
            ChatClientResponse response, AdvisorChain chain) {
        return response;
    }
}
~~~

This is a structural example. Content from RAG/tools must not be blindly treated as system instructions. If your goal is only to attach internal metadata, add it to **advisor context** as in Section 7 instead of altering text sent to the model.

**Memory-wiping anti-pattern:**

~~~java
// WRONG: replaces the entire Prompt with only the current question's text.
Prompt replacement = new Prompt(
    request.prompt().getUserMessage().getText()
);
return request.mutate().prompt(replacement).build();
~~~

If memory was injected before this custom Advisor, this snippet strips out all history messages. The result looks like a memory persistence bug even though the repository still holds the data.

## 17. ChatClientResponse Is Not ChatResponse

An incorrect "quick port":

~~~java
// WRONG: CallAdvisor must return ChatClientResponse.
@Override
public ChatResponse adviseCall(
        ChatClientRequest request, CallAdvisorChain chain) {
    return chain.nextCall(request).chatResponse();
}
~~~

Correct:

~~~java
@Override
public ChatClientResponse adviseCall(
        ChatClientRequest request, CallAdvisorChain chain) {

    ChatClientResponse response = chain.nextCall(request);
    return response;
}
~~~

`ChatClientResponse` holds both the model response and Advisor context. `chatResponse()` can be null on certain special execution paths. Do not drop context/metadata, finish reasons, or tool-call messages when transforming responses.

### 17.1. Need to Observe the Complete Streaming Response?

Spring AI provides `ChatClientMessageAggregator` to **forward chunks** and invoke a callback with the aggregated result upon appropriate completion:

~~~java
import org.springframework.ai.chat.client.ChatClientMessageAggregator;
import reactor.core.publisher.Flux;

// Inside StreamAdvisor.adviseStream(...):
Flux<ChatClientResponse> upstream = chain.nextStream(request);

return new ChatClientMessageAggregator()
    .aggregateChatClientResponse(
        upstream,
        aggregated -> recordSafeAggregateMetrics(aggregated)
    );
~~~

`recordSafeAggregateMetrics` is application-supplied and should only record numeric telemetry; do not log raw completions. The aggregator uses RAM proportional to the collected stream and does not guarantee the callback runs if the upstream errors or cancels before completion.

## 18. Testing CallAdvisor with Mockito

Before wiring a real LLM, prove that the new custom Advisor **passes through the chain exactly once** and preserves the response:

~~~java
import static org.junit.jupiter.api.Assertions.assertSame;
import static org.mockito.Mockito.*;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.client.ChatClientRequest;
import org.springframework.ai.chat.client.ChatClientResponse;
import org.springframework.ai.chat.client.advisor.api.CallAdvisorChain;
import org.springframework.ai.chat.prompt.Prompt;

class TransparentAdvisorCallTest {

    @Test
    void passesThroughCallExactlyOnce() {

        ChatClientRequest request = ChatClientRequest.builder()
            .prompt(new Prompt("test"))
            .build();

        ChatClientResponse response = ChatClientResponse.builder()
            .build();

        CallAdvisorChain chain = mock(CallAdvisorChain.class);
        when(chain.nextCall(request)).thenReturn(response);

        ChatClientResponse result =
            new TransparentAdvisor().adviseCall(request, chain);

        assertSame(response, result);
        verify(chain, times(1)).nextCall(request);
        verifyNoMoreInteractions(chain);
    }
}
~~~

This tests the **Advisor interface contract**, not `ChatMemory` or an LLM provider. It catches migration bugs such as calling `nextCall` twice, skipping the chain, or dropping the response object.

### 18.1. Testing Context Before and After BaseAdvisor

For `AuditTagAdvisor` from Section 7:

1. Create a `ChatClientRequest` with a Prompt and a fake conversation ID in context.
2. Call `before(...)` with a mocked `AdvisorChain`.
3. Assert that `app.audit.tag` has the expected value.
4. Assert that the conversation ID key and original Prompt **remain intact**.
5. Call `after(...)` with a fake `ChatClientResponse` and assert pass-through.

Do not assert only `getName()` or `getOrder()`: real migration bugs frequently hide in **lost context during mutation**.

## 19. Testing StreamAdvisor with StepVerifier

A migrated `StreamAdvisor` must preserve chunk sequence and terminal signals. Example using `Mockito` with `reactor-test`:

~~~java
import static org.junit.jupiter.api.Assertions.assertSame;
import static org.mockito.Mockito.*;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.client.ChatClientRequest;
import org.springframework.ai.chat.client.ChatClientResponse;
import org.springframework.ai.chat.client.advisor.api.StreamAdvisorChain;
import org.springframework.ai.chat.prompt.Prompt;

import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

class TransparentAdvisorStreamTest {

    @Test
    void forwardsChunksInOrder() {
        ChatClientRequest request = ChatClientRequest.builder()
            .prompt(new Prompt("test"))
            .build();

        ChatClientResponse first = ChatClientResponse.builder()
            .build();
        ChatClientResponse second = ChatClientResponse.builder()
            .build();

        StreamAdvisorChain chain = mock(StreamAdvisorChain.class);
        when(chain.nextStream(request))
            .thenReturn(Flux.just(first, second));

        StepVerifier.create(
                new TransparentAdvisor().adviseStream(request, chain))
            .assertNext(item -> assertSame(first, item))
            .assertNext(item -> assertSame(second, item))
            .verifyComplete();

        verify(chain, times(1)).nextStream(request);
    }

    @Test
    void preservesErrorSignal() {
        ChatClientRequest request = ChatClientRequest.builder()
            .prompt(new Prompt("test"))
            .build();

        IllegalStateException failure =
            new IllegalStateException("fake upstream failure");

        StreamAdvisorChain chain = mock(StreamAdvisorChain.class);
        when(chain.nextStream(request))
            .thenReturn(Flux.error(failure));

        StepVerifier.create(
                new TransparentAdvisor().adviseStream(request, chain))
            .expectErrorSatisfies(error ->
                assertSame(failure, error))
            .verify();
    }
}
~~~

Add cancellation tests using `Flux.never()` and `StepVerifier.thenCancel()` when the Advisor holds state or cleanup logic. For real streaming, also verify `chatResponse() == null`, finish reasons, tool messages, metadata, subscription count, and backpressure.

**Note:** Passing unit tests only prove the local contract. They do not verify that a provider supports certain roles/streaming or that memory was actually persisted. Integration tests remain necessary.

## 20. Integration Testing with ChatMemory and RAG

A test without paid LLM calls can use a fake `ChatModel` and an in-memory repository:

1. Build a `ChatClient` with `MessageChatMemoryAdvisor` alongside the migrated custom Advisor.
2. Send turn A containing a fake marker `LESSON_MARKER_42` and a fixed conversation ID.
3. Read `chatMemory.get(id)` to verify the user message was saved.
4. Send turn B with the **same ID**.
5. Have the fake model record roles/message text **in the test environment only** to assert that turn B's prompt contains the fact from A.
6. Send turn C with a different ID and assert no marker from A leaks.
7. Add `LearningHintAdvisor` with varying orders and confirm it does not wipe history.
8. Test `.stream()` under complete/error/cancel, reading back from the repository to compare actual state.
9. When tool calling is active, confirm that default memory outside the tool loop stores only user + final assistant per Spring AI 2.1 policy.
10. When `QuestionAnswerAdvisor` is present, verify tenant RAG filters and prevent duplicate document injection into message history.

### 20.1. Evaluating Both Cost and Consistency

If migration causes an Advisor to execute multiple times inside the tool loop, Vector Store queries and token usage can climb. A custom `retry` Advisor placed in the wrong position can re-call models/tools and trigger side effects. Also, `ChatMemoryRepository.saveAll(...)` in the traditional API overwrites the message list per ID; **two concurrent requests with the same ID can suffer lost updates** without coordination.

Therefore, regression tests must include **concurrent same-ID requests**, write-step timeouts, stream cancellations, and DELETE happening while an assistant response is still in progress.

## 21. Diagnostic Table When Legacy Code Fails

| Symptom | Possible Cause | How to Fix |
|---|---|---|
| `Cannot resolve symbol RequestResponseAdvisor` | Milestone code on GA/2.x | Use `CallAdvisor`/`StreamAdvisor` or `BaseAdvisor` |
| `Cannot resolve symbol AdvisedRequest` | Old DTO replaced | `ChatClientRequest` and `prompt()` |
| `Cannot resolve symbol AdvisedResponse` | Old DTO replaced | `ChatClientResponse` |
| `adviseRequest(...) does not override` | Compatibility API signature | `BaseAdvisor.before(...)` or `adviseCall(...)` |
| `nextAroundCall` does not exist | New chain API | `nextCall` |
| `nextAroundStream` does not exist | New chain API | `nextStream` |
| `Flux<ChatResponse>` return type mismatch | Stream expects response wrapper | Use `Flux<ChatClientResponse>` |
| `.call()` runs logic but `.stream()` does not | Implements `CallAdvisor` only | Add `StreamAdvisor` or use `BaseAdvisor` |
| Stream emits only when finished | `collectList`/`reduce` | Keep pass-through `Flux` |
| Single request calls model twice | Manual `subscribe` or full-chain retry | Single subscription; idempotent retry |
| Model "forgets" after migration | Rebuilt Prompt from user text only | Preserve history, roles, and context |
| Missing conversation ID error | Memory API requires explicit ID | Pass `MemoryAdvisor.CONVERSATION_ID` |
| `PromptChatMemoryAdvisor` unresolved | Built-in class removed | Use version-appropriate Message Memory / Session Memory |
| Session code not found | Project on 1.x or missing module | Upgrade version / add matching module |
| Compiles but runtime throws `NoSuchMethodError` | Spring AI artifacts mismatched | Align BOM and inspect resolved dependency tree |
| Tool details missing from JDBC memory | Default tool loop / memory or repository message-type limits | Store selective summary or use Session Memory |
| Context key disappears | Reconstructed request/map from scratch | Use `request.mutate()` and test key retention |
| Logs expose user content | Copied `SimpleLoggerAdvisor` raw request logging | Log metrics with redaction; never log prompts |

**Do not fix by merely "adding an import":** if a class was removed in the target version, you must change the API. If the code compiles yet runtime memory is wrong, trace **Advisor → Prompt → Repository** to isolate the fault.

## 22. Layered Migration Workflow

### 22.1. Lock Down the Baseline

Record the **resolved versions** of Spring AI/BOM, Spring Boot, Java, `ChatClient` beans, custom Advisors, `getOrder()`, ChatMemory storage, and `call/stream` flows. Add a two-turn test to establish baseline behavior before editing.

### 22.2. Migrate Each Custom Advisor

1. Choose `CallAdvisor`, `StreamAdvisor`, or `BaseAdvisor` based on business needs.
2. Update method signatures and chain continuation calls.
3. Replace legacy DTOs with `ChatClientRequest` and `ChatClientResponse`.
4. Preserve context keys, Prompt roles, options, and metadata.
5. Do not silently change `getOrder()` or shift position relative to the tool loop.
6. Do not turn streams into batches, swallow errors, or duplicate subscriptions.
7. Replace raw content logging with redacted telemetry.
8. Write Mockito/StepVerifier tests for call, stream, error, and cancel.
9. Run `ChatClient` integration tests with a fake model and memory.
10. Add regression tests for concurrency, DELETE, multi-tenancy, and cost.

### 22.3. Migrate Built-in Memory When the Version Requires It

If moving to Spring AI 2.1+, plan `ChatMemory` → `Session Memory` separately. Review session IDs, event logs, active views, compaction, repository schemas, and data migration. Do not treat compiling custom Advisors as confirmation that legacy data migrated cleanly.

### 22.4. Rollback-Capable Deployment

Use staging/canary deployments and track repository errors, model call counts, tokens, latency, index queries, and history mismatch rates. Before rolling back, verify whether **data/event schemas** written by the new release are compatible with the older binary; rolling back code does not automatically revert storage.

## 23. Hands-On Exercises

### Exercise A — Identify Each API Generation

Classify these three snippets:

~~~java
// A: milestone compatibility, deprecated
class A implements RequestResponseAdvisor {
    // adviseRequest(...) / adviseResponse(...)
}

// B: milestone around-call
class B implements CallAroundAdvisor {
    // aroundCall(AdvisedRequest, CallAroundAdvisorChain)
}

// C: GA/2.x API
class C implements CallAdvisor {
    // adviseCall(ChatClientRequest, CallAdvisorChain)
}
~~~

**Passing criteria:** state the generation, import, and signature differences accurately; explain why A and B must not be copied into a Spring AI 2.1 application.

### Exercise B — Rewrite TransparentAdvisor

Implement both current interfaces, testing with Mockito and StepVerifier. Start as pure pass-through, then add metrics without touching raw content.

**Passing criteria:** chain runs the exact expected number of times, items/chunks stay intact, and errors/cancellations are not masked.

### Exercise C — Migrate Before/After Callbacks

Take a legacy `adviseRequest/adviseResponse` snippet that only attaches an audit tag and migrate it to `BaseAdvisor.before/after`. Verify `Prompt` and conversation ID are preserved.

**Passing criteria:** request context gains the new tag while history and system messages remain intact.

### Exercise D — Find the "Forgetting" Bug from Prompt Reconstruction

Write an Advisor that intentionally uses `new Prompt(request.prompt().getUserMessage().getText())`. Run a two-turn test with a fake marker, then fix it using `request.prompt().augmentUserMessage(...)`.

**Passing criteria:** pinpoint the exact line causing memory loss; do not blame the repository when data is still stored.

### Exercise E — Streaming Migration

Replace `collectList()` and manual `subscribe()` with pass-through Reactor hooks. Verify early first-chunk delivery, ordering, and error/cancel propagation.

**Passing criteria:** no double subscriptions, no fake completions, and no unexpected duplicate tool calls.

### Exercise F — Choose Memory APIs by Version

Compare three projects running `1.0.0-M5`, `1.1.x`, and `2.1.x`. Propose how to use `MessageChatMemoryAdvisor`, `PromptChatMemoryAdvisor`, `ChatMemory.DEFAULT_CONVERSATION_ID`, and `SessionAdvisors` without mixing artifacts or signatures.

**Passing criteria:** separate Advisor interface migration from storage migration; include conversation ID tests, legacy data handling, and a rollback plan.

### Self-Check Questions

1. Which package did `RequestResponseAdvisor` belong to in M4/M5?
2. Why did M5 Javadoc still contain `RequestResponseAdvisor` despite it being deprecated?
3. Which interfaces does Spring AI 1.0 GA use for call and stream?
4. What method did `CallAroundAdvisorChain.nextAroundCall` change to?
5. What replaced `AdvisedRequest` and `AdvisedResponse`?
6. Why are `ChatResponse` and `ChatClientResponse` not interchangeable?
7. When should you use `BaseAdvisor` instead of implementing `StreamAdvisor` directly?
8. Why does `collectList()` break the streaming experience?
9. What can happen to a Memory Advisor if you manually `subscribe()` a second time?
10. How does `getOrder()` affect request vs. response ordering?
11. Why must you not rebuild a `Prompt` from user text alone after a Memory Advisor?
12. Does `.user().param(...)` replace `MemoryAdvisor.CONVERSATION_ID`?
13. Which built-in Chat Memory APIs were deprecated starting in Spring AI 2.1?
14. Does `SessionRepository` share the same storage model as `ChatMemoryRepository`?
15. Why does aligning the BOM version not make M5 code automatically compile on GA?
16. How can you test a new Advisor without calling a paid LLM?
17. Why can placing an Advisor inside the tool loop increase cost?
18. When rolling back, what must be checked besides the Java binary?

## 24. Summary

Recognize examples using **`RequestResponseAdvisor` and legacy Advisor APIs** through the combination of **imports, signatures, DTOs, chain methods, and dependency versions** — never rely solely on blog dates or the word `Advisor`.

- 1.0 M2: `RequestAdvisor` and `ResponseAdvisor`.
- Subsequent milestones: `CallAroundAdvisor`/`StreamAroundAdvisor` and `AdvisedRequest`/`AdvisedResponse`; `RequestResponseAdvisor` remained as a deprecated compatibility interface in M4/M5.
- From **1.0.0 GA**: `CallAdvisor`, `StreamAdvisor`, `ChatClientRequest`, `ChatClientResponse`, `nextCall`, and `nextStream`.
- `BaseAdvisor` suits simple before/after callbacks; streaming must preserve `Flux` semantics, error/cancel signals, and single subscriptions.
- From **2.1.0**, moving from traditional `ChatMemory` to Session Memory is **a separate effort**, affecting storage, history, and context views.

In **SPRING_AI_MEMORY_ADVISORS**, a successful migration means more than zero compile errors: it must preserve **conversation IDs, user/tenant authorization, history data, Advisor ordering, streaming lifecycle, repository consistency, token budgets, and logging safety**.

### References

- [Spring AI 2.1 — Advisors API](https://docs.spring.io/spring-ai/reference/api/advisors.html): `CallAdvisor`/`StreamAdvisor`, `BaseAdvisor`, execution order, and breaking change history.
- [Spring AI 1.0.0-M4 — RequestResponseAdvisor Javadoc](https://docs.spring.io/spring-ai/docs/1.0.0-M4/api/org/springframework/ai/chat/client/RequestResponseAdvisor.html): deprecated interface and legacy callbacks.
- [Spring AI 1.0.0-M5 — RequestResponseAdvisor Javadoc](https://docs.spring.io/spring-ai/docs/1.0.0-M5/api/org/springframework/ai/chat/client/RequestResponseAdvisor.html): evidence that the compatibility interface remained in milestones.
- [Spring AI 1.0.0-M5 — CallAroundAdvisorChain](https://docs.spring.io/spring-ai/docs/1.0.0-M5/api/org/springframework/ai/chat/client/advisor/api/CallAroundAdvisorChain.html): `nextAroundCall(AdvisedRequest)`.
- [Spring AI 2.1 — ChatClient](https://docs.spring.io/spring-ai/reference/api/chatclient.html): `call`/`stream` API, Advisor context, and prompts.
- [Spring AI 2.1 — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): `MessageChatMemoryAdvisor`, windowing, conversation ID, and deprecation.
- [Spring AI 2.1 — Session Memory](https://docs.spring.io/spring-ai/reference/api/session.html): event log, active view, and migration.
- [Spring AI 2.1 — Session + ChatClient](https://docs.spring.io/spring-ai/reference/api/session/chat-client.html): `SessionAdvisors` and Session lifecycle.
- [Spring AI — Upgrade Notes](https://docs.spring.io/spring-ai/reference/upgrade-notes.html): breaking changes for memory and tool calling.
- [Spring AI — Custom Advisors](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/advisors/custom.html): implementing `BaseAdvisor` and streaming aggregators.
- [Project Reactor — Flux API](https://projectreactor.io/docs/core/release/api/reactor/core/publisher/Flux.html): error, cancellation, and subscriber semantics.
- [Spring Framework — Ordered](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/core/Ordered.html): `getOrder()` rules.
