# Calling the Next Element with nextCall or nextStream

An **Advisor** in Spring AI can inspect requests, add context, enforce conditions, record operational telemetry, or process responses. When multiple Advisors are registered on **ChatClient**, they form a **processing chain (Advisor Chain)**. The exact point where an Advisor decides whether to forward the request to the next element is the **nextCall(request)** call for synchronous flows, or **nextStream(request)** for streaming flows.

In the **SPRING_AI_MEMORY_ADVISORS** module, this chain is especially important because **MessageChatMemoryAdvisor** needs to inject history from **ChatMemory** and **ChatMemoryRepository** into the prompt before ChatModel runs, and then persist new messages afterward. Advisors that retrieve context from a **Vector Store**, record metrics, or enforce cost and privacy controls can also participate in the chain. Execution order directly determines what data each Advisor sees and how responses return to the application.

This lesson belongs to the **Advisor Chain** chapter. It focuses on **calling the next element with nextCall or nextStream**, understanding data types, before/after ordering, Flux lifecycles, how to write Advisors, and bugs caused by improper forwarding.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **CallAdvisor** and **StreamAdvisor**, along with their respective chains.
2. Explain accurately what **nextCall(ChatClientRequest)** and **nextStream(ChatClientRequest)** do, accept, and return.
3. Trace request/response execution order when multiple Advisors have different **getOrder()** values.
4. Write a custom Advisor that observes or transforms requests while properly forwarding the chain.
5. Understand the difference between a single **ChatClientResponse** and a streaming **Flux<ChatClientResponse>**.
6. Combine custom Advisors with **MessageChatMemoryAdvisor** and other Advisors without accidentally duplicating work.
7. Handle exceptions, cancellation, retries, and backpressure appropriately for each flow type.
8. Design Advisor order tests and performance monitoring without leaking conversation content.

Prerequisites: Java, object-oriented programming, basic ChatClient usage, and introductory Reactive Streams/Reactor knowledge for the streaming section.

## 2. What Is an Advisor Chain?

Instead of stuffing every task into a single ChatClient wrapper, Spring AI lets you compose multiple Advisors so each component handles one concern: memory, document retrieval, metrics, request validation, or prompt adjustment.

~~~mermaid
sequenceDiagram
    participant C as ChatClient
    participant A as Advisor A (order 10)
    participant B as Advisor B (order 20)
    participant M as ChatModel
    C->>A: ChatClientRequest
    Note over A: before A
    A->>B: nextCall(request)
    Note over B: before B
    B->>M: nextCall(request)
    M-->>B: ChatClientResponse
    Note over B: after B
    B-->>A: return response
    Note over A: after A
    A-->>C: ChatClientResponse
~~~

When every Advisor calls forward, the intuitive mental model is **A wraps B, and B wraps ChatModel**. Requests travel from outside to inside; responses unwind from inside to outside. Spring AI adds a final element responsible for calling `ChatModel`, so your code does not need to write a "model-calling advisor" for standard flows.

Example of two Advisors running sequentially:

~~~text
ChatClient
  A.before
    B.before
      ChatModel.call
    B.after
  A.after
Return result
~~~

This model applies to synchronous requests. With streaming, rather than waiting for one complete `ChatClientResponse`, the chain returns a **Flux** so response signals propagate back through the Advisors once the stream is subscribed to.

## 3. Core Data Types and Interfaces

Representative interfaces in Spring AI 1.x and 2.0 live in package **org.springframework.ai.chat.client.advisor.api**.

~~~java
public interface Advisor extends Ordered {
    String getName();
}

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

public interface CallAdvisorChain extends AdvisorChain {
    ChatClientResponse nextCall(ChatClientRequest request);
    List<CallAdvisor> getCallAdvisors();
}

public interface StreamAdvisorChain extends AdvisorChain {
    Flux<ChatClientResponse> nextStream(ChatClientRequest request);
    List<StreamAdvisor> getStreamAdvisors();
}
~~~

