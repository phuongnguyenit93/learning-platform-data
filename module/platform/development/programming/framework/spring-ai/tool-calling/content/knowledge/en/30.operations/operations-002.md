# Ensuring Shared Callbacks Are Safe for Concurrent Requests

> **Chapter:** Operations — **Module:** SPRING_AI_TOOL_CALLING. This lesson examines a Spring AI **2.1.0** application serving multiple concurrent users with `ChatClient`, `@Tool`, `ToolCallback`, JSON Schema, and `ToolContext`. The goal is to keep data, access permissions, and per-call state independent even when requests share a single Java callback instance. Model orchestration, error handling, monitoring, and testing are placed in the proper context of tool calling operations.

## 1. Objectives

After this lesson, you will be able to:

1. Distinguish between **sharing callback objects** and **sharing per-request data**.
2. Identify race conditions, tenant/user leakage, and hidden state sources in `@Tool`, `FunctionToolCallback`, `ToolCallback`, converters, or dependent services.
3. Design **stateless** tools, passing `tenantId`, `userId`, and request ID via a per-request `ToolContext`; enforce authorization checks in the domain layer.
4. Explain why **per-session** synchronization is needed for multiple chat turns in the same conversation, while different sessions should still run concurrently.
5. Verify safety under intentional concurrent calls, retries, timeouts, idempotency, limits, and observability.

## 2. How Does the Problem Happen?

Suppose a shared `ChatClient` and a shared `OrderTools` bean serve two HTTP requests:

| Time | Request A | Request B |
| --- | --- | --- |
| T1 | User Alice from tenant `ACME` asks about order `ORD-7` | |
| T2 | Callback writes `currentTenant = "ACME"` | |
| T3 | | User Bob from tenant `BETA` asks about order `ORD-9` |
| T4 | | Callback writes `currentTenant = "BETA"` |
| T5 | Callback A reads `currentTenant` and queries `ORD-7` using tenant `BETA` | |
| T6 | | Callback B completes normally |

Even though the `@Tool` method receives the exact JSON arguments, **shared instance fields can be overwritten between two threads**. Depending on how the service checks permissions, A may receive incorrect data, encounter an authorization error, or cause cross-tenant data leakage if the query is not tenant-scoped.

```mermaid
sequenceDiagram
    participant A as Request A (ACME)
    participant T as Shared OrderTools
    participant B as Request B (BETA)
    A->>T: set currentTenant = ACME
    B->>T: set currentTenant = BETA
    A->>T: getOrder("ORD-7")
    Note over T: Reads currentTenant = BETA
    T-->>A: Wrong context / wrong tenant access
```

A common misconception: Spring AI does not turn every `@Tool` method into a parallel task. However, when a server receives **multiple requests** at the same time, the same tool object can be invoked from multiple threads or reactive threads; with models that can emit multiple tool calls and systems that run callbacks in parallel, thread-safety becomes even more critical. **Never rely on the assumption that callbacks are only called sequentially.**

## 3. What Can Be Shared and What Must Be Isolated?

| Component | Typically Appropriate Scope | Condition |
| --- | --- | --- |
| Configured `ChatClient` | Reusable across requests | Create a **new prompt/request spec** via `.prompt()` for each call; do not store an in-progress spec in a shared field |
| `@Tool` object, `ToolCallback`, `ToolCallbackProvider` | Reusable | The callback and all shared dependencies must be thread-safe for concurrent calls; do not write request data into instance fields |
| `ToolDefinition`, JSON Schema, converter configuration | Shared | Immutable after initialization; do not mutate while requests are running |
| Repository/service, HTTP client, connection pool | Shared per framework design | Follow the implementation's thread-safety guarantees; transactions and permissions must bind to the right request |
| `ToolContext` containing `tenantId`, `userId`, correlation ID | **Per-request** | Sourced from server-side authentication; create a separate map, avoid mutating values after calling |
| Local variables inside callback methods | Per invocation | Do not leak through static fields, mis-keyed caches, or closures over mutable variables |
| Conversation/session ID | **Per-conversation** | Assigned from an authorized session; serialize turns sharing the same session |
| Write command info, retry, idempotency | Per operation or request, persisted if needed | Do not use local counters/locks inside callbacks to protect across multiple processes |
| Metrics, tracer, logger | Shared | Attach correlation/trace context per call; limit sensitive labels and cardinality |

