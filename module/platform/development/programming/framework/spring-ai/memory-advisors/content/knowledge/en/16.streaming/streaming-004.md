# Role of MessageAggregator or ChatClientMessageAggregator by Version

> **Chapter:** Streaming  
> **Module:** SPRING_AI_MEMORY_ADVISORS  
> **Context:** Managing conversational context in Spring AI using `ChatMemory`, `ChatMemoryRepository`, Advisors attached to `ChatClient`, and optional memory from `VectorStore`. When streaming answers, response pieces must be properly merged for memory persistence, error observation, token control, privacy, and consistency.  
> **Target version:** Spring AI **2.0.x**, Java **17+**, Reactor `Flux`. This lesson includes a comparison table for pre-2.0 code and notes for Spring AI 2.1.x; check your active dependencies before copying imports.

## 1. Why Aggregate Responses While the Model Is Streaming?

In a synchronous `ChatClient.prompt().call()`, the application receives the complete answer. With `.stream()`, the model emits **multiple small pieces (chunks)** over a `Flux`. Example answer:

```text
Chunk 1: "Spring AI "
Chunk 2: "ChatMemory "
Chunk 3: "retains conversation context."

Complete result: "Spring AI ChatMemory retains conversation context."
```

If **each chunk** is saved as a separate `AssistantMessage` in `ChatMemoryRepository`, memory ends up with three fragmented messages instead of one answer; `MessageWindowChatMemory` may evict earlier context prematurely, and subsequent turns break structurally. If only the **last chunk** is kept, memory loses the beginning. If you concatenate text manually with `StringBuilder` without accounting for tool calls, metadata, or multiple generations, the merged result can also be wrong.

Spring AI provides **aggregation** utilities to observe a complete response while still allowing chunks to pass through to the user:

- `MessageAggregator`: operates on **`Flux<ChatResponse>`** at the `ChatModel` layer.
- `ChatClientMessageAggregator`: operates on **`Flux<ChatClientResponse>`** at the `ChatClient`/Advisor layer (introduced in Spring AI **2.0**).

In this lesson, **"aggregating" does not mean "saving memory"**. An aggregator merely produces an aggregated result and invokes a callback; saving to a repository, rejecting invalid responses, or recording business states belongs to the Advisor or service.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish `ChatResponse` from `ChatClientResponse` and pick the right aggregator class.
2. Know the package/module and method changes when upgrading Spring AI 1.x to 2.0.x.
3. Use an aggregator **without collapsing the client stream into a single response**.
4. Explain how a memory Advisor aggregates the answer before writing to `ChatMemory`.
5. Test complete, empty, error, cancel, tool calls, and retry scenarios without accidentally storing private content.

## 2. Distinguishing the Model Layer and ChatClient Layer

Spring AI has two response types that are frequently confused:

| Type | Package | What data does it hold? | Typical source |
| --- | --- | --- | --- |
| `ChatResponse` | `org.springframework.ai.chat.model` | `Generation`, `AssistantMessage`, model metadata/usage | `chatModel.stream(prompt)` |
| `ChatClientResponse` | `org.springframework.ai.chat.client` | `ChatResponse` plus the Advisor chain's `context` map | `chain.nextStream(request)` or `chatClient.prompt().stream().chatClientResponse()` |

**`ChatClientResponse` is not just an alias for `ChatResponse`.** It wraps the model response and carries context shared across Advisors. Therefore, the aggregation APIs at the two layers take different input and callback types.

```mermaid
flowchart LR
    USER["User request"] --> CLIENT["ChatClient / StreamAdvisor chain"]
    CLIENT --> MODEL["ChatModel.stream(prompt)"]
    MODEL --> M["Flux&lt;ChatResponse&gt;<br/>chunks"]
    M --> A["MessageAggregator<br/>model layer"]
    A --> C["Flux&lt;ChatResponse&gt;<br/>still streaming"]
    CLIENT --> CR["Flux&lt;ChatClientResponse&gt;<br/>includes advisor context"]
    CR --> B["ChatClientMessageAggregator<br/>ChatClient layer"]
    B --> OUT["Flux&lt;ChatClientResponse&gt;<br/>still streaming"]
    A -. "Final callback" .-> AC["Aggregated ChatResponse"]
    B -. "Final callback" .-> BC["Aggregated ChatClientResponse"]
```

> The diagram separates two **abstraction levels**; it does not mean applications should chain both aggregators sequentially per request. When using `ChatClient` with a standard memory Advisor, you **do not need to add an extra aggregator just to make memory work**.

## 3. Version Compatibility Table: Which Class, Which Method?

Spring AI evolved its aggregation APIs across releases. As confirmed in the **2.0 Upgrade Notes**, `aggregateChatClientResponse` was split out from `MessageAggregator`.

| Branch | `MessageAggregator` | Aggregation at ChatClient layer | Action needed |
| --- | --- | --- | --- |
| Early Spring AI 1.0 milestones | Previously had methods for `AdvisedResponse` like `aggregateAdvisedResponse` | Milestone-dependent, not the 2.0 API | Check Javadoc for the **exact tag**; do not copy milestone examples into 2.0 |
| Spring AI 1.x **before 2.0 refactor** | `org.springframework.ai.chat.model.MessageAggregator`; besides `aggregate`, also had `aggregateChatClientResponse` in corresponding versions | Went through `MessageAggregator` | Update method call sites when upgrading |
| **Spring AI 2.0.x** | `org.springframework.ai.chat.model.MessageAggregator` in module **`spring-ai-model`**; keeps `aggregate(Flux<ChatResponse>, Consumer<ChatResponse>)` | Class **`org.springframework.ai.chat.client.ChatClientMessageAggregator`**, method `aggregateChatClientResponse(...)` | Update class/import when aggregating `ChatClientResponse` |
| **Spring AI 2.1.x** | Both aggregator layers remain distinct | `ChatClientMessageAggregator` remains in the API | Review streaming parts and Session Memory changes; do not mechanically apply old memory write assumptions |

