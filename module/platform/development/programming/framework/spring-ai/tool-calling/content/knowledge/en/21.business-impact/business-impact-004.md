# Transaction Scope Within a Single Tool Call

A single tool call may read multiple tables, update several records, and persist an audit event. Operations belonging to the same business change typically need to succeed or fail together. Spring AI helps the application dispatch `ToolCallback` and return results to the model, but the tool-calling loop itself does not automatically create a database transaction for each tool call.

The application must decide transaction boundaries. For a tool executing a single business use case, the appropriate boundary is usually a short service method enclosing the database operations that must be atomic. When the service method exits, the transaction commits or rolls back before the tool result is returned to the model. Subsequent model invocations and external systems sit outside that transaction.

This lesson uses Spring AI 2.1.0 and Spring Framework as its reference baseline. It focuses on:

- The boundary between a `ToolCallback` execution and a business transaction.
- Placing `@Transactional` on a Spring-managed service.
- Scopes of `REQUIRED`, `REQUIRES_NEW`, and `NESTED`.
- Rollback, exceptions, and tool error handling.
- Limitations when a tool calls external systems or multiple tool calls run in a single turn.
- Testing to prove transactions actually commit or roll back.

## A Tool Invocation Is Not Automatically a Transaction

In Spring AI 2.x, `ToolCallingAdvisor` manages the tool-calling loop. When the model returns a tool call, the advisor forwards the request to `ToolCallingManager`. The manager resolves the matching `ToolCallback`, executes it, appends the tool result to conversation history, and calls the model again. This cycle repeats until the model returns a response without further tool calls.

This flow describes AI orchestration. It does not define database transaction boundaries. `ToolCallback` is simply the contract for executing a tool and returning a `String` result; transactions depend on your business code and the transaction manager configured by the application.

~~~mermaid
sequenceDiagram
    participant Model as Model
    participant Advisor as ToolCallingAdvisor
    participant Manager as ToolCallingManager
    participant Tool as ToolCallback
    participant Service as Application Service
    participant DB as Database

    Model->>Advisor: Tool call + arguments
    Advisor->>Manager: Dispatch tool call
    Manager->>Tool: call(input, context)
    Tool->>Service: Invoke use case
    activate Service
    Service->>DB: Begin transaction / reads and writes
    DB-->>Service: Query results
    Service->>DB: Commit or roll back
    DB-->>Service: Transaction ends
    Service-->>Tool: DTO or domain result
    deactivate Service
    Tool-->>Manager: Tool result
    Manager-->>Advisor: Tool execution result
    Advisor->>Model: Tool response in history
    Model-->>Advisor: Answer or next tool call
~~~

Key steps:

1. The model proposes a tool name and arguments. No business transaction starts merely because the model emitted a tool call.
2. `ToolCallingManager` dispatches the callback.
3. The callback calls the business service.
4. Spring's transaction interceptor opens or joins a transaction when the call passes through the service proxy.
5. The service performs database operations and completes the transaction.
6. The callback receives the result, and Spring AI converts it into a tool response.
7. The advisor sends the tool response to the model to continue the conversation.

A transaction should wrap the database operations that must be atomic within the tool's use case. It should not span model reasoning time, token streaming, waiting for human approval, or the entire `ToolCallingAdvisor` loop.

## Defining Boundaries by Business Use Case

Do not decide transactions purely based on the number of SQL statements or repositories invoked. Start from business invariants: which data must change together or not change at all?

Order confirmation example:

- The order transitions from `PENDING` to `CONFIRMED`.
- Reservation rows are recorded.
- Status change history is appended.
- An `OrderConfirmed` outbox event is stored in the same database.

If these four changes live in the same database and must be atomic, they should participate in one transaction. Updating only the order status without persisting reservations or the event leaves the data inconsistent.

| Scope | Should It Be Inside the Transaction? | Reason |
|---|---|---|
| Reading order status and checking update preconditions | Yes, if the same snapshot/lock as the write is required. | Prevents checking one state and updating based on stale state. |
| Updating the order and related rows in the same database | Yes. | The changes form a single atomic use case. |
| Writing an audit/outbox row in the same database | Usually yes. | Prevents committing primary data while losing audit trails or events to publish. |
| Calling the model to interpret the tool result | No. | Network/model latency does not belong inside a data transaction. |
| Calling a payment API or sending an email | Not inside the local DB transaction. | The transaction manager cannot roll back side effects in external systems. |
| Streaming the final answer to the browser | No. | Streaming can take time and be canceled after the transaction already committed. |
| Waiting for user confirmation | No. | Never hold connections, locks, or transactions while waiting on a human. |

