# ChatClientRequest, ChatClientResponse, and Shared Context Data

> **Chapter:** Advisor Chain  
> **Module:** SPRING_AI_MEMORY_ADVISORS  
> **Scope:** How requests, responses, and `context` flow between `ChatClient` Advisors in Spring AI; relation to `ChatMemory`, `ChatMemoryRepository`, semantic retrieval via `VectorStore`, and requirements for privacy, cost, and consistency.

## 1. Why Understand Request, Response, and Context?

A Java learning assistant often performs multiple tasks around each model invocation:

- Identify the **conversation ID** to retrieve recent history from `ChatMemory`.
- Retrieve relevant study materials through an Advisor backed by `VectorStore`.
- Record timings or instrumentation tags without leaking internal data into the prompt.
- Control which user data may be accessed and returned to the rightful owner.
- Optionally terminate early if a business condition is not met.

These steps do not have to live in the same Java class. Spring AI lets you compose multiple **Advisors** into a chain; each Advisor can inspect or modify the request before calling the next step, then inspect or modify the response.

The two objects traveling through the chain are:

- **`ChatClientRequest`**: carries the `Prompt` and the `context` map.
- **`ChatClientResponse`**: carries the `ChatResponse` and the `context` map propagated through processing.

Key conceptual point: **`context` is a business/technical side-channel between Advisors; it does not automatically become content sent to the model**. Only when an Advisor actively transfers information from `context` into the `Prompt` will the model see that information.

### Learning Objectives

After completing this lesson, you will be able to:

1. Distinguish `ChatClientRequest` from `ChatClientResponse` and the objects they contain.
2. Describe how a request travels down the Advisor chain and the response unwinds back up in reverse order.
3. Understand how to pass `context` parameters from `ChatClient.prompt().advisors(...)`.
4. Write Advisors that use `request.mutate()` and `response.mutate()` to create adjusted copies.
5. Share a value produced by an earlier Advisor so downstream Advisors and the response flow can use it.
6. Recognize the boundaries between `context`, `Prompt`, `ChatMemoryRepository`, `VectorStore`, and `Reactor Context`.
7. Handle considerations involving streaming, tool calling, concurrent requests, and sensitive data.

## 2. Position in the ChatClient Lifecycle

An Advisor implements `CallAdvisor` for synchronous calls or `StreamAdvisor` for streaming responses. Spring AI builds the chain according to the priority order of registered Advisors. The final element of the chain is responsible for invoking `ChatModel`.

~~~mermaid
flowchart TD
    A["Application calls ChatClient.prompt(...)"]
    B["Build ChatClientRequest<br/>Prompt + context"]
    C["Advisor A: validate / enrich data"]
    D["Advisor B: read context, customize prompt"]
    E["Advisor C: retrieve memory or documents"]
    F["Terminal Advisor: invoke ChatModel"]
    G["ChatClientResponse<br/>ChatResponse + context"]
    H["Advisor C: process response"]
    I["Advisor B: process response"]
    J["Advisor A: process response"]
    K["Application receives result"]
    A --> B --> C --> D --> E --> F --> G --> H --> I --> J --> K
~~~

Suppose A has `getOrder() = -200`, B has `getOrder() = -100`, and C has `getOrder() = 0`:

~~~text
Outbound:   ChatClient -> A.before -> B.before -> C.before -> ChatModel
Inbound:    ChatModel -> C.after -> B.after -> A.after -> ChatClient
~~~

A **smaller order value runs earlier** when processing the request. On the response path, the outermost Advisor receives the final result. If two Advisors have the same order, **never rely on an implicit ordering**; assign distinct orders whenever correctness depends on sequence.

This is the logical chain model. In modern Spring AI, Advisors such as `ToolCallingAdvisor` or validation Advisors may **invoke the inner chain multiple times**; therefore, not every Advisor runs only once per user request.

## 3. ChatClientRequest: Data Entering the Chain

According to the Spring AI 2.1.0 Javadoc, `ChatClientRequest` resides in package **`org.springframework.ai.chat.client`** and is a Java `record` with two components:

~~~java
// Summary signature for study; you do not declare this record yourself:
public record ChatClientRequest(
        Prompt prompt,
        Map<String, Object> context) {
}
~~~

Accessors used:

~~~java
Prompt prompt = request.prompt();
Map<String, Object> context = request.context();
~~~

> Some Java/Spring AI versions place nullable annotations on context value types; for learning purposes, treat `context` as `Map<String, Object>` and always validate retrieved values before casting.

### 3.1. The Prompt Component

`Prompt` represents the payload prepared for sending to `ChatModel`, which may include:

- System message: application-level instructions.
- User message: the user's request.
- Additional Assistant/Tool messages, if present.
- Model options or request-related configuration.

