# Choosing Names, Ordering, and Context Keys to Avoid Collisions

> **Chapter:** Advisor Customization  
> **Module:** SPRING_AI_MEMORY_ADVISORS  
> **Learning context:** Managing conversation context in Spring AI using `ChatMemory`, `ChatMemoryRepository`, and `ChatClient` Advisors; storing/retrieving messages, limiting windows, semantic retrieval with `VectorStore`, while controlling privacy, cost, and consistency.  
> **Practical API branch:** Spring AI **2.0.x**, Java **17+**. The end distinguishes Session Memory on the 2.1.x branch. Keys starting with `com.example.learning` in this lesson are **application conventions**, not constants provided by Spring AI.

## 1. Why Can Three Small Details Break an Entire Conversation?

Suppose a tutor assistant has an Advisor chain:

- An Advisor checking conversation access rights.
- `MessageChatMemoryAdvisor` loading recent messages.
- A custom Advisor recording processing duration.
- `QuestionAnswerAdvisor` retrieving knowledge from `VectorStore`.
- `ToolCallingAdvisor` handling tool calls when needed.

Three development teams build Advisors independently. One team names both Advisors `"AuditAdvisor"`, another sets the same `getOrder() = 0`, and a third reuses the context key `"conversationId"` to hold unverified information.

At runtime, you may encounter hard-to-reproduce symptoms:

1. Traces show two steps with identical names, making it impossible to tell which Advisor caused latency.
2. Check and memory-read ordering shifts, causing data to be retrieved **before** the application verifies permissions.
3. One Advisor overwrites another's context key; memory retrieves the wrong conversation.
4. A request passes `TOP_K` for vector retrieval, yet a custom Advisor uses that same key name for another data type.
5. Two concurrent calls share a mutable field on the Advisor; request A carries request B's data.

Therefore, when customizing Advisors, you must govern **three independent contracts**:

| Contract | Key API | Questions to answer |
| --- | --- | --- |
| **Identity** | `Advisor.getName()` | Which Advisor owns this step? Is the name stable and distinct? |
| **Position** | `Advisor.getOrder()` | Who runs first inbound on the request; who handles first outbound on the response? |
| **Exchanged data** | `ChatClientRequest.context()` / `ChatClientResponse.context()` | Does each key have a clear namespace, owner, data type, lifetime, and write permission? |

**Goal:** choose collision-free names, pick orders based on real dependencies, design context keys that never clash with framework constants, write sync/streaming Advisors, integrate memory, and test subtle failure cases.

## 2. Structure of the Advisor Chain in Spring AI 2.0.x

Spring AI places the main interfaces in `org.springframework.ai.chat.client.advisor.api`:

```java
// API contract excerpt, not a standalone Java file.
public interface Advisor extends org.springframework.core.Ordered {
    String getName();
}

public interface CallAdvisor extends Advisor {
    ChatClientResponse adviseCall(
            ChatClientRequest request, CallAdvisorChain chain);
}

public interface StreamAdvisor extends Advisor {
    reactor.core.publisher.Flux<ChatClientResponse> adviseStream(
            ChatClientRequest request, StreamAdvisorChain chain);
}
```

`ChatClientRequest` and `ChatClientResponse` belong to `org.springframework.ai.chat.client`, not the same package as `Advisor`.

| Component | Job |
| --- | --- |
| `getName()` | Returns the Advisor's name; useful for observability, logging, and config analysis |
| `getOrder()` | Returns priority integer; **smaller** values run earlier on the request path |
| `adviseCall(request, chain)` | Executes logic for `chatClient.prompt().call()` |
| `adviseStream(request, chain)` | Returns `Flux<ChatClientResponse>` for `chatClient.prompt().stream()` |
| `chain.nextCall(updatedRequest)` | Forwards the request to the next Advisor or model |
| `chain.nextStream(updatedRequest)` | Forwards the streaming call to the rest of the chain |
| `request.context()` | `Map<String, Object>` holding metadata during request processing |
| `response.context()` | Context accompanying the result after traversing the Advisor chain |

```mermaid
sequenceDiagram
    participant User as ChatClient
    participant Auth as PolicyAdvisor (-100)
    participant Memory as MemoryAdvisor
    participant Trace as TraceAdvisor
    participant Model as ChatModel
    User->>Auth: ChatClientRequest
    Note over Auth: Before: validate request
    Auth->>Memory: nextCall(request)
    Memory->>Trace: nextCall(prompt + history)
    Trace->>Model: nextCall(request)
    Model-->>Trace: ChatClientResponse
    Trace-->>Memory: processed response
    Memory-->>Auth: response + memory state
    Auth-->>User: Final result
```

The diagram only illustrates **nesting relationships**; actual order values of memory/tool Advisors may sit near `Integer.MIN_VALUE`, not `0`. Never infer order from class listing order or labels shown in diagrams.

**Both directions reverse like a stack:** if `A` runs before `B` on the request path, after the model responds `B` gets to handle the response **before** `A`. To have a step run first in both directions, you typically split into two Advisors with different orders or coordinate dependencies via context.

## 3. getName(): A Meaningful, Stable, and Distinct Name

`getName()` returns the Advisor's name, not the conversation name, request name, or username.

```java
@Override
public String getName() {
    return "learning-scope-trace";
}
```

### 3.1. Naming Rules

Choose a stable form expressing **business purpose**:

| Name | Assessment | Reason |
| --- | --- | --- |
| `learning-scope-trace` | Good | Clear role and reasonably distinct |
| `com.example.learning.advisor.scope-trace` | Good | Namespaced when multiple teams share the system |
| `Advisor` | Poor | Too generic; cannot trace back to execution step |
| `MyAdvisor` | Poor | Says nothing about responsibility |
| `MemoryAdvisor` for two distinct instances | Poor | Easy to confuse instances in traces |
| `trace-user-482919` | Unsuitable | Varies per user; can leak data |