### One Tool Should Represent One Meaningful Business Operation

If the model has to call three tools sequentially to complete an operation that the business requires to be atomic, do not rely on the model always calling them in order or never stopping halfway.

For example, if confirming an order requires updating the order, reserving inventory, and creating an audit event, expose a single `confirmOrder` tool. That tool invokes one application service performing all three operations inside a single transaction.

If the three steps are genuinely independent, they can be three separate tools with separate transactions. If they form a cross-system workflow, use a workflow/saga with durable state; a single database transaction cannot span the entire process.

## Placing Transactions on the Application Service

An easy-to-control implementation keeps the `@Tool` method as a thin adapter: receive arguments, extract trusted context, call the business service, and return a DTO. The dedicated service owns the transaction.

Example:

~~~java
public record ConfirmOrderResult(
        String orderId,
        String status,
        String eventId) {
}

@Component
class OrderTools {

    private final OrderCommandService orderCommandService;

    OrderTools(OrderCommandService orderCommandService) {
        this.orderCommandService = orderCommandService;
    }

    @Tool(description = "Confirm an order if it is currently in a confirmable state")
    public ConfirmOrderResult confirmOrder(
            @ToolParam(description = "Order ID") String orderId,
            ToolContext toolContext) {

        String tenantId = (String) toolContext.getContext().get("tenantId");
        String actorId = (String) toolContext.getContext().get("actorId");

        return orderCommandService.confirm(orderId, tenantId, actorId);
    }
}
~~~

Business service:

~~~java
@Service
class OrderCommandService {

    private final OrderRepository orderRepository;
    private final ReservationRepository reservationRepository;
    private final OrderEventRepository orderEventRepository;
    private final OutboxRepository outboxRepository;

    OrderCommandService(
            OrderRepository orderRepository,
            ReservationRepository reservationRepository,
            OrderEventRepository orderEventRepository,
            OutboxRepository outboxRepository) {
        this.orderRepository = orderRepository;
        this.reservationRepository = reservationRepository;
        this.orderEventRepository = orderEventRepository;
        this.outboxRepository = outboxRepository;
    }

    @Transactional
    public ConfirmOrderResult confirm(
            String orderId,
            String tenantId,
            String actorId) {

        Order order = orderRepository.findByIdAndTenantId(orderId, tenantId)
                .orElseThrow(() -> new OrderNotFoundException(orderId));

        order.confirm(actorId);
        reservationRepository.markForOrderConfirmed(orderId);

        OrderEvent event = OrderEvent.confirmed(orderId, actorId);
        orderEventRepository.save(event);

        OutboxMessage message = OutboxMessage.from(event);
        outboxRepository.save(message);

        return new ConfirmOrderResult(
                orderId,
                order.getStatus().name(),
                event.getId()
        );
    }
}
~~~

The call from `OrderTools` to `OrderCommandService` passes through a Spring bean proxy. The transaction interceptor starts a transaction before entering the service method and ends it when the method returns or throws an exception. Repositories sharing the same transaction manager and resource join that transaction under the default `REQUIRED` propagation.

This establishes a clean boundary: the tool adapter does not manage transactions; the service manages the use case; repositories do not open independent transactions unnecessarily.

### Why Not Put `@Transactional` Only on Every Repository?

If each repository method opens its own transaction, each operation commits individually. When the third operation fails, the first two have already committed, leaving partially updated data.

Putting the transaction on the service facade lets multiple repository operations participate in one transaction. Repositories can still carry transaction metadata, yet methods invoked from the service will normally join the active transaction via `REQUIRED`.

## Proxies and Cases Where `@Transactional` Has No Effect

Spring uses AOP proxies to apply the transaction interceptor. The `@Transactional` annotation is only metadata; transactions take effect only when calls go through a bean proxy with transaction management enabled and an appropriate transaction manager configured.

Common pitfalls:

| Case | Consequence |
|---|---|
| Instantiating via `new OrderCommandService(...)` | No Spring proxy; `@Transactional` is never applied. |
| Method in the same class calling another `@Transactional` method | Self-invocation bypasses the default proxy; the inner method's transaction configuration is not applied independently. |
| Placing `@Transactional` on a private/static tool method | Proxy-based transactions cannot intercept the call as expected. |
| Transaction management not enabled or missing transaction manager | Annotation creates no runtime transaction. |
| Calling an unmanaged non-Spring bean | No transaction advice is present. |
| Running data access on a new thread with imperative transactions | Thread-bound transactions do not propagate automatically to new threads. |

