# Isolating Context Across Concurrent Conversations and Requests

Spring AI applications typically share a single `ChatClient`, a `ToolCallback` bean, and singleton services across many users. This is safe when shared components hold only immutable configuration, while per-caller data is passed per request. Storing `tenantId`, `userId`, `conversationId`, or `ToolContext` in a mutable field allows concurrent requests to overwrite each other's data and leak information across users or tenants.

This lesson focuses on isolating context when multiple conversations and multiple requests run simultaneously. We will separate caller identity, tenant, conversation ID, and request ID; pass context explicitly on each invocation; keep callbacks stateless per request; and test to detect context mixing.

## 1. Why Can Context Get Mixed Up?

Suppose `CustomerLookupCallback` is a Spring singleton. Two requests arrive nearly simultaneously:

- Request A belongs to `user-17`, tenant `tenant-A`, conversation `conv-A`.
- Request B belongs to `user-29`, tenant `tenant-B`, conversation `conv-B`.

If the callback stores the tenant in a field before calling the service, the execution order might proceed as follows:

1. Request A writes `currentTenant = tenant-A`.
2. Request B overwrites `currentTenant = tenant-B`.
3. Request A continues querying but uses `tenant-B`.

This is a race condition. One request can read another tenant's data even though both users authenticated properly. Similar bugs occur if the application stores the caller in a static variable, mutable singleton, cache without a tenant key, or an uncleaned `ThreadLocal`.

The design principle is: **shared objects hold configuration; each call carries its own data in that call's parameters**.

## 2. Distinguishing Identifiers and Lifecycles

Do not lump everything into a single session string or a poorly defined object. Each identifier has its own scope:

| Value | Scope | Origin | Used for |
| --- | --- | --- | --- |
| `subjectId` | User identity | Authenticated principal/session | Identifying who is calling |
| `tenantId` | Data boundary | Permission-verified tenant resolver | Isolating data across organizations |
| `conversationId` | A multi-turn conversation | Created or verified by the application | Fetching the right conversation history |
| `requestId` | A single HTTP/API request | Gateway or application | Correlating logs and traces |
| `tool_call_id` | A single model tool call | Provider/model response | Matching a tool call with its corresponding result |

`conversationId` may span multiple requests to maintain history. `requestId` changes with each request. `tool_call_id` has an even narrower scope and must not be used to identify users or conversations. `tenantId` and `subjectId` must come from trusted application sources.

The data flow should have clear boundaries:

```mermaid
flowchart TD
    A["HTTP request"] --> B["Authenticate principal"]
    B --> C["Verify tenant and conversation access rights"]
    C --> D["Create immutable ExecutionContext"]
    D --> E["ChatClient prompt"]
    E --> F["Request ToolContext"]
    F --> G["ToolCallback call(...)"]
    G --> H["Validate + authorization"]
    H --> I["Business service with explicit tenant"]
    I --> J["Minimal tool result"]
```

`ToolContext` carries a chat invocation's data to the callback. It does not replace `ChatMemory`: context serves tool execution, whereas memory stores conversation messages.

## 3. Creating an Immutable ExecutionContext per Request

Group the required values into a record. Include only the fields that the tool actually needs:

```java
public record ToolExecutionContext(
        String subjectId,
        String tenantId,
        String conversationId,
        String requestId) {

    public ToolExecutionContext {
        if (subjectId == null || subjectId.isBlank()) {
            throw new IllegalArgumentException("subjectId is required");
        }
        if (tenantId == null || tenantId.isBlank()) {
            throw new IllegalArgumentException("tenantId is required");
        }
        if (conversationId == null || conversationId.isBlank()) {
            throw new IllegalArgumentException("conversationId is required");
        }
        if (requestId == null || requestId.isBlank()) {
            throw new IllegalArgumentException("requestId is required");
        }
    }
}
```

Records have final fields and no setters. Avoid adding a mutable `Map`, `HttpServletRequest`, `Authentication`, `EntityManager`, transaction, or request-scoped object to the record. If you need collection metadata, use immutable copies such as `Set.copyOf(...)` or `Map.copyOf(...)` and ensure elements inside them cannot be mutated either.

The application builds the context after authenticating and verifying the tenant:

