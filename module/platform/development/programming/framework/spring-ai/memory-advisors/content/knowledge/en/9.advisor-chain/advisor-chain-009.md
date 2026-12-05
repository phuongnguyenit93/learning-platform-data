# Short-Circuiting the Chain, Early Responses, and Memory Impact in Spring AI

## 1. Why Can Stopping One Advisor Alter a Chatbot's Memory?

Imagine a study-advisor chatbot using `ChatClient` with three processing steps: verifying access permissions, loading history via `MessageChatMemoryAdvisor`, and calling the model. When a user hits their quota, the application wants to immediately return `"You have exceeded today's question limit"` **without calling the model**.

It sounds simple: an Advisor checks quota and responds early. Yet several questions follow:

- Is the blocked question written to `ChatMemory`?
- If a cache returns an old answer, is the new exchange added to history?
- If the permission-checking Advisor runs **after** the Memory Advisor, was history already read before permissions were verified?
- If an instrumentation Advisor already ran before the block, do counters and logs close properly when the chain short-circuits?
- With streaming, could an early response leak partial data or persist an incomplete answer?

These questions lead to the topic of **short-circuiting the chain, returning early responses, and their impact on memory**.

This lesson belongs to the **Advisor Chain** chapter of the **SPRING_AI_MEMORY_ADVISORS** module, which covers managing Spring AI conversation context with `ChatMemory`, `ChatMemoryRepository`, and Advisors attached to `ChatClient`; practicing message persistence/retrieval, window limits, semantic memory from Vector Store, and controlling privacy, cost, and consistency.

### Learning Objectives

After this lesson, you will be able to:

1. Explain the role of `nextCall(...)` and `nextStream(...)` in the Advisor chain.
2. Distinguish **short-circuiting the chain** from **fast responses that still invoke other Advisors**.
3. Predict which Advisors already ran, which did not run, and what post-processing may still execute.
4. Analyze scenarios where `MessageChatMemoryAdvisor` sits before or after an early-responding Advisor.
5. Define clear policies for saving—or not saving—blocked, cached, or errored turns.
6. Test logging, metrics, security, RAG, concurrency, and streaming under short-circuit conditions.

## 2. What Is an Advisor Chain?

In `ChatClient`, an Advisor extends the request/response processing pipeline. An Advisor can augment prompts, read memory, retrieve documents, apply guardrails, measure latency, or adjust results. Advisors are organized into an ordered chain.

In the common Spring AI 1.x API:

- `CallAdvisor` handles synchronous calls via `adviseCall(...)` and `CallAdvisorChain`.
- `StreamAdvisor` handles streaming calls via `adviseStream(...)` and `StreamAdvisorChain`.
- `ChatClientRequest` holds the request and Advisor context.
- `ChatClientResponse` holds response data and shared Advisor context.
- `getOrder()` defines priority in the chain; `getName()` provides the Advisor's name.
- Advisors choose whether to forward by calling `chain.nextCall(request)` or `chain.nextStream(request)`.

Depending on the Spring AI version, type names and how `ChatClientResponse` is constructed may vary; code snippets in this lesson follow the 1.x Advisor API pattern. When working on a newer API branch, verify the corresponding Javadoc and dependencies.

### Difference from a Standard Controller/Service

A controller can reject a request **before even creating** a `ChatClient` call. An Advisor runs **inside** the client chain, where steps like memory lookup and RAG may or may not have run already depending on ordering. Thus, placing a check in the controller versus inside an Advisor has different consequences for cost and data access.

## 3. How Does a Normal Chain Execute?

Suppose from outside to inside the order is:

```text
A: AuthorizationAdvisor
B: MessageChatMemoryAdvisor
C: RetrievalAdvisor
D: ChatModel
```

In a synchronous flow, picture:

```mermaid
sequenceDiagram
    autonumber
    participant C as ChatClient
    participant A as AuthorizationAdvisor
    participant M as MemoryAdvisor
    participant R as RetrievalAdvisor
    participant L as ChatModel
    C->>A: request
    A->>M: nextCall(request)
    M->>R: nextCall(request with history)
    R->>L: nextCall(request with context)
    L-->>R: model response
    R-->>M: response
    M-->>A: response and memory update if appropriate
    A-->>C: response
```

Key point: when an Advisor calls `nextCall(...)`, **control passes to the next step**, then returns to the prior Advisor to execute post-call logic. This is an around-invocation pattern.

