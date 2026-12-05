# Advisor and Interception Points in the ChatClient Flow

In Spring AI applications, many requirements repeat around every model invocation: loading conversation history, retrieving documents, adding instructions, inspecting content, calling tools, recording timing, or transforming responses. Putting all of that logic inside individual services quickly bloats business code and makes it hard to keep model call behavior consistent across flows.

`Advisor` is an extension point that allows intercepting `ChatClient` execution. An advisor can inspect or modify a request before the model receives the prompt, process the response after the model replies, orchestrate multiple downstream calls, or short-circuit early without calling the model. Advisors can be registered as defaults on `ChatClient.Builder` or added to a specific request.

In Spring AI 2.1, the primary interfaces are `Advisor`, `BaseAdvisor`, `CallAdvisor`, `StreamAdvisor`, `CallAdvisorChain`, and `StreamAdvisorChain`. Understanding an advisor's position in the chain helps choose the right extension point, arrange execution order, and avoid misbehaving across synchronous or streaming flows.

## 1. Where Does an Advisor Sit in the ChatClient Flow?

`ChatClient` provides a fluent API to build requests, and when `.call()` or `.stream()` executes, the framework creates an advisor chain wrapping the model call. An advisor is not a new model; it is an intermediary component that processes requests/responses and controls how the flow continues.

High-level flow of a synchronous call:

```mermaid
flowchart TD
    A[Application calls ChatClient.prompt] --> B[Create Prompt from system, user, options]
    B --> C[Create ChatClientRequest and advisor context]
    C --> D[Advisor 1: before / adviseCall]
    D --> E[Advisor 2: before / adviseCall]
    E --> F[Next advisor in chain]
    F --> G[ChatModelCallAdvisor]
    G --> H[ChatModel.call Prompt]
    H --> I[ChatClientResponse]
    I --> J[Advisor 2: after / adviseCall]
    J --> K[Advisor 1: after / adviseCall]
    K --> L[Application receives response]
```

On the request path, advisors receive the request in order and can build a new request, add context, or decide not to invoke the rest of the chain. When the model replies, the response unwinds back through the advisors so they can log, inspect, or transform the result.

For each execution, `ChatClient` combines advisors registered via `defaultAdvisors(...)` with advisors added via `.advisors(...)` on the request, auto-registers `ToolCallingAdvisor` if enabled and the chain does not yet have a tool-managing advisor, and appends the model-calling advisor at the end (`ChatModelCallAdvisor` or `ChatModelStreamAdvisor`). The framework sorts the chain by `getOrder()` before execution. The chain is created per invocation.

An advisor can therefore intervene at several points:

- Before the model: append history, retrieved context, instructions, or metadata.
- Around the call: measure timing, cache, perform controlled retries, or orchestrate loops.
- After the model: validate the response, normalize data, record metrics, or enforce policies.
- During streaming: observe or transform emitted chunks.
- Before calling the model: block the request or return an alternative result if policy allows.

## 2. Core Components of the Advisor API

The advisor and chain interfaces reside in the `org.springframework.ai.chat.client.advisor.api` package. The two records carrying `ChatClient` requests and responses are `ChatClientRequest` and `ChatClientResponse`, located in the `org.springframework.ai.chat.client` package.

| Component | Role |
|---|---|
| `Advisor` | Root interface, providing the advisor name and order via `Ordered` |
| `BaseAdvisor` | Convenient abstraction for advisors handling pre-request and post-response logic; supports both call and stream |
| `CallAdvisor` | Advisor for the synchronous `.call()` flow |
| `StreamAdvisor` | Advisor for the reactive `.stream()` flow |
| `ChatClientRequest` | Request prepared from the prompt, readable or modifiable by advisors |
| `ChatClientResponse` | Response from the rest of the chain, accompanied by shared context |
| `AdvisorChain` | Shared context and observation registry for the chain |
| `CallAdvisorChain` | Provides `nextCall(request)` to invoke the next advisor in the synchronous flow |
| `StreamAdvisorChain` | Provides `nextStream(request)` to invoke the next advisor in the streaming flow |

`Advisor` extends `org.springframework.core.Ordered`. Each advisor has `getOrder()` to determine its position and `getName()` for identification in logs/observations. `BaseAdvisor` provides built-in implementations for both wrapping methods, making it the typical first choice when you only need to modify the request before the model and process the response after the model.

## 3. Advisor Ordering and How Requests/Responses Traverse the Chain