**`MessageAggregator`'s package stayed the same in 2.0**, while the owning artifact/module moved from `spring-ai-client-chat` to **`spring-ai-model`**. If your project uses a Spring AI starter and matching BOM version, related modules are resolved via the dependency graph; never mix 1.x and 2.x jars to "fix" import errors.

### 3.1. Migrating Legacy Code to Spring AI 2.0.x

**Old — in versions that exposed this method on `MessageAggregator`:**

```java
// Legacy code, NOT the Spring AI 2.0.x API.
import org.springframework.ai.chat.model.MessageAggregator;

new MessageAggregator()
        .aggregateChatClientResponse(chatClientResponses, aggregationHandler);
```

**New — Spring AI 2.0.x:**

```java
import org.springframework.ai.chat.client.ChatClientMessageAggregator;

new ChatClientMessageAggregator()
        .aggregateChatClientResponse(chatClientResponses, aggregationHandler);
```

Both variables above must have matching types. Example initialized from a configured `ChatClient`:

```java
Flux<ChatClientResponse> chatClientResponses = chatClient.prompt()
        .user("Hello")
        .advisors(a -> a.param(
                ChatMemory.CONVERSATION_ID, conversationId))
        .stream()
        .chatClientResponse();

Consumer<ChatClientResponse> aggregationHandler = complete -> {
    // Only inspect necessary metadata after aggregation.
};
```

This is a **signature illustration**; a full example with imports and response handling callback appears in Section 5. Assume `chatClient` and `conversationId` exist; `ChatMemory.CONVERSATION_ID` is only needed when the client uses a memory advisor. Importantly, **do not** switch `MessageAggregator` to `ChatClientMessageAggregator` when your input is still `Flux<ChatResponse>`.

### 3.2. Common Build Errors After Upgrading

| Error | Likely Cause | Fix |
| --- | --- | --- |
| `cannot find symbol: aggregateChatClientResponse` on `MessageAggregator` | Using old class with Spring AI 2.0 | Switch to `ChatClientMessageAggregator` |
| `incompatible types: Flux<ChatResponse>` vs `Flux<ChatClientResponse>` | Mixing model layer and ChatClient layer | Use `MessageAggregator.aggregate` for `ChatResponse` |
| Import `ChatClientMessageAggregator` does not exist | Wrong Spring AI module/version, or still on 1.x | Check BOM and actual version; never mix artifacts |
| Code uses `AdvisedResponse` or `aggregateAdvisedResponse` | Copied from old milestone APIs | Migrate to `ChatClientResponse` and 2.0 APIs |
| Stream yields no result in callback | Not subscribed, or hit error/cancel | Understand reactive lifecycle; check errors/completion |

## 4. MessageAggregator: Merging Flux<ChatResponse> at the ChatModel Layer

Spring AI 2.0.x signature:

```java
// org.springframework.ai.chat.model.MessageAggregator
Flux<ChatResponse> aggregate(
        Flux<ChatResponse> fluxChatResponse,
        Consumer<ChatResponse> onAggregationComplete);
```

Applications use this utility when calling `chatModel.stream(prompt)` **directly**, such as managing streaming tool calls manually or producing a final summary for metrics.

```java
import java.util.function.Consumer;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.model.MessageAggregator;
import org.springframework.ai.chat.prompt.Prompt;
import reactor.core.publisher.Flux;

// chatModel and prompt come from the application.
Flux<ChatResponse> chunks = chatModel.stream(prompt);

Consumer<ChatResponse> onComplete = complete -> {
    if (complete == null || complete.getResult() == null) {
        return;
    }
    String content = complete.getResult().getOutput().getText();
    // Only observe length; do not log full user content.
    System.out.println("Aggregated text characters: "
            + (content == null ? 0 : content.length()));
};

Flux<ChatResponse> forwarded = new MessageAggregator()
        .aggregate(chunks, onComplete);

// Return forwarded to the HTTP/SSE adapter that subscribes.
// DO NOT subscribe a second time just to trigger aggregation.
```

**Meaning:** `forwarded` **remains a `Flux<ChatResponse>`**. Users still see chunks incrementally. The `onComplete` callback receives one aggregated `ChatResponse` after the source stream completes normally per contract. It does not collapse the `Flux` elements into a single emission for the client.

Do not call `blockLast()` inside a production WebFlux event loop. In console/test examples, `blockLast()` can wait for a stream; in reactive APIs, return the `Flux` and let the HTTP layer subscribe.

## 5. ChatClientMessageAggregator: Merging Advisor Flux<ChatClientResponse>

Spring AI 2.0.x signature:

```java
// org.springframework.ai.chat.client.ChatClientMessageAggregator
Flux<ChatClientResponse> aggregateChatClientResponse(
        Flux<ChatClientResponse> chatClientResponses,
        Consumer<ChatClientResponse> aggregationHandler);
```