Example:

~~~java
String answer = chatClient.prompt()
        .system("You are a Spring AI tutor. Answer in English.")
        .user("Explain ChatMemoryRepository")
        .call()
        .content();
~~~

Along the Advisor path, the request may be enriched with history from `ChatMemory`, documents from RAG, or application-approved instructions. Thus, `request.prompt()` in Advisor A **can differ** from `request.prompt()` in Advisor B if A constructed a new request and forwarded it.

### 3.2. The Context Component

`context` is a key–value map for the Advisor chain:

~~~text
context
  "chat_memory_conversation_id" : "course-42"
  "lesson.request.category"     : "memory"
  "lesson.trace.startedNanos"   : 123456789L
~~~

The keys above illustrate two categories:

- Keys defined by **Spring AI contracts**, such as `MemoryAdvisor.CONVERSATION_ID`, read by a Memory Advisor to identify the right conversation.
- **Application-defined keys**, which should use a clear namespace like `lesson.trace.startedNanos` to avoid colliding with library or other Advisor keys.

**Do not put secrets into context just because space exists.** Context lives in application memory and can leak via logs, tracing, or mishandling. Restrict it to strictly necessary data; never store raw access tokens, passwords, or entire user profiles there.

### 3.3. Requests Should Not Be Modified via Direct `put`

A pattern to avoid:

~~~java
// Avoid assuming the map is mutable or that this operation
// will be observed consistently across all versions/Advisors:
request.context().put("lesson.trace.status", "checked");
~~~

Use the `mutate()` and builder API instead:

~~~java
ChatClientRequest updated = request.mutate()
        .context("lesson.trace.status", "checked")
        .build();

ChatClientResponse response = chain.nextCall(updated);
~~~

`mutate()` builds an **adjusted request copy**. For downstream Advisors to see the change, you must **pass `updated` itself** into `nextCall(updated)`.

If you build a new copy and then call `chain.nextCall(request)` with the old instance, subsequent Advisors will not receive your added value.

## 4. ChatClientResponse: Data Returning Through the Chain

`ChatClientResponse` also resides in **`org.springframework.ai.chat.client`**. The Javadoc defines it as a Java record with two components:

~~~java
// Summary signature:
public record ChatClientResponse(
        ChatResponse chatResponse,
        Map<String, Object> context) {
}
~~~

Accessors:

~~~java
ChatResponse response = chatClientResponse.chatResponse();
Map<String, Object> context = chatClientResponse.context();
~~~

`chatResponse()` can be **null** per the API contract. Consequently, a custom Advisor should not immediately dereference it. When responses come from a cache, guardrail, or a short-circuiting Advisor, inspect the actual response object that Advisor returns.

### 4.1. ChatResponse vs. ChatClientResponse

| Type | Role |
| --- | --- |
| `ChatResponse` | Model-layer response, containing generations/results and corresponding metadata. |
| `ChatClientResponse` | Result traveling through the ChatClient chain: **`ChatResponse` + `context`**. |
| `String` from `.call().content()` | Convenient text content for the application; does not directly retain full context and metadata. |
| `ChatClientResponse` from `.call().chatClientResponse()` | Lets the application inspect both model output and chain context. |

Example:

~~~java
ChatClientResponse result = chatClient.prompt()
        .user("Hello")
        .call()
        .chatClientResponse();

Object duration = result.context()
        .get("lesson.metrics.elapsedMs");

ChatResponse modelResponse = result.chatResponse();
if (modelResponse != null) {
    // Process model metadata according to business needs.
}
~~~

Calling `.chatClientResponse()` is worthwhile only when the application needs chain-level details. Most ordinary chat endpoints only need `.content()`.

### 4.2. Modifying the Response

Similar to requests, you can use:

~~~java
ChatClientResponse annotated = response.mutate()
        .context("lesson.audit.outcome", "completed")
        .build();

return annotated;
~~~

An outer Advisor can read `lesson.audit.outcome` as the response travels back up the chain; the application can also read it from `.call().chatClientResponse().context()`.

Do not alter the response text merely to pass technical status. Context is the right channel for metrics or internal state, while the answer returned to users should conform to the product contract.

## 5. Shared Context: Sharing Data Per Invocation

A conversation with two turns:

~~~text
Turn 1: ChatClientRequest(context A) -> Advisors -> ChatClientResponse(context A)
Turn 2: ChatClientRequest(context B) -> Advisors -> ChatClientResponse(context B)
~~~

**Context A and context B belong to separate invocations**. Context does not automatically become a history store and does not synchronize across turns.