Conceptual example:

```java
ChatClientResponse adviseCall(
        ChatClientRequest request,
        CallAdvisorChain chain) {

    before(request); // Before downstream steps

    ChatClientResponse response = chain.nextCall(request);

    after(response); // After downstream returns

    return response;
}
```

This is **pseudocode** illustrating the shape of execution. `before` and `after` are example helper names, not built-in APIs.

### Inbound and Outbound Order

If A wraps B wraps C:

```text
A.before
  B.before
    C.before
      ChatModel
    C.after
  B.after
A.after
```

Advisors may differ from a strict `before / next / after` template. Nonetheless, the diagram shows why "skipping the next step" does not automatically undo actions already executed before that point.

## 4. Short-Circuit: What Does Skipping `next` Mean?

An Advisor has the right **not to call `nextCall(...)`** and instead directly return a valid `ChatClientResponse`. That is short-circuiting. When it happens:

- Advisors **downstream** of the stopping point are not called on this turn.
- `ChatModel` at the end of the chain is not called, assuming no earlier step invoked it.
- Outer Advisors **upstream** that already entered the call still receive the response and execute their post-`nextCall(...)` logic.
- Side effects that already happened (repository reads, tool calls, logging, message writes, vector retrieval) **are not automatically rolled back**.

Illustration:

```mermaid
flowchart TD
    A[ChatClient calls AuthorizationAdvisor] --> B{Allowed?}
    B -->|Yes| C[MemoryAdvisor: read history]
    C --> D[RetrievalAdvisor]
    D --> E[ChatModel]
    E --> F[Return normal response]
    B -->|No| G[Build refusal response immediately]
    G --> H[Return directly to ChatClient]
```

If `AuthorizationAdvisor` at the head of the chain returns immediately when unauthorized, `MemoryAdvisor` and `RetrievalAdvisor` are never entered, and the model never sees the blocked question.

### Returning Early Does Not Mean "Success"

An early response might be a quota limit notice, an unauthorized warning, a prompt to supply missing input, or a cached answer. Returning a response from an Advisor **does not prove** the model ran, memory was updated, or the business action succeeded. Applications should attach explicit metadata to distinguish response sources.

### Early Responses Must Never Fabricate Fake Data

Suppose a user asks for order status. If unauthorized, the response should refuse or request authentication—not return `"Order delivered"` to appease the user. Short-circuiting only alters execution flow; it never increases data trustworthiness.

## 5. CallAdvisor Example with Normal and Short-Circuit Branches

The structure of a `CallAdvisor` can be illustrated as:

```java
import org.springframework.ai.chat.client.advisor.api.CallAdvisor;
import org.springframework.ai.chat.client.advisor.api.CallAdvisorChain;
import org.springframework.ai.chat.client.advisor.api.ChatClientRequest;
import org.springframework.ai.chat.client.advisor.api.ChatClientResponse;

class QuotaAdvisor implements CallAdvisor {

    private final QuotaPolicy quotaPolicy;
    private final EarlyResponseFactory responseFactory;

    QuotaAdvisor(QuotaPolicy quotaPolicy,
                 EarlyResponseFactory responseFactory) {
        this.quotaPolicy = quotaPolicy;
        this.responseFactory = responseFactory;
    }

    @Override
    public ChatClientResponse adviseCall(
            ChatClientRequest request,
            CallAdvisorChain chain) {

        if (!quotaPolicy.isAllowed(request)) {
            // Do not call chain.nextCall(...): stop the chain here.
            return responseFactory.quotaExceeded(request);
        }

        // Only valid requests proceed to subsequent Advisors.
        return chain.nextCall(request);
    }

    @Override
    public String getName() {
        return "quotaAdvisor";
    }

    @Override
    public int getOrder() {
        return 5;
    }
}
```

**Scope limitation of this example:** `QuotaPolicy` and `EarlyResponseFactory` are **application-defined abstractions**, not Spring AI classes. Constructing a `ChatClientResponse` from a business result must use the constructor/builder matching your version. This code is a *design skeleton*, not a standalone compilable class without those two helpers.

Separating `responseFactory` is intentional:

- Avoids assuming a single `ChatClientResponse` constructor exists across all versions.
- Centralizes formatting for blocked responses (text, metadata, business status).
- Produces output valid enough for outer Advisors to handle cleanly, if any exist.
- Prevents leaking secret keys or another tenant's quota details in the response.

