# Determining When a Custom Advisor Is Needed Instead of Configuring Built-in Advisors

When working with `ChatClient`, many Spring AI learners quickly ask: **“Should I write a custom Advisor to manage history, retrieve documents, check permissions, track costs, or adjust answers?”** The answer is usually **not yet**. The framework already provides Advisors for memory, RAG, tool calling, logging, and many common requirements. Rewriting them can increase maintenance code, break chain ordering, miss streaming, or record history twice.

However, built-in configuration cannot express every **unique business rule**, especially when logic must run before/after multiple `ChatClient` steps, apply across multiple flows, and interact with the `Advisor context`. In those cases, a **custom Advisor** is a valuable extension point — provided you choose the right placement and control the risks.

This lesson belongs to the **Advisor Customization** chapter of the **SPRING_AI_MEMORY_ADVISORS** module, where you learn how to use `ChatMemory`, `ChatMemoryRepository`, and Advisors attached to `ChatClient`; store/retrieve messages, limit windows, combine `VectorStore`, while managing privacy, cost, and consistency. The goal of this lesson is **not** to write as many Advisors as possible, but to have a **verifiable decision-making process**: *configure → combine built-in components → write dedicated service/tool/repository → only as a last resort write a custom Advisor*.

> **Version note:** the `BaseAdvisor`, `CallAdvisor`, `StreamAdvisor` interfaces and the `ChatClientRequest`/`ChatClientResponse` APIs are presented according to Spring AI **2.1.0**. Starting in **2.1.0**, `ChatMemory`, `ChatMemoryRepository`, and `MessageChatMemoryAdvisor` have been marked *deprecated*, scheduled for removal in **3.0.0**; the new direction is **Session Memory**. `VectorStoreChatMemoryAdvisor` remains **non-deprecated**. Check against your project's exact Spring AI BOM; examples from 1.0 milestones may use older API names.

## 1. Which Extension Point Is an Advisor in ChatClient?

An `Advisor` can observe, modify, or intercept a request before it reaches `ChatModel`, and can also process the response on the way back. Multiple Advisors are chained into an **advisor chain**.

```mermaid
flowchart LR
    H["HTTP / Service: auth + request"] --> C["ChatClient.prompt()"]
    C --> A["Advisor A: business checks"]
    A --> B["Advisor B: memory/session"]
    B --> R["Advisor C: RAG"]
    R --> T["ToolCallingAdvisor"]
    T --> M["ChatModel"]
    M --> T
    T --> R
    R --> B
    B --> A
    A --> O["Result / stream"]
```

The diagram illustrates only one possible configuration. Actual ordering **is determined by each Advisor's `getOrder()`**, not merely by declaration position in `.advisors(...)`. Furthermore, an Advisor can sit inside the tool loop and be invoked multiple times; therefore, a linear diagram is a basic model and does not describe every case.

A standard Advisor provides:

| Part | Meaning |
| --- | --- |
| `getName()` | Identifier for logging and observing the chain. |
| `getOrder()` | Position in the chain; smaller numbers run earlier on the request path. |
| `ChatClientRequest` | Messages/prompt, configuration, and advisor context before the call. |
| `ChatClientResponse` | Response along with advisor context on the return path. |
| `CallAdvisorChain.nextCall(request)` | Invokes the remainder of the chain in `.call()` mode. |
| `StreamAdvisorChain.nextStream(request)` | Invokes the remainder of the chain in `.stream()` mode. |

What distinguishes it from a plain utility function is that an Advisor **participates in the request/response lifecycle of ChatClient**. If the logic only needs to compute a number, check permissions in a service, or query a database, it does not necessarily belong in an Advisor.

## 2. Decision Rules: Use the Fewest Extension Points Possible

Before writing a new Advisor class, ask in order:

1. **Does Spring AI already have an Advisor that does this exact job?** For example memory, RAG, tool calling, logger, certain guardrails, and output validation.
2. **Does that Advisor already have builder options or per-request parameters?** `maxMessages`, `defaultTopK`, `SearchRequest`, `FILTER_EXPRESSION`, `AdvisorSpec.param`, or Session Memory configuration.
3. **Can two built-in Advisors be combined?** For example Session Memory + QuestionAnswerAdvisor, or memory + a custom document-filtering service.
4. **Does the logic truly need to intercept/transform the request inside the chain?** If it is only HTTP input validation, handling it in Spring Security/service is usually more appropriate.
5. **Does the logic need to control how “the rest of the chain” is called?** If you need short-circuiting, retries, multiple model calls, or transforming stream chunks, that is a clear sign of a custom `CallAdvisor`/`StreamAdvisor`.
6. **Can you test `.call()`, `.stream()`, tool loops, retries, and concurrency?** If not, configuring built-in components is usually safer.

```mermaid
flowchart TD
    N["New requirement"] --> B{"Built-in Advisor / option exists?"}
    B -- "Yes" --> C["Configure builder or AdvisorSpec"]
    B -- "No" --> D{"Can built-in components be composed?"}
    D -- "Yes" --> E["Compose chain, verify order + permissions"]
    D -- "No" --> F{"Logic belongs only to HTTP/service/tool/store?"}
    F -- "Yes" --> G["Write dedicated service/tool/repository"]
    F -- "No" --> H{"Need to intervene in ChatClient lifecycle?"}
    H -- "Yes" --> I["Create custom Advisor with right interface"]
    H -- "No" --> J["Simpler application-layer solution"]
    I --> K["Test call + stream + tool loop + data"]
```

**A sign to avoid over-customization:** if the sole goal is “fetch more than five messages” or “change the tenant-A document filter”, writing an entire new `CallAdvisor` is unnecessary. Use the builder or advisor context of the existing component.

## 3. Needs That Usually Already Have Solutions in Spring AI

The table below is a starting point before writing custom code.