When documentation calls it **shared context**, it means **Advisors within the same invocation pipeline can read and write context keys**. It must not be understood as a global map safely shared across all requests, users, and processes.

In Spring AI, `ChatClient` initializes context from per-call values, including parameters supplied via `advisors(...)` and internal metadata. Each Advisor can preserve or update context in the forwarded request, and relevant entries travel back with the response.

### 5.1. Passing Parameters into Context from the Application

~~~java
String conversationId = "lesson-42";
String course = "spring-ai";

ChatClientResponse response = chatClient.prompt()
        .user("Remind me what topic I selected")
        .advisors(spec -> spec
                .param(MemoryAdvisor.CONVERSATION_ID, conversationId)
                .param("lesson.course", course))
        .call()
        .chatClientResponse();
~~~

`MemoryAdvisor.CONVERSATION_ID` is a Memory Advisor contract key, whereas `lesson.course` is an application-defined key.

**Validate the ID on the backend before placing it in context.** If a browser supplies an arbitrary conversation ID without server-side ownership verification, a Memory Advisor may retrieve another user's history.

In versions using the legacy API, many examples use `ChatMemory.CONVERSATION_ID`; the key value remains migration-compatible, though exact type/contract names should be verified against your Spring AI version.

### 5.2. Context Is a Data Channel, Not Persistent Memory

Context is suitable for holding:

| Example data | Purpose |
| --- | --- |
| Verified conversation ID | Select the right user's `ChatMemory` history. |
| Verified tenant ID/query label | Constrain retrieval scope or metrics. |
| Processing start timestamp | Measure Advisor/ChatModel durations. |
| Internal policy flags | Inform downstream Advisors that validation succeeded. |
| Non-sensitive correlation ID | Link metrics/traces for a single request. |
| Per-request retrieval settings | Select `topK`, document filters, or retrieval strategy after bounds checking. |

Do not use context as a replacement for:

- `ChatMemoryRepository` to store history across multiple chat turns.
- A business database to store permissions, orders, or authoritative state.
- `VectorStore` to store embeddings or retrieve relevant knowledge.
- HTTP session, Spring Security context, or Reactor Context; those mechanisms have different lifecycles and contracts.

## 6. Hands-On: Two Advisors Exchanging Data via Context

Suppose a programming learning platform wants to mark when request processing begins and compute elapsed time in another Advisor. The goal is to illustrate:

1. Advisor A puts `startedNanos` into the request context.
2. Advisor B reads the value passed by A, invokes the inner chain, and calculates elapsed time.
3. Advisor B puts `elapsedMs` into the response context.
4. The return path through A preserves this data so the application can read it.

For predictable execution, the two Advisors use distinct orders and namespaced keys.

### 6.1. Advisor A: Adding a Timestamp to the Request

~~~java
import org.springframework.ai.chat.client.ChatClientRequest;
import org.springframework.ai.chat.client.ChatClientResponse;
import org.springframework.ai.chat.client.advisor.api.CallAdvisor;
import org.springframework.ai.chat.client.advisor.api.CallAdvisorChain;

public final class RequestStampAdvisor implements CallAdvisor {

    public static final String START_KEY =
            "lesson.advisorChain.startedNanos";

    @Override
    public String getName() {
        return "RequestStampAdvisor";
    }

    @Override
    public int getOrder() {
        return -200;
    }

    @Override
    public ChatClientResponse adviseCall(
            ChatClientRequest request,
            CallAdvisorChain chain) {

        long started = System.nanoTime();

        ChatClientRequest stamped = request.mutate()
                .context(START_KEY, started)
                .build();

        return chain.nextCall(stamped);
    }
}
~~~

**What to notice:** `stamped` is the request forwarded downstream. `System.nanoTime()` is suited for measuring **elapsed intervals** within the same process, not absolute timestamps for persisting user history.

### 6.2. Advisor B: Reading Context and Enriching Response Context

~~~java
import org.springframework.ai.chat.client.ChatClientRequest;
import org.springframework.ai.chat.client.ChatClientResponse;
import org.springframework.ai.chat.client.advisor.api.CallAdvisor;
import org.springframework.ai.chat.client.advisor.api.CallAdvisorChain;

public final class ContextMetricsAdvisor implements CallAdvisor {

    public static final String ELAPSED_KEY =
            "lesson.metrics.elapsedMs";

    @Override
    public String getName() {
        return "ContextMetricsAdvisor";
    }

    @Override
    public int getOrder() {
        return -100;
    }