```java
ToolExecutionContext executionContext = new ToolExecutionContext(
        authentication.getName(),
        tenantResolver.requireAuthorizedTenant(authentication, requestedTenantId),
        conversationService.requireAccessibleConversation(
                authentication.getName(), requestedConversationId),
        requestId);
```

Do not trust `requestedTenantId` or `requestedConversationId` just because they arrive in a URL/header. `tenantResolver` and `conversationService` must verify that the current user is permitted to use those identifiers.

## 4. Passing Context at the ChatClient Request Level

`ChatClient` can be created once and shared. Data that varies per user must be passed on the specific prompt via `.toolContext(...)`:

```java
import java.util.Map;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.stereotype.Service;

@Service
public class CustomerAssistant {

    private final ChatClient chatClient;
    private final CustomerTools customerTools;

    public CustomerAssistant(
            ChatClient.Builder builder,
            CustomerTools customerTools) {
        this.chatClient = builder.build();
        this.customerTools = customerTools;
    }

    public String answer(
            String question,
            ToolExecutionContext executionContext) {

        return chatClient.prompt()
                .user(question)
                .tools(customerTools)
                .toolContext(Map.of("execution", executionContext))
                .call()
                .content();
    }
}
```

`executionContext` is a local variable of the `answer` call. Two threads calling `answer` with different contexts pass two separate maps to two separate prompts. `ChatClient` and `CustomerTools` can be shared safely if they hold no mutable per-request state.

For security-sensitive data like tenant, subject, or conversation ID, prefer passing context explicitly on the request. Never put the current caller into a shared `defaultToolContext` on the builder or client, because defaults can apply across many requests. Default context is only suitable for general, immutable, non-sensitive configuration metadata.

## 5. Reading Context in @Tool Without Storing It in a Field

Spring AI supports the special `ToolContext` parameter in `@Tool` methods. Model-generated business parameters are still declared separately in the method signature:

```java
import org.springframework.ai.chat.model.ToolContext;
import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.stereotype.Component;

@Component
public class CustomerTools {

    private final CustomerService customerService;
    private final CustomerAuthorization authorization;

    public CustomerTools(
            CustomerService customerService,
            CustomerAuthorization authorization) {
        this.customerService = customerService;
        this.authorization = authorization;
    }

    @Tool(description = "Look up customer in the caller's tenant.")
    public CustomerSummary getCustomer(
            @ToolParam(description = "Customer ID to look up") Long customerId,
            ToolContext toolContext) {

        ToolExecutionContext execution = requireExecutionContext(toolContext);

        authorization.requireAllowed(
                execution.subjectId(),
                execution.tenantId(),
                "customer:read",
                customerId);

        return customerService.findVisibleCustomer(
                execution.subjectId(),
                execution.tenantId(),
                customerId);
    }

    private ToolExecutionContext requireExecutionContext(ToolContext context) {
        if (context == null) {
            throw new AccessDeniedException("Missing tool execution context");
        }
        Object value = context.getContext().get("execution");
        if (!(value instanceof ToolExecutionContext execution)) {
            throw new AccessDeniedException("Invalid tool execution context");
        }
        return execution;
    }
}
```

`customerId` is a model-generated tool argument. `subjectId` and `tenantId` come from the request context. The method reads context into a local variable, checks permissions, and invokes the service with an explicit tenant. Never assign `execution` to a field such as `this.currentExecution`.

## 6. Custom ToolCallbacks Must Be Stateless

When implementing a custom `ToolCallback`, keep fields strictly to immutable configuration and thread-safe dependencies. Per-request data is always read from the `ToolContext` parameter of each call:

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.ai.chat.model.ToolContext;
import org.springframework.ai.tool.ToolCallback;
import org.springframework.ai.tool.definition.ToolDefinition;
import org.springframework.ai.tool.execution.ToolExecutionException;
import org.springframework.security.access.AccessDeniedException;

public class CustomerLookupCallback implements ToolCallback {

    private final ToolDefinition definition;
    private final ObjectMapper objectMapper;
    private final CustomerService customerService;
    private final CustomerAuthorization authorization;