You use this utility inside `StreamAdvisor.adviseStream` or a `ChatClient.stream().chatClientResponse()` flow when you need to observe both the final result **and** the Advisor context.

### 5.1. Service Example Using ChatClient

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.ChatClientMessageAggregator;
import org.springframework.ai.chat.client.ChatClientResponse;
import org.springframework.ai.chat.memory.ChatMemory;
import reactor.core.publisher.Flux;

// chatClient is already configured with model + suitable advisors.
String conversationId = "tenant7:user42:thread9";

Flux<ChatClientResponse> chunks = chatClient.prompt()
        .user("Explain the role of MessageAggregator.")
        .advisors(a -> a.param(
                ChatMemory.CONVERSATION_ID, conversationId))
        .stream()
        .chatClientResponse();

Flux<ChatClientResponse> forwarded =
        new ChatClientMessageAggregator()
                .aggregateChatClientResponse(chunks, complete -> {
                    if (complete.chatResponse() == null
                            || complete.chatResponse().getResult() == null) {
                        return;
                    }
                    var output = complete.chatResponse()
                            .getResult().getOutput();
                    String text = output.getText();
                    System.out.println("Final answer chars: "
                            + (text == null ? 0 : text.length()));
                });

// Pass forwarded to the subscriber/chunk renderer.
```

To read **context** entries added by Advisors, the callback can access `complete.context()` with keys defined by your application or Advisors. However, **never log the entire context**: it may hold retrieval payloads, memory, or tool data.

`.stream().chatClientResponse()` differs from `.stream().chatResponse()`: the first preserves the wrapper and Advisor context, whereas the second returns only `ChatResponse`. Choose your aggregator class based on the **actual type** of the `Flux`.

### 5.2. StreamAdvisor Example Observing the Completed Response

The following snippet focuses on aggregation for metrics, **without writing memory itself**:

```java
package com.example.learning.advisor;

import java.util.function.IntConsumer;
import org.springframework.ai.chat.client.ChatClientRequest;
import org.springframework.ai.chat.client.ChatClientResponse;
import org.springframework.ai.chat.client.ChatClientMessageAggregator;
import org.springframework.ai.chat.client.advisor.api.StreamAdvisor;
import org.springframework.ai.chat.client.advisor.api.StreamAdvisorChain;
import reactor.core.publisher.Flux;

public final class StreamLengthAdvisor implements StreamAdvisor {

    private final IntConsumer completedLength;

    public StreamLengthAdvisor(IntConsumer completedLength) {
        this.completedLength = completedLength;
    }

    @Override
    public String getName() {
        return "StreamLengthAdvisor";
    }

    @Override
    public int getOrder() {
        return 100;
    }

    @Override
    public Flux<ChatClientResponse> adviseStream(
            ChatClientRequest request, StreamAdvisorChain chain) {

        Flux<ChatClientResponse> chunks = chain.nextStream(request);

        return new ChatClientMessageAggregator()
                .aggregateChatClientResponse(chunks, complete -> {
                    if (complete == null
                            || complete.chatResponse() == null
                            || complete.chatResponse().getResult() == null) {
                        return;
                    }

                    String text = complete.chatResponse()
                            .getResult().getOutput().getText();
                    completedLength.accept(
                            text == null ? 0 : text.length());
                });
    }
}
```

Registration:

```java
ChatClient client = ChatClient.builder(chatModel)
        .defaultAdvisors(new StreamLengthAdvisor(
                length -> metrics.recordCompletedLength(length)))
        .build();
```

`metrics` is a hypothetical application component, **not part of Spring AI**. Tests should verify that the callback only records metrics for responses aggregated per contract. If your application also uses `MessageChatMemoryAdvisor`, do not call `memory.add` again inside this callback, as that risks saving the same turn twice.

## 6. What Can and Cannot an Aggregator Do?

| Capability | Aggregator's Responsibility? | Notes |
| --- | --- | --- |
| Merge text chunks of a streaming response | **Yes** | Aggregated result follows version semantics |
| Keep forwarding stream chunks downstream | **Yes** | Does not turn the stream into a single item |
| Read the completed response in a callback | **Yes** | Useful for metrics/logging/after-advice |
| Preserve `ChatClientResponse.context()` at Advisor layer | **Yes, via wrapper** | Use `ChatClientMessageAggregator` |
| Write to `ChatMemoryRepository` | **Does not perform automatically** | Memory Advisor or app must write |
| Guarantee empty answers are never saved | **No** | Validate content separately |
| Retry the model on provider error | **No** | Needs retry policy and idempotency |
| Recover all chunks after client cancel | **No** | Stream may be incomplete |
| Guarantee tool/role event order across all providers | **No** | Depends on payload and aggregator version |
| Turn a `Flux` into an infinitely shared hot stream | **No** | Follows Reactor subscription rules |

**Note:** aggregation typically merges parts of `AssistantMessage` and metadata rather than a naive `String.join`. Some providers emit token usage or finish reason in a separate chunk; verify aggregated results **per provider and version**, never assuming every chunk carries complete metadata.

## 7. Reactive Lifecycle: When Does the Callback Run?

A `Flux` generally begins executing only when a **subscriber** attaches. For a standard stream, four terminal states are observable:

```mermaid
stateDiagram-v2
    [*] --> CREATED: Create Flux
    CREATED --> SUBSCRIBED: Subscriber attaches
    SUBSCRIBED --> EMITTING: Receive chunk
    EMITTING --> EMITTING: More chunks
    EMITTING --> COMPLETED: onComplete
    EMITTING --> FAILED: onError
    EMITTING --> CANCELLED: cancel
    SUBSCRIBED --> COMPLETED: Empty stream
    COMPLETED --> [*]
    FAILED --> [*]
    CANCELLED --> [*]