The snippet above summarizes **signatures relevant to this lesson**; you do not redefine library interfaces yourself. When implementing, use the types provided by your Spring AI dependency.

| Component | Meaning |
|---|---|
| **ChatClientRequest** | ChatClient request prepared to travel down the chain; holds prompt and Advisor context |
| **ChatClientResponse** | ChatClient-level response that Advisors can observe or transform |
| **CallAdvisor** | Handles a non-streaming request inside **adviseCall(...)** |
| **CallAdvisorChain** | Advances the synchronous branch via **nextCall(...)** |
| **StreamAdvisor** | Handles the streaming branch inside **adviseStream(...)** |
| **StreamAdvisorChain** | Advances the streaming branch via **nextStream(...)** |
| **getOrder()** | Determines Advisor priority/order; smaller numbers run earlier on the request path |
| **getName()** | Identifying Advisor name, useful for observability and diagnostics |

**Do not confuse the two response layers:** inside a `StreamAdvisor`, you work with **Flux<ChatClientResponse>**; when calling **chatClient.prompt().stream().content()**, application code typically receives a **Flux<String>** mapped from those responses. Their reactive properties are related, but their data types differ.

## 4. nextCall: Forwarding a Single Synchronous Call

Inside **adviseCall(...)**, we call:

~~~java
ChatClientResponse response = chain.nextCall(request);
~~~

Its meaning has three steps:

1. Pass the current **ChatClientRequest** to the next Advisor in the **CallAdvisor** branch.
2. Let the next element do its work; at the end of the chain, the model is invoked.
3. Receive the **ChatClientResponse** and optionally process it further before returning it upstream.

Minimal code pattern for a pass-through intermediate Advisor:

~~~java
@Override
public ChatClientResponse adviseCall(
        ChatClientRequest request,
        CallAdvisorChain chain) {

    return chain.nextCall(request);
}
~~~

For a normal request, **calling nextCall exactly once** is the predictable choice. If you skip calling it, you stop the chain at the current Advisor; that Advisor must intentionally handle the request and produce a **valid ChatClientResponse**, otherwise the client lacks an expected result. If you call it multiple times, downstream steps can run repeatedly, increasing model cost or duplicating memory writes.

### 4.1. An Advisor Wrapping the Next Element

~~~java
@Override
public ChatClientResponse adviseCall(
        ChatClientRequest request,
        CallAdvisorChain chain) {

    beforeRequest(request);

    ChatClientResponse response = chain.nextCall(request);

    afterResponse(response);
    return response;
}
~~~

This expresses "around advice" in programming. **beforeRequest** runs before downstream elements; **afterResponse** runs only if **nextCall** returns normally. If downstream throws an exception, statements after `nextCall` will not run unless you use appropriate **try/catch/finally** blocks.

### 4.2. Transforming the Request Before Forwarding

An Advisor can build a new request from the original via **mutate()**, change the prompt, and forward the new request:

~~~java
import org.springframework.ai.chat.client.advisor.api.CallAdvisor;
import org.springframework.ai.chat.client.advisor.api.CallAdvisorChain;
import org.springframework.ai.chat.client.advisor.api.ChatClientRequest;
import org.springframework.ai.chat.client.advisor.api.ChatClientResponse;

public final class ExplanationStyleAdvisor implements CallAdvisor {

    @Override
    public String getName() {
        return "explanation-style";
    }

    @Override
    public int getOrder() {
        return 100;
    }

    @Override
    public ChatClientResponse adviseCall(
            ChatClientRequest request, CallAdvisorChain chain) {

        ChatClientRequest modified = request.mutate()
                .prompt(request.prompt().augmentUserMessage(
                        "Explain technical terms clearly in the answer."))
                .build();

        return chain.nextCall(modified);
    }
}
~~~

**augmentUserMessage(...)** is the API for modifying the prompt's `UserMessage` in compatible Spring AI versions. Check the API contract and text concatenation rules before using it in production. The goal of this example is to show **modifying the request first and passing the modified copy to nextCall**, rather than updating a local variable and accidentally forwarding the old request.