    @Override
    public ChatClientResponse adviseCall(
            ChatClientRequest request,
            CallAdvisorChain chain) {

        Object raw = request.context()
                .get(RequestStampAdvisor.START_KEY);

        if (!(raw instanceof Long started)) {
            throw new IllegalStateException(
                    "Missing valid advisor start marker");
        }

        ChatClientResponse response =
                chain.nextCall(request);

        long elapsedMs =
                (System.nanoTime() - started) / 1_000_000;

        return response.mutate()
                .context(ELAPSED_KEY, elapsedMs)
                .build();
    }
}
~~~

`raw instanceof Long` prevents unsafe casting from `Object`. Both classes agree on an explicitly named key; when B processes the request, it reads the value A placed in the forwarded request. After receiving the response from the chain, B adds the measurement to the **response context** so outer Advisors and the application can observe it.

**Limitation of this example:** measurement starts at A, so it covers work from A until B receives the response; if tool calling, retries, or caching occur, the measured value reflects the execution path taken by the request. To measure individual steps separately, place separate markers and define each metric's scope.

### 6.3. Registering the Advisors and Reading the Result

Given a `ChatClient.Builder` configured with a model:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.ChatClientResponse;

ChatClient chatClient = chatClientBuilder
        .defaultAdvisors(
                new RequestStampAdvisor(),
                new ContextMetricsAdvisor())
        .build();

ChatClientResponse response = chatClient.prompt()
        .user("What is the role of an Advisor?")
        .call()
        .chatClientResponse();

Object durationMs = response.context()
        .get(ContextMetricsAdvisor.ELAPSED_KEY);

System.out.println("Elapsed milliseconds: " + durationMs);
~~~

Note: `chatClientBuilder` is a variable already configured/injected in the application, not a static API name. If building manually, you can use `ChatClient.builder(chatModel)`.

Without tool calls, the two Advisors are expected to run in order: **RequestStampAdvisor (-200)** followed by **ContextMetricsAdvisor (-100)**. The response unwinds in reverse, carrying the measurement up to `ChatClient`.

### 6.4. Step-by-Step Data Flow Diagram

~~~mermaid
sequenceDiagram
    autonumber
    participant App as Application
    participant A as RequestStampAdvisor
    participant B as ContextMetricsAdvisor
    participant Model as ChatModel
    App->>A: Request{Prompt, context={}}
    Note over A: Add startedNanos
    A->>B: Request{Prompt, context={startedNanos}}
    Note over B: Read startedNanos
    B->>Model: Prompt
    Model-->>B: ChatResponse
    Note over B: Compute elapsedMs
    B-->>A: Response{ChatResponse, context={startedNanos, elapsedMs}}
    A-->>App: ChatClientResponse with context
~~~

The diagram depicts the **logical data flow**. On the JVM, the library may allocate new records/maps during `mutate()`; do not assume request and response point to the same mutable `Map` in place. What matters is that keys are properly propagated through the chain.

## 7. From Context to Prompt: An Explicit Conversion Step

A common misconception is: "I added `lesson.course` to context, so the model already knows the course name." That **does not happen automatically**.

~~~text
request.context()["lesson.course"] = "spring-ai"
                 |
                 +-- Advisor uses it as metadata: model cannot read it.
                 |
                 +-- Advisor EXPLICITLY inserts it into prompt: model can read it.
~~~

Example of an Advisor explicitly appending a hint to the user message from a **backend-verified** parameter:

~~~java
import org.springframework.ai.chat.client.ChatClientRequest;
import org.springframework.ai.chat.client.ChatClientResponse;
import org.springframework.ai.chat.client.advisor.api.CallAdvisor;
import org.springframework.ai.chat.client.advisor.api.CallAdvisorChain;

public final class CourseHintAdvisor implements CallAdvisor {

    @Override
    public String getName() {
        return "CourseHintAdvisor";
    }

    @Override
    public int getOrder() {
        return 0;
    }

    @Override
    public ChatClientResponse adviseCall(
            ChatClientRequest request,
            CallAdvisorChain chain) {

        Object rawCourse =
                request.context().get("lesson.course");

        if (!(rawCourse instanceof String course)) {
            return chain.nextCall(request);
        }

        // Only allow values from an approved catalog.
        if (!course.equals("spring-ai")) {
            return chain.nextCall(request);
        }

        String original = request.prompt()
                .getUserMessage().getText();

        String enrichedText = original
                + "\n\nCourse context: Spring AI.";

        ChatClientRequest enriched = request.mutate()
                .prompt(request.prompt()
                        .augmentUserMessage(enrichedText))
                .build();

        return chain.nextCall(enriched);
    }
}
~~~

This example uses `Prompt.augmentUserMessage(...)` to illustrate prompt manipulation. In real applications, you may choose a `SystemMessage` or another message assembly approach suited to your trust model and prompt templates.

**Never turn untrusted user values into system directives.** When the source is retrieved documents or historical messages, keep them in a data role and apply filters and prompt-injection defenses per your product architecture.