```

| Outcome | Any chunks? | Guaranteed final response in aggregation callback? | What the app must do |
| --- | --- | --- | --- |
| `onComplete` after multiple chunks | Yes | Callback runs per contract if data suffices to aggregate | Validate response/text before accepting |
| `onComplete` with `Flux.empty()` | No | **Must not assume** a useful assistant message exists | Record `EMPTY` state at business layer |
| `onError` | Possibly partial | **No**: do not assume final callback ran | Track error and memory state |
| `cancel` (user closes SSE/HTTP) | Possibly partial | **No**: cannot be treated as a complete response | Record `CANCELLED`, avoid saving partial as complete |
| Retry/re-subscribe on same `Flux` | May re-call model | Not a default replay-cache behavior | Idempotency and model call limits |

**An aggregator is a single-stream observation helper, not a transaction manager.** Even after a text chunk reaches the user, the model or repository can still fail before the turn finishes. Never report success merely because the callback observed a few characters.

### 7.1. Observing Stream Termination Without Leaking Content

```java
import reactor.core.publisher.Flux;
import reactor.core.publisher.SignalType;

// requestId is generated by the service and contains no PII.
Flux<String> response = chatClient.prompt()
        .user(question)
        .advisors(a -> a.param(
                ChatMemory.CONVERSATION_ID, conversationId))
        .stream()
        .content()
        .doOnError(ex -> audit.recordFailure(requestId, ex.getClass().getSimpleName()))
        .doFinally(signal -> {
            if (signal == SignalType.ON_COMPLETE) {
                audit.recordTermination(requestId, "COMPLETE");
            }
            else if (signal == SignalType.CANCEL) {
                audit.recordTermination(requestId, "CANCEL");
            }
            else if (signal == SignalType.ON_ERROR) {
                audit.recordTermination(requestId, "ERROR");
            }
        });
```

`audit` is a custom application service, **not a Spring AI API**. Never log `ex.getMessage()` blindly, as provider exceptions can include prompts, URLs, metadata, or sensitive info. `ON_COMPLETE` only tells you the publisher ended normally—it **does not prove** data committed to every repository.

### 7.2. Avoid Subscribing Twice

Wrong pattern:

```java
Flux<ChatResponse> chunks = chatModel.stream(prompt);

chunks.subscribe(chunk -> logChunk(chunk)); // First subscription
return chunks;                               // HTTP layer subscribes a second time
```

With a cold publisher, each subscription can trigger **a separate model request**, increasing cost, producing divergent answers, and duplicating memory writes. Never call `subscribe()` just to observe; attach `doOnNext`, `doOnError`, `doFinally`, or an aggregator onto **one unified pipeline** and let the HTTP adapter manage subscription.

When streaming chunks over SSE/HTTP, slow or blocking side-effect callbacks on the stream path add latency. Keep callbacks lightweight, bound queues, and offload blocking DB/metric operations to a dedicated scheduler.

## 8. Combining MessageChatMemoryAdvisor with ChatClientMessageAggregator

In Spring AI 2.0.x, `MessageChatMemoryAdvisor` typically performs:

1. In **before**: loads existing messages by `ChatMemory.CONVERSATION_ID` and writes the current USER message to memory.
2. When streaming down to the model: passes `Flux<ChatClientResponse>` through **`ChatClientMessageAggregator`**.
3. Once an aggregated response arrives: runs **after** to append the assistant output to `ChatMemory`.

```mermaid
sequenceDiagram
    participant UI as UI/SSE subscriber
    participant Advisor as MessageChatMemoryAdvisor
    participant Memory as ChatMemory
    participant Agg as ChatClientMessageAggregator
    participant LLM as Model
    UI->>Advisor: Stream request + conversationId
    Advisor->>Memory: get + add(USER)
    Advisor->>LLM: nextStream
    LLM-->>Agg: Chunk 1
    Agg-->>UI: Chunk 1
    LLM-->>Agg: Chunk 2
    Agg-->>UI: Chunk 2
    LLM-->>Agg: onComplete
    Agg->>Advisor: Aggregated ChatClientResponse
    Advisor->>Memory: add(ASSISTANT)
    Note over Memory: Saving assistant depends on result and repository
```

**Prerequisite:** every request using a memory advisor must supply a valid conversation ID whose ownership was verified by the backend:

```java
ChatMemory memory = MessageWindowChatMemory.builder()
        .maxMessages(10)
        .build();

ChatClient client = ChatClient.builder(chatModel)
        .defaultAdvisors(
                MessageChatMemoryAdvisor.builder(memory).build())
        .build();

Flux<String> answer = client.prompt()
        .user("What did I study in the previous lesson?")
        .advisors(a -> a.param(
                ChatMemory.CONVERSATION_ID, conversationId))
        .stream()
        .content();