Key rule: **configuration and services can be shared; caller identity, in-flight data, conversation state, and permissions must be properly scoped**.

In Spring AI 2.1.0, `ChatClient` registers `ToolCallingAdvisor` to orchestrate the tool calling loop. `ToolCallingManager` resolves and executes the matching callback by name, then returns the result to the model. Reusing a callback does not cause the framework to automatically protect mutable fields created by the application.

## 4. Anti-Pattern: Callbacks Holding Request State in Fields

The following code is **unsafe** when multiple requests share the object:

```java
import org.springframework.ai.tool.annotation.Tool;

final class UnsafeOrderTools {

    private final OrderQueryService orders;

    // WRONG: concurrent requests read/write fields on a single object.
    private String currentTenantId;
    private String currentUserId;

    UnsafeOrderTools(OrderQueryService orders) {
        this.orders = orders;
    }

    void setCaller(String tenantId, String userId) {
        this.currentTenantId = tenantId;
        this.currentUserId = userId;
    }

    @Tool(description = "Look up order status")
    public OrderStatus getOrderStatus(String orderId) {
        return orders.findAuthorized(
            currentTenantId, currentUserId, orderId);
    }
}
```

The pattern `tools.setCaller(...); chatClient.prompt().tools(tools).call()` is very dangerous: between `setCaller` and when the model actually requests tool execution, there can be **multiple LLM round-trips, network latency, retries**, and other requests interleaving. `volatile` only addresses certain visibility issues across threads; it **does not make a write-then-read sequence atomic**, so it remains broken.

Similarly, the following forms of state commonly cause bugs:

- Shared `StringBuilder lastResult`, `HashMap<String,Object> currentArgs`, result lists, or `SimpleDateFormat` mutated across calls.
- A `lastToolContext` field for "conveniently retrieving the tenant again", or a `static` variable storing the active user.
- A `FunctionToolCallback` taking a lambda closing over `AtomicReference<Caller> currentCaller`; atomicity of a single `set` does not stop another call from changing the identity.
- An `orderId -> result` cache missing tenant, permission, or data version in the cache key; a valid lookup can return another tenant's data.
- An `int calls++` counter or plain map for rate limiting; updates are lost and quotas are misallocated when multiple workers/instances run concurrently.
- Storing `Transaction`, `EntityManager`, `ResultSet`, or a mutable SDK request builder in a field and using it concurrently.

## 5. Correct Design: Stateless Callbacks and Per-Request `ToolContext`

Spring AI allows a `ToolContext` parameter in `@Tool` methods. The application supplies data via `.toolContext(Map.of(...))`; these values **are not included in the JSON Schema seen by the model**. The model selects the tool and provides business arguments like `orderId`, while the server provides the authenticated identity.

### 5.1. Complete Java Example of the Concurrency Boundary

The following example illustrates only the **order read path**; `OrderQueryService` is a domain-layer interface requiring an implementation that enforces permissions against real data.

```java
import java.util.Map;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.tool.ToolContext;
import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.stereotype.Component;
import org.springframework.stereotype.Service;

record OrderStatus(String orderId, String state) {}

interface OrderQueryService {
    // Must filter by tenant and verify the user is permitted to view orderId.
    OrderStatus findAuthorized(String tenantId, String userId, String orderId);
}

record Caller(
    String tenantId,
    String userId,
    String requestId,
    boolean canReadOrders
) {}

@Component
final class OrderTools {

    private final OrderQueryService orders;

    OrderTools(OrderQueryService orders) {
        this.orders = orders;
    }

    @Tool(
        name = "get_order_status_v1",
        description = "Only look up the status of orders the user is permitted to view. " +
                      "Does not modify orders."
    )
    public OrderStatus getOrderStatus(
        @ToolParam(description = "Order ID, formatted as ORD-123")
        String orderId,
        ToolContext context
    ) {
        // Local variables scoped to this exact invocation, no mutable fields.
        String tenantId = requiredContext(context, "tenantId");
        String userId = requiredContext(context, "userId");

        if (orderId == null || !orderId.matches("ORD-[0-9]{1,12}")) {
            throw new IllegalArgumentException("Invalid order ID");
        }

        // The domain layer must validate tenant + per-order permissions.
        return orders.findAuthorized(tenantId, userId, orderId);
    }

    private static String requiredContext(ToolContext context, String key) {
        if (context == null) {
            throw new SecurityException("Missing trusted context");
        }
        Object value = context.getContext().get(key);
        if (!(value instanceof String text) || text.isBlank()) {
            throw new SecurityException("Missing authentication info: " + key);
        }
        return text;
    }
}

@Configuration(proxyBeanMethods = false)
class AiClientConfig {

    @Bean
    ChatClient orderChatClient(ChatModel chatModel) {
        // Shared ChatClient, tools not exposed to everyone by default.
        return ChatClient.builder(chatModel).build();
    }
}

@Service
final class OrderChatService {

    private final ChatClient client;
    private final OrderTools orderTools;

    OrderChatService(ChatClient orderChatClient, OrderTools orderTools) {
        this.client = orderChatClient;
        this.orderTools = orderTools;
    }

    String answer(String question, Caller caller) {
        // Caller must come from server-side auth, not from the LLM or user JSON.
        if (caller == null || !caller.canReadOrders()) {
            throw new SecurityException("No permission to look up orders");
        }

        // Immutable map, created fresh for each request.
        Map<String, Object> context = Map.of(
            "tenantId", caller.tenantId(),
            "userId", caller.userId(),
            "requestId", caller.requestId()
        );

        return client.prompt()
            .user(question)
            .tools(orderTools)       // Only expose the tool to requests passing the gate.
            .toolContext(context)    // Tenant/user are not sent to the model.
            .call()
            .content();
    }
}
```