    public CustomerLookupCallback(
            ToolDefinition definition,
            ObjectMapper objectMapper,
            CustomerService customerService,
            CustomerAuthorization authorization) {
        this.definition = definition;
        this.objectMapper = objectMapper;
        this.customerService = customerService;
        this.authorization = authorization;
    }

    @Override
    public ToolDefinition getToolDefinition() {
        return definition;
    }

    @Override
    public String call(String toolInput) {
        throw new ToolExecutionException(
                definition,
                new IllegalStateException("ToolContext is required"));
    }

    @Override
    public String call(String toolInput, ToolContext toolContext) {
        try {
            ToolExecutionContext execution = requireExecutionContext(toolContext);
            CustomerLookupRequest request = objectMapper.readValue(
                    toolInput, CustomerLookupRequest.class);

            validate(request);
            authorization.requireAllowed(
                    execution.subjectId(),
                    execution.tenantId(),
                    "customer:read",
                    request.customerId());

            CustomerSummary result = customerService.findVisibleCustomer(
                    execution.subjectId(),
                    execution.tenantId(),
                    request.customerId());

            return objectMapper.writeValueAsString(result);
        }
        catch (Exception ex) {
            throw new ToolExecutionException(definition, ex);
        }
    }

    private ToolExecutionContext requireExecutionContext(ToolContext context) {
        if (context == null) {
            throw new AccessDeniedException("Missing tool execution context");
        }
        Object value = context.getContext().get("execution");
        if (!(value instanceof ToolExecutionContext execution)) {
            throw new AccessDeniedException("Invalid tool execution context");
        }
        return execution;
    }

    private void validate(CustomerLookupRequest request) {
        if (request == null || request.customerId() == null || request.customerId() <= 0) {
            throw new IllegalArgumentException("customerId must be positive");
        }
    }
}
```

This is an illustrative skeleton; in a real application, classify errors and emit safe messages without sending raw exceptions or stack traces to the model. Once configured, `ObjectMapper` can be shared; do not mutate its configuration after the callback starts serving requests.

## 7. Isolating ChatMemory per Conversation

`ToolContext` and `ChatMemory` solve two different problems:

- `ToolContext` provides execution data for tools within a single chat request.
- `ChatMemory` stores messages so the model can continue a conversation across multiple requests.

Do not use `ToolContext` as a place to store conversation history. Also do not assume `conversationId` automatically authenticates the user. The application must verify that the user has permission to access that conversation before reading or writing memory.

With `MessageChatMemoryAdvisor`, you can supply the conversation ID on each call via an advisor parameter:

```java
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;

ChatClient chatClient = builder
        .defaultAdvisors(
                MessageChatMemoryAdvisor.builder(chatMemory).build())
        .build();

String answer = chatClient.prompt()
        .user(question)
        .advisors(advisors -> advisors.param(
                ChatMemory.CONVERSATION_ID,
                conversationId))
        .tools(customerTools)
        .toolContext(Map.of("execution", executionContext))
        .call()
        .content();
```

`conversationId` here is generated or verified by the application. If the memory store uses a single global ID without tenant/user partitioning, build a namespaced key such as `tenantId:userId:conversationId`, or configure the store to enforce a separate tenant scope. Do not concatenate strings naively if ID components can contain delimiters; use a deterministic encode/compose function.

Every conversation needs its own memory key. If two users use the same `conversationId` without a tenant/user namespace, histories can get mixed up even when each request's ToolContext remains separate.

## 8. Concurrent Requests and Concurrent Tool Calls

Two forms of concurrency must be accounted for:

1. Multiple independent chat requests running simultaneously with different contexts and conversation IDs.
2. One model response requesting multiple tool calls; callbacks may be dispatched in parallel depending on the model, provider, and configuration.

Do not rely on callback completion order. Each invocation must use the context passed with that invocation, never reading a shared variable. If two tool calls have a dependency relationship, orchestrate them sequentially or create a higher-level business tool that executes the entire workflow in a single transaction.

```mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant C as ChatClient singleton
    participant T as ToolCallback singleton
    participant DB as Database
    A->>C: Prompt + Context A
    B->>C: Prompt + Context B
    C->>T: call(args A, Context A)
    C->>T: call(args B, Context B)
    T->>DB: Query tenant A
    T->>DB: Query tenant B
    DB-->>T: Result A
    DB-->>T: Result B
    T-->>A: Response A
    T-->>B: Response B