Spring AI allows `@Tool` on various visibilities, including private or static methods. The ability to discover and invoke a tool does not mean every such method forms a transactional proxy boundary. The reliable pattern is for the tool method to call a public service method on a separate Spring bean as shown above.

Testing actual rollback behavior matters more than checking that an annotation is present. Verify in the database that data rolled back after the service throws an exception.

## Propagation: How Service Transactions Participate

Spring defaults to `PROPAGATION_REQUIRED`. If no transaction exists, the service starts a new one; if an active transaction already exists for the same resource and thread/context, the service joins it.

| Propagation | Behavior | When to Use |
|---|---|---|
| `REQUIRED` | Joins the existing transaction or creates a new one. | Appropriate default for application services and repositories in the same use case. |
| `REQUIRES_NEW` | Suspends the current transaction and creates an independent physical transaction. | When a record must commit independently of the outer transaction, after carefully evaluating resource usage. |
| `NESTED` | Creates a savepoint inside the same physical transaction if supported by the transaction manager. | Need to roll back a partial JDBC scope while the outer transaction continues. |
| `SUPPORTS` | Joins a transaction if present; otherwise runs non-transactionally. | Operations that can run inside or outside a transaction without requiring one. |
| `MANDATORY` | Requires an existing active transaction. | Internal step valid only when the caller has already opened a transaction. |
| `NOT_SUPPORTED` | Suspends the current transaction and executes non-transactionally. | Work that must not hold an active transaction, after assessing its impact. |

### `REQUIRED` Is the Typical Choice for a Tool Use Case

If `confirm()` calls `orderRepository`, `reservationRepository`, and `outboxRepository`, all three join `confirm()`'s transaction when sharing the same transaction manager. An error marking the transaction rollback-only affects the entire physical transaction.

If an inner scope marks the transaction rollback-only yet the outer scope attempts to commit, Spring may throw `UnexpectedRollbackException` so the caller does not mistakenly think the transaction committed.

### `REQUIRES_NEW` Is Not the Default Way to Split Every Tool Call

`REQUIRES_NEW` starts an independent physical transaction. The outer transaction is suspended; the new transaction needs its own resources, typically another database connection. If many concurrent requests hold an outer transaction while waiting for a connection for `REQUIRES_NEW`, the connection pool can exhaust or deadlock.

Use it only with a clear requirement for independent commits—such as writing an audit record that must survive even if the outer business transaction rolls back. Carefully evaluate ordering, audit accuracy, and connection pool sizing.

### `NESTED` Usually Relies on JDBC Savepoints

`NESTED` is not an independent transaction. It typically uses a savepoint within the same physical transaction, allowing the nested scope to roll back while the outer scope continues. Support depends on the transaction manager and JDBC resource; never assume all databases or reactive transaction managers support it.

## Rollback Rules and Tool Exception Handling

By default in Spring:

- `RuntimeException` and `Error` trigger transaction rollback.
- Checked exceptions do not automatically trigger rollback.
- You can configure `rollbackFor`/`noRollbackFor` to customize behavior.

Example:

~~~java
@Transactional(rollbackFor = InventoryUnavailableException.class)
public ConfirmOrderResult confirm(String orderId) throws InventoryUnavailableException {
    // Read order, reserve inventory, update order, and record event.
}
~~~

If business logic must roll back on a checked exception, declare `rollbackFor` explicitly. Never rely on exception names or assume every exception rolls back automatically.

### Do Not Swallow Exceptions and Return Normal Failure DTOs When Rollback Is Required

The code below can commit prior writes because the exception is caught and the method returns normally:

~~~java
@Transactional
public ToolResult updateOrder(String orderId) {
    orderRepository.updateStatus(orderId, "PROCESSING");

    try {
        reservationService.reserve(orderId);
        return ToolResult.success();
    }
    catch (ReservationException ex) {
        return ToolResult.failure("Unable to reserve inventory");
    }
}
~~~

If the order status update must also roll back, let an appropriate exception propagate out of the transactional method:

~~~java
@Transactional
public ToolResult updateOrder(String orderId) {
    orderRepository.updateStatus(orderId, "PROCESSING");
    reservationService.reserve(orderId);
    return ToolResult.success();
}
~~~