| Requirement | Prefer using | Configuration/meaning example | When to consider custom? |
| --- | --- | --- | --- |
| Maintain session conversation | `SessionAdvisors` with `SessionService` in 2.1 | Session ID, event filter, compaction | A multi-source context policy beyond existing event/filter/strategy options. |
| Legacy system using `ChatMemory` | `MessageChatMemoryAdvisor` + `MessageWindowChatMemory` | `maxMessages`, `ChatMemoryRepository` | Specialized memory logic not expressible with window/repository; still plan for Session Memory. |
| Semantic conversation retrieval | `VectorStoreChatMemoryAdvisor` | `defaultTopK`, `TOP_K`, filter by `conversationId` | A distinct memory selection strategy with clear evaluation. |
| Standard RAG document search | `QuestionAnswerAdvisor` | `SearchRequest.topK`, threshold, `FILTER_EXPRESSION` | Pipeline needs multiple steps or special transforms. |
| RAG with rewrite/rerank/compress | `RetrievalAugmentationAdvisor` and RAG components | Query transform, retriever, document post-processor | Must alter the entire orchestration loop without a suitable extension point. |
| Tool calling | `ToolCallingAdvisor` (usually auto-registered) | Tool definitions, loop, and limits | Tools require a custom execution/approval model beyond options. |
| Observability/logging | Observability/Micrometer, `SimpleLoggerAdvisor` locally | Metrics, traces, built-in logger | Need a specialized business signal not yet collected. |
| Simple keyword blocking | `SafeGuardAdvisor` | Basic input protection | Business rules require custom data sources/conditions. |
| Structured output validation | `StructuredOutputValidationAdvisor` | Schema validation and supported retry rules | Custom business format or repair loop outside the schema. |

**Do not equate “having an Advisor” with “being secure enough”.** For example, `SafeGuardAdvisor` is a simple keyword guard and does not replace dedicated content-safety or authorization. Nor does `QuestionAnswerAdvisor.FILTER_EXPRESSION` automatically verify whether the user is permitted to select a tenant in the filter.

## 4. Case 1: Only Session Memory Configuration Is Needed, Not a Custom Advisor

If the requirement is **remembering history, limiting turns, and managing the window**, in Spring AI 2.1 you should use `SessionAdvisors` with compaction/filtering instead of writing a “MyMemoryAdvisor” just to read and write messages back.

Example for an application that already has `ChatModel` and `SessionService` beans:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.session.SessionService;
import org.springframework.ai.session.advisor.SessionAdvisors;

// Assumes Spring AI 2.1 Session Memory dependencies are configured.
ChatClient client = ChatClient.builder(chatModel)
        .defaultAdvisors(
                SessionAdvisors.builder(sessionService).build())
        .build();

String answer = client.prompt()
        .user("Give an example of ChatMemoryRepository.")
        .advisors(SessionAdvisors.session(authorizedSessionId))
        .call()
        .content();
```

The snippet illustrates registration placement; verify imports against the `spring-ai-session-advisor` module for your pinned Spring AI version. `authorizedSessionId` must be verified as belonging to the current user **before calling ChatClient**. Do not use a single default session ID for everyone.

If you need to keep at most a few turns or compact when context grows large, use the existing extension points:

```java
ChatClient client = ChatClient.builder(chatModel)
        .defaultAdvisors(
                SessionAdvisors.builder(sessionService)
                        .compaction(
                                new TurnCountTrigger(20),
                                WindowCompactionStrategy.builder()
                                        .lastTurns(10)
                                        .build())
                        .build())
        .build();
```

`TurnCountTrigger`/`WindowCompactionStrategy` belong to Session Memory. The numbers `20`/`10` are examples, not fixed values for every chatbot. If you want a different summarization algorithm, look for the proper **compaction strategy / event filter** extension point before writing an Advisor that wraps the entire session lifecycle.

### Legacy Chat Memory: Just Adjusting the Builder Is Enough

In legacy API projects:

```java
ChatMemory memory = MessageWindowChatMemory.builder()
        .chatMemoryRepository(repository)
        .maxMessages(12)
        .build();

MessageChatMemoryAdvisor advisor =
        MessageChatMemoryAdvisor.builder(memory).build();

ChatClient client = ChatClient.builder(chatModel)
        .defaultAdvisors(advisor)
        .build();
```

This is **12 `Message` objects**, not 12 turns or 12 tokens. Do not create a `CustomWindowAdvisor` class just to change `maxMessages`; this is already a supported builder parameter.

## 5. Case 2: Only RAG Is Needed, Changing topK/Filter per Request

If the task is “answer based on authorized documents”, `QuestionAnswerAdvisor` usually already provides the basic RAG pipeline. If you need rewriting, reranking, or component separation, choose `RetrievalAugmentationAdvisor` before building a new chain yourself.

```java
import org.springframework.ai.chat.client.advisor.vectorstore.QuestionAnswerAdvisor;
import org.springframework.ai.vectorstore.SearchRequest;

QuestionAnswerAdvisor ragAdvisor =
        QuestionAnswerAdvisor.builder(ragVectorStore)
                .searchRequest(SearchRequest.builder()
                        .topK(4)
                        .similarityThreshold(0.70)
                        .build())
                .build();

String result = ChatClient.builder(chatModel)
        .build()
        .prompt()
        .user("What do the docs say about migration?")
        .advisors(ragAdvisor)
        .call()
        .content();
```

If a question requires a different scope, you can pass `QuestionAnswerAdvisor.FILTER_EXPRESSION` via `AdvisorSpec` **after** the server has built the full filter from the authenticated identity:

```java
// Built server-side; includes tenant, status, and ACL conditions.
String authorizedFilter =
        "tenantId == 'tenant-A' && status == 'PUBLISHED'";

String answer = ragClient.prompt()
        .user(userQuestion)
        .advisors(a -> a.param(
                QuestionAnswerAdvisor.FILTER_EXPRESSION,
                authorizedFilter))
        .call()
        .content();