### Simpler Alternative When `ChatClientResponse` Is Unnecessary

If the application only needs to return HTTP `429 Too Many Requests`, the API/controller layer can check quota **before** calling `ChatClient`. Then there is no need to synthesize a `ChatClientResponse`, and no Advisor-driven chat memory turn is triggered. Where to enforce a policy is an architectural choice; not every rejection has to live inside an Advisor.

## 6. Advisor Order Determines Memory Impact

This is the practical core of the lesson.

### 6.1. Case A: Checking Before the Memory Advisor

```text
QuotaAdvisor
    |
    +-- Invalid --> Return early
    |
    +-- Valid ----> MessageChatMemoryAdvisor
                           |
                           +--> ChatMemory
                           +--> ChatModel
```

When blocked:

- The Memory Advisor **is not invoked**.
- Reads/writes normally performed by the Memory Advisor **do not occur on the blocked turn**.
- `ChatModel` is not called through that chain.
- You still cannot claim "nothing was stored anywhere in the system": `QuotaAdvisor` or the controller may still write separate audit/quota logs.

This is usually the right order for **authorization, quotas, and checks that do not need history**.

### 6.2. Case B: Checking After the Memory Advisor

```text
MessageChatMemoryAdvisor
    |
    +--> QuotaAdvisor
            |
            +-- Invalid --> Return early
            |
            +-- Valid ----> ChatModel
```

When blocked:

- The Memory Advisor **already entered the chain**; it may already have read history and augmented the prompt before calling `QuotaAdvisor`.
- `QuotaAdvisor` returns a response immediately without calling the model.
- As the response unwinds, **post-call logic inside the Memory Advisor can still run**.
- Whether blocked messages get persisted depends on implementation, version, and the returned response state; **never automatically assume "not saved" or "always saved"**.

Thus, simply skipping the model call **does not guarantee** `ChatMemoryRepository` remained untouched.

### Comparison Matrix

| Order | Stopping Advisor | Reads history via Memory Advisor? | Can write memory? | Calls model via chain? |
| --- | --- | --- | --- | --- |
| Guard → Memory → Model | Guard | No, if Guard hasn't called Memory | Not via downstream Memory Advisor | No |
| Memory → Guard → Model | Guard | May have already read | Possibly, depending on Memory Advisor post-processing | No |
| Memory → Cache → Model | Cache hit | May have already read | Possibly, depending on policy and implementation | No |
| Cache → Memory → Model | Cache hit | Not via downstream Memory Advisor | Not via downstream Memory Advisor | No |
| Guard → Memory → Model | No stop | Yes | Normally yes for successful turns per policy | Yes |
| Memory → Model | Model error | Possibly | Depends on write timing and error handling | Attempted |

**Mandatory verification:** every "Possibly" cell must be verified by concrete tests against your actual `MessageChatMemoryAdvisor` and Spring AI version.

## 7. Before/After Rule: Post-Processing May Still Execute

Suppose an `AuditAdvisor` wraps `QuotaAdvisor`:

```text
AuditAdvisor.before
  QuotaAdvisor.before
  QuotaAdvisor returns refusal response
AuditAdvisor.after
```

`AuditAdvisor.after` **can still run** because it was awaiting the return of `chain.nextCall(...)`. Conversely, `MessageChatMemoryAdvisor` downstream of `QuotaAdvisor` is never called.

If audit is designed to log `"request rejected"`, this behavior is useful. If an outer Advisor assumes every returned response came from the model and records it as a normal `AssistantMessage`, that assumption causes bugs.

### Distinguishing Four Outcomes After a Request

| Status | Meaning | Equivalent to response success? |
| --- | --- | --- |
| `MODEL_COMPLETED` | Model returned an appropriate result | Not if persistence was also mandatory |
| `EARLY_REJECTED` | Request blocked before reaching model | No |
| `CACHE_HIT` | Response served from cache | Does not mean the model ran this time |
| `FAILED` | Exception, timeout, or incomplete | No |

These are **illustrative application-defined status names**, not a built-in Spring AI enum. Using such statuses in metrics/events helps accurately track model spend and memory persistence policies.

## 8. `getOrder()` and the Risk of Misplacing Advisors

Spring AI sorts Advisors by `getOrder()`. Smaller order values normally take precedence earlier before advancing the chain; an Advisor can use order to run before retrieval, memory, or the model.

However:

- **Do not rely solely on declaration order in `.defaultAdvisors(...)`** when Advisors define their own orders.
- Avoid giving multiple Advisors the same order when logic depends strictly on ordering between them, unless you verify tie-breaking behavior in your version.
- Order determines chain entry; under the around pattern, post-processing unwinds in reverse.
- After replacing an Advisor or upgrading Spring AI, re-test actual execution order instead of inferring from class names.

Client configuration example:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;

class ClientFactory {

    ChatClient build(ChatClient.Builder builder,
                     QuotaAdvisor quotaAdvisor,
                     ChatMemory memory) {

        return builder
                .defaultSystem("You are a Java learning assistant; answer in English.")
                .defaultAdvisors(
                        quotaAdvisor,
                        MessageChatMemoryAdvisor.builder(memory).build()
                )
                .build();
    }
}
```

**Do not treat this snippet as proof that quota runs first.** If the two Advisors' orders are not configured as expected, listing quota first may not suffice. Measure actual order on the live client or configure it explicitly via version-appropriate APIs; test the blocked quota branch to ensure the Memory Advisor is never invoked prematurely.

## 9. Should Early Cache Responses Be Saved to Memory?

Caching is one of the easiest places to introduce consistency bugs.

### 9.1. Cache Runs Before Memory Advisor

```text
CacheAdvisor -> MemoryAdvisor -> Model
    |
    +-- hit: returns cached response, skips MemoryAdvisor
```

**Advantage:** cache hits save model cost and may also save memory read/write overhead.

**Risk:** the user sees an answer, yet memory has no corresponding message pair. On the next turn when the user asks `"What did that mean?"`, the model has no idea a cached answer was shown unless the application persisted it another way.

### 9.2. Cache Runs After Memory Advisor

```text
MemoryAdvisor -> CacheAdvisor -> Model
                      |
                      +-- hit: returns cached response, skips Model
```

The Memory Advisor reads history and post-processes the cached response. If its implementation persists the response as an `AssistantMessage`, the cache hit enters memory. That helps conversational continuity **if** the cached response is genuinely valid for this conversation.

**Severe security risk:** a cache key containing only the question string, e.g. `"What is my account balance?"`, can return another user's answer. Only cache when the key encompasses every factor affecting output (tenant/user, permissions, conversation scope, prompt/model configuration, data version). For personal data, do not share caches by default without strict isolation design.

### 9.3. Choosing a Cache Hit Policy

No single policy fits every product:

| Business goal | Recommended memory handling |
| --- | --- |
| Cache generic FAQs with no follow-up context | May omit cached turns from `ChatMemory`, if UX allows |
| Users may ask follow-ups based on cached answers | Explicitly record the displayed user/assistant pair |
| Conversation- and history-scoped cache | Key must reflect history state to avoid stale out-of-context replies |
| System with full auditing | Log `CACHE_HIT` source events to a separate audit log |
| Protecting sensitive data | Avoid cross-tenant caching; verify authorization before cache lookup |

If you want to **explicitly record** a cached response when the Memory Advisor was bypassed, the application can write to its transcript store or memory according to design policy. Avoid both calling `chatMemory.add(...)` manually and letting another Advisor save the same turn, which duplicates entries.

## 10. Should Blocked Turns Enter ChatMemory?

Three common strategies exist:

### A. Do Not Save to Memory

Suitable when a request is blocked for missing authentication, insufficient permissions, or disallowed content. Such requests must not pollute context for future model calls. You may still need a **minimal audit log** with the rejection reason and request ID, without storing full sensitive content.

### B. Save a Business Event, Not a Chat Message

For example, record `"user exceeded quota"` as `QUOTA_REJECTED` in an audit/event store rather than as an `AssistantMessage`. Ideal for analytics, compliance, or debugging without letting the model see refusal chatter later.

### C. Save the Displayed User/Assistant Message Pair

Suitable if the early response is a meaningful part of the dialogue—for example, prompting the user to supply missing fields before continuing. Even then, ensure you:

1. Identify the exact response shown to the user.
2. Save the correct message pair and order.
3. Do so only after authenticating and authorizing the user/tenant.
4. Distinguish `EARLY_RESPONSE` from `MODEL_COMPLETED` in audits.
5. Never rely on unverified default persistence behavior.

**Do not pad history just to "keep turns even."** Filling `MessageWindowChatMemory` with rejection notices can evict genuinely useful study context.

## 11. Short-Circuiting and Advisor Context Parameters

A call using a Memory Advisor typically passes `ChatMemory.CONVERSATION_ID`:

```java
String answer = chatClient.prompt()
        .user("Re-explain the message window section.")
        .advisors(spec -> spec.param(
                ChatMemory.CONVERSATION_ID,
                conversationId
        ))
        .call()
        .content();