Or, if catching the exception to enrich context, intentionally mark the transaction rollback-only or configure an appropriate rollback rule. Never return a failure DTO and expect Spring to infer that a rollback is needed.

### `ToolExecutionExceptionProcessor` Sits Outside the Service Boundary

Spring AI wraps tool execution errors in `ToolExecutionException` and delegates to `ToolExecutionExceptionProcessor`. The processor can:

- Build an error message to send back to the model so it can explain or try another approach.
- Throw the exception for the caller to handle.

In Spring AI 2.1.0's default configuration, a `RuntimeException`'s message can be sent back to the model; setting `spring.ai.tools.throw-exception-on-error=true` throws the error to the caller.

This does not change Spring transaction rollback rules. If a `RuntimeException` escapes the service proxy, the transaction can roll back before the error is converted into a tool error message. However, if the service catches the exception and returns a failure DTO, the transaction can commit before Spring AI ever sees that result.

Never send raw exception messages containing SQL, table names, stack traces, internal URLs, or secrets to the model. Return sanitized business errors and keep technical details in secure logs.

## Commit Timing and Tool Result Serialization

For a tool method returning a DTO, the service transaction usually finishes before Spring AI serializes the DTO into a `String` for the tool response message:

1. Tool method invokes the transactional service.
2. Service commits or rolls back.
3. Tool method receives the DTO or exception.
4. Tool callback/result converter serializes the DTO into a `String`.
5. `ToolCallingManager` appends the result to conversation history.
6. Advisor invokes the model next.

This creates a failure mode you must design for ahead of time: the database commits, yet serialization or the subsequent model request fails. The user may not receive an answer even though the business operation succeeded.

For side-effecting tools:

- Create an operation ID/idempotency key before execution.
- Persist the operation result and status in the same transaction when appropriate.
- If the client/model retries, look up the prior operation and return the stored result instead of executing again.
- Provide an API to query status by operation ID when the returned result is lost.

Never treat the model failing to receive a tool result as proof that the transaction rolled back.

## Do Not Hold Transactions Across the Model Loop

`ToolCallingAdvisor` may call the model multiple times and execute several tool calls before returning the final answer. Never place `@Transactional` on a method wrapping an entire `ChatClient.call()` or entire workflow when the goal is only to make a single database operation atomic.

In blocking flows, imperative transactions use thread-bound context. If an outer transaction stays open while `ChatClient` runs its loop, `REQUIRED` service calls on the same thread may join that outer transaction. That can hold connections and locks while waiting on network/model calls or multiple reasoning turns.

In streaming/reactive flows, reactive transactions use Reactor Context; you cannot assume thread-bound transactions automatically propagate across schedulers or new threads. Operations participating in a reactive transaction must stay within the same reactive pipeline/context. Synchronous tool methods or callbacks executing on another thread do not automatically join the caller's reactive transaction.

The design should be:

- Each service use case opens a short transaction around the database operations requiring atomicity.
- The transaction completes before the tool result is sent back to the model.
- Each subsequent tool invocation opens its own transaction if needed.
- If a multi-step workflow is required, persist durable workflow state and coordinate via saga/outbox or a suitable mechanism.

## Isolation, Locking, and Concurrent Updates

Transactions do not automatically solve every race condition. Default isolation is usually `ISOLATION_DEFAULT`, meaning whatever the transaction manager/database configures. Identify the invariants that need protection:

| Problem | Common Mechanism |
|---|---|
| Two requests update the same order concurrently | Optimistic locking via `@Version` or pessimistic row locks. |
| Two requests reserve the last unit of inventory | Atomic conditional update, row lock, or suitable constraint. |
| Read-then-update on state that can change | Check state inside the transaction and use locking/versioning. |
| Duplicate business codes disallowed | Database unique constraint, not just a Java pre-check before insert. |
| Tool retried after timeout | Idempotency key and operation ledger. |
| Transaction holds locks too long | Narrow transaction scope; never call models/external APIs inside a transaction. |

### Optimistic Locking

With a versioned entity:

~~~java
@Entity
class Order {

    @Id
    private String id;

    @Version
    private long version;

    private OrderStatus status;
}
~~~

If two transactions read the same version and both write, the second writer encounters an optimistic locking failure. The application must decide whether to retry, return a conflict, or reload state and handle it.

### Pessimistic Locking

When a record must be locked briefly for checking and updating, a repository can use an appropriate lock mode:

~~~java
@Lock(LockModeType.PESSIMISTIC_WRITE)
@Query("select o from Order o where o.id = :id and o.tenantId = :tenantId")
Optional<Order> findForUpdate(
        @Param("id") String id,
        @Param("tenantId") String tenantId);
~~~

Locks protect only within the transaction and depend on database behavior. Never hold a pessimistic lock while calling the model or waiting on another tool.

## One Transaction Cannot Automatically Span External Systems

A tool may update a database and then call a payment API, send an email, or publish a message. The database transaction manager cannot automatically roll back side effects in other services.

Dangerous example:

~~~java
@Transactional
public PaymentResult payOrder(String orderId) {
    Order order = orderRepository.findById(orderId).orElseThrow();
    order.markPaymentPending();

    paymentClient.capture(order.getPaymentReference());

    order.markPaid();
    return PaymentResult.paid(orderId);
}
~~~

If the payment provider captures funds successfully yet the database commit fails, the system charges the customer without marking the order `PAID`. Conversely, a timeout calling the provider leaves it unknown whether the provider processed the request.

Never assume `@Transactional` makes two systems commit/roll back together. Use provider idempotency keys, persist operation state, reconcile outcomes, and apply outbox/saga/compensation patterns when workflows coordinate across multiple systems. Outbox and compensation design can be treated as a dedicated topic.

## Timeouts and Read-Only Transactions

A tool's transaction should have a timeout sized for database processing, not for total AI reasoning duration:

~~~java
@Transactional(timeout = 5)
public OrderSnapshot loadOrder(String orderId, String tenantId) {
    return orderRepository.findSnapshot(orderId, tenantId)
            .orElseThrow(() -> new OrderNotFoundException(orderId));
}

@Transactional(readOnly = true)
public OrderSnapshot findOrder(String orderId, String tenantId) {
    return orderRepository.findSnapshot(orderId, tenantId)
            .orElseThrow(() -> new OrderNotFoundException(orderId));
}
~~~

`readOnly=true` is a hint to the transaction manager/provider and can help optimize data access. Do not treat it as an authorization mechanism or an absolute guarantee that the database cannot perform writes.

Timeouts may not be supported uniformly across every transaction manager/resource. Verify your actual database driver behavior and configuration. Transaction timeouts also differ from model request, HTTP client, or overall workflow timeouts.

## When One Response Contains Multiple Tool Calls

A single model response may contain multiple tool calls. `ToolCallingManager` dispatches the corresponding callbacks, yet there is no default shared transaction wrapping all tool calls simply because they appear in the same assistant response.

For example, the model proposes:

1. `getOrderDetails(orderId)`
2. `getShipmentStatus(orderId)`
3. `addOrderNote(orderId, note)`

Each invocation can use its own transaction. If step 3 fails, the read results from steps 1 and 2 remain valid; prior operations do not need to roll back.

If three steps must succeed together, build a single use-case-level command tool and one service transaction for the atomic local changes. If they span multiple systems or require waiting, use a durable workflow and compensation. Never rely on the model to span one transaction across multiple tool calls.

## Testing Tool Transactions

Do not test only that the service returns the expected DTO. Verify committed/rolled-back data in the database and confirm transactions are actually activated through the Spring proxy.

| Scenario | What to Verify |
|---|---|
| Tool updates two tables in the same service | Both changes commit together. |
| Error after the first write | All changes in the transaction roll back. |
| Checked exception | Rollback occurs only when `rollbackFor` is configured appropriately. |
| Service catches exception and returns failure DTO | Explicitly verify whether transaction commits or rolls back per policy. |
| Tool instantiated with `new` instead of Spring bean | Test catches that transaction proxy is inactive. |
| Self-invocation to `@Transactional` method | Test proves internal call does not start a new transaction in proxy mode. |
| `REQUIRED` inside an outer transaction | Service joins the active transaction. |
| `REQUIRES_NEW` | Inner transaction commits/rolls back independently of the outer transaction. |
| `NESTED` with savepoint | Only the nested scope rolls back when supported by transaction manager/database. |
| Two requests update the same record | Optimistic/pessimistic locking protects invariants. |
| Tool result serialization fails after commit | Committed operation remains queryable by operation ID. |
| Subsequent model call fails | Earlier tool transaction remains committed as recorded. |
| Tool calls external API then DB rolls back | Test verifies external API does not auto-rollback and reconciliation policy triggers. |
| Multiple tool calls in one response | Do not assume they share one transaction. |
| Transaction timeout | Transaction terminates according to actual transaction manager behavior. |

