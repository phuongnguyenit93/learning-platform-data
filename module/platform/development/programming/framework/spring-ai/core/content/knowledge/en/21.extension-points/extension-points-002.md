# Extension Points

## Distinguishing Advisors from the Business Service Layer

In a Spring AI application, a model call often requires several shared steps: adding context, retrieving documents, managing conversation sessions, running safety checks, recording timing, and processing responses. Spring AI provides **Advisor** to wrap `ChatClient` calls and organize those steps into an ordered chain.

The business service layer (application/domain service) fulfills a product goal: looking up an order, summarizing a record, classifying a support ticket, or recommending next steps. The service orchestrates repositories, access permissions, business rules, and the necessary AI calls. An advisor handles a reusable concern around the AI call, whereas the service decides when and why to call AI within the workflow.

```mermaid
flowchart TD
    A[HTTP Controller / Message Handler] --> B[Business Application Service]
    B --> C[Validate input and authorize]
    C --> D[Load domain data / apply business rules]
    D --> E[ChatClient request]
    E --> F[Advisor chain]
    F --> G[Session / RAG / Guardrail / Observability]
    G --> H[ChatModel]
    H --> G
    G --> E
    E --> I[Business Service validates and uses AI result]
    I --> J[DTO / Domain result]
```

### 1. What Is an Advisor?

An advisor is a component that participates in the lifecycle of a `ChatClient` request. It can inspect the request before it is sent to the model, enrich or transform the prompt, forward to the next advisor, read the response after the model returns, or block the request and produce an appropriate response itself.

Spring AI organizes advisors into an **advisor chain**. Each advisor focuses on a concern that can be reused across multiple AI calls. For example:

- Adding conversation history from a session.
- Retrieving relevant documents and injecting them into context (RAG).
- Checking or filtering content before/after calling the model.
- Recording timing, advisor names, and processing status.
- Applying a shared prompt transformation strategy.
- Orchestrating the tool-calling loop.

Advisors are typically registered on `ChatClient.Builder` with `defaultAdvisors(...)`, or attached to a single request with `.advisors(...)`. Default advisors suit steps that should run on every call through that client; per-request advisors fit cases where a specific use case needs extra behavior.

```java
ChatClient chatClient = ChatClient.builder(chatModel)
    .defaultAdvisors(sessionAdvisor, retrievalAdvisor, timingAdvisor)
    .build();

String answer = chatClient.prompt()
    .user(question)
    .advisors(advisors -> advisors.param("sessionId", sessionId))
    .call()
    .content();
```

This snippet illustrates registering shared advisors and passing a parameter at call time. The exact parameter name must match the contract of the advisor in use; do not reuse a fixed session ID across all users.

### 2. What Is the Business Service Layer?

A business service represents an application action or workflow. It knows domain concepts such as customer, order, invoice, permissions, processing state, and completion criteria. A service typically coordinates multiple components in a domain-meaningful sequence:

1. Validate input and caller permissions.
2. Load required data from repositories or other services.
3. Apply business rules and determine what data is allowed in the prompt.
4. Call `ChatClient` if the task requires model capabilities.
5. Validate the AI result against the contract and authoritative data.
6. Persist changes or return the result to the caller.

A service should not rely on advisor ordering details to enforce core business rules. For example, whether a user has permission to view an order must be verified by the application before placing order information into a prompt. A `SafeGuardAdvisor` can help control model content, but it does not replace authorization over real data.

### 3. Comparing Responsibilities

| Criterion | Advisor | Business service |
| --- | --- | --- |
| Scope | Around a `ChatClient` invocation | A use case or business workflow |
| Core question | How should AI requests/responses be handled consistently? | What business action is the user performing? |
| Data | Prompt, response, advisor context, and invocation metadata | Entities, repositories, permissions, state, and domain rules |
| Reuse | Across multiple requests/clients sharing the same concern | Across controllers, jobs, or entry points for the same use case |
| Ordering | Controlled by `getOrder()` in the chain | Controlled by business flow inside the service |
| Model invocation | Usually continues the chain so the model is called; some advisors can short-circuit or re-invoke | Decides whether the model is needed and how the result is used |
| Testing | Chain behavior, request/response transformation, order, call/stream | Business rules, authorization, persistence, and use-case outcomes |
| Examples | Session memory, RAG, logging, guardrails | Report generation, order lookup, refund approval |