```

`conversationId` routes history; it is not an access credential. A `GuardAdvisor` running before the Memory Advisor should:

- Rely on backend-authenticated identity and permissions.
- Verify the caller is authorized to use `conversationId` before any step reads history.
- Never derive permissions from a string like `"admin=true"` written by the user in `UserMessage`.
- Never expose another conversation's ID or history content in an early response.

### Context Parameters Do Not Invoke Advisors by Themselves

If you set `ChatMemory.CONVERSATION_ID` but an earlier Advisor short-circuits, the downstream Memory Advisor performs no reads or writes. The parameter remains in the request, yet **the presence of a parameter never triggers a skipped Advisor**.

Conversely, if the Memory Advisor has already run, a downstream short-circuit does not automatically undo memory operations that already occurred.

## 12. Impact on RAG and Vector Store

Suppose the chain is:

```text
AuthorizationAdvisor
  -> MemoryAdvisor
      -> QuestionAnswerAdvisor (Vector Store)
          -> ChatModel
```

If authorization stops first, no documents are retrieved and the model is not called. This helps:

- Reduce unnecessary data access.
- Prevent answering from documents belonging to another tenant.
- Save vector/embedding query costs and tokens.
- Cleanly observe blocked requests without generating model replies.

If authorization sits **after** retrieval, Vector Store queries may already have executed before permissions were checked. Even if the final response is blocked, unauthorized data reads or sensitive logging may already have taken place.

### Returning Early with a RAG Result

An Advisor can return a pre-authored answer directly from internal data without calling the model, such as an exact-match FAQ. In that case, check:

- Is the data source authorized for this user/tenant?
- Is the content still valid/fresh?
- Are retrieved results kept distinct from system instructions?
- Should the user/assistant pair be written to `ChatMemory`?
- Are source and `EARLY_RESPONSE` status attached for observability?

`VectorStore` does not automatically replace `ChatMemoryRepository`. Skipping the Memory Advisor does not remove data already indexed in the vector store; and clearing a message from memory does not automatically purge previously generated summaries or embeddings.

## 13. Exception Handling and Short-Circuiting Are Two Distinct Paths

**Returning an early response** means the Advisor constructs a valid response and hands it back to the caller. **Throwing an exception** triggers framework/application error handling. The two behaviors are not identical.

| Scenario | Typically suitable handling | Consequence to verify |
| --- | --- | --- |
| Unauthenticated user | Reject at API/gateway | No unauthorized memory lookup |
| Quota exceeded with chat notice | Short-circuit with metadata or HTTP 429 at API layer | Should this notice be persisted? |
| Input missing required fields | Validation error or prompt asking for details | Avoid writing bad input into memory unless intended |
| MongoDB fails to read history | Controlled error or explicit degraded policy | Never silently read another tenant's history or default ID |
| Model timeout | Error/timeout handling | Was user input already saved? Was response partial? |
| Valid cache hit | Return early response | Should the displayed turn be recorded in memory? |

**Never convert every exception into a "successful" Assistant reply.** That hides system failures, skews metrics, and inserts fabricated replies into memory.

### Post-Processing on Exception

If an upstream Advisor uses `try/finally`, the `finally` block still executes when downstream throws an exception. However, code written simply as:

```java
ChatClientResponse response = chain.nextCall(request);
after(response);
return response;
```

means `after(response)` **will not run** if `nextCall(...)` throws before returning a response. Always test success, early-response, and error paths rather than assuming post-logic runs in every case.

## 14. Streaming: Short-Circuiting While Preserving Reactive Semantics

For streaming calls, Advisors use `StreamAdvisor` and `StreamAdvisorChain`. Skipping downstream mirrors synchronous calls: **do not call `nextStream(...)`** when returning an early response.

Pseudocode:

```java
Flux<ChatClientResponse> adviseStream(
        ChatClientRequest request,
        StreamAdvisorChain chain) {

    if (shouldReject(request)) {
        // Return a publisher emitting a valid response and completing.
        return earlyResponseStream(request);
    }

    return chain.nextStream(request);
}
```

`earlyResponseStream(...)` is an application helper, not a built-in API. With Reactor, publishers must obey completion, error, and cancellation contracts. Never call `subscribe()` inside an Advisor to trigger downstream and return a separate stream; that easily invokes the model twice or breaks cancel/error propagation.

### Four Checks for Streaming

1. **No model call:** an early response must never cause downstream streams to be subscribed to implicitly.
2. **No double memory writes:** if a memory Advisor sits upstream, it may process the stream on complete/cancel; verify the exact implementation's behavior.
3. **Never persist partials as full replies:** when a client cancels after a few tokens, explicitly decide what gets persisted.
4. **Return accurate status:** endpoints can return HTTP status codes to reject before opening SSE; once streaming has started, communicating errors and status differs from synchronous calls.

An Advisor implementing only `CallAdvisor` does not automatically apply the same behavior to `.stream()`. If an application uses both call and stream, blocking policies must be tested on **both paths** and placed appropriately.

## 15. Consistency with Concurrent Requests Sharing a `conversationId`

Short-circuiting does not solve memory race conditions.

Suppose valid Request A passes the Memory Advisor while Request B is rejected. B may arrive before or after A:

```text
A: memory.get(thread-1) -> history H
B: quota check -> early response
A: model -> answer A
A: memory.add(thread-1, new messages)
```

If B is blocked before the Memory Advisor, memory stays untouched by B. If B passes through the Memory Advisor before being blocked, state may differ. Moreover, retries or two concurrent valid requests still risk reading the same stale snapshot and overwriting each other.

Controls to consider:

- Enforce **one active turn per conversationId** if business rules demand strict turn ordering.
- Use a request ID or idempotency key to detect retries of the same turn.
- Never treat `conversationId` as a deduplication key; it identifies the **conversation**, not the **request**.
- Track early responses separately from model invocations so costs are not double-counted.
- When maintaining an independent transcript archive, define which events append and how partial store failures are handled.

When quotas count "turns", explicitly define whether a turn means **received request, valid request, model invocation, or successful response**. Otherwise cache hits or early rejections will distort quota accounting.

## 16. Observing and Testing Advisor Order

You cannot verify chain execution solely from chatbot prose. You must observe **which Advisors ran** and **what data was persisted**.

### 16.1. Timing Advisor Example on the Success Path

```java
import org.springframework.ai.chat.client.advisor.api.CallAdvisor;
import org.springframework.ai.chat.client.advisor.api.CallAdvisorChain;
import org.springframework.ai.chat.client.advisor.api.ChatClientRequest;
import org.springframework.ai.chat.client.advisor.api.ChatClientResponse;