### Testing Rollback Against Real Data in Tests

A test can verify record state before and after an error:

~~~java
@SpringBootTest
class OrderCommandServiceTest {

    @Autowired
    OrderCommandService service;

    @Autowired
    OrderRepository orderRepository;

    @Autowired
    ReservationRepository reservationRepository;

    @Test
    void rollsBackAllChangesWhenReservationFails() {
        String orderId = "ORD-100";
        seedPendingOrder(orderId);

        assertThatThrownBy(() ->
                service.confirm(orderId, "tenant-a", "user-1"))
                .isInstanceOf(ReservationException.class);

        Order order = orderRepository.findById(orderId).orElseThrow();
        assertThat(order.getStatus()).isEqualTo(OrderStatus.PENDING);
        assertThat(reservationRepository.existsForOrder(orderId)).isFalse();
    }
}
~~~

This test needs a simulated reservation failure at the right moment. If the outer test method is also annotated with `@Transactional` and rolls back at the end, pay close attention to how data is seeded, flushed, and re-read so you do not confuse test rollback with service rollback. Consider non-transactional tests or verifying transaction boundaries via dedicated integration tests.

## Hands-On Exercise

Build the `confirmOrder` tool:

1. The tool accepts `orderId` and extracts `tenantId`/`actorId` from a trusted `ToolContext`.
2. The tool calls `OrderCommandService` instead of directly performing multiple repository operations.
3. The service uses `@Transactional` and updates order, reservation, and audit event in the same database.
4. Inject a failure after the first write and verify all changes roll back.
5. Try a checked exception and configure `rollbackFor`.
6. Try catching the exception and returning a failure DTO to observe whether the transaction commits.
7. Try `REQUIRED` and `REQUIRES_NEW` to observe physical transaction differences.
8. Add `@Version` to test two concurrent requests confirming the same order.
9. Add an idempotency key so a retried tool call does not confirm or write duplicate events.
10. Simulate an error after commit but before the model receives the tool result; query the operation again to return the stored result.

You are done when you can point to which service method starts the transaction, which repository operations participate, what triggers rollback, and what state persists when tool result serialization or a model call fails.

## Pre-Deployment Checklist

- [ ] Each tool command maps to a clear use case and business invariant.
- [ ] The transaction covers the database operations requiring atomicity within the use case.
- [ ] The tool method is a thin adapter calling a service bean through a Spring proxy.
- [ ] Transactional services are never created with `new` or relied upon via self-invocation.
- [ ] Transactions are never opened around the `ChatClient` model loop or human wait times.
- [ ] Repositories sharing the resource join the service transaction with appropriate propagation.
- [ ] `REQUIRED`, `REQUIRES_NEW`, or `NESTED` is chosen based on real requirements.
- [ ] `rollbackFor` is configured for checked exceptions where needed.
- [ ] Exceptions are not swallowed to return failure results if automatic rollback is expected.
- [ ] `ToolExecutionExceptionProcessor` is not confused with transaction rollback policy.
- [ ] Tool result serialization or model continuation failures do not cause the application to re-execute side effects.
- [ ] Side-effecting commands have an idempotency key and operation lookup.
- [ ] Isolation, optimistic/pessimistic locking, and unique constraints have been verified.
- [ ] Neither models nor external services are called inside short database transactions.
- [ ] Local transactions are never assumed to roll back sent payments, emails, or messages.
- [ ] Tests cover commit, rollback, proxies, propagation, concurrency, and post-commit failures.

A transaction within a tool call should represent a clean data use case that commits or rolls back deterministically. Spring AI orchestrates tool calls and the conversation; the application service decides atomic data boundaries. Keeping transactions short, enforcing boundaries through Spring proxies, and handling external side effects separately ensures tool outcomes stay consistent even when the model loop continues, fails, or retries.

## References

- [Spring AI 2.1.0 – Tool Calling and ToolCallback lifecycle](https://docs.spring.io/spring-ai/reference/api/tools.html)
- [Spring Framework – Using @Transactional](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/annotations.html)
- [Spring Framework – Transaction Propagation](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/tx-propagation.html)
- [Spring Framework – Rolling Back a Declarative Transaction](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/rolling-back.html)
- [Spring Framework – Understanding Declarative Transaction Implementation](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/tx-decl-explained.html)
- [Spring AI 2.1.0 – Tool Call Confirmation](https://docs.spring.io/spring-ai/reference/api/tools/tool-call-confirmation.html)