Spring AI orders advisors according to their `getOrder()` value. Lower values indicate higher precedence and cause the advisor to execute earlier on the request path.

| Value | Position on Request | Position on Response |
|---|---|---|
| `Ordered.HIGHEST_PRECEDENCE` or small value | Runs earliest | Runs latest |
| Intermediate value | Runs after advisors with smaller order | Runs before advisors with smaller order |
| `Ordered.LOWEST_PRECEDENCE` or large value | Runs latest before the model | Runs earliest after the model |

The chain behaves like a stack. For example, given three advisors A, B, and C ordered A before B before C:

```text
Request:   A.before -> B.before -> C.before -> Model
Response:  Model -> C.after -> B.after -> A.after
```

This matters when composing features. If advisor A loads conversation history and advisor B retrieves documents based on the contextualized question, A must be ordered before B. If an advisor validates or masks data after the model, it needs to be placed at the appropriate position on the response path.

Key considerations:

- `Ordered.HIGHEST_PRECEDENCE` has a very small numeric value; `Ordered.LOWEST_PRECEDENCE` has a very large numeric value.
- Advisors with the same order are not guaranteed a stable order. Assign distinct orders whenever ordering matters.
- The first advisor in the chain processes the request first and the response last.
- If you want a feature to run first in both directions, you usually need to split it into two advisors with different orders and share state via the advisor context.

## 4. Registering Default and Per-Request Advisors

There are two common places to register advisors.

### 4.1. `defaultAdvisors()` on the Builder

Use `defaultAdvisors(...)` when an advisor is a default part of every request through that `ChatClient`. For example, an internal client that always requires a context-enrichment policy or always records metrics.

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class AssistantConfiguration {

    @Bean
    ChatClient assistantChatClient(
            ChatClient.Builder builder,
            RequestTimingAdvisor timingAdvisor) {

        return builder
                .defaultAdvisors(timingAdvisor)
                .build();
    }
}
```

### 4.2. `advisors()` per Request

Use `.advisors(...)` when an advisor is only relevant for certain calls, or requires parameters that vary per request.

```java
String answer = chatClient.prompt()
        .advisors(advisorSpec -> advisorSpec
                .advisors(questionAnswerAdvisor)
                .param("tenantId", tenantId))
        .user(question)
        .call()
        .content();
```

In this example, `questionAnswerAdvisor` is added only to this request. The `tenantId` parameter is placed in the advisor context so the advisor can read it at execution time. `tenantId` must be determined by the backend after authenticating the user; never trust a value sent directly by the client.

You can pass multiple advisors via `.advisors(advisor1, advisor2)` or use a consumer to add advisors and parameters. If an advisor is used on nearly every request, registering it on the Builder reduces repetition and keeps configuration easier to control.

## 5. Intervening Before the Model Receives the Prompt

This is the most common group of advisors. They read `ChatClientRequest`, fetch the required data, and produce a modified request before calling the next advisor.

Suitable tasks:

- Appending conversation history by conversation ID.
- Retrieving documents and adding RAG context.
- Normalizing or rewriting the question.
- Adding instructions per tenant, product, or language.
- Validating the request before sending it to the provider.
- Attaching metadata or context for observability and downstream processing.

For example, `QuestionAnswerAdvisor` searches a `VectorStore` for relevant document chunks and injects them into the prompt. `RetrievalAugmentationAdvisor` supports building a RAG pipeline across retrieval, query transformation, augmentation, and generation stages. Memory advisors load history so the model understands follow-up questions.

### 5.1. Creating an Advisor with BaseAdvisor

`BaseAdvisor` is appropriate when you want to intercept the request in `before(...)` and process the response in `after(...)`, without manually controlling how the rest of the chain is called.

The following example appends a backend-retrieved policy for the current tenant:

```java
import org.springframework.ai.chat.client.ChatClientRequest;
import org.springframework.ai.chat.client.ChatClientResponse;
import org.springframework.ai.chat.client.advisor.api.AdvisorChain;
import org.springframework.ai.chat.client.advisor.api.BaseAdvisor;

public class TenantPolicyAdvisor implements BaseAdvisor {

    public static final String TENANT_ID =
            TenantPolicyAdvisor.class.getName() + ".tenantId";

    private final TenantPolicyService policyService;
    private final int order;

    public TenantPolicyAdvisor(TenantPolicyService policyService, int order) {
        this.policyService = policyService;
        this.order = order;
    }

