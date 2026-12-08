# Propagating User Identity, Context, and Correlation IDs Across Layers

This lesson belongs to the `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_LAYERED` module, aimed at helping learners organize software using layered architecture. In the **Cross-Cutting Concerns** chapter, we examine how to propagate actor identity, execution context, and correlation IDs across layers. These pieces of information may be needed in multiple places such as security, auditing, logging, and asynchronous communication. Proper design allows layers to receive the information they need without depending on HTTP objects, global variables, or framework-specific mechanisms.

## 1. Distinguishing Three Types of Information

These concepts are often lumped together under "request context", yet they serve different purposes:

| Information | Question Answered | Examples |
|---|---|---|
| Actor identity | Who or what component is requesting the action? | User ID, service account, actor kind |
| Execution context | Within what scope is this request running and what information is needed to process it? | Tenant ID, locale, business time zone, verified permissions or scopes |
| Correlation ID | Which logs, events, and calls belong to the same processing flow? | `correlationId` attached to an order creation request |

In addition, there are **trace ID** and **span ID** from distributed tracing. A trace ID links spans within a distributed trace; a span ID identifies a specific operation within the trace. A correlation ID is typically an application or business identifier used to find related records. The two kinds of IDs can be linked together, but you should not assume they are always identical.

For example, an authenticated user sends a request to view an order in tenant `tenant-42`. The system needs to know which user is acting, which tenant the request belongs to, and logs across the controller, application service, repository adapter, and external service calls must be traceable back to the same request. Those pieces of information do not have the same level of trust and should not be passed around as arbitrary strings.

## 2. User Identity Must Come from an Authenticated Source

Actor identity is typically obtained from an authentication result verified by the system, such as the principal provided by Spring Security after verifying a session or token. Do not treat a `userId` in a query parameter, request body, or client-supplied header as a verified identity.

For example, an endpoint receiving an order cancellation request can obtain the authenticated principal:

```java
@RestController
@RequestMapping("/api/orders")
class OrderController {
    private final CancelOrderUseCase cancelOrder;

    OrderController(CancelOrderUseCase cancelOrder) {
        this.cancelOrder = cancelOrder;
    }

    @PostMapping("/{orderId}/cancel")
    void cancel(
            @PathVariable String orderId,
            @RequestBody CancelOrderRequest request,
            @AuthenticationPrincipal AppPrincipal principal) {

        ActorContext actor = new ActorContext(
            new UserId(principal.userId()),
            new TenantId(principal.tenantId()),
            ActorKind.USER
        );

        cancelOrder.execute(new CancelOrderCommand(
            new OrderId(orderId), request.reason(), actor));
    }
}
```

`AppPrincipal` is an application-defined principal type or a type converted from the verified identity. The example assumes the tenant was verified during login or during a membership check. Never take `tenantId` from the client and trust it directly just because the request has a logged-in user.

For background tasks, the actor can be `SYSTEM` or a service account rather than a user. Therefore, the actor model should represent the source executing the action rather than assuming every activity originates from an interactive user.

```java
public enum ActorKind {
    USER, SERVICE, SYSTEM
}

public record ActorContext(
    UserId actorId,
    TenantId tenantId,
    ActorKind kind
) {}
```

This is an illustrative type. Some systems need additional subject ID, client ID, delegated actor, or impersonation information for auditing. Only include meaningful, verified fields in the contract; avoid carrying the full principal, JWT, or `Authentication` object through every layer.

## 3. Passing Context Through Application Contracts

When a use case needs to know the actor or tenant, pass them explicitly via a command, query, or typed context object. For example:

```java
public record CancelOrderCommand(
    OrderId orderId,
    CancelReason reason,
    ActorContext actor
) {}
```

The application service can use the actor to verify permissions and coordinate the action:

```java
@Service
class CancelOrderService implements CancelOrderUseCase {
    private final OrderRepository orders;
    private final OrderAccessPolicy accessPolicy;

    CancelOrderService(
            OrderRepository orders,
            OrderAccessPolicy accessPolicy) {
        this.orders = orders;
        this.accessPolicy = accessPolicy;
    }

    @Transactional
    public void execute(CancelOrderCommand command) {
        Order order = orders.findByIdAndTenantId(
                command.orderId(), command.actor().tenantId())
            .orElseThrow(() -> new OrderNotFoundException(command.orderId()));

        accessPolicy.requireCanCancel(command.actor(), order);
        order.cancel(command.reason());
        orders.save(order);
    }
}
```

In the example, the application layer coordinates loading the order by tenant and checking the actor's permission. The `Order` domain object remains responsible for deciding whether the current state allows cancellation. If the cancellation policy is business logic, it is enforced in the domain model; an actor's permission to access an order can be checked in an application policy or domain policy depending on semantics and design.

Passing the actor explicitly has a major benefit: the use-case signature shows which information is required to perform the action. When reading code or writing tests, developers know where the data comes from and can supply a fake actor deliberately. Layers do not have to read `SecurityContextHolder` from arbitrary places.

Not every method needs the actor. If a pure operation does not need to know who is executing it, do not add a context parameter just in case "we might need it later." Passing the right information across the right boundaries keeps contracts small and easy to understand.

## 4. Tenant Context and Data Boundaries

In a multi-tenant system, `tenantId` often affects data access rights. It must be determined from a verified identity or membership, then passed to the use case and data access layer for operations requiring tenant isolation.

For example, a repository can require the tenant in its signature:

```java
public interface OrderRepository {
    Optional<Order> findByIdAndTenantId(OrderId orderId, TenantId tenantId);
}
```

The adapter must enforce the tenant condition in the query:

```java
@Query("""
    select o from OrderJpaEntity o
    where o.id = :orderId and o.tenantId = :tenantId
    """)
Optional<OrderJpaEntity> findForTenant(
    String orderId,
    String tenantId
);
```

This is a simplified example of placing the tenant into a query predicate. Hiding buttons or filtering lists in the UI is not data access control. The repository or corresponding persistence mechanism must ensure a query cannot accidentally return another tenant's data. For update and delete operations, the tenant condition must also be enforced, or the aggregate's tenant must be verified prior to modification.

If the tenant is derived from a subdomain, header, or URL path, the presentation layer may receive that value, yet it must verify that the user is authorized to operate within the selected tenant. Tenant context is scoping data; it does not by itself prove access permission.

## 5. Correlation IDs for Logging and Inter-Layer Communication

A correlation ID helps locate records related to the same request or workflow. For example, an order creation request may pass through a controller, application service, repository adapter, emit an event, and trigger a downstream consumer. If logs record the same correlation ID, operators can filter logs by this identifier to follow the processing flow.

A common pattern in Spring MVC is a filter that reads the ID from a header, validates its format, or generates a new ID if absent. The filter puts the ID into the logging context (MDC), returns it in the response header, and cleans up the context once the request completes:

```java
@Component
class CorrelationIdFilter extends OncePerRequestFilter {
    static final String HEADER = "X-Correlation-ID";
    static final String MDC_KEY = "correlationId";

    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain chain) throws ServletException, IOException {

        String correlationId = resolve(request.getHeader(HEADER));
        MDC.put(MDC_KEY, correlationId);
        response.setHeader(HEADER, correlationId);
        try {
            chain.doFilter(request, response);
        } finally {
            MDC.remove(MDC_KEY);
        }
    }

    private String resolve(String supplied) {
        if (supplied != null && supplied.matches("[A-Za-z0-9._-]{1,80}")) {
            return supplied;
        }
        return UUID.randomUUID().toString();
    }
}
```

Imports and logging configuration are omitted. The filter accepts only restricted characters and length to prevent injecting arbitrary content into logs or headers. A system can choose to always generate an internal correlation ID instead of keeping a caller-supplied one; what matters is clearly defining the trust level and uniqueness scope of the ID. A client-supplied correlation ID must never be used for authentication or authorization.