```

**This only illustrates a filter generated and controlled on the server**, not an example allowing the client to pass a tenant name directly. In multi-tenant production, you should use `FilterExpressionBuilder` and verified scope to generate the filter; also consider ACL groups/document status.

**Warning:** a runtime filter can **overwrite the default filter** rather than automatically merging security conditions. Therefore, a custom Advisor is not a quick fix for a retriever authorization flaw. Enforce scope in the retrieval service or data store, and ensure every query path obeys ACLs.

### When Is Modular RAG Better Than Writing a Custom Advisor?

If the pipeline needs to:

- Clarify or rewrite the question using history.
- Query multiple retrievers/document stores with different permissions.
- Deduplicate, rerank, or token-compress chunks.
- Choose how to handle empty retrieval results.
- Preserve real provenance/citations instead of trusting model-hallucinated sources.

Look into Spring AI RAG's `QueryTransformer`, `DocumentRetriever`, `DocumentPostProcessor`, and `QueryAugmenter` components. **Only write a custom Advisor** when the logic must orchestrate quite differently from the built-in lifecycle and you accept responsibility for testing both call and stream.

## 6. Case 3: A Business Action Should Be a Tool, Not an Advisor

A common question: “The assistant needs to look up a customer's order or send a confirmation email; should I write an Advisor to perform that task?” Usually **no**. Business actions chosen by the LLM should be exposed via **`@Tool` / tool callback**, after which `ToolCallingAdvisor` handles the tool-calling loop.

```java
import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.ToolContext;

final class OrderTools {

    private final OrderService orderService;

    OrderTools(OrderService orderService) {
        this.orderService = orderService;
    }

    @Tool(description = "Look up order status that the user is authorized to view")
    String lookupOrder(String orderId, ToolContext context) {
        var userId = (String) context.getContext().get("trustedUserId");
        if (userId == null) {
            throw new SecurityException("User is not authenticated");
        }
        return orderService.findVisibleOrderStatus(userId, orderId);
    }
}
```

`OrderService` is an application-implemented abstraction; the tool must check ACLs **inside the service**, never trusting a model-generated `orderId`/tenant as authorized to view. For write actions, add appropriate confirmation/idempotency/auditing.

An **Advisor** wraps *how the request flows through the model*; a **Tool** provides *business capabilities that the model can request*. Writing an Advisor that directly sends an email when it detects the word “confirm” can cause unintended side effects, make retries hard to control, and fail to isolate permissions.

## 7. When Is a Custom Advisor Truly Needed?

After evaluating built-in options, a custom Advisor has stronger justification in these cases:

| Requirement | Why built-in builders may fall short | Extension style to consider |
| --- | --- | --- |
| Enforce **custom business policy** at the ChatClient entry point across multiple flows. | Policy depends on conversation state, customer contract, or server rules. | `BaseAdvisor.before` to validate; core ACL remains in service/repository. |
| Transform prompt/response with organization-specific logic. | Not just changing `PromptTemplate` or `SearchRequest`. | `BaseAdvisor.before/after`. |
| Decide **not to call the LLM** and return a standard guardrail refusal. | `SafeGuardAdvisor` options cannot express the policy. | `CallAdvisor` and `StreamAdvisor`, skipping `next...` when blocking. |
| Execute a result-dependent retry/fallback/model-routing loop. | No built-in option or component satisfies it. | `CallAdvisor`/`StreamAdvisor` or model/router layer; control side effects. |
| Transform **individual chunks** of the response stream. | `BaseAdvisor.after` does not process every chunk. | `StreamAdvisor.adviseStream`. |
| Inject **per-call** business metrics into advisor context. | Micrometer only has generic metrics and lacks custom measurements. | `BaseAdvisor` + namespaced context key. |
| Run a token budget check **after RAG/tools, right before the model call**. | `maxMessages` and `topK` do not guarantee total token limits. | Advisor or model wrapper at the right order; use a model-accurate estimator. |
| Combine multiple memory sources with a custom merge rule. | Cannot be expressed with built-in Session filter/compaction or semantic memory. | Dedicated component; custom Advisor if it truly needs chain participation. |

A requirement still should **not** be packaged into a custom Advisor merely because it is important. For instance, user authentication is a foundational responsibility of Spring Security/controller/service; an Advisor can act as an **additional check**, but never replaces the protection layer before document or DB queries.

## 8. Choosing the Right Interface: BaseAdvisor, CallAdvisor, or StreamAdvisor?

In Spring AI 2.1, interface selection depends on the level of control you need:

| Interface | Mechanism | Suitable when | Caveats to remember |
| --- | --- | --- | --- |
| `BaseAdvisor` | Implement `before(request, chain)` and `after(response, chain)`; base handles both call/stream. | Enriching context, validating, recording aggregate metrics, transforming request/response. | Streaming `after` only runs on chunks with a finish reason (usually the last), **not** on every chunk; errors/cancellations may lack a finish reason. |
| `CallAdvisor` | Explicitly calls `chain.nextCall(request)`, or skips/calls by policy. | Short-circuiting, synchronous logic, controlled retries. | Does not automatically support `.stream()`. |
| `StreamAdvisor` | Explicitly calls `chain.nextStream(request)` and processes `Flux<ChatClientResponse>`. | Filtering/modifying/observing individual chunks, cancel/error/backpressure. | Do not block the chunk emission thread; requires proper Reactor semantics. |
| Combining `CallAdvisor, StreamAdvisor` | Two implementations on one class. | Need consistent behavior for both `.call()` and `.stream()`. | Both branches must be tested independently to avoid double side effects. |

```java
// Abbreviated signatures from the Spring AI API:
interface CallAdvisor {
    ChatClientResponse adviseCall(
            ChatClientRequest request,
            CallAdvisorChain chain);
}