An advisor may call a service or helper component, but it should not become the home for an entire use case. Conversely, a service can configure advisor parameters for a call without reimplementing advisor logic itself.

### 4. How a Request Traverses the Advisor Chain

For each `ChatClient` call, Spring AI creates a `ChatClientRequest` from the prompt and establishes the advisor context for that invocation. Advisors are sorted by order; each advisor processes the request and invokes the next element in the chain. The final advisor provided by the framework sends the request to `ChatModel`.

When the model returns a result, the response unwinds back through the chain as a `ChatClientResponse`. Each advisor can observe or transform the response before returning it to the caller. Thus, an advisor can perform work both before and after the model call.

```mermaid
sequenceDiagram
    participant S as Business Service
    participant C as ChatClient
    participant A1 as Advisor A
    participant A2 as Advisor B
    participant M as ChatModel

    S->>C: prompt().call()
    C->>A1: ChatClientRequest
    Note over A1: Inspect / enrich context
    A1->>A2: nextCall(request)
    Note over A2: RAG / guardrail / metrics
    A2->>M: Prepared request
    M-->>A2: ChatResponse
    A2-->>A1: ChatClientResponse
    Note over A1: Process response
    A1-->>C: ChatClientResponse
    C-->>S: Result
```

An advisor can choose not to call the next advisor. For example, a guardrail can block the request and return a refusal response. An advisor can also call the rest of the chain multiple times, such as a tool-calling loop or controlled retry. Therefore, never assume every advisor or the model executes exactly once in every use case.

Advisors positioned downstream of a recursive advisor may run again on each iteration. For example, during tool calling, the portion of the chain after `ToolCallingAdvisor` can execute for each model/tool round. When measuring latency, usage, or logging, distinguish total use-case duration from the actual number of model calls.

### 5. Advisor Ordering and Response Unwinding

Ordering is determined by `getOrder()` following Spring's `Ordered` contract:

- Lower order values run earlier as the request moves down the chain.
- The first advisor processes the request first and the response last.
- The last advisor processes the request last and the response first.
- If two advisors share the same order, their relative order is not guaranteed.

Example: advisor A has order `0`, advisor B has order `100`. The request flows A → B → model; the response returns model → B → A. Choose order values based on the data an advisor needs to read and the output it needs to observe.

Do not rely on ordering as a sole security mechanism. If data is not permitted to reach the model, filter or reject it in the service/authorization layer before constructing the request. Advisors can add a layer of protection to the AI flow, but they should not be the only place enforcing system access control.

### 6. Example of a Timing-Focused Advisor

A common cross-cutting concern is measuring how long the advisor chain takes to handle a request. The following advisor logs only duration and errors, avoiding prompt or response contents to prevent data exposure:

```java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.ai.chat.client.advisor.api.CallAdvisor;
import org.springframework.ai.chat.client.advisor.api.CallAdvisorChain;
import org.springframework.ai.chat.client.advisor.api.ChatClientRequest;
import org.springframework.ai.chat.client.advisor.api.ChatClientResponse;

public final class TimingAdvisor implements CallAdvisor {

    private static final Logger log = LoggerFactory.getLogger(TimingAdvisor.class);

    @Override
    public ChatClientResponse adviseCall(
            ChatClientRequest request,
            CallAdvisorChain chain) {

        long startedAt = System.nanoTime();
        try {
            return chain.nextCall(request);
        }
        finally {
            long elapsedMs = (System.nanoTime() - startedAt) / 1_000_000;
            log.info("advisor={} elapsedMs={}", getName(), elapsedMs);
        }
    }

    @Override
    public String getName() {
        return "timing-advisor";
    }

    @Override
    public int getOrder() {
        return 0;
    }
}
```

This advisor measures the duration of the portion of the chain downstream of it, including subsequent advisors and the model call. To measure model time or individual concerns separately, place measurement advisors at the appropriate positions and share a common trace/correlation ID.

`CallAdvisor` applies only to `.call()`. If `ChatClient` also uses `.stream()`, implement `StreamAdvisor` with `adviseStream(...)` and handle `Flux<ChatClientResponse>` properly. You cannot assume a call-only advisor will automatically observe streaming.

### 7. Registering Advisors on ChatClient

Shared advisors can be registered when building the client:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class AiClientConfiguration {

    @Bean
    ChatClient chatClient(ChatClient.Builder builder, TimingAdvisor timingAdvisor) {
        return builder
            .defaultAdvisors(timingAdvisor)
            .build();
    }
}
```

If an advisor is needed for a single request, use `.advisors(...)` on the request spec:

```java
String answer = chatClient.prompt()
    .user(question)
    .advisors(advisors -> advisors.advisors(requestOnlyAdvisor))
    .call()
    .content();