```

**You do not need to call an aggregator manually** just for `MessageChatMemoryAdvisor` to work: the Advisor already contains a streaming pipeline. Adding another aggregator in your service is **only appropriate** when you need separate metrics or observability; never use a second callback to save the same turn into memory again.

### 8.1. Why Might a USER Message Remain When Streaming Fails?

`before()` usually writes USER **before the model begins generating output**. If the publisher errors or the client disconnects mid-stream, the final aggregation callback may never run, leaving ASSISTANT unsaved. Thus the window can hold an "orphaned" USER message.

Suppose memory is nearly full:

```text
Before: SYSTEM | U1 A1 | U2 A2
In stream before(): append U3
After eviction: SYSTEM | U2 A2 | U3
Stream fails: no complete A3
```

Even a failed request can trigger eviction of U1/A1. **Never call `memory.clear(conversationId)` to roll back**: that wipes the entire conversation. If the product requires saving only successful USER/ASSISTANT pairs, use a turn-based commit workflow or a stateful session/event store with ordering coordination—an aggregator **does not provide** this on its own.

### 8.2. Which Assistant Output Gets Saved to Memory?

Aggregation produces a response at the ChatClient layer; the Advisor decides how to extract output from `ChatResponse` to add to `ChatMemory`. Behaviors to test:

- An empty response or zero generations may produce no new assistant entry.
- An existing `AssistantMessage` with blank text might still be persisted; do not assume the aggregator filters it automatically.
- Tool calls or media may have empty text yet carry crucial payloads; do not rely solely on `getText().isBlank()` when tools or multimodal outputs are enabled.
- Some legacy repositories do not fully persist tool-call messages; the aggregator cannot overcome repository serialization limits.
- When multiple generations exist, define a candidate-selection policy for UI and memory.

## 9. Tool Calling: More Than String Concatenation

During a tool-calling round, the model may stream **argument fragments** across multiple chunks before forming a complete tool call. Doing this manually:

```java
StringBuilder text = new StringBuilder();
chunkStream.doOnNext(chunk ->
        text.append(chunk.getResult().getOutput().getText()));
```

fails to reconstruct fields like tool call ID, function name, JSON argument chunks, and finish state. For tool execution, use `ToolCallingAdvisor` or `ToolCallingManager` per your version's API, alongside aggregation built for that response structure.

| Scenario | Appropriate Layer | Notes |
| --- | --- | --- |
| Calling `ChatModel.stream(prompt)` directly and managing tool loop | `MessageAggregator` + check `ChatResponse.hasToolCalls()` | Must manage prompts/tool results, retries, and state |
| Using `ChatClient`, managing tool loop externally | `ChatClientMessageAggregator` with `chatClientResponse()` | Preserves Advisor context; avoid duplicate auto-execution |
| Letting Spring AI manage default tool loop | `ToolCallingAdvisor` | Usually **no need** to write a custom aggregator |
| Default memory advisor attached | `MessageChatMemoryAdvisor` outside the tool loop | Memory usually saves only USER and final ASSISTANT |

**Per 2.0 documentation**, `MessageChatMemoryAdvisor` defaults to `Ordered.HIGHEST_PRECEDENCE + 200`, while `ToolCallingAdvisor` defaults to `HIGHEST_PRECEDENCE + 300`. Thus memory sits **outside** the tool loop, normally storing only the final user/assistant exchange rather than intermediate tool events. Reordering memory inside the loop only makes sense when both repository and workflow fully support tool messages.

Newer releases implement more sophisticated aggregation for **content parts** and tool-call argument deltas. For example, Spring AI 2.1 Javadocs describe merging by content-block index; therefore, a naive custom text-joining aggregator easily diverges from library behavior. **Check the Javadoc for your exact release tag** if your app needs faithful replay of tool calls, reasoning, or multimodal content.

## 10. ChatModel, ChatClient, or Session Memory?

Not every streaming request needs the same aggregation layer:

| Architecture | Observed Data | Suitable Utility | How Memory Is Saved |
| --- | --- | --- | --- |
| Direct `ChatModel` | `ChatResponse` from model | `MessageAggregator` | Custom logic or no storage |
| `ChatClient` with custom `StreamAdvisor` | `ChatClientResponse` with context | `ChatClientMessageAggregator` | Managed by Advisor/service |
| `ChatClient` with `MessageChatMemoryAdvisor` | Request/response flow with ChatMemory | **Advisor uses aggregator internally** | `ChatMemoryRepository` receives turns per policy |
| `ChatClient` with `VectorStoreChatMemoryAdvisor` | Semantic memory retrieval/write via vector store | Depends on Advisor pipeline | Not automatically equivalent to chronological chat history |
| Spring AI **2.1.x Session Memory** | Session events and history view | Session Advisors have dedicated streaming mechanics | Manages event log/compaction per Session Memory contract |

Starting in Spring AI **2.1.0**, legacy `ChatMemory`, `ChatMemoryRepository`, and `MessageChatMemoryAdvisor` are marked **deprecated** in favor of **Session Memory**. Still, choosing between `MessageAggregator` and `ChatClientMessageAggregator` **depends on the `Flux` type**—which is orthogonal to which memory API you adopt.

In designs with a Vector Store, an aggregated response **does not mean** all embeddings are indexed or all memory is consistent; vector store writes have their own error states, indexing lag, and deletion rules. Never use an aggregation callback as proof that "everything is persisted."

## 11. Testing Aggregators Without Calling a Real Model

Unit tests for aggregators can use `Flux.just(...)` to simulate chunks. No API keys, model connections, or SSE endpoints are required.

### 11.1. JUnit 5 + Reactor StepVerifier for MessageAggregator

Example creating two `ChatResponse` chunks, each holding part of the text:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.List;
import java.util.concurrent.atomic.AtomicReference;
import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.model.Generation;
import org.springframework.ai.chat.model.MessageAggregator;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

class ModelAggregatorTest {

    @Test
    void forwardsChunksAndBuildsFullResponse() {
        ChatResponse part1 = new ChatResponse(
                List.of(new Generation(new AssistantMessage("Hel"))));
        ChatResponse part2 = new ChatResponse(
                List.of(new Generation(new AssistantMessage("lo"))));

        AtomicReference<ChatResponse> aggregate = new AtomicReference<>();
        Flux<ChatResponse> forwarded = new MessageAggregator()
                .aggregate(Flux.just(part1, part2), aggregate::set);

        // Both chunks are still emitted downstream.
        StepVerifier.create(forwarded)
                .expectNextCount(2)
                .verifyComplete();

        assertNotNull(aggregate.get());
        assertNotNull(aggregate.get().getResult());
        assertEquals("Hello",
                aggregate.get().getResult().getOutput().getText());
    }
}
```