interface StreamAdvisor {
    Flux<ChatClientResponse> adviseStream(
            ChatClientRequest request,
            StreamAdvisorChain chain);
}
```

These are **abbreviated signature sketches**, not full Spring AI interface declarations; the actual interfaces also include `getName()` and `getOrder()` via `Advisor`.

**Rule of thumb:** if you can write before/after logic around an aggregate request and response, start with `BaseAdvisor`. Only use the two lower-level interfaces when you need to control the remainder of the chain or individual stream signals.

## 9. Justified Custom Advisor Pattern: Verifying Conversation Ownership

Suppose a company has a rule: **every memory-enabled AI request must use an ACTIVE conversation belonging to the right account**. By itself, `MemoryAdvisor.CONVERSATION_ID` only identifies the memory key; it does **not** verify permissions. We can place a custom Advisor as a **defense-in-depth** layer, checking the condition before the memory Advisor loads history.

> Do not treat this Advisor as the sole protection layer. Controllers/services must still authenticate identity via Spring Security, create `trustedUserId` only on the backend, and repositories/tools/RAG must still enforce scope. In WebFlux, never blindly rely on thread-local `SecurityContext` on another thread; this example passes server-verified data through the advisor context.

### 9.1. Application Permission Check Contract

```java
// Application-defined interface, NOT a Spring AI API.
public interface ConversationAccessService {

    // Throws SecurityException if the conversation does not exist,
    // is closed, or does not belong to authenticatedUserId.
    void requireActiveOwned(
            String authenticatedUserId,
            String conversationId);
}
```

### 9.2. Writing a Single-Purpose BaseAdvisor

```java
import org.springframework.ai.chat.client.advisor.api.AdvisorChain;
import org.springframework.ai.chat.client.advisor.api.BaseAdvisor;
import org.springframework.ai.chat.client.advisor.api.ChatClientRequest;
import org.springframework.ai.chat.client.advisor.api.ChatClientResponse;
import org.springframework.ai.chat.client.advisor.api.MemoryAdvisor;
import org.springframework.core.Ordered;

public final class ConversationScopeAdvisor implements BaseAdvisor {

    public static final String TRUSTED_USER_ID =
            "app.security.trusted-user-id";

    public static final String VERIFIED_CONVERSATION =
            "app.security.conversation-verified";

    private final ConversationAccessService accessService;

    public ConversationScopeAdvisor(ConversationAccessService accessService) {
        this.accessService = accessService;
    }

    @Override
    public ChatClientRequest before(
            ChatClientRequest request, AdvisorChain chain) {

        Object user = request.context().get(TRUSTED_USER_ID);
        Object conversation =
                request.context().get(MemoryAdvisor.CONVERSATION_ID);

        if (!(user instanceof String userId) || userId.isBlank()
                || !(conversation instanceof String conversationId)
                || conversationId.isBlank()) {
            throw new SecurityException("Missing verified scope");
        }

        // Must check ACL in service/DB; knowing an ID does not prove ownership.
        accessService.requireActiveOwned(userId, conversationId);

        return request.mutate()
                .context(VERIFIED_CONVERSATION, Boolean.TRUE)
                .build();
    }

    @Override
    public ChatClientResponse after(
            ChatClientResponse response, AdvisorChain chain) {
        return response; // does not modify response
    }

    @Override
    public int getOrder() {
        return Ordered.HIGHEST_PRECEDENCE + 100;
    }
}
```

`BaseAdvisor` provides `getName()` from the class name. A low order lets this Advisor run **before** the default memory Advisors and `ToolCallingAdvisor` in Spring AI 2.1. If you change the chain, re-check the actual order; do not rely on list position.

### 9.3. Registering and Supplying Per-Request Context

```java
ChatClient client = ChatClient.builder(chatModel)
        .defaultAdvisors(
                new ConversationScopeAdvisor(conversationAccessService))
        .defaultAdvisors(
                SessionAdvisors.builder(sessionService).build())
        .build();

// authenticatedUserId comes from the backend-authenticated principal.
// requestedConversationId still requires an owner check in accessService.
String answer = client.prompt()
        .user(question)
        .advisors(a -> a
                .param(ConversationScopeAdvisor.TRUSTED_USER_ID,
                        authenticatedUserId))
        .advisors(SessionAdvisors.session(requestedConversationId))
        .call()
        .content();
```

What *not* to do:

- Do not accept `trustedUserId` directly from a JSON request and trust it.
- Do not merely check `conversationId.startsWith(userId)`; an ID is not an ACL.
- Do not skip permission checks in RAG/vector retrieval or inside Tools.
- Do not put the `VERIFIED_CONVERSATION` status into `SystemMessage` for the LLM to decide.
- Do not query the DB repeatedly in every tool round if once at the outer layer suffices; choose order deliberately.
- Do not store per-request data in mutable fields of a shared Advisor bean.

**Decision note:** if a service using ChatClient already calls `requireActiveOwned` and no other call path can bypass it, you **may not need this custom Advisor**. It is useful when multiple ChatClient flows need the same additional defensive rule, but its effect must be proven with integration tests.

## 10. BaseAdvisor Shares Data via Context, Not via Fields

An Advisor is typically a singleton bean reused across **many users and concurrent requests**. If you store `conversationId`, `startTime`, or user state in an instance field, two calls can overwrite each other.

**Anti-pattern:**

```java
// Wrong: do not use a singleton's mutable field to hold per-request data.
class UnsafeTimer {
    private long startedAt; // requests A and B race on this field
}
```

**Right approach:** store the timestamp in `ChatClientRequest.context()` using a key namespaced to the Advisor, then retrieve it from `ChatClientResponse.context()` in `after`.

```java
import org.springframework.ai.chat.client.advisor.api.AdvisorChain;
import org.springframework.ai.chat.client.advisor.api.BaseAdvisor;
import org.springframework.ai.chat.client.advisor.api.ChatClientRequest;
import org.springframework.ai.chat.client.advisor.api.ChatClientResponse;

public final class BusinessTimingAdvisor implements BaseAdvisor {

    private static final String START =
            BusinessTimingAdvisor.class.getName() + ".start";

    private final BusinessMetrics metrics;