```

Shared dependencies must also be concurrency-safe. Singleton services should be stateless; repositories and clients should be used according to the framework's thread-safety contracts. Never share an `EntityManager`, mutable DTOs, transaction state, or a `List` being mutated across requests.

For data write operations, each execution needs appropriate transactions and idempotency. The tool call ID can be used for correlation but does not replace a business idempotency key, because a model retry can generate a new tool call ID.

## 9. ThreadLocal, Async, and Reactive Execution

Do not use `ThreadLocal` to store tenant or caller for tool invocations. A request can switch threads when running asynchronously, on an executor, or in a reactive pipeline. Thread pools reuse threads, so stale values can linger if not cleared properly.

Common mistakes:

- Reading `SecurityContextHolder` inside a callback when the tool executes on a thread without a security context.
- Setting the tenant in a `ThreadLocal` and forgetting `remove()` in `finally`.
- Injecting a request-scoped bean into a singleton callback and using it after the request ends.
- Offloading to `CompletableFuture` or a custom executor without passing the execution context.

Prefer passing `ToolExecutionContext` explicitly to methods/services. If an async task needs context, pass the immutable context as a task parameter:

```java
CompletableFuture<CustomerSummary> future = CompletableFuture.supplyAsync(
        () -> customerService.findVisibleCustomer(
                execution.subjectId(),
                execution.tenantId(),
                customerId),
        customerExecutor);