- Use a name **unique within the configured chain**. Spring AI describes `getName()` as an identifier; do not assume every version detects or rejects duplicate names automatically.
- If the same class is instantiated twice for **two different purposes**, pass distinct names via constructor.
- Keep names **constant across requests** so metrics/traces have low cardinality; never embed `requestId`, `userId`, `conversationId`, timestamps, or exception text into the name.
- Renaming can break dashboards and trace queries; treat renames as observability contract changes.
- Never use `getName()` as a memory deletion key or authorization basis. Renaming does not change the repository or execution order.

### 3.2. Distinguishing Advisor Name from Class Name

`this.getClass().getSimpleName()` is a convenient default; however, **two instances of the same class** will share the same name. When creating multiple configurations:

```java
var first = new NamedTraceAdvisor("learning-trace-before-retrieval", -10);
var second = new NamedTraceAdvisor("learning-trace-after-retrieval", 10);
```

This is **code illustrating how to pass names** (assuming `NamedTraceAdvisor` has that constructor), not an existing class in Spring AI. The name is an observation label; **order determines each instance's position**.

## 4. getOrder(): Smaller Runs First, Response Reverses

`Advisor` extends `org.springframework.core.Ordered`. Two Spring constants:

```java
Ordered.HIGHEST_PRECEDENCE == Integer.MIN_VALUE; // -2147483648
Ordered.LOWEST_PRECEDENCE  == Integer.MAX_VALUE; //  2147483647
```

Suppose we look only at three custom Advisors:

| Advisor | `getOrder()` | Request | Response |
| --- | ---: | ---: | ---: |
| `scope-check` | -100 | 1 | 3 |
| `trace` | 0 | 2 | 2 |
| `retrieval-observer` | 100 | 3 | 1 |

```text
Request:  scope-check.before -> trace.before -> retrieval-observer.before -> model
Response: model -> retrieval-observer.after -> trace.after -> scope-check.after
```

**There is no “registered first runs first” rule.** `defaultAdvisors(A, B, C)` and `.advisors(A, B, C)` assemble configuration; the framework still sorts by `getOrder()`. If **two Advisors share the same order**, Spring AI explicitly states relative order **is not guaranteed**. Never rely on one run happening to match declaration order.

### 4.1. Actual Order with Memory and Tool Calling

In Spring AI **2.0.x**, default orders related to memory/tools are typically:

| Component | Default order | Meaning |
| --- | --- | --- |
| `MessageChatMemoryAdvisor` | `Ordered.HIGHEST_PRECEDENCE + 200` | Wraps outside the tool loop by default |
| `ToolCallingAdvisor` | `Ordered.HIGHEST_PRECEDENCE + 300` | Sits inside the memory Advisor |
| Custom Advisor order `-100` | `-100` | **After both Advisors above** on the request path when registered together |

Here is the major trap: `-100` is smaller than `0`, yet **far larger** than `Integer.MIN_VALUE + 200`. An Advisor assigned `-100` does **not** automatically run before memory is read.

If you truly need an Advisor checking scope **before memory**, pick an earlier range, such as `Ordered.HIGHEST_PRECEDENCE + 100`, **after** verifying framework Advisors and application constraints. Even then, **primary authentication and authorization** must still run in controllers/services *before calling `ChatClient`*, because Advisors do not replace the full security boundary.

### 4.2. Choosing Order Ranges by Dependency

Example internal convention:

```text
Ordered.HIGHEST_PRECEDENCE + 100 : Scope observation/checks before memory
Ordered.HIGHEST_PRECEDENCE + 200 : MessageChatMemoryAdvisor (default)
Ordered.HIGHEST_PRECEDENCE + 300 : ToolCallingAdvisor (default)
0                                : Business Advisor without early-run requirement
100                              : Logger/metrics after augmentation steps
```

This is an **illustrative convention**, not a universal order table for all Spring AI components. Print `getName()` and `getOrder()` of actual configured instances; different versions or custom app config may alter orders.

Never assign the same order to two steps with a strict dependency. Never add/subtract past `int` bounds when computing orders near `Integer.MIN_VALUE`. When changing a memory Advisor's order, thoroughly test tool-call history and the repository: moving memory inside the tool loop may require persisting `TOOL` messages that legacy backends do not support.

## 5. Context Keys: Namespace, Ownership, and Data Type

`ChatClientRequest` is a Java record containing `Prompt` and `Map<String, Object> context`. `ChatClientResponse` contains `ChatResponse` and `context` passed through the chain. This map is a sharing channel **within a single invocation**, not `ChatMemoryRepository` persistence and **not** Reactor `Context`.

Data categories to distinguish:

| Data | Where does it go? | Lifecycle |
| --- | --- | --- |
| Conversation ID for memory Advisor read/write | `.advisors(a -> a.param(ChatMemory.CONVERSATION_ID, id))` | Per-call parameter |
| Persistent conversation messages | `ChatMemory` → `ChatMemoryRepository` | Multi-turn, per retention |
| Long-term semantic memory | `VectorStore` | Per index, policy, and retention |
| Business correlation ID/trace flag | `ChatClientRequest.context()`, namespaced key | Single Advisor chain call |
| Template variable `{language}` | `.system(s -> s.param("language", value))` or `.user(...)` | Prompt rendering |
| Temperature/model options | `.options(...)` or `defaultOptions(...)` | Model request config |
| Reactor subscriber state | Reactor `Context` / stream operators | Per reactive subscription |

### 5.1. Context Key Registry Table

A development team should publish a simple **key registry**:

| Key | Owner | Type | Who may write? | Purpose |
| --- | --- | --- | --- | --- |
| `ChatMemory.CONVERSATION_ID` | Spring AI Memory | `String` | Service after verifying thread | Select conversation for memory read/write |
| `VectorStoreChatMemoryAdvisor.TOP_K` | Spring AI vector memory | `Integer` | Service/retrieval policy | Limit semantic retrieval result count |
| `com.example.learning.trace.request_id` | Application | `String` | Service | Request correlation ID |
| `com.example.learning.trace.seen` | Custom Trace Advisor | `Boolean` | This Advisor only | Internal marker for one chain |
| `com.example.learning.retrieval.scope_id` | Custom Retrieval Advisor | `String` | Authorized service/policy | Authorized retrieval scope |
| `com.example.learning.audit.result` | Custom Audit Advisor | Schema/enum value | Audit Advisor | Compact check outcome |