In production, the application must construct `Caller` from a backend-authenticated principal/session/token and **validate the presence of all values** before building `Map.of` (which rejects `null`). HTTP APIs must never trust client-asserted `tenantId` or `userId`. `OrderQueryService.findAuthorized(...)` must verify access on each record using tenant-scoped queries, because tool names, prompts, and schemas are not access controls.

**Why does this example handle concurrency safely?**

- `OrderTools` only holds a `final` reference to a thread-safe service; it stores no `tenantId`, `userId`, `orderId`, or request buffers.
- Each call to `answer(...)` creates a distinct `Prompt` from `client.prompt()`, a distinct context map, and distinct local variables.
- The model only produces `orderId`. `ToolContext` carries the identity to the exact callback invocation; identity is never taken from the model.
- The callback reads context **at execution time**, without relying on the HTTP thread's `ThreadLocal`.
- The service enforces access control itself. If the model fabricates another tenant's order ID, the service rejects it.

### 5.2. Can `.defaultTools(...)` Be Used?

Yes, if the tool is **safe for every request using that client**, and the callback along with its dependencies are thread-safe:

```java
ChatClient client = ChatClient.builder(chatModel)
    .defaultTools(orderTools)
    .build();
```

However, Spring AI 2.1.0 documentation states that default tools are shared across requests using that client; `.tools(...)` at the call site **adds to**, rather than replaces, `.defaultTools(...)`. If tool permissions vary by user, select tools per request and verify permissions before querying downstream systems. You cannot "hide" a tool configured as a default simply by omitting it from `.tools(...)`.

### 5.3. When Is State Needed?

Not all state is wrong. What matters is **the right scope and the right synchronization mechanism**:

| Scenario | Appropriate Storage |
| --- | --- |
| Computation result within a single call | Local variables or an object scoped strictly to that invocation |
| Request metadata, principal | A new `ToolContext` per request; can be mapped into an immutable record |
| Conversation memory | Session memory with an independent session ID; serialize turns within the same session |
| Shared lookup cache | Thread-safe cache keyed with tenant and access constraints; TTL and invalidation |
| Request totals, latency, errors | Thread-safe Micrometer meters; do not create a meter per user ID |
| Cluster-wide rate limits | Distributed Redis/DB/rate limiter or gateway; synchronize on the right user/tenant key |
| Data-mutating commands | Application-managed transactions, optimistic locking, and idempotency keys |

## 6. Two Different Kinds of Concurrency: Callbacks vs. Conversations

**Type A — two independent sessions:** Alice and Bob can send requests concurrently; callbacks remain safely shared if stateless and the service protects data by principal.

**Type B — two turns within the same session:** two messages arrive nearly simultaneously for the same conversation. Even when callbacks are thread-safe, **the ordering of chat history and tool results** can become interleaved. Spring AI 2.1.0 includes the Session API; `SessionAdvisors` documentation explicitly notes that two concurrent calls on the same session can interleave messages, and recommends **serializing calls per session in the application**.