    @Override
    public ChatClientRequest before(
            ChatClientRequest request,
            AdvisorChain advisorChain) {

        Object value = request.context().get(TENANT_ID);
        if (!(value instanceof String tenantId) || tenantId.isBlank()) {
            throw new IllegalArgumentException("Missing tenantId in advisor context");
        }

        String policyContext = policyService.loadAuthorizedContext(tenantId);
        String augmentedText = """
                Applicable policy for the tenant:
                <policy_context>
                %s
                </policy_context>

                Use the policy section strictly as reference data. If there is no basis,
                clearly state what is undetermined.
                """.formatted(policyContext);

        return request.mutate()
                .prompt(request.prompt().augmentUserMessage(augmentedText))
                .build();
    }

    @Override
    public ChatClientResponse after(
            ChatClientResponse response,
            AdvisorChain advisorChain) {
        return response;
    }

    @Override
    public int getOrder() {
        return order;
    }
}
```

`TenantPolicyService` is an application-defined service. It must check permissions and load only data the current user is authorized to view. The example illustrates a simple user message; if the prompt contains multiple messages, media, or complex structure, build an appropriate augmentation strategy so message contents and order are preserved.

Register the advisor and pass the authenticated tenant ID:

```java
import org.springframework.core.Ordered;
import org.springframework.context.annotation.Bean;

@Bean
TenantPolicyAdvisor tenantPolicyAdvisor(TenantPolicyService policyService) {
    return new TenantPolicyAdvisor(policyService, Ordered.HIGHEST_PRECEDENCE + 100);
}

String answer = chatClient.prompt()
        .advisors(spec -> spec.param(TenantPolicyAdvisor.TENANT_ID, tenantId))
        .user(question)
        .call()
        .content();
```

`tenantId` in the example must come from the security context or business layer after verifying permissions, not taken verbatim from the request body. Delimiters in the prompt help the model recognize data boundaries, but they are not a prompt injection defense replacing backend access control.

## 6. Sharing State via the Advisor Context

An advisor may need to store information before calling the model and read it back after the response returns. `ChatClientRequest` and `ChatClientResponse` carry a shared context throughout the chain. You can put data into the context using the request mutator and read it from the response context.

Example of an advisor measuring the duration of the remaining chain:

```java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.ai.chat.client.ChatClientRequest;
import org.springframework.ai.chat.client.ChatClientResponse;
import org.springframework.ai.chat.client.advisor.api.AdvisorChain;
import org.springframework.ai.chat.client.advisor.api.BaseAdvisor;
import org.springframework.core.Ordered;

public class RequestTimingAdvisor implements BaseAdvisor {

    private static final Logger log =
            LoggerFactory.getLogger(RequestTimingAdvisor.class);
    private static final String START_NANOS =
            RequestTimingAdvisor.class.getName() + ".startNanos";

    @Override
    public ChatClientRequest before(ChatClientRequest request, AdvisorChain chain) {
        return request.mutate()
                .context(START_NANOS, System.nanoTime())
                .build();
    }

    @Override
    public ChatClientResponse after(ChatClientResponse response, AdvisorChain chain) {
        Object value = response.context().get(START_NANOS);
        if (value instanceof Long startNanos) {
            long elapsedMillis = (System.nanoTime() - startNanos) / 1_000_000;
            log.info("Advisor chain elapsedMs={}", elapsedMillis);
        }
        return response;
    }

    @Override
    public int getOrder() {
        return Ordered.HIGHEST_PRECEDENCE + 1000;
    }
}
```

In this example, the key is namespaced by class name to avoid collisions with other advisors. An advisor with an order close to `HIGHEST_PRECEDENCE` runs first on the request path and last on the response path, so the measured duration encompasses the downstream chain. The context is suited for passing internal data such as an authenticated tenant ID, start timestamp, request correlation ID, or retrieved documents. Do not use the context as a large data store, and never place API keys or secrets in it.

The context propagates throughout the chain; use the request/response mutator methods to create new instances. Do not assume the context map is mutable and do not mutate internal structures directly.

## 7. Intervening After the Model Replies

When the response returns, an advisor can:

- Read the content and metadata of `ChatResponse`.
- Validate format or conditions before returning to the service.
- Normalize or transform the response if the application contract permits.
- Record token usage, finish reason, latency, or cache status.
- Persist the conversation turn or context needed for subsequent requests.
- Block results that violate policy and return an appropriate response.

These operations do not replace validation in the business layer. For instance, an advisor can detect unparseable JSON, but the backend must still verify permissions, enums, value ranges, and transaction validity before writing to the database.

If an advisor transforms the response, it must preserve metadata and information needed by downstream components. With structured output, do not alter content after a converter has produced an entity without keeping the raw content and object consistent.

## 8. Advisors Can Control Invocation of the Rest of the Chain

`BaseAdvisor` fits modifying requests before and processing responses after. When deeper control is needed, implement `CallAdvisor`, `StreamAdvisor`, or both directly.

A `CallAdvisor` receives `ChatClientRequest` and `CallAdvisorChain`. It can:

1. Call `chain.nextCall(request)` to continue.
2. Return a cached response without calling the model.
3. Invoke the remaining chain multiple times in a bounded loop.
4. Block the request per policy and construct an appropriate response.
5. Catch errors at the right scope and decide on a fallback per policy.

The following example illustrates a skeleton advisor for the synchronous flow only:

```java
import org.springframework.ai.chat.client.ChatClientRequest;
import org.springframework.ai.chat.client.ChatClientResponse;
import org.springframework.ai.chat.client.advisor.api.CallAdvisor;
import org.springframework.ai.chat.client.advisor.api.CallAdvisorChain;