```

Keeping shared configuration on the builder ensures consistent behavior across calls through that client. Per-request advisors suit features that appear only in one use case. Runtime parameters such as conversation ID, tenant context, or retrieval filters should be passed through the API parameter/context defined by the advisor, never stored in a mutable field of a singleton advisor.

### 8. How Does a Business Service Orchestrate AI?

Consider a customer support use case that explains an order's status. The service must verify read permission for the order, load authoritative data, and then use `ChatClient` to present the information clearly.

```java
@Service
public class OrderExplanationService {

    private final OrderRepository orderRepository;
    private final OrderAuthorization orderAuthorization;
    private final ChatClient chatClient;

    public OrderExplanationService(
            OrderRepository orderRepository,
            OrderAuthorization orderAuthorization,
            ChatClient chatClient) {
        this.orderRepository = orderRepository;
        this.orderAuthorization = orderAuthorization;
        this.chatClient = chatClient;
    }

    public String explain(UUID orderId, UserId currentUser) {
        Order order = orderRepository.findById(orderId)
            .orElseThrow(() -> new OrderNotFoundException(orderId));

        orderAuthorization.requireCanRead(currentUser, order);

        OrderFacts facts = OrderFacts.from(order);

        return chatClient.prompt()
            .system("""
                You are a customer support assistant.
                Only communicate the information provided.
                Do not speculate about delivery times or order status.
                """)
            .user(user -> user.text("""
                Explain the order status to the customer.
                Order ID: {orderId}
                Status: {status}
                Last updated: {lastUpdate}
                """)
                .param("orderId", facts.orderId())
                .param("status", facts.status())
                .param("lastUpdate", facts.lastUpdate()))
            .call()
            .content();
    }
}
```

`OrderRepository`, `OrderAuthorization`, `OrderFacts`, `UserId`, and `OrderNotFoundException` are illustrative application types. The service controls which data is allowed to be sent and when the model is called. Advisors that measure timing or apply RAG/guardrail policies can wrap this call, but they do not decide whether the user is permitted to view the order.

Avoid holding a database transaction open while waiting on the model unnecessarily. Load and validate data within a short transaction, then call the provider outside the transaction; if results need to be persisted, open a separate transaction and re-verify update preconditions.

### 9. Example of Advisors and Service Working Together

A maintainable layout:

```text
OrderExplanationService
  ├─ verify Order read permission
  ├─ load OrderFacts
  └─ call ChatClient
       ├─ TimingAdvisor
       ├─ SessionAdvisor
       ├─ RetrievalAdvisor (if the use case needs external knowledge)
       ├─ SafeGuardAdvisor
       └─ ChatModel