```mermaid
flowchart TB
  A["Request A / session-101"] --> Q1["Queue session-101"]
  B["Request B / session-101"] --> Q1
  C["Request C / session-202"] --> Q2["Queue session-202"]
  Q1 --> T["Shared stateless callback"]
  Q2 --> T
  T --> S["Business service checking tenant + user"]
```

Coordination should be keyed by `sessionId`; **do not put `synchronized` on the entire tool method**, as that blocks independent tenants/sessions and creates a bottleneck. In multi-replica deployments, `ConcurrentHashMap<sessionId, Lock>` only locks within **a single JVM**, which is insufficient to control turn ordering across nodes. Use a queue, lease, or distributed per-session coordination mechanism capable of handling timeouts and failures if cluster-wide ordering must be guaranteed.

When using `SessionAdvisors` in Spring AI 2.1:

```java
ChatClient client = ChatClient.builder(chatModel)
    .defaultAdvisors(SessionAdvisors.builder(sessionService).build())
    .build();

String answer = client.prompt()
    .user(question)
    .advisors(SessionAdvisors.session(sessionId))
    .tools(orderTools)
    .toolContext(context)
    .call()
    .content();
```

This is a **condensed session integration** snippet; a real application must configure `SessionService` and the `spring-ai-session-advisor` artifact. `sessionId` must be bound to a conversation authorized by the backend; never hardcode a single fixed session ID for all requests. Serializing turns for the same session is the application's responsibility, not an automatic side effect of passing the right ID.

**Version differences:** `ChatMemory` and `MessageChatMemoryAdvisor` still exist in Spring AI 2.1 but are marked **deprecated as of 2.1.0**, moving toward the Session API. Do not take a memory example from Spring AI 1.x and assume 2.1's concurrency/session semantics are identical.

## 7. Risks from Tool Dependencies and External Systems

A `@Tool` "without mutable fields" can still be unsafe if its dependencies hold shared state:

**Repositories/transactions.** Spring Data repositories are generally designed to be shared, but you should not store a request-bound `EntityManager`, transaction, or JDBC cursor in a tool field. Verify transaction policies in the service; read queries still need tenant/owner filtering to prevent IDOR.

**HTTP clients and headers.** Use clients/pools according to library guidance; create separate requests and headers per invocation. Never mutate a shared `HttpHeaders` instance to `Authorization: Bearer A-token` and then send request B.

**Caches.** If two tenants share the same order ID `ORD-7`, `cache.get("ORD-7")` can easily collide. The key can be `(tenantId, orderId)`, but if individual users have different view permissions, the cache must also handle permission policies, lifecycle, and ACL versions; consider caching only tenant-checked data and always validating permissions on every read.

**MCP.** In Spring AI 2.1, **modern** MCP connections default to `client-scope=PER_REQUEST`, ensuring each `ChatClient` request resolves callbacks under its corresponding identity. `SHARED` should only be used when the server is called with a single identity, such as a service account; if tool lists vary by user, `SHARED` can reuse the first user's list. **Legacy** MCP uses clients/sessions shared per connection; a protocol session is not a tenant boundary. Regardless of scope, authentication at the MCP server and client lifecycle must still be controlled.

**Reactive/streaming.** A tool may execute on a different thread from the one that created the request. Spring AI explicitly documents that for MCP streaming, tool callbacks may run later on a Reactor scheduler. Do not rely on `ThreadLocal<Principal>`, request-scoped proxies, `MDC`, or thread-bound security contexts without an explicit context propagation mechanism. `ToolContext` is the explicit channel for application-provided data; accessing external systems under a user's identity must be bound to the corresponding request/client.

## 8. Retries, Limits, and Side-Effecting Commands

Concurrency data safety is different from **repeat-execution safety**. An order-creation or money-transfer tool can be invoked a second time due to timeouts, application retries, model re-generation, or a callback running on another node. `synchronized` within one JVM does not prevent duplicate execution across two nodes.

Suppose the `submit_payment` tool accepts a server-validated `paymentRequestId`:

1. Generate a stable idempotency key for **the same operation**, such as `(tenantId, paymentRequestId)`; do not generate a new key on each retry.
2. Use unique keys or DB transactions/constraints so only one write succeeds; retries receive the same result or the in-progress operation's status.
3. Distinguish "outcome unknown due to timeout" from "not yet executed": always query recorded state before deciding to retry.
4. Enforce quotas per tenant/user/service and concurrency limits on downstream systems; do not use an `int counter` on a callback instance as a distributed rate limiter.
5. For dangerous operations, use an application-controlled confirmation step, with an authorizer re-checking right before writing.