class TimingAdvisor implements CallAdvisor {

    @Override
    public ChatClientResponse adviseCall(
            ChatClientRequest request,
            CallAdvisorChain chain) {

        long started = System.nanoTime();
        try {
            return chain.nextCall(request);
        }
        finally {
            long durationNanos = System.nanoTime() - started;
            recordLatency(durationNanos);
        }
    }

    private void recordLatency(long nanos) {
        // Application records metric without logging raw prompts.
    }

    @Override
    public String getName() {
        return "timingAdvisor";
    }

    @Override
    public int getOrder() {
        return 1;
    }
}
```

When placed outside `GuardAdvisor`, `finally` still runs if `GuardAdvisor` returns early or throws an exception. That **does not** prove the model ran, so keep `model_invocation` separate from `chat_request` and `early_response` metrics.

### 16.2. Minimum Test Scenarios

| Scenario | Chain expectation | Memory expectation |
| --- | --- | --- |
| Valid request | Guard → Memory → Model | Follows memory policy for a successful turn |
| Rejected by head Guard | Guard returns early, skips Memory/Model | No writes from skipped Memory Advisor |
| Guard after Memory | Memory entered, Guard returns early | Must test actual reads/writes; post-processing may run |
| Cache hit before Memory | Cache returns immediately | No automatic writes from downstream Memory Advisor |
| Cache hit after Memory | Memory entered, Cache returns early | Must verify whether cached answer is saved |
| Model error | Chain reached model then failed | Messages may or may not be saved depending on implementation |
| Two requests sharing ID | May interleave | Verify ordering and absence of duplicates |
| Streaming cancelled | Cancel signal, no full completion | Never treat partial response as complete unintentionally |

### 16.3. Privacy-Preserving Instrumentation

Logs/metrics can include:

- Sanitized `requestId` and masked `conversationId` if needed.
- Advisor name and entry/exit timestamps.
- `outcome`: `MODEL_COMPLETED`, `EARLY_REJECTED`, `CACHE_HIT`, `FAILED`.
- Message count loaded from memory and message count actually placed in the prompt.
- `ChatMemoryRepository` read/write counts, latency, and errors.
- Actual model call count and input/output tokens where available.

**Never log raw sensitive conversation content** just to observe chain order.

## 17. Lab Exercise: Controlling a Chain with a Memory Advisor

Use `ChatClient` with `MessageChatMemoryAdvisor` and a test repository, and create a `QuotaAdvisor` as in Section 5. Quota and early-response helpers are application-defined; for unit tests, mock `CallAdvisorChain` and repositories to count invocations.

### Step 1: Place Quota Before Memory

Set orders so Guard runs before the Memory Advisor. Send a blocked request with `conversationId = "test-A"` and verify:

- `chain.nextCall(...)` is not invoked by Guard.
- No history lookup occurs via the downstream Memory Advisor.
- No model invocation occurs.
- Early response has the expected content and status.

### Step 2: Place Quota After Memory

Deliberately change order and send the same blocked request. Observe:

- Did the Memory Advisor call `ChatMemory.get("test-A")`?
- Were any messages written after Guard returned early?
- If so, what role do those messages have and do they conform to persistence policy?

Do not deduce this step from theory alone; **inspect repository state before and after** on your exact runtime version.

### Step 3: Test a Cache Hit

Place cache before the Memory Advisor, then after the Memory Advisor; each time send a cached FAQ question. Verify whether the model was truly skipped and whether history received the cached Q&A pair. Then ask `"What did you just mean?"` to evaluate context continuity.

### Step 4: Test Streaming and Errors

- Call `.stream()` on a blocked request and confirm the expected branch runs.
- Simulate a model timeout and mid-stream client cancellation.
- Inspect saved messages, turn states, and metrics.
- Confirm incomplete fragments are not written as full `AssistantMessage`s unless policy allows it.

### Step 5: Authorization and Tenant Boundaries

Simulate a request carrying another user's conversation ID. The backend must reject it **before** any Advisor accesses that tenant's memory or vector data. Verify cache keys never leak across users' private data.

### Step 6: Retries and Concurrency

Send two concurrent valid requests for the same conversation plus one blocked request. Verify saved ordering matches UX and quota policy. Retry a request with the same idempotency key and confirm quota/message writes are not duplicated.

### Self-Check Questions

1. If a `CallAdvisor` does not call `nextCall(request)`, what happens to downstream Advisors?
2. Why can an upstream Advisor still execute `after` or `finally` when a downstream Advisor returns early?
3. When a Memory Advisor sits before a quota guard, can you assume memory is untouched because the model was never called?
4. Why is listing an Advisor earlier in `defaultAdvisors(...)` not always enough to guarantee order?
5. How can a cache hit before the Memory Advisor break conversational continuity?
6. What risk arises from a cache hit after the Memory Advisor if the cache key lacks tenant/conversation scope?
7. Does `ChatMemory.CONVERSATION_ID` authorize access automatically?
8. Why does a cancelled stream require different handling from a completed response?
9. Does logging a `chat_request` prove a `model_invocation` occurred?
10. When a user requests memory deletion, are copies like caches, transcripts, and vector indices automatically cleared during short-circuiting?

## 18. Conclusion

**Short-circuiting is a control-flow decision:** an Advisor returns a response without calling the next step, skipping downstream Advisors and the model. However, outer Advisors that already entered still perform post-processing; side effects that already ran—such as repository reads, audit writes, or memory updates—**are not automatically undone**.

For the **SPRING_AI_MEMORY_ADVISORS** module, this matters deeply when combining `MessageChatMemoryAdvisor`, `ChatMemory`, `ChatMemoryRepository`, `ChatClient`, and `VectorStore`. To ensure blocked turns neither read nor write memory, place auth/quota checks before memory and **verify with tests**. To keep cache hits part of the conversation, design explicit recording paths without duplicating messages. For streaming, retries, and concurrent requests sharing an ID, enforce dedicated consistency policies.

The most important practical rule is: **always answer three questions for every early-return branch—what already ran, what did not run, and what data changed?** Only when you know those answers clearly can your system guarantee privacy, cost control, and reliable conversational memory.