With Logback, the MDC key `correlationId` can be included in the log pattern, e.g., `%X{correlationId}`. When the filter runs on the same request thread, logs from synchronously invoked layers can share this value without adding parameters to every method.

## 6. Correlation IDs Do Not Replace Distributed Traces

A correlation ID is an application-level correlation identifier. Distributed tracing tracks parent-child relationships between operations using trace context, typically following the W3C Trace Context standard with headers such as `traceparent` and `tracestate`.

| Identifier Type | Typical Scope | Purpose |
|---|---|---|
| Request ID | One request to one service | Identify a specific inbound invocation |
| Correlation ID | One business flow or group of related operations | Find logs, messages, and audits for a workflow |
| Trace ID | One distributed trace | Link spans across multiple services |
| Span ID | One operation within a trace | Measure duration and parent-child relationship of the operation |

A single request can have different correlation and trace IDs. When a system uses OpenTelemetry or a tracing agent, let instrumentation manage standard trace context and propagation. Do not fabricate arbitrary `traceparent` headers or replace trace IDs with correlation IDs. Both can be logged if the observability stack supports it.

## 7. Propagating Context Across Calls to Other Services

When an application service calls an external HTTP service, trace context is usually propagated automatically by instrumentation if the client is configured. If the system needs a business correlation ID, the adapter can include that ID in a header per the integration contract.

```java
class ShippingClientAdapter {
    private final WebClient webClient;
    private final CorrelationIdProvider correlationIds;

    ShippingClientAdapter(
            WebClient webClient,
            CorrelationIdProvider correlationIds) {
        this.webClient = webClient;
        this.correlationIds = correlationIds;
    }

    Mono<ShippingResult> createShipment(CreateShipmentRequest request) {
        return webClient.post()
            .uri("/shipments")
            .header("X-Correlation-ID", correlationIds.current())
            .bodyValue(request)
            .retrieve()
            .bodyToMono(ShippingResult.class);
    }
}
```

`CorrelationIdProvider` is an integration-layer abstraction for reading the current ID under the chosen mechanism. The example does not illustrate trace propagation configuration; let OpenTelemetry or the corresponding library handle `traceparent`. Do not send access tokens, cookies, full principals, or sensitive data in headers merely to "propagate context." If the target service needs user identity, design a dedicated delegation or service-to-service authentication mechanism with scope and expiration checks.

## 8. Context in Asynchronous Processing and Messaging

A request may publish a message for later processing. By then the HTTP request thread has ended, yet the background work still needs to know which tenant the event belongs to, which actor initiated it, and which correlation ID it carries.

Example of message metadata:

```java
public record MessageMetadata(
    String correlationId,
    String causationId,
    String actorId,
    String tenantId,
    ActorKind actorKind
) {}

public record OrderPlacedEvent(
    String orderId,
    MessageMetadata metadata
) {}
```

`correlationId` links messages in the same workflow; `causationId` can indicate the message or operation that directly caused this event. The consumer restores metadata from a message verified by the broker and application, then uses it for auditing, logging, tenant scoping, and permitted decisions. Never assume all message headers are trustworthy just because they exist; publishing permissions, origin, and message integrity must be protected.

In a consumer, the originating actor may only be audit metadata. Permissions to execute the current job usually belong to the consumer's service account. If work must continue to be authorized on behalf of the initiating user, an explicit delegation model and appropriate permission checks are required; do not copy the original bearer token into a message for indefinite reuse.

## 9. Caution with ThreadLocal and Parallel Tasks

MDC, `SecurityContextHolder`, and some request context mechanisms rely on `ThreadLocal`. They are convenient for synchronous processing on one thread, yet they do not automatically propagate to another thread, `@Async`, custom executors, or message consumers.

When a thread pool is used, threads are reused. Failing to clean up context can cause a subsequent request's logs to carry the previous request's correlation ID or security context. Always set and clean up context inside `try/finally`. For asynchronous work, you can:

- Pass an immutable context object explicitly to the task or message.
- Use a `TaskDecorator` or framework-supported context propagation mechanism to capture context on submission and restore/clean it up on execution.
- Use OpenTelemetry context propagation for traces rather than copying span IDs manually.

Conceptual example for an asynchronous task:

```java
ExecutionContext context = currentContext.snapshot();
executor.execute(() -> processor.process(command, context));
```

`ExecutionContext` should be an immutable snapshot containing only fields needed for the task. Do not retain `HttpServletRequest`, sessions, or `Authentication` objects inside a long-running task after the request has ended.

With reactive pipelines, do not assume thread-local-based MDC will always be accurate since a stream can switch threads. Use Reactor's context mechanism and the corresponding bridge for your logging/tracing stack.

## 10. Security and Privacy When Propagating Context

Context can contain sensitive data. Apply the principle of least privilege and data minimization:

- Only pass user ID, tenant ID, locale, or scopes that are truly needed; do not pass entire tokens or principal objects through every layer.
- Do not record access tokens, session IDs, passwords, payment details, or sensitive personal data into MDC or correlation headers.
- A correlation ID is not a secret and not proof of authentication. External parties may observe or fabricate a syntactically valid ID.
- Verify tenant and access permissions on the server; do not trust client-supplied user IDs or tenant IDs.
- If impersonation or delegated access exists, store the initiating actor and the acted-on subject separately so audits remain unambiguous.
- Restrict the length, allowed characters, and retention period of metadata to prevent log injection, garbage data, and excessive retention.

Logs should answer who did what, on which resource, and with what outcome, without logging every attribute of the context. Use internal IDs or masked/hashed values according to the organization's data policy.

## 11. Testing Context Propagation

Test each boundary rather than only testing the filter:

- **Controller test:** Verify the authenticated principal is converted into the right `ActorContext`; spoofed user or tenant values in the request do not override the principal.
- **Application test:** Verify actor and tenant are passed properly to policies/repositories, the use case rejects unauthorized actions, and domain rules still hold.
- **Repository integration test:** Verify tenant-scoped queries do not return or modify another tenant's data.
- **Filter test:** Verify valid correlation IDs are preserved per policy, missing or malformed IDs are regenerated, the response header is set, and MDC is cleaned up even when an exception occurs.
- **Async/message test:** Verify required metadata is written to messages, the consumer restores context properly, and context does not leak between two tasks running on the same thread.
- **Tracing or integration observability test:** Verify trace context is propagated across HTTP clients or message brokers via configured instrumentation.

One important test is running two consecutive tasks on the same executor thread with two different correlation IDs and verifying that the second task never sees the first task's ID.

## 12. Design Checklist

When designing context propagation across layers, ask:

1. Is the actor a user, service, or system? Which authentication step provides its identity?
2. How is the tenant or data scope verified, and where does the data layer enforce that condition?
3. Which use cases genuinely need the actor or context? Can it be passed explicitly via command/query?
4. Under what rules are correlation IDs generated, validated, returned, and propagated?
5. Which standard instrumentation manages trace ID/span ID?
6. When making HTTP calls, publishing messages, or running async tasks, which context must be propagated and which must be created anew?
7. Is there a mechanism to clean up `ThreadLocal`/MDC and restore context safely when using thread pools?
8. Is any sensitive data or permission being passed too broadly or written into logs?
9. Do tests cover success paths, failure paths, and asynchronous tasks?

## 13. Key Takeaways

Actor identity states who or what component initiated an action; execution context provides scope such as tenant; correlation ID links logs and messages belonging to a processing flow. Obtain identity from an authenticated source, verify the tenant on the server, and pass what the use case needs via typed contracts. Correlation IDs can be stored in MDC to support synchronous logging, provided they are cleaned up in `finally`; for async and messaging, pass an explicit metadata snapshot or use appropriate context propagation. Distributed traces have their own trace ID/span ID and should be managed by standard instrumentation. Never use a correlation ID to grant permissions, avoid passing tokens or principals too broadly, and test context propagation across each boundary.