The keys containing `com.example.learning.*` and others with the same prefix in the table are **self-defined**. They only take effect when business code or an Advisor actually reads them. Do not treat them as default Spring AI features.

### 5.2. Rules to Prevent Collisions

1. **Use explicit ownership namespaces:** e.g., `com.example.learning.trace.request_id` instead of `"id"` or `"context"`.
2. **Never hijack framework keys:** especially never put another value into `ChatMemory.CONVERSATION_ID` or `VectorStoreChatMemoryAdvisor.TOP_K`.
3. **Never overload a single key with multiple types:** `String` and `Integer` both sit in `Map<String, Object>`, so Java does not protect you from runtime type mismatches.
4. **Single writer:** designate which Advisor/service may create/modify a key; other components only read.
5. **Handle pre-existing keys deliberately:** never silently `put` and overwrite; for immutable keys set by the service, failing closed is better.
6. **Define lifetimes:** request context is neither a global variable nor long-term storage for personal data.
7. **Keep schema/versions stable:** if changing a key's type or name, update all reading/writing Advisors together.

Long names alone do not prevent bugs: two libraries can still pick the same key. A registry, startup checks, and contract tests are what preserve isolation.

## 6. Collision Example: Accidentally Overwriting Memory's Conversation Key

Suppose the service already supplied the exact ID:

```java
chatClient.prompt()
    .user("What am I studying?")
    .advisors(a -> a.param(
            ChatMemory.CONVERSATION_ID, canonicalConversationId))
    .call().content();
```

A buggy custom Advisor writes:

```java
// WRONG: overwrites the Memory Advisor's key with an unverified ID.
ChatClientRequest unsafe = request.mutate()
        .context(ChatMemory.CONVERSATION_ID, incomingUserText)
        .build();
return chain.nextCall(unsafe);
```

From there `MessageChatMemoryAdvisor` may read/write the wrong conversation or throw an error, depending on order and content. A “wrong namespace” bug becomes a **data isolation failure**.

Fix principles:

- Never allow tracing/retrieval Advisors to arbitrarily modify `ChatMemory.CONVERSATION_ID`.
- The service authenticates the user and checks thread ownership, then **supplies the canonical ID** for that request.
- If a custom Advisor needs its own ID, use a separate key such as `com.example.learning.trace.request_id`; never repurpose the memory ID for other metadata.
- On a `ChatMemory.CONVERSATION_ID` collision, fail closed and emit metrics **containing no raw ID**; never fall back to a shared default ID.

Spring AI 2.0.x requires `ChatMemory.CONVERSATION_ID` when using memory Advisors and removed `ChatMemory.DEFAULT_CONVERSATION_ID`. Never revert to a shared `"default"` ID across tenants to dodge exceptions.

## 7. Sample Custom Advisor: Fixed Name, Clear Order, and Dedicated Keys

The following example handles **trace metadata**, does not log prompts/responses, and does not make authorization decisions. It demonstrates four principles:

1. `getName()` is a stable constant.
2. `getOrder()` sits in an early range outside Spring AI 2.0.x's default memory Advisor.
3. The request ID is passed by the service through an **application-owned key**, without occupying `ChatMemory.CONVERSATION_ID`.
4. The Advisor marks processing using a distinct key and **rejects collisions** instead of silently overwriting.

```java
package com.example.learning.advisor;

import java.util.Objects;
import java.util.function.Consumer;

import org.springframework.ai.chat.client.ChatClientRequest;
import org.springframework.ai.chat.client.ChatClientResponse;
import org.springframework.ai.chat.client.advisor.api.CallAdvisor;
import org.springframework.ai.chat.client.advisor.api.CallAdvisorChain;
import org.springframework.ai.chat.client.advisor.api.StreamAdvisor;
import org.springframework.ai.chat.client.advisor.api.StreamAdvisorChain;
import org.springframework.core.Ordered;
import reactor.core.publisher.Flux;

public final class LearningTraceAdvisor
        implements CallAdvisor, StreamAdvisor {

    public static final String NAME = "learning-trace-advisor";

    public static final String REQUEST_ID_KEY =
            "com.example.learning.trace.request_id";

    public static final String MARKER_KEY =
            "com.example.learning.trace.seen";

    // Smaller than MessageChatMemoryAdvisor's default order (+200).
    // Does not replace service-layer authorization checks.
    public static final int ORDER =
            Ordered.HIGHEST_PRECEDENCE + 100;

    private final Consumer<String> recorder;

    public LearningTraceAdvisor(Consumer<String> recorder) {
        this.recorder = Objects.requireNonNull(recorder);
    }

    @Override
    public String getName() {
        return NAME;
    }

    @Override
    public int getOrder() {
        return ORDER;
    }

    @Override
    public ChatClientResponse adviseCall(
            ChatClientRequest request, CallAdvisorChain chain) {

        requireRequestId(request);
        ChatClientRequest enriched = markRequest(request);
        recorder.accept(NAME + ".before");

        try {
            ChatClientResponse response = chain.nextCall(enriched);
            recorder.accept(NAME + ".after");
            return response;
        }
        catch (RuntimeException ex) {
            recorder.accept(NAME + ".error");
            throw ex;
        }
    }

    @Override
    public Flux<ChatClientResponse> adviseStream(
            ChatClientRequest request, StreamAdvisorChain chain) {

        // Subscription time differs from Flux declaration time.
        return Flux.defer(() -> {
            requireRequestId(request);
            ChatClientRequest enriched = markRequest(request);
            recorder.accept(NAME + ".subscribed");

            return chain.nextStream(enriched)
                    .doFinally(signal ->
                            recorder.accept(
                                    NAME + ".terminated:" + signal));
        });
    }

    private static String requireRequestId(ChatClientRequest request) {
        Object value = request.context().get(REQUEST_ID_KEY);
        if (!(value instanceof String id) || id.isBlank()) {
            throw new IllegalArgumentException(
                    "Required application request ID is missing");
        }
        return id;
    }

    private static ChatClientRequest markRequest(
            ChatClientRequest request) {
        if (request.context().containsKey(MARKER_KEY)) {
            throw new IllegalStateException(
                    "Advisor context marker collision");
        }
        return request.mutate()
                .context(MARKER_KEY, Boolean.TRUE)
                .build();
    }
}
```