When an application has multiple Advisors that also modify the prompt, application order determines what `ChatModel` receives. Never assume Advisors can be reordered without changing behavior.

## 5. nextStream: Forwarding a Response Stream

In **adviseStream(...)**, instead of receiving a complete `ChatClientResponse`, we receive a **Flux<ChatClientResponse>**:

~~~java
@Override
public Flux<ChatClientResponse> adviseStream(
        ChatClientRequest request,
        StreamAdvisorChain chain) {

    return chain.nextStream(request);
}
~~~

**nextStream(request)** continues the remainder of the **StreamAdvisor branch**. The `Flux` can emit multiple response chunks, an error signal, or a completion signal; the caller or upstream layer may also cancel the subscription before the stream completes.

### 5.1. Why nextStream Cannot Be Treated Like nextCall

| Criterion | **nextCall** | **nextStream** |
|---|---|---|
| Execution context | **CallAdvisor.adviseCall(...)** | **StreamAdvisor.adviseStream(...)** |
| Parameter | **ChatClientRequest** | **ChatClientRequest** |
| Result | **ChatClientResponse** | **Flux<ChatClientResponse>** |
| Post-processing | After the call returns a response | Via Reactor operators like **doOnNext**, **map**, **doFinally** |
| Completion | Returns one response or throws an error | Stream may complete, error, or be cancelled |
| What to avoid | Unintended re-invocation duplicating requests | **block()**, internal **subscribe()**, or unintended full-stream buffering |

Inside a `StreamAdvisor`, **never call `chain.nextStream(request).blockFirst()`** to force a stream into a synchronous result. That destroys streaming benefits, risks thread blocking, drops chunks, and complicates cancellation/backpressure handling.

### 5.2. Flux Typically Executes Upon Subscription

Another key difference is that **Flux can be lazy**: constructing a `Publisher` does not mean downstream processing has run yet. With typical cold streams, each subscription can trigger a separate execution. That matters for metrics, memory writes, and retries.

For example, to log one start event per subscription and one end event even upon cancellation:

~~~java
@Override
public Flux<ChatClientResponse> adviseStream(
        ChatClientRequest request,
        StreamAdvisorChain chain) {

    return Flux.defer(() -> {
        long started = System.nanoTime();
        log.debug("Subscription started");

        return chain.nextStream(request)
                .doOnNext(chunk -> log.trace("Received a chunk"))
                .doOnError(error -> log.warn(
                        "Response stream failed: {}",
                        error.getClass().getSimpleName()))
                .doFinally(signal -> log.debug(
                        "Stream ended ({}) after {} ns",
                        signal, System.nanoTime() - started));
    });
}
~~~

This snippet illustrates **a method inside a class that already declares `log` and implements `StreamAdvisor`**; see Section 6 for a complete class. **doOnNext** can fire very frequently, so avoid heavy database queries or logging full content on every chunk. **doFinally** runs whether the stream finishes normally, fails, or is cancelled; **doOnComplete** alone misses error and cancellation cases.

**Flux.defer** only delays downstream stream assembly until subscription; it does not turn blocking code into non-blocking code. If you add synchronous DB lookups before **nextStream**, use an appropriate Reactor scheduler and concurrency bounds.

## 6. Complete Example: Advisor Tracing Call and Stream Lifecycles

The following example implements **both CallAdvisor and StreamAdvisor** in one Advisor, logging general operational metadata without logging questions, prompts, or response text. This logging style is well suited for studying event ordering while reducing privacy exposure.

~~~java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

import org.springframework.ai.chat.client.advisor.api.CallAdvisor;
import org.springframework.ai.chat.client.advisor.api.CallAdvisorChain;
import org.springframework.ai.chat.client.advisor.api.ChatClientRequest;
import org.springframework.ai.chat.client.advisor.api.ChatClientResponse;
import org.springframework.ai.chat.client.advisor.api.StreamAdvisor;
import org.springframework.ai.chat.client.advisor.api.StreamAdvisorChain;