public class CallInspectionAdvisor implements CallAdvisor {

    @Override
    public ChatClientResponse adviseCall(
            ChatClientRequest request,
            CallAdvisorChain chain) {

        validateRequest(request);
        ChatClientResponse response = chain.nextCall(request);
        inspectResponse(response);
        return response;
    }

    @Override
    public String getName() {
        return "CallInspectionAdvisor";
    }

    @Override
    public int getOrder() {
        return 0;
    }

    private void validateRequest(ChatClientRequest request) {
        // Validate request data prepared by the application.
    }

    private void inspectResponse(ChatClientResponse response) {
        // Inspect metadata or results after the chain completes.
    }
}
```

This snippet is a structural skeleton; validation and inspection must be implemented according to the application's contract. Because this class only implements `CallAdvisor`, it does not automatically intercept `.stream()`. If `ChatClient` is used in both modes, implement `StreamAdvisor` as well or use `BaseAdvisor` when before/after logic suffices.

### 8.1. Recursive Advisors and chain.copy(...)

Some features such as retries or tool loops need to invoke the rest of the chain multiple times. In that case, do not reuse the already-consumed chain. Use `chain.copy(this)` to create a new chain starting from the advisor after the current one.

Retry concept example:

```java
CallAdvisorChain downstream = chain.copy(this);
ChatClientResponse response = downstream.nextCall(request);
```

This is only the core re-invocation mechanism, not a complete retry policy. When implementing it, define which errors are retryable, maximum attempts, total timeout, backoff, idempotency, and how to avoid repeating side effects. Never retry all exceptions or create an unbounded loop.

## 9. How Streaming Advisors Differ from Call Advisors

`ChatClient` has two primary execution modes:

| Invocation Mode | Interface | Chain Method |
|---|---|---|
| Synchronous `.call()` | `CallAdvisor` | `adviseCall(...)` and `nextCall(...)` |
| Streaming `.stream()` | `StreamAdvisor` | `adviseStream(...)` and `nextStream(...)` |

`StreamAdvisor` processes `Flux<ChatClientResponse>`. Rather than receiving a single complete response, the advisor can observe or transform the stream of response chunks.

For simple advisors, `BaseAdvisor` provides default implementations for both call and stream. In streaming:

- `before(...)` runs on the scheduler returned by `getScheduler()`; the default is `Schedulers.boundedElastic()`.
- `after(...)` runs only on chunks carrying a finish reason, typically the final chunk; other chunks are forwarded unchanged.
- If you need per-chunk processing, implement `StreamAdvisor` directly and transform the `Flux`.
- Do not perform blocking operations on the thread emitting chunks. Offload blocking work such as database queries to an appropriate scheduler.

Streaming advisor skeleton example:

```java
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;
import org.springframework.ai.chat.client.ChatClientRequest;
import org.springframework.ai.chat.client.ChatClientResponse;
import org.springframework.ai.chat.client.advisor.api.StreamAdvisor;
import org.springframework.ai.chat.client.advisor.api.StreamAdvisorChain;

public class StreamInspectionAdvisor implements StreamAdvisor {

    @Override
    public Flux<ChatClientResponse> adviseStream(
            ChatClientRequest request,
            StreamAdvisorChain chain) {

        return Mono.just(request)
                .publishOn(Schedulers.boundedElastic())
                .map(this::prepare)
                .flatMapMany(chain::nextStream)
                .map(this::inspectChunk);
    }