**Test conditions:** verified against the Spring AI 2.0.x API with plain-text chunks. This is not sufficient for tool calls, media, reasoning, or usage metadata. In real deployments, reproduce your provider's exact chunk format to verify the aggregator merges that provider's payloads properly.

### 11.2. Testing the ChatClientResponse Wrapper

`ChatClientMessageAggregator` operates on the wrapper carrying `context`. You can verify the callback receives the expected **aggregated response type** without a real `ChatClient`:

```java
import java.util.List;
import java.util.Map;
import java.util.concurrent.atomic.AtomicReference;
import org.springframework.ai.chat.client.ChatClientMessageAggregator;
import org.springframework.ai.chat.client.ChatClientResponse;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.model.Generation;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

ChatResponse a = new ChatResponse(
        List.of(new Generation(new AssistantMessage("Spring "))));
ChatResponse b = new ChatResponse(
        List.of(new Generation(new AssistantMessage("AI"))));

Flux<ChatClientResponse> source = Flux.just(
        new ChatClientResponse(a, Map.of("requestId", "test-001")),
        new ChatClientResponse(b, Map.of("requestId", "test-001")));

AtomicReference<ChatClientResponse> finalResponse = new AtomicReference<>();
Flux<ChatClientResponse> observed =
        new ChatClientMessageAggregator()
                .aggregateChatClientResponse(source, finalResponse::set);

StepVerifier.create(observed)
        .expectNextCount(2)
        .verifyComplete();

assertNotNull(finalResponse.get());
assertNotNull(finalResponse.get().chatResponse());
assertEquals("Spring AI",
        finalResponse.get().chatResponse()
                .getResult().getOutput().getText());
```

When adding this test to a project, place assertions inside a `@Test` method. `requestId` is **application-added metadata** in this example's context—not auto-generated by Spring AI. To verify how context accumulates across multiple Advisors, run an integration test over the real chain instead of inferring from synthetic wrappers.

### 11.3. Recommended Test Matrix

| Case | Simulated Stream | Expected Behavior to Verify |
| --- | --- | --- |
| Single chunk | `Flux.just(c1)` | Forwards 1 chunk; callback receives matching response |
| Multiple text chunks | `Flux.just(c1,c2,c3)` | Forwards exact chunk count; aggregated text matches |
| Empty response | `Flux.empty()` | Do not treat as a complete assistant reply; check version behavior |
| With `onError` | `Flux.concat(Flux.just(c1), Flux.error(error))` | Downstream sees error; never records final success |
| Client cancels subscription | `Flux.never()` with cancel check | Never reports completed when incomplete |
| Duplicate subscription | Two subscribers on same cold publisher | Catches risk of calling the model twice |
| Multiple generations | Provider returns multiple candidates | Preserves structure without cross-merging candidates |
| Streaming tool-call arguments | Partial tool call chunks | Retains complete ID and JSON arguments |
| Metadata/usage on last chunk | Finish reason/token usage only in final chunk | Aggregates accurately per provider/version |
| Concurrent requests | Two conversation IDs | No mixing of callbacks, context, or content across requests |
| Memory advisor | Complete stream and query `ChatMemory.get` | Single complete turn per version behavior |
| Memory + stream cancel | Cancel mid-stream then query memory | Does not assume final ASSISTANT exists |

**Right evaluation criterion:** distinguish *chunks emitted* from *assistant messages stored in `ChatMemory`*. A 100-chunk stream should count as **one logical reply** once successfully aggregated, rather than 100 conversation turns.

## 12. Designing SSE and Retries Without Triggering Two Model Calls

A REST controller streaming text can directly return a `Flux<String>`, letting the Spring WebFlux/SSE adapter subscribe once:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.http.MediaType;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Flux;

@RestController
class LearningStreamController {
    private final ChatClient chatClient;

    LearningStreamController(ChatClient chatClient) {
        this.chatClient = chatClient;
    }