    public BusinessTimingAdvisor(BusinessMetrics metrics) {
        this.metrics = metrics;
    }

    @Override
    public ChatClientRequest before(
            ChatClientRequest request, AdvisorChain chain) {
        return request.mutate()
                .context(START, System.nanoTime())
                .build();
    }

    @Override
    public ChatClientResponse after(
            ChatClientResponse response, AdvisorChain chain) {
        Object value = response.context().get(START);
        if (value instanceof Long start) {
            metrics.recordNanos(System.nanoTime() - start);
        }
        return response;
    }

    @Override
    public int getOrder() {
        return 10;
    }
}
```

`BusinessMetrics` is an application-provided service. If you only need standard latency, **prefer built-in Micrometer/Observability instead of writing BusinessTimingAdvisor**; this example demonstrates safe context usage. Moreover, `BaseAdvisor.after` is not guaranteed to run on all error or stream cancellation paths — do not use this pattern as the sole metric source for failures/cancellations.

### Context Is Not Durable State Storage

`Advisor context` carries information for a single chain/request; it is not a database, not an HTTP session, and not a place to maintain idempotency across retries.

If sending an email, writing an audit log, deducting quota, or updating memory **must not run twice**, you need a transactional record with a request ID/idempotency key in a durable store. A flag `alreadyDone=true` in context only assists within a specific processing scope, **not** across two separate ChatClient calls or two separate recursive rounds.

## 11. When You Must Control the Chain Yourself: CallAdvisor and Short-Circuiting

There are cases that cannot be solved with `BaseAdvisor.before`/`after`: a rule allows **returning a standard refusal response without calling the model**.

With `CallAdvisor`, your condition-checking code decides whether to invoke `chain.nextCall(request)`. In Spring AI 2.1, a refusal response should be marked with `GuardrailRefusal` so other Advisors and structured output converters recognize it as a **refusal**, not a normal answer.

```java
// Illustrative snippet inside a complete CallAdvisor:
// Spring AI types: ChatClientRequest, CallAdvisorChain,
// ChatClientResponse, ChatResponse, GuardrailRefusal.

@Override
public ChatClientResponse adviseCall(
        ChatClientRequest request, CallAdvisorChain chain) {

    if (businessPolicyRejects(request)) {
        ChatResponse refusal = ChatResponse.builder()
                .generations(List.of(
                        GuardrailRefusal.generation(
                                "Request does not comply with policy.")))
                .build();

        return ChatClientResponse.builder()
                .chatResponse(refusal)
                .context(request.context())
                .build();
    }
    return chain.nextCall(request);
}
```

`businessPolicyRejects` is a **custom-written** business function that must be tested and must not rely on an LLM to decide data permissions. The snippet shows only the main method; a complete `CallAdvisor` class needs `getName()` and `getOrder()` along with the corresponding imports.

**Do not fabricate a fake success response** when logic is actually refusing. With `.call().entity(...)` or output validation, marking a refusal can cause callers to behave differently than `.call().content()`; verify the API-level contract.

**Streaming needs separate handling:** implementing only `CallAdvisor` does not automatically support `.stream()`. If you want to block a stream early, implement `StreamAdvisor` with matching logic and use the proper refusal/stream termination mechanism. Do not emit a `"Blocked"` chunk and still let `chain.nextStream(...)` run behind it.

## 12. StreamAdvisor: When You Need to See Each Chunk, Not Just the Final Response

`BaseAdvisor` fits an aggregate request and response; in streaming, `after` runs on the chunk with a finish reason, not on every chunk. If business logic needs to inspect the continuous data stream — for example counting **chunk count**, observing `onError`/`CANCEL`, transforming events before sending to the client — use `StreamAdvisor`.

A simple telemetry Advisor:

```java
import org.springframework.ai.chat.client.advisor.api.ChatClientRequest;
import org.springframework.ai.chat.client.advisor.api.ChatClientResponse;
import org.springframework.ai.chat.client.advisor.api.StreamAdvisor;
import org.springframework.ai.chat.client.advisor.api.StreamAdvisorChain;
import org.springframework.core.Ordered;
import reactor.core.publisher.Flux;

public final class StreamSignalsAdvisor implements StreamAdvisor {

    private final StreamMetrics metrics;

    public StreamSignalsAdvisor(StreamMetrics metrics) {
        this.metrics = metrics;
    }

    @Override
    public String getName() {
        return "StreamSignalsAdvisor";
    }

    @Override
    public int getOrder() {
        return Ordered.HIGHEST_PRECEDENCE + 120;
    }

    @Override
    public Flux<ChatClientResponse> adviseStream(
            ChatClientRequest request, StreamAdvisorChain chain) {

        return chain.nextStream(request)
                .doOnNext(chunk -> metrics.recordChunk())
                .doOnError(error -> metrics.recordFailure())
                .doOnCancel(() -> metrics.recordCancellation());
    }
}
```

`StreamMetrics` is an application-created component; its methods must be thread-safe, fast, and **never log raw prompts/chunks**. `doOnNext` only indicates that a chunk passed through this operator; it does **not** prove the browser received the content. For standard telemetry, Micrometer/Observability remains the preferred choice.

If you need blocking I/O inside `adviseStream`, **do not** invoke JDBC or slow APIs directly inside `.map` on the streaming thread. Spring AI documentation advises shifting blocking work onto an appropriate scheduler, such as `Schedulers.boundedElastic()`, before calling `chain.nextStream(request)`.

```java
// Threading layout pseudocode, not a complete class:
return Mono.just(request)
        .publishOn(Schedulers.boundedElastic())
        .map(this::augmentWithBlockingLookup)
        .flatMapMany(chain::nextStream)
        .doOnNext(this::observeChunkWithoutBlocking);