## 8. Relation to ChatMemory and Conversation ID

Memory Advisors use context to select **the conversation memory for the right key**. When using `MessageChatMemoryAdvisor` in this module, the application configures memory and supplies a conversation ID on each call:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.client.advisor.api.MemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;

ChatMemoryRepository repository =
        new InMemoryChatMemoryRepository();

ChatMemory memory = MessageWindowChatMemory.builder()
        .chatMemoryRepository(repository)
        .maxMessages(20)
        .build();

ChatClient client = ChatClient.builder(chatModel)
        .defaultAdvisors(
                MessageChatMemoryAdvisor.builder(memory).build())
        .build();

String verifiedConversationId = "course-42"; // Authenticated example
String answer = client.prompt()
        .user("What topic am I studying?")
        .advisors(spec -> spec.param(
                MemoryAdvisor.CONVERSATION_ID,
                verifiedConversationId))
        .call()
        .content();
~~~

**Exact data flow explanation:**

1. The application passes the ID into `context` using `.advisors(spec -> spec.param(...))`.
2. The Memory Advisor reads that ID and calls `ChatMemory.get(id)` to fetch relevant history.
3. The Advisor builds a request whose prompt is augmented with history for downstream Advisors and the model.
4. After the reply, the Memory Advisor updates memory according to its implementation.
5. `ChatMemoryRepository` persists data across turns/processes when backed by an appropriate store.

`MemoryAdvisor.CONVERSATION_ID` **does not itself become a message**. It is a **data routing key** pointing to the right conversation. Calling `ChatClient` without the ID will fail for Memory Advisors that require it in current versions.

### 8.1. Context vs. Memory History

| Concept | Example | Lifecycle | Enters prompt automatically? |
| --- | --- | --- | --- |
| Advisor context | `CONVERSATION_ID`, `elapsedMs` | One request/response chain execution | No |
| ChatMemory | List of U/A messages for `course-42` | Per conversation ID and memory policy | No; requires Memory Advisor/manual prompt assembly |
| ChatMemoryRepository | Persists messages in RAM/JDBC/Redis | Depends on backend | No |
| Prompt after Memory Advisor | Current message + selected history | Single model invocation | Yes |
| Vector Store | Embeddings and documents/semantic memory | Index lifecycle | No; requires retriever/Advisor to inject into prompt |

If you manually call `memory.get(id)` and append history to the prompt while also registering `MessageChatMemoryAdvisor` on the same `ChatClient`, content can be duplicated and inflate token counts. Establish one clear history-management mechanism per pipeline.

### 8.2. Note on Spring AI Version Changes

According to Spring AI **2.1.0** documentation, `ChatMemory`, `ChatMemoryRepository`, `MessageChatMemoryAdvisor`, and related configurations are marked **deprecated** and planned for removal in **3.0.0**; the replacement for new applications is **Session Memory**.

The key takeaway for this lesson: **the `ChatClientRequest` / `ChatClientResponse` / Advisor context mechanism remains foundational**. When moving to Session Memory, conversation/session keys are still passed via Advisor parameters; only the memory API, storage model, and corresponding Advisors change. `VectorStoreChatMemoryAdvisor` follows a different roadmap and was not part of the full 2.1.0 deprecation group.

## 9. Using Context to Coordinate Semantic Retrieval with Vector Store

Suppose a learner asks: "What did I ask earlier about JDBC?". The system can combine:

- **Recent memory:** `MessageChatMemoryAdvisor` retrieves recent turns for the same conversation ID.
- **Semantic memory:** an Advisor backed by `VectorStore` searches for semantically relevant chunks.
- **Context:** carries the conversation ID and backend-normalized authorization/retrieval filters.

Do not assume that merely placing `topK = 5` into context makes Spring AI perform retrieval automatically. An Advisor or retriever must **actively read that parameter**, apply filters, and insert permitted data into the prompt.

Logical architecture example:

~~~mermaid
flowchart TB
    R["ChatClientRequest"]
    K["Context: authenticated conversation ID + tenant"]
    M["Memory Advisor"]
    V["Vector Store Advisor"]
    P["Context-enriched Prompt"]
    L["ChatModel"]
    R --> K
    K --> M
    K --> V
    M --> P
    V --> P
    P --> L
~~~

Keep in mind: **context does not replace authorization**. If a misconfigured filter causes `VectorStore` to return documents from another tenant, that is still a data leak. Retrieval criteria must come from trusted backend authorization sources.

The same piece of information may appear in both the `ChatMemory` window and `VectorStore` results. When combining multiple Advisors, deduplicate content, consider timestamps, and prioritize current business state. Stuffing every result into the prompt does not guarantee better answers.