```

Do not assume `ThreadLocal` automatically follows `CompletableFuture`. If a service strictly requires Spring Security context on another thread, configure a dedicated propagation mechanism such as `DelegatingSecurityContextExecutor` or `TaskDecorator`, and test both context restoration and cleanup. With Reactor, pass data through Reactor Context or explicit parameters rather than assuming thread affinity.

## 10. Avoiding Shared Default Context

`defaultToolContext` can be helpful for static application metadata, but should not hold current user info on a singleton ChatClient. If a builder sets a default context containing `tenant-A`, every request using that client may receive that same value.

For per-request sensitive data:

- Create the context after authenticating each request.
- Pass it via `.toolContext(...)` on that prompt.
- Do not modify the map after passing it.
- Do not reuse a mutable `Map` across requests.
- If a default context exists, never put `subjectId`, `tenantId`, permissions, or conversation ID in it.

When combining default context with request context, verify the merge and precedence rules of your Spring AI version. Never assume a security-critical key "will definitely be overwritten" without tests confirming it.

## 11. Testing Context Isolation

Sequential unit tests often miss race conditions. Test multiple simultaneous invocations with different callers and tenants, and verify that the service receives the exact context for each request.

| Test | What to prove |
| --- | --- |
| Two requests, different tenants | Each invocation uses its own tenant |
| Two conversations, same user | Memory history does not mix between the two conversation IDs |
| Two users, same input conversation ID | Server-side ownership check prevents accessing another user's history |
| Singleton callback | No mutable fields hold current caller/context |
| Parallel tool calls | Results do not depend on completion order |
| Async execution | Context is passed explicitly; does not rely on implicit ThreadLocal |
| Missing or wrong-type context | Fails closed before calling service |
| Service error | Context does not leak into the subsequent request |

Example concurrency test using `CountDownLatch` to force two requests to overlap:

```java
@Test
void shouldKeepTenantContextIsolatedAcrossConcurrentCalls() throws Exception {
    CountDownLatch bothCallsEntered = new CountDownLatch(2);
    CountDownLatch releaseCalls = new CountDownLatch(1);

    when(customerService.findVisibleCustomer(anyString(), anyString(), anyLong()))
            .thenAnswer(invocation -> {
                String tenantId = invocation.getArgument(1);
                bothCallsEntered.countDown();
                assertThat(releaseCalls.await(2, TimeUnit.SECONDS)).isTrue();
                return new CustomerSummary(tenantId);
            });

    Future<String> callA = executor.submit(() -> invokeTool(
            "tenant-A", "user-A", "conv-A", "req-A"));
    Future<String> callB = executor.submit(() -> invokeTool(
            "tenant-B", "user-B", "conv-B", "req-B"));

    assertThat(bothCallsEntered.await(2, TimeUnit.SECONDS)).isTrue();
    releaseCalls.countDown();

    assertThat(callA.get()).contains("tenant-A");
    assertThat(callB.get()).contains("tenant-B");
}
```

This is a test skeleton: `invokeTool` must create a fresh `ToolContext` per invocation, call the same singleton callback, and return the callback result. Shut down the executor in teardown and use finite timeouts so the test does not hang when assertions fail.

To test ChatMemory, create two distinct conversation IDs, send separate messages to each conversation, and verify that each read returns only history belonging to the right key. Add an ownership test: user B cannot read user A's conversation merely by submitting A's ID.

## 12. Auditing and Lifecycle Cleanup

Attach `requestId`, `conversationId`, `subjectId`, `tenantId`, and tool name to logs/traces as controlled metadata. Use the same correlation ID across prompt, callback, and service for incident investigation. Do not log full arguments/results if they contain PII or secret data.

When a request finishes or is canceled:

- Do not retain references to the request, context, or authentication inside singletons.
- Cancel dependent tasks if the framework/service supports cancellation.
- Ensure transactions roll back when operations do not complete.
- Clean up ThreadLocal if a legacy mechanism requires its use.
- Do not write late results into conversation memory if the request has lost permission or been canceled; verify memory store and workflow semantics.

## 13. Common Design Mistakes

| Mistake | Risk | Fix |
| --- | --- | --- |
| Storing `currentTenant` in a callback field | Another request can overwrite the tenant | Pass context per `call` |
| Using a global mutable context | Request data gets mixed | Create a fresh map and record for each request |
| Using `conversationId` as proof of authentication | Users can guess or submit another user's ID | Check ownership by subject/tenant |
| Partitioning memory solely by conversation ID | Two users might collide on IDs and share history | Namespace memory keys by tenant/user/conversation |
| Relying on ThreadLocal during async execution | Context can be lost or leak across thread pool | Pass context explicitly or configure propagation |
| Assuming tool calls always run sequentially | Race conditions when callbacks run in parallel | Design stateless callbacks and thread-safe services |
| Using tool_call_id as an idempotency key | Retries can trigger duplicate operations | Use a stable business idempotency key |
| Putting Authentication or request objects in context | Holds heavy references tied to request lifecycle | Convert to a minimal immutable DTO |

## 14. Implementation Checklist

- [ ] Create a new `ToolExecutionContext` for each request.
- [ ] Obtain subject and tenant from authentication sources and check permissions before building context.
- [ ] Verify conversation access rights before reading/writing ChatMemory.
- [ ] Partition memory keys by tenant, user, and conversation.
- [ ] Pass context at the request level using `.toolContext(...)`.
- [ ] Keep ChatClient and callback singletons stateless; allow only immutable configuration fields.
- [ ] Never use static mutable state or ThreadLocal for request context.
- [ ] Never share request-scoped objects, EntityManager, or transactions via context.
- [ ] Handle async/reactive execution by passing context explicitly or configuring tested propagation.
- [ ] Design parallel tool calls to be independent of completion order.
- [ ] Use business idempotency keys for side effects and retries.
- [ ] Include tests for concurrency, cross-tenant isolation, cross-conversation isolation, and missing context.
- [ ] Log controlled correlation metadata and clean up state when requests end.

## References

- [Spring AI 2.1 — Tool Specification Reference: Tool Context](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/tools/reference.html) (SNAPSHOT version; documentation notes stable version is 2.1.0)
- [Spring AI 2.1 — Chat Memory](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/api/chat-memory.html)
- [Spring AI 2.1 — MessageChatMemoryAdvisor](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/client/advisor/MessageChatMemoryAdvisor.html)
- [Spring AI 1.0 — Tool Calling](https://docs.spring.io/spring-ai/reference/1.0/api/tools.html)
- [Spring Security — Concurrency Support](https://docs.spring.io/spring-security/reference/servlet/integrations/concurrency.html)

To properly isolate concurrent conversations and requests, keep per-request data attached to that specific invocation: create an immutable context after authentication, pass it through `ToolContext`, verify conversation memory ownership, and keep callbacks free of mutable state. Shared components can serve multiple users safely when they never store a single request's identity or state in shared fields.