import reactor.core.publisher.Flux;

public final class LifecycleTraceAdvisor
        implements CallAdvisor, StreamAdvisor {

    private static final Logger log =
            LoggerFactory.getLogger(LifecycleTraceAdvisor.class);

    @Override
    public String getName() {
        return "lifecycle-trace";
    }

    @Override
    public int getOrder() {
        return 50;
    }

    @Override
    public ChatClientResponse adviseCall(
            ChatClientRequest request,
            CallAdvisorChain chain) {

        long started = System.nanoTime();
        log.debug("CallAdvisor: before");
        try {
            ChatClientResponse response = chain.nextCall(request);
            log.debug("CallAdvisor: after {} ns",
                    System.nanoTime() - started);
            return response;
        }
        catch (RuntimeException ex) {
            log.warn("CallAdvisor: failed ({})",
                    ex.getClass().getSimpleName());
            throw ex;
        }
    }

    @Override
    public Flux<ChatClientResponse> adviseStream(
            ChatClientRequest request,
            StreamAdvisorChain chain) {

        return Flux.defer(() -> {
            long started = System.nanoTime();
            log.debug("StreamAdvisor: subscribed");

            return chain.nextStream(request)
                    .doOnNext(response ->
                            log.trace("StreamAdvisor: chunk"))
                    .doOnError(error ->
                            log.warn("StreamAdvisor: error ({})",
                                    error.getClass().getSimpleName()))
                    .doFinally(signal ->
                            log.debug(
                                    "StreamAdvisor: finally={}, ns={}",
                                    signal,
                                    System.nanoTime() - started));
        });
    }
}
~~~

Calling **nextCall(request)** drives the synchronous path, while **nextStream(request)** drives the streaming path. The same class's **getOrder()** determines its position when joining either chain.

When you want to support both `ChatClient` invocation modes, implementing **both interfaces** makes intent explicit. If an Advisor only implements `CallAdvisor`, do not expect it to run on `.stream()`; likewise, a `StreamAdvisor` is not invoked on `.call()`.

### 6.1. Attaching the Advisor to ChatClient

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.model.ChatModel;

ChatClient chatClient = ChatClient.builder(chatModel)
        .defaultAdvisors(new LifecycleTraceAdvisor())
        .build();
~~~

Then use the same `ChatClient` in both modes:

~~~java
// Non-streaming: enters the CallAdvisor branch.
String answer = chatClient.prompt()
        .user("What is MessageWindowChatMemory used for?")
        .call()
        .content();

// Streaming: enters the StreamAdvisor branch.
Flux<String> pieces = chatClient.prompt()
        .user("Explain how to use ChatMemoryRepository.")
        .stream()
        .content();

// The layer consuming the Publisher decides how to subscribe.
~~~

In call mode, execution runs through **adviseCall(...)**. In stream mode, the Advisor builds a **Flux<ChatClientResponse>**; then `ChatClient`'s **stream().content()** maps the output for the caller. The example does not call **subscribe()** inside the Advisor because subscription lifecycle should belong to the caller, web framework, or application pipeline.

### 6.2. When to Use defaultAdvisors vs. Per-Call advisors?

**defaultAdvisors(...)** attaches an Advisor to every call made by the constructed `ChatClient`. For an Advisor needed on only one request or requiring runtime parameters, attach or configure it via **.advisors(...)** on **prompt()**.

~~~java
String answer = chatClient.prompt()
        .user("I am learning Spring AI.")
        .advisors(spec -> spec.param(
                "request.category", "learning"))
        .call()
        .content();
~~~

The snippet illustrates an **application-defined context parameter**, not a built-in Spring AI property. A parameter only has effect if an Advisor in the chain actively reads and acts on it; passing `param` does not enable new features by itself. Use clear key conventions to avoid collisions with framework or other Advisor keys.

## 7. getOrder(): Forward Requests, Reverse Responses