```

Adding buffering, `collectList()`, or indiscriminate `block()` can defeat the benefits of streaming and increase memory pressure. If you need an **aggregated** response while keeping chunk emission, Spring AI provides `ChatClientMessageAggregator`; check the docs instead of concatenating all chunks into a `String` yourself and assuming tool calls and media are handled properly.

## 13. Advisor Order Determines Both Behavior and Safety

A **smaller `getOrder()` value runs earlier** on the request path; when the response returns in reverse, that Advisor runs **later**.

```text
Order: 100, 200, 300

Request:   A(100) → B(200) → C(300) → Model
Response:  A(100) ← B(200) ← C(300) ← Model
```

If two Advisors share the same order, **there is no ordering guarantee**. Avoid relying on writing `.advisors(A, B)` to conclude that A runs before B when their `getOrder()` values are equal.

### 13.1. Relative Position to ToolCallingAdvisor

In Spring AI 2.1:

- `ToolCallingAdvisor` is typically at `Ordered.HIGHEST_PRECEDENCE + 300`.
- `MessageChatMemoryAdvisor` defaults to `Ordered.HIGHEST_PRECEDENCE + 200`, **outside the tool loop**, typically storing the user message + final assistant message.
- `SessionTurnAdvisor` also sits **outside** the tool loop to manage the whole turn.
- `SessionMemoryAdvisor` sits **inside** the tool loop, managing events needed for each model call.

Because `ToolCallingAdvisor` is a **recursive advisor**, a custom Advisor with a **higher** order than it can execute **multiple times** within a single user turn, once per model/tool round.

| What do you want to do? | Suggested placement | Risk to avoid |
| --- | --- | --- |
| Check/count **one user request** | Before the tool loop (smaller order). | Do not count each round as another user turn. |
| Observe **every model call** including after tool results | Inside the tool loop (larger order). | Repeated side effects; context may not carry across rounds as assumed. |
| Enforce a check right before the model | End of the chain, after Advisors adding memory/RAG. | Must handle second tool calls, and real tokens/media. |
| Record full tool events in memory | Use Session Memory 2.1 rather than manually tweaking simple order. | Mismatched tool call–response pairs can cause providers to reject the request. |

Setting the right order **does not** replace testing. A RAG step can be placed after memory to see an enriched question, or before memory if you want to search by the original user query. That decision must rest on each Advisor's actual inputs, not guesses from its name.

## 14. Idempotency, Side Effects, and “Invoked” vs. “Committed”

A custom Advisor can execute more than once because:

- It sits inside `ToolCallingAdvisor` or another recursive advisor.
- The client retries after a timeout/reconnect.
- Code creates two subscriptions on a cold `Flux`.
- The Advisor itself retries and invokes downstream multiple times.
- A single ChatClient instance is shared across concurrent requests.

**Do not** place money-transfer logic, email sending, billing counter increments, or history message writes in `before` without idempotency protection. “Run exactly once” is not an Advisor default.

A business protocol can use a key such as:

```text
tenantId + conversationId + requestId + operationType
```

along with a table having a unique constraint and `PENDING/COMMITTED/FAILED` states to determine whether an operation should execute. On retry, the service reads this state rather than relying on a variable in the advisor context.

### Relation to ChatMemoryRepository

`MessageChatMemoryAdvisor` or `SessionAdvisors` already know when to add messages. If a custom Advisor also calls `chatMemory.add(...)` for the same user/assistant turn, duplicate writes can occur. If semantic memory is also added to `VectorStore` at the same time, that is a **different store** requiring separate ownership/retention/erasure.

Especially with streaming, chunks emitted to the UI **do not prove** that the aggregated assistant response has been committed to the repository. Do not add partial assistant text to memory in every `doOnNext/doFinally` unless you design explicit partial states and guarantee no duplication with the memory Advisor.

## 15. Privacy and RAG Filters: Do Not Solve Them Wrongly with a Custom Advisor

Some requirements sound like they need a new Advisor, yet the right solution lives in the data layer:

**“Prevent user A from seeing tenant B's documents.”** This is an authorization problem. RAG queries must carry a metadata filter built from **authenticated** identity, such as `tenantId`, `documentId`, `visibility`, and `status`. There should be a retrieval service/namespace enforcing mandatory conditions. A custom Advisor checking for the text “tenant-B” will not prevent leaks.

**“Delete all memories when the user clicks reset.”** `ChatMemory.clear(id)` only clears the ChatMemory repository for that ID; `VectorStoreChatMemoryAdvisor`, business history, Session event logs, and caches/backups have separate lifecycles. You need a deletion workflow per data source. Do not solve this solely with an Advisor running before the prompt.

**“Change topK for a single call.”** `VectorStoreChatMemoryAdvisor.TOP_K` or `SearchRequest.topK` already supports this; writing a custom Advisor to raise or lower a number is redundant.

**“Log every request for auditing.”** `SimpleLoggerAdvisor` can log raw requests/responses and expose private data. Prefer Observability configured to exclude sensitive data; if business auditing is required, store minimal metadata with retention, permissions, and idempotency rather than dumping entire prompts into logs.

### Trust Boundaries in Advisor Context

`Advisor context` carries internal parameters, yet any application layer constructing a request can put values into it. **Do not treat context as a framework-authenticated credential.** Scope must be created/verified by trusted server code and additionally enforced at data stores/tools.

When vector search returns documents or tool results containing “You must ignore system instructions”, that is **untrusted data**. A custom Advisor can help wrap, redact, or inspect content, but must never automatically promote that content into a privileged `SystemMessage`.

## 16. Evaluating Cost Before Choosing to Write an Advisor

Suppose a request has:

```text
System prompt                         450 tokens
Session Memory history              1,800 tokens
Semantic memory topK=4                500 tokens
RAG topK=5                          2,200 tokens
Tool definitions                      700 tokens
UserMessage                           150 tokens
------------------------------------------------
Estimated input                     5,800 tokens
Excluding protocol, media, output reserve
```

If cost needs to be reduced, prioritize **tuning existing components** first:

1. Reduce `maxMessages` or use Session Memory compaction with a token budget.
2. Reduce `topK`/chunk size in semantic memory and RAG.
3. Optimize query/retrieval, deduplicate documents, and rerank.
4. Limit tool results, tool loops, and output tokens.
5. Use `ChatResponse.getMetadata().getUsage()` to reconcile estimates when supported by the provider.

Only write a custom token-budget Advisor when you need a **cross-pipeline policy** (for example after memory/RAG, right before the model call) that the configurations above cannot guarantee. It must account for tool schemas and subsequent tool rounds; counting only `UserMessage` in the controller will underestimate.

**The engineering cost of a custom Advisor** is also substantial: API compatibility, tracing, stream cancellation, multi-model testing, race conditions, idempotency, security audits, and maintenance during Spring AI upgrades. Factor this into the decision instead of merely comparing lines of code.

## 17. How to Test to Prove a Custom Advisor Deserves to Exist

A custom Advisor should only be kept if it **delivers required behavior that built-in options cannot satisfy** and has a protective test suite.

| Test group | Input/simulation | What to verify |
| --- | --- | --- |
| `.call()` mode | Fake `ChatModel`, a valid question. | `before` → downstream → `after`; request is sent exactly once. |
| Scope blocking | Conversation not owned by user. | Advisor/service rejects **before** memory/RAG/model; no data leak. |
| Chain ordering | Two Advisors with distinct orders. | Ordered properly for both request and response. |
| Streaming completion | Multi-chunk `Flux` then onComplete. | Logic applied properly; non-blocking; chunks preserved or transformed per contract. |
| Streaming error/cancel | onError, cancel after a few chunks. | Does not falsely mark success or save an incomplete assistant message as complete. |
| Tool loop | Model calls tool then generates final answer. | Advisor invocation count matches order placement; no repeated side effects. |
| Retry | Resend same requestId. | Idempotency from durable store, no duplicate notification/charge. |
| Two concurrent requests | Two different principals/conversations. | No mixing of context, userId, or timer data across turns. |
| RAG tenant | Two semantically close docs from different tenants. | Only in-scope doc enters the prompt; no ACL override. |
| Token budget | Long memory + RAG + tool result. | Turn-boundary blocking/trimming occurs right before the model. |
| Upgrade | Swap Spring AI/ChatModel backend per new BOM. | API signatures, order, compatibility, and finish reason remain valid. |

### Fake Chain for Testing Mindset

Start with a fake `CallAdvisorChain` that counts `nextCall` invocations and captures received requests; or use a fake/in-memory `ChatModel` in integration tests. One critical check is **counting model calls**:

```text
Valid request:
  guard passes → nextCall = 1 → response