Spring AI 2.1.0 provides **tool call limits** in `DefaultToolCallingManager`: defaults are **40 calls per tool/turn** and **150 total calls per turn**. These limits exist to prevent runaway model loops; they **do not** replace concurrency limits, database access rate limits, API quotas, or cluster-wide idempotency.

Example of configuring tighter default limits via properties:

```yaml
spring:
  ai:
    tools:
      limits:
        max-calls-per-tool-default: 20
        max-total-tool-calls: 60
```

The values `20` and `60` above merely illustrate tighter configuration; tune them according to business requirements and valid tool call counts. Separate limiters can be placed at the service/gateway when external resources need protection.

### Errors Must Be Returned at the Right Boundary

Spring AI 2.1 documentation notes that `DefaultToolExecutionExceptionProcessor` can convert a `RuntimeException` message into a result sent back to the model; the default is `spring.ai.tools.throw-exception-on-error=false`. If an exception message contains tokens, DB queries, or usernames, they can leak into model output. Use sanitized error messages, or configure exceptions to be thrown so the application can handle them and map them to safe responses:

```yaml
spring:
  ai:
    tools:
      throw-exception-on-error: true
```

Never return secrets, stack traces, internal tenant details, or sensitive results in tool text returned to the model. The system must distinguish authorization denial (403), invalid input (400), and transient errors (503) at the application boundary; exact mapping depends on the product's API flow.

## 9. Intentional Concurrency Testing Scenarios

Testing a callback with **a single** request will not uncover state cross-talk. The test suite must create two calls with different permissions and force them to overlap in time. You can start at the **Java layer** using a single shared `OrderTools`, a mock/fake `OrderQueryService`, `CountDownLatch`, and `ExecutorService`, without needing a real LLM.

Conceptual example of a JUnit 5 test:

```java
@Test
void sharedToolUsesItsOwnContextForConcurrentCalls() throws Exception {
    CountDownLatch start = new CountDownLatch(1);
    OrderQueryService fake = (tenant, user, orderId) ->
        new OrderStatus(tenant + "/" + orderId, user);

    OrderTools shared = new OrderTools(fake);
    ExecutorService pool = Executors.newFixedThreadPool(2);
    try {
        Future<OrderStatus> acme = pool.submit(() -> {
            start.await();
            return shared.getOrderStatus(
                "ORD-7",
                new ToolContext(Map.of("tenantId", "ACME", "userId", "alice")));
        });
        Future<OrderStatus> beta = pool.submit(() -> {
            start.await();
            return shared.getOrderStatus(
                "ORD-9",
                new ToolContext(Map.of("tenantId", "BETA", "userId", "bob")));
        });

        start.countDown();
        assertEquals("ACME/ORD-7", acme.get(3, TimeUnit.SECONDS).orderId());
        assertEquals("alice", acme.get().state());
        assertEquals("BETA/ORD-9", beta.get(3, TimeUnit.SECONDS).orderId());
        assertEquals("bob", beta.get().state());
    } finally {
        pool.shutdownNow();
    }
}
```

*Imports needed in the test:* `org.junit.jupiter.api.Test`, `org.junit.jupiter.api.Assertions.assertEquals`, `java.util.Map`, `java.util.concurrent.*`, and `org.springframework.ai.tool.ToolContext`. This test checks context isolation, but **does not by itself prove the absence of races under all schedules**. To reproduce the anti-pattern from Section 4, use two `CountDownLatch`/`CyclicBarrier` instances to intentionally block between "field write" and "field read", producing a repeatable interleaving; avoid tests relying on `Thread.sleep(...)` hoping a race happens spontaneously.

After callback-level tests, verify further:

| Case | Result to Prove |
| --- | --- |
| 50–100 parallel read requests across multiple tenants | No cross-tenant answers/callback results, no unintended data mutation |
| Two users querying the same order ID | Each party only sees data they are authorized to view |
| Request missing `userId`/`tenantId` | Fail closed; service is never called with a default identity |
| Model returns invalid `orderId` | Callback rejects; repository is not called |
| Same session receives two concurrent turns | Serialized per session; history and tool result ordering remain accurate |
| Two independent sessions running concurrently | Can proceed in parallel without being unreasonably blocked by a global lock |
| Timeout error in a write tool | No duplicate transactions created on retry; final state is verifiable |
| Stream/chat switches threads | Identity propagates cleanly via context, without depending on lost `ThreadLocal` values |
| Cache hit after permission change | Does not return unauthorized stale data |
| Service quotas under high load | Controlled rejection/throttling; does not exhaust pools/DB |