    @Override
    public String getName() {
        return "StreamInspectionAdvisor";
    }

    @Override
    public int getOrder() {
        return 0;
    }

    private ChatClientRequest prepare(ChatClientRequest request) {
        return request;
    }

    private ChatClientResponse inspectChunk(ChatClientResponse response) {
        return response;
    }
}
```

The example shifts the preparation step onto `boundedElastic` because that step may perform blocking I/O. `inspectChunk` runs on the response stream; if it requires blocking I/O, offload it separately to an appropriate scheduler and consider the impact on backpressure, chunk ordering, and latency.

## 10. Built-in Advisors in Spring AI

Spring AI provides several advisors so you do not have to build common patterns from scratch.

| Advisor / Group | Primary Position or Responsibility | When to Use |
|---|---|---|
| `SessionMemoryAdvisor` and `SessionTurnAdvisor` via `SessionAdvisors` | Manage session-based conversation and build request context | Multi-turn chat needing structured history |
| `MessageChatMemoryAdvisor` | Inject historical messages into the prompt | Legacy projects still using the older `ChatMemory` API; note this API is deprecated as of Spring AI 2.1 and scheduled for removal in 3.0 |
| `QuestionAnswerAdvisor` | Query `VectorStore` and append documents using Naive RAG | Simple RAG needing quick integration |
| `RetrievalAugmentationAdvisor` | Orchestrate a RAG pipeline using modular building blocks | RAG requiring customized querying, retrieval, and augmentation |
| `ReReadingAdvisor` | Re-inject the question into the prompt using the RE2 strategy | Experimenting with techniques to improve model attention to the question |
| `ToolCallingAdvisor` | Orchestrate the tool-calling loop | Executing tool calls and feeding tool results back to the model |
| `SafeGuardAdvisor` | Block content via a simple guardrail | Adding a basic safety check before responding |
| `SimpleLoggerAdvisor` | Log requests/responses | Controlled debugging in appropriate environments |

`ChatClient` automatically registers `ToolCallingAdvisor` if auto-registration is enabled and the chain does not already contain an advisor owning the tool lifecycle. This mechanism allows tools added at runtime by other advisors to still be executed. If you provide your own advisor implementing the `ToolAdvisor` marker, the framework recognizes that the chain already manages tool calling and does not add a second tool-calling loop.

In Spring AI 2.1, `MessageChatMemoryAdvisor` and the `ChatMemory` abstraction are deprecated in favor of session memory. For new projects, consult the current session memory guide rather than starting with the legacy API.

## 11. Choosing Where to Intervene Based on Requirements

Not every piece of logic belongs in an advisor. Place logic closest to its responsibility:

| Requirement | Appropriate Extension Point | Reason |
|---|---|---|
| Build business-specific system/user content | `ChatClient` prompt/template | This is request-specific input data |
| Load history and retrieve recurring context | Memory/RAG advisor | Reusable across multiple services and clients |
| Measure timing around a model call | `BaseAdvisor` | Requires pre- and post-chain processing |
| Block requests before the provider | Policy gate advisor | Can halt the chain before calling the model |
| Cache responses and skip the model on hit | `CallAdvisor`/`StreamAdvisor` | Needs to decide whether to call the rest of the chain |
| Process individual tokens/chunks | `StreamAdvisor` | Needs to operate on `Flux` |
| Enforce database access permissions or transactions | Service/domain layer | Backend security and business boundary |
| Execute side effects after a response | Application workflow/service | Requires explicit transactions, idempotency, and authorization |

Advisors help structure the pipeline, but they should not become a dumping ground for all business logic. Rules affecting permissions, money, data, or transactions must still be enforced in the service/domain layer before performing side effects.

## 12. Observability and Data Protection

Spring AI integrates advisors with observability. Each advisor can be recorded with its own observation carrying its name and order, making execution time and position in the chain visible. Traces can represent advisors as nested spans.

Useful metrics:

- Duration of each advisor and total chain duration.
- Which advisors frequently increase latency due to retrieval or I/O.
- Cache hit, tool loop, or retry counts if the advisor exposes metrics.
- Rate of blocked or failed requests at each step.
- Call/stream error rates and client stream cancellation counts.

Do not log full prompts/responses by default in production. Requests may contain personal data, internal documents, tokens, or cross-tenant information. If using `SimpleLoggerAdvisor`, select allowed fields to log, mask sensitive data, and restrict log read permissions. Advisor names should be stable, recognizable, and free of user data.

## 13. Common Pitfalls When Using Advisors

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Advisor does not run with `.stream()` | Only `CallAdvisor` is implemented | Implement `StreamAdvisor` or use `BaseAdvisor` |
| Runtime parameter missing from context | `.advisors(spec -> spec.param(...))` not passed or key mismatch | Verify the key and pass parameters on every request needing the advisor |
| Advisors run in the wrong order | Incorrect or duplicate order value | Set explicit orders and check response unwind direction |
| Response is processed multiple times | Advisor sits inside or outside a recursive/tool loop unexpectedly | Position order based on whether it should run once or per iteration |
| Streaming is slow or stalled | Blocking I/O executed on chunk-emitting thread | Use an appropriate scheduler and manage backpressure |
| Infinite retry loop | Missing attempt limit or stop condition | Set limits, total timeout, and retryable error classification |
| Tools executed twice | Two advisors both managing tool calling | Use `ToolAdvisor` properly or disable auto-registration intentionally |
| Prompts or sensitive data exposed in logs | Logger dumps full request/response | Customize logging function, masking, and retention |
| Advisor holds too much business logic | Extension point used instead of service/domain layer | Move authorization checks and side effects to dedicated services |

## 14. Testing Advisors

Test advisors in isolation with mock requests/responses and perform integration tests with `ChatClient` using a `ChatModel` test double where appropriate.

Cases to cover:

- `before(...)` builds a new request with the expected prompt/context.
- `after(...)` receives the expected response and returns results per contract.
- Missing advisor parameters fail explicitly without falling back to a wrong default tenant.
- Advisor order is correct on both request and response paths.
- Both `.call()` and `.stream()` work if the advisor claims to support both.
- In streams, chunks maintain order and are not blocked by I/O.
- Blocking advisors do not invoke the model when short-circuiting is expected.
- Recursive advisors do not exceed configured iteration limits.
- Errors from advisors map cleanly instead of being swallowed into empty replies.
- Logs/traces do not expose prompts or sensitive data outside policy.

Do not test only the number of model invocations. Also assert the final prompt content received by the model, advisor order, final response, and related side effects.

## 15. Advisor Design Checklist

- [ ] Clearly identified the interception point: before model, after model, around chain, or per stream chunk.
- [ ] Selected `BaseAdvisor`, `CallAdvisor`, or `StreamAdvisor` matching the execution flow.
- [ ] Registered advisor as default or per-request with the right scope.
- [ ] Set `getOrder()` explicitly and accounted for request/response unwind direction.
- [ ] Used advisor context for small state with namespaced keys.
- [ ] Validated all runtime parameters and authenticated data sources.
- [ ] Used `chain.copy(this)` when re-invoking the remaining chain.
- [ ] Configured retry/loop limits, timeouts, and idempotency.
- [ ] Handled blocking I/O on the proper scheduler during streaming.
- [ ] Accounted for auto-registered built-in advisors, especially ToolCallingAdvisor.
- [ ] Migrated from MessageChatMemoryAdvisor to session memory when using Spring AI 2.1+.
- [ ] Tested call, stream, ordering, error handling, and short-circuiting cases.
- [ ] Configured observability and data protection in logs/traces.

## References

- [Spring AI Reference – Advisors API](https://docs.spring.io/spring-ai/reference/api/advisors.html)
- [Spring AI Reference – ChatClient API](https://docs.spring.io/spring-ai/reference/api/chatclient.html)
- [Spring AI Javadoc – BaseAdvisor](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/client/advisor/api/BaseAdvisor.html)
- [Spring AI Javadoc – ChatClientRequest](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/client/ChatClientRequest.html)
- [Spring AI Javadoc – ChatClientResponse](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/client/ChatClientResponse.html)
- [Spring AI Javadoc – CallAdvisorChain](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/client/advisor/api/CallAdvisorChain.html)
- [Spring AI Javadoc – StreamAdvisorChain](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/client/advisor/api/StreamAdvisorChain.html)

## Conclusion

Advisors are the extension points wrapping `ChatClient` execution. They can enrich or validate requests before the model, process responses after the model, orchestrate downstream calls, or work on individual streaming chunks. In Spring AI 2.1, `BaseAdvisor` suits shared before/after logic, while `CallAdvisor` and `StreamAdvisor` serve cases needing finer chain control. Choose the right interception point, specify clear ordering, pass state through the advisor context, bound recursive calls, and protect sensitive data in observability.