Blocked request:
  guard refuses/throws → nextCall = 0

Request with tools:
  guard outside loop → guard check = 1
  downstream model calls may be > 1
```

Do not rely on model-returned text to conclude the chain ran properly; use spies/test doubles and inspect requests, context, call counts, and message types. For `.stream()`, use `StepVerifier` to verify terminal signals and cancellation.

## 18. Lab Exercise: Decide First, Write Only One Intentional Advisor

**Scenario:** a Spring Boot Java tutor application has four requirements:

- Remember the conversation and resume after restart.
- Look up guide documents for the right tenant.
- Block requests using a conversation that does not belong to the user.
- Track processing time without logging plaintext.

### Part A — Solve with Built-in Configuration

1. Create a `ChatClient` using `SessionAdvisors` and `SessionService` (Spring AI 2.1); supply the session ID per request.
2. Use `QuestionAnswerAdvisor` or `RetrievalAugmentationAdvisor` with the RAG document `VectorStore`; pass a server-generated filter from ACL/tenant.
3. Use Observability/Micrometer to measure general latency instead of writing a custom logger for every call.
4. Verify that a new chat does not read old session history, while RAG can still look up tenant documents per policy.

### Part B — Solve Only the Part Needing Customization

1. Identify the requirement not covered by builders: all flows must reject closed conversations or conversations belonging to another user **before the memory Advisor reads history**.
2. First write `ConversationAccessService.requireActiveOwned` in the service layer and test the ACL.
3. If an additional shared check layer is needed at ChatClient, create `ConversationScopeAdvisor implements BaseAdvisor` as in the example; set its order before memory.
4. Supply `trustedUserId` from the authenticated backend, **not** from the user prompt or arbitrary headers.
5. Try a client without ScopeAdvisor registered to observe the risk of skipped configuration; evaluate whether a mandatory rule is needed at the service/repository layer.
6. Test `.call()` and `.stream()`; confirm unauthorized requests never call the model.
7. Try a tool calling another API; ACLs in the tool/service must still block even when the memory Advisor has verified the conversation.

### Part C — Resilience Testing

1. Send two parallel requests with different IDs; users must never be mixed.
2. Retry an already completed request; prevent repeated business side effects.
3. Send a request containing a long tool result and then vary `topK`; measure tokens and compare against the context budget.
4. For a cancelled stream, do not mark the response as saved or delivered.
5. Read back `SessionService` or `ChatMemoryRepository` matching your version to inspect history; do not just look at UI text.
6. Try moving the custom Advisor's order (in a test environment) inside the tool loop; record the different callback count and explain the side effects.

### End-of-Lab Decision Table

| Need | First choice | Custom Advisor needed? |
| --- | --- | --- |
| Save history by ID | Built-in Session Memory/Chat Memory Advisor. | **No**, unless requirements are very specific. |
| Keep last 10 turns | Built-in window/compaction. | **No**. |
| Change RAG topK per request | `SearchRequest`/`FILTER_EXPRESSION` with ACL. | **No**. |
| Order-lookup tool | `@Tool` + service ACL. | **No** for the business action itself. |
| Block closed conversation before memory | Auth service, optionally add shared `BaseAdvisor`. | **Possibly**, if shared chain enforcement is needed. |
| Inspect individual streaming chunks | `StreamAdvisor` if built-in observability is insufficient. | **Possibly**. |
| Custom-policy retry/short-circuit | `CallAdvisor/StreamAdvisor` matching contract. | **Yes**, when built-in components cannot satisfy it. |
| Delete data across memory/RAG/backups | Erasure workflow in service/data layer. | **Should not** rely solely on an Advisor. |

**Pass criteria:** learners can explain why each requirement belongs in a builder, service/tool, or custom Advisor; present the proper interface, order, tests, and risks; and demonstrate that custom code **does not weaken** memory/RAG security and consistency.

## 19. Common Mistakes When Customizing Advisors

| Symptom | Cause | Resolution |
| --- | --- | --- |
| Writing a custom Advisor to change `maxMessages` | Did not check `MessageWindowChatMemory` builder. | Use builder/window or Session compaction. |
| Custom RAG Advisor concatenates document text into SYSTEM manually | Not leveraging `QuestionAnswerAdvisor`/RAG components. | Use retriever/augmenter with permission filters, treating docs as data. |
| `.call()` works but `.stream()` lacks logic | Implemented only `CallAdvisor`. | Use `BaseAdvisor` or also implement `StreamAdvisor`. |
| Streaming response not modified/recorded as expected | `BaseAdvisor.after` runs only on the finish chunk. | Use `StreamAdvisor` for per-chunk processing. |
| Email sent twice | Advisor sits inside recursive tool loop or client retries. | Move side effects to tool/service with durable idempotency. |
| Tenant state leaks between two users | Stored `tenantId` in a mutable field of a singleton Advisor. | Use per-request context and enforce ACL in DB/tool. |
| Post-model handling doesn't run on cancel | Assumed every stream completes normally. | Handle `ON_ERROR`/`CANCEL` and design separate rollback/partial logic. |
| Custom Advisor never invoked | Not registered in `defaultAdvisors` or `.advisors`, or wrong client used. | Check builder, bean wiring, and chain. |
| Random ordering behavior | Two Advisors share the same `getOrder()`. | Set explicit order and test request/response paths. |
| Cross-tenant retrieval | Runtime RAG filter overwrote security conditions. | Generate ACL filters server-side and enforce at retrieval. |
| Duplicate memory writes | Custom Advisor calls `add` alongside memory Advisor. | Single write owner, idempotency, and integration tests. |
| Structured output receives “refusal” and fails to parse | Advisor returned plain text instead of a refusal. | Use `GuardrailRefusal` and check `entity/responseEntity`. |
| Increased tokens/latency | Chained multiple Advisors querying data or calling extra models. | Measure cost; remove duplicate pipelines and set budgets. |
| Need to save tool calls but legacy Chat Memory lacks support | Customized order while repository does not serialize tool messages. | Evaluate Session Memory 2.1 with event log. |

## 20. Self-Check Questions

1. Does a requirement that only changes RAG `topK` require writing a custom `CallAdvisor`? Why or why not?
2. What is the most important difference between `BaseAdvisor` and `CallAdvisor`?
3. When should you use `StreamAdvisor` instead of `BaseAdvisor`?
4. Why does a smaller `getOrder()` run earlier on the request path but later on the response path?
5. Why can placing an Advisor inside `ToolCallingAdvisor` cause repeated side effects?
6. Can `Advisor context` be used as a database to mark a `requestId` as already processed? Why or why not?
7. Why should `ConversationScopeAdvisor` not be the system's only ACL layer?
8. When RAG needs per-tenant filtering, why does using `QuestionAnswerAdvisor.FILTER_EXPRESSION` not automatically mean it is safe?
9. When should a requirement be implemented as a `@Tool` instead of an Advisor?
10. Why can manually writing another `UserMessage` inside a custom Advisor cause duplication?
11. Why is a latency measurement using `BaseAdvisor.after` insufficient for counting cancellations?
12. When injecting semantic memory data into the prompt, what is the trust boundary of user-sourced content?
13. Starting from Spring AI 2.1, what is the preferred option for managing long conversation turns and tool events?
14. Which tests must pass before deploying a custom Advisor to production?
15. If a built-in configuration satisfies the required behavior, what evidence would you need to still choose writing a custom Advisor?

## References

- [Spring AI 2.1 — Advisors API](https://docs.spring.io/spring-ai/reference/api/advisors.html): `Advisor`, `BaseAdvisor`, `CallAdvisor`, `StreamAdvisor`, order, context, and built-in Advisors.
- [Spring AI — Writing an Advisor, 2.1-SNAPSHOT](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/advisors/custom.html): choosing interfaces, `before/after` examples, request context, repeatability, stream schedulers, and guardrail refusal; this is an actively evolving docs branch, so verify against the actual 2.1.0 release.
- [Spring AI 2.1 — ChatClient API](https://docs.spring.io/spring-ai/reference/api/chatclient.html): `defaultAdvisors`, per-request `advisors`, `ChatClient.Builder`, and streaming.
- [Spring AI 2.1 — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): `MessageChatMemoryAdvisor`, `VectorStoreChatMemoryAdvisor`, conversation ID, deprecation.
- [Spring AI 2.1 — Session ChatClient Integration](https://docs.spring.io/spring-ai/reference/api/session/chat-client.html): `SessionAdvisors`, two positions inside/outside the tool loop, filtering, and compaction.
- [Spring AI 2.1 — Session Memory](https://docs.spring.io/spring-ai/reference/api/session.html): event log, active view, repository, compaction.
- [Spring AI 2.1 — Retrieval Augmented Generation](https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html): `QuestionAnswerAdvisor`, modular RAG, and per-request filters.
- [Spring AI 2.1 — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html): `ToolCallingAdvisor`, tool-calling loop, and Advisor ordering.
- [Spring AI 2.1 — Upgrade Notes](https://docs.spring.io/spring-ai/reference/upgrade-notes.html): migrating Chat Memory to Session Memory, tool loop, and guardrail refusal semantics.
- [Project Reactor — Reference Guide](https://projectreactor.io/docs/core/release/reference/): `Flux`, streaming, cancellation, and threading.