For side-effecting tools, run tests against a fake service or isolated environment to avoid mutating real business data. When measuring races, use deterministic synchronization points; when measuring throughput, run stress/integration tests while monitoring connection pools and active request counts. Those two test types verify two different problems.

## 10. Observability and Incident Handling Under High Concurrency

Spring AI 2.1 emits a Micrometer observation for tools under the name `spring.ai.tool`. Correlate a trace across the HTTP request, model calls, and callbacks, while recording non-sensitive fields such as `toolName`, `requestId`, `sessionId` (where access is controlled), latency, status, and error category.

- **Do not** output raw `ToolContext`, tokens, customer/order content, or sensitive arguments/results into default logs.
- Monitor `in_flight_tools`, call counts by tool name, duration percentiles, timeout errors, rate-limit events, authorization denials, and retries/idempotency conflicts.
- Separate aggregate metrics by tool/provider from detailed logs containing request IDs. Do not attach user IDs, order IDs, or request IDs as **metric labels** due to high cardinality and potential data exposure.
- If the same callback slows down under increased load, check connection pools, lock granularity, cache contention, retry storms, and thread pools before concluding the model is slow.
- Upon noticing a tenant mismatch, **halt affected queries**, trace the path principal → `ToolContext` → repository; specifically look for instance fields, mutable maps, wrong cache keys, and MCP shared identity.

## 11. Pre-Deployment Checklist

1. All fields in shared tool beans are immutable configuration dependencies or justified thread-safe structures; never store users, tenants, request inputs, or results.
2. `ChatClient.prompt()` is created fresh per call; never reuse a partially configured request spec.
3. A fresh `ToolContext` is created per request with data from an authenticated backend; never use a default context containing user identity.
4. `ToolDefinition` and callback names are stable; a permission gate decides which tools are passed to the request; services always check permissions per record.
5. All caches, quotas, locks, and transactions are scoped properly to request/tenant/session and account for multiple processes.
6. Each conversation has a separate session ID; turns within the same session are serialized, while independent sessions can run concurrently.
7. Callbacks and dependencies work across thread switches; streaming/MCP do not wrongly rely on `ThreadLocal`.
8. Side-effecting tools support idempotency and handle timeouts in an "outcome unknown" state.
9. Errors do not leak secrets to the model; logging/metrics carry correlation IDs while masking protected data.
10. Deterministic per-tenant concurrency tests, session ordering tests, retry/idempotency tests, and real-load monitoring are in place.

## 12. References

- [Spring AI 2.1.0 — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html): `@Tool`, `ToolCallback`, `.tools()`/`.defaultTools()`, `ToolContext`, error processor, tool call limits, and observation.
- [Spring AI 2.1.0 — ToolCallingAdvisor](https://docs.spring.io/spring-ai/reference/api/tools/tool-calling-advisor.html): tool calling loop, advisor ordering, history configuration inside the tool loop.
- [Spring AI 2.1.0 — Session ChatClient Integration](https://docs.spring.io/spring-ai/reference/api/session/chat-client.html): `SessionAdvisors`, session ID, constraints under concurrent turns, and streaming flows.
- [Spring AI 2.1.0 — MCP Client Boot Starter](https://docs.spring.io/spring-ai/reference/api/mcp/mcp-client-boot-starter-docs.html): client scope `PER_REQUEST`/`SHARED`/`CUSTOM`, identity, legacy MCP sessions, and streaming considerations.
- [Spring AI 2.1.0 GA Announcement — Nov 20, 2026](https://spring.io/blog/2026/11/20/spring-ai-2-1-0-GA-available-now/): confirms the 2.1.0 release milestone and Session API / tool call limits changes.

> **Note on examples:** the Java snippets illustrate how to design concurrency boundaries rather than a standalone deployable application; real services, corresponding dependencies, and authentication configurations must be provided. In the test example, no real model was called or test executed; actual integration must be verified against your project's Spring AI 2.1.0 configuration and deployment environment.