**Details to understand:**

- `ChatClientRequest.mutate()` returns a builder; `Builder.context(String, Object)` and `build()` exist in Spring AI 2.0.1.
- `request.context()` contains values passed by the framework and other Advisors. The example uses `mutate().context(KEY, value).build()` rather than directly calling `request.context().put(...)`, making the new request forwarded down the chain explicit.
- `requireRequestId` only **checks presence and type of the ID**. It does **not** verify whether the request may read the thread; that belongs to the service.
- `MARKER_KEY` is owned **exclusively by this Advisor instance**. Attempting to register two instances of the same class in one chain causes the second to see the marker already present and flag a collision; use one instance or design separate keys for genuinely distinct tasks.
- `recorder` receives only phase names and signals, never questions, conversation IDs, or reply data. With real logging/metrics, enforce bounded cardinality.
- `Flux.defer` runs validation/marking at **subscription time**. Re-subscribing to a cold stream can invoke the model again; never subscribe twice just to collect logs.
- If `chain.nextCall` throws, the example records an `error` event and rethrows without swallowing the exception. For streaming, `doFinally` distinguishes `ON_COMPLETE`, `ON_ERROR`, and `CANCEL`.

This code only illustrates context and tracing mechanics; production must guard against `recorder` throwing exceptions, blocking metrics, and sensitive data leaks. Secondary metric recording should not break the answer unless business rules demand it.

## 8. Wiring into ChatClient Alongside MessageChatMemoryAdvisor

Spring AI allows registering default Advisors on `ChatClient.Builder` and passing varying parameters **per request**.

```java
import java.util.UUID;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.model.ChatModel;

// chatModel is already configured from the model starter.
ChatMemory memory = MessageWindowChatMemory.builder()
        .maxMessages(12)
        .build();

LearningTraceAdvisor trace = new LearningTraceAdvisor(
        event -> metrics.record(event));

ChatClient client = ChatClient.builder(chatModel)
        .defaultSystem("""
                You are a Java and Spring AI tutor.
                Answer clearly in English, using only authorized data.
                """)
        .defaultAdvisors(
                trace,
                MessageChatMemoryAdvisor.builder(memory).build())
        .build();

// canonicalConversationId has already passed ownership verification in the service.
String requestId = UUID.randomUUID().toString();

String answer = client.prompt()
        .user("How does ChatMemoryRepository differ from ChatMemory?")
        .advisors(a -> a
                .param(ChatMemory.CONVERSATION_ID, canonicalConversationId)
                .param(LearningTraceAdvisor.REQUEST_ID_KEY, requestId))
        .call()
        .content();
```

`metrics` is an application-implemented component, **not a Spring AI API**; `canonicalConversationId` is an ID obtained from the service after authentication/authorization. When no logger example is needed, pass `event -> {}` to do nothing.

The two values are **distinct**:

- `ChatMemory.CONVERSATION_ID`: framework key used to load/write conversation memory.
- `LearningTraceAdvisor.REQUEST_ID_KEY`: business key correlating events for *a single call*, not a memory key.

**`ChatClient` is reusable**, yet `requestId` and `conversationId` must be supplied **per request**. Never store `currentRequestId` or `currentConversationId` in mutable fields of a singleton Advisor.

### 8.1. Where to Place a Validator So It Truly Runs Before Memory?

Suppose an application has a custom Advisor validating extra metadata. To make it run before `MessageChatMemoryAdvisor` on 2.0, an order like `Ordered.HIGHEST_PRECEDENCE + 100` precedes default memory `+200`. However, a **safer** pattern is having the service verify ownership **before calling `client.prompt()`**:

```java
public String ask(
        VerifiedIdentity identity, UUID threadId, String question) {
    // accessPolicy is a business service connected to the ownership database.
    String canonicalId = accessPolicy
            .requireConversationOwner(identity, threadId);

    return client.prompt()
            .user(question)
            .advisors(a -> a
                    .param(ChatMemory.CONVERSATION_ID, canonicalId)
                    .param(LearningTraceAdvisor.REQUEST_ID_KEY,
                            UUID.randomUUID().toString()))
            .call()
            .content();
}
```

`VerifiedIdentity` and `accessPolicy` are **assumed application types/components**. Never construct an identity from a user-submitted `userId` and treat it as authenticated.

## 9. How Does Context Data Flow from Request to Response?

On the 2.0.1 branch, `ChatClientRequest` and `ChatClientResponse` are records with a `context` component:

```java
// Abbreviated signatures from Spring AI 2.0.1 Javadoc.
public record ChatClientRequest(
        Prompt prompt, Map<String, Object> context) {
    public Builder mutate() { /* ... */ }
}

public record ChatClientResponse(
        ChatResponse chatResponse, Map<String, Object> context) {
    public Builder mutate() { /* ... */ }
}
```

In practice, context travels through the Advisor chain. `request.mutate().context(key, value).build()` creates an updated request before calling `nextCall`; for responses, the matching builder API is `response.mutate().context(key, value).build()` when attaching outcome metadata.

Example response handling with collision checking:

```java
// Snippet inside a custom CallAdvisor only, not a standalone Java file.
ChatClientResponse response = chain.nextCall(enrichedRequest);

String resultKey = "com.example.learning.audit.result";
if (response.context().containsKey(resultKey)) {
    throw new IllegalStateException(
            "Audit result key is already owned by another advisor");
}

return response.mutate()
        .context(resultKey, "COMPLETED")
        .build();
```