```

The service decides which order data the use case needs, whether document lookup is required, and how the result is returned or persisted. Advisors execute the AI concerns configured for the client. Do not attach `RetrievalAdvisor` to every request by default simply because the application has a vector store; only use cases needing retrieved knowledge should enable the appropriate retrieval.

### 10. Built-in Advisors in Spring AI

Spring AI provides multiple advisors for common patterns. Examples in Spring AI 2.1.0:

| Advisor / Group | Responsibility | What Must the Service Still Do? |
| --- | --- | --- |
| `SessionAdvisors` | Inject session conversation context into the prompt and manage turns per configuration | Verify session ownership, select session ID server-side, enforce retention and access control |
| `QuestionAnswerAdvisor` | Perform basic RAG by retrieving from `VectorStore` and adding context | Select authorized knowledge sources, control tenant/filters, verify business actions |
| `RetrievalAugmentationAdvisor` | Orchestrate a RAG pipeline using modular building blocks | Determine which use cases need retrieval and data source policies |
| `ReReadingAdvisor` | Augment the prompt using the question re-reading strategy | Decide which tasks benefit from this strategy and evaluate quality |
| `ToolCallingAdvisor` | Orchestrate the tool-calling loop and pass tool results back to the model | Expose scoped tools, validate permissions, and enforce domain rules inside tools/services |
| `SafeGuardAdvisor` | Block or refuse content based on guardrail policy | Enforce authorization, validate data, and apply legal/business rules |
| `StructuredOutputValidationAdvisor` | Validate structured output and optionally prompt the model to fix schema errors | Validate business rules, cross-check data sources, and decide whether to persist |

As of Spring AI 2.1.0, `ChatMemory` and `MessageChatMemoryAdvisor` are deprecated in favor of Session Memory. For new code, prefer `SessionAdvisors` and the Session Memory documentation for your release rather than starting with the legacy memory API.

`ToolCallingAdvisor` is auto-registered by `ChatClient` in the default configuration unless disabled or a matching `ToolAdvisor` is already present. Avoid registering a duplicate tool-calling advisor. Even when the model requests a tool call, the tool implementation itself must validate parameters, caller identity, permissions, and domain state before executing.

The built-in `SafeGuardAdvisor` is a simple sensitive-word filter. It is useful as an example of an advisor that can block requests, but it is not a comprehensive moderation system and does not replace access control, data validation, or product risk-review processes.

### 11. When Should Logic Live in an Advisor?

Consider an Advisor when the logic exhibits most of these traits:

- Applies around `ChatClient` requests/responses.
- Is reusable across multiple services or AI calls.
- Does not depend deeply on one specific business workflow.
- Can be described as a request, response, or stream processing step.
- Has clear configuration and can be tested independently.

Examples: adding correlation metadata, measuring timing, normalizing part of a prompt, retrieving shared context, validating AI content, or managing session context.

If the logic needs to know "which order qualifies for a refund", "which customer is eligible", "what quota remains", or "whether to record a transaction", that is business logic. Put it in the service/domain layer and let Advisors provide supporting context or guardrails only.

### 12. When Should Logic NOT Live in an Advisor?

Avoid using an Advisor to hold:

- Business rules determining entity state or customer entitlements.
- Multi-step transactional workflows or updates across multiple aggregates.
- Primary authorization for repositories, object storage, or external APIs.
- Workflow orchestration logic not tied to a single `ChatClient` invocation.
- Controller concerns such as HTTP status codes, request binding, or response DTOs.
- Shared mutable state across concurrent requests in a singleton advisor.

An Advisor can call another component to handle a single concern, but if it orchestrates multiple repositories, transactions, and domain events, it has become a business service placed in the wrong layer. Move that workflow to a service and keep the advisor focused on AI requests/responses.

### 13. Advisors Only Wrap ChatClient

The advisor chain executes for `ChatClient` calls. If code calls `ChatModel.call(prompt)` directly or calls a provider API via a separate SDK, advisors registered on `ChatClient` do not run automatically. Therefore:

- Use `ChatClient` when you want to leverage the advisor chain and client-level features.
- If a service uses `ChatModel` directly, invoke the required components explicitly or create an appropriate shared abstraction.
- Do not assume every request to a provider goes through guardrail, logging, or retrieval advisors.
- Audit all model invocation paths when evaluating security and observability.

This is critical when an application mixes `ChatClient`, directly injected `ChatModel`, and integrations calling external providers.

### 14. Advisors for Call and Streaming

Spring AI separates interfaces by execution style:

| Interface | Method | Used For |
| --- | --- | --- |
| `CallAdvisor` | `adviseCall(ChatClientRequest, CallAdvisorChain)` | `.call()` with a complete response |
| `StreamAdvisor` | `adviseStream(ChatClientRequest, StreamAdvisorChain)` | `.stream()` with `Flux<ChatClientResponse>` |

If an advisor only observes or transforms a complete response, implementing a call advisor is sufficient for synchronous requests. If the client supports streaming, implement the corresponding stream advisor. For streaming, do not buffer the entire response into memory just to perform an operation that can run incrementally; if aggregation is needed for end-of-stream logging, use an appropriate utility and watch out for sensitive data.

Some advisors need to retain state between request and response. Use the advisor context passed along the request/response chain for per-call state; never use mutable fields in a singleton to store the prompt or user ID of the current request.

### 15. Handling Errors at the Right Layer

Classify errors by responsibility:

| Error Type | Primary Handling Layer | Example |
| --- | --- | --- |
| Invalid input | Controller / validation layer | Missing order ID or blank question |
| Unauthorized | Security / business service | User reads an order belonging to another tenant |
| Domain rule violation | Domain/application service | Order is already canceled so address change cannot be requested |
| Technical error around model call | Advisor or AI gateway | Record metrics, attach context, translate provider errors per policy |
| Model refusal or invalid output schema | Guardrail/validation advisor and service | Filtered response or DTO failing schema validation |
| Unable to complete use case | Application service / controller | Return appropriate business error or processing status |

An advisor can block a request and build a refusal response. When it does, it must use the proper refusal structure so `ChatClient` and other advisors recognize it as a refusal rather than mistaking it for a normal answer. The service still decides how to translate that state into a use-case outcome.

Never retry indefinitely inside an advisor. Retries can repeat tool calls, incur costs, or double side effects if downstream actions are non-idempotent. Only retry transient errors, cap retry attempts, and ensure idempotency when required.

### 16. Testing Advisors and Services Separately

Test both components against their respective contracts:

| Test | What to Verify |
| --- | --- |
| Advisor unit test | Request is processed properly, chain is called the expected number of times, response/errors are handled, order is correct |
| Stream advisor test | Chunks are forwarded in order, errors and cancellations are handled |
| Advisor chain integration test | Advisors run in order, context and parameters reach the right advisor |
| Service unit test | Authorization, domain rules, data passed to ChatClient, and output handling |
| Service integration test | Repositories, transaction boundaries, and use-case outcomes |
| End-to-end test | Real request flowing through controller, service, advisor chain, and test/stub provider |

For services, verify that no model call occurs if authorization fails or input validation does not pass. For advisors, test chain success, exception propagation, and refusal responses. You can mock `CallAdvisorChain` to verify that a simple timing advisor invokes `nextCall(...)` exactly once.

Do not use a single live-provider integration test to verify every domain rule. Separate deterministic service tests from tests involving non-deterministic LLM outputs; in AI integration tests, assert structure, status, metadata, and acceptance criteria rather than exact full-text string equality.

### 17. Common Design Mistakes

| Poor Design | Consequence | How to Fix |
| --- | --- | --- |
| Placing order authorization checks inside an Advisor | Direct paths bypassing the client or other services may skip checks | Enforce authorization in the service/security layer before building the prompt |
| Putting an entire workflow inside an Advisor | Advisor becomes hard to reuse and hard to test per use case | Move the workflow into an application service |
| Enabling RAG on every request by default | Increases latency/tokens and injects irrelevant data | Enable retrieval only for use cases needing external knowledge |
| Storing user/session ID in a singleton Advisor field | Concurrent requests can mix up contexts | Pass per-request parameters and use advisor context |
| Implementing only `CallAdvisor` while using streaming | The concern never runs for `.stream()` | Implement `StreamAdvisor` and test streaming |
| Relying on Advisors to guard all model calls | Direct `ChatModel` calls bypass the chain | Audit all model call paths and enforce permissions at the application layer |
| Retrying model calls without limits | Inflates cost and risks repeating side effects | Cap retries, classify errors, and ensure idempotency |

### 18. Logic Placement Decision Checklist

- [ ] Does the logic apply across multiple `ChatClient` calls? If yes, consider an Advisor.
- [ ] Does the logic represent a use case or domain rule? Place it in the service/domain layer.
- [ ] Does the logic need repository access or business state updates? Let the service orchestrate it.
- [ ] Does the logic only handle prompts, responses, context, or streams? It can be an Advisor.
- [ ] Are security checks enforced before data enters the prompt?
- [ ] Have call, stream, or both modes been identified?
- [ ] Are advisor order and context-shared data clearly defined?
- [ ] Have shared mutable fields across concurrent requests been avoided?
- [ ] Have direct `ChatModel` call paths been audited since they bypass the ChatClient advisor chain?
- [ ] Do advisors and services each have dedicated unit tests and appropriate integration tests?

### References

- [Spring AI 2.1.0 — Advisors API](https://docs.spring.io/spring-ai/reference/api/advisors.html)
- [Spring AI 2.1.0 — ChatClient API](https://docs.spring.io/spring-ai/reference/api/chatclient.html)
- [Spring AI 2.1.0 — Session Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html)
- [Spring AI 2.1.0 — Writing an Advisor](https://docs.spring.io/spring-ai/reference/api/advisors/custom.html)

### Summary

Advisors are extension points wrapping `ChatClient` invocations, suited for shared AI concerns such as session context, retrieval, guardrails, logging, and response processing. Business services orchestrate use cases, verify permissions, load data, apply domain rules, and decide how to use model outputs. The advisor chain follows a defined order where requests flow forward and responses unwind backward; call and streaming use their respective interfaces. Preserving this boundary keeps advisors reusable, keeps business workflows explicit in services, and ensures critical rules do not depend on whether a call passed through the advisor chain.