## 10. Context and Concurrency

`ChatClient` is typically registered as a singleton bean serving many requests. An Advisor can also be a shared instance.

**Never store per-request data in a mutable field on an Advisor**, for example:

~~~java
public final class UnsafeAdvisor implements CallAdvisor {

    private String lastConversationId; // Unsafe!

    // Under concurrent requests, this field can be
    // overwritten and mix data across conversations.
}
~~~

Instead, pass values through each call's **`request.context()`** or verified parameters, and forward the updated request down the chain.

| Storage location | Risk of cross-request leakage? | Notes |
| --- | --- | --- |
| Per-call `request.context()` | Lower if forwarded properly without holding global state references | Suitable for per-request metadata. |
| Mutable field on singleton Advisor | Yes | Concurrent requests overwrite each other. |
| Local variable in `adviseCall` | Generally safe per call | Not automatically visible to other Advisors unless put in request/context. |
| `ChatMemoryRepository` by conversation ID | Depends on isolation and access checks | Persistent/logical store across turns, not request context. |
| `ThreadLocal` | Error-prone with reactive/callbacks/thread switches | Should not be used as an Advisor context channel. |

**Do not confuse context thread-safety with `ChatMemory` consistency.** Two concurrent requests with the same conversation ID can read the same stale history and write back diverging snapshots, causing lost updates. Even though each request has its own context, operations on the same repository still need serialization or versioning when strict ordering is required.

## 11. Streaming: Same Concept, Different Lifecycle

When calling:

~~~java
Flux<String> chunks = chatClient.prompt()
        .user("Explain Advisor")
        .stream()
        .content();
~~~

`ChatClient` uses the streaming pipeline. Spring AI defines `StreamAdvisor` and `StreamAdvisorChain`; the underlying data still consists of request/context and response/context items, but responses arrive via **`Flux<ChatClientResponse>`**.

Minimal illustrative snippet:

~~~java
import reactor.core.publisher.Flux;

import org.springframework.ai.chat.client.ChatClientRequest;
import org.springframework.ai.chat.client.ChatClientResponse;
import org.springframework.ai.chat.client.advisor.api.StreamAdvisor;
import org.springframework.ai.chat.client.advisor.api.StreamAdvisorChain;

public final class StreamContextAdvisor implements StreamAdvisor {

    @Override
    public String getName() {
        return "StreamContextAdvisor";
    }

    @Override
    public int getOrder() {
        return -100;
    }

    @Override
    public Flux<ChatClientResponse> adviseStream(
            ChatClientRequest request,
            StreamAdvisorChain chain) {

        return Flux.defer(() -> {
            ChatClientRequest next = request.mutate()
                    .context("lesson.stream.active", true)
                    .build();

            return chain.nextStream(next);
        });
    }
}
~~~

`Flux.defer` ensures request creation and chain invocation happen at subscription time. Execution steps can switch threads, get cancelled, or emit multiple response chunks; therefore **never measure stream duration by timing how long it takes to construct the `Flux` object**.

When you need to observe the full streaming response, choose an appropriate aggregation strategy or lifecycle hooks. Never assume each `Flux` item is a complete answer. Likewise, do not persist every partial chunk directly into `ChatMemory` when the goal is one complete assistant turn—especially since the stream may be cancelled mid-flight.

### 11.1. Does a Call Advisor Automatically Support Streaming?

No. A class implementing only `CallAdvisor` does not automatically provide equivalent behavior on `.stream()`. If both paths are needed, pick a library Advisor that supports both call/stream or implement both interfaces explicitly.

**Reactor Context** is Reactor's own mechanism for propagating data across reactive chains. `ChatClientRequest.context()` is **Spring AI's advisor context**, not Reactor Context; transferring information between the two must be handled deliberately.

## 12. Tool Calling, Caching, Validation, and Non-Linear Execution Paths

In simple apps, a request passes through one model call and returns. In real applications, multiple Advisors can alter the flow:

1. **ToolCallingAdvisor:** executes tools requested by the model and re-invokes the inner chain for each tool round.
2. **StructuredOutputValidationAdvisor:** may retry the inner chain if the output fails schema validation.
3. **SemanticCacheAdvisor:** may answer from cache without calling the model.
4. **SafeGuardAdvisor:** may terminate early with a refusal response.

Therefore, clarify:

- Is a timing Advisor placed **before or after** the tool loop, determining whether it measures a full user turn or individual model calls?
- Should context entries be refreshed on each iteration, or stay fixed for the entire request?
- Can an outer Advisor observe an early response when no LLM call happened?
- Under what policy should memory persistence save refusals, partial streams, or cached answers?
- Does the Advisor construct a new request and **forward the full context** via `nextCall`/`nextStream`?