Spring AI uses **getOrder()** to determine ordering under the rule **smaller numbers have higher priority**. Suppose there are three Advisors:

| Advisor | getOrder() | Request processing | Response processing |
|---|---:|---:|---:|
| A | 10 | 1st | 3rd |
| B | 20 | 2nd | 2nd |
| C | 30 | 3rd | 1st |

Execution flow:

~~~text
Request:
  A.before -> B.before -> C.before -> ChatModel

Response:
  ChatModel -> C.after -> B.after -> A.after
~~~

Practical consequences:

- **A** sees the request before B/C apply changes; after **nextCall** returns, A sees the response after it has passed through C and B.
- **C** is closer to the model on the request path and observes the response earlier on the return path.
- If A does not call `nextCall`, B/C and the model are not reached on the normal path.
- If multiple Advisors share the **same order value**, do not rely on their relative ordering. Assign distinct values whenever business logic cares about order.

**Registration order in defaultAdvisors(...) is no substitute for understanding getOrder().** Each Advisor's order value governs priority. If you need an Advisor to wrap a memory Advisor, compare both Advisors' actual `getOrder()` values rather than guessing from class names or constructor argument positions.

### 7.1. Observing Requests and Responses on Both Ends

Sometimes you want one component to run **before all other Advisors on the request**, yet another component to run **earliest when the response comes back**. Due to stack semantics, a single Advisor cannot sit first in both directions if other Advisors execute in between.

When a problem requires two distinct observation points, use **two Advisors with different orders**, sharing a correlation ID via Advisor context. Define clear lifecycles and data retention limits, especially when responses stream.

## 8. Combining the Advisor Chain with ChatMemory

Multi-turn conversational applications often use **MessageChatMemoryAdvisor** to prepend recent history to the prompt and save necessary messages after the model call. Storage may be **InMemoryChatMemoryRepository**, JDBC, or another repository supported by your Spring AI version.

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.model.ChatModel;

public class MemoryAwareClientFactory {

    public static ChatClient create(
            ChatModel model, ChatMemory memory) {

        return ChatClient.builder(model)
                .defaultAdvisors(
                        new LifecycleTraceAdvisor(),
                        MessageChatMemoryAdvisor.builder(memory).build())
                .build();
    }
}
~~~

Invoke with an application-verified **conversation ID**:

~~~java
String result = chatClient.prompt()
        .user("Continue explaining the previous example.")
        .advisors(spec -> spec.param(
                ChatMemory.CONVERSATION_ID, conversationId))
        .call()
        .content();
~~~

**MessageChatMemoryAdvisor** must be reached via the chain to participate in context handling. If a custom Advisor before it **skips calling nextCall**, the memory Advisor cannot perform its work. If a custom Advisor invokes `nextCall` multiple times, evaluate the risk of multiple model calls or duplicate history writes.

In streaming mode, saving a complete message depends on the memory Advisor's implementation, when the stream finishes, and the Spring AI version. Never assume chunks get saved as a finished answer if the stream was cancelled mid-flight.

### 8.1. Combining Memory with Vector Store

An application may include:

1. An Advisor injecting history from **ChatMemory** into the prompt.
2. An Advisor retrieving relevant snippets from **Vector Store**.
3. An Advisor tracking latency or cost.

You must decide **the order between retrieval and memory**: an outer retrieval Advisor may not yet see historical messages injected by an inner memory Advisor. That affects search queries depending on whether they use only the current question or broader context.

**Vector Store** searches semantically over indexed documents or memories; it does not preserve strict USER–ASSISTANT turn sequence and does not replace **ChatMemoryRepository**. Retrieval results must also be filtered by tenant/user so another user's data never enters the prompt.

### 8.2. Tool Calling Makes Advisor Order Even More Important

A tool-enabled turn may follow **USER → ASSISTANT(tool call) → TOOL(response) → ASSISTANT(final)**. Depending on where **ToolCallingAdvisor** sits relative to memory and custom Advisors, an Advisor may observe:

- **One overall turn** with the final response, or
- **Multiple rounds inside the tool-call loop**, including intermediate messages.

Newer Spring AI versions include **ToolCallingAdvisor** to orchestrate tool-calling rounds. Before designing tool-call auditing or replay, verify the actual order and the messages your Advisor receives in the exact runtime version. **Do not treat calling `nextCall/nextStream` as proof that every tool step was persisted.**

## 9. Forwarding, Blocking, Retries, and Errors

### 9.1. When Is Skipping nextCall Allowed?

An Advisor can intentionally block a request (e.g., policy violation) or return a cached answer. In doing so, it **becomes the terminal point for the rest of the chain**. Implement this by returning a **contract-compliant ChatClientResponse** or raising a clear error; returning **null** or a malformed response can break downstream/upstream consumers.

If you only want to measure latency or record metrics, there is no reason to block: forward the call and inspect the response.

### 9.2. Retrying Is Not Simply Calling nextCall Twice

An intentionally flawed example:

~~~java
ChatClientResponse first = chain.nextCall(request);
ChatClientResponse second = chain.nextCall(request);
return second;
~~~

The chain may already have triggered side effects such as data retrieval, history writes, or billed API calls. Depending on the chain implementation, a second call is not even guaranteed to behave cleanly once part of the chain has been consumed.

When retries are genuinely needed, define **retryable error types**, deduplication, tool and repository idempotency, attempt caps, backoff, and an overall deadline. Some versions support **chain.copy(this)** to recreate the sub-chain after the current Advisor for iterative patterns; check your version's API instead of guessing re-entrancy behavior.

### 9.3. Synchronous and Streaming Errors Look Different

With **nextCall**, downstream returns a **ChatClientResponse** or throws an exception. Use **try/catch/finally** to manage metrics and cleanup.

With **nextStream**, errors can fire while the `Flux` is subscribed to, even after some chunks have already arrived. Use **doOnError**, **onErrorResume**, or other operators only under an explicit fallback policy; use **doFinally** to record completion/cancellation. Never turn all errors into empty success responses that hide real application failures.

### 9.4. Cancellation and Backpressure

When an HTTP client closes its connection or a user stops reading a stream, the `Publisher` can receive a **cancel** signal. Advisors must respect cancellation and avoid creating detached side subscriptions that keep the model running unintentionally. Reactor operators should preserve downstream request demand and upstream cancellation propagation.

In heavy pipelines, monitor chunk counts, latency, and memory; avoid collecting the whole stream just to "wait until complete" when the UI expects incremental delivery. If logging the full final answer is required, aggregate only in an appropriate place while obeying sensitive-data policies.

## 10. Privacy and Operational Observability

**Advisors can see both prompts and responses**, which may contain ChatMemory history, Vector Store documents, tool data, and user input. Consequently, a Logger Advisor printing raw request/response objects can easily leak sensitive data.

Instead of logging full text, prefer:

- Advisor name and non-sensitive request/correlation IDs.
- Processing time, completion/error/cancel status, and downstream call counts.
- Token usage and cost where reliable telemetry exists; do not guess solely from string length.
- Message/chunk counts and permitted tool category names, if allowed by data policy.
- Aggregated per-tenant error metrics under proper access control.

Never log API keys, confidential system instructions, cookies, session tokens, customer data, or sensitive tool outputs. Even when **MessageWindowChatMemory** caps message count, remaining history can still hold private data visible to Advisors.

## 11. Verifying Advisor Order Without Relying on LLM Prose

A generative language model can phrase answers differently across runs. To test **nextCall ordering**, use a stub model with deterministic output or unit-test the Advisor Chain directly.

### 11.1. Recording Sequence into a List

Example of a simple probe Advisor:

~~~java
import java.util.List;

import org.springframework.ai.chat.client.advisor.api.CallAdvisor;
import org.springframework.ai.chat.client.advisor.api.CallAdvisorChain;
import org.springframework.ai.chat.client.advisor.api.ChatClientRequest;
import org.springframework.ai.chat.client.advisor.api.ChatClientResponse;