**Scope:** keys on the response let outer Advisors observe outcomes and classify/record metrics; they **do not automatically persist** `COMPLETED` into `ChatMemoryRepository`. For durable state or cross-request auditing, write to a business store with dedicated idempotency and retention.

### 9.1. Avoid Assumptions Outside the Contract

- `Map<String, Object>` is **not type-checked** at compile time. Consumers must check `instanceof` and null/empty values.
- Do not assume context is a global map shared across **all** requests. Never put it into a static field as a cache.
- Do not let users input arbitrary keys/values to steer Advisors. The service should map verified inputs to **allowlisted** keys.
- Do not assume every Advisor overwrites keys “smartly”. If two components write the same key, establish explicit ownership and tests.
- Do not assume every field on the response wrapper is populated: `response.chatResponse()` can be `null` on some paths; guard before accessing.

## 10. Non-Colliding Key Names Can Still Clash Semantically

Two differently named keys are not automatically safe:

```text
com.example.learning.auth.tenant_id        = "tenant-A"
com.example.learning.retrieval.scope_id    = "tenant-B"
```

One Advisor uses tenant A to authorize memory, while another uses tenant B to filter vector retrieval: names do not collide, yet the **security invariant is broken**. Additional logic rules are needed:

1. Produce a **canonical scope** in the service from the authenticated identity source.
2. If multiple representations of scope exist, define explicit conversions; never treat two arbitrary strings as equivalent.
3. Advisors consume scope as **read-only semantics**; never mutate tenant/conversation mid-flight.
4. Assert the invariant “memory scope, vector scope, and tool scope all belong to the current user” in integration tests.
5. For long-term memory/RAG, enforce metadata filters **at the vector store**, not merely by filtering results after unauthorized data entered the app.

A conversation may use `MessageChatMemoryAdvisor` and `VectorStoreChatMemoryAdvisor` together, yet they do not automatically keep permissions aligned. Separating **authorization**, **identity keys**, and **context metadata** is an architectural responsibility.

## 11. Ordering and Context in Streaming

With `.stream()`, use `StreamAdvisor` and `StreamAdvisorChain.nextStream`. A custom Advisor implementing only `CallAdvisor` does not provide equivalent logic for streaming calls; if a policy is mandatory in both modes, implement both or provide an independent service check.

Example using the same client as section 8:

```java
import reactor.core.publisher.Flux;

Flux<String> chunks = client.prompt()
        .user("Explain getOrder and request context.")
        .advisors(a -> a
                .param(ChatMemory.CONVERSATION_ID, canonicalConversationId)
                .param(LearningTraceAdvisor.REQUEST_ID_KEY, requestId))
        .stream()
        .content();
```

Keep in mind:

- A reactive `Flux` may be subscribed to after creation. Never rely on `ThreadLocal` or global mutable fields to look up the conversation ID at that time.
- `ON_COMPLETE`, `ON_ERROR`, and `CANCEL` are distinct states. Never record “response succeeded” when cancelled.
- Never subscribe to the source multiple times just to log; a cold publisher can invoke the model repeatedly and inflate costs.
- Never save each chunk as a separate `AssistantMessage`; the memory Advisor aggregates streaming responses when completion is reached.
- Context passes per-request metadata and **is not the same as** Reactor `Context`. If Reactor context is needed, design it separately and test propagation across schedulers/subscribers.
- Never stuff an entire `Flux<ChatClientResponse>` or unbounded chunks into the context map; avoid memory growth and unintended retention of private data.

## 12. Distinguishing Context Keys from Prompt Variables and Model Options

Spring AI has several `param` methods serving different purposes:

| Example | Where does it go? | Effect |
| --- | --- | --- |
| `.advisors(a -> a.param(ChatMemory.CONVERSATION_ID, id))` | Advisor context | Selects chat memory |
| `.advisors(a -> a.param(LearningTraceAdvisor.REQUEST_ID_KEY, rid))` | Advisor context | Supplies correlation ID for custom Advisor |
| `.system(s -> s.param("language", "en"))` | System prompt template | Renders `{language}` variable |
| `.user(u -> u.param("topic", "Java"))` | User prompt template | Renders `{topic}` variable |
| `.options(...)` | Model request options | Temperature, model, provider output budget |

**They are not interchangeable.** Writing `"conversationId=xyz"` inside system/user text only appends string content to the prompt; it does not supply `ChatMemory.CONVERSATION_ID` to the memory Advisor. Conversely, placing `"language"` in Advisor context does not render `{language}` in a prompt template.

Moreover, a custom Advisor must never write `ChatMemory.CONVERSATION_ID` when its intent is merely tracing or passing a prompt parameter; doing so can expose the wrong conversation scope.

## 13. Testing Name, Order, and Context Contracts

Never treat an LLM answer as proof that Advisors executed properly. Model responses vary across runs and are influenced by prompts. For this lesson, most conditions can be tested **without an API key or calling a real model**.

### 13.1. Checking Configured Names and Orders

For the set of Advisors assembled by the application, you can inspect metadata:

```java
import java.util.Comparator;
import java.util.List;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.client.advisor.api.Advisor;
import org.springframework.ai.chat.memory.ChatMemory;

var trace = new LearningTraceAdvisor(event -> {});
var memoryAdvisor =
        MessageChatMemoryAdvisor.builder(chatMemory).build();

List<Advisor> installed = List.of(memoryAdvisor, trace);

List<String> orderedNames = installed.stream()
        .sorted(Comparator.comparingInt(Advisor::getOrder))
        .map(Advisor::getName)
        .toList();

System.out.println(orderedNames);
System.out.println(trace.getOrder());
System.out.println(memoryAdvisor.getOrder());
```

`chatMemory` is an initialized bean/object. This code checks **metadata of two instances** only; it does not simulate every Advisor `ChatClient` may auto-add (such as `ToolCallingAdvisor`). To verify true runtime order, add integration tests on the built chain or use your version's Advisor inspection tooling.

### 13.2. Fail Fast When Two Advisors Share a Name

This is an **application-written helper**, not a built-in Spring AI validation API:

```java
import java.util.HashSet;
import java.util.List;
import java.util.Set;
import org.springframework.ai.chat.client.advisor.api.Advisor;

public final class AdvisorConfigurationChecks {

    private AdvisorConfigurationChecks() {}

    public static void requireDistinctNames(
            List<? extends Advisor> advisors) {
        Set<String> names = new HashSet<>();

        for (Advisor advisor : advisors) {
            String name = advisor.getName();
            if (name == null || name.isBlank()) {
                throw new IllegalArgumentException("Empty advisor name");
            }
            if (!names.add(name)) {
                throw new IllegalStateException(
                        "Duplicate advisor name: " + name);
            }
        }
    }
}
```

Run the helper when assembling your application's Advisor list. If the framework auto-registers extra Advisors, the list passed to the helper **may not represent the entire final chain**. Beyond names, verify that Advisor pairs **with ordering dependencies** do not share the same order. Not every duplicate order value is a functional bug: require uniqueness only when the chain truly depends on relative ordering.

### 13.3. JUnit 5 and Mockito: Do Not Corrupt Framework Keys

The test below invokes the custom `CallAdvisor` with a fake chain. It verifies two things: the internal marker is added, while `ChatMemory.CONVERSATION_ID` supplied by the service **is left intact**.

```java
package com.example.learning.advisor;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.*;

import java.util.HashMap;
import java.util.Map;
import java.util.Queue;
import java.util.concurrent.ConcurrentLinkedQueue;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.client.ChatClientRequest;
import org.springframework.ai.chat.client.ChatClientResponse;
import org.springframework.ai.chat.client.advisor.api.CallAdvisorChain;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.ai.chat.prompt.Prompt;

class LearningTraceAdvisorTest {

    @Test
    void preservesConversationIdAndAddsItsOwnMarker() {
        Queue<String> events = new ConcurrentLinkedQueue<>();
        var advisor = new LearningTraceAdvisor(events::add);

        Map<String, Object> context = new HashMap<>();
        context.put(ChatMemory.CONVERSATION_ID, "thread-A");
        context.put(LearningTraceAdvisor.REQUEST_ID_KEY, "request-001");

        ChatClientRequest request = new ChatClientRequest(
                new Prompt(new UserMessage("Hello")), context);

        CallAdvisorChain chain = mock(CallAdvisorChain.class);
        when(chain.nextCall(any(ChatClientRequest.class)))
                .thenAnswer(invocation -> {
                    ChatClientRequest next = invocation.getArgument(0);

                    assertEquals("thread-A",
                            next.context().get(ChatMemory.CONVERSATION_ID));
                    assertEquals("request-001",
                            next.context().get(
                                    LearningTraceAdvisor.REQUEST_ID_KEY));
                    assertEquals(Boolean.TRUE,
                            next.context().get(
                                    LearningTraceAdvisor.MARKER_KEY));

                    return new ChatClientResponse(null, next.context());
                });

        ChatClientResponse returned = advisor.adviseCall(request, chain);

        assertNotNull(returned);
        assertEquals("thread-A",
                returned.context().get(ChatMemory.CONVERSATION_ID));
        assertEquals(
                java.util.List.of(
                        LearningTraceAdvisor.NAME + ".before",
                        LearningTraceAdvisor.NAME + ".after"),
                java.util.List.copyOf(events));
        verify(chain, times(1)).nextCall(any(ChatClientRequest.class));
    }

    @Test
    void rejectsCollisionBeforeReachingDownstream() {
        var advisor = new LearningTraceAdvisor(event -> {});
        Map<String, Object> context = new HashMap<>();
        context.put(LearningTraceAdvisor.REQUEST_ID_KEY, "request-002");
        context.put(LearningTraceAdvisor.MARKER_KEY, "overwritten-by-other");

        ChatClientRequest request = new ChatClientRequest(
                new Prompt(new UserMessage("Check")), context);
        CallAdvisorChain chain = mock(CallAdvisorChain.class);

        assertThrows(IllegalStateException.class,
                () -> advisor.adviseCall(request, chain));
        verifyNoInteractions(chain);
    }

    @Test
    void rejectsWrongRequestIdType() {
        var advisor = new LearningTraceAdvisor(event -> {});
        Map<String, Object> context = Map.of(
                LearningTraceAdvisor.REQUEST_ID_KEY, 12345);
        ChatClientRequest request = new ChatClientRequest(
                new Prompt(new UserMessage("Check")), context);
        CallAdvisorChain chain = mock(CallAdvisorChain.class);

        assertThrows(IllegalArgumentException.class,
                () -> advisor.adviseCall(request, chain));
        verifyNoInteractions(chain);
    }
}
```

**Test limitation:** a fake `CallAdvisorChain` proves the **custom Advisor's** contract, but does not verify how the framework wires the chain with memory, tools, RAG, or streaming. Add integration tests with a fake `ChatModel` / in-memory repository plus real database/Vector Store tests when validating those boundaries.

### 13.4. Comprehensive Test Matrix

| Case | Setup | Expectation |
| --- | --- | --- |
| Duplicate `getName` | Two instances return the same name | Config check helper detects it |
| Duplicate `getOrder` with dependency | A and B both use order 0 | Do not rely on random order; change order or redesign |
| Request/response order | A(-10), B(10) | `A.before → B.before → B.after → A.after` |
| `getOrder` with memory | Custom -100 and memory +200 near MIN_VALUE | Memory runs before custom -100 |
| Missing request ID | Omit `REQUEST_ID_KEY` | Custom Advisor fails deliberately |
| Wrong request ID type | `Integer` value instead of `String` | No blind cast; clear exception thrown |
| Marker already present | Context already has `MARKER_KEY` | Rejects overwrite |
| Preserving conversation ID | Custom Advisor runs before memory | Never modifies framework key |
| Two conversations on same ChatClient | A and B alternate calls | Memory never mixes; per-request context stays isolated |
| RAG wrong tenant | Metadata filter uses another user's scope | Access policy blocks; unauthorized data never reaches model |
| Stream completes | `Flux` completes | Records success lifecycle event |
| Stream cancelled/errors | `CANCEL` or `ON_ERROR` | Never reports success or saves chunks as a complete answer |
| Retry same requestId | Client resends on timeout | Business idempotency prevents duplicate memory writes |
| Spring AI version upgrade | Upgrade from 2.0 to 2.1 | Update reserved keys, orders, and Advisor APIs per version |