    @GetMapping(value = "/learning/stream",
            produces = MediaType.TEXT_EVENT_STREAM_VALUE)
    Flux<String> stream(
            @RequestParam String question,
            @RequestParam String threadId) {

        // Illustrates streaming mechanics. Production MUST authenticate the user,
        // verify thread permissions, and resolve canonical conversationId server-side.
        String conversationId = threadId;

        return chatClient.prompt()
                .user(question)
                .advisors(a -> a.param(
                        ChatMemory.CONVERSATION_ID, conversationId))
                .stream()
                .content();
    }
}
```

**This controller example is intentionally minimal**, not a production-safe endpoint. In real systems, never use a client-supplied `threadId` directly as the conversation ID before authenticating and verifying ownership. Move authorization into the service layer and stream only after verifying user–tenant–thread access.

Furthermore, never call `subscribe()` manually and then return the same `Flux`. To count chunks, use `doOnNext` with a per-request counter; to aggregate for length logging, use an aggregator at the **appropriate layer**. Never write individual chunks to the repository.

### 12.1. What If the Network Drops and the Browser Retries?

Suppose the first attempt emitted 30 chunks and then SSE disconnected. A new HTTP request may call the model again. There is no guarantee the new generation matches the old one or that the provider did not bill the first attempt.

To manage this:

- Assign a **`requestId`/`turnId`** per logical turn, **distinct** from `conversationId`.
- Track state **`PENDING / SUCCEEDED / FAILED / CANCELLED`** by `requestId`.
- Never treat two identical question strings as necessarily the same logical request.
- Enforce retry/backoff limits, timeouts, and cost budgets.
- If the app supports resume, build a bounded event buffer/replay store with a cursor. Aggregators are **not SSE replay buffers**.
- When a memory advisor wrote USER before stream failure, retries must handle deduplication and mark/recover failed turns per business rules.

A shared `ChatMemoryRepository` across multiple instances does not automatically serialize read–modify–write cycles for the same conversation. If two requests arrive concurrently, coordinate by ID (queues, optimistic concurrency, transactions, or appropriate distributed locks)—do not expect an aggregator to prevent lost updates.

## 13. Privacy, Context, and Resource Cost During Aggregation

The callback sees the **complete response**, sometimes carrying tool arguments, retrieved documents, or provider metadata. It can hold far more sensitive information than a single short chunk.

**Observability principles:**

- Log only the Advisor name, anonymized `requestId`, duration, chunk count, and character/token counts when truly needed.
- Never log raw `ChatClientResponse.toString()` in production: the wrapper can contain `context` with internal payloads.
- Never put full answers into metric labels; cardinality and PII exposure risks escalate.
- If saving full transcripts for the product, use an access-controlled/retention-governed event store, not `ChatMemory` or ad-hoc aggregator callbacks.
- With `VectorStoreChatMemoryAdvisor`, semantic memory is indexed separately: clearing short-term `ChatMemory` **does not automatically delete** vector documents.
- When results contain tool calls, media, or reasoning, ensure policies govern whether those parts may be stored.

**Token budgets and resources:**

An aggregator must accumulate enough state to produce the final result. For very long answers or multi-part outputs, evaluate memory footprint and per-subscription lifetime. Avoid stacking redundant `collectList()`, `StringBuilder`, and parallel aggregators on the same stream unnecessarily: you will keep **multiple copies** of the answer in RAM.

When the provider returns token usage or finish reason, read them from the aggregated response **when present**; never assume `text.length()` equals token count. Track input/output tokens and model call counts via supported provider/observability APIs, combined with embedding costs when using vector memory.

## 14. Common Errors and Diagnostics

| Symptom | Common Cause | Fix |
| --- | --- | --- |
| `ChatClientMessageAggregator` import missing | Using Spring AI 1.x or wrong module | Check BOM, classpath, and upgrade notes |
| `MessageAggregator.aggregateChatClientResponse` fails to compile | Using Spring AI 2.0+ after method moved | Switch to `ChatClientMessageAggregator` |
| `aggregate` rejects Flux generic type | Passing `ChatClientResponse` into `ChatResponse` API or vice versa | Match aggregator class to input type |
| User only receives one message at the end | App called `collectList()`/`reduce()` before HTTP response | Forward chunks; aggregate via out-of-band callback |
| Callback is never invoked | Not subscribed, hit error/cancel, or empty stream | Inspect Reactor signals; never assume success |
| Model is called twice | Subscribed to source twice | Build one unified pipeline and one primary subscriber |
| Memory contains dozens of assistant messages | Writing each chunk to `ChatMemory` | Save only final message via Advisor or proper commit logic |
| Memory missing final assistant after cancel | USER saved before model, stream never completed | Manage turn state; do not assume automatic rollback |
| Malformed tool arguments or missing ID | Concatenating text manually instead of using aggregator/tool APIs | Use version-supported tool calling mechanics |
| Full text present yet usage is 0 | Provider omitted usage or placed it elsewhere | Check metadata/version/model; do not fabricate estimates |
| Logs expose conversation data | Callback logged raw response/context | Log minimal metadata and apply masking/retention |
| Two users see each other's memory | Shared conversation ID, missing ownership check | Canonicalize ID per tenant/user/thread and enforce ACL |

## 15. Practice Exercises

**Scenario:** A Java tutor uses `ChatClient.stream()` to stream real-time text. It attaches `MessageChatMemoryAdvisor` keeping the last 10 messages, a custom Advisor recording answer length, and occasionally invokes tools to fetch study data.

1. Given a stream emitting chunks `"I "`, `"am "`, `"learning Spring AI"`. Explain why saving each chunk as an `AssistantMessage` is wrong and what the expected aggregated result is.
2. Write two declarations: one for `Flux<ChatResponse>` from `ChatModel` and one for `Flux<ChatClientResponse>` from `ChatClient`. Pick the right aggregator for each.
3. A Spring AI 1.x project has `new MessageAggregator().aggregateChatClientResponse(...)`. Update the code/imports for 2.0.x without changing the `Flux` type.
4. Write a `StreamAdvisor` using `ChatClientMessageAggregator` to measure the character count of the final response; record only the metric without saving the raw answer.
5. Suppose a stream emits `onError` after two chunks. Why must the aggregation callback not be treated as proof of successful persistence? Under what policy should you inspect memory after an error?
6. Suppose the frontend/controller manually subscribes and then returns the same `Flux` to the HTTP adapter. Explain the double-model-call risk and fix the pipeline.
7. When a stream contains tool-call argument deltas, why can't you simply concatenate `getText()` to decide which tool to run?
8. Design tests distinguishing `COMPLETE`, `ERROR`, `CANCEL`, `EMPTY`, and multiple generations; in which cases must you test against a real repository backend?
9. With two tenants sharing a `ChatClient`, how will you issue conversation IDs, prevent leakage, and enforce cost/retention limits?

**Check answers 1–3:** the complete answer is "I am learning Spring AI", requiring one complete `AssistantMessage` in memory rather than three chunks; `MessageAggregator.aggregate(...)` takes `Flux<ChatResponse>`; `ChatClientMessageAggregator.aggregateChatClientResponse(...)` takes `Flux<ChatClientResponse>` starting in Spring AI 2.0.x.

## 16. Production Readiness Checklist

- [ ] Verified exact Spring AI version and module containing the aggregator.
- [ ] Identified whether input is `Flux<ChatResponse>` or `Flux<ChatClientResponse>`.
- [ ] Not calling `aggregateChatClientResponse` on `MessageAggregator` in 2.0.x.
- [ ] Not collapsing chunk streams into a single item when UI expects streaming.
- [ ] Single primary subscription path; never calling the model twice just to observe.
- [ ] Not writing individual chunks as `AssistantMessage` records.
- [ ] Distinguishing aggregated responses from responses actually saved to memory.
- [ ] Tested `COMPLETE`, `ERROR`, `CANCEL`, `EMPTY`, and tool/media outputs.
- [ ] Conversation IDs scoped by tenant/user/thread and authorized server-side.
- [ ] Idempotency and concurrent-request coordination per conversation.
- [ ] Logging/metrics do not expose prompts, context, or tool arguments.
- [ ] Token budget and cost controls covering retries, tools, and RAG.
- [ ] Verified repository behavior, retention, and memory/vector deletion per policy.

## 17. References and Version Notes

Official sources for API changes and streaming behavior:

- [Spring AI 2.0 — Upgrade Notes: Message Aggregator Refactoring](https://docs.spring.io/spring-ai/reference/2.0/upgrade-notes.html)
- [Spring AI 2.0 — Advisors API, StreamAdvisor + ChatClientMessageAggregator example](https://docs.spring.io/spring-ai/reference/2.0/api/advisors.html)
- [Spring AI 2.0.1 — MessageAggregator Javadoc](https://docs.spring.io/spring-ai/docs/2.0.1/api/org/springframework/ai/chat/model/MessageAggregator.html)
- [Spring AI 2.0.1 — ChatClientMessageAggregator Javadoc](https://docs.spring.io/spring-ai/docs/2.0.1/api/org/springframework/ai/chat/client/ChatClientMessageAggregator.html)
- [Spring AI 1.0.0-M5 — Historical MessageAggregator Javadoc](https://docs.spring.io/spring-ai/docs/1.0.0-M5/api/org/springframework/ai/chat/model/MessageAggregator.html)
- [Spring AI 2.0 — ChatClient streaming, chatClientResponse() and ChatResponse](https://docs.spring.io/spring-ai/reference/2.0/api/chatclient.html)
- [Spring AI — ChatModel Tool Calling, MessageAggregator example](https://docs.spring.io/spring-ai/reference/api/tools/chatmodel-tool-calling.html)
- [Spring AI 2.0 — ToolCallingAdvisor, using ChatClientMessageAggregator](https://docs.spring.io/spring-ai/reference/2.0/api/tools/tool-calling-advisor.html)
- [Spring AI — Chat Memory: Legacy API and Session Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html)
- [Spring AI — Session Memory and Streaming](https://docs.spring.io/spring-ai/reference/api/session/chat-client.html)
- [Project Reactor — Flux reference](https://projectreactor.io/docs/core/release/reference/coreFeatures/flux.html)

**Upgrade note:** in Spring AI 2.1.x, legacy `ChatMemory` and `MessageChatMemoryAdvisor` APIs are marked deprecated in favor of Session Memory. However, this **does not merge the two aggregator classes into one**: you must still distinguish model-layer `ChatResponse` from Advisor-layer `ChatClientResponse`. For models emitting indexed content parts or tool-call deltas, consult the Javadoc for your exact tag to understand detailed merging rules.

**Conclusion:** `MessageAggregator` and `ChatClientMessageAggregator` both solve **merging streaming parts into one complete response for observation/processing**, yet operate on **two different data types**. Specifically since Spring AI **2.0**, `aggregateChatClientResponse` lives on `ChatClientMessageAggregator`. Aggregation alone does not write memory, guarantee retry/cancel safety, or replace authorization and commit policies. Let Advisors manage context persistence or design a controlled persistence workflow.