public final class OrderProbeAdvisor implements CallAdvisor {

    private final String name;
    private final int order;
    private final List<String> events;

    public OrderProbeAdvisor(
            String name, int order, List<String> events) {
        this.name = name;
        this.order = order;
        this.events = events;
    }

    @Override
    public String getName() {
        return name;
    }

    @Override
    public int getOrder() {
        return order;
    }

    @Override
    public ChatClientResponse adviseCall(
            ChatClientRequest request,
            CallAdvisorChain chain) {

        events.add(name + ":before");
        ChatClientResponse response = chain.nextCall(request);
        events.add(name + ":after");
        return response;
    }
}
~~~

When attaching two Advisors with **order 10** and **order 20**, a single end-to-end call produces the expected list:

~~~text
A:before
B:before
B:after
A:after
~~~

If other Advisors are registered, this list captures the **relative order** between A and B; the model and other components may execute in between. For concurrent requests, never share an unsynchronized `ArrayList` to assert global cross-request ordering; key records by request ID or use an appropriate structure.

### 11.2. Testing the Stream Branch

For `StreamAdvisor`, test three scenarios:

1. Subscriber consumes the full stream: **nextStream** is called, chunks reach the caller, and completion fires.
2. Downstream emits an error: the Advisor observes the error and propagates proper status without swallowing errors unexpectedly.
3. Subscriber cancels early: **doFinally** receives the cancel signal, and the pipeline creates no extra subscriptions.

A reactive test can use **StepVerifier** and a mock `Publisher` to emit deterministic signals; you do not need a real model to test forwarding mechanics. When memory or tool calls are involved, add integration tests targeting your exact Spring AI version.

## 12. Common Pitfalls

| Symptom | Common cause | How to fix |
|---|---|---|
| Request never reaches model | Advisor forgot to call **nextCall** or **nextStream** | Check execution branches and intentional short-circuit points |
| Multiple model calls for one request | Repeated **nextCall** or multiple stream subscriptions | Keep a single forward call; control retries and subscriptions |
| Advisor does not run during streaming | Custom Advisor only implements **CallAdvisor** | Implement **StreamAdvisor** as well for `.stream()` |
| Log order looks reversed | Response unwinds in stack order | Map out before/after clearly according to **getOrder()** |
| Two Advisors run in inconsistent order | Equal **getOrder()** values | Assign distinct order values whenever order matters |
| Stream stalls or blocks | Calling **block()** or blocking I/O inside an operator | Use non-blocking APIs or an appropriate scheduler |
| Missing final log when user cancels stream | Logging only in **doOnComplete** | Use **doFinally** to observe cancel/error/complete |
| ChatMemory history not updated | Memory Advisor skipped, missing conversation ID, or incomplete stream | Verify Advisor wiring, ID presence, and stream lifecycle |
| Messages saved twice | Custom Advisor/service writes alongside memory advisor | Establish one write owner and idempotency |
| Sensitive data appears in logs | Logging raw requests/responses containing prompts/history | Switch to metrics and minimal metadata |
| Tool call outputs missing from audit | Advisor sits outside tool loop or framework omits intermediate messages there | Verify order and audit hooks for your version |

## 13. Practice Exercises

### Exercise 1 — Predict Chain Order

Given three Advisors **A(order=5)**, **B(order=10)**, and **C(order=30)**, each calling **nextCall(request)** once and recording **before/after** events.

Write down the event sequence before and after `ChatModel` returns. Then change C's order to 1 and predict again. Explain why **reordering Advisors** can change the data each Advisor sees.

**Check answer:** with the original orders, requests flow A → B → C → model; responses return C → B → A. Once C has order 1, C wraps both A and B.

### Exercise 2 — Build a CallAdvisor

Create **DurationCallAdvisor** implementing `CallAdvisor` with `getOrder()` returning 100, measuring time from before calling **nextCall** until the response returns. Record duration even when downstream throws an exception.