**When writing assertions:** compare **names, orders, event lists, context keys/types, and memory by conversation ID**; never assert merely that the LLM answer contains a few expected words.

## 14. Security, Consistency, and Cost in a Custom Chain

### 14.1. Names and Keys Are Not Security Mechanisms

A key named `"verified.tenantId"` does not mean it has actually been verified. Nor does an Advisor seeing `"tenant-A"` know on its own whether the user may read tenant A's documents.

Proper boundary:

```mermaid
flowchart LR
    API["HTTP/API"] --> AUTH["Authenticate principal"]
    AUTH --> ACCESS["Check thread/tenant permissions"]
    ACCESS --> SCOPE["Produce canonical conversation ID<br/>and authorized retrieval scope"]
    SCOPE --> CTX["ChatClient prompt<br/>advisors params"]
    CTX --> MEM["Memory / Vector / Tools"]
    MEM --> MODEL["ChatModel"]
```

Security flows should **fail closed**: if ownership is unknown, do not proceed to read memory or invoke tools. Apply separate ACLs at the repository and Vector Store; never merely put role instructions in the prompt and hope the model keeps secrets.

### 14.2. Advisor Order Does Not Solve Lost Updates

Two requests with the same conversation ID can both load the old snapshot, call the model, and write new messages. Even when Advisors are ordered properly and `saveAll` replaces snapshots atomically, the whole read–modify–write cycle can suffer **lost updates**. You need per-conversation serialization, optimistic locking/versioning, or an appropriate event/session architecture.

For retries, a `requestId` helps identify a logical turn; **never use `conversationId` as an idempotency key** since a conversation contains many turns. Context keys only carry IDs; business systems decide which retry gets recorded or replayed.

### 14.3. Cost and Tokens

Changing order can make an Advisor inspect the prompt **before or after** memory/RAG adds data. A logger outside memory may undercount added tokens; a logger inside may observe sensitive content. Therefore:

- Measure input/output tokens via provider metadata or proper observability rather than `getText().length()`.
- Monitor `maxMessages`, `TOP_K`, retrieved snippet counts, and tool calls to avoid prompt bloat.
- Never log full `request.context()`, `ChatClientResponse.toString()`, or prompts after memory/RAG injection.
- Never use user IDs/conversation IDs as high-cardinality metric labels; use anonymized keys or aggregate by authorized tenant.
- Never call `nextCall` twice in a normal Advisor: it can trigger two model calls, duplicate memory writes, and extra costs.

### 14.4. What May Be Persisted and What Should Be Deleted

A request's context does not automatically become a record in `ChatMemoryRepository`. Conversely, a custom Advisor might actively write long-term logs/audits; when it does, enforce separate retention policies, deletion deadlines, and access controls.

If the application uses both `MessageChatMemoryAdvisor` and `VectorStoreChatMemoryAdvisor`, `chatMemory.clear(id)` only clears the corresponding repository; vector data needs a separate deletion workflow. Custom context keys likewise provide no automatic “delete across all backends” mechanism.

## 15. Common Mistakes and How to Diagnose Them

| Symptom | Cause to check | Resolution |
| --- | --- | --- |
| Traces show two steps with the same name | Two Advisors share `getName()` | Use distinct names; validate config at startup |
| Renaming did not change order | `getName()` does not sort the chain | Check `getOrder()` |
| Logger runs “first” yet sees history already added | Memory has order near `Integer.MIN_VALUE` | Print actual orders; define “before” relative to memory |
| Two Advisors share order, unstable behavior | Equal orders have no guarantee | Use distinct orders whenever there is a dependency |
| No memory despite Advisor attached | Missing `ChatMemory.CONVERSATION_ID` | Pass ID per request via `AdvisorSpec.param` |
| Two users' memories mixed | Shared ID, overwritten key, or missing auth check | Generate canonical ID from backend; forbid overwriting framework keys |
| `ClassCastException` in context | Same key holds multiple types | Registry/namespace, `instanceof`, and fail fast |
| An Advisor flag flips unexpectedly | Two components use the same key or singleton field | Single-writer keys, per-request local state |
| RAG retrieves wrong tenant's docs | Vector scope inconsistent with memory scope | Enforce permissions and metadata filters at the source |
| Custom Advisor doesn't run in stream | Implemented only `CallAdvisor` | Add `StreamAdvisor` and test `.stream()` |
| Final event missing when stream cancelled | Publisher did not complete | Distinguish COMPLETE/ERROR/CANCEL |
| Context “disappears” on the next turn | Misunderstood context lifetime | Use repository/event log for durable persistence |
| Unexpected token/cost spike | Advisor calls next repeatedly or retrieval repeats | Track model calls, budgets, and idempotency |
| Code fails to compile after upgrade | Copied `AdvisedRequest` or old memory APIs | Check Spring AI 2.0+ Javadoc and migration notes |

## 16. Case Study Exercise

**Scenario:** A Java training app shares a single `ChatClient`. Team A writes `TenantScopeAdvisor`, Team B writes `LearningTraceAdvisor`, and Team C enables `MessageChatMemoryAdvisor` and `VectorStoreChatMemoryAdvisor`. Two learners both have a thread named `"lesson-1"`, belonging to two different tenants.

The initial custom Advisors have:

```text
TenantScopeAdvisor:
  getName() = "Advisor"
  getOrder() = -100
  context key = "conversationId"

LearningTraceAdvisor:
  getName() = "Advisor"
  getOrder() = -100
  context key = "conversationId"

MessageChatMemoryAdvisor:
  getOrder() = Ordered.HIGHEST_PRECEDENCE + 200
```