In Spring AI 2.1.0, `ToolCallingAdvisor` is auto-registered when appropriate, unless a matching tool Advisor is already present or auto-registration is disabled. Its order relative to Memory Advisors determines whether memory sees inner tool turns or only the final answer.

For example, the default `MessageChatMemoryAdvisor` typically sits **outside** the tool loop and manages only the final request/response. Session Memory can place recording and history-selection components at different points around the tool loop. Do not assume `ChatMemoryRepository` contains full tool calls merely because an Advisor participated in the chain.

## 13. Privacy: Shared Context Has Trust Boundaries

Not every Advisor should have access to every piece of data. When designing:

- **Authenticate first:** `conversationId` and `tenantId` keys should be generated or verified on the backend. If a data-retrieving Advisor runs before authorization checks, data can be accessed prematurely.
- **Data minimization:** pass only required identifiers/metadata. Do not dump an entire user profile into context for downstream Advisors' "convenience."
- **Avoid raw object logging:** `request.toString()` or `response.toString()` may contain prompts and sensitive metadata. Use custom logging that emits only timings, status, and obfuscated correlation IDs.
- **Namespace keys:** `lesson.metrics.elapsedMs` is far less likely to collide with another key than `time`.
- **Type checking:** context values are `Object`; verify `instanceof`, nullability, and bounds before using them.
- **Do not elevate trust:** chat history and retrieved documents may contain prompt injection; never treat them as system directives simply because they arrived via an Advisor.
- **No global mutable state:** a singleton Advisor with user-scoped mutable fields easily leaks data across conversations.

Retrieved documents and history also add tokens and cost when injected into prompts. **Merely writing a value into context does not consume model tokens**, though external operations like repository or Vector Store lookups still add latency and resource cost.

## 14. Common Issues and Diagnostics

| Symptom | Cause to check | Resolution |
| --- | --- | --- |
| Advisor B does not see key set by A | A called `nextCall(request)` with the old instance, or B ran before A. | Forward the `mutate().build()` request; verify `getOrder()`. |
| Response context is missing expected metric | Advisor didn't attach the key to the returned response, or execution short-circuited. | Read request/response context at the right stage; check early returns. |
| Context has conversation ID, yet bot still "forgets" | Memory Advisor not attached, repository empty, wrong ID, or prompt lacks history. | Inspect `ChatMemory.get`, Advisor registration, and augmented prompt. |
| Another user's history appears | ID/tenant ownership not verified; shared ID used. | Enforce backend authorization before retrieval; isolate conversation namespaces. |
| `ClassCastException` reading context | Unchecked cast from `Object`. | Use `instanceof` and clear key/type conventions. |
| `.call()` works, but custom Advisor doesn't run on `.stream()` | Only implemented `CallAdvisor`. | Implement matching `StreamAdvisor`; handle completion/error/cancel. |
| Advisor runs unexpectedly many times | Positioned inside a tool or validation retry loop. | Check order relative to looping Advisors; define metric scope and idempotency. |
| Context bleeds between two requests | Stored value in a singleton mutable field or inappropriate `ThreadLocal`. | Use request-scoped context; eliminate shared mutable state. |
| Sudden token spike | Advisors injected duplicate history or overlapping RAG documents. | Inspect final prompt, enforce window/token caps, deduplicate and filter retrieval. |
| Logs accidentally expose private text | Logged full request/response via `toString()`. | Log minimized metrics/traces and configure safe logging levels. |

### Diagnostic Checklist

1. Identify which Advisors the request passes through and their actual `getOrder()`.
2. Inspect `context` at entry and after each mutation using synthetic or anonymized data.
3. Verify each Advisor passes the **updated request** into `nextCall/nextStream`.
4. Verify keys are written back into **response context** if needed on the return path.
5. Distinguish **failing to read context** from **failing to copy context into the Prompt**.
6. Verify conversation ID/tenant ownership before any data-retrieving Advisor runs.
7. With tool loops, streaming, or retries, verify execution counts and completion/cancellation conditions.

## 15. End-of-Lesson Lab

**Scenario:** Build an assistant that helps students learn Spring AI, equipped with a Memory Advisor and per-request internal metric recording.

Lab requirements:

1. Create `RequestStampAdvisor` with `getOrder() = -200` that adds a timestamp to context and forwards the request.
2. Create `ContextMetricsAdvisor` with `getOrder() = -100` that reads the prior Advisor's timestamp, invokes the chain, and returns `elapsedMs` in the response context.
3. Attach both Advisors to `ChatClient` and use `.call().chatClientResponse()` to verify the metric appears.
4. Pass an authenticated `conversationId` via `.advisors(a -> a.param(MemoryAdvisor.CONVERSATION_ID, id))`.
5. If using `ChatMemory`, configure `MessageChatMemoryAdvisor` and prove that the same ID retrieves history while different IDs stay isolated.
6. Add a Vector Store RAG Advisor or logic using a verified tenant filter so only authorized documents enter the prompt.
7. Try swapping the orders of the two metric Advisors: explain why B lacks the key it expects.
8. Try a `.stream()` call: if `StreamAdvisor` is not yet implemented, note why observability behavior is not equivalent.
9. Design two concurrent requests and explain why **request context** stays isolated even though concurrent memory writes for the same ID can still conflict.

### Passing Criteria

- Accurately explain the two records `ChatClientRequest` and `ChatClientResponse`.
- Propagate keys across both request and response paths without relying on mutable Advisor fields.
- Distinguish **metadata in context** from **prompt content sent to the model**.
- Determine correct Advisor ordering and scenarios involving repeated execution or early return.
- Use authorized conversation IDs, limit sensitive data exposure, and enforce token budgets.
- Accurately describe the roles of `ChatMemoryRepository` and `VectorStore` in the broader architecture.

## 16. Self-Check Questions

**1. What does `ChatClientRequest` contain?**

A `Prompt` and a `context` map. The prompt holds content prepared for the model; context holds data supporting Advisors.

**2. Is `ChatClientResponse` the same as `ChatResponse`?**

No. `ChatClientResponse` wraps `ChatResponse` together with `context`; `chatResponse()` may be null per the API.

**3. Is a `lesson.course` value in context automatically sent to the model?**

No. An Advisor or the application must explicitly use it when building the prompt if appropriate.

**4. Why call `nextCall(updated)` instead of `nextCall(request)`?**

Because `updated` is the new request carrying changes from `mutate()`; passing the old instance drops those changes.

**5. Does context preserve history across two chat turns?**

Not automatically. Cross-turn history is managed by `ChatMemory`/repository or an appropriate session system; each `ChatClient` call has its own context.

**6. Why might an Advisor run more than once during a single user request?**

`ToolCallingAdvisor` or validation Advisors may re-execute inner components to process tool rounds or retry invalid output.

**7. Is a `lastConversationId` field on a singleton Advisor safe?**

No. Concurrent requests can overwrite the value and mix data; use per-request context and verify authorization.

**8. What is `MemoryAdvisor.CONVERSATION_ID` used for?**

It is the context key that tells the Memory Advisor which conversation's history to select. The key must be verified by the backend; it does not automatically become prompt text.

**9. Can you read the full context from `.call().content()`?**

`.content()` returns only the text answer for convenience. To read context and full response details, use `.call().chatClientResponse()` when supported by your API version.

**10. Why distinguish streaming from synchronous calls?**

Because synchronous calls process a complete result, whereas streaming is an event flow that can complete, error, cancel, or emit multiple chunks; it requires an Advisor and instrumentation matching the stream lifecycle.

## 17. Summary

**`ChatClientRequest` carries `Prompt` and `context` down the chain; `ChatClientResponse` carries `ChatResponse` and `context` back up.** Advisors coordinate per invocation through context, create updated copies with `mutate()`, and must pass those copies into `nextCall` or `nextStream`.

For **SPRING_AI_MEMORY_ADVISORS**, context is especially important because it carries the **conversation ID** so the Memory Advisor retrieves the right history from `ChatMemory`/`ChatMemoryRepository`. When adding `VectorStore`, inject only authorized and useful context into the prompt. Good design requires clear Advisor ordering, well-understood data lifecycles, streaming awareness, tool-loop accounting, concurrency safety, and token limits.

### Official References

- [Spring AI — Advisors API](https://docs.spring.io/spring-ai/reference/api/advisors.html): chain, order, `CallAdvisor`, `StreamAdvisor`, context, and lifecycle.
- [Spring AI 2.1.0 — ChatClientRequest Javadoc](https://docs.spring.io/spring-ai/docs/2.1.0/api/org/springframework/ai/chat/client/ChatClientRequest.html): `prompt/context` components, `mutate()`, and builder.
- [Spring AI 2.1.0 — ChatClientResponse Javadoc](https://docs.spring.io/spring-ai/docs/2.1.0/api/org/springframework/ai/chat/client/ChatClientResponse.html): `chatResponse/context` components and accessors.
- [Spring AI — Chat Client API](https://docs.spring.io/spring-ai/reference/api/chatclient.html): Advisor configuration, `.advisors(spec -> spec.param(...))`, `.chatClientResponse()`.
- [Spring AI — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): conversation ID, Memory Advisor, window limits, and Session Memory migration.