**Passing criteria:** every path records appropriate metrics without exposing the prompt, and exceptions continue propagating to the caller.

### Exercise 3 — Build the Matching StreamAdvisor

Create **DurationStreamAdvisor** implementing `StreamAdvisor`, using **Flux.defer**, **nextStream**, **doOnNext**, and **doFinally**. Write tests covering normal completion, errors, and cancellation.

**Passing criteria:** no **block()** or internal **subscribe()** inside the Advisor; downstream invocation count is strictly controlled.

### Exercise 4 — Add MessageChatMemoryAdvisor

Create a `ChatMemory` with `maxMessages = 6`; register `MessageChatMemoryAdvisor` alongside a custom logging Advisor. Send two turns under the same conversation ID, then switch IDs. Inspect history per ID and Advisor ordering.

**Passing criteria:** different conversation IDs never mix history; the custom Advisor neither blocks the chain nor causes duplicate message writes.

### Exercise 5 — Analyze a Tool-Calling Request

Suppose a request invokes a tool twice before the final answer. Determine whether your custom Advisor must sit **inside or outside** `ToolCallingAdvisor` to measure each tool-calling round. Identify what data must not be logged and what must be verified via tests.

**Passing criteria:** clearly distinguish model/tool call count within one turn from user request count.

## 14. Self-Check Questions

1. How do **nextCall** and **nextStream** differ in return type and execution timing?
2. Why cannot **CallAdvisorChain** be used interchangeably with **StreamAdvisorChain**?
3. Where does an Advisor with `getOrder() = 10` run relative to one with `getOrder() = 20`?
4. Why is the first Advisor to receive a request usually the last Advisor to receive the response?
5. What happens if an Advisor skips calling the next element in the chain?
6. Why can calling `nextCall` multiple times cause cost and consistency bugs?
7. Why should **block()** and **subscribe()** be avoided inside a `StreamAdvisor`?
8. What does **doFinally** reveal that **doOnComplete** misses?
9. When combining `ChatMemory` and a `VectorStore`, why does Advisor order matter?
10. How can you test execution order without relying on non-deterministic model text?
11. Why does logging full `ChatClientRequest` and `ChatClientResponse` objects risk data exposure?
12. Why does Advisor placement relative to the tool-call loop affect what telemetry is observed?

## 15. Summary

In Spring AI's Advisor chain, **nextCall(request)** forwards a synchronous request to the next element and returns a single **ChatClientResponse**; **nextStream(request)** forwards a streaming request and returns a **Flux<ChatClientResponse>**. Both methods are the essential seams where custom Advisors join the `ChatClient` pipeline. Across multiple Advisors, **smaller `getOrder()` values run first on the request path**, and responses return in **reverse order**.

When writing an Advisor, explicitly decide **what happens before forwarding, whether to mutate the request, and how to handle the response**. On the streaming path, handle complete/error/cancel signals with proper Reactor operators, preserve lazy subscription, and avoid blocking. When integrating `ChatMemory`, repositories, `VectorStore`, and tool calling, verify ordering and side effects to guarantee accurate context, authorization, consistency, and cost control.

### References

- [Spring AI Reference — Advisors API](https://docs.spring.io/spring-ai/reference/api/advisors.html): `CallAdvisor`, `StreamAdvisor`, `nextCall`, `nextStream`, and `getOrder`.
- [Spring AI 2.0 Reference — Advisors API](https://docs.spring.io/spring-ai/reference/2.0/api/advisors.html): chain model and implementation examples.
- [Spring AI Reference — ToolCallingAdvisor](https://docs.spring.io/spring-ai/reference/api/tools/tool-calling-advisor.html): impact of Advisor placement inside the tool-calling loop.
- [Spring AI Reference — Chat Client](https://docs.spring.io/spring-ai/reference/api/chatclient.html): registering Advisors on `ChatClient` and `call`/`stream` methods.