**Tasks:**

1. Identify at least **three collisions** across names, orders, and context in the setup above.
2. Rename `getName()` for both custom Advisors using a namespaced convention without exposing user IDs.
3. Choose an order value so validation runs **before** memory (and explain why `-100` fails to do so when memory is at `HIGHEST_PRECEDENCE + 200`).
4. Define three separate keys: Spring AI's canonical conversation ID, a trace request ID, and a compact validation flag; specify owner/type/lifetime for each.
5. Suppose tenants A and B both have thread `"lesson-1"`. How must the backend generate/resolve the conversation ID so history is never cross-read?
6. Write a `CallAdvisor` that preserves `ChatMemory.CONVERSATION_ID`, adds a marker via `request.mutate().context(...)`, and calls `nextCall` exactly once.
7. Write a test demonstrating that two Advisors with `getOrder()=0` do not have a guaranteed order.
8. Write tests showing the custom Advisor rejects an `Integer` request ID and a pre-existing marker.
9. Extend to `.stream()`: which state belongs to each subscription, how to record `ON_COMPLETE/CANCEL`, and why not use a shared `ThreadLocal`?
10. When a user deletes a conversation, distinguish deleting `ChatMemoryRepository`, Vector Store, audit logs, and keys that exist only in request context.
11. If tokens jump sharply after adding RAG, how will you measure retrieval counts, Advisor placement, and model calls?

**Core check:** `getName()` must be distinct; smaller `getOrder()` runs earlier on the request path and reverses on response; each context key has one owner and an explicit type. `ChatMemory.CONVERSATION_ID` is a mandatory per-request framework key, **never to be used for trace IDs** and never replacing authentication/authorization.

## 17. Deployment Checklist and References

### Pre-Release Checklist

- [ ] Every Advisor in the chain has a stable, distinct `getName()` containing no PII.
- [ ] Logically dependent Advisors do not share the same `getOrder()`.
- [ ] Verified actual orders of memory, tool calling, and business Advisors.
- [ ] Accounted for requests running in ascending order and responses in reverse.
- [ ] Maintained a context key registry with owner/type/schema/lifetime for custom keys.
- [ ] Never hijacked `ChatMemory.CONVERSATION_ID`, `VectorStoreChatMemoryAdvisor.TOP_K`, or other framework keys.
- [ ] Never placed raw user input into keys used for scope/authorization.
- [ ] Important data has permissions issued/verified in the service before calling `ChatClient`.
- [ ] Custom Advisors use `request.mutate().context(key,value).build()` when producing modified requests.
- [ ] Checked for collisions, nulls, wrong types, and never silently overwritten keys.
- [ ] Tested both `CallAdvisor` and `StreamAdvisor` if logic applies to both.
- [ ] Never used singleton mutable fields or `ThreadLocal` as a shared conversation ID.
- [ ] Tested two users/tenants with distinct IDs and RAG metadata filters.
- [ ] Verified idempotency, token limits, retention, and concurrent requests.
- [ ] Logs/metrics exclude verbatim prompts, sensitive context, and tool arguments.
- [ ] When upgrading Spring AI, re-verified reserved keys and default orders of the target release.

### Official Spring AI Documentation

- [Spring AI 2.0 — Advisors API: getName, getOrder, CallAdvisor, and StreamAdvisor](https://docs.spring.io/spring-ai/reference/2.0/api/advisors.html)
- [Spring AI 2.0.1 — Javadoc Advisor and order constants](https://docs.spring.io/spring-ai/docs/2.0.1/api/org/springframework/ai/chat/client/advisor/api/Advisor.html)
- [Spring AI 2.0.1 — Javadoc ChatClientRequest: prompt/context/mutate](https://docs.spring.io/spring-ai/docs/2.0.1/api/org/springframework/ai/chat/client/ChatClientRequest.html)
- [Spring AI 2.0.1 — Javadoc ChatClientRequest.Builder.context](https://docs.spring.io/spring-ai/docs/2.0.1/api/org/springframework/ai/chat/client/ChatClientRequest.Builder.html)
- [Spring AI 2.0.1 — Javadoc ChatClientResponse and Builder](https://docs.spring.io/spring-ai/docs/2.0.1/api/org/springframework/ai/chat/client/ChatClientResponse.html)
- [Spring AI 2.0 — ChatClient API and per-request Advisor parameters](https://docs.spring.io/spring-ai/reference/2.0/api/chatclient.html)
- [Spring AI 2.0 — Chat Memory and mandatory conversation ID](https://docs.spring.io/spring-ai/reference/2.0/api/chat-memory.html)
- [Spring AI — Tool Calling and memory placement outside the tool loop](https://docs.spring.io/spring-ai/reference/api/tools.html)
- [Spring AI 2.0 — Upgrade Notes, conversation key changes](https://docs.spring.io/spring-ai/reference/2.0/upgrade-notes.html)
- [Spring AI — Session Memory API and context keys on the new branch](https://docs.spring.io/spring-ai/reference/api/session/chat-client.html)
- [Spring AI — Chat Memory deprecation and Session Memory migration guide](https://docs.spring.io/spring-ai/reference/api/chat-memory.html)

**Upgrade note:** starting in Spring AI **2.1.0**, traditional `ChatMemory`, `ChatMemoryRepository`, and `MessageChatMemoryAdvisor` APIs are marked deprecated in favor of **Session Memory**; `VectorStoreChatMemoryAdvisor` itself is not deprecated per current docs. Session Memory introduces **different context keys and Advisors** (such as `SessionMemoryAdvisor.SESSION_ID_CONTEXT_KEY`). Do not apply Spring AI 2.0 order assumptions or constants to Session Memory without checking the target release API.

**Conclusion:** Reliable Advisor customization begins with three small yet high-impact decisions: **distinct and stable Advisor names**, **orders reflecting true request/response dependencies**, and **namespaced context keys with clear ownership**. Combine them with service-layer conversation authorization, real-chain testing, bounded memory, and sensitive-data controls so a logging or retrieval tweak never corrupts an entire conversation.